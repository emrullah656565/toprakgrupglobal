"""Original Toprak Grup Global CMR layout, with three-language field labels."""
# (box number, data key, Turkish, English, Persian); signatures are separate.
BOXES = {
    1: ("sender","Gönderici (unvan, adres, ülke)","Sender (name, address, country)","فرستنده (نام، نشانی، کشور)"),
    2: ("consignee","Alıcı (unvan, adres, ülke)","Consignee (name, address, country)","گیرنده (نام، نشانی، کشور)"),
    3: ("destination","Malın teslim yeri","Place of delivery","محل تحویل کالا"),
    4: ("collection","Yükleme yeri ve tarihi","Place and date of taking over","محل و تاریخ تحویل گرفتن کالا"),
    5: ("documents","Ekli belgeler","Documents attached","اسناد پیوست"),
    6: ("marks","İşaretler ve numaralar","Marks and numbers","علائم و شماره‌ها"),
    7: ("packages","Koli / ambalaj adedi","Number of packages","تعداد بسته‌ها"),
    8: ("packing","Ambalaj türü","Method of packing","نوع بسته‌بندی"),
    9: ("cargo","Malın cinsi (varsa ADR bilgisi)","Nature of goods (ADR if applicable)","نوع کالا (در صورت لزوم اطلاعات ADR)"),
    10: ("statistical","İstatistik numarası / GTİP","Statistical / tariff number","شماره آماری / تعرفه گمرکی"),
    11: ("weight","Brüt ağırlık (kg) / miktar","Gross weight (kg) / quantity","وزن ناخالص (کیلوگرم) / مقدار"),
    12: ("volume","Hacim (m³)","Volume (m³)","حجم (متر مکعب)"),
    13: ("customs","Göndericinin gümrük ve diğer talimatları","Sender’s customs and other instructions","دستورهای گمرکی و سایر دستورهای فرستنده"),
    14: ("payment_terms","Navlun ödeme talimatları","Carriage payment instructions","دستور پرداخت کرایه حمل"),
    15: ("cod","Teslimde tahsil edilecek tutar","Cash on delivery","مبلغ قابل وصول هنگام تحویل"),
    16: ("carrier","Taşıyıcı (unvan, adres, ülke)","Carrier (name, address, country)","حمل‌کننده (نام، نشانی، کشور)"),
    17: ("successive","Sonraki taşıyıcılar","Successive carriers","حمل‌کنندگان بعدی"),
    18: ("remarks","Taşıyıcının çekinceleri ve açıklamaları","Carrier’s reservations and observations","ملاحظات و توضیحات حمل‌کننده"),
    19: ("agreement","Özel anlaşmalar","Special agreements","توافق‌های ویژه"),
    20: ("charges","Taşıma ücretleri ve masraflar","Carriage charges and expenses","کرایه و هزینه‌های حمل"),
    21: ("issue","Düzenleme yeri ve tarihi","Place and date of issue","محل و تاریخ صدور"),
    22: ("sender","Gönderici kaşe ve imzası","Sender’s stamp and signature","مهر و امضای فرستنده"),
    23: ("carrier","Taşıyıcı kaşe ve imzası","Carrier’s stamp and signature","مهر و امضای حمل‌کننده"),
    24: ("consignee","Alıcı kaşe, imza ve teslim bilgileri","Consignee’s stamp, signature and receipt details","مهر، امضا و اطلاعات دریافت گیرنده"),
}
ROWS = ((1,16),(2,17),(3,18),(4,19),(5,20),(6,7,8,9),(10,11,12),(13,14),(15,21),(22,23,24))
FIELDS = tuple((BOXES[n][0],f'{n}. {BOXES[n][1]}') for n in range(1,22)) + (
    ("plate","18. Araç / dorse plakası"),
    ("delivery_confirmation","24. Teslim yeri, tarihi ve saati (gerçek teslim bilgisi)"),
)
PLATE_LABEL=("Araç / dorse plakası","Vehicle / trailer registration","پلاک خودرو / تریلر")
TITLE=("Uluslararası karayolu taşıma senedi","International consignment note","بارنامه بین‌المللی حمل جاده‌ای")
NOTICE_UNSIGNED=("İmzasız çalışma nüshası. Taraflarca doğrulanmalıdır.",
    "Unsigned working copy; parties must verify it.",
    "نسخه کاری بدون امضا؛ باید توسط طرف‌ها تأیید شود.")
NOTICE_MARK=("Şirket kaşe/imza görseli eklenmiştir. Güvenli elektronik imza değildir; teslimi tek başına kanıtlamaz.",
    "Company stamp/signature image included; not a secure electronic signature or proof of delivery.",
    "تصویر مهر و امضای شرکت درج شده است؛ امضای الکترونیکی مطمئن یا مدرک تحویل نیست.")
CONVENTION=("Uygulanabilir olduğunda, aksi yöndeki hükümlere rağmen taşıma CMR Sözleşmesine tabidir.",
    "Where applicable, carriage is governed by the CMR Convention despite contrary terms.",
    "در صورت شمول، حمل‌ونقل با وجود شروط مخالف تابع کنوانسیون CMR است.")
