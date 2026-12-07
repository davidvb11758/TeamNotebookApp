# Coach Notebook: Setup (head coach)

How to set up and maintain the web version of Coach Notebook, which runs on Google Apps Script. Nothing is installed on anyone's computer.

The other coaches don't need this file. Give them the **Coach Notebook: Coach Guide** and the app link.

## What it is made of

| Piece | Purpose |
|---|---|
| A Google Sheet | The coach list, player list, team doc and send log |
| Apps Script attached to the Sheet | [apps-script/Code.gs](apps-script/Code.gs) and [apps-script/Index.html](apps-script/Index.html) |
| A web app link (ends in `/exec`) | What coaches open |
| One Google Doc per player, plus an optional team doc | The notebooks |

Own the Sheet and all the docs with one Google account.

## First-time setup

Skip this section if the web app already works.

### 1. Create the Sheet and script

1. Create a Google Sheet, then choose **Extensions → Apps Script**.
2. Click **Untitled project** and rename it `Coach Notebook`.
3. Replace everything in `Code.gs` with the contents of `apps-script/Code.gs`.
4. Click **+** next to Files, choose **HTML** and name it `Index` (capital I; don't type `.html`). Replace its contents with `apps-script/Index.html`.
5. Next to **Services**, click **+**, choose **Drive API**, keep version **v3** and the name `Drive`, then click **Add**.
6. Save.

### 2. Authorize and create the tabs

1. In the function menu, choose `setupSheet` and click **Run**.
2. Approve the permissions, ticking **Select all**. If Google says it hasn't verified the app, click **Advanced**, then **Go to … (unsafe)**.

### 3. Fill in the Sheet

The script reads columns by position, so don't reorder them or rename the tabs.

| Tab | Columns | Notes |
|---|---|---|
| **Coaches** | Name, Email | Each coach's Google sign-in address |
| **Players** | Name, Phone, Email, Doc ID | Phone is optional. Doc ID can be the doc's full web address. |
| **Settings** | Setting, Value | Put the team doc next to `Team Doc ID`, or leave it blank |
| **Sent log** | Filled in automatically | |

Each player needs their own doc.

### 4. Publish the web app

1. Choose **Deploy → New deployment**, click the gear and choose **Web app**.
2. Set **Execute as** to **User accessing the web app**.
3. Set **Who has access** to **Anyone with Google account**.
4. Click **Deploy** and copy the link ending in `/exec`.

### 5. Test before using real journals

Use blank test docs and your own spare email addresses.

- [ ] Send to player docs. Check the layout, the **Player Response** space and a link.
- [ ] Send to the team doc. It should end with **Team responses**.
- [ ] Share a test doc by hand with an address that isn't on any list. **Sync player doc sharing** should offer to `REMOVE` it.
- [ ] Apply, check the doc's **Share** window, then sync again. It should say sharing is already correct.
- [ ] Repeat for **Sync team doc sharing**.

Then replace the test rows with your real players and run both syncs, reading each preview first.

## Add a coach

1. Add their name and Google address to the **Coaches** tab.
2. Share the **Sheet** with them as **Editor**. The syncs don't do this.
3. Run both sync buttons and apply. This gives them the player docs and team doc.
4. Share any Drive files you link in prompts.
5. Paste the app link into the Coach Guide, then send them the guide.

## Remove a coach

1. Delete their row from the **Coaches** tab.
2. Remove their access to the **Sheet**.
3. Run both sync buttons and apply.
4. Remove their access to any linked Drive files.

If they own any of the docs, transfer ownership first, because sync never removes an owner.

## Player changes

| Change | What to do |
|---|---|
| New player | Create their doc, add a row, run both syncs |
| New email address | Update the row, run both syncs |
| Player leaves | Delete their row, run the team sync, and remove their access to their old journal by hand |

## Update the code

1. Paste the new contents into `Code.gs` and `Index.html`. Replace **both** whole files, then save.
2. Choose **Deploy → Manage deployments**, click the pencil, set **Version** to **New version**, and click **Deploy**.
3. Close and reopen the web app.

The link stays the same. If a new version breaks something, the same screen lets you switch back to an earlier one.

## Troubleshooting

| Problem | What to check |
|---|---|
| `No HTML file named Index was found` | The file must be named `Index`. Deploy a new version after fixing it. |
| Blank white page | `Index.html` may be empty. For one coach only, try a private window. |
| `This account is not on the Coaches tab` | **Execute as** must be **User accessing the web app**, and the coach must tick all permissions. |
| `You do not have permission to call …` | Delete the project's connection at [myaccount.google.com/connections](https://myaccount.google.com/connections), then authorize again with **Select all**. |
| `Add the Drive API service` | Add it under **Services**, then deploy a new version. |
| Stuck on "Sending…" | Check **Executions** in the script editor, and replace both code files. |
| A change to the code has no effect | Deploy a **New version**. Saving isn't enough. |

Changes to the Sheet take effect when the web page is reloaded; no deployment is needed.

## Not included

The web app doesn't share Drive files linked in a prompt. Share them by hand.

The original Python app is still in the `app` folder; [README.md](README.md) describes it. It keeps its own roster in `config/players.yaml`, so avoid using its sync buttons once the Sheet is your master list.
