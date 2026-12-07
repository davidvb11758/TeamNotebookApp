# Coach Notebook App

Python desktop/web app for coaches who keep one private Google Doc per player, plus an optional shared team Google Doc. Enter a prompt once; send it to every private journal and/or the shared team notebook.

## What it does

- Reads a roster from `config/players.yaml` (name, phone, email, Google Doc ID)
- Optional `team_doc.doc_id` for one shared notebook the whole team can edit
- Signs in with your Google account via OAuth (Google Cloud project)
- Appends a dated coach prompt to private journals (**Player Response**) or the team doc (**Team responses**)
- Syncs Drive sharing: private docs = coaches + that player; team doc = coaches + all players as editors
- Supports several coaches, each signing in with their own Google account

## 1. Google Cloud setup

1. Open [Google Cloud Console](https://console.cloud.google.com/) and select (or create) a project.
2. Enable APIs:
   - **Google Docs API**
   - **Google Drive API**
3. **APIs & Services → OAuth consent screen**
   - User type: External
   - App in **Testing**
   - Add your coach Google account as a **Test user**
4. **APIs & Services → Credentials → Create credentials → OAuth client ID**
   - Application type: **Desktop app**
   - Download the JSON and save it as `app/credentials.json`
5. Create one Google Doc per player (you as owner). Copy each doc ID from the URL:

   `https://docs.google.com/document/d/`**`DOC_ID_HERE`**`/edit`

6. (Optional) Create one shared Google Doc for team questions (e.g. “Team Notebook”) and copy its ID for `team_doc`.

## 2. Install & configure

```powershell
cd C:\9-personal\david\TeamNotebookApp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy config\players.yaml.example config\players.yaml
```

Edit `config/players.yaml`:

```yaml
coaches:
  - head-coach@gmail.com
  - assistant-coach@gmail.com

team_doc:
  doc_id: "shared_team_doc_id"   # optional

players:
  - name: Alex Rivera
    phone: "+1-555-0101"
    email: alex@example.com
    doc_id: "the_real_doc_id"
```

## 3. Sign in once, then run the app

```powershell
# First-time / re-auth (opens browser; use the coach Google account)
python app\auth.py

# Coach UI
streamlit run app\coach_app.py
```

In the UI:

1. Enter a question/prompt
2. Choose a destination:
   - **Add to all player docs** — private journals
   - **Add to team shared doc** — one shared notebook (requires `team_doc`)
3. Sharing (once per roster change):
   - **Sync player doc sharing** — each journal: coaches + that player only
   - **Sync team doc sharing** — team doc: coaches + every player as editor

### When to use which doc

| Destination | Example |
|-------------|---------|
| Player docs | Individual film reflection, personal goals |
| Team shared doc | “What should be one of our core values?” |

### Clickable links in prompts

Use `"label" (url)` anywhere in the paragraph:

```text
Watch the following video on "Minions" (https://www.youtube.com/watch?v=zY6BPaYmmu0).
Review this "scouting PDF" (https://drive.google.com/file/d/FILE_ID/view).
```

Players see the label as a blue hyperlink (YouTube, Drive images, Drive PDFs). Drive files linked this way are shared with each player as Viewer when you send the prompt.

## Privacy model

**Private journals**

| Who | Access |
|-----|--------|
| Doc owner | Full access |
| Every coach in config | Editor |
| Matching player email from config | Editor |
| Everyone else | No access after player sharing sync |

**Team shared doc**

| Who | Access |
|-----|--------|
| Doc owner | Full access |
| Every coach in config | Editor (after team sharing sync) |
| Every player email on the roster | Editor (after team sharing sync) |

## Multiple coaches

- List every coach under `coaches:` in `config/players.yaml`. The older `coach.email` entry still works and is merged into the list.
- Each coach runs the app on their own computer and signs in with their own account. Never copy `app/token.json` between computers.
- Add each coach as a **Test user** in Google Cloud, and give each one edit access to every doc (the owner can do this by running both syncs).
- Keep `players.yaml` identical for all coaches. A sync from an out-of-date copy removes anyone it doesn't list.

## Project layout

```
app/
  auth.py            # OAuth + token.json
  config_loader.py   # players.yaml
  docs_service.py    # Docs append + Drive permissions
  coach_app.py       # Streamlit UI
  credentials.json   # OAuth client (do not commit)
  token.json         # Saved login (do not commit)
config/
  players.yaml       # Your roster (do not commit if it has real PII)
  players.yaml.example
```

## Notes

- If you previously authenticated with older scopes, delete `app/token.json` and run `python app\auth.py` again.
- The OAuth account must own (or have edit rights on) every doc listed in the config.
- Phone numbers are stored for your records only; Google sharing uses **email**.
- Restart Streamlit after code or config changes so the app reloads cleanly.
