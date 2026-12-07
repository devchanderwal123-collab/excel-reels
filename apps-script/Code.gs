/**
 * Excel Reels - Approval + Instagram Auto Upload
 * ------------------------------------------------
 * Flow: GitHub Actions pushes the daily reel (queue.json) ->
 *       checkQueue() (every 10 min) emails you a review link ->
 *       you open the review page, watch the reel, click Approve ->
 *       PUBLISH_MODE 'MAKE': reel is sent to a Make.com scenario, which posts it
 *                            and calls back doPost() with the result.
 *       PUBLISH_MODE 'API' : posted directly via Instagram API (needs a Meta developer app).
 *
 *       PUBLISH_MODE 'MANUAL': review page gives Download video + Copy caption; you post in the
 *                            Instagram app and click "Mark as Posted".
 *
 * One-time setup (MANUAL mode): fill SHEET_ID, PAGES_BASE, APPROVER_EMAIL, run setup(),
 * Deploy as Web app (Execute as: Me, Access: Anyone). Nothing else needed.
 *
 * One-time setup (MAKE mode): fill CONFIG, run setup(), Deploy as Web app
 * (Execute as: Me, Access: Anyone), then paste the web app URL into Make (see README).
 */

var CONFIG = {
  SHEET_ID: 'PASTE_GOOGLE_SHEET_ID_HERE',
  SHEET_NAME: 'Reels',
  PAGES_BASE: 'https://YOUR_GITHUB_USERNAME.github.io/excel-reels/',
  APPROVER_EMAIL: 'chauhansatyamsilika@gmail.com',
  WEBAPP_URL: 'PASTE_WEB_APP_URL_ENDING_IN_/exec',  // Deploy > Manage deployments > Web app URL
  SKIP_IDS_BEFORE: '',                          // e.g. '2026-12-07-pm': reels with an older id are never emailed (use when moving to a new sheet)
  MAX_EMAILS_PER_RUN: 2,                        // safety cap so a bug can never flood the inbox
  PUBLISH_MODE: 'MANUAL',                       // 'MANUAL' (you post yourself), 'MAKE' or 'API'
  MAKE_WEBHOOK_URL: 'PASTE_MAKE_WEBHOOK_URL_HERE',
  MAKE_TIMEOUT_MINUTES: 30,                     // no reply from Make by then = Failed
  IG_API_VERSION: 'v25.0',
  IG_HOST: 'graph.facebook.com',                // 'graph.facebook.com' = token from "API setup with Unified login"; 'graph.instagram.com' = old Instagram-login token
  POLL_SECONDS: 10,
  POLL_MAX_TRIES: 30
};

var HEADERS = ['ID', 'Tip No', 'Topic', 'Video URL', 'Caption', 'Status',
               'Emailed At', 'Action At', 'IG Media ID', 'Permalink', 'Error'];
var COL = { ID: 1, TIP: 2, TOPIC: 3, VIDEO: 4, CAPTION: 5, STATUS: 6,
            EMAILED: 7, ACTION: 8, MEDIA: 9, LINK: 10, ERROR: 11 };

/* ============================== ONE-TIME SETUP ============================== */

/** Paste your token + IG user id below, run once, then clear them from the code. */
function saveInstagramCredentials() {
  var token = 'PASTE_LONG_LIVED_INSTAGRAM_TOKEN_HERE';
  var igUserId = 'PASTE_INSTAGRAM_USER_ID_HERE';
  var p = PropertiesService.getScriptProperties();
  p.setProperty('IG_ACCESS_TOKEN', token);
  p.setProperty('IG_USER_ID', igUserId);
  p.setProperty('TOKEN_SAVED_AT', new Date().toISOString());
  Logger.log('Saved. Now run testInstagramConnection().');
}

function setup() {
  var sh = getSheet_();
  if (sh.getLastRow() === 0) {
    sh.appendRow(HEADERS);
    sh.getRange(1, 1, 1, HEADERS.length).setFontWeight('bold').setBackground('#107C41').setFontColor('#FFFFFF');
    sh.setFrozenRows(1);
  }
  var p = PropertiesService.getScriptProperties();
  if (!p.getProperty('APPROVE_SECRET')) {
    p.setProperty('APPROVE_SECRET', Utilities.getUuid().replace(/-/g, ''));
  }
  var triggers = ScriptApp.getProjectTriggers();
  for (var i = 0; i < triggers.length; i++) {
    var fn = triggers[i].getHandlerFunction();
    if (fn === 'checkQueue' || fn === 'refreshIgToken') ScriptApp.deleteTrigger(triggers[i]);
  }
  ScriptApp.newTrigger('checkQueue').timeBased().everyMinutes(10).create();
  if (CONFIG.PUBLISH_MODE === 'API') {
    ScriptApp.newTrigger('refreshIgToken').timeBased().onWeekDay(ScriptApp.WeekDay.SUNDAY).atHour(3).create();
  }
  Logger.log('Setup done. Mode: ' + CONFIG.PUBLISH_MODE + '. Web app URL (after deploying): ' + ScriptApp.getService().getUrl());
}

function testInstagramConnection() {
  var p = PropertiesService.getScriptProperties();
  var token = encodeURIComponent(p.getProperty('IG_ACCESS_TOKEN'));
  if (CONFIG.IG_HOST === 'graph.instagram.com') {
    var res = igFetch_(igApi_() + 'me?fields=user_id,username&access_token=' + token, { method: 'get' });
    Logger.log('Connected as @' + res.username + ' (user_id ' + res.user_id + ')');
    if (String(res.user_id) !== String(p.getProperty('IG_USER_ID'))) {
      Logger.log('NOTE: IG_USER_ID saved differs from user_id returned. Saving returned user_id.');
      p.setProperty('IG_USER_ID', String(res.user_id));
    }
    return;
  }
  var r2 = igFetch_(igApi_() + p.getProperty('IG_USER_ID') + '?fields=id,username&access_token=' + token, { method: 'get' });
  Logger.log('Connected as @' + r2.username + ' (id ' + r2.id + ')');
}

function igApi_() {
  return 'https://' + CONFIG.IG_HOST + '/' + CONFIG.IG_API_VERSION + '/';
}

/* ============================== QUEUE -> EMAIL ============================== */

function checkQueue() {
  checkMakeTimeouts_();
  var res = UrlFetchApp.fetch(CONFIG.PAGES_BASE + 'queue.json?t=' + new Date().getTime(), { muteHttpExceptions: true });
  if (res.getResponseCode() !== 200) {
    Logger.log('queue.json not reachable: HTTP ' + res.getResponseCode());
    return;
  }
  var queue = JSON.parse(res.getContentText());
  var items = queue.items || [];
  var sh = getSheet_();
  var known = {};
  var last = sh.getLastRow();
  if (last > 1) {
    var ids = sh.getRange(2, COL.ID, last - 1, 1).getValues();
    for (var i = 0; i < ids.length; i++) known[idStr_(ids[i][0])] = true;
  }
  var sent = 0;
  for (var j = 0; j < items.length; j++) {
    var it = items[j];
    if (known[String(it.id)]) continue;
    if (CONFIG.SKIP_IDS_BEFORE && String(it.id) < CONFIG.SKIP_IDS_BEFORE) continue;
    if (sent >= CONFIG.MAX_EMAILS_PER_RUN) break;
    known[String(it.id)] = true;
    var videoUrl = CONFIG.PAGES_BASE + it.video;
    var head = UrlFetchApp.fetch(videoUrl, { method: 'get', muteHttpExceptions: true, headers: { Range: 'bytes=0-15' } });
    var code = head.getResponseCode();
    if (code !== 200 && code !== 206) {
      Logger.log('Video not live yet for ' + it.id + ' (HTTP ' + code + '), will retry next run.');
      continue;
    }
    var capRes = UrlFetchApp.fetch(CONFIG.PAGES_BASE + it.caption_file + '?t=' + new Date().getTime(), { muteHttpExceptions: true });
    var caption = capRes.getResponseCode() === 200 ? capRes.getContentText('UTF-8') : '';
    sh.appendRow(["'" + it.id, it.tip_no, it.topic, videoUrl, caption, 'Pending', new Date(), '', '', '', '']);
    sent++;
    sendApprovalEmail_(it, videoUrl, caption);
  }
}

function sendApprovalEmail_(it, videoUrl, caption) {
  var base = getWebAppUrl_();
  var k = PropertiesService.getScriptProperties().getProperty('APPROVE_SECRET');
  var review = base + '?id=' + encodeURIComponent(it.id) + '&k=' + k;
  // Button opens the GitHub page (no Google login, so no "unable to open the file" error);
  // the page calls this web app in the background with the secret key.
  var ghPage = pageUrl_(videoUrl) + '?id=' + encodeURIComponent(it.id) + '&k=' + k + '&api=' + encodeURIComponent(base);
  var html =
    '<div style="font-family:Arial,sans-serif;max-width:560px;border-top:6px solid #107C41;padding:20px;background:#fff">' +
    '<div style="color:#107C41;font-weight:bold;font-size:13px">EXCEL TIP #' + esc_(it.tip_no) + '</div>' +
    '<h2 style="margin:6px 0 14px;color:#0c281a">' + esc_(it.topic) + '</h2>' +
    '<p style="margin:0 0 16px"><img src="' + coverUrl_(videoUrl) + '" alt="Cover" style="width:180px;border-radius:8px;display:block;margin-bottom:8px">' +
    '<a href="' + videoUrl + '">Watch video</a> &nbsp;|&nbsp; <a href="' + coverUrl_(videoUrl) + '">Cover (thumbnail)</a></p>' +
    '<div style="background:#f3f7f4;padding:12px;border-radius:8px;white-space:pre-wrap;font-size:13px;color:#333">' + esc_(caption) + '</div>' +
    '<p style="margin:22px 0 8px">' +
    '<a href="' + ghPage + '" style="background:#107C41;color:#fff;padding:12px 22px;border-radius:8px;text-decoration:none;font-weight:bold">' +
    (CONFIG.PUBLISH_MODE === 'MANUAL' ? 'Open: Download &amp; Post' : 'Review &amp; Approve') + '</a>' +
    '</p>' +
    (CONFIG.PUBLISH_MODE === 'MANUAL' ?
      '<p style="font-size:12px;color:#777">The page (on GitHub, no Google login needed) has Download video, Download cover and Copy caption.<br>' +
      'Optional: <a href="' + review + '">Mark as Posted</a> (opens the Apps Script page; needs the devchanderwal Google account).</p>' :
      '<p style="font-size:12px;color:#777">Opening the link does not post anything. The reel is uploaded only when you click Approve on the review page.<br>' +
      'If that page does not open: <a href="' + pageUrl_(videoUrl) + '">download and post it yourself</a>.</p>') +
    '</div>';
  MailApp.sendEmail({
    to: CONFIG.APPROVER_EMAIL,
    subject: (CONFIG.PUBLISH_MODE === 'MANUAL' ? 'Today\'s reel ready: Excel Tip #' : 'Approve reel: Excel Tip #') + it.tip_no + ' - ' + it.topic,
    htmlBody: html,
    body: 'Review: ' + review + '\nVideo: ' + videoUrl + '\n\n' + caption
  });
}

/* ============================== REVIEW PAGE ============================== */

function doGet(e) {
  var id = e && e.parameter ? e.parameter.id : '';
  var k = e && e.parameter ? e.parameter.k : '';
  if (e && e.parameter && e.parameter.action) return apiAction_(e.parameter.action, id, k, e.parameter.link || '');
  if (!checkSecret_(k)) return HtmlService.createHtmlOutput('<h3>Invalid link.</h3>');
  var row = findRow_(id);
  if (!row) return HtmlService.createHtmlOutput('<h3>Reel not found: ' + esc_(id) + '</h3>');
  var sh = getSheet_();
  var v = sh.getRange(row, 1, 1, HEADERS.length).getValues()[0];
  var status = v[COL.STATUS - 1];
  if (CONFIG.PUBLISH_MODE === 'MANUAL') return manualPage_(id, k, v, status);
  var done = (status === 'Posted' || status === 'Rejected' || status === 'Sent to Make' || status === 'Publishing');
  var html =
    '<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<style>body{margin:0;background:#eef5f0;font-family:Arial,sans-serif;color:#0c281a}' +
    '.hd{background:#fff;padding:14px 18px;border-bottom:1px solid #dde5df;font-weight:bold;color:#107C41}' +
    '.card{background:#fff;border-top:5px solid #107C41;border-radius:10px;margin:16px auto;max-width:520px;padding:16px}' +
    'video{width:100%;max-height:70vh;border-radius:8px;background:#000}' +
    '.cap{white-space:pre-wrap;font-size:13px;background:#f3f7f4;padding:10px;border-radius:8px;max-height:220px;overflow:auto}' +
    '.st{display:inline-block;padding:4px 10px;border-radius:20px;background:#fff4cc;font-size:12px;font-weight:bold}' +
    'button{border:0;border-radius:8px;padding:12px 18px;font-size:15px;font-weight:bold;cursor:pointer;margin-right:8px}' +
    '.ok{background:#107C41;color:#fff}.no{background:#e9ecea;color:#333}#msg{margin-top:12px;font-weight:bold}</style></head><body>' +
    '<div class="hd">Excel Reels - Review</div>' +
    '<div class="card"><div style="font-size:12px;color:#107C41;font-weight:bold">EXCEL TIP #' + esc_(v[COL.TIP - 1]) + '</div>' +
    '<h3 style="margin:6px 0 10px">' + esc_(v[COL.TOPIC - 1]) + '</h3>' +
    '<p><span class="st">' + esc_(status) + '</span></p>' +
    '<video controls playsinline src="' + esc_(v[COL.VIDEO - 1]) + '"></video>' +
    '<p style="font-weight:bold;margin:14px 0 6px">Caption</p><div class="cap">' + esc_(v[COL.CAPTION - 1]) + '</div>' +
    (status === 'Posted' && v[COL.LINK - 1] ? '<p><a href="' + esc_(v[COL.LINK - 1]) + '">View on Instagram</a></p>' : '') +
    (done ? '' :
      '<div style="margin-top:16px"><button class="ok" id="b1" onclick="act(\'approve\')">Approve &amp; Post</button>' +
      '<button class="no" id="b2" onclick="act(\'reject\')">Reject</button></div>') +
    '<div id="msg"></div></div>' +
    '<script>' +
    'function act(a){document.getElementById("b1").disabled=true;document.getElementById("b2").disabled=true;' +
    'document.getElementById("msg").innerHTML=(a==="approve"?"Uploading to Instagram... (1-3 min, keep this page open)":"Rejecting...");' +
    'google.script.run.withSuccessHandler(function(r){document.getElementById("msg").innerHTML=r;})' +
    '.withFailureHandler(function(err){document.getElementById("msg").innerHTML="Error: "+err.message;' +
    'document.getElementById("b1").disabled=false;document.getElementById("b2").disabled=false;})' +
    '[a==="approve"?"approveReel":"rejectReel"](' + JSON.stringify(String(id)) + ',' + JSON.stringify(String(k)) + ');}' +
    '</script></body></html>';
  return HtmlService.createHtmlOutput(html).setTitle('Review Reel').addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function approveReel(id, k) {
  if (!checkSecret_(k)) throw new Error('Invalid link.');
  var lock = LockService.getScriptLock();
  lock.waitLock(30000);
  var sh = getSheet_();
  var row = findRow_(id);
  if (!row) { lock.releaseLock(); throw new Error('Reel not found.'); }
  var status = sh.getRange(row, COL.STATUS).getValue();
  if (status === 'Posted') { lock.releaseLock(); return 'Already posted.'; }
  if (status === 'Publishing' || status === 'Sent to Make') { lock.releaseLock(); return 'Already uploading. Check the Reels sheet in a few minutes.'; }
  if (status === 'Rejected') { lock.releaseLock(); return 'This reel was rejected.'; }
  sh.getRange(row, COL.STATUS).setValue('Publishing');
  sh.getRange(row, COL.ERROR).setValue('');
  SpreadsheetApp.flush();
  lock.releaseLock();
  var videoUrl = sh.getRange(row, COL.VIDEO).getValue();
  var caption = sh.getRange(row, COL.CAPTION).getValue();
  if (CONFIG.PUBLISH_MODE === 'MAKE') {
    try {
      sendToMake_(id, videoUrl, caption);
      sh.getRange(row, COL.STATUS).setValue('Sent to Make');
      sh.getRange(row, COL.ACTION).setValue(new Date());
      return 'Sent for posting! It will appear on Instagram in 1-3 minutes. The Reels sheet shows Posted when it is done.';
    } catch (err0) {
      sh.getRange(row, COL.STATUS).setValue('Failed');
      sh.getRange(row, COL.ERROR).setValue(String(err0.message || err0));
      sh.getRange(row, COL.ACTION).setValue(new Date());
      throw new Error('Could not reach Make: ' + (err0.message || err0) + ' (click Approve again to retry)');
    }
  }
  try {
    var r = publishReel_(videoUrl, caption);
    sh.getRange(row, COL.STATUS).setValue('Posted');
    sh.getRange(row, COL.ACTION).setValue(new Date());
    sh.getRange(row, COL.MEDIA).setValue(r.mediaId);
    sh.getRange(row, COL.LINK).setValue(r.permalink || '');
    return 'Posted on Instagram! ' + (r.permalink ? '<a href="' + r.permalink + '" target="_blank">Open post</a>' : '');
  } catch (err) {
    sh.getRange(row, COL.STATUS).setValue('Failed');
    sh.getRange(row, COL.ERROR).setValue(String(err.message || err));
    sh.getRange(row, COL.ACTION).setValue(new Date());
    throw new Error('Upload failed: ' + (err.message || err) + ' (you can click Approve again to retry)');
  }
}

function rejectReel(id, k) {
  if (!checkSecret_(k)) throw new Error('Invalid link.');
  var sh = getSheet_();
  var row = findRow_(id);
  if (!row) throw new Error('Reel not found.');
  var status = sh.getRange(row, COL.STATUS).getValue();
  if (status === 'Posted') return 'Already posted, cannot reject.';
  sh.getRange(row, COL.STATUS).setValue('Rejected');
  sh.getRange(row, COL.ACTION).setValue(new Date());
  return 'Rejected. It will not be posted.';
}

/** Called by the GitHub page with fetch(): ?action=approve|reject|posted&id=...&k=... Returns JSON. */
function apiAction_(action, id, k, link) {
  var out = { ok: false };
  try {
    if (!checkSecret_(k)) throw new Error('Invalid link.');
    if (!findRow_(id)) throw new Error('Reel not found: ' + id);
    if (action === 'status') {
      out.msg = getSheet_().getRange(findRow_(id), COL.STATUS).getValue();
    } else if (action === 'approve') {
      if (CONFIG.PUBLISH_MODE === 'MANUAL') throw new Error('Auto-upload is off (PUBLISH_MODE is MANUAL).');
      out.msg = approveReel(id, k);
    } else if (action === 'reject') {
      out.msg = rejectReel(id, k);
    } else if (action === 'posted') {
      out.msg = markPosted(id, k, link);
    } else {
      throw new Error('Unknown action.');
    }
    out.ok = true;
  } catch (err) {
    out.error = String(err.message || err);
  }
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}

/* ============================== MANUAL MODE ============================== */

function manualPage_(id, k, v, status) {
  var done = (status === 'Posted' || status === 'Rejected');
  var video = v[COL.VIDEO - 1];
  var fileName = 'Excel_Tip_' + v[COL.TIP - 1] + '.mp4';
  var html =
    '<!DOCTYPE html><html><head><meta name="viewport" content="width=device-width,initial-scale=1">' +
    '<style>body{margin:0;background:#eef5f0;font-family:Arial,sans-serif;color:#0c281a}' +
    '.hd{background:#fff;padding:14px 18px;border-bottom:1px solid #dde5df;font-weight:bold;color:#107C41}' +
    '.card{background:#fff;border-top:5px solid #107C41;border-radius:10px;margin:16px auto;max-width:520px;padding:16px}' +
    'video{width:100%;max-height:65vh;border-radius:8px;background:#000}' +
    'textarea{width:100%;box-sizing:border-box;height:170px;font-size:13px;background:#f3f7f4;border:1px solid #dde5df;border-radius:8px;padding:10px}' +
    '.st{display:inline-block;padding:4px 10px;border-radius:20px;background:#fff4cc;font-size:12px;font-weight:bold}' +
    '.btn{display:block;width:100%;box-sizing:border-box;text-align:center;border:0;border-radius:8px;padding:13px;font-size:15px;' +
    'font-weight:bold;cursor:pointer;margin:8px 0;text-decoration:none}' +
    '.ok{background:#107C41;color:#fff}.sec{background:#fff;color:#107C41;border:2px solid #107C41}.no{background:#e9ecea;color:#333}' +
    'ol{padding-left:20px;font-size:14px;line-height:1.6}input{width:100%;box-sizing:border-box;padding:10px;border:1px solid #dde5df;border-radius:8px}' +
    '#msg{margin-top:10px;font-weight:bold}</style></head><body>' +
    '<div class="hd">Excel Reels - Post Today\'s Reel</div>' +
    '<div class="card"><div style="font-size:12px;color:#107C41;font-weight:bold">EXCEL TIP #' + esc_(v[COL.TIP - 1]) + '</div>' +
    '<h3 style="margin:6px 0 10px">' + esc_(v[COL.TOPIC - 1]) + '</h3>' +
    '<p><span class="st">' + esc_(status) + '</span></p>' +
    '<video controls playsinline src="' + esc_(video) + '"></video>' +
    '<a class="btn ok" href="' + esc_(video) + '" download="' + fileName + '" target="_blank">1. Download video</a>' +
    '<img src="' + esc_(coverUrl_(video)) + '" alt="Cover" style="width:45%;border-radius:8px;display:block;margin:10px auto 0">' +
    '<a class="btn sec" href="' + esc_(coverUrl_(video)) + '" download="Excel_Tip_' + v[COL.TIP - 1] + '_cover.jpg" target="_blank">Download cover (thumbnail)</a>' +
    '<p style="font-weight:bold;margin:14px 0 6px">Caption</p>' +
    '<textarea id="cap" readonly>' + esc_(v[COL.CAPTION - 1]) + '</textarea>' +
    '<button class="btn sec" onclick="copyCap()">2. Copy caption</button>' +
    '<ol><li>Download the video (if it opens in a new tab: use the browser menu / ⋮ / Share &rarr; Download or Save Video).</li>' +
    '<li>Copy the caption.</li><li>Instagram app &rarr; <b>+</b> &rarr; <b>Reel</b> &rarr; pick the video &rarr; Next &rarr; <b>Edit cover &rarr; Add from camera roll</b> &rarr; pick the cover &rarr; paste caption &rarr; Share. (The video already starts with the cover, so this step is optional.)</li>' +
    '<li>Come back and tap <b>Mark as Posted</b>.</li></ol>' +
    (v[COL.LINK - 1] ? '<p><a href="' + esc_(v[COL.LINK - 1]) + '" target="_blank">View on Instagram</a></p>' : '') +
    (done ? '' :
      '<p style="font-size:13px;margin:12px 0 6px">Instagram post link (optional):</p><input id="lnk" placeholder="https://www.instagram.com/reel/...">' +
      '<button class="btn ok" id="b1" onclick="act(\'posted\')">3. Mark as Posted</button>' +
      '<button class="btn no" id="b2" onclick="act(\'reject\')">Skip / Reject this reel</button>') +
    '<div id="msg"></div></div>' +
    '<script>' +
    'function copyCap(){var t=document.getElementById("cap");t.removeAttribute("readonly");t.focus();t.select();' +
    't.setSelectionRange(0,99999);var ok=false;try{ok=document.execCommand("copy");}catch(e){}t.setAttribute("readonly","readonly");' +
    'document.getElementById("msg").innerHTML=ok?"Caption copied.":"Select the caption text and copy it manually.";}' +
    'function act(a){var b1=document.getElementById("b1"),b2=document.getElementById("b2");b1.disabled=true;b2.disabled=true;' +
    'var l=document.getElementById("lnk")?document.getElementById("lnk").value:"";' +
    'google.script.run.withSuccessHandler(function(r){document.getElementById("msg").innerHTML=r;})' +
    '.withFailureHandler(function(err){document.getElementById("msg").innerHTML="Error: "+err.message;b1.disabled=false;b2.disabled=false;})' +
    '[a==="posted"?"markPosted":"rejectReel"](' + JSON.stringify(String(id)) + ',' + JSON.stringify(String(k)) + (',l') + ');}' +
    '</script></body></html>';
  return HtmlService.createHtmlOutput(html).setTitle('Post Reel').addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function markPosted(id, k, link) {
  if (!checkSecret_(k)) throw new Error('Invalid link.');
  var sh = getSheet_();
  var row = findRow_(id);
  if (!row) throw new Error('Reel not found.');
  sh.getRange(row, COL.STATUS).setValue('Posted');
  sh.getRange(row, COL.ACTION).setValue(new Date());
  if (link) sh.getRange(row, COL.LINK).setValue(String(link));
  return 'Marked as Posted. Great job!';
}

/* ============================== MAKE.COM ============================== */

function sendToMake_(id, videoUrl, caption) {
  var k = PropertiesService.getScriptProperties().getProperty('APPROVE_SECRET');
  var payload = {
    id: String(id),
    video_url: videoUrl,
    caption: caption,
    callback_url: getWebAppUrl_(),
    k: k
  };
  var res = UrlFetchApp.fetch(CONFIG.MAKE_WEBHOOK_URL, {
    method: 'post', contentType: 'application/json', payload: JSON.stringify(payload), muteHttpExceptions: true
  });
  if (res.getResponseCode() >= 300) {
    throw new Error('Make webhook HTTP ' + res.getResponseCode() + ': ' + res.getContentText());
  }
}

/** Make calls this after posting: {"k":"...","id":"...","media_id":"...","permalink":"...","error":"..."} */
function doPost(e) {
  var out = { ok: false };
  try {
    var body = JSON.parse(e.postData.contents);
    if (!checkSecret_(body.k)) throw new Error('bad key');
    var row = findRow_(body.id);
    if (!row) throw new Error('id not found');
    var sh = getSheet_();
    if (body.error) {
      sh.getRange(row, COL.STATUS).setValue('Failed');
      sh.getRange(row, COL.ERROR).setValue(String(body.error));
    } else {
      sh.getRange(row, COL.STATUS).setValue('Posted');
      sh.getRange(row, COL.MEDIA).setValue(String(body.media_id || ''));
      sh.getRange(row, COL.LINK).setValue(String(body.permalink || ''));
      sh.getRange(row, COL.ERROR).setValue('');
    }
    sh.getRange(row, COL.ACTION).setValue(new Date());
    out.ok = true;
  } catch (err) {
    out.error = String(err.message || err);
  }
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}

/** Marks reels Failed if Make never confirmed, and emails you. Runs inside checkQueue(). */
function checkMakeTimeouts_() {
  if (CONFIG.PUBLISH_MODE !== 'MAKE') return;
  var sh = getSheet_();
  var last = sh.getLastRow();
  if (last < 2) return;
  var vals = sh.getRange(2, 1, last - 1, HEADERS.length).getValues();
  var now = new Date().getTime();
  for (var i = 0; i < vals.length; i++) {
    if (vals[i][COL.STATUS - 1] !== 'Sent to Make') continue;
    var at = vals[i][COL.ACTION - 1];
    if (!(at instanceof Date)) continue;
    if (now - at.getTime() > CONFIG.MAKE_TIMEOUT_MINUTES * 60000) {
      sh.getRange(i + 2, COL.STATUS).setValue('Failed');
      sh.getRange(i + 2, COL.ERROR).setValue('No confirmation from Make in ' + CONFIG.MAKE_TIMEOUT_MINUTES +
        ' min. Check the scenario History in Make and Instagram, then Approve again if it was not posted.');
      MailApp.sendEmail(CONFIG.APPROVER_EMAIL, 'Excel Reels: posting not confirmed (' + vals[i][0] + ')',
        'Make did not confirm posting for reel ' + vals[i][0] + '. Check Make > scenario > History. ' +
        'If it is not on Instagram, open the review link again and click Approve.');
    }
  }
}

/** Sends a sample (fake) payload so Make can learn the data structure. Run ONLY while the scenario
 *  has just the webhook module (no Instagram module yet), otherwise Make would try to post it. */
function sendSampleToMake() {
  sendToMake_('sample', CONFIG.PAGES_BASE + 'reels/2026-12-05/reel.mp4', 'Sample caption');
  Logger.log('Sample sent to Make.');
}

/* ============================== INSTAGRAM API ============================== */

function publishReel_(videoUrl, caption) {
  var p = PropertiesService.getScriptProperties();
  var token = p.getProperty('IG_ACCESS_TOKEN');
  var uid = p.getProperty('IG_USER_ID');
  if (!token || !uid) throw new Error('Instagram token/user id not saved. Run saveInstagramCredentials().');
  var api = igApi_();

  // 1. create container
  var c = igFetch_(api + uid + '/media', {
    method: 'post',
    payload: { media_type: 'REELS', video_url: videoUrl, cover_url: coverUrl_(videoUrl), caption: caption, share_to_feed: 'true', access_token: token }
  });
  var cid = c.id;

  // 2. wait until Instagram finishes processing the video
  var status = '';
  for (var i = 0; i < CONFIG.POLL_MAX_TRIES; i++) {
    Utilities.sleep(CONFIG.POLL_SECONDS * 1000);
    var s = igFetch_(api + cid + '?fields=status_code,status&access_token=' + encodeURIComponent(token), { method: 'get' });
    status = s.status_code;
    if (status === 'FINISHED') break;
    if (status === 'ERROR' || status === 'EXPIRED') throw new Error('Instagram processing ' + status + ': ' + (s.status || ''));
  }
  if (status !== 'FINISHED') throw new Error('Instagram still processing after ' + (CONFIG.POLL_SECONDS * CONFIG.POLL_MAX_TRIES) + 's (last status: ' + status + ')');

  // 3. publish
  var pub = igFetch_(api + uid + '/media_publish', { method: 'post', payload: { creation_id: cid, access_token: token } });
  var mediaId = pub.id;
  var link = '';
  try {
    var m = igFetch_(api + mediaId + '?fields=permalink&access_token=' + encodeURIComponent(token), { method: 'get' });
    link = m.permalink || '';
  } catch (e) { link = ''; }
  return { mediaId: mediaId, permalink: link };
}

/** Long-lived Instagram tokens last 60 days; this refreshes it weekly. */
function refreshIgToken() {
  var p = PropertiesService.getScriptProperties();
  var token = p.getProperty('IG_ACCESS_TOKEN');
  if (!token) return;
  try {
    if (CONFIG.IG_HOST !== 'graph.instagram.com') {  // Unified-login tokens: no refresh call, just check it still works
      testInstagramConnection();
      return;
    }
    var r = igFetch_('https://graph.instagram.com/refresh_access_token?grant_type=ig_refresh_token&access_token=' +
                     encodeURIComponent(token), { method: 'get' });
    if (r.access_token) {
      p.setProperty('IG_ACCESS_TOKEN', r.access_token);
      p.setProperty('TOKEN_SAVED_AT', new Date().toISOString());
    }
  } catch (err) {
    MailApp.sendEmail(CONFIG.APPROVER_EMAIL, 'Excel Reels: Instagram token problem',
      'Instagram token check/refresh failed: ' + err.message + '\nGenerate a new token and run saveInstagramCredentials().');
  }
}

function igFetch_(url, opt) {
  opt.muteHttpExceptions = true;
  var res = UrlFetchApp.fetch(url, opt);
  var txt = res.getContentText();
  var json = {};
  try { json = JSON.parse(txt); } catch (e) { json = { raw: txt }; }
  if (res.getResponseCode() >= 300 || json.error) {
    var msg = json.error ? (json.error.message + (json.error.error_user_msg ? ' - ' + json.error.error_user_msg : '')) : txt;
    throw new Error('Instagram API ' + res.getResponseCode() + ': ' + msg);
  }
  return json;
}

/* ============================== HELPERS ============================== */

/** reels/<id>/index.html: static download page on GitHub Pages (no Google login involved). */
function pageUrl_(videoUrl) {
  return String(videoUrl).replace(/reel\.mp4$/, '');
}

/** cover.jpg sits next to reel.mp4 in reels/<id>/ */
function coverUrl_(videoUrl) {
  return String(videoUrl).replace(/reel\.mp4$/, 'cover.jpg');
}

/** The /exec link from Deploy > Manage deployments. getService().getUrl() can return a /dev link
 *  when run from the editor, and /dev links don't open on phones. */
function getWebAppUrl_() {
  var u = String(CONFIG.WEBAPP_URL || '');
  if (u.indexOf('https://') === 0 && u.indexOf('/exec') > -1) return u;
  return ScriptApp.getService().getUrl();
}

/** Re-sends the email for every reel that is still Pending (use after fixing WEBAPP_URL). */
function resendPendingEmails() {
  var sh = getSheet_();
  var last = sh.getLastRow();
  if (last < 2) return;
  var vals = sh.getRange(2, 1, last - 1, HEADERS.length).getValues();
  var n = 0;
  for (var i = 0; i < vals.length; i++) {
    if (vals[i][COL.STATUS - 1] !== 'Pending') continue;
    var it = { id: idStr_(vals[i][COL.ID - 1]), tip_no: vals[i][COL.TIP - 1], topic: vals[i][COL.TOPIC - 1] };
    sendApprovalEmail_(it, vals[i][COL.VIDEO - 1], vals[i][COL.CAPTION - 1]);
    n++;
  }
  Logger.log('Re-sent ' + n + ' email(s). Link used: ' + getWebAppUrl_());
}

function getSheet_() {
  var ss = SpreadsheetApp.openById(CONFIG.SHEET_ID);
  var sh = ss.getSheetByName(CONFIG.SHEET_NAME);
  if (!sh) sh = ss.insertSheet(CONFIG.SHEET_NAME);
  return sh;
}

function findRow_(id) {
  var sh = getSheet_();
  var last = sh.getLastRow();
  if (last < 2) return 0;
  var ids = sh.getRange(2, COL.ID, last - 1, 1).getValues();
  for (var i = 0; i < ids.length; i++) {
    if (idStr_(ids[i][0]) === String(id)) return i + 2;
  }
  return 0;
}

/** Sheets turns "2026-12-07" into a date; turn it back into the reel id. */
function idStr_(v) {
  if (v instanceof Date) return Utilities.formatDate(v, 'Asia/Kolkata', 'yyyy-MM-dd');
  return String(v).trim();
}

/** One-time repair: stores every ID as text again and deletes duplicate rows (keeps the first). Run once. */
function fixSheetIds() {
  var sh = getSheet_();
  var last = sh.getLastRow();
  if (last < 2) { Logger.log('Sheet is empty.'); return; }
  var ids = sh.getRange(2, COL.ID, last - 1, 1).getValues();
  var seen = {}, del = [];
  for (var i = 0; i < ids.length; i++) {
    var id = idStr_(ids[i][0]);
    if (seen[id]) { del.push(i + 2); continue; }
    seen[id] = true;
    sh.getRange(i + 2, COL.ID).setValue("'" + id);
  }
  for (var j = del.length - 1; j >= 0; j--) sh.deleteRow(del[j]);
  Logger.log('Fixed ' + Object.keys(seen).length + ' reel(s), removed ' + del.length + ' duplicate row(s).');
}

function checkSecret_(k) {
  var s = PropertiesService.getScriptProperties().getProperty('APPROVE_SECRET');
  return !!s && String(k) === s;
}

function esc_(s) {
  return String(s === null || s === undefined ? '' : s)
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}
