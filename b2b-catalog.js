
const langs=['tr','en','fa','ar'],requested=new URLSearchParams(location.search).get('lang'),lang=langs.includes(requested)?requested:langs.includes(document.documentElement.lang)?document.documentElement.lang:'tr',dict=new Map([["Ana Sayfa","Home","خانه","الرئيسية"],["Teklif Sepeti","RFQ basket","سبد استعلام","سلة طلب العرض"],["Müşteri girişi","Customer login","ورود مشتری","دخول العملاء"],["Uluslararası ürün kataloğu","International product catalogue","کاتالوگ بین‌المللی محصولات","كتالوج المنتجات الدولي"],["Ürünleri inceleyin, miktarları belirleyin ve kurumsal teklif talebinizi hazırlayın.","Browse products, specify quantities and prepare your RFQ.","محصولات و مقادیر را انتخاب و درخواست قیمت ثبت کنید.","تصفح المنتجات وحدد الكميات وأعد طلب عرض السعر."],["Ürün ara","Search products","جستجوی محصول","بحث المنتجات"],["Kategori","Category","دسته‌بندی","الفئة"],["Tüm kategoriler","All categories","همه دسته‌ها","جميع الفئات"],["Teklif sepeti","RFQ basket","سبد استعلام","سلة طلب العرض"],["Hazırlanan ürün listesi","Selected products","محصولات انتخابی","المنتجات المختارة"],["Ürün listesini kopyala","Copy product list","کپی فهرست محصولات","نسخ قائمة المنتجات"],["Teklif talebine devam et","Continue to RFQ","ادامه درخواست قیمت","متابعة طلب العرض"],["Teknik bilgi","Technical information","اطلاعات فنی","المعلومات الفنية"],["Miktar ve birim","Quantity and unit","مقدار و واحد","الكمية والوحدة"],["Teklif sepetine ekle","Add to RFQ basket","افزودن به سبد استعلام","إضافة إلى سلة الطلب"],["Kaldır","Remove","حذف","إزالة"],["Demir ve Çelik","Iron and steel","آهن و فولاد","الحديد والصلب"],["Plastik ve Petrokimya","Plastics and petrochemicals","پلاستیک و پتروشیمی","البلاستيك والبتروكيماويات"],["Endüstriyel Yedek Parça","Industrial spare parts","قطعات یدکی صنعتی","قطع الغيار الصناعية"],["Gıda ve Bakliyat","Food and pulses","مواد غذایی و حبوبات","الأغذية والبقوليات"],["Meyve ve Sebze","Fruit and vegetables","میوه و سبزیجات","الفواكه والخضروات"],["Baharat ve Tohum","Spices and seeds","ادویه و دانه‌ها","التوابل والبذور"],["Lastik ve Kauçuk","Tyres and rubber","لاستیک و کائوچو","الإطارات والمطاط"],["Bitüm ve Asfalt","Bitumen and asphalt","قیر و آسفالت","البيتومين والأسفلت"],["İnşaat Malzemeleri","Construction materials","مصالح ساختمانی","مواد البناء"],["Tedarik talebi — stok ve fiyat teyide tabidir.","Supply inquiry — stock and price subject to confirmation.","استعلام تأمین — موجودی و قیمت نیازمند تأیید است.","طلب توريد — المخزون والسعر رهن التأكيد."],["Menşe: teklif sırasında doğrulanır","Origin: confirmed during quotation","مبدأ: هنگام استعلام تأیید می‌شود","المنشأ: يؤكد عند تقديم العرض"],["Teknik özellikler, menşe, ambalaj ve minimum miktar teklif sırasında doğrulanır.","Specifications, origin, packaging and minimum quantity are confirmed during quotation.","مشخصات، مبدأ، بسته‌بندی و حداقل مقدار هنگام استعلام تأیید می‌شوند.","تؤكد المواصفات والمنشأ والتعبئة والحد الأدنى عند تقديم العرض."]].map(r=>[r[0],r]));for(const row of [["Çelik boru","Steel pipe","لوله فولادی","أنابيب فولاذية"],["Çelik profil","Steel profile","پروفیل فولادی","مقاطع فولاذية"],["Köşebent","Angle steel","نبشی","زوايا فولاذية"],["U profil","U channel","ناودانی","مقاطع U"],["Çelik sac","Steel sheet","ورق فولادی","صفائح فولاذية"],["Plastik hammaddeleri","Plastic raw materials","مواد اولیه پلاستیک","مواد بلاستيكية خام"],["Rulman","Bearings","بلبرینگ","محامل"],["Hidrolik pompa","Hydraulic pump","پمپ هیدرولیک","مضخة هيدروليكية"],["Filtre","Filters","فیلتر","مرشحات"],["Dişli","Gears","چرخ‌دنده","تروس"],["İş makinesi parçaları","Heavy equipment parts","قطعات ماشین‌آلات سنگین","قطع المعدات الثقيلة"],["Fasulye","Beans","لوبیا","فاصوليا"],["Bakla","Broad beans","باقلا","فول"],["Şeker","Sugar","شکر","سكر"],["Yer fıstığı","Peanuts","بادام زمینی","فول سوداني"],["Muz","Bananas","موز","موز"],["Karpuz","Watermelon","هندوانه","بطيخ"],["Domates","Tomatoes","گوجه فرنگی","طماطم"],["Hurma","Dates","خرما","تمور"],["Rezene","Fennel","رازیانه","شمر"],["Anason","Anise","انیسون","يانسون"],["Karaman kimyonu","Caraway","زیره سیاه","كراوية"],["Otomotiv lastikleri","Automotive tyres","لاستیک خودرو","إطارات السيارات"],["Lastik granülü","Rubber granules","گرانول لاستیک","حبيبات المطاط"],["Yapı malzemeleri","Building materials","مصالح ساختمانی","مواد البناء"],["Proje bazlı inşaat malzemeleri","Project construction supplies","مصالح پروژه‌ای","مواد بناء للمشاريع"],["Bitüm 50/70","Bitumen 50/70","قیر 50/70","بيتومين 50/70"],["Bitüm 60/70","Bitumen 60/70","قیر 60/70","بيتومين 60/70"],["Bitüm 70/100","Bitumen 70/100","قیر 70/100","بيتومين 70/100"],["Bitüm 80/100","Bitumen 80/100","قیر 80/100","بيتومين 80/100"]])dict.set(row[0],row);for(const [name,source] of [['Muz Ticareti','Muz'],['Karpuz Ticareti','Karpuz'],['Hurma Ticareti','Hurma'],['Domates Ticareti','Domates'],['Şeker Ticareti','Şeker'],['Plastik Hammaddeler','Plastik hammaddeleri'],['Lastik Granülü','Lastik granülü'],['Otomotiv Lastikleri','Otomotiv lastikleri']]){
 const translations=dict.get(source);
 if(translations)dict.set(name,[name,...translations.slice(1)])
}
for(const line of `Çelik Yapı Ürünleri|Structural steel|فولاد ساختمانی|الصلب الإنشائي
Ekvador ve Hindistan kaynaklı muz tedariki.|Bananas from Ecuador and India.|تأمین موز از اکوادور و هند.|توريد الموز من الإكوادور والهند.
Ekvador · Hindistan|Ecuador · India|اکوادور · هند|الإكوادور · الهند
Seçkin üretim bölgelerinden taze karpuz ticareti.|Fresh watermelons from selected growing regions.|هندوانه تازه از مناطق منتخب.|بطيخ طازج من مناطق زراعية مختارة.
Kalite ve süreklilik odaklı hurma tedariki.|Regular supply of quality dates.|تأمین مستمر خرمای باکیفیت.|توريد مستمر لتمور عالية الجودة.
İran kaynaklı taze domates tedariki.|Fresh tomatoes from Iran.|گوجه فرنگی تازه ایران.|توريد الطماطم الطازجة من إيران.
İran|Iran|ایران|إيران
Brezilya'dan tedarik edilen şekerin Afganistan pazarına sevki.|Brazilian sugar for the Afghan market.|ارسال شکر برزیل به بازار افغانستان.|شحن السكر البرازيلي إلى السوق الأفغانية.
Brezilya → Afganistan|Brazil → Afghanistan|برزیل ← افغانستان|البرازيل ← أفغانستان
Geri dönüşüm ve sanayi uygulamalarına yönelik lastik granülü.|Rubber granules for recycling and industrial applications.|گرانول لاستیک برای بازیافت و صنعت.|حبيبات المطاط لإعادة التدوير والصناعة.
Endüstriyel üretim için GPPS 1540 plastik hammaddesi.|GPPS 1540 for industrial manufacturing.|مواد اولیه GPPS 1540 برای تولید صنعتی.|مادة GPPS 1540 للإنتاج الصناعي.
Üretim ihtiyaçlarına uygun polimer ve plastik hammaddeler.|Polymers and plastics for manufacturing.|مواد اولیه پلیمری و پلاستیکی برای تولید.|بوليمرات ومواد بلاستيكية للتصنيع.
İnşaat ve sanayi projeleri için çelik ürünler.|Steel for construction and industrial projects.|فولاد برای پروژه‌های صنعتی و ساختمانی.|منتجات الصلب للبناء والمشاريع الصناعية.
Farklı araç segmentleri için lastik tedariki.|Tyres for a range of vehicle types.|لاستیک برای انواع خودرو.|إطارات لمختلف فئات المركبات.
Uluslararası|International|بین‌المللی|دولي
Örn. 24 ton|E.g. 24 tonnes|مثلاً ۲۴ تن|مثلاً 24 طنًا
Liste kopyalandı|List copied|فهرست کپی شد|تم نسخ القائمة
Seçili listeyi manuel kopyalayın|Copy the selection manually|متن انتخاب شده را کپی کنید|انسخ النص المحدد يدويًا
Ürün listesi en fazla 3000 karakter olabilir.|Maximum 3000 characters.|حداکثر ۳۰۰۰ نویسه.|الحد الأقصى 3000 حرف.
Ürün listeniz teklif formuna otomatik aktarılır.|Your items will be transferred to the quote form.|فهرست به فرم درخواست منتقل می‌شود.|تُنقل القائمة إلى نموذج عرض السعر تلقائيًا.
Teknik özellikler ve belgeler teklif sırasında teyit edilir.|Specifications and documents are confirmed during quotation.|مشخصات و مدارک هنگام استعلام تأیید می‌شوند.|تؤكد المواصفات والمستندات عند تقديم عرض السعر.
Ürün kategorileri|Product categories|دسته‌های محصولات|فئات المنتجات
Teklif takibi|Track a quote|پیگیری استعلام|متابعة عرض السعر
Ürün bulunamadı.|No products found.|محصولی یافت نشد.|لم توجد منتجات.
Teknik çizim|Technical illustration|طرح فنی|رسم توضيحي
Sepete eklendi|Added to basket|به سبد افزوده شد|تمت الإضافة إلى السلة
Katalog yükleniyor…|Loading catalogue…|در حال بارگذاری…|جارٍ تحميل الكتالوج…
Güncel stok ve fiyat bilgileri teklif sırasında doğrulanır.|Current stock and pricing are confirmed at quotation.|موجودی و قیمت هنگام استعلام تأیید می‌شوند.|يتم تأكيد التوفر والسعر عند تقديم عرض السعر.`.split('\n')){
 const row=line.split('|');dict.set(row[0],row)
}
for(const row of [["Çelik yapı ürünleri", "Structural steel", "فولاد ساختمانی", "الصلب الإنشائي"], ["Teklif talebi oluştur →", "Request a quote →", "درخواست قیمت ←", "طلب عرض سعر ←"], ["Teklif formunu doğrudan aç", "Open the RFQ form directly", "باز کردن مستقیم فرم استعلام", "فتح نموذج الطلب مباشرة"], ["Beklemeyi durdur", "Stop waiting", "توقف انتظار", "إيقاف الانتظار"], ["Tekrar dene", "Try again", "تلاش دوباره", "إعادة المحاولة"], ["Alternatif iletişim (ürün listeniz otomatik eklenir)", "Alternative contact (your product list is included)", "تماس جایگزین (فهرست محصولات اضافه می‌شود)", "تواصل بديل (تُضاف قائمة المنتجات)"], ["WhatsApp ile görüş", "Contact via WhatsApp", "تماس در واتساپ", "التواصل عبر واتساب"], ["E-posta ile görüş", "Contact by email", "تماس با ایمیل", "التواصل بالبريد الإلكتروني"], ["Bu seçenekler resmi teklif kaydı veya takip kodu oluşturmaz. Mesajı kendiniz gönderirsiniz.", "These options do not create an official RFQ or tracking code. You send the message yourself.", "این گزینه‌ها درخواست رسمی یا کد پیگیری ایجاد نمی‌کنند؛ پیام را خودتان ارسال می‌کنید.", "لا تنشئ هذه الخيارات طلباً رسمياً أو رمز متابعة؛ ترسل الرسالة بنفسك."], ["Teklif sunucusuna bağlanılıyor. Ürün listeniz korunuyor; form hazır olduğunda açılacak.", "Connecting to the RFQ server. Your list is saved; the form will open when ready.", "در حال اتصال به سرور استعلام؛ فهرست حفظ می‌شود و فرم پس از آماده شدن باز می‌شود.", "جارٍ الاتصال بخادم الطلبات. قائمتك محفوظة وسيُفتح النموذج عند جاهزيته."], ["Sunucu henüz hazır değil. Tekrar deneyebilir veya alternatif iletişim seçeneklerini kullanabilirsiniz.", "The server is not ready yet. Retry or use an alternative contact option.", "سرور هنوز آماده نیست. دوباره تلاش کنید یا از راه ارتباطی جایگزین استفاده کنید.", "الخادم ليس جاهزاً بعد. أعد المحاولة أو استخدم وسيلة تواصل بديلة."], ["Paketleme ve teslimat", "Packaging and delivery", "بسته‌بندی و تحویل", "التعبئة والتسليم"], ["Teklif için belirtin", "Specify for quotation", "برای استعلام مشخص کنید", "يرجى تحديد"], ["Ürün", "Product", "محصول", "المنتج"], ["Diğer", "Other", "سایر", "أخرى"], ["Proje şartnamesi, metraj, teslim programı", "Project specifications, quantities, delivery schedule", "مشخصات پروژه، مقادیر، برنامه تحویل", "مواصفات المشروع والكميات وجدول التوريد"], ["Proje bazlı tedarik; ürün ve görsel proje şartnamesine göre seçilir.", "Project-based sourcing; products and images are selected against the project specification.", "تأمین پروژه‌ای؛ محصول و تصویر براساس مشخصات پروژه انتخاب می‌شود.", "توريد حسب المشروع؛ تُختار المنتجات والصور وفق مواصفاته."], ["Teklif talebi", "Request for quotation", "درخواست قیمت", "طلب عرض سعر"], ["Lütfen fiyat, menşe, ambalaj ve teslimat koşullarını bildiriniz.", "Please confirm price, origin, packaging and delivery terms.", "لطفاً قیمت، مبدأ، بسته‌بندی و شرایط تحویل را اعلام کنید.", "يرجى تأكيد السعر والمنشأ والتعبئة وشروط التسليم."], ["Etkileşimli sepet için JavaScript gerekir; ürün listesi ve teklif bağlantıları aşağıda kullanılabilir.", "JavaScript is needed for the interactive basket; product information and quote links remain available.", "برای سبد تعاملی جاوااسکریپت لازم است؛ اطلاعات و پیوندهای استعلام در دسترس هستند.", "يلزم جافاسكريبت للسلة التفاعلية؛ تظل معلومات المنتجات وروابط الطلب متاحة."]])dict.set(row[0],row);
for(const row of [["Karbon Siyahı","Carbon black","کربن سیاه (دوده صنعتی)","أسود الكربون"],["Kauçuk ve endüstriyel uygulamalar için karbon siyahı tedarik talebi.","Carbon black sourcing for rubber and industrial applications.","درخواست تأمین دوده صنعتی برای کاربردهای لاستیکی و صنعتی.","توريد أسود الكربون للتطبيقات المطاطية والصناعية."],["Talep edilen sınıf (ör. N330, N550), COA, SDS, ambalaj, miktar ve teslim yeri teklif sırasında teyit edilir.","Requested grade (e.g. N330, N550), COA, SDS, packaging, quantity and delivery location are confirmed during quotation.","گرید درخواستی (مانند N330 و N550)، COA، SDS، بسته‌بندی، مقدار و محل تحویل هنگام استعلام تأیید می‌شود.","تؤكد الدرجة المطلوبة (مثل N330 وN550) وCOA وSDS والتعبئة والكمية والوجهة عند تقديم عرض السعر."],["Ürün örneği","Reference product","نمونه محصول","عينة منتج"]])dict.set(row[0],row);
const logisticsCriteria=[["Demir ve Çelik", "Bağ/koli veya palet, net tonaj, yükleme ve varış limanı, talep edilen kalite belgesi.", "Bundles or pallets, net tonnage, loading and destination port, required quality certificate.", "بندیل یا پالت، تناژ خالص، محل بارگیری و مقصد، گواهی کیفیت درخواستی.", "حزم أو منصات، الوزن الصافي، ميناء التحميل والوجهة وشهادة الجودة المطلوبة."], ["Plastik ve Petrokimya", "Torba, jumbo veya dökme ambalaj; parti miktarı, COA/TDS talebi ve teslim noktası.", "Bag, jumbo or bulk; lot quantity, requested COA/TDS and delivery point.", "کیسه، جامبو یا فله؛ مقدار محموله، درخواست COA/TDS و محل تحویل.", "أكياس أو جامبو أو سائب؛ كمية الدفعة وطلب COA/TDS ونقطة التسليم."], ["Endüstriyel Yedek Parça", "Parça numarası, adet, koruyucu ambalaj ve sevkiyat adresi; uygunluk belgeleri talep üzerine.", "Part number, unit count, protective packaging, delivery address and requested conformity documents.", "شماره قطعه، تعداد، بسته‌بندی محافظ و نشانی تحویل؛ مدارک انطباق در صورت درخواست.", "رقم القطعة والعدد والتعبئة الواقية وعنوان التسليم ووثائق المطابقة المطلوبة."], ["Gıda ve Bakliyat", "Net ağırlık, çuval/koli, hasat veya üretim yılı, istenen analiz ve gıda belgeleri; varış noktası.", "Net weight, sacks or cartons, harvest or production year, required analyses and food documents; destination.", "وزن خالص، کیسه یا کارتن، سال برداشت یا تولید، آزمایش و مدارک غذایی موردنیاز؛ مقصد.", "الوزن الصافي والأكياس أو الكراتين وسنة الحصاد أو الإنتاج والتحاليل والوثائق المطلوبة والوجهة."], ["Meyve ve Sebze", "Kalibre, koli net ağırlığı, sıcaklık/soğuk zincir gereksinimi, hasat zamanı ve varış noktası.", "Size, carton net weight, temperature/cold-chain needs, harvest timing and destination.", "اندازه، وزن خالص کارتن، نیاز دمایی یا زنجیره سرد، زمان برداشت و مقصد.", "الحجم والوزن الصافي للكرتون ومتطلبات الحرارة والسلسلة الباردة وموعد الحصاد والوجهة."], ["Baharat ve Tohum", "Saflık ve nem beklentisi, paket net ağırlığı, analiz belgesi ve teslim noktası.", "Purity and moisture requirements, pack net weight, analysis certificate and delivery point.", "خلوص و رطوبت موردنیاز، وزن خالص بسته، گواهی آزمایش و محل تحویل.", "متطلبات النقاء والرطوبة والوزن الصافي للعبوة وشهادة التحليل ونقطة التسليم."], ["Lastik ve Kauçuk", "Adet veya ton, palet/jumbo ambalaj tercihi, ürün sınıfı ve teslimat yeri.", "Units or tonnes, pallet/jumbo packaging preference, product grade and delivery location.", "تعداد یا تن، ترجیح بسته‌بندی پالت یا جامبو، رده محصول و محل تحویل.", "العدد أو الأطنان وتفضيل تعبئة المنصات أو الجامبو وفئة المنتج ومكان التسليم."], ["Bitüm ve Asfalt", "Dökme, varil veya jumbo ambalaj tercihi; net tonaj, kalite analizi, varış limanı ve teslim şekli.", "Bulk, drum or jumbo packaging; net tonnage, quality analysis, destination port and delivery terms.", "فله، بشکه یا جامبو؛ تناژ خالص، آزمایش کیفیت، بندر مقصد و شرایط تحویل.", "تعبئة سائبة أو براميل أو جامبو؛ الوزن الصافي وتحليل الجودة وميناء الوجهة وشروط التسليم."], ["İnşaat Malzemeleri", "Metraj, proje şartnamesi, ambalaj ve kademeli teslimat takvimi; teslimat noktası.", "Quantities, project specifications, packing and phased delivery schedule; delivery point.", "مقادیر، مشخصات پروژه، بسته‌بندی و برنامه تحویل مرحله‌ای؛ محل تحویل.", "الكميات ومواصفات المشروع والتعبئة وجدول التسليم المرحلي ونقطة التسليم."]];
function tr(s){return dict.get(s)?.[langs.indexOf(lang)]||s}document.documentElement.lang=lang;document.documentElement.dir=['fa','ar'].includes(lang)?'rtl':'ltr';document.getElementById('language').value=lang;const localePath=l=>l==='tr'?'/b2b.html':'/'+l+'/b2b.html';const localeURL=(l)=>{const u=new URL(location.href);u.pathname=localePath(l);u.searchParams.delete('lang');return u};document.getElementById('language').onchange=e=>{location.href=localeURL(e.target.value)};if(requested&&langs.includes(requested)&&location.pathname!==localePath(lang)){location.replace(localeURL(lang));}else if(requested){history.replaceState(null,'',localeURL(lang))};const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);while(walker.nextNode()){const n=walker.currentNode;if(n.parentElement.tagName!=='SCRIPT'&&dict.has(n.nodeValue.trim()))n.nodeValue=tr(n.nodeValue.trim())}
document.title=tr('Uluslararası ürün kataloğu')+' | Toprak Grup Global';document.getElementById('homeLink').href=lang==='tr'?'/index.html':'/'+lang+'/index.html';document.querySelector('.site-footer a').href='https://portal.toprakgrupglobal.com.tr/b2b/track?lang='+lang;document.querySelector('.site-footer a[href*="kvkk-aydinlatma.html"]').href=lang==='tr'?'/kvkk-aydinlatma.html':'/'+lang+'/kvkk-aydinlatma.html';document.getElementById('search').placeholder=({tr:'GPPS, çelik, muz…',en:'GPPS, steel, bananas…',fa:'GPPS، فولاد، موز…',ar:'GPPS، فولاذ، موز…'})[lang];
for(const node of document.querySelectorAll('.index-products'))node.textContent=node.textContent.split(' · ').map(tr).join(' · ');
const api='https://portal.toprakgrupglobal.com.tr' , catalog=document.getElementById('catalog'), status=document.getElementById('status'), basket=new Map();try{for(const [k,v] of JSON.parse(sessionStorage.getItem('tgg-basket')||'[]'))basket.set(normalize(v.title),v)}catch{}let products=[];const draftQuantities=new Map();const groups=[["Demir ve Çelik",["Çelik boru","Çelik profil","Köşebent","U profil","Çelik sac","Çelik yapı ürünleri"]],["Plastik ve Petrokimya",["GPPS 1540","PP","Plastik hammaddeleri"]],["Endüstriyel Yedek Parça",["Rulman","Hidrolik pompa","Filtre","Dişli","İş makinesi parçaları"]],["Gıda ve Bakliyat",["Fasulye","Bakla","Şeker","Yer fıstığı"]],["Meyve ve Sebze",["Muz","Karpuz","Domates","Hurma"]],["Baharat ve Tohum",["Rezene","Anason","Karaman kimyonu"]],["Lastik ve Kauçuk",["Otomotiv lastikleri","Lastik granülü","Karbon Siyahı"]],["Bitüm ve Asfalt",["Bitüm 50/70","Bitüm 60/70","Bitüm 70/100","Bitüm 80/100"]],["İnşaat Malzemeleri",["Yapı malzemeleri","Proje bazlı inşaat malzemeleri"]]];const category=document.getElementById("category");for(const [name] of groups){const o=el("option",name);o.value=name;category.append(o)}for(const a of document.querySelectorAll('.static-index a')){const u=new URL(a.href);u.pathname=localePath(lang);u.searchParams.delete('lang');a.href=u; if(u.searchParams.has('category'))a.addEventListener('click',e=>{e.preventDefault();category.value=u.searchParams.get('category');document.getElementById('search').value='';render();document.querySelector('.filters').scrollIntoView({block:'start'});history.replaceState(null,'',u)})}const selected=new URLSearchParams(location.search).get("category");if(groups.some(([n])=>n===selected))category.value=selected;category.onchange=render;function normalize(s){const key=s.trim().toLocaleLowerCase("tr").replace(/\s+ticareti$/,"");return key==="plastik hammaddeler"?"plastik hammaddeleri":key}function mergeProducts(live){const seenAliases=new Set();const result=live.filter(p=>{const key=normalize(p.title);if(seenAliases.has(key))return false;seenAliases.add(key);return true}).map(p=>({...p,category:normalize(p.title)==='plastik hammaddeleri'?groups[1][0]:normalize(p.title)==='çelik yapı ürünleri'?groups[0][0]:groups.find(([g,items])=>items.some(n=>normalize(p.title).includes(normalize(n))))?.[0]||(/çelik/i.test(p.title)?"Demir ve Çelik":/plastik/i.test(p.title)?"Plastik ve Petrokimya":"Diğer")}));for(const [g,items] of groups)for(const n of items)if(!result.some(p=>normalize(p.title)===normalize(n)))result.push({id:"inquiry-"+g+"-"+n,title:n,category:g,summary:n==="Karbon Siyahı"?"Kauçuk ve endüstriyel uygulamalar için karbon siyahı tedarik talebi.":"Tedarik talebi — stok ve fiyat teyide tabidir.",country:"",body:n==="Karbon Siyahı"?"Talep edilen sınıf (ör. N330, N550), COA, SDS, ambalaj, miktar ve teslim yeri teklif sırasında teyit edilir.":"Teknik özellikler, menşe, ambalaj ve minimum miktar teklif sırasında doğrulanır."});return result}
function el(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=tr(text);return n}
// Original product schematics. Coordinates and path data are local constants.
const drawings = {
 pipe:'M51 65L132 23A24 24 0 0 1 154 65L73 107A24 24 0 1 1 51 65 M51 65A24 24 0 0 1 73 107 M62 72a14 14 0 1 0 .1 0',
 profile:'M34 66L120 22L166 40V80L80 120L34 102Z M34 66L80 83L166 40 M80 83V120 M44 79L70 89V107L44 97Z',
 angle:'M34 60L122 19L133 24V55L165 68V79L76 118L34 102Z M34 60L45 65L133 24 M45 65V94L133 55 M45 94L76 106L165 68 M76 106V118',
 channel:'M34 60L122 19L133 24V55L155 63V32L166 37V79L76 118L34 102Z M34 60L45 65L133 24 M45 65V94L133 55 M45 94L66 102V72L155 32 M66 72L76 77L166 37 M76 77V118',
 sheet:'M22 61L103 21L178 51L96 93Z M22 71L96 103L178 61 M22 81L96 113L178 71',
 steel:'M26 60L116 17L172 37V46L148 58V73L172 82L81 124L26 103V94L48 85V77L26 69Z M26 60L81 81L172 37 M81 81V90L60 82V106L81 115V124 M60 82L148 43 M60 106L148 66 M26 94L81 115',
 bearing:'M100 16a54 54 0 1 0 .01 0 M100 25a45 45 0 1 0 .01 0 M100 42a28 28 0 1 0 .01 0 M100 50a20 20 0 1 0 .01 0',
 pump:'M51 41H124L145 58V94L128 107H51Z M51 52H39V97H51 M39 68H19V82H39 M147 65H174V90H147 M78 41V24H105V41 M68 41V107 M120 41V107 M94 58a16 16 0 1 0 .1 0 M78 24H105',
 filter:'M54 33A46 13 0 1 0 146 33A46 13 0 1 0 54 33 M80 33A20 6 0 1 0 120 33A20 6 0 1 0 80 33 M54 33V102C54 121 146 121 146 102V33 M54 46C54 63 146 63 146 46 M54 90C54 107 146 107 146 90 M67 56V97M80 60V100M93 61V102M106 61V102M119 60V100M132 56V97',
 gear:'M100 28a42 42 0 1 0 .1 0 M100 52a18 18 0 1 0 .1 0 M100 44a26 26 0 1 0 .1 0',
 machine:'M39 96H110A12 12 0 0 1 110 120H39A12 12 0 0 1 39 96 M33 77H91L100 92H33Z M50 77V46H76L88 77 M88 64L129 18L144 23L168 84L158 86L132 36L96 78 M158 86L138 99L128 97Q140 126 177 104L168 84 M45 108H101',
 banana:'M34 54Q80 109 141 43L149 19L160 24L153 47C147 124 51 134 31 63Z M38 65Q94 129 152 43 M34 54L41 45Q88 76 138 34L149 19',
 melon:'M40 68A59 52 0 1 0 158 68A59 52 0 1 0 40 68 M99 16C46 27 46 110 99 120C152 110 152 27 99 16 M99 16Q80 70 99 120Q118 70 99 16 M100 16L116 8',
 tomato:'M98 39C43 10 19 86 72 110C124 134 186 73 139 39Q126 29 98 39Z M98 39L73 23L94 29L105 14L108 31L135 24L115 42L128 55L101 48L84 60Z M62 50Q52 62 57 74',
 dates:'M56 97C15 60 98 8 109 49C116 75 75 117 56 97Z M66 88Q92 64 94 47 M100 100C69 79 148 36 154 71Q157 118 100 100Z M105 93L144 73',
 bean:'M38 45C54 15 103 30 92 55C81 79 63 51 59 83C50 117 18 88 38 45Z M111 97C89 79 117 59 131 66C152 76 142 35 164 48C185 65 152 121 111 97Z',
 sugar:'M30 73L60 58L89 72V104L59 119L30 105Z M30 73L59 87L89 72 M59 87V119 M93 73L123 58L152 72V104L122 119L93 105Z M93 73L122 87L152 72 M122 87V119 M61 33L91 18L120 32V63L90 78L61 63Z M61 33L90 47L120 32 M90 47V78',
 nut:'M45 85C25 50 67 30 92 48C114 64 134 13 158 46C181 78 150 102 120 89Q99 80 85 94Q62 105 45 85Z M44 66L75 92M51 49L91 85M76 47L113 80M108 57L144 87M131 43L159 70M55 83L82 50M77 92L109 57M111 80L140 44M130 88L159 60',
 tyre:'M76 19C30 29 25 124 83 121L118 121C169 113 178 20 124 19Z M117 19C73 22 61 106 108 121 M120 42C95 53 93 100 119 98C142 93 150 35 120 42Z M53 35L69 43L90 35 M43 58L60 66L80 58 M42 81L59 89L76 81 M50 103L66 111L82 103',
 barrel:'M53 30A47 13 0 1 0 147 30A47 13 0 1 0 53 30 M53 30V104C53 124 147 124 147 104V30 M53 54C53 73 147 73 147 54 M53 81C53 100 147 100 147 81 M112 29a8 4 0 1 0 .1 0',
 building:'M31 113V56L88 24L148 47V113Z M88 24V113M31 56L88 79L148 47 M51 64V113 M69 72V113 M111 68V113 M130 58V113 M20 114H175 M110 32V16H169V23H110 M159 23V64L166 71L159 78',
 seed:'M53 98Q41 65 87 29Q106 72 53 98Z M53 98L83 42 M89 103Q102 58 155 62Q143 106 89 103Z M89 103L144 69 M112 41Q122 14 153 29Q141 53 112 41Z',
 pellets:'M35 91L91 31L164 91L100 120Z'
};
function diagram(type,number){
 const ring=type==='bearing'||type==='gear';
 const extra=ring?Array.from({length:type==='gear'?12:10},(_,i)=>type==='gear'?'<path transform="rotate('+30*i+' 100 70)" d="M92 28L94 16H106L108 28"/>':'<circle transform="rotate('+36*i+' 100 70)" cx="100" cy="34" r="7"/>').join(''):
 type==='pellets'?Array.from({length:18},(_,i)=>'<ellipse cx="'+(58+i%6*16+(Math.floor(i/6)%2)*6)+'" cy="'+(65+Math.floor(i/6)*12)+'" rx="6" ry="4"/>').join(''):'';
 const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 180"><defs><linearGradient id="bg" x2="1" y2="1"><stop stop-color="#0d283e"/><stop offset="1" stop-color="#245470"/></linearGradient><pattern id="g" width="18" height="18" patternUnits="userSpaceOnUse"><path d="M0 18V0H18" fill="none" stroke="#a4d5ef" opacity=".13"/></pattern></defs><path fill="url(#bg)" d="M0 0H320V180H0Z"/><path fill="url(#g)" d="M0 0H320V180H0Z"/><g transform="translate(60 19)" stroke-linejoin="round" stroke-linecap="round"><path fill="#ffffff0a" stroke="#e5f5fc" stroke-width="2.5" d="'+drawings[type]+'"/><g stroke="#ecbc6a" fill="none" stroke-width="2.4">'+extra+'</g></g><g stroke="#ecbc6a" fill="none"><path d="M19 32V17H35 M285 163H301V148 M68 156H252 M68 153V159 M252 153V159"/></g></svg>';
 return 'data:image/svg+xml;charset=utf-8,'+encodeURIComponent(svg)
}
const criteria=[
 ["pipe","Dış çap × et kalınlığı (mm), boy, çelik kalitesi veya standardı, dikişli/dikişsiz ve varsa kaplama","Outside diameter × wall thickness (mm), length, steel grade or standard, welded or seamless, and coating if required","قطر بیرونی × ضخامت دیواره (میلی‌متر)، طول، گرید یا استاندارد فولاد، درزدار یا بدون درز و پوشش در صورت نیاز","القطر الخارجي × سماكة الجدار (مم)، الطول، درجة الفولاذ أو المواصفة، ملحوم أو غير ملحوم، والطلاء عند الحاجة"],
 ['profile','Kesit, et kalınlığı, uzunluk','Section, wall thickness, length','مقطع، ضخامت، طول','المقطع والسماكة والطول'],
 ['angle','Kanat ölçüleri, kalınlık, kalite','Leg sizes, thickness, grade','ابعاد بال، ضخامت، گرید','أبعاد الأجنحة والسماكة والدرجة'],
 ['channel','Profil serisi, yükseklik, boy','Channel series, height, length','سری ناودانی، ارتفاع، طول','السلسلة والارتفاع والطول'],
 ['sheet','En, boy, kalınlık, yüzey','Width, length, thickness, finish','عرض، طول، ضخامت، سطح','العرض والطول والسماكة والتشطيب'],
 ['pellets','GPPS 1540 · MFR, renk, ambalaj','GPPS 1540 · MFR, colour, packaging','GPPS 1540 · شاخص جریان مذاب، رنگ، بسته‌بندی','GPPS 1540 · معدل تدفق المصهور واللون والتعبئة'],
 ['pellets','PP · Homopolimer veya kopolimer, MFR','PP · Homopolymer or copolymer, MFR','PP · هموپلیمر یا کوپلیمر، شاخص جریان مذاب','PP · بوليمر متجانس أو مشترك ومعدل التدفق'],
 ['pellets','Polimer türü, sınıf, kullanım alanı','Polymer type, grade, application','نوع پلیمر، گرید، کاربرد','نوع البوليمر والدرجة والاستخدام'],
 ['bearing','İç ve dış çap, genişlik, boşluk sınıfı','Bore, outer diameter, width, clearance','قطر داخلی و خارجی، پهنا، لقی','القطر الداخلي والخارجي والعرض والخلوص'],
 ['pump','Debi, çalışma basıncı, mil tipi','Flow rate, working pressure, shaft type','دبی، فشار کاری، نوع محور','التدفق وضغط التشغيل ونوع العمود'],
 ['filter','OEM kodu, mikron değeri, bağlantı','OEM code, micron rating, connection','کد قطعه، درجه فیلتراسیون، اتصال','رقم القطعة ودقة الترشيح والوصلة'],
 ['gear','Modül, diş sayısı, mil çapı','Module, tooth count, shaft diameter','مدول، تعداد دندانه، قطر محور','الموديول وعدد الأسنان وقطر العمود'],
 ['machine','Makine modeli, seri ve parça numarası','Machine model, serial and part number','مدل، شماره سریال و شماره قطعه','طراز الآلة والرقم التسلسلي ورقم القطعة'],
 ['bean','Çeşit, kalibre, hasat yılı','Variety, size, harvest year','نوع، اندازه، سال برداشت','الصنف والحجم وسنة الحصاد'],
 ['bean','Tane boyu, nem, paket ağırlığı','Bean size, moisture, pack weight','اندازه، رطوبت، وزن بسته','حجم الحبة والرطوبة ووزن العبوة'],
 ['sugar','ICUMSA renk değeri, polarizasyon, ambalaj','ICUMSA colour, polarisation, packaging','رنگ ایکومسا، پلاریزاسیون، بسته‌بندی','لون إيكومسا والاستقطاب والتعبئة'],
 ['nut','Kalibre, kabuk durumu, aflatoksin analizi','Size, shelling, aflatoxin analysis','اندازه، وضعیت پوست، آزمایش آفلاتوکسین','الحجم والقشرة وتحليل الأفلاتوكسين'],
 ['banana','Kalibre, olgunluk, koli ağırlığı','Size, ripeness, carton weight','اندازه، رسیدگی، وزن کارتن','الحجم والنضج ووزن الصندوق'],
 ['melon','Adet ağırlığı, çeşit, Brix','Fruit weight, variety, Brix','وزن هر عدد، نوع، بریکس','وزن الثمرة والصنف والبريكس'],
 ['tomato','Çeşit, çap, olgunluk derecesi','Variety, diameter, ripeness','نوع، قطر، رسیدگی','الصنف والقطر ودرجة النضج'],
 ['dates','Çeşit, nem oranı, paket tipi','Variety, moisture, pack type','نوع، رطوبت، بسته‌بندی','الصنف والرطوبة ونوع العبوة'],
 ['seed','Saflık, nem, uçucu yağ oranı','Purity, moisture, volatile oil','خلوص، رطوبت، اسانس','النقاء والرطوبة والزيت الطيار'],
 ['seed','Menşe, saflık, hasat yılı','Origin, purity, harvest year','مبدأ، خلوص، سال برداشت','المنشأ والنقاء وسنة الحصاد'],
 ['seed','Botanik ad, saflık, nem','Botanical name, purity, moisture','نام گیاه، خلوص، رطوبت','الاسم النباتي والنقاء والرطوبة'],
 ['tyre','Ebat, yük ve hız endeksi, mevsim','Size, load and speed ratings, season','ابعاد، شاخص بار و سرعت، فصل','المقاس ومؤشر الحمولة والسرعة والموسم'],
 ['pellets','Tane aralığı, elek analizi, lif ve metal oranı','Grain size, sieve analysis, fibre and metal content','دانه‌بندی، آزمایش الک، الیاف و فلز','حجم الحبيبات وتحليل المنخل ونسبة الألياف والمعادن'],
 ...['50/70','60/70','70/100','80/100'].map(g=>['barrel',g+' · Penetrasyon standardı, yumuşama noktası, ambalaj',g+' · Penetration standard, softening point, packaging',g+' · استاندارد نفوذ، نقطه نرمی، بسته‌بندی',g+' · معيار الاختراق ونقطة الليونة والتعبئة']),
 ['building','Malzeme sınıfı, ölçü, uygulama alanı','Material class, dimensions, application','رده مصالح، ابعاد، کاربرد','فئة المواد والأبعاد والاستخدام'],
 ['building','Proje şartnamesi, metraj, teslim programı','Project specifications, quantities, delivery schedule','مشخصات پروژه، مقادیر، برنامه تحویل','مواصفات المشروع والكميات وجدول التوريد'],
 ['steel','Kesit standardı, kalite, boy, kaplama','Section standard, grade, length, coating','استاندارد مقطع، گرید، طول، پوشش','معيار المقطع والدرجة والطول والطلاء']
];
// Map specification rows by their own explicit names, not by catalogue group order.
const criteriaNames=['Çelik boru','Çelik profil','Köşebent','U profil','Çelik sac','GPPS 1540','PP','Plastik hammaddeleri','Rulman','Hidrolik pompa','Filtre','Dişli','İş makinesi parçaları','Fasulye','Bakla','Şeker','Yer fıstığı','Muz','Karpuz','Domates','Hurma','Rezene','Anason','Karaman kimyonu','Otomotiv lastikleri','Lastik granülü','Bitüm 50/70','Bitüm 60/70','Bitüm 70/100','Bitüm 80/100','Yapı malzemeleri','Proje bazlı inşaat malzemeleri','Çelik yapı ürünleri'];
const indexByName=new Map(criteriaNames.map((name,i)=>[normalize(name),i]));
indexByName.set('plastik hammaddeler',indexByName.get('plastik hammaddeleri'));
function specification(p){
 const i=indexByName.get(normalize(p.title));
 const row=criteria[i];
 if(!row)return {src:null,description:['Teklif için belirtin · Ürün standardı, ölçü, miktar, menşe ve teslim şekli','Specify for quotation · Product standard, size, quantity, origin and delivery terms','برای استعلام مشخص کنید · استاندارد، اندازه، مقدار، مبدأ و شرایط تحویل','يرجى تحديد · المواصفة والأبعاد والكمية والمنشأ وشروط التسليم'][langs.indexOf(lang)]};
 return {src:diagram(row[0],i+1),description:['Teklif için belirtin','Specify for quotation','برای استعلام مشخص کنید','يرجى تحديد'][langs.indexOf(lang)]+' · '+row[1+langs.indexOf(lang)]}
}
document.getElementById('customerLogin').href=api+'/b2b/login?lang='+lang;
const photoKey = title => normalize(title);
const suppliedPhotos = new Map([
  [
    "Yapı malzemeleri",
    "/images/b2b/yapi-malzemeleri.webp"
  ],
  [
    "Bitüm 50/70",
    "/images/b2b/bitum-50-70.webp"
  ],
  [
    "Bitüm 60/70",
    "/images/b2b/bitum-60-70.webp"
  ],
  [
    "Bitüm 70/100",
    "/images/b2b/bitum-70-100.webp"
  ],
  [
    "Anason",
    "/images/b2b/anason.webp"
  ],
  [
    "Karaman kimyonu",
    "/images/b2b/karaman-kimyonu.webp"
  ],
  [
    "Bitüm 80/100",
    "/images/b2b/bitum-80-100.webp"
  ],
  [
    "Yer fıstığı",
    "/images/b2b/yer-fistigi.webp"
  ],
  [
    "Rezene",
    "/images/b2b/rezene.webp"
  ],
  [
    "Bakla",
    "/images/b2b/bakla.webp"
  ],
  [
    "İş makinesi parçaları",
    "/images/b2b/is-makinesi-parcalari.webp"
  ],
  [
    "Fasulye",
    "/images/b2b/fasulye.webp"
  ],
  [
    "Filtre",
    "/images/b2b/filtre.webp"
  ],
  [
    "Dişli",
    "/images/b2b/disli.webp"
  ],
  [
    "Rulman",
    "/images/b2b/rulman.webp"
  ],
  [
    "Hidrolik pompa",
    "/images/b2b/hidrolik-pompa.webp"
  ],
  [
    "U profil",
    "/images/b2b/u-profil.webp"
  ],
  [
    "Plastik hammaddeleri",
    "/images/b2b/plastik-hammaddeleri.webp"
  ],
  [
    "PP",
    "/images/b2b/pp.webp"
  ],
  [
    "Çelik sac",
    "/images/b2b/celik-sac.webp"
  ],
  [
    "Çelik profil",
    "/images/b2b/celik-profil.webp"
  ],
  [
    "Köşebent",
    "/images/b2b/kosebent.webp"
  ],
  [
    "Otomotiv lastikleri",
    "/images/b2b/otomotiv-lastikleri.webp"
  ],
  [
    "Çelik boru",
    "/images/b2b/celik-boru.webp"
  ],
  [
    "Çelik yapı ürünleri",
    "/images/b2b/celik-yapi-urunleri.webp"
  ],
  [
    "Lastik granülü",
    "/images/b2b/lastik-granulu.webp"
  ],
  [
    "GPPS 1540",
    "/images/b2b/gpps-1540.webp"
  ],
  [
    "Şeker",
    "/images/b2b/seker.webp"
  ],
  [
    "Hurma",
    "/images/b2b/hurma.webp"
  ],
  [
    "Domates",
    "/images/b2b/domates.webp"
  ],
  [
    "Muz",
    "/images/b2b/muz.webp"
  ],
  [
    "Karpuz",
    "/images/b2b/karpuz.webp"
  ],

].map(([title, src]) => [photoKey(title), src]));
for(const [title,src] of [["Hurma","/images/b2b/mazafati-fotograf.jpg"],["Lastik granülü","/images/b2b/lastik-granulu-bigbag-fotograf.jpg"],["Bitüm 50/70","/images/b2b/rafine-bitum-fotograf.jpg"],["Bitüm 60/70","/images/b2b/rafine-bitum-fotograf.jpg"],["Bitüm 70/100","/images/b2b/rafine-bitum-fotograf.jpg"],["Bitüm 80/100","/images/b2b/rafine-bitum-fotograf.jpg"],["Karbon Siyahı","/images/b2b/karbon-siyahi-fotograf.png"],["Proje bazlı inşaat malzemeleri","/images/b2b/proje-insaat-fotograf.jpg"]])suppliedPhotos.set(photoKey(title),src);
const referencePhotos=new Set(["/images/b2b/mazafati-fotograf.jpg","/images/b2b/lastik-granulu-bigbag-fotograf.jpg","/images/b2b/rafine-bitum-fotograf.jpg","/images/b2b/karbon-siyahi-fotograf.png","/images/b2b/proje-insaat-fotograf.jpg"]);
const photoCache=new Map([...catalog.querySelectorAll("img")].map(img=>[photoKey(img.dataset.product||img.alt)+"|"+img.getAttribute("src"),img]));
const techText={tr:['Teknik talep formu','PDF / yazdır','Katalog bilgileri; üretici teknik veri sayfası veya kalite sertifikası değildir. Ölçümler ve belgeler teklif sırasında doğrulanır.'],en:['Technical request sheet','Print / PDF','Catalogue information only; not a manufacturer datasheet or quality certificate. Measurements and documents are confirmed during quotation.'],fa:['فرم درخواست مشخصات فنی','چاپ / PDF','اطلاعات کاتالوگ است و گواهی کیفیت یا برگه فنی تولیدکننده نیست. مشخصات و اسناد هنگام ارائه پیشنهاد تأیید می‌شوند.'],ar:['نموذج طلب المواصفات الفنية','طباعة / PDF','معلومات الكتالوج فقط وليست ورقة بيانات المصنع أو شهادة جودة. يتم تأكيد المواصفات والوثائق أثناء تقديم العرض.']};
function technicalSheet(p,spec){
 const w=window.open('','_blank');if(!w)return;
 w.opener=null;
 const d=w.document;d.documentElement.lang=lang;d.documentElement.dir=['ar','fa'].includes(lang)?'rtl':'ltr';
 d.title=tr(p.title)+' · '+techText[lang][0];
 const css=d.createElement('style');css.textContent='body{max-width:760px;margin:35px auto;padding:18px;font:16px/1.5 Arial;color:#17354b}h1{border-bottom:3px solid #bb9449;padding-bottom:10px}p{white-space:pre-wrap;overflow-wrap:anywhere}button{padding:12px 20px;background:#17354b;color:white;border:0;border-radius:5px}@media print{button{display:none}}';d.head.append(css);
 const add=(tag,value)=>{const n=d.createElement(tag);n.textContent=value;d.body.append(n);return n};
 add('p','TOPRAK GRUP GLOBAL');add('h1',tr(p.title));add('h2',techText[lang][0]);
 for(const v of [p.category,p.summary,p.country,p.body,spec?.description])if(v)add('p',tr(v));
 add('p',techText[lang][2]);add('button',techText[lang][1]).onclick=()=>w.print();
}
const productPageMap=new Map(Object.entries({"Çelik boru":"celik-boru","Çelik profil":"celik-profil","Köşebent":"kosebent","U profil":"u-profil","Çelik sac":"celik-sac","Çelik yapı ürünleri":"celik-yapi-urunleri","GPPS 1540":"gpps-1540","PP":"pp","Plastik hammaddeleri":"plastik-hammaddeler","Rulman":"rulman","Hidrolik pompa":"hidrolik-pompa","Filtre":"filtre","Dişli":"disli","İş makinesi parçaları":"is-makinesi-parcalari","Fasulye":"fasulye","Bakla":"bakla","Şeker":"seker-ticareti","Yer fıstığı":"yer-fistigi","Muz":"muz-ticareti","Karpuz":"karpuz-ticareti","Domates":"iran-domatesi","Hurma":"hurma-ticareti","Rezene":"rezene","Anason":"anason","Karaman kimyonu":"karaman-kimyonu","Otomotiv lastikleri":"oto-lastikleri","Lastik granülü":"lastik-granulu","Bitüm 50/70":"bitum-50-70","Bitüm 60/70":"bitum-60-70","Bitüm 70/100":"bitum-70-100","Bitüm 80/100":"bitum-80-100","Yapı malzemeleri":"yapi-malzemeleri","Proje bazlı inşaat malzemeleri":"proje-bazli-insaat-malzemeleri","Karbon Siyahı":"karbon-siyahi","Muz Ticareti":"muz-ticareti","Karpuz Ticareti":"karpuz-ticareti","Domates Ticareti":"iran-domatesi","Hurma Ticareti":"hurma-ticareti","Şeker Ticareti":"seker-ticareti","Lastik Granülü":"lastik-granulu","Otomotiv Lastikleri":"oto-lastikleri","Plastik Hammaddeler":"plastik-hammaddeler","Çelik Yapı Ürünleri":"celik-yapi-urunleri"}).map(([name,slug])=>[normalize(name),slug]));
function productDetailLink(title){const slug=productPageMap.get(normalize(title));if(!slug)return null;const link=document.createElement("a");link.className="catalog-detail";link.href=(lang==="tr"?"/":"/"+lang+"/")+slug+".html";link.textContent={tr:"Ürün detayları",en:"Product details",fa:"جزئیات محصول",ar:"تفاصيل المنتج"}[lang];return link}
function render(){catalog.replaceChildren();const q=document.getElementById('search').value.toLocaleLowerCase('tr');for(const p of products.filter(p=>(!category.value||p.category===category.value)&&[p.title,tr(p.title),p.summary,p.country].join(' ').toLocaleLowerCase('tr').includes(q))){const a=el('article');const spec=specification(p),localPhoto=suppliedPhotos.get(photoKey(p.title)),remotePhoto=p.image_url&&/^\/media\/\d+$/.test(p.image_url)?api+p.image_url:null,isProject=normalize(p.title)==="proje bazlı inşaat malzemeleri",src=localPhoto||remotePhoto||(isProject?null:spec?.src);if(isProject)a.classList.add("project-inquiry");
if(src){const cacheKey=photoKey(p.title)+'|'+src;const cached=photoCache.get(cacheKey);const img=cached||el('img');img.alt=(src=== "/images/b2b/rafine-bitum-fotograf.jpg"?({tr:'Rafine bitüm örneği',en:'Refined bitumen sample',fa:'نمونه قیر پالایش‌شده',ar:'عينة بيتومين مكرر'})[lang]:tr(p.title))+(src===spec?.src?' · '+tr('Teknik çizim'):referencePhotos.has(src)?' · '+tr('Ürün örneği'):'');img.width=320;img.height=180;img.decoding='async';img.loading=catalog.children.length<2?'eager':'lazy';if(catalog.children.length===0)img.fetchPriority='high';const alternatives=[...new Set([remotePhoto,spec?.src].filter(x=>x&&x!==src))];img.onerror=()=>{const next=alternatives.shift();if(next){if(next===spec?.src)img.alt=tr(p.title)+' · '+tr('Teknik çizim');img.src=next}else img.onerror=null};if(!cached){img.src=src;photoCache.set(cacheKey,img)}a.append(img)}
const cat=el('p',p.category||'Ürün');cat.className='category-label';a.append(cat);a.append(el('h2',p.title),el('p',isProject?'Proje bazlı tedarik; ürün ve görsel proje şartnamesine göre seçilir.':p.summary),el('p',p.country||'Menşe: teklif sırasında doğrulanır'));const d=el('details');d.append(el('summary','Teknik bilgi'),el('p',p.body||'Teknik özellikler ve belgeler teklif sırasında teyit edilir.'));if(spec)d.append(el('p',spec.description));const logistics=logisticsCriteria.find(x=>x[0]===p.category);if(logistics){const logisticsText=el('p');logisticsText.textContent=tr('Paketleme ve teslimat')+' · '+logistics[1+langs.indexOf(lang)];d.append(logisticsText)}a.append(d);const detail=productDetailLink(p.title);if(detail)a.append(detail);const sheet=el('button',techText[lang][0]);sheet.type='button';sheet.className='secondary';sheet.onclick=()=>technicalSheet(p,spec);const l=el('label','Miktar ve birim');const qty=el('input');qty.placeholder=tr('Örn. 24 ton');qty.required=true;qty.maxLength=100;qty.value=draftQuantities.get(photoKey(p.title))||'';qty.oninput=()=>draftQuantities.set(photoKey(p.title),qty.value);l.append(qty);const b=el('button','Teklif sepetine ekle');b.onclick=()=>{if(!qty.value.trim()){qty.value='';qty.reportValidity();return}basket.set(normalize(p.title),{title:p.title,qty:qty.value.trim()});draw();status.textContent=tr('Sepete eklendi')+' · '+tr(p.title)};a.append(l,b,sheet);catalog.append(a)}status.textContent=catalog.children.length?catalog.children.length+" "+({tr:"ürün gösteriliyor",en:"products",fa:"محصول",ar:"منتجات"})[lang]:tr("Ürün bulunamadı.")}
function draw(){try{sessionStorage.setItem('tgg-basket',JSON.stringify([...basket]))}catch{}document.getElementById("basketCount").textContent=String(basket.size);document.getElementById('mobileBasket').hidden=basket.size===0;document.getElementById('mobileBasketCount').textContent=String(basket.size);document.getElementById("rfq").disabled=basket.size===0||waiting;const list=document.getElementById('items');list.replaceChildren();for(const [id,p] of basket){const li=el('li',tr(p.title)+' — '+p.qty+' ');const b=el('button','Kaldır');b.onclick=()=>{basket.delete(id);draw()};li.append(b);list.append(li)}document.getElementById('summary').value=[...basket.values()].map(p=>tr(p.title)+(lang!=='tr'&&tr(p.title)!==p.title?' ('+p.title+')':'')+' — '+p.qty).join('\n');updateContact();if(!basket.size&&waiting)stopWaiting()}
document.getElementById('search').oninput=render;document.getElementById('copy').onclick=async()=>{const s=document.getElementById('summary');s.select();try{await navigator.clipboard.writeText(s.value);status.textContent=tr('Liste kopyalandı')}catch{status.textContent=tr('Seçili listeyi manuel kopyalayın')}};
const rfqBtn=document.getElementById('rfq'),waitPanel=document.getElementById('quoteWait'),waitStatus=document.getElementById('quoteStatus'),retry=document.getElementById('retryQuote'),cancel=document.getElementById('cancelWait'),direct=document.getElementById('directQuote'),contact=document.getElementById('contactOptions');
let serverReady=false,waitGeneration=0,waiting=false,activeProbe;
const summary=()=>document.getElementById('summary').value;
function updateContact(){
 const s=summary();contact.hidden=basket.size===0;
 const message='Toprak Grup Global · '+tr('Teklif talebi')+'\n'+s+'\n'+tr('Lütfen fiyat, menşe, ambalaj ve teslimat koşullarını bildiriniz.');
 document.getElementById('quoteWhatsApp').href='https://wa.me/905054728985?text='+encodeURIComponent(message);
 document.getElementById('quoteMail').href='mailto:toprake363@gmail.com?subject='+encodeURIComponent(tr('Teklif talebi')+' · Toprak Grup Global')+'&body='+encodeURIComponent(message);
 direct.href=api+'/b2b/rfq?lang='+lang+'#'+new URLSearchParams({products:s}).toString();
}
function stopWaiting(){waiting=false;waitGeneration++;activeProbe?.abort();waitPanel.hidden=true;rfqBtn.disabled=basket.size===0;retry.hidden=true;}
function probeReady(signal){return fetch(api+'/api/public/ready',{signal,credentials:'omit',cache:'no-store'}).then(r=>{if(!r.ok)throw Error('not ready');return r.json()}).then(data=>{if(data.status!=='ok')throw Error('not ready');serverReady=true;return true})}
async function continueQuote(){
 const s=summary();if(!s||s.length>3000){status.textContent=tr('Ürün listesi en fazla 3000 karakter olabilir.');return}
 updateContact();if(serverReady){location.href=direct.href;return}
 stopWaiting();waiting=true;const current=++waitGeneration;waitPanel.hidden=false;retry.hidden=true;rfqBtn.disabled=true;waitStatus.textContent=tr('Teklif sunucusuna bağlanılıyor. Ürün listeniz korunuyor; form hazır olduğunda açılacak.');
 const deadline=Date.now()+45000;
 while(waiting&&current===waitGeneration&&Date.now()<deadline){
   if(serverReady){location.href=direct.href;return}
   activeProbe=new AbortController();const timeout=setTimeout(()=>activeProbe.abort(),Math.min(8000,deadline-Date.now()));
   try{await probeReady(activeProbe.signal);if(waiting&&current===waitGeneration){updateContact();location.href=direct.href;return}}catch{}finally{clearTimeout(timeout)}
   if(waiting&&current===waitGeneration)await new Promise(r=>setTimeout(r,1500));
 }
 if(waiting&&current===waitGeneration){waiting=false;rfqBtn.disabled=basket.size===0;retry.hidden=false;waitStatus.textContent=tr('Sunucu henüz hazır değil. Tekrar deneyebilir veya alternatif iletişim seçeneklerini kullanabilirsiniz.');}
}
rfqBtn.onclick=continueQuote;retry.onclick=continueQuote;cancel.onclick=stopWaiting;
const selectedQuery=new URLSearchParams(location.search).get('q');if(selectedQuery)document.getElementById('search').value=selectedQuery.slice(0,100);
draw();products=mergeProducts([]);render();
const catalogController=new AbortController();const catalogTimeout=setTimeout(()=>catalogController.abort(),70000);
fetch(api+'/api/public/content?kind=product',{signal:catalogController.signal,credentials:'omit'}).then(r=>{if(!r.ok)throw Error();return r.json()}).then(d=>{if(!Array.isArray(d.content))throw Error('Invalid catalogue');serverReady=true;products=mergeProducts(d.content.filter(p=>p&&typeof p.title==='string'&&p.id!=null));const active=document.activeElement;/* Do not replace controls while a customer is using a product card. Updated data is rendered on the next deliberate search or category change. */if(!catalog.contains(active))render()}).catch(()=>{status.textContent=tr('Güncel stok ve fiyat bilgileri teklif sırasında doğrulanır.')}).finally(()=>clearTimeout(catalogTimeout));

;(()=>{if(!document.querySelector("#catalog"))return;const s=document.createElement("script");s.src="/b2b-pricing.js?v=20261231";s.async=true;document.head.append(s)})();
