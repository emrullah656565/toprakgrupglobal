from playwright.sync_api import sync_playwright
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from threading import Thread
from functools import partial
from pathlib import Path
import json, os, re
root=Path(__file__).resolve().parents[1]
class Handler(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
srv=ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=str(root)))
Thread(target=srv.serve_forever,daemon=True).start()
url='http://127.0.0.1:'+str(srv.server_port)
fail=[]
with sync_playwright() as p:
 browser=p.chromium.launch(args=['--no-sandbox'])
 for width in (320,390,768,1100,1348,1920):
  ctx=browser.new_context(viewport={'width':width,'height':850},device_scale_factor=1)
  ctx.route('**/*',lambda route:route.continue_() if route.request.url.startswith(url) else route.abort())
  page=ctx.new_page()
  for lang in ['','en/','fa/','ar/']:
   for path in ['index.html','kurumsal.html','ticaret-agi.html','iletisim.html','gpps-1540.html','lastik-granulu.html','muz-ticareti.html','hurma-ticareti.html']:
    page.goto(url+'/'+lang+path,wait_until='domcontentloaded')
    assert page.locator('h1').count()==1
    assert page.locator('link[hreflang]').count()==5
    assert page.locator('.nav .legal-brand small').count()==0
    assert page.locator('#navlinks a[data-n="industrial"]').count()==1
    assert page.locator('.footer-contact a[href="mailto:toprake363@gmail.com"]').count()==1
    assert 'İç Kapı No:16' in page.locator('.footer-contact').inner_text()
    width_info=page.evaluate('({document:document.documentElement.scrollWidth, viewport:document.documentElement.clientWidth})')
    if width_info['document']>width_info['viewport']+2:fail.append((width,lang,path,width_info))
    if path=='index.html':
     assert page.locator('.product-grid .product-card').count()==6
     assert page.locator('.home-legal-name').inner_text()=='TOPRAK GRUP GLOBAL GIDA İNŞAAT İTHALAT İHRACAT TİCARET VE SANAYİ LİMİTED ŞİRKETİ'
     assert page.locator('.home-legal-name').is_visible()
     assert ' '.join(page.locator('.nav .legal-brand').inner_text().split())==page.locator('.home-legal-name').inner_text()
     assert page.locator('.nav .legal-brand-suffix').is_visible()
     assert page.locator('.nav .legal-brand-suffix').evaluate('el=>el.scrollWidth<=el.clientWidth+2')
     assert page.locator('.nav .legal-brand').evaluate('el=>el.getBoundingClientRect().right<=el.closest(".nav").getBoundingClientRect().right+2')
     page.wait_for_load_state('load')
     assert page.locator('.nav .logo').evaluate('img=>img.complete && img.naturalWidth>0')
     assert page.locator('.nav .logo').evaluate('img=>img.getBoundingClientRect().width') >= (46 if width<=380 else 52 if width<=650 else 78 if width<=800 else 88)-1,(width,lang,'logo size')
     assert page.locator('.home-legal-name').evaluate('el=>parseFloat(getComputedStyle(el).fontSize)')>=15.5
     cards=page.locator('.home-activity-cards > .photo-card')
     assert cards.count()==3
     boxes=[c.bounding_box() for c in cards.all()]
     assert max(b['width'] for b in boxes)-min(b['width'] for b in boxes)<2,(width,lang,'card widths')
     if 651<=width<=1050:
      grid=page.locator('.home-activity-cards').bounding_box()
      assert abs((boxes[2]['x']+boxes[2]['width']/2)-(grid['x']+grid['width']/2))<2,(width,lang,'centered activity card')
     assert page.locator('.press-card').count()==3
     assert page.locator('.home-portal a').count()==2
     assert page.locator('.home-trade-map img').count()==1
     assert page.locator('.press-meta time').count()==3
     assert page.locator('.home-portal a').first.is_visible()
     if width<=1100:
      menu=page.locator('#menu')
      assert menu.is_visible(),(width,lang)
      menu.click()
      assert page.locator('#navlinks').is_visible()
      menu.click()
     if not lang and width in (390,1348):
      page.screenshot(path=str(Path(os.environ.get('B2B_SCREENSHOTS', '/tmp'))/f'corporate-{width}.png'),full_page=True)
    elif path=='kurumsal.html':
     assert page.locator('.documents-row a').count()==3
    elif path=='ticaret-agi.html':
     assert page.locator('.trade-map img').get_attribute('src')=='/assets/corporate-trade-map.jpg'
    elif path=='iletisim.html':
     assert 'İç Kapı No:16' in page.locator('.details').inner_text()
     assert 'İç Kapı No:16' in page.locator('.office-card').first.inner_text()
     assert '90 212 536' not in page.locator('main').inner_text()
     assert page.locator('main a[href*="/b2b/rfq?lang="]').count()==1
    else:
     assert page.locator('.trade-spec dt').count()>=5
     assert page.locator('main a[href*="b2b.html?q="]').count()==2
   for path in ['faaliyetler.html','lojistik-depolama.html','b2b.html','kurumsal.html','urunler.html','endustriyel-yedek-parca.html','ticaret-agi.html','iletisim.html']:
    page.goto(url+'/'+lang+path,wait_until='load')
    if path=='faaliyetler.html':
     assert page.locator('#dis-ticaret[href="ithalat-ihracat.html"]').count()==1
     assert page.locator('#tedarik[href="tedarik-zinciri.html"]').count()==1
     assert 'ticare Tags' not in page.locator('main').inner_text()
    if path=='kurumsal.html':
     assert 'Emrullah Earth' not in page.locator('main').inner_text()
     assert 'Emrah Earth' not in page.locator('main').inner_text()
    brand=page.locator('header .legal-brand')
    assert ' '.join(brand.inner_text().split())=='TOPRAK GRUP GLOBAL GIDA İNŞAAT İTHALAT İHRACAT TİCARET VE SANAYİ LİMİTED ŞİRKETİ',(width,lang,path,'title')
    assert brand.is_visible()
    assert brand.locator('.legal-brand-suffix').evaluate('el=>el.scrollWidth<=el.clientWidth+2')
    assert page.locator('header img[src*="logo.svg"]').first.evaluate('img=>img.complete && img.naturalWidth>0')
    assert page.evaluate('document.documentElement.scrollWidth<=document.documentElement.clientWidth+2'),(width,lang,path,'overflow')
   code=lang.strip('/') or 'tr'
   page.goto(url+'/brochure-'+code+'.html',wait_until='domcontentloaded')
   assert page.locator('h1').count()==1
   assert page.locator('link[hreflang]').count()==5
   assert page.locator('.sectors .sector').count()==6
   assert page.locator('.steps li').count()==3
   assert ' '.join(page.locator('.toolbar .legal-brand').inner_text().split())=='TOPRAK GRUP GLOBAL GIDA İNŞAAT İTHALAT İHRACAT TİCARET VE SANAYİ LİMİTED ŞİRKETİ'
   assert page.locator('.toolbar .legal-brand-suffix').is_visible()
   assert page.locator('.toolbar .legal-brand-suffix').evaluate('el=>el.scrollWidth<=el.clientWidth+2')
   assert page.locator('.toolbar button.print').is_visible()
   assert page.locator('.languages a').count()==4
   assert page.locator('.languages a[aria-current="page"]').count()==1
   page.wait_for_load_state('load')
   assert page.evaluate('Array.from(document.images).every(img => img.complete && img.naturalWidth > 0)'),(width,code,'image')
   assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth+2'),(width,code,'overflow')
   if width in (390,1348):
    out=Path(os.environ.get('B2B_SCREENSHOTS','/tmp'))
    out.mkdir(parents=True,exist_ok=True)
    page.screenshot(path=str(out/f'brochure-{code}-{width}.png'),full_page=True)
    if width==1348:
     data=page.pdf(path=str(out/f'brochure-{code}.pdf'),prefer_css_page_size=True,print_background=True)
     assert len(re.findall(rb'/Type\s*/Page\b',data))==1,(code,'print page count')
   print('PASS',width,lang or 'tr',flush=True)
  ctx.close()
 browser.close()
print('OVERFLOW',fail)
assert not fail,fail

