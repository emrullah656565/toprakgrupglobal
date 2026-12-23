"""Structured freight requests using the existing verified B2B quote/order lifecycle."""
import hashlib
import secrets
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from fastapi import Form, HTTPException, Request, UploadFile, File, Query
from fastapi.responses import RedirectResponse, Response
import delivery
from portal_i18n import language, LANGS

# Stable machine values; labels are translated in the form.
MODES = ("FTL", "LTL", "FCL", "LCL", "REFRIGERATED", "WAREHOUSE", "OTHER")
LABELS = {
    "tr": ["Navlun teklif talebi","Çıkış ülkesi / şehri","Varış ülkesi / şehri","Yük türü","Brüt ağırlık (kg)","Hacim (m³, isteğe bağlı)","Koli / palet adedi (isteğe bağlı)","Taşıma türü","Araç / ekipman ihtiyacı (isteğe bağlı)","Yükleme tarihi (isteğe bağlı)","Ek notlar / sıcaklık / ölçüler (isteğe bağlı)","Talebi gönder","Sevkiyatlarım","Teklif takibi","Sipariş ve teklif onayı için talep öncesinde hesabınıza giriş yapın. Fiyat ve kapasite teklif ile teyit edilir.","Taşıma belgeleri"],
    "en": ["Freight quote request","Origin country / city","Destination country / city","Cargo type","Gross weight (kg)","Volume (m³, optional)","Packages / pallets (optional)","Transport mode","Vehicle / equipment (optional)","Loading date (optional)","Notes / temperature / dimensions (optional)","Submit request","My shipments","Track quote","Sign in before requesting to accept offers and track shipments. Price and capacity are confirmed by quotation.","Shipment documents"],
    "fa": ["درخواست کرایه حمل","کشور / شهر مبدأ","کشور / شهر مقصد","نوع بار","وزن ناخالص (کیلوگرم)","حجم (متر مکعب، اختیاری)","تعداد بسته / پالت (اختیاری)","روش حمل","نوع خودرو / تجهیزات (اختیاری)","تاریخ بارگیری (اختیاری)","توضیحات / دما / ابعاد (اختیاری)","ارسال درخواست","محموله‌های من","پیگیری قیمت","برای تأیید پیشنهاد و پیگیری محموله پیش از درخواست وارد حساب شوید. قیمت و ظرفیت با پیشنهاد تأیید می‌شود.","اسناد حمل"],
    "ar": ["طلب عرض سعر الشحن","بلد / مدينة المنشأ","بلد / مدينة الوجهة","نوع الحمولة","الوزن الإجمالي (كغ)","الحجم (م³، اختياري)","عدد الطرود / المنصات (اختياري)","وسيلة النقل","المركبة / المعدات (اختياري)","تاريخ التحميل (اختياري)","ملاحظات / حرارة / أبعاد (اختياري)","إرسال الطلب","شحناتي","متابعة العرض","سجّل الدخول قبل الطلب لقبول العروض وتتبع الشحنات. يتم تأكيد السعر والسعة بالعرض.","وثائق الشحن"],
}
MODE_LABELS = {
    "tr": ["Komple karayolu","Parsiyel karayolu","Komple konteyner","Parsiyel konteyner","Soğuk zincir","Depolama","Diğer"],
    "en": ["Full truckload","Part truckload","Full container","Part container","Cold chain","Warehousing","Other"],
    "fa": ["کامیون کامل","خرده بار زمینی","کانتینر کامل","خرده بار دریایی","زنجیره سرد","انبارداری","سایر"],
    "ar": ["شاحنة كاملة","شحن بري جزئي","حاوية كاملة","حاوية جزئية","سلسلة باردة","تخزين","أخرى"],
}

def install(app, db, csrf, verify_csrf, require_user, identity, address, portal, templates, record):
    @app.on_event("startup")
    def init():
        with db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_requests (
                token_hash TEXT PRIMARY KEY REFERENCES b2b_rfq(token_hash),
                origin TEXT NOT NULL, destination TEXT NOT NULL, cargo TEXT NOT NULL,
                weight TEXT NOT NULL, volume TEXT NOT NULL, packages TEXT NOT NULL,
                mode TEXT NOT NULL, equipment TEXT NOT NULL, ready TEXT NOT NULL, notes TEXT NOT NULL
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_documents (
                id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES b2b_orders(order_id),
                kind TEXT NOT NULL, filename TEXT NOT NULL, data BYTEA NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS logistics_document_order ON logistics_documents(order_id)")

    @app.get("/b2b/logistics")
    def freight(request: Request):
        with db() as conn:
            email = identity(request, conn)
        lang = language(request)
        return templates.TemplateResponse(request, "freight.html", dict(
            lang=lang, langs=LANGS, labels=LABELS[lang], modes=zip(MODES, MODE_LABELS[lang]),
            customer=email, csrf_token=csrf(request)), headers={"Cache-Control":"no-store"})

    @app.post("/b2b/logistics")
    def submit(request: Request, csrf_token: str = Form(...),
               company: str = Form(..., max_length=200), email: str = Form(..., max_length=254),
               origin: str = Form(..., max_length=100), destination: str = Form(..., max_length=100),
               cargo: str = Form(..., max_length=100), weight: str = Form(..., max_length=20),
               volume: str = Form("", max_length=20), packages: str = Form("", max_length=12),
               mode: str = Form(...), equipment: str = Form("", max_length=120),
               ready: str = Form("", max_length=10), notes: str = Form("", max_length=400),
               terms: str = Form(...)):
        verify_csrf(request, csrf_token)
        if not all(v.strip() for v in (company, origin, destination, cargo)) or mode not in MODES or terms not in {"EXW","FCA","FOB","CFR","CIF","DAP"}:
            raise HTTPException(400)
        try:
            for val, maxval in [(weight, 100000000), (volume, 1000000)]:
                if val:
                    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,4})?", val) or not 0 < Decimal(val) <= maxval:
                        raise ValueError()
            if not weight or (packages and (not packages.isascii() or not packages.isdigit() or not 0 < int(packages) <= 1000000)):
                raise ValueError()
            if ready and date.fromisoformat(ready).isoformat() != ready:
                raise ValueError()
        except (ValueError, InvalidOperation):
            raise HTTPException(400)
        delivery.limit(db, request, "rfq", 35)
        token = secrets.token_urlsafe(32)
        key = hashlib.sha256(token.encode()).hexdigest()
        detail = [origin,destination,cargo,weight,volume,packages,mode,equipment,ready,notes]
        detail = [x.strip() for x in detail]
        products = "LOJİSTİK TALEBİ / FREIGHT\n" + "\n".join(
            f"{label}: {value}" for label,value in zip(
                ("Çıkış","Varış","Yük","kg","m³","Koli/palet","Mod","Ekipman","Tarih","Not"),detail) if value)
        with db() as conn:
            customer = identity(request, conn)
            recipient = customer or address(email)
            conn.execute("INSERT INTO b2b_rfq(token_hash,company,email,products,destination,terms) VALUES (%s,%s,%s,%s,%s,%s)",
                         (key,company.strip(),recipient,products,destination.strip(),terms))
            conn.execute("INSERT INTO logistics_requests(token_hash,origin,destination,cargo,weight,volume,packages,mode,equipment,ready,notes) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", (key,*detail))
            if customer:
                conn.execute("INSERT INTO b2b_customer_requests(token_hash,email) VALUES (%s,%s)", (key,customer))
            delivery.notify(conn,key,"received")
            if not customer:
                delivery.queue(conn,recipient,"guest_received",language(request))
        return portal(request,"received",token=token)

    def admin_or_login(request):
        try:
            return require_user(request)
        except HTTPException as exc:
            if exc.status_code == 401:
                return None
            raise

    @app.get("/admin/logistics")
    def dashboard(request: Request, p: int = Query(1, ge=1, le=1000000), state: str = ""):
        if not admin_or_login(request):
            return RedirectResponse("/admin/login",303)
        query = """SELECT r.token_hash,r.company,r.email,l.origin,l.destination,l.cargo,l.weight,l.volume,l.packages,l.mode,l.equipment,l.ready,l.notes,r.status,o.order_id,o.status
            FROM logistics_requests l JOIN b2b_rfq r ON r.token_hash=l.token_hash
            LEFT JOIN b2b_orders o ON o.token_hash=r.token_hash"""
        params = []
        if state in ("received","reviewing","quoted","closed"):
            query += " WHERE r.status=%s"
            params.append(state)
        else:
            state = ""
        with db() as conn:
            rows = conn.execute(query+" ORDER BY r.created_at DESC,r.token_hash LIMIT 21 OFFSET %s", (*params,(p-1)*20)).fetchall()
        return templates.TemplateResponse(request,"logistics_admin.html",dict(rows=rows[:20],p=p,more=len(rows)>20,state=state,csrf=csrf(request),section="logistics"),headers={"Cache-Control":"no-store"})

    def order_exists(conn, oid):
        return conn.execute("SELECT o.order_id FROM b2b_orders o JOIN logistics_requests l ON l.token_hash=o.token_hash WHERE o.order_id=%s",(oid,)).fetchone()

    @app.get("/admin/logistics/documents")
    def admin_docs(request: Request, order_id: str = Query(...,max_length=100)):
        if not admin_or_login(request):
            return RedirectResponse("/admin/login",303)
        with db() as conn:
            if not order_exists(conn,order_id):
                raise HTTPException(404)
            rows=conn.execute("SELECT id,kind,filename,created_at FROM logistics_documents WHERE order_id=%s ORDER BY created_at DESC",(order_id,)).fetchall()
        return templates.TemplateResponse(request,"logistics_docs.html",dict(rows=rows,oid=order_id,admin=True,csrf_token=csrf(request),lang="tr",labels=LABELS["tr"]),headers={"Cache-Control":"no-store"})

    @app.post("/admin/logistics/documents")
    async def upload(request: Request, order_id: str = Form(...,max_length=100), csrf_token: str = Form(...),
                     kind: str = Form(...), file: UploadFile = File(...)):
        actor=require_user(request)
        verify_csrf(request,csrf_token)
        if kind not in {"CMR","INVOICE","PACKING_LIST","BILL_OF_LADING","CUSTOMS","POD","OTHER"}:
            raise HTTPException(400)
        data=await file.read(5*1024*1024+1)
        if len(data)>5*1024*1024 or not data.startswith(b"%PDF-") or file.content_type!="application/pdf":
            raise HTTPException(400,"Yalnızca 5 MB altı PDF")
        filename=(file.filename or "document.pdf").replace("\\","/").split("/")[-1]
        filename=re.sub(r"[^a-zA-Z0-9._-]","_",filename)[:100] or "document.pdf"
        with db() as conn:
            if not order_exists(conn,order_id):
                raise HTTPException(404)
            # Lock the parent row so concurrent uploads share the same quota.
            conn.execute("UPDATE b2b_orders SET status=status WHERE order_id=%s",(order_id,))
            count=conn.execute("SELECT COUNT(*) FROM logistics_documents WHERE order_id=%s",(order_id,)).fetchone()[0]
            if count>=20:
                raise HTTPException(400,"20 belge sınırı")
            doc=secrets.token_hex(16)
            conn.execute("INSERT INTO logistics_documents(id,order_id,kind,filename,data) VALUES (%s,%s,%s,%s,%s)",(doc,order_id,kind,filename,data))
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(actor["username"],"logistics.document.upload",doc))
            delivery.logistics_notify(conn,order_id,"logistics_document")
        return RedirectResponse("/admin/logistics/documents?order_id="+order_id,303)

    @app.get("/b2b/logistics/documents")
    def customer_docs(request: Request, order_id: str = Query(...,max_length=100)):
        with db() as conn:
            email=identity(request,conn)
            if not email:
                return RedirectResponse("/b2b/login",303)
            row=conn.execute("SELECT o.order_id FROM b2b_orders o JOIN b2b_customer_requests c ON c.token_hash=o.token_hash JOIN logistics_requests l ON l.token_hash=o.token_hash WHERE o.order_id=%s AND c.email=%s",(order_id,email)).fetchone()
            if not row:
                raise HTTPException(404)
            rows=conn.execute("SELECT id,kind,filename,created_at FROM logistics_documents WHERE order_id=%s ORDER BY created_at DESC",(order_id,)).fetchall()
        lang=language(request)
        return templates.TemplateResponse(request,"logistics_docs.html",dict(rows=rows,oid=order_id,admin=False,lang=lang,labels=LABELS[lang]),headers={"Cache-Control":"no-store"})

    @app.get("/admin/logistics/documents/{doc_id}")
    @app.get("/b2b/logistics/documents/{doc_id}")
    def download(request: Request, doc_id: str):
        with db() as conn:
            if request.url.path.startswith("/admin/"):
                require_user(request)
                row=conn.execute("SELECT filename,data FROM logistics_documents WHERE id=%s",(doc_id,)).fetchone()
            else:
                email=identity(request,conn)
                if not email:
                    raise HTTPException(401)
                row=conn.execute("SELECT d.filename,d.data FROM logistics_documents d JOIN b2b_orders o ON o.order_id=d.order_id JOIN b2b_customer_requests c ON c.token_hash=o.token_hash WHERE d.id=%s AND c.email=%s",(doc_id,email)).fetchone()
            if not row:
                raise HTTPException(404)
        return Response(bytes(row[1]),media_type="application/octet-stream",headers={"Content-Disposition":'attachment; filename="'+row[0]+'"',"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})

    from logistics_ops import install as install_operations
    install_operations(app, db, csrf, verify_csrf, require_user, templates)

    from logistics_tracking import install as install_tracking
    install_tracking(app, db, csrf, verify_csrf, require_user, identity, record, templates)

    from logistics_extra import install as install_extra
    install_extra(app, db, csrf, verify_csrf, require_user, templates)
