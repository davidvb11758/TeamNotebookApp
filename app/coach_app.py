"""
Coach Notebook App — broadcast prompts to player journals and/or a shared team doc.

Run from the project root:
    streamlit run app/coach_app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

APP_DIR = Path(__file__).resolve().parent
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from auth import ensure_authenticated  # noqa: E402
from config_loader import load_config  # noqa: E402
from docs_service import (  # noqa: E402
    append_prompt_to_team_doc,
    broadcast_prompt,
    doc_url,
    sync_all_permissions,
    sync_team_doc_permissions,
)
from link_markup import parse_prompt_links  # noqa: E402
from spellcheck import find_misspellings  # noqa: E402


st.set_page_config(page_title="Coach Notebook", page_icon="📓", layout="centered")

st.title("Coach Notebook")
st.caption(
    "Private journals: one prompt → each player's doc. "
    "Team doc: one prompt → a shared doc everyone can edit."
)


@st.cache_resource(show_spinner="Connecting to Google…")
def _authenticate():
    return ensure_authenticated()


def _load_team():
    return load_config()


# --- Auth + roster ---
try:
    _authenticate()
except SystemExit as exc:
    st.error(str(exc))
    st.stop()
except FileNotFoundError as exc:
    st.error(str(exc))
    st.stop()
except Exception as exc:  # noqa: BLE001
    st.error(f"Google sign-in failed: {exc}")
    st.stop()

try:
    team = _load_team()
except Exception as exc:  # noqa: BLE001
    st.error(f"Could not load config/players.yaml: {exc}")
    st.stop()

has_team_doc = bool(team.team_doc_id)

with st.expander(f"Team roster ({len(team.players)} players)", expanded=False):
    st.write(f"**Coaches:** {', '.join(team.coach_emails)}")
    if has_team_doc:
        st.markdown(f"**Team shared doc:** [Open team doc]({doc_url(team.team_doc_id)})")
    else:
        st.caption(
            "No team_doc configured yet. Add team_doc.doc_id to players.yaml "
            "for whole-team questions."
        )
    for p in team.players:
        st.markdown(
            f"- **{p.name}** — {p.email}"
            f" · `{p.phone or 'no phone'}`"
            f" · [Open journal]({doc_url(p.doc_id)})"
        )

st.divider()

# --- Prompt entry ---
st.subheader("Add a prompt")

with st.expander("How to add clickable links", expanded=False):
    st.markdown(
        """
Use either of these patterns anywhere in your paragraph:

```text
"Link label" (https://the-url-here)
[Link label](https://the-url-here)
```

**Example**

```text
Watch the following video on "Minions" (https://www.youtube.com/watch?v=zY6BPaYmmu0).
```

In the Google Doc, the label is a blue clickable link; the URL in parentheses is not shown.

Works with YouTube, Google Drive images, and Google Drive PDFs. Drive files linked this way are shared with players as **Viewer** when you send.
"""
    )

prompt = st.text_area(
    "Question / assignment",
    height=180,
    placeholder=(
        'What do you think should be one of our core values?\n\n'
        'Or for journals: Watch "Minions" '
        "(https://www.youtube.com/watch?v=zY6BPaYmmu0)."
    ),
    help=(
        'Add links with "label" (https://url). '
        "Misspellings are flagged below as you type. "
        "Choose a destination below: all private journals, or the shared team doc."
    ),
)

if prompt.strip():
    misspellings = find_misspellings(prompt)
    if misspellings:
        lines = []
        for word, suggestions in misspellings:
            if suggestions:
                hint = ", ".join(suggestions)
                lines.append(f"- **{word}** — did you mean: {hint}?")
            else:
                lines.append(f"- **{word}** — not in dictionary")
        st.warning("Possible misspellings:\n\n" + "\n".join(lines))
    else:
        st.caption("Spell-check: no issues found.")

    parsed = parse_prompt_links(prompt)
    if parsed.links:
        st.caption(f"Link preview ({parsed.link_count} clickable):")
        preview = parsed.text
        for link in reversed(parsed.links):
            preview = (
                preview[: link.start]
                + f"[{link.label}]({link.url})"
                + preview[link.end :]
            )
        st.markdown(preview)
    else:
        st.caption(
            'Tip: wrap a label in quotes and put the URL in parentheses — '
            '"Minions" (https://youtube.com/...) — to make it clickable.'
        )

st.markdown("**Send to**")
col_players, col_team = st.columns(2)

with col_players:
    send_players = st.button(
        "Add to all player docs",
        type="primary",
        use_container_width=True,
        help="Appends to each player's private journal (Player Response).",
    )

with col_team:
    send_team = st.button(
        "Add to team shared doc",
        use_container_width=True,
        disabled=not has_team_doc,
        help=(
            "Appends once to the shared team doc (Team responses). "
            "Everyone on the roster can edit that doc."
            if has_team_doc
            else "Configure team_doc.doc_id in players.yaml first."
        ),
    )

if not has_team_doc:
    st.caption("Team shared doc button is disabled until `team_doc.doc_id` is set in config.")

st.markdown("**Sharing**")
col_sync_players, col_sync_team = st.columns(2)

with col_sync_players:
    sync_players = st.button(
        "Sync player doc sharing",
        use_container_width=True,
        help="Each private journal: coaches + that player only.",
    )

with col_sync_team:
    sync_team = st.button(
        "Sync team doc sharing",
        use_container_width=True,
        disabled=not has_team_doc,
        help=(
            "Shared team doc: coaches + all players as editors."
            if has_team_doc
            else "Configure team_doc.doc_id in players.yaml first."
        ),
    )

if send_players:
    if not prompt.strip():
        st.warning("Enter a prompt before sending.")
    else:
        with st.spinner("Updating player Google Docs…"):
            results = broadcast_prompt(team, prompt)
        ok = sum(1 for r in results if r.ok)
        fail = len(results) - ok
        if fail == 0:
            st.success(f"Prompt added to all {ok} player docs.")
        else:
            st.warning(f"Updated {ok} docs; {fail} failed.")
        for r in results:
            icon = "✅" if r.ok else "❌"
            st.write(f"{icon} **{r.player.name}** — {r.message}")

if send_team:
    if not prompt.strip():
        st.warning("Enter a prompt before sending.")
    elif not has_team_doc:
        st.warning("No team_doc.doc_id configured.")
    else:
        with st.spinner("Updating team Google Doc…"):
            result = append_prompt_to_team_doc(team, prompt)
        if result.ok:
            st.success(result.message)
        else:
            st.error(result.message)

if sync_players:
    with st.spinner("Updating player Drive permissions…"):
        results = sync_all_permissions(team)
    ok = sum(1 for r in results if r.ok)
    fail = len(results) - ok
    if fail == 0:
        st.success(f"Player sharing synced for all {ok} docs.")
    else:
        st.warning(f"Synced {ok} docs; {fail} failed.")
    for r in results:
        icon = "✅" if r.ok else "❌"
        st.write(f"{icon} **{r.player.name}** — {r.message}")

if sync_team:
    if not has_team_doc:
        st.warning("No team_doc.doc_id configured.")
    else:
        with st.spinner("Updating team Drive permissions…"):
            result = sync_team_doc_permissions(team)
        if result.ok:
            st.success(result.message)
        else:
            st.error(result.message)
