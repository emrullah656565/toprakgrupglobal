"""B2B catalogue reference prices: verified by an administrator, never checkout totals."""
import re
from datetime import date, timedelta, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo
from fastapi import Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse

PRODUCTS = {
    "celik-boru": "Çelik boru",
    "celik-profil": "Çelik profil",
    "kosebent": "Köşebent",
    "u-profil": "U profil",
    "celik-sac": "Çelik sac",
    "celik-yapi-urunleri": "Çelik yapı ürünleri",
    "gpps-1540": "GPPS 1540",
    "pp": "PP",
    "plastik-hammaddeler": "Plastik hammaddeleri",
    "rulman": "Rulman",
    "hidrolik-pompa": "Hidrolik pompa",
    "filtre": "Filtre",
    "disli": "Dişli",
    "is-makinesi-parcalari": "İş makinesi parçaları",
    "fasulye": "Fasulye",
    "bakla": "Bakla",
    "seker-ticareti": "Şeker",
    "yer-fistigi": "Yer fıstığı",
    "muz-ticareti": "Muz",
    "karpuz-ticareti": "Karpuz",
    "iran-domatesi": "Domates",
    "hurma-ticareti": "Hurma",
    "rezene": "Rezene",
    "anason": "Anason",
    "karaman-kimyonu": "Karaman kimyonu",
    "oto-lastikleri": "Otomotiv lastikleri",
    "lastik-granulu": "Lastik granülü",
    "bitum-50-70": "Bitüm 50/70",
    "bitum-60-70": "Bitüm 60/70",
    "bitum-70-100": "Bitüm 70/100",
    "bitum-80-100": "Bitüm 80/100",
    "yapi-malzemeleri": "Yapı malzemeleri",
    "proje-bazli-insaat-malzemeleri": "Proje bazlı inşaat malzemeleri"
}
CURRENCIES = ("USD", "EUR", "TRY")
UNITS = {"ton":"Ton", "kg":"Kilogram", "piece":"Adet", "container":"Konteyner"}
TERMS = ("EXW", "FCA", "FOB", "CFR", "CIF", "DAP", "DDP", "CPT", "CIP", "DPU", "FAS")
COSTS = {"exclusive":"Vergiler hariç", "inclusive":"Vergiler dahil", "confirm":"Vergiler teklif aşamasında teyit edilir"}
FIELDS = ("slug","amount","currency","unit","minimum","origin","term","place","valid_until","tax","specification","published")
def today():
    return datetime.now(ZoneInfo("Europe/Istanbul")).date()

def numeric(value, label):
    value = value.strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,9}(?:\.[0-9]{1,4})?", value):
        raise HTTPException(400, f"{label}: pozitif sayı girin (en çok 4 ondalık).")
    try:
        amount = Decimal(value)
        if amount <= 0 or amount >= Decimal("1000000000"):
            raise InvalidOperation
    except InvalidOperation:
        raise HTTPException(400, f"{label}: geçersiz tutar.")
    return format(amount.normalize(), "f")

def clean(value, label, maximum, required=True):
    value = value.strip()
    if (required and not value) or len(value) > maximum or any(ord(c)<32 for c in value):
        raise HTTPException(400, f"{label}: geçersiz değer.")
    return value

def validate(slug, amount, currency, unit, minimum, origin, term, place, valid_until, tax, specification, published):
    if slug not in PRODUCTS or currency not in CURRENCIES or unit not in UNITS or term not in TERMS or tax not in COSTS or published not in ("draft","published"):
        raise HTTPException(400, "Ürün, para birimi veya ticari koşul geçersiz.")
    try:
        end = date.fromisoformat(valid_until)
        if str(end) != valid_until or end > today() + timedelta(days=365) or (published == "published" and end < today()):
            raise ValueError
    except ValueError:
        raise HTTPException(400, "Geçerlilik tarihi geçersiz; yayındaki fiyat bugün ile bir yıl arasında geçerli olmalıdır.")
    minimum_value = numeric(minimum,"Minimum sipariş")
    if unit in ("piece", "container") and Decimal(minimum_value) % 1 != 0:
        raise HTTPException(400, "Adet veya konteyner için minimum sipariş tam sayı olmalıdır.")
    return (slug, numeric(amount,"Satış fiyatı"),currency,unit,minimum_value,
            clean(origin,"Menşe",100),term,clean(place,"Teslim yeri",120),str(end),tax,
            clean(specification,"Ürün sınıfı",160),published=="published")

def init(db):
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS b2b_catalog_prices (
            slug TEXT PRIMARY KEY, amount TEXT NOT NULL, currency TEXT NOT NULL, unit TEXT NOT NULL,
            minimum TEXT NOT NULL, origin TEXT NOT NULL, term TEXT NOT NULL, place TEXT NOT NULL,
            valid_until TEXT NOT NULL, tax TEXT NOT NULL, specification TEXT NOT NULL,
            published BOOLEAN NOT NULL DEFAULT FALSE, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )""")

def install(app, db, csrf, verify_csrf, require_user, templates):
    @app.on_event("startup")
    def price_startup():
        init(db)

    @app.get("/admin/prices", response_class=HTMLResponse)
    def prices_admin(request: Request, product: str = ""):
        require_user(request)
        slug = product if product in PRODUCTS else next(iter(PRODUCTS))
        with db() as conn:
            all_rows = conn.execute("SELECT "+",".join(FIELDS)+" FROM b2b_catalog_prices ORDER BY slug").fetchall()
        records = {r[0]:dict(zip(FIELDS,r)) for r in all_rows}
        return templates.TemplateResponse(request,"prices.html",{"section":"prices","csrf":csrf(request),"products":PRODUCTS,
            "selected":slug,"record":records.get(slug,{}),"records":records,"currencies":CURRENCIES,"units":UNITS,
            "terms":TERMS,"costs":COSTS,"today":str(today()),"latest":str(today()+timedelta(days=365))})

    @app.post("/admin/prices/save")
    def prices_save(request: Request, csrf_token: str = Form(...), slug: str = Form(...), amount: str = Form(...),
        currency: str = Form(...), unit: str = Form(...), minimum: str = Form(...), origin: str = Form(...),
        term: str = Form(...), place: str = Form(...), valid_until: str = Form(...), tax: str = Form(...),
        specification: str = Form(...), published: str = Form("draft")):
        user = require_user(request)
        verify_csrf(request, csrf_token)
        value = validate(slug,amount,currency,unit,minimum,origin,term,place,valid_until,tax,specification,published)
        with db() as conn:
            conn.execute("""INSERT INTO b2b_catalog_prices(slug,amount,currency,unit,minimum,origin,term,place,valid_until,tax,specification,published)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(slug) DO UPDATE SET
            amount=EXCLUDED.amount,currency=EXCLUDED.currency,unit=EXCLUDED.unit,minimum=EXCLUDED.minimum,origin=EXCLUDED.origin,
            term=EXCLUDED.term,place=EXCLUDED.place,valid_until=EXCLUDED.valid_until,tax=EXCLUDED.tax,
            specification=EXCLUDED.specification,published=EXCLUDED.published,updated_at=NOW()""",value)
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(user["username"],"B2B fiyat "+published,slug))
        return RedirectResponse("/admin/prices?product="+slug,303)

    @app.post("/admin/prices/unpublish")
    def prices_unpublish(request: Request, csrf_token: str = Form(...), slug: str = Form(...)):
        user = require_user(request)
        verify_csrf(request,csrf_token)
        if slug not in PRODUCTS: raise HTTPException(400,"Geçersiz ürün.")
        with db() as conn:
            conn.execute("UPDATE b2b_catalog_prices SET published=FALSE,updated_at=NOW() WHERE slug=%s",(slug,))
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(user["username"],"B2B fiyat yayından kaldır",slug))
        return RedirectResponse("/admin/prices?product="+slug,303)

    @app.get("/api/public/prices")
    def public_prices():
        with db() as conn:
            rows = conn.execute("SELECT "+",".join(FIELDS[:-1])+" FROM b2b_catalog_prices WHERE published=TRUE AND valid_until >= %s ORDER BY slug",(str(today()),)).fetchall()
        prices = [dict(zip(FIELDS[:-1],row)) for row in rows if row[0] in PRODUCTS]
        return JSONResponse({"prices":prices},headers={"Cache-Control":"no-store"})
