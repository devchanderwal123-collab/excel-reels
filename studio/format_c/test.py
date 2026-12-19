# runs the real Code.gs + Index.html together with a mocked Google side
from playwright.sync_api import sync_playwright
gs=open("app/Code.gs").read();html=open("app/Index.html").read()
mock="""<script>%s
var V=[['Item','Category','Qty','Min','Max'],['Linen Shirt','Shirts',5,20,50],['<b>x</b>','Shirts',40,20,50],['','','','',''],['Carton','Packing',100,30,200]],MISSING=%s,MAIL=[];
var SpreadsheetApp={openById:function(){return{getSheetByName:function(){return MISSING?null:{getDataRange:function(){return{getValues:function(){return V.slice()}}}}}}}},MailApp={sendEmail:function(a,b,c){MAIL.push(c)}};
function runner(s,f){function w(fn){return function(){var r;try{r=fn()}catch(e){return f(e)}s(JSON.parse(JSON.stringify(r)))}}return{getStock:w(getStock),emailLowStock:w(emailLowStock)}}
var google={script:{run:{withSuccessHandler:function(s){return{withFailureHandler:function(f){return runner(s,f)}}}}}};</script>"""
with sync_playwright() as p:
    for miss in ("false","true"):
        pg=p.chromium.launch().new_page(viewport={"width":1280,"height":720});errs=[];pg.on("pageerror",lambda e:errs.append(str(e)))
        pg.route("**/*googleapis*",lambda r:r.abort())
        pg.set_content(html.replace("<head>","<head>"+mock%(gs,miss)),wait_until="domcontentloaded");pg.wait_for_timeout(900)
        if miss=="true": assert "Tab nahi mila" in pg.inner_text("#toast");continue
        assert pg.inner_text("#tot")=="145" and pg.inner_text("#low")=="1" and "+45" in pg.inner_text("#ord") and "<b>x</b>" in pg.text_content("#rack")
        pg.click("#nav >> text=Packing");pg.wait_for_timeout(800);assert pg.inner_text("#tot")=="100" and pg.inner_text("#low")=="0"
        pg.click("#em");pg.wait_for_timeout(200);assert pg.evaluate("MAIL")==["Linen Shirt: 5 bache, min 20"] and "1 items" in pg.inner_text("#toast")
        assert not errs,errs
print("app test ok")
