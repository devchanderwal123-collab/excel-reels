// Stock Live - Google Sheets + Apps Script
// Sheet ka tab: Stock | Row 1 headers: Item, Category, Qty, Min, Max
var SHEET_ID = 'YOUR_SHEET_ID';
var EMAIL = 'aap@example.com'; // low stock list yahan jayegi

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('Stock Live')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function getStock() {
  var sh = SpreadsheetApp.openById(SHEET_ID)
    .getSheetByName('Stock');
  if (!sh) throw new Error('Tab nahi mila: Stock');
  var rows = sh.getDataRange().getValues();
  rows.shift();
  return rows.filter(hasName).map(toItem);
}

function toItem(r) {
  return {
    name: String(r[0]), cat: String(r[1]),
    qty: Number(r[2]) || 0,
    min: Number(r[3]) || 0, max: Number(r[4]) || 0
  };
}

function isLow(it) {
  return it.qty < it.min;
}

function emailLowStock() {
  var low = getStock().filter(isLow);
  if (!low.length) return 0;
  MailApp.sendEmail(EMAIL, 'Stock kam hai',
    low.map(toLine).join('\n'));
  return low.length;
}

function toLine(it) {
  return it.name + ': ' + it.qty + ' bache, min ' + it.min;
}

function hasName(r) {
  return String(r[0]).trim() !== '';
}
