"""Browser smoke checks for the product SEO package, with a real local static server."""
from pathlib import Path
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
from threading import Thread
from playwright.sync_api import sync_playwright
import os,json
root=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root)))
Thread(target=srv.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(srv.server_port)
items=json.loads((root/'scripts/product-pages.json').read_text())
with sync_playwright() as p:
 args={'args':['--no-sandbox']}
 if os.getenv('CHROMIUM_EXECUTABLE'):args['executable_path']=os.environ['CHROMIUM_EXECUTABLE']
 browser=p.chromium.launch(**args)
 count=0
 for width in (320,390,1280):
  ctx=browser.new_context(viewport={'width':width,'height':844},device_scale_factor=1,is_mobile=False)
  ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(url) else route.abort())
  page=ctx.new_page()
  for lang in ('tr','en','fa','ar'):
   prefix='/' if lang=='tr' else '/'+lang+'/'
   # Check all generated and preserved products at phone width; a representative selection at narrow/desktop widths.
   selection=items if width==390 else [items[i] for i in (0,6,13,17,21,29,32)]
   for item in selection:
    path=prefix+item['slug']+'.html'
    response=page.goto(url+path,wait_until='domcontentloaded')
    assert response.status==200,(width,path)
    assert page.locator('h1').count()==1,(width,path)
    assert page.locator('main a[href*="b2b.html?q="]').count()>=1,(width,path)
    assert page.locator('.footer-contact a[href="mailto:toprake363@gmail.com"]').count()==1,(width,path)
    assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth+2'),(width,path)
    count+=1
   page.goto(url+prefix+'urunler.html',wait_until='domcontentloaded')
   assert page.locator('.seo-product-index a').count()==33
   assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth+2'),(width,lang,'index')
   page.goto(url+prefix+'b2b.html',wait_until='domcontentloaded')
   assert page.locator('#catalog .catalog-detail').count()==33,(width,lang)
   assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth+2'),(width,lang,'catalog')
  ctx.close()
 browser.close()
print('PASS:',count,'product layouts; product index and catalogue across 4 languages × 3 viewport widths.')
srv.shutdown()
