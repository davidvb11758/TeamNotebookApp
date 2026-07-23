"""OAuth helpers for Google Docs / Drive access."""

from __future__ import annotations

import os
from pathlib import Path

from google.auth.exceptions import RefreshError
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

# documents: read/write Google Docs
# drive: manage sharing so each doc is limited to coach + that player
SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
]

APP_DIR = Path(__file__).resolve().parent
CREDENTIALS_PATH = APP_DIR / "credentials.json"
TOKEN_PATH = APP_DIR / "token.json"


def get_credentials() -> Credentials:
    """Return valid user credentials, refreshing or prompting login as needed."""
    if not CREDENTIALS_PATH.exists():
        raise FileNotFoundError(
            f"Missing {CREDENTIALS_PATH.name}. Download OAuth Desktop client "
            "credentials from Google Cloud Console and save as app/credentials.json."
        )

    creds: Credentials | None = None
    if TOKEN_PATH.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)

    def _has_required_scopes(c: Credentials) -> bool:
        granted = set(c.scopes or [])
        return set(SCOPES).issubset(granted)

    if creds and creds.valid and _has_required_scopes(creds):
        return creds

    if (
        creds
        and creds.expired
        and creds.refresh_token
        and _has_required_scopes(creds)
    ):
        try:
            creds.refresh(Request())
            TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
            return creds
        except RefreshError:
            creds = None

    # Re-auth when scopes changed, token missing, or refresh failed
    if TOKEN_PATH.exists():
        TOKEN_PATH.unlink()

    flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_PATH), SCOPES)
    try:
        creds = flow.run_local_server(
            port=0,
            access_type="offline",
            prompt="consent",
        )
    except Exception as exc:
        msg = str(exc)
        if "access_denied" in msg or "has not completed the Google verification process" in msg:
            raise SystemExit(
                "\nGoogle OAuth blocked this account.\n"
                "In Google Cloud Console → APIs & Services → OAuth consent screen:\n"
                "  1) Keep the app in Testing\n"
                "  2) Add your Google account as a Test user\n"
                "  3) Sign in with that same account when the browser opens\n"
            ) from exc
        raise

    TOKEN_PATH.write_text(creds.to_json(), encoding="utf-8")
    return creds


def ensure_authenticated() -> Credentials:
    """Convenience wrapper used by CLI / UI entry points."""
    return get_credentials()


if __name__ == "__main__":
    ensure_authenticated()
    print("Authentication successful. Token saved to token.json")
