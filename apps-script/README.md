# Coach Notebook: Apps Script trial

A browser-only version of the app. It adds prompts to every player's doc or to a team doc, syncs sharing, and records each action in a log.

**Not included:** automatic sharing of Drive files linked in a prompt. Share those by hand. The Python app is unchanged.

**Use test docs only** until you have checked sending and both syncs. Don't list real player journals before then.

## Add the team doc and sync buttons (if you set up the earlier trial)

1. In the script editor, replace the contents of `Code.gs` and `Index.html` with the new [Code.gs](Code.gs) and [Index.html](Index.html). Save.
2. Next to **Services**, click **+**, choose **Drive API**, keep version **v3** and the name `Drive`, then click **Add**.
3. Choose `setupSheet` and click **Run**. Approve the new permission, ticking **Select all**. This adds a **Settings** tab.
4. On the **Settings** tab, put the team doc's ID or web address next to `Team Doc ID`. Leave it blank if you have no team doc.
5. On the **Players** tab, fill in every player's **Email**. The syncs need it.
6. Choose **Deploy → Manage deployments**, click the pencil, set **Version** to **New version**, and click **Deploy**.
7. Other coaches reopen the link and approve **all** permissions. If they get a permission error instead, they should delete the project's connection at [myaccount.google.com/connections](https://myaccount.google.com/connections) and reopen the link.

If something breaks, **Manage deployments** also lets you switch back to the earlier version.

## Using the sync buttons

Click a sync button to see the planned changes. Nothing changes until you click **Apply these changes**. Read every `REMOVE` line first.

- **Player sync:** each journal is limited to the coaches and that player.
- **Team sync:** the team doc is shared with the coaches and all players.
- Both turn off "anyone with the link" access and keep the doc's owner. Google Group access is listed but left alone.
- Neither one shares the Sheet. Share that with new coaches by hand, and never with players.

## Set up (you, once)

1. Create two blank Google Docs, for two pretend players.
2. Create a new Google Sheet named `Coach Notebook (trial)`.
3. In the Sheet, choose **Extensions → Apps Script**.
4. Replace everything in `Code.gs` with the contents of [Code.gs](Code.gs). Next to **Services**, click **+** and add **Drive API** (version **v3**, name `Drive`).
5. Click **+** next to Files, choose **HTML**, name it `Index`, and replace its contents with [Index.html](Index.html).
6. Click **Save**. In the function menu at the top, choose `setupSheet`, then click **Run**.
7. Approve the permissions, ticking **Select all**. If one is left unticked, sending fails with `You do not have permission to call …`. If Google says it hasn't verified the app, click **Advanced**, then **Go to … (unsafe)**. The warning appears because this is your own unreviewed script.
8. In the Sheet, fill in the **Players** tab: a name, email and Doc ID (or the doc's full web address) for each test doc. Phone can stay blank. For a team doc, add it next to `Team Doc ID` on the **Settings** tab.

## Publish the web page

1. In the script editor, choose **Deploy → New deployment**.
2. Click the gear and choose **Web app**.
3. Set **Execute as** to **User accessing the web app**. This matters: each coach then acts as themselves.
4. Set **Who has access** to **Anyone with Google account**. Only people on the Coaches tab can use it.
5. Click **Deploy** and copy the web app link.

## Add one coach

1. Add their name and email to the **Coaches** tab.
2. Share the Sheet and both test docs with them as **Editor**.
3. Send them the web app link.

All the coach does is open the link, approve **all** the permissions once, type a prompt and click the button.

## What to check

- [ ] You can send a prompt, and it appears at the end of both test docs
- [ ] The layout looks right, including the **Player Response** space
- [ ] A link such as `Watch "this video" (https://www.youtube.com/watch?v=zY6BPaYmmu0).` is clickable
- [ ] Text after a link is not also blue or underlined
- [ ] The **Sent log** tab shows who sent it
- [ ] The other coach can do the same without your help
- [ ] It works on a phone
- [ ] It still works after more than a week without a new sign-in
- [ ] A prompt sent to the team doc ends with **Team responses**
- [ ] Each sync preview lists only changes you expect
- [ ] After applying, the doc's **Share** window is correct, and a second preview says sharing is already correct

## If something goes wrong

| Problem | What to try |
|---|---|
| "Sorry, unable to open the file" | Open the link in a private window signed in to only the coach's Google account. |
| "… is not on the Coaches tab" | Check the spelling of that email on the Coaches tab. |
| A permission error when the page loads | Check that the Sheet is shared with that coach as Editor. |
| "This account is not on the Coaches tab" | Check **Execute as** is **User accessing the web app**, and that the coach ticked all permissions. |
| "Add the Drive API service" | Add **Drive API** under **Services**, then deploy a new version. |
| One player shows ❌ | Check the Doc ID, and that the coach can edit that doc. |

## After changing the code

Paste in the new code and save. Then choose **Deploy → Manage deployments**, click the pencil, set **Version** to **New version**, and click **Deploy**. The link stays the same.
