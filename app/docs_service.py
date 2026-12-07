"""Google Docs + Drive operations for the coach notebook app."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from auth import get_credentials
from config_loader import Player, TeamConfig
from link_markup import ParsedPrompt, extract_drive_file_ids, parse_prompt_links


@dataclass
class OpResult:
    player: Player
    ok: bool
    message: str


def _docs_service():
    return build("docs", "v1", credentials=get_credentials(), cache_discovery=False)


def _drive_service():
    return build("drive", "v3", credentials=get_credentials(), cache_discovery=False)


def utf16_index(text: str, py_index: int) -> int:
    """Convert a Python string index to a Google Docs UTF-16 code-unit index."""
    return len(text[:py_index].encode("utf-16-le")) // 2


def utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def build_prompt_block(
    prompt: str,
    when: date | None = None,
    *,
    response_label: str = "Player Response",
) -> tuple[str, list[tuple[int, int, str]]]:
    """
    Build the text block to append and link ranges as UTF-16 offsets
    relative to the start of that block (Google Docs index units).
    """
    parsed = parse_prompt_links(prompt)
    day = (when or date.today()).strftime("%m-%d-%Y")
    prefix = (
        f"\n\n"
        f"────────────────────────\n"
        f"Coach added — {day}\n"
        f"────────────────────────\n"
    )
    suffix = f"\n\n{response_label}:\n\n"
    text = f"{prefix}{parsed.text}{suffix}"
    body_py = len(prefix)
    link_ranges: list[tuple[int, int, str]] = []
    for link in parsed.links:
        start = utf16_index(text, body_py + link.start)
        end = utf16_index(text, body_py + link.end)
        link_ranges.append((start, end, link.url))
    return text, link_ranges


# Backwards-compatible helper used by older callers / tests
def format_prompt_block(prompt: str, when: date | None = None) -> str:
    text, _ = build_prompt_block(prompt, when=when)
    return text


def _end_index(document: dict[str, Any]) -> int:
    """Index just before the final newline of the document body."""
    body = document.get("body") or {}
    content = body.get("content") or []
    if not content:
        return 1
    last = content[-1]
    end = int(last.get("endIndex") or 2)
    # Google Docs requires insert before the final newline of the segment.
    return max(1, end - 1)


def _share_drive_file_with_player(drive, file_id: str, player_email: str) -> str | None:
    """Grant the player viewer access to a Drive file if they do not already have it."""
    email = player_email.strip().lower()
    existing = (
        drive.permissions()
        .list(
            fileId=file_id,
            fields="permissions(id,type,role,emailAddress)",
            supportsAllDrives=True,
        )
        .execute()
        .get("permissions")
        or []
    )
    for perm in existing:
        if (perm.get("emailAddress") or "").lower() == email:
            return None
    drive.permissions().create(
        fileId=file_id,
        body={"type": "user", "role": "reader", "emailAddress": player_email.strip()},
        sendNotificationEmail=False,
        supportsAllDrives=True,
        fields="id",
    ).execute()
    return file_id


def share_referenced_drive_files(player: Player, parsed: ParsedPrompt) -> list[str]:
    """
    Share any Google Drive/Docs files linked in the prompt with this player
    so their hyperlinks open successfully.
    """
    file_ids = extract_drive_file_ids([link.url for link in parsed.links])
    if not file_ids:
        return []

    drive = _drive_service()
    shared: list[str] = []
    for file_id in file_ids:
        try:
            result = _share_drive_file_with_player(drive, file_id, player.email)
            if result:
                shared.append(result)
        except HttpError:
            # Coach may not own the file or sharing may be restricted; link still written.
            continue
    return shared


def append_prompt_to_doc(
    doc_id: str,
    prompt: str,
    *,
    response_label: str = "Player Response",
) -> int:
    """
    Append a prompt block to a Google Doc and apply hyperlinks.

    Returns the number of hyperlinks applied.
    """
    docs = _docs_service()
    document = docs.documents().get(documentId=doc_id).execute()
    insert_at = _end_index(document)
    text, link_ranges = build_prompt_block(prompt, response_label=response_label)

    # 1) Insert text first
    docs.documents().batchUpdate(
        documentId=doc_id,
        body={
            "requests": [
                {
                    "insertText": {
                        "location": {"index": insert_at},
                        "text": text,
                    }
                }
            ]
        },
    ).execute()

    if not link_ranges:
        return 0

    # 2) Apply hyperlinks in a second call so indexes are against the updated doc
    style_requests: list[dict[str, Any]] = []
    for start_rel, end_rel, url in link_ranges:
        start = insert_at + start_rel
        end = insert_at + end_rel
        if end <= start:
            continue
        style_requests.append(
            {
                "updateTextStyle": {
                    "range": {"startIndex": start, "endIndex": end},
                    "textStyle": {
                        "link": {"url": url},
                        "underline": True,
                        "foregroundColor": {
                            "color": {
                                "rgbColor": {
                                    "red": 0.06,
                                    "green": 0.33,
                                    "blue": 0.80,
                                }
                            }
                        },
                    },
                    "fields": "link,underline,foregroundColor",
                }
            }
        )

    if style_requests:
        docs.documents().batchUpdate(
            documentId=doc_id,
            body={"requests": style_requests},
        ).execute()

    return len(style_requests)


def broadcast_prompt(config: TeamConfig, prompt: str) -> list[OpResult]:
    """Append the same prompt to every player's Google Doc."""
    if not prompt.strip():
        raise ValueError("Prompt text is empty")

    parsed = parse_prompt_links(prompt)
    if not parsed.links and ("http://" in prompt or "https://" in prompt):
        # Markup present as raw URL but not recognized — warn coach in each result
        warn = (
            'No clickable links detected. Use "Label" (https://...) '
            "or [Label](https://...)."
        )
    else:
        warn = ""

    results: list[OpResult] = []
    for player in config.players:
        try:
            shared = share_referenced_drive_files(player, parsed)
            link_count = append_prompt_to_doc(player.doc_id, prompt)
            extra = ""
            if link_count:
                extra = f" ({link_count} link{'s' if link_count != 1 else ''})"
            elif warn:
                extra = f" — {warn}"
            if shared:
                extra += f"; shared {len(shared)} Drive file(s)"
            results.append(
                OpResult(
                    player=player,
                    ok=True,
                    message=f"Prompt added to document{extra}",
                )
            )
        except HttpError as exc:
            results.append(
                OpResult(
                    player=player,
                    ok=False,
                    message=f"Google API error: {exc.resp.status} {exc.reason}",
                )
            )
        except Exception as exc:  # noqa: BLE001 — surface per-player failures in UI
            results.append(OpResult(player=player, ok=False, message=str(exc)))
    return results


def _share_linked_files_with_roster(config: TeamConfig, parsed: ParsedPrompt) -> int:
    """Share Drive files linked in the prompt with every player (viewer)."""
    shared_count = 0
    for player in config.players:
        shared_count += len(share_referenced_drive_files(player, parsed))
    return shared_count


def append_prompt_to_team_doc(config: TeamConfig, prompt: str) -> OpResult:
    """Append a prompt once to the shared team Google Doc."""
    if not prompt.strip():
        raise ValueError("Prompt text is empty")
    if not config.team_doc_id:
        raise ValueError(
            "No team_doc.doc_id in config. Add team_doc to players.yaml first."
        )

    team_target = Player(
        name="Team shared doc",
        phone="",
        email="",
        doc_id=config.team_doc_id,
    )
    parsed = parse_prompt_links(prompt)
    try:
        shared_n = _share_linked_files_with_roster(config, parsed)
        link_count = append_prompt_to_doc(
            config.team_doc_id,
            prompt,
            response_label="Team responses",
        )
        extra = ""
        if link_count:
            extra = f" ({link_count} link{'s' if link_count != 1 else ''})"
        elif "http://" in prompt or "https://" in prompt:
            if not parsed.links:
                extra = (
                    ' — No clickable links detected. Use "Label" (https://...) '
                    "or [Label](https://...)."
                )
        if shared_n:
            extra += f"; shared {shared_n} Drive file share(s) with roster"
        return OpResult(
            player=team_target,
            ok=True,
            message=f"Prompt added to team document{extra}",
        )
    except HttpError as exc:
        return OpResult(
            player=team_target,
            ok=False,
            message=f"Google API error: {exc.resp.status} {exc.reason}",
        )
    except Exception as exc:  # noqa: BLE001
        return OpResult(player=team_target, ok=False, message=str(exc))


def sync_team_doc_permissions(config: TeamConfig) -> OpResult:
    """
    Ensure the shared team doc is editable by every coach and every player
    on the roster. Removes other non-owner user/public shares.
    """
    team_target = Player(
        name="Team shared doc",
        phone="",
        email="",
        doc_id=config.team_doc_id or "",
    )
    if not config.team_doc_id:
        return OpResult(
            player=team_target,
            ok=False,
            message="No team_doc.doc_id configured",
        )

    try:
        msg = _restrict_doc_to_coaches_and_roster(
            config.team_doc_id,
            config.coach_emails,
            config.players,
        )
        return OpResult(player=team_target, ok=True, message=msg)
    except HttpError as exc:
        return OpResult(
            player=team_target,
            ok=False,
            message=f"Google API error: {exc.resp.status} {exc.reason}",
        )
    except Exception as exc:  # noqa: BLE001
        return OpResult(player=team_target, ok=False, message=str(exc))


def _ensure_coaches_can_edit(
    drive,
    doc_id: str,
    coach_emails: tuple[str, ...],
    permissions: list[dict[str, Any]],
) -> list[str]:
    """Give every coach editor access, leaving higher roles (e.g. owner) alone."""
    by_email = {(p.get("emailAddress") or "").lower(): p for p in permissions}
    notes: list[str] = []
    for coach_email in coach_emails:
        existing = by_email.get(coach_email.lower())
        if not existing:
            drive.permissions().create(
                fileId=doc_id,
                body={"type": "user", "role": "writer", "emailAddress": coach_email},
                sendNotificationEmail=True,
                emailMessage="You have been given coach access to a team notebook.",
                supportsAllDrives=True,
                fields="id",
            ).execute()
            notes.append(f"Shared with coach {coach_email} as writer")
        elif existing.get("role") in ("reader", "commenter"):
            drive.permissions().update(
                fileId=doc_id,
                permissionId=existing["id"],
                body={"role": "writer"},
                supportsAllDrives=True,
            ).execute()
            notes.append(f"Updated coach {coach_email} role to writer")
    return notes


def _restrict_doc_to_coaches_and_roster(
    doc_id: str,
    coach_emails: tuple[str, ...],
    players: list[Player],
    *,
    player_role: str = "writer",
) -> str:
    """Share doc with coaches and roster as editors; remove unexpected shares."""
    drive = _drive_service()
    coaches = {email.lower() for email in coach_emails}
    roster_emails = {p.email.strip().lower() for p in players if p.email.strip()}
    allowed = coaches | roster_emails

    notes: list[str] = []
    permissions = _list_permissions(drive, doc_id)

    for perm in permissions:
        ptype = perm.get("type")
        role = perm.get("role")
        email = (perm.get("emailAddress") or "").lower()
        perm_id = perm.get("id")

        if role == "owner":
            continue

        if ptype in ("anyone", "domain"):
            drive.permissions().delete(
                fileId=doc_id, permissionId=perm_id, supportsAllDrives=True
            ).execute()
            notes.append(f"Removed public/domain share ({ptype})")
            continue

        if ptype == "user" and email and email not in allowed:
            drive.permissions().delete(
                fileId=doc_id, permissionId=perm_id, supportsAllDrives=True
            ).execute()
            notes.append(f"Removed share for {email}")

    # Refresh after deletes so we know current state for roster grants
    permissions = _list_permissions(drive, doc_id)
    by_email = {
        (p.get("emailAddress") or "").lower(): p
        for p in permissions
        if p.get("role") != "owner" and p.get("emailAddress")
    }

    notes.extend(_ensure_coaches_can_edit(drive, doc_id, coach_emails, permissions))

    for player in players:
        email = player.email.strip().lower()
        if not email or email in coaches:
            continue
        existing = by_email.get(email)
        if existing:
            if existing.get("role") != player_role:
                drive.permissions().update(
                    fileId=doc_id,
                    permissionId=existing["id"],
                    body={"role": player_role},
                    supportsAllDrives=True,
                ).execute()
                notes.append(f"Updated {email} role to {player_role}")
            else:
                notes.append(f"{email} already has {player_role} access")
        else:
            drive.permissions().create(
                fileId=doc_id,
                body={
                    "type": "user",
                    "role": player_role,
                    "emailAddress": player.email.strip(),
                },
                sendNotificationEmail=True,
                emailMessage=(
                    "Your coach shared a team notebook where everyone can "
                    "contribute. You and your teammates can edit this document."
                ),
                supportsAllDrives=True,
                fields="id",
            ).execute()
            notes.append(f"Shared with {email} as {player_role}")

    return "; ".join(notes) if notes else "No permission changes needed"


def _list_permissions(drive, file_id: str) -> list[dict[str, Any]]:
    perms: list[dict[str, Any]] = []
    page_token = None
    while True:
        resp = (
            drive.permissions()
            .list(
                fileId=file_id,
                fields="nextPageToken,permissions(id,type,role,emailAddress)",
                supportsAllDrives=True,
                pageToken=page_token,
            )
            .execute()
        )
        perms.extend(resp.get("permissions") or [])
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return perms


def restrict_doc_to_coaches_and_player(
    player: Player,
    coach_emails: tuple[str, ...],
    *,
    player_role: str = "writer",
) -> str:
    """
    Ensure the doc is private to the coaches and this player.

    Removes user shares that are not a coach or the player. Leaves the owner
    permission untouched. Does not remove domain/anyone links unless present
    as type=anyone or type=domain (those are removed).
    """
    drive = _drive_service()
    player_email = player.email.strip().lower()
    allowed = {email.lower() for email in coach_emails} | {player_email}

    notes: list[str] = []
    permissions = _list_permissions(drive, player.doc_id)

    # Remove unexpected access
    for perm in permissions:
        ptype = perm.get("type")
        role = perm.get("role")
        email = (perm.get("emailAddress") or "").lower()
        perm_id = perm.get("id")

        if role == "owner":
            continue

        if ptype in ("anyone", "domain"):
            drive.permissions().delete(
                fileId=player.doc_id, permissionId=perm_id, supportsAllDrives=True
            ).execute()
            notes.append(f"Removed public/domain share ({ptype})")
            continue

        if ptype == "user" and email and email not in allowed:
            drive.permissions().delete(
                fileId=player.doc_id, permissionId=perm_id, supportsAllDrives=True
            ).execute()
            notes.append(f"Removed share for {email}")

    notes.extend(
        _ensure_coaches_can_edit(drive, player.doc_id, coach_emails, permissions)
    )

    # Ensure player can edit
    existing_player = next(
        (
            p
            for p in permissions
            if (p.get("emailAddress") or "").lower() == player_email
            and p.get("role") != "owner"
        ),
        None,
    )
    if existing_player:
        if existing_player.get("role") != player_role:
            drive.permissions().update(
                fileId=player.doc_id,
                permissionId=existing_player["id"],
                body={"role": player_role},
                supportsAllDrives=True,
            ).execute()
            notes.append(f"Updated {player_email} role to {player_role}")
        else:
            notes.append(f"{player_email} already has {player_role} access")
    else:
        drive.permissions().create(
            fileId=player.doc_id,
            body={
                "type": "user",
                "role": player_role,
                "emailAddress": player.email.strip(),
            },
            sendNotificationEmail=True,
            emailMessage=(
                f"Your coach shared a private reflection notebook with you "
                f"({player.name}). Only you and your coaching staff have access."
            ),
            supportsAllDrives=True,
            fields="id",
        ).execute()
        notes.append(f"Shared with {player_email} as {player_role}")

    return "; ".join(notes) if notes else "No permission changes needed"


def sync_all_permissions(config: TeamConfig) -> list[OpResult]:
    """Apply coaches+player-only sharing rules to every configured doc."""
    results: list[OpResult] = []
    for player in config.players:
        try:
            msg = restrict_doc_to_coaches_and_player(player, config.coach_emails)
            results.append(OpResult(player=player, ok=True, message=msg))
        except HttpError as exc:
            results.append(
                OpResult(
                    player=player,
                    ok=False,
                    message=f"Google API error: {exc.resp.status} {exc.reason}",
                )
            )
        except Exception as exc:  # noqa: BLE001
            results.append(OpResult(player=player, ok=False, message=str(exc)))
    return results


def doc_url(doc_id: str) -> str:
    return f"https://docs.google.com/document/d/{doc_id}/edit"
