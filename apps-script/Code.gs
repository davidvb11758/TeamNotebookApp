/**
 * Coach Notebook: adds prompts to player docs or a team doc, and syncs sharing.
 *
 * Bound to a Google Sheet that holds the coach and player lists.
 * Needs the advanced "Drive API" service (v3), added under Services.
 * Not included: sharing of Drive files linked in a prompt.
 *
 * Functions ending in "_" are private: the web page cannot call them.
 */

var COACHES_TAB = 'Coaches';
var PLAYERS_TAB = 'Players';
var LOG_TAB = 'Sent log';
var SETTINGS_TAB = 'Settings';
var TEAM_SETTING = 'Team Doc ID';
var LINK_COLOR = '#0f54cc';

/** Run once from the script editor to create the tabs. Safe to run again. */
function setupSheet() {
  // Asks again for any permission left unticked on Google's consent screen.
  ScriptApp.requireAllScopes(ScriptApp.AuthMode.FULL);
  var book = SpreadsheetApp.getActiveSpreadsheet();
  var coaches = ensureTab_(book, COACHES_TAB, ['Name', 'Email']);
  ensureTab_(book, PLAYERS_TAB, ['Name', 'Phone', 'Email', 'Doc ID']);
  ensureTab_(book, LOG_TAB, ['When', 'Coach', 'Prompt', 'Destination', 'Result']);
  if (coaches.getLastRow() < 2) {
    coaches.appendRow(['', Session.getActiveUser().getEmail()]);
  }
  var settings = ensureTab_(book, SETTINGS_TAB, ['Setting', 'Value']);
  if (settings.getLastRow() < 2) {
    settings.appendRow([TEAM_SETTING, '']);
  }
}

/** Serves the web page. */
function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('Coach Notebook')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

/** Data the page shows when it opens. */
function getPageData() {
  var email = requireCoach_();
  var teamDocId = readTeamDocId_();
  return {
    coach: email,
    players: readPlayers_().map(function (p) {
      return { name: p.name, url: docUrl_(p.docId) };
    }),
    hasTeamDoc: teamDocId !== '',
    teamDocUrl: teamDocId ? docUrl_(teamDocId) : ''
  };
}

/** Adds the prompt to every player's doc and records it in the log. */
function sendToPlayers(prompt) {
  var coach = requireCoach_();
  return send_(coach, prompt, readPlayers_(), 'Player docs', 'Player Response');
}

/** Adds the prompt once to the shared team doc. */
function sendToTeam(prompt) {
  var coach = requireCoach_();
  var team = [{ name: 'Team shared doc', docId: requireTeamDocId_() }];
  return send_(coach, prompt, team, 'Team doc', 'Team responses');
}

/** Lists the sharing changes a sync would make. Changes nothing. */
function previewSync(kind) {
  requireCoach_();
  var plan = buildPlan_(kind);
  return {
    fingerprint: fingerprint_(plan),
    changeCount: plan.reduce(function (n, doc) { return n + doc.changes.length; }, 0),
    docs: plan.map(function (doc) {
      return {
        name: doc.name,
        error: doc.error,
        notes: doc.notes,
        changes: doc.changes.map(function (c) { return c.text; })
      };
    })
  };
}

/** Makes the changes, but only if they still match what was previewed. */
function applySync(kind, fingerprint) {
  var coach = requireCoach_();
  return withLock_(function () {
    var plan = buildPlan_(kind);
    if (fingerprint_(plan) !== fingerprint) {
      throw new Error('Sharing or the Sheet changed since the preview. Check the changes again.');
    }
    var results = [];
    plan.forEach(function (doc) {
      if (doc.error) {
        results.push({ name: doc.name, ok: false, message: doc.error });
      }
      doc.changes.forEach(function (change) {
        try {
          applyChange_(doc.docId, change);
          results.push({ name: doc.name, ok: true, message: change.text });
        } catch (err) {
          results.push({ name: doc.name, ok: false, message: change.text + ': ' + err.message });
        }
      });
    });
    var done = results.filter(function (r) { return r.ok; }).length;
    log_(coach, '', kind === 'team' ? 'Team sharing' : 'Player sharing',
      done + ' done, ' + (results.length - done) + ' failed');
    return { results: results };
  });
}

function send_(coach, prompt, targets, destination, responseLabel) {
  var parsed = parsePromptLinks_(String(prompt || ''));
  if (!parsed.text) {
    throw new Error('Enter a prompt before sending.');
  }
  return withLock_(function () {
    var day = Utilities.formatDate(new Date(), Session.getScriptTimeZone(), 'MM-dd-yyyy');
    var results = targets.map(function (target) {
      try {
        appendPrompt_(target.docId, parsed, day, responseLabel);
        return { name: target.name, ok: true, message: 'Prompt added' };
      } catch (err) {
        return { name: target.name, ok: false, message: err.message };
      }
    });
    var added = results.filter(function (r) { return r.ok; }).length;
    log_(coach, String(prompt), destination, added + ' of ' + results.length + ' added');
    return { linkCount: parsed.links.length, results: results };
  });
}

/** Stops two coaches from changing docs at the same moment. */
function withLock_(work) {
  var lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    return work();
  } finally {
    lock.releaseLock();
  }
}

function ensureTab_(book, name, headers) {
  var tab = book.getSheetByName(name);
  if (!tab) {
    tab = book.insertSheet(name);
    tab.appendRow(headers);
    tab.setFrozenRows(1);
  }
  return tab;
}

/** Rows below the header, as trimmed strings, skipping blank rows. */
function readRows_(tabName) {
  var tab = SpreadsheetApp.getActiveSpreadsheet().getSheetByName(tabName);
  if (!tab) {
    throw new Error('Missing the "' + tabName + '" tab. Run setupSheet first.');
  }
  return tab.getDataRange().getValues().slice(1)
    .map(function (row) {
      return row.map(function (cell) { return String(cell).trim(); });
    })
    .filter(function (row) { return row.join('') !== ''; });
}

function requireCoach_() {
  var email = Session.getActiveUser().getEmail().toLowerCase();
  var listed = readRows_(COACHES_TAB).some(function (row) {
    return (row[1] || '').toLowerCase() === email;
  });
  if (!email || !listed) {
    throw new Error((email || 'This account') + ' is not on the Coaches tab.');
  }
  return email;
}

/** Checks every row before anything is sent, so a typo cannot half-send. */
function readPlayers_() {
  var usedBy = {};
  var teamDocId = readTeamDocId_();
  if (teamDocId) {
    usedBy[teamDocId] = 'the team doc';
  }
  var players = readRows_(PLAYERS_TAB).map(function (row) {
    var player = { name: row[0], email: row[2] || '', docId: toDocId_(row[3] || '') };
    if (!player.name || !player.docId) {
      throw new Error('Every row on the Players tab needs a Name and a Doc ID.');
    }
    // A shared journal would expose one player's writing to another.
    if (usedBy[player.docId]) {
      throw new Error(player.name + ' has the same doc as ' + usedBy[player.docId] + '.');
    }
    usedBy[player.docId] = player.name;
    return player;
  });
  if (!players.length) {
    throw new Error('Add at least one player to the Players tab.');
  }
  return players;
}

/** Blank if there is no team doc. */
function readTeamDocId_() {
  if (!SpreadsheetApp.getActiveSpreadsheet().getSheetByName(SETTINGS_TAB)) {
    return '';
  }
  var row = readRows_(SETTINGS_TAB).filter(function (r) {
    return r[0].toLowerCase() === TEAM_SETTING.toLowerCase();
  })[0];
  return row ? toDocId_(row[1] || '') : '';
}

function requireTeamDocId_() {
  var id = readTeamDocId_();
  if (!id) {
    throw new Error('Add the team doc to the Settings tab first.');
  }
  return id;
}

/**
 * Works out the sharing changes for 'players' or 'team'.
 * Same rules as app/docs_service.py.
 */
function buildPlan_(kind) {
  if (typeof Drive === 'undefined') {
    throw new Error('Add the Drive API service in the Apps Script editor first.');
  }
  var coaches = readRows_(COACHES_TAB)
    .map(function (row) { return row[1] || ''; })
    .filter(function (email) { return email !== ''; });
  var players = readPlayers_();
  // One bad address could remove the right person, so check them all first.
  coaches.concat(players.map(function (p) { return p.email; })).forEach(function (email) {
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) {
      throw new Error('Fix the Sheet first: every coach and player needs a valid email.');
    }
  });

  var coachMessage = 'You have been given coach access to a team notebook.';
  function wantedAccess(playerList, playerMessage) {
    var wanted = {};
    coaches.forEach(function (email) {
      wanted[email.toLowerCase()] = { email: email, message: coachMessage };
    });
    playerList.forEach(function (p) {
      var key = p.email.toLowerCase();
      if (!wanted[key]) {
        wanted[key] = { email: p.email, message: playerMessage(p) };
      }
    });
    return wanted;
  }

  if (kind === 'players') {
    return players.map(function (player) {
      return planDoc_(player.name, player.docId, wantedAccess([player], function () {
        return 'Your coach shared a private reflection notebook with you (' + player.name +
          '). Only you and your coaching staff have access.';
      }));
    });
  }
  if (kind === 'team') {
    return [planDoc_('Team shared doc', requireTeamDocId_(), wantedAccess(players, function () {
      return 'Your coach shared a team notebook where everyone can contribute. ' +
        'You and your teammates can edit this document.';
    }))];
  }
  throw new Error('Unknown sync type.');
}

function planDoc_(name, docId, wanted) {
  var doc = { name: name, docId: docId, error: '', notes: [], changes: [] };
  var permissions;
  try {
    permissions = listPermissions_(docId);
  } catch (err) {
    doc.error = 'Could not read sharing: ' + err.message;
    return doc;
  }

  var present = {};
  permissions.forEach(function (p) {
    if (p.deleted) {
      return;
    }
    var email = (p.emailAddress || '').toLowerCase();
    if (p.type === 'user' && email) {
      present[email] = true;
    }
    if (p.role === 'owner') {
      return;
    }
    if (p.type === 'anyone' || p.type === 'domain') {
      doc.changes.push({
        type: 'remove',
        permissionId: p.id,
        text: p.type === 'anyone'
          ? 'Turn off "anyone with the link" access'
          : 'Turn off organization-wide access'
      });
    } else if (p.type === 'group') {
      doc.notes.push('Group ' + email + ' keeps access (sync does not change groups)');
    } else if (p.type === 'user' && email) {
      if (!wanted[email]) {
        doc.changes.push({ type: 'remove', permissionId: p.id, text: 'REMOVE ' + email });
      } else if (p.role === 'reader' || p.role === 'commenter') {
        doc.changes.push({ type: 'upgrade', permissionId: p.id, text: 'Make ' + email + ' an editor' });
      }
    }
  });

  Object.keys(wanted).forEach(function (key) {
    if (!present[key]) {
      doc.changes.push({
        type: 'add',
        email: wanted[key].email,
        message: wanted[key].message,
        text: 'Add ' + wanted[key].email + ' as editor (sends an email)'
      });
    }
  });

  // Additions first, removals last; a fixed order keeps the fingerprint stable.
  var order = { add: 0, upgrade: 1, remove: 2 };
  doc.changes.sort(function (a, b) {
    return order[a.type] - order[b.type] || a.text.localeCompare(b.text);
  });
  return doc;
}

function listPermissions_(docId) {
  var all = [];
  var pageToken = null;
  do {
    var options = {
      fields: 'nextPageToken,permissions(id,type,role,emailAddress,deleted)',
      supportsAllDrives: true
    };
    if (pageToken) {
      options.pageToken = pageToken;
    }
    var page = Drive.Permissions.list(docId, options);
    all = all.concat(page.permissions || []);
    pageToken = page.nextPageToken;
  } while (pageToken);
  return all;
}

function applyChange_(docId, change) {
  if (change.type === 'add') {
    Drive.Permissions.create(
      { type: 'user', role: 'writer', emailAddress: change.email },
      docId,
      { sendNotificationEmail: true, emailMessage: change.message, supportsAllDrives: true }
    );
  } else if (change.type === 'upgrade') {
    Drive.Permissions.update({ role: 'writer' }, docId, change.permissionId, { supportsAllDrives: true });
  } else {
    Drive.Permissions.remove(docId, change.permissionId, { supportsAllDrives: true });
  }
}

function fingerprint_(plan) {
  return JSON.stringify(plan.map(function (doc) {
    return [doc.docId, doc.error, doc.changes.map(function (c) { return c.text; })];
  }));
}

/** Accepts either a bare doc ID or the doc's full web address. */
function toDocId_(value) {
  var match = value.match(/\/d\/([A-Za-z0-9_-]+)/);
  return match ? match[1] : value;
}

function docUrl_(docId) {
  return 'https://docs.google.com/document/d/' + encodeURIComponent(docId) + '/edit';
}

/**
 * Turns "Label" (url) and [Label](url) into plain labels plus link ranges.
 * Same rules as app/link_markup.py.
 */
function parsePromptLinks_(prompt) {
  var source = prompt
    .replace(/\r\n?/g, '\n')
    .replace(/[“”«»]/g, '"')
    .replace(/[‘’]/g, "'")
    .replace(/[–—]/g, '-')
    .trim();

  var matches = [];
  [
    /"([^"]+)"\s*\(\s*(https?:\/\/[^)\s]+)\s*\)/gi,
    /\[([^\]]+)\]\(\s*(https?:\/\/[^)\s]+)\s*\)/gi
  ].forEach(function (pattern) {
    var match;
    while ((match = pattern.exec(source)) !== null) {
      matches.push(match);
    }
  });
  matches.sort(function (a, b) { return a.index - b.index; });

  var text = '';
  var links = [];
  var cursor = 0;
  matches.forEach(function (match) {
    if (match.index < cursor) {
      return; // overlaps a link already handled
    }
    text += source.slice(cursor, match.index);
    cursor = match.index + match[0].length;
    var label = match[1].trim();
    var url = match[2].replace(/[.,;]+$/, '');
    if (!label || !url) {
      text += match[0];
      return;
    }
    links.push({ start: text.length, end: text.length + label.length, url: url });
    text += label;
  });
  text += source.slice(cursor);
  return { text: text, links: links };
}

/** Appends the dated prompt block to the end of one doc. */
function appendPrompt_(docId, parsed, day, responseLabel) {
  var doc = DocumentApp.openById(docId);
  var body = doc.getBody();
  var rule = '────────────────────────';

  function addLine(line) {
    var paragraph = body.appendParagraph(line);
    paragraph.setHeading(DocumentApp.ParagraphHeading.NORMAL);
    return paragraph;
  }

  ['', rule, 'Coach added — ' + day, rule].forEach(addLine);

  var lineStart = 0;
  parsed.text.split('\n').forEach(function (line) {
    var paragraph = addLine(line);
    var lineEnd = lineStart + line.length;
    parsed.links.forEach(function (link) {
      var from = Math.max(link.start, lineStart) - lineStart;
      var to = Math.min(link.end, lineEnd) - lineStart - 1; // inclusive
      if (from <= to) {
        paragraph.editAsText()
          .setLinkUrl(from, to, link.url)
          .setUnderline(from, to, true)
          .setForegroundColor(from, to, LINK_COLOR);
      }
    });
    lineStart = lineEnd + 1;
  });

  ['', responseLabel + ':', ''].forEach(addLine);
  doc.saveAndClose();
}

function log_(coach, prompt, destination, result) {
  // A leading apostrophe stops the Sheet treating the prompt as a formula.
  var safePrompt = /^[=+\-@]/.test(prompt) ? "'" + prompt : prompt;
  SpreadsheetApp.getActiveSpreadsheet().getSheetByName(LOG_TAB).appendRow([
    new Date(), coach, safePrompt, destination, result
  ]);
}
