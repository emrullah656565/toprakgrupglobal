"""Build the catalog's stable, localized product/quote landing pages from verified catalogue fields."""
import argparse, json, html
from pathlib import Path
from urllib.parse import quote
ROOT=Path(__file__).resolve().parents[1]
BASE='https://toprakgrupglobal.com.tr'
LANGS=('tr','en','fa','ar')
VERSION='20261227seo1'
DATA=json.loads((ROOT/'scripts/product-pages.json').read_text())
LABELS={
 'tr': ['Ana Sayfa','Ürünler','B2B tedarik ve toptan teklif','Teklif için gerekli bilgiler','Teknik özellikler','Paketleme ve teslimat','GTİP / HS Code ve MOQ','Sınıflandırma, menşe ve minimum sipariş miktarı teklif aşamasında doğrulanır.','Teslim şekli ve belgeler','EXW, FCA, FOB, CFR, CIF veya DAP; rota ve taşıma türüne göre teyit edilir. Uygun üretici belgeleri, analiz ve TDS mevcutsa talep üzerine paylaşılır.','Ürün teklifini hazırlayın','İlgili ürünler','Stok, fiyat ve kesin teknik değerler teklif sırasında teyit edilir.','Lastik mağazası','Kurumsal tedarik için'],
 'en': ['Home','Products','B2B sourcing and wholesale RFQ','Information needed for a quotation','Technical requirements','Packaging and delivery','HS code and MOQ','Classification, origin and minimum order quantity are confirmed during quotation.','Delivery terms and documentation','EXW, FCA, FOB, CFR, CIF or DAP are subject to route and transport mode. Applicable manufacturer documents, analysis and TDS are available on request when supplied.','Prepare a product RFQ','Related products','Stock, pricing and final specifications are confirmed during quotation.','Tyre store','For corporate sourcing of'],
 'fa': ['خانه','محصولات','تأمین عمده و استعلام B2B','اطلاعات لازم برای استعلام','مشخصات فنی','بسته‌بندی و تحویل','کد HS و حداقل سفارش','طبقه‌بندی، مبدأ و حداقل مقدار سفارش هنگام استعلام تأیید می‌شود.','شرایط تحویل و اسناد','شرایط EXW، FCA، FOB، CFR، CIF یا DAP با توجه به مسیر و نوع حمل تأیید می‌شود. مدارک تولیدکننده، آنالیز و TDS در صورت وجود به درخواست مشتری ارائه می‌شوند.','درخواست قیمت محصول','محصولات مرتبط','موجودی، قیمت و مشخصات نهایی هنگام استعلام تأیید می‌شوند.','فروشگاه تایر','برای تأمین عمده'],
 'ar': ['الرئيسية','المنتجات','التوريد بالجملة وطلب عرض B2B','المعلومات اللازمة للعرض','المواصفات الفنية','التعبئة والتسليم','رمز HS والحد الأدنى للطلب','يتم تأكيد التصنيف والمنشأ والحد الأدنى للطلب عند إعداد العرض.','شروط التسليم والوثائق','تؤكد شروط EXW وFCA وFOB وCFR وCIF وDAP حسب المسار ونوع النقل. تتاح وثائق المصنع والتحليل وTDS عند الطلب إذا كانت متوفرة.','إعداد طلب عرض المنتج','منتجات ذات صلة','يتم تأكيد المخزون والسعر والمواصفات النهائية عند إعداد العرض.','متجر الإطارات','للتوريد المؤسسي لـ']
}
E=lambda s:html.escape(str(s),quote=True)
def path(lang,slug):return ('/' if lang=='tr' else '/'+lang+'/')+slug+'.html'
def url(lang,slug):return BASE+path(lang,slug)
def schema(data):return '<script type="application/ld+json">'+json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')+'</script>'
def info(item,l):
 f=item['locales'][l]; a=LABELS[l]
 desc=f['note'] or f"{a[14]} {f['name']}: {f['spec']}. {a[12]}"
 title=f"{f['name']} | {a[2]} | Toprak Grup Global"
 return f,desc,title
def doc(item,l):
 s=item['slug']; f,desc,title=info(item,l); a=LABELS[l]; name=f['name']; current=url(l,s)
 prefix='' if l=='tr' else '../'
 alts=''.join(f'<link rel="alternate" hreflang="{k}" href="{url(k,s)}">' for k in LANGS)+f'<link rel="alternate" hreflang="x-default" href="{url("tr",s)}">'
 image=item['image']
 crumb={'@context':'https://schema.org','@type':'BreadcrumbList','itemListElement':[{'@type':'ListItem','position':1,'name':a[0],'item':BASE+('/' if l=='tr' else '/'+l+'/index.html')},{'@type':'ListItem','position':2,'name':a[1],'item':url(l,'urunler')},{'@type':'ListItem','position':3,'name':name,'item':current}]}
 typ='Service' if item['service'] else 'CollectionPage' if item['category_page'] else 'Product'
 product={'@context':'https://schema.org','@type':typ,'@id':current+'#entity','name':name,'url':current,'description':desc,'inLanguage':l} if typ=='CollectionPage' else {'@context':'https://schema.org','@type':typ,'@id':current+'#entity','name':name,'url':current,'description':desc,'category':f['group']}
 if image:product['image']=BASE+image
 if typ=='Service':product['provider']={'@id':BASE+'/#organization'}
 if typ=='Product':product['additionalProperty']=[{'@type':'PropertyValue','name':a[4],'value':f['spec']},{'@type':'PropertyValue','name':a[5],'value':f['shipping']}]
 home='/' if l=='tr' else '/'+l+'/index.html'
 rfq=path(l,'b2b')+'?q='+quote(item['key'])
 # Dynamic catalogue uses historic title variants; the original search terms are substrings.
 related=[x for x in DATA if x['slug']!=s and x['locales'][l]['group']==f['group']]
 if not related:related=[x for x in DATA if x['slug']!=s and x['parent']==item['parent']]
 links=''.join(f'<li><a href="{path(l,x["slug"])}">{E(x["locales"][l]["name"])}</a></li>' for x in related)
 if item['parent'] not in (s,'urunler') and item['parent'] not in [x['slug'] for x in related]:
  links+=f'<li><a href="{path(l,item["parent"])}">{E(f["group"])}</a></li>'
 ogimg=f'<meta property="og:image" content="{BASE+image}">' if image else ''
 photo=f'<img class="split-image seo-product-photo" src="{image}" alt="{E(name)}" width="800" height="450" loading="lazy" decoding="async">' if image else ''
 hero=f" style=\"--hero:url('{image}')\"" if image else ' style="--hero:linear-gradient(120deg,#102238,#21435b)"'
 store='<a class="btn alt" href="https://lastik.toprakgrupglobal.com.tr/">'+E(a[13])+'</a>' if s=='oto-lastikleri' else ''
 rtl='rtl' if l in ('fa','ar') else 'ltr'
 return f'''<!doctype html><html lang="{l}" dir="{rtl}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{E(title)}</title><meta name="description" content="{E(desc)}"><meta name="robots" content="index,follow,max-image-preview:large"><link rel="canonical" href="{current}">{alts}<meta property="og:type" content="website"><meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:url" content="{current}">{ogimg}<meta name="twitter:card" content="summary_large_image"><link rel="icon" href="/logo.svg" type="image/svg+xml"><link rel="stylesheet" href="/styles.css?v={VERSION}">{schema(product)}{schema(crumb)}</head><body data-page="urunler" data-lang="{l}"><div id="site-header"></div><main id="main-content"><section class="page-hero seo-product-hero"{hero}><div class="wrap"><div class="hero-inner"><div class="crumb"><a href="{home}">{E(a[0])}</a> / <a href="{path(l,'urunler')}">{E(a[1])}</a> / {E(name)}</div><h1>{E(name)}</h1><p>{E(desc)}</p><div class="actions"><a class="btn" href="{rfq}">{E(a[10])} →</a>{store}</div></div></div></section><section class="light"><div class="wrap"><div class="{'split' if image else ''}">{photo}<div class="trade-detail"><h2>{E(a[3])}</h2><dl class="trade-spec"><div><dt>{E(a[4])}</dt><dd>{E(f['spec'])}</dd></div><div><dt>{E(a[5])}</dt><dd>{E(f['shipping'])}</dd></div><div><dt>{E(a[6])}</dt><dd>{E(a[7])}</dd></div><div><dt>{E(a[8])}</dt><dd>{E(a[9])}</dd></div></dl><p>{E(a[12])}</p><a class="btn" href="{rfq}">{E(a[10])} →</a></div></div>{('<nav class="seo-related" aria-label="'+E(a[11])+'"><h2>'+E(a[11])+'</h2><ul>'+links+'</ul></nav>') if links else ''}</div></section></main><div id="site-footer"></div><script src="{prefix if l=='tr' else ''}site.js?v={VERSION}"></script></body></html>
'''
if __name__=='__main__':
 args=argparse.ArgumentParser();args.add_argument('--check',action='store_true');opts=args.parse_args()
 count=0
 for item in DATA:
  if item['preserve']:continue
  for l in LANGS:
   p=ROOT/path(l,item['slug']).lstrip('/');out=doc(item,l)
   if opts.check:
    assert p.read_text()==out, f'Generated product page differs: {p}'
   else:p.write_text(out)
   count+=1
 print(f'{count} localized product pages validated.')
