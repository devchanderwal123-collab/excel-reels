# runs the real Code.gs + Index.html together with a mocked Google side
from playwright.sync_api import sync_playwright
gs=open("app/Code.gs").read();html=open("app/Index.html").read()
mock="""<script>%s
var V=[['Date','Region','Product','Qty','Amount'],[new Date(2026,10,5),'North','Shirt',10,6500],[new Date(2026,11,2),'West','Trouser',4,3800],['','','','',''],[new Date(2026,11,9),'North','<b>x</b>',1,700]];
var MISSING=%s,SpreadsheetApp={openById:function(){return{getSheetByName:function(){return MISSING?null:{getDataRange:function(){return{getValues:function(){return V}}}}}}}};
var Session={getScriptTimeZone:function(){return''}},Utilities={formatDate:function(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}};
var google={script:{run:{withSuccessHandler:function(s){return{withFailureHandler:function(f){return{getSales:function(){var r;try{r=getSales()}catch(e){return f(e)}s(JSON.parse(JSON.stringify(r)))}}}}}}}};</script>"""
with sync_playwright() as p:
    for miss in ("false","true"):
        pg=p.chromium.launch().new_page();errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.route("**/*googleapis*",lambda r:r.abort())
        pg.set_content(html.replace("<head>","<head>"+mock%(gs,miss)),wait_until="domcontentloaded");pg.wait_for_timeout(900)
        if miss=="true": assert "Tab nahi mila" in pg.inner_text("#body");continue
        assert "₹11,000" in pg.inner_text("#body") and "<b>x</b>" in pg.inner_text("#o"),pg.inner_text("#body")
        pg.click("text=North");pg.wait_for_timeout(900);assert "₹7,200" in pg.inner_text("#body"),pg.inner_text("#body")
        pg.click('#t button:nth-child(3)');assert pg.evaluate('document.body.className')=='t2'
        assert not errs,errs
print("app test ok")
