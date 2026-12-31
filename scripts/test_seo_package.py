"""Offline SEO invariant checks: all canonical pages, reciprocal languages, schema and links."""
import json,re,xml.etree.ElementTree as ET
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit,unquote,urljoin

ROOT=Path(__file__).resolve().parents[1]
BASE='https://toprakgrupglobal.com.tr'
LANGS={'tr','en','fa','ar','x-default'}
class Page(HTMLParser):
 def __init__(self,text):
  super().__init__(convert_charrefs=True);self.tags=[];self.jsonld=[];self.inscript=False;self.current='';self.titles=[];self.intitle=False;self.feed(text)
 def handle_starttag(self,tag,attrs):
  a=dict(attrs);self.tags.append((tag,a))
  if tag=='script' and a.get('type')=='application/ld+json':self.inscript=True;self.current=''
  if tag=='title':self.intitle=True;self.titles.append('')
 def handle_data(self,data):
  if self.inscript:self.current+=data
  if self.intitle:self.titles[-1]+=data
 def handle_endtag(self,tag):
  if tag=='script' and self.inscript:self.jsonld.append(json.loads(self.current));self.inscript=False
  if tag=='title':self.intitle=False
 def get(self,tag,**attrs):return [a for t,a in self.tags if t==tag and all(a.get(k)==v for k,v in attrs.items())]
def filepath(url):
 p=ROOT/unquote(urlsplit(url).path.lstrip('/'))
 return p/'index.html' if p.is_dir() else p
def local(url):return urlsplit(url).netloc=='toprakgrupglobal.com.tr'
def walk_json(o):
 if isinstance(o,dict):
  yield o
  for x in o.values():yield from walk_json(x)
 elif isinstance(o,list):
  for x in o:yield from walk_json(x)
tree=ET.parse(ROOT/'sitemap.xml')
entries=tree.findall('.//{*}url');nodes={}
for item in entries:
 u=item.find('{*}loc').text
 assert local(u) and u not in nodes,u
 nodes[u]={x.attrib['hreflang']:x.attrib['href'] for x in item.findall('{*}link')}
assert len(nodes)>=220,len(nodes)
products=json.loads((ROOT/'scripts/product-pages.json').read_text())
pages={};titles=set();descriptions=set();schema_count=0
for u,alts in nodes.items():
 p=filepath(u);assert p.exists(),u
 text=p.read_text();page=Page(text);pages[u]=page
 assert len(page.titles)==1 and page.titles[0].strip(),u
 assert page.titles[0] not in titles,(u,'duplicate title');titles.add(page.titles[0])
 d=page.get('meta',name='description');assert len(d)==1 and d[0]['content'].strip(),u
 assert d[0]['content'] not in descriptions,(u,'duplicate description');descriptions.add(d[0]['content'])
 assert [a.get('href') for a in page.get('link',rel='canonical')]==[u],u
 assert len(page.get('h1'))==1,u
 assert page.get('meta',name='viewport') and not any('noindex' in a.get('content','') for a in page.get('meta',name='robots')),u
 assert page.get('html')[0].get('lang') in LANGS-{'x-default'},u
 h={a['hreflang']:a['href'] for a in page.get('link',rel='alternate') if 'hreflang' in a}
 assert h==alts,(u,h,alts)
 if alts:
  assert set(h)==LANGS,(u,h,alts)
  assert all(v in nodes and nodes[v]==alts for v in h.values()),u
 for a in page.get('a'):
  href=a.get('href','');dest=urljoin(u,href)
  if local(dest) and urlsplit(href).path and urlsplit(dest).path.endswith(('.html','/')):
   assert filepath(dest).exists(),(u,href)
 for img in page.get('img'):
  assert 'alt' in img,(u,img)
  src=img.get('src','')
  if src and local(urljoin(u,src)):
   assert filepath(urljoin(u,src)).exists(),(u,src)
 for a in page.get('script'):
  src=a.get('src','')
  if src and local(urljoin(u,src)) and src.split('?')[0].endswith(('site.js','b2b-catalog.js')):
   assert re.search(r'[?&]v=[A-Za-z0-9_-]+(?:&|$)',src),(u,src)
 for x in page.get('link',rel='stylesheet'):
  if 'styles.css' in x.get('href',''):assert re.search(r'[?&]v=[A-Za-z0-9_-]+(?:&|$)',x['href']),(u,x['href'])
 for data in page.jsonld:
  schema_count+=1
  for item in walk_json(data):
   if item.get('@type')=='Product':
    assert not any(k in item for k in ('offers','aggregateRating','review','sku','gtin')), (u,'unverified commerce data')
for l in ('tr','en','fa','ar'):
 prefix='/' if l=='tr' else '/'+l+'/'
 cat=pages[BASE+prefix+'b2b.html']
 anchors={a.get('href') for a in cat.get('a',**{'class':'catalog-detail'})}
 assert len(anchors)==33
 assert anchors=={prefix+x['slug']+'.html' for x in products}
 for x in products:
  u=BASE+prefix+x['slug']+'.html'
  assert u in nodes,u
  page=pages[u];assert any(d.get('@type') in ('Product','Service','CollectionPage') for d in page.jsonld),u
  assert any('b2b.html?q=' in a.get('href','') for a in page.get('a')),u
 assert Page((ROOT/(prefix.lstrip('/')+'404.html')).read_text()).get('meta',name='robots')[0]['content']=='noindex'
robots=(ROOT/'robots.txt').read_text()
assert 'Sitemap: '+BASE+'/sitemap.xml' in robots and not re.search(r'(?mi)^Disallow:\s*/\s*$',robots)
assert (ROOT/'assets/industrial-parts.webp').stat().st_size<110000
for p in ['about/index.html','hakkimizda/index.html','hakkimizda.html','faaliyet-alanlarimiz.html','urun-gruplari.html','tr/index.html','en/cerez-politikasi.html','en/gizlilik-politikasi.html']:
 r=Page((ROOT/p).read_text());assert r.get('meta',**{'http-equiv':'refresh'});assert r.get('meta',name='robots')[0]['content']=='noindex,follow'
 assert r.get('link',rel='canonical')[0]['href'] in nodes,p
print(f'PASS: {len(nodes)} unique sitemap URLs; {len(products)} catalogue entries × 4; {schema_count} JSON-LD blocks; reciprocal links, metadata, images, redirects and cache versions.')
