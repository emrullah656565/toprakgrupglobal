"""Customer-facing labels in TR, EN, FA and AR. Never translate customer data."""

LANGS = {"tr": "Türkçe", "en": "English", "fa": "فارسی", "ar": "العربية"}
DATA = """account|Müşteri paneli|Customer account|پنل مشتری|حساب العميل
orders|Siparişlerim|My orders|سفارش‌های من|طلباتي
login|Müşteri girişi|Sign in|ورود مشتری|تسجيل الدخول
register|Kayıt ol|Register|ثبت‌نام|إنشاء حساب
logout|Çıkış|Sign out|خروج|تسجيل الخروج
company|Şirket|Company|شرکت|الشركة
email|E-posta|Email|ایمیل|البريد الإلكتروني
password|Şifre (en az 12 karakter)|Password (12 characters minimum)|رمز عبور (حداقل ۱۲ نویسه)|كلمة المرور (12 حرفًا على الأقل)
next|Sonraki|Next|بعدی|التالي
prev|Önceki|Previous|قبلی|السابق
continue|Devam et|Continue|ادامه|متابعة
rfq|Teklif iste|Request a quote|درخواست قیمت|طلب عرض سعر
products|Ürünler ve miktarlar|Products and quantities|کالاها و مقدار|المنتجات والكميات
destination|Varış yeri|Destination|مقصد|الوجهة
terms|Teslim şekli|Incoterms|شرایط تحویل|شروط التسليم
guest|Misafirler taleplerini takip koduyla izleyebilir. Sipariş takibi için göndermeden önce giriş yapıp sepete dönün.|Guests can track a request with a code. To track orders, sign in and return to your basket before submitting.|مهمانان با کد پیگیری می‌توانند درخواست را ببینند. برای پیگیری سفارش، پیش از ارسال وارد شوید و به سبد برگردید.|يمكن للضيوف متابعة الطلب بالرمز. لتتبع الطلبات سجّل الدخول ثم عد إلى السلة قبل الإرسال.
notice|Bilgileriniz teklif talebinizi değerlendirmek için kullanılır.|We use these details to assess your request.|از این اطلاعات برای بررسی درخواست استفاده می‌شود.|نستخدم هذه المعلومات لدراسة طلبك.
track|Teklif takibi|Track a quote|پیگیری درخواست|متابعة عرض السعر
code|Takip kodu|Tracking code|کد پیگیری|رمز التتبع
save|Özel takip kodunuzu saklayın.|Keep your tracking code private.|کد پیگیری را محرمانه نگه دارید.|احتفظ برمز التتبع بسرية.
received|Talep alındı|Request received|درخواست دریافت شد|تم استلام الطلب
rfq_review|Ürün listenizi ve firma bilgilerinizi kontrol edin. Talebiniz ancak formu gönderdiğinizde kaydedilir. Ardından takip kodu görüntülenir.|Review your product list and company information. Your request is recorded only when you submit the form. A tracking code will then be displayed.|فهرست کالاها و اطلاعات شرکت را بررسی کنید. درخواست شما فقط پس از ارسال فرم ثبت می‌شود و سپس کد پیگیری نمایش داده خواهد شد.|راجع قائمة المنتجات وبيانات الشركة. لا يُسجّل طلبك إلا بعد إرسال النموذج، ثم يظهر رمز التتبع.
rfq_example|Ürün adı veya modeli ile miktarı birlikte yazın (ör. Çelik köşebent — 24 ton). Yalnızca miktar yeterli değildir.|Enter the product name or model and quantity together (e.g. steel angle — 24 tons). Quantity alone is not sufficient.|نام یا مدل محصول و مقدار را با هم وارد کنید (مانند نبشی فولادی — ۲۴ تن). ذکر مقدار به‌تنهایی کافی نیست.|أدخل اسم المنتج أو طرازه والكمية معًا (مثل زاوية فولاذية — 24 طنًا). لا تكفي الكمية وحدها.
rfq_saved|Teklif talebiniz sisteme kaydedildi.|Your quote request has been recorded.|درخواست قیمت شما ثبت شد.|تم تسجيل طلب عرض السعر الخاص بك.
rfq_next|Aşağıdaki takip kodunu saklayın. Ticari fiyat teklifiniz firma tarafından incelendikten sonra hazırlanır; bu sayfa otomatik fiyat üretmez.|Keep the tracking code below. We will prepare your commercial quote after reviewing your request; this page does not generate an automatic price.|کد پیگیری زیر را نگه دارید. پیشنهاد تجاری پس از بررسی درخواست شما تهیه می‌شود؛ این صفحه قیمت خودکار تولید نمی‌کند.|احتفظ برمز التتبع أدناه. سيتم إعداد عرض السعر التجاري بعد مراجعة طلبك؛ لا تنشئ هذه الصفحة سعرًا تلقائيًا.
reviewing|İnceleniyor|Under review|در حال بررسی|قيد المراجعة
quoted|Teklif hazır|Quote ready|پیشنهاد آماده است|عرض السعر جاهز
closed|Kapandı|Closed|بسته شد|مغلق
confirmed|Onaylandı|Confirmed|تأیید شد|تم التأكيد
preparing|Hazırlanıyor|Preparing|در حال آماده‌سازی|قيد التجهيز
shipped|Yolda|In transit|در راه|قيد النقل
delivered|Teslim edildi|Delivered|تحویل داده شد|تم التسليم
cancelled|İptal edildi|Cancelled|لغو شد|تم الإلغاء
vehicle|Araç|Vehicle|خودرو|المركبة
container|Konteyner|Container|کانتینر|الحاوية
eta|Tahmini teslimat|Estimated delivery|تاریخ تحویل تخمینی|التسليم المتوقع
refs|Belge referansları|Document references|شماره اسناد|مراجع المستندات
history|Sipariş geçmişi|Order history|سوابق سفارش|سجل الطلب
empty|Henüz kayıt yok.|No records yet.|هنوز موردی ثبت نشده است.|لا توجد سجلات بعد.
forgot|Şifremi unuttum|Forgot password|رمز عبور را فراموش کردم|نسيت كلمة المرور
reset|Şifreyi yenile|Reset password|بازنشانی رمز عبور|إعادة تعيين كلمة المرور
verify|E-postayı doğrula|Verify email|تأیید ایمیل|تأكيد البريد الإلكتروني
resend|Doğrulama bağlantısı gönder|Send verification link|ارسال لینک تأیید|إرسال رابط التأكيد
sent|Uygun bir hesap varsa bağlantı e-postayla gönderilecek. Bağlantı 30 dakika geçerlidir.|If eligible, you will receive a link valid for 30 minutes.|در صورت امکان، لینک با اعتبار ۳۰ دقیقه به ایمیل شما ارسال می‌شود.|إذا كان الحساب مؤهلاً فستصلك رسالة برابط صالح لمدة 30 دقيقة.
verified|E-posta doğrulandı.|Email verified.|ایمیل تأیید شد.|تم تأكيد البريد الإلكتروني.
updated|Şifre güncellendi. Yeniden giriş yapın.|Password updated. Sign in again.|رمز تغییر کرد. دوباره وارد شوید.|تم تحديث كلمة المرور. سجّل الدخول مجددًا.
pending|E-posta doğrulaması gerekiyor.|Please verify your email.|ایمیل را تأیید کنید.|يرجى تأكيد البريد الإلكتروني.
unavailable|E-posta hizmeti şu anda kullanılamıyor.|Email is currently unavailable.|سرویس ایمیل در دسترس نیست.|خدمة البريد غير متاحة حاليًا.
invalid|Bilgileri veya bağlantıyı kontrol edin.|Check the details or link.|اطلاعات یا لینک را بررسی کنید.|تحقق من البيانات أو الرابط.
limited|Çok fazla deneme. Daha sonra tekrar deneyin.|Too many attempts. Try again later.|تلاش بیش از حد. بعداً امتحان کنید.|محاولات كثيرة. حاول لاحقًا.
expires|Bu tek kullanımlık bağlantı 30 dakika geçerlidir. İstekte bulunmadıysanız mesajı yok sayın.|This one-time link expires in 30 minutes. Ignore this message if you did not request it.|این لینک یک‌بار مصرف ۳۰ دقیقه معتبر است. اگر درخواست نکردید، پیام را نادیده بگیرید.|هذا الرابط للاستخدام مرة واحدة وصالح لمدة 30 دقيقة. تجاهل الرسالة إذا لم تطلبها.
quote|Teklif|Quote|پیشنهاد قیمت|عرض سعر
order|Sipariş|Order|سفارش|طلب
amount|Teklif toplamı|Total quote|مبلغ کل پیشنهاد|إجمالي العرض
valid_until|Geçerlilik tarihi|Valid until|اعتبار تا|صالح حتى
notes|Ticari koşullar|Commercial terms|شرایط تجاری|الشروط التجارية
accepted|Teklif kabul edildi|Quote accepted|پیشنهاد پذیرفته شد|تم قبول العرض
declined|Teklif reddedildi|Quote declined|پیشنهاد رد شد|تم رفض العرض
pending_decision|Yanıt bekleniyor|Awaiting response|در انتظار پاسخ|بانتظار الرد
expired|Teklif süresi doldu|Quote expired|پیشنهاد منقضی شده|انتهت صلاحية العرض
accept|Teklifi kabul et|Accept quote|پذیرش پیشنهاد|قبول العرض
decline|Teklifi reddet|Decline quote|رد پیشنهاد|رفض العرض
catalog|Ürün kataloğu|Product catalogue|کاتالوگ محصولات|كتالوج المنتجات
payment|iyzico ile ödeme|Pay with iyzico|پرداخت با iyzico|الدفع عبر iyzico
payment_review|Ödeme doğrulaması bekleniyor. Yeni ödeme başlatmayın; firmayla iletişime geçin.|Payment verification pending. Do not initiate another payment; contact us.|تأیید پرداخت در انتظار است؛ پرداخت دیگری آغاز نکنید و تماس بگیرید.|التحقق من الدفع قيد الانتظار. لا تبدأ دفعة أخرى وتواصل معنا.
payment_pending|Ödeme tamamlanmadı veya doğrulanıyor.|Payment not completed or being verified.|پرداخت تکمیل نشده یا در حال بررسی است.|لم يكتمل الدفع أو يجري التحقق منه.
payment_paid|Ödeme sağlayıcı tarafından doğrulandı.|Payment verified by provider.|پرداخت توسط ارائه‌دهنده تأیید شد.|تم التحقق من الدفع من مزود الخدمة.
payment_resume|Ödeme sayfasına dön|Return to payment page|بازگشت به صفحه پرداخت|العودة إلى صفحة الدفع
payment_refresh|Ödeme durumunu sorgula|Check payment status|استعلام وضعیت پرداخت|التحقق من حالة الدفع
payment_test|TEST ORTAMI — gerçek tahsilat yapılmaz.|TEST MODE — no real charge.|محیط آزمایشی — بدون برداشت واقعی.|وضع الاختبار — لا تحصيل حقيقي.
payment_notice|Ödeme için gerekli kimlik, iletişim ve adres bilgileri iyzico'ya güvenli bağlantıyla iletilir; kart bilgilerinizi yalnızca iyzico ekranında girin. Ödeme başlamadan önce teklif tutarını ve koşullarını kontrol edin.|Required identity, contact and address details are transmitted to iyzico securely; enter card details only on iyzico's page. Check your quote amount and terms before continuing.|اطلاعات هویتی، تماس و نشانی لازم به‌صورت امن به iyzico ارسال می‌شود. اطلاعات کارت را فقط در صفحه iyzico وارد کنید و مبلغ و شرایط را بررسی کنید.|يتم إرسال بيانات الهوية والاتصال والعنوان المطلوبة بأمان إلى iyzico. أدخل بيانات البطاقة على صفحة iyzico فقط وتحقق من مبلغ العرض وشروطه.
payment_consent|Ödeme için gerekli bilgilerin iyzico'ya iletilmesini onaylıyorum.|I agree to transmit the required details to iyzico for payment.|با ارسال اطلاعات لازم به iyzico برای پرداخت موافقم.|أوافق على إرسال البيانات المطلوبة إلى iyzico للدفع.
payer_name|Ad|First name|نام|الاسم الأول
payer_surname|Soyad|Surname|نام خانوادگی|اسم العائلة
payer_id|Kimlik numarası (iyzico için)|Identity number (for iyzico)|شماره هویت (برای iyzico)|رقم الهوية (لـ iyzico)
payer_phone|Telefon (ülke koduyla)|Phone (with country code)|تلفن با کد کشور|الهاتف مع رمز الدولة
billing_address|Fatura adresi|Billing address|نشانی صورتحساب|عنوان الفاتورة
billing_city|Fatura şehri|Billing city|شهر صورتحساب|مدينة الفاتورة
billing_country|Fatura ülkesi|Billing country|کشور صورتحساب|بلد الفاتورة
shipping_address|Teslimat adresi|Shipping address|نشانی تحویل|عنوان التسليم
shipping_city|Teslimat şehri|Shipping city|شهر تحویل|مدينة التسليم
shipping_country|Teslimat ülkesi|Shipping country|کشور تحویل|بلد التسليم
"""
TEXT = {
    k: dict(zip(LANGS, values, strict=True))
    for k, *values in (line.split("|") for line in DATA.splitlines())
}


def language(request):
    lang = request.query_params.get("lang", request.session.get("lang", "tr"))
    if lang not in LANGS:
        lang = "tr"
    request.session["lang"] = lang
    return lang
