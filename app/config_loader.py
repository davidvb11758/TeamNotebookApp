"""Load coach + player roster from YAML config."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CONFIG = ROOT / "config" / "players.yaml"


@dataclass(frozen=True)
class Player:
    name: str
    phone: str
    email: str
    doc_id: str


@dataclass(frozen=True)
class TeamConfig:
    coach_email: str
    players: list[Player]
    team_doc_id: str | None = None


def _validate_doc_id(doc_id: str, label: str) -> str:
    cleaned = doc_id.strip()
    if not cleaned:
        raise ValueError(f"{label} is required")
    if cleaned.startswith("REPLACE") or cleaned.startswith("PASTE") or cleaned.startswith("SHARED"):
        raise ValueError(
            f"{label} still has a placeholder doc_id. "
            "Paste the real Google Doc ID from the document URL."
        )
    return cleaned


def load_config(path: Path | str | None = None) -> TeamConfig:
    config_path = Path(path) if path else DEFAULT_CONFIG
    if not config_path.exists():
        example = config_path.with_suffix(".yaml.example")
        hint = (
            f"Copy {example.name} to {config_path.name} and fill in player details."
            if example.exists()
            else f"Create {config_path} with coach email and player list."
        )
        raise FileNotFoundError(f"Config not found: {config_path}\n{hint}")

    raw = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    coach = raw.get("coach") or {}
    coach_email = (coach.get("email") or "").strip()
    if not coach_email:
        raise ValueError("config.coach.email is required")

    team_doc_id: str | None = None
    team_doc = raw.get("team_doc") or {}
    raw_team_id = (team_doc.get("doc_id") or "").strip()
    if raw_team_id:
        team_doc_id = _validate_doc_id(raw_team_id, "team_doc.doc_id")

    players: list[Player] = []
    for i, row in enumerate(raw.get("players") or [], start=1):
        name = (row.get("name") or "").strip()
        phone = (row.get("phone") or "").strip()
        email = (row.get("email") or "").strip()
        doc_id = (row.get("doc_id") or "").strip()
        if not name or not email or not doc_id:
            raise ValueError(
                f"players[{i}] needs name, email, and doc_id "
                f"(got name={name!r}, email={email!r}, doc_id={doc_id!r})"
            )
        doc_id = _validate_doc_id(doc_id, f"players[{i}] ({name}) doc_id")
        players.append(Player(name=name, phone=phone, email=email, doc_id=doc_id))

    if not players:
        raise ValueError("config.players must list at least one player")

    return TeamConfig(
        coach_email=coach_email,
        players=players,
        team_doc_id=team_doc_id,
    )
