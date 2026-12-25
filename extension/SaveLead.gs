// Second file in the same Apps Script project as the Auto Leads code; it reuses that file's helpers.
const SAVE_KEY = 'PUT_YOUR_KEY_HERE';
const SAVE_TAB = 'SSD Post Finder Leads';

function doPost(e) {
  const reply = o => ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
  const lock = LockService.getScriptLock();
  try {
    const d = JSON.parse(e.postData.contents);
    if (d.key !== SAVE_KEY) return reply({ ok: false, error: 'Key galat hai.' });
    lock.waitLock(20000);
    const tab = savedTab();
    if (d.test) return reply({ ok: true });
    const text = String(d.text || '').trim().slice(0, 5000);
    if (!text) return reply({ ok: false, error: 'Post ka text khaali hai.' });
    const url = String(d.url || '').trim().split(/[?#]/)[0];
    const old = tab.getRange(1, 1, tab.getLastRow(), 10).getValues();
    if (old.some(r => url ? r[9] === url : r[8] === text)) return reply({ ok: true, duplicate: true });
    const id = Math.max(0, ...old.map(r => Number(r[0]) || 0)) + 1;
    const now = Utilities.formatDate(new Date(), 'Asia/Kolkata', 'dd MMM yyyy HH:mm') + ' IST';
    const time = postTime(url);
    const none = 'Not captured';
    const row = [id, now, leadType(text), safe(String(d.name || '').trim()) || none, none, none, none,
      time ? age(time) : none, safe(text), safe(url) || none, none, contact(text).replace('Not in preview', 'None in post'), '', '', ''];
    tab.insertRowsAfter(1, 1);
    tab.getRange(2, 1, 1, row.length).setValues([row]).setFontWeight('normal');
    return reply({ ok: true });
  } catch (err) {
    return reply({ ok: false, error: String(err.message || err) });
  } finally {
    lock.releaseLock();
  }
}

function savedTab() {
  const book = SpreadsheetApp.getActiveSpreadsheet();
  if (!book || book.getId() !== SHEET_ID) throw new Error('Galat sheet! Script sirf "SSD Post Finder Leads" mein chalega.');
  let tab = book.getSheetByName(SAVE_TAB);
  if (!tab) {
    tab = book.insertSheet(SAVE_TAB);
    tab.getRange(1, 1, 1, HEADERS.length).setValues([HEADERS]).setFontWeight('bold');
    tab.setFrozenRows(1);
  }
  return tab;
}
