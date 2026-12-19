// Sales Dashboard - Google Sheets + Apps Script
// Sheet ka tab: Sales | Row 1 headers: Date, Region, Product, Qty, Amount
var SHEET_ID = 'YOUR_SHEET_ID';
var TAB_NAME = 'Sales';

function doGet() {
  return HtmlService.createHtmlOutputFromFile('Index')
    .setTitle('Sales Dashboard')
    .addMetaTag('viewport', 'width=device-width, initial-scale=1');
}

function getSales() {
  var sh = SpreadsheetApp.openById(SHEET_ID).getSheetByName(TAB_NAME);
  if (!sh) throw new Error('Tab nahi mila: ' + TAB_NAME);
  var v = sh.getDataRange().getValues();
  var out = [];
  for (var i = 1; i < v.length; i++) {
    if (!(v[i][0] instanceof Date)) continue; // khali row ya text date
    out.push([
      Utilities.formatDate(v[i][0], Session.getScriptTimeZone(), 'yyyy-MM-dd'),
      String(v[i][1]), String(v[i][2]),
      Number(v[i][3]) || 0, Number(v[i][4]) || 0
    ]);
  }
  return out;
}
