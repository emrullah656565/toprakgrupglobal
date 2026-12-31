(()=>{"use strict";
const catalog=document.getElementById("catalog"), detail=document.querySelector(".trade-detail");
if(!catalog&&!detail)return;
const locale=["tr","en","fa","ar"].includes(document.documentElement.lang)?document.documentElement.lang:"tr";
const labels={
tr:["Gösterge satış fiyatı","ton","kg","adet","konteyner","Min. sipariş","Menşe","Teslim","Geçerlilik","Vergiler hariç","Vergiler dahil","Vergiler teklif sırasında teyit edilir","Kesin fiyat ve stok yazılı teklifte teyit edilir."],
en:["Indicative selling price","metric ton","kg","piece","container","Min. order","Origin","Delivery","Valid through","Taxes excluded","Taxes included","Taxes confirmed in quotation","Final price and stock are confirmed in a written quotation."],
fa:["قیمت پیشنهادی فروش","تن","کیلوگرم","عدد","کانتینر","حداقل سفارش","مبدأ","تحویل","اعتبار تا","بدون مالیات","با مالیات","مالیات در پیشنهاد تأیید می‌شود","قیمت نهایی و موجودی در پیشنهاد کتبی تأیید می‌شود."],
ar:["سعر بيع استرشادي","طن متري","كغ","قطعة","حاوية","الحد الأدنى للطلب","المنشأ","التسليم","صالح حتى","الضرائب غير مشمولة","الضرائب مشمولة","تؤكد الضرائب في عرض السعر","يؤكد السعر النهائي والمخزون في عرض مكتوب."]
}[locale];
const formatLocale={tr:"tr-TR",en:"en-US",fa:"fa-IR",ar:"ar"}[locale],units={ton:labels[1],kg:labels[2],piece:labels[3],container:labels[4]},tax={exclusive:labels[9],inclusive:labels[10],confirm:labels[11]};
const cleanSlug=href=>{try{let u=new URL(href,location.origin);if(u.origin!==location.origin)return "";return u.pathname.split("/").pop().replace(/\.html$/,"")}catch{return ""}};
function localDate(iso){try{return new Intl.DateTimeFormat(formatLocale,{dateStyle:"medium",timeZone:"UTC",calendar:"gregory"}).format(new Date(iso+"T00:00:00Z"))}catch{return iso}}
function currentDate(){return new Intl.DateTimeFormat("sv-SE",{timeZone:"Europe/Istanbul",year:"numeric",month:"2-digit",day:"2-digit"}).format(new Date())}
const valid=p=>p&&/^[a-z0-9-]{1,80}$/.test(p.slug)&&["USD","EUR","TRY"].includes(p.currency)&&Object.hasOwn(units,p.unit)&&Object.hasOwn(tax,p.tax)&&Number.isFinite(Number(p.amount))&&Number(p.amount)>0&&Number.isFinite(Number(p.minimum))&&Number(p.minimum)>0&&/^\d{4}-\d{2}-\d{2}$/.test(p.valid_until)&&p.valid_until>=currentDate();
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n};
function block(p,compact){
 const box=el("section",undefined,"b2b-reference-price"+(compact?" is-compact":""));box.dataset.priceSlug=p.slug;box.setAttribute("aria-label",labels[0]);
 box.append(el("div",labels[0],"b2b-price-label"));
 box.append(el("div",new Intl.NumberFormat(formatLocale,{maximumFractionDigits:4}).format(Number(p.amount))+" "+p.currency+" / "+units[p.unit],"b2b-price-amount"));
 if(p.specification)box.append(el("p",String(p.specification),"b2b-price-spec"));
 const fields=el("dl",undefined,"b2b-price-facts");const fmt=new Intl.NumberFormat(formatLocale,{maximumFractionDigits:4});
 for(const [label,value] of [[labels[5],fmt.format(Number(p.minimum))+" "+units[p.unit]],[labels[6],String(p.origin)],[labels[7],String(p.term)+" · "+String(p.place)],[labels[8],localDate(p.valid_until)]]){const row=el("div");row.append(el("dt",label),el("dd",value));fields.append(row)}
 box.append(fields,el("p",tax[p.tax]+". "+labels[12],"b2b-price-note"));return box;
}
let prices=new Map();
function update(){
 if(catalog)for(const card of catalog.children){
  const link=card.querySelector("a.catalog-detail"),slug=link?cleanSlug(link.getAttribute("href")):"",p=prices.get(slug),old=card.querySelector(".b2b-reference-price");
  if(old&&!p)old.remove();
  if(p&&!old){const h=card.querySelector("h2");if(h)h.after(block(p,true))}
 }
 if(detail){const p=prices.get(cleanSlug(location.href)),old=detail.querySelector(".b2b-reference-price");if(old&&!p)old.remove();if(p&&!old){const anchor=detail.querySelector("dl.trade-spec")||detail.querySelector("h2");if(anchor)anchor.before(block(p,false))}}
}
const controller=new AbortController();const timeout=setTimeout(()=>controller.abort(),35000);
fetch("https://portal.toprakgrupglobal.com.tr/api/public/prices",{credentials:"omit",cache:"no-store",signal:controller.signal}).then(r=>{if(!r.ok)throw Error("prices unavailable");return r.json()}).then(data=>{
 if(!Array.isArray(data.prices))return;prices=new Map(data.prices.filter(valid).map(p=>[p.slug,p]));if(!prices.size)return;
 const css=document.createElement("link");css.rel="stylesheet";css.href="/b2b-pricing.css?v=20261231";document.head.append(css);
 update();if(catalog)new MutationObserver(update).observe(catalog,{childList:true});
}).catch(()=>{/* Existing quote workflow stays available if the pricing API is offline. */}).finally(()=>clearTimeout(timeout));
})();