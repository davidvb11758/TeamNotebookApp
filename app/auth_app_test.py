"""One-time Google sign-in (opens a browser). Run if Streamlit auth fails."""

from auth import ensure_authenticated

if __name__ == "__main__":
    ensure_authenticated()
    print()
    print("Authentication successful!")
    print("Access token saved to token.json")
