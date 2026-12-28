/* Build separate HTML catalogues from the single maintained Turkish source and shared translation map. */
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm');
const root=path.resolve(__dirname,'..'), read=p=>fs.readFileSync(path.join(root,p),'utf8');
const code=read('b2b-catalog.js'), first=code.slice(0,code.indexOf('function tr(s)'));
const localization=vm.runInNewContext(first+';({dict,logisticsCriteria})',{location:{search:''},URLSearchParams,document:{documentElement:{lang:'tr'}}});
const criteriaSource=code.slice(code.indexOf('const criteria=['),code.indexOf('const indexByName'));
const specs=vm.runInNewContext(criteriaSource+';({criteria,criteriaNames})');
const langs=['tr','en','fa','ar'], base='https://toprakgrupglobal.com.tr';
const localePath=l=>l==='tr'?'/b2b.html':'/'+l+'/b2b.html';
const catalogUrls=Object.fromEntries(langs.map(l=>[l,base+localePath(l)])); catalogUrls['x-default']=catalogUrls.tr;
const meta={
tr:['Uluslararası ürün kataloğu','Demir-çelik, GPPS, PP, gıda, endüstriyel parça, lastik ve bitüm için B2B ürün kataloğu. Teknik bilgi, ambalaj, teslimat ve kurumsal teklif.','tr_TR'],
en:['International product catalogue','B2B sourcing catalogue for steel, GPPS, PP, food, industrial parts, tyres and bitumen. Product specifications, packaging, delivery and RFQs.','en_US'],
fa:['کاتالوگ بین‌المللی محصولات','کاتالوگ تأمین فولاد، GPPS، PP، مواد غذایی، قطعات صنعتی، لاستیک و قیر؛ مشخصات فنی، بسته‌بندی، تحویل و درخواست قیمت.','fa_IR'],
ar:['كتالوج المنتجات الدولي','كتالوج توريد الصلب وGPPS وPP والأغذية وقطع الغيار والإطارات والبيتومين؛ المواصفات والتعبئة والتسليم وطلبات عروض الأسعار.','ar']
};
const esc=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const alt=Object.entries(catalogUrls).map(([l,u])=>'<link rel="alternate" hreflang="'+l+'" href="'+u+'">').join('');
const products=JSON.parse(read('scripts/product-pages.json'));
const byKey=new Map(products.map(p=>[p.key,p]));
const detailLabel=['Ürün detayları','Product details','جزئیات محصول','تفاصيل المنتج'];
const template=read('b2b.html').replace(/<script type="application\/ld\+json" data-seo-catalog>[\s\S]*?<\/script>/g,'').replace(/<a class="catalog-detail"[^>]*>[\s\S]*?<\/a>/g,'').replace(/<link rel="alternate" hreflang="[^"]+" href="[^"]+">/g,'').replace(/<meta property="og:locale"[^>]*>/g,'').replace(/<meta name="twitter:[^"]+"[^>]*>/g,'');
const removeOld=(s,regex)=>s.replace(regex,'');
function generate(lang){
 const idx=langs.indexOf(lang),tr=s=>localization.dict.get(s)?.[idx]||s;
 const [title,description,locale]=meta[lang];
 let html=template.replace(/<html lang="[^"]+"(?: dir="[^"]+")?>/,'<html lang="'+lang+'" dir="'+(['fa','ar'].includes(lang)?'rtl':'ltr')+'">').replace(/<title>[\s\S]*?<\/title>/,'<title>'+esc(title)+' | Toprak Grup Global</title>').replace(/<meta name="description" content="[^"]*">/,'<meta name="description" content="'+esc(description)+'">').replace(/<link rel="canonical" href="[^"]+">/,'<link rel="canonical" href="'+catalogUrls[lang]+'">'+alt).replace(/<meta property="og:title" content="[^"]*">/,'<meta property="og:title" content="'+esc(title)+' | Toprak Grup Global">').replace(/<meta property="og:description" content="[^"]*">/,'<meta property="og:description" content="'+esc(description)+'">').replace(/<meta property="og:url" content="[^"]*">/,'<meta property="og:url" content="'+catalogUrls[lang]+'"><meta property="og:locale" content="'+locale+'"><meta name="twitter:card" content="summary"><meta name="twitter:title" content="'+esc(title)+' | Toprak Grup Global"><meta name="twitter:description" content="'+esc(description)+'">');
 // Use original product key for image reuse and localized, product-specific static technical content.
 html=html.replace(/<article\b[^>]*>[\s\S]*?<\/article>/g,a=>{
    const title=a.match(/<h2>([^<]+)<\/h2>/)?.[1],group=a.match(/<p class="category-label">([^<]+)<\/p>/)?.[1];
    const i=specs.criteriaNames.indexOf(title),row=specs.criteria[i],g=localization.logisticsCriteria.find(x=>x[0]===group);
    if(row)a=a.replace(/<p>Teklif için belirtin · [^<]+<\/p>/,'<p>'+esc(tr('Teklif için belirtin')+' · '+row[1+idx])+'</p>');
    if(g)a=a.replace(/<p>Paketleme ve teslimat · [^<]+<\/p>/,'<p>'+esc(tr('Paketleme ve teslimat')+' · '+g[1+idx])+'</p>');
    a=a.replace(/<img ([^>]*?)alt="[^"]+"/,(_,attrs)=>'<img '+attrs.replace(/data-product="[^"]+"\s*/,'')+'data-product="'+esc(title)+'" alt="'+esc(tr(title))+'"');
    const product=byKey.get(title);
    if(product)a=a.replace('</article>','<a class="catalog-detail" href="'+(lang==='tr'?'/':'/'+lang+'/')+product.slug+'.html">'+detailLabel[idx]+'</a></article>');
    return a;
 });
 html=html.replace(/<small class="index-products">([^<]+)<\/small>/g,(_,s)=>'<small class="index-products">'+s.split(' · ').map(x=>esc(tr(x))).join(' · ')+'</small>');
 html=html.replace(/>([^<>]+)</g,(_,s)=>{
   const trimmed=s.trim(), translated=tr(trimmed);
   return '>'+ (translated===trimmed?s:s.replace(trimmed,esc(translated)))+'<';
 });
 html=html.replace(/>33 ürün gösteriliyor</,'>'+['33 ürün gösteriliyor','33 products','۳۳ محصول','33 منتجًا'][idx]+'<');
 html=html.replace(/id="homeLink" href="[^"]+"/,'id="homeLink" href="'+(lang==='tr'?'/index.html':'/'+lang+'/index.html')+'"');
 html=html.replace(/(https:\/\/portal\.toprakgrupglobal\.com\.tr\/b2b\/(?:rfq|login|track))(?:\?lang=tr)?(?=[#"])/g,'$1?lang='+lang);
 html=html.replace(/href="(?:\/b2b\.html)?\?category=/g,'href="'+localePath(lang)+'?category=');
 html=html.replace(/<option value="(tr|en|fa|ar)"(?: selected)?>/g,(_,l)=>'<option value="'+l+'"'+(l===lang?' selected':'')+'>');
 html=html.replace(/placeholder="GPPS, çelik, muz…"/,'placeholder="'+esc(['GPPS, çelik, muz…','GPPS, steel, bananas…','GPPS، فولاد، موز…','GPPS، فولاذ، موز…'][idx])+'"');
 const list={'@context':'https://schema.org','@type':'ItemList','name':title,'url':catalogUrls[lang],'numberOfItems':products.length,'itemListElement':products.map((p,i)=>({'@type':'ListItem','position':i+1,'name':p.locales[lang].name,'url':base+(lang==='tr'?'/':'/'+lang+'/')+p.slug+'.html'}))};
 html=html.replace('</head>','<script type="application/ld+json" data-seo-catalog>'+JSON.stringify(list).replace(/</g,'\\u003c')+'</script></head>');
 return html;
}
const generated=Object.fromEntries(langs.map(l=>[localePath(l).slice(1),generate(l)]));
const sitemap=read('sitemap.xml').replace(/\s*<url>\s*<loc>https:\/\/toprakgrupglobal\.com\.tr\/(?:en\/|fa\/|ar\/)?b2b\.html<\/loc>[\s\S]*?<\/url>/g,'');
const newEntries=langs.map(l=>'  <url>\n    <loc>'+catalogUrls[l]+'</loc>\n'+Object.entries(catalogUrls).map(([k,v])=>'    <xhtml:link rel="alternate" hreflang="'+k+'" href="'+v+'"/>').join('\n')+'\n  </url>').join('\n');
generated['sitemap.xml']=sitemap.replace(/\s*<\/urlset>/,'\n'+newEntries+'\n</urlset>');
if(process.argv.includes('--check')){
 for(const [p,data] of Object.entries(generated))if(read(p)!==data)throw Error('Generated file differs: '+p);
}else for(const [p,data] of Object.entries(generated)){fs.mkdirSync(path.dirname(path.join(root,p)),{recursive:true});fs.writeFileSync(path.join(root,p),data)}
console.log('Four crawlable catalogue locales and reciprocal sitemap links verified.');
