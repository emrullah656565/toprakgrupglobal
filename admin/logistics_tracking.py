"""Manually reported shipment milestones. No GPS or inferred vehicle position."""
import re
import secrets
import delivery
from logistics_extra import map_search, map_route
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from fastapi import Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from portal_i18n import LANGS, TEXT, language

ROOT="/admin/logistics/tracking"
CUSTOMER="/b2b/logistics/tracking"
EVENTS={
    "loading":("Yükleme / hazırlık","Loading / preparation","بارگیری / آماده‌سازی","التحميل / التجهيز"),
    "departed":("Yola çıktı","Departed","حرکت آغاز شد","غادر"),
    "in_transit":("Transit / yolda","In transit","در مسیر","قيد النقل"),
    "border":("Sınır geçişi","Border crossing","عبور از مرز","عبور الحدود"),
    "customs":("Gümrük işlemleri","Customs processing","تشریفات گمرکی","إجراءات الجمارك"),
    "arrived":("Varış noktasında","At destination","در مقصد","عند الوجهة"),
    "delay":("Gecikme bildirimi","Delay update","اطلاع تأخیر","تحديث التأخير"),
    "delivered":("Teslim edildi","Delivered","تحویل داده شد","تم التسليم"),
    "note":("Bilgi güncellemesi","Information update","به‌روزرسانی اطلاعات","تحديث المعلومات"),
}
TARGET={"loading":"preparing","departed":"shipped","in_transit":"shipped","border":"shipped",
        "customs":"shipped","arrived":"shipped","delivered":"delivered"}
UI={
"tr":("Sevkiyat takibi","Sevkiyatlarım","Çıkış","Varış","Son bildirilen konum","Tahmini teslimat","Sevkiyat geçmişi","Henüz operasyon bildirimi yok.","Bilgiler Toprak Grup Global tarafından manuel olarak güncellenir; canlı GPS konumu değildir.","Türkiye saati","Taşıma belgeleri"),
"en":("Shipment tracking","My shipments","Origin","Destination","Last reported location","Estimated delivery","Shipment history","No operations updates yet.","Updates are entered manually by Toprak Grup Global; this is not live GPS.","Türkiye time","Shipment documents"),
"fa":("پیگیری محموله","محموله‌های من","مبدأ","مقصد","آخرین موقعیت گزارش‌شده","تاریخ تحویل تخمینی","سوابق حمل","هنوز گزارشی ثبت نشده است.","اطلاعات به‌صورت دستی توسط Toprak Grup Global ثبت می‌شود؛ موقعیت زنده GPS نیست.","ساعت ترکیه","اسناد حمل"),
"ar":("تتبع الشحنة","شحناتي","المنشأ","الوجهة","آخر موقع تم الإبلاغ عنه","التسليم المتوقع","سجل الشحنة","لا توجد تحديثات تشغيلية بعد.","تُحدث المعلومات يدويًا بواسطة Toprak Grup Global؛ ليست موقع GPS مباشرًا.","توقيت تركيا","وثائق الشحن")
}

def stamp(v):
    if not v:
        return ""
    if isinstance(v,str):
        v=datetime.fromisoformat(v.replace("Z","+00:00"))
    if v.tzinfo is None:
        v=v.replace(tzinfo=timezone.utc)
    return v.astimezone(ZoneInfo("Europe/Istanbul")).strftime("%d.%m.%Y %H:%M")

def install(app,db,csrf,verify_csrf,require_user,identity,record,templates):
    @app.on_event("startup")
    def init_tracking():
        with db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_tracking_events (
                seq BIGSERIAL PRIMARY KEY, id TEXT UNIQUE NOT NULL, order_id TEXT NOT NULL REFERENCES b2b_orders(order_id),
                kind TEXT NOT NULL, location TEXT NOT NULL, customer_note TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS logistics_tracking_order ON logistics_tracking_events(order_id,seq)")

    def shipment(conn,oid,email=None):
        sql="""SELECT o.order_id,o.status,o.eta,r.company,l.origin,l.destination,l.cargo,l.mode
            FROM b2b_orders o JOIN logistics_requests l ON l.token_hash=o.token_hash
            JOIN b2b_rfq r ON r.token_hash=o.token_hash WHERE o.order_id=%s"""
        params=[oid]
        if email is not None:
            sql+=" AND EXISTS(SELECT 1 FROM b2b_customer_requests c WHERE c.token_hash=o.token_hash AND c.email=%s)"
            params.append(email)
        row=conn.execute(sql,tuple(params)).fetchone()
        if not row:
            raise HTTPException(404)
        return row

    def history(conn,oid,p):
        return conn.execute("""SELECT id,kind,location,customer_note,created_at FROM logistics_tracking_events
            WHERE order_id=%s ORDER BY seq DESC LIMIT 41 OFFSET %s""",(oid,(p-1)*40)).fetchall()

    @app.get(ROOT)
    def admin_tracking(request: Request, order_id: str = Query("",max_length=64), p: int = Query(1,ge=1,le=1000000)):
        try:
            require_user(request)
        except HTTPException as exc:
            if exc.status_code==401:
                return RedirectResponse("/admin/login",303)
            raise
        with db() as conn:
            if order_id:
                selected=shipment(conn,order_id)
                rows=history(conn,order_id,p)
                latest=history(conn,order_id,1)
                latest=latest[0] if latest else None
            else:
                selected=None
                latest=None
                rows=conn.execute("""SELECT o.order_id,o.status,o.eta,r.company,l.origin,l.destination,e.kind,e.location,e.created_at
                    FROM b2b_orders o JOIN logistics_requests l ON l.token_hash=o.token_hash
                    JOIN b2b_rfq r ON r.token_hash=o.token_hash LEFT JOIN logistics_tracking_events e ON e.id=(
                    SELECT t.id FROM logistics_tracking_events t WHERE t.order_id=o.order_id ORDER BY t.seq DESC LIMIT 1)
                    ORDER BY r.created_at DESC,o.order_id LIMIT 41 OFFSET %s""",((p-1)*40,)).fetchall()
        return templates.TemplateResponse(request,"logistics_tracking_admin.html",dict(
            section="logistics_tracking",csrf=csrf(request),root=ROOT,rows=rows[:40],selected=selected,latest=latest,p=p,more=len(rows)>40,
            statuses={k:TEXT[k]["tr"] for k in ("confirmed","preparing","shipped","delivered","cancelled")},
            map_search=map_search,map_route=map_route,labels={k:v[0] for k,v in EVENTS.items()},event_id=secrets.token_hex(16),stamp=stamp),headers={"Cache-Control":"no-store"})

    @app.post(ROOT)
    def add_event(request: Request, csrf_token: str=Form(...), order_id: str=Form(...,max_length=64),
                  event_id: str=Form(...,max_length=32), kind: str=Form(...),
                  location: str=Form(...,max_length=120), customer_note: str=Form("",max_length=500),
                  eta: str=Form("",max_length=10)):
        actor=require_user(request)
        verify_csrf(request,csrf_token)
        location=location.strip()
        if not re.fullmatch("[0-9a-f]{32}",event_id) or kind not in EVENTS or not location:
            raise HTTPException(400,"Geçerli işlem ve şehir/ülke bilgisi gerekli.")
        if eta:
            try:
                if date.fromisoformat(eta).isoformat()!=eta:
                    raise ValueError()
            except ValueError:
                raise HTTPException(400,"Geçersiz tahmini teslimat tarihi.")
        with db() as conn:
            shipment(conn,order_id)
            # Lock this shipment before determining its state and replay protection.
            conn.execute("UPDATE b2b_orders SET status=status WHERE order_id=%s",(order_id,))
            row=shipment(conn,order_id)
            previous=row[1]
            existing=conn.execute("SELECT order_id FROM logistics_tracking_events WHERE id=%s",(event_id,)).fetchone()
            if existing:
                if existing[0]!=order_id:
                    raise HTTPException(409)
                return RedirectResponse(ROOT+"?order_id="+order_id,303)
            if previous in ("delivered","cancelled"):
                # A correction should not reopen a terminal shipment.
                if kind!="note" or (eta and eta!=row[2]):
                    raise HTTPException(409,"Tamamlanan veya iptal edilen sevkiyatta yalnız bilgi notu eklenebilir.")
            if kind=="loading" and previous!="confirmed" and previous!="preparing":
                raise HTTPException(409,"Yükleme bildirimi için sevkiyat hazırlık aşamasında olmalıdır.")
            if kind=="delivered" and previous!="shipped":
                raise HTTPException(409,"Teslimat öncesinde sevkiyatın yolda olması gerekir.")
            result=conn.execute("""INSERT INTO logistics_tracking_events(id,order_id,kind,location,customer_note)
                VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING id""",(event_id,order_id,kind,location,customer_note.strip())).fetchone()
            if not result:
                raise HTTPException(409)
            target=TARGET.get(kind,previous)
            # No regression; existing notification/state history is reused exactly once.
            conn.execute("UPDATE b2b_orders SET status=%s,eta=%s WHERE order_id=%s",(target,eta or row[2],order_id))
            if target!=previous:
                record(conn,request,order_id,target)
            else:
                delivery.logistics_notify(conn,order_id,"logistics_update")
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(actor["username"],"logistics.tracking."+kind,event_id))
        return RedirectResponse(ROOT+"?order_id="+order_id,303)

    @app.get(CUSTOMER)
    def customer_tracking(request: Request, order_id: str=Query(...,max_length=64), p: int=Query(1,ge=1,le=1000000)):
        with db() as conn:
            email=identity(request,conn)
            if not email:
                return RedirectResponse("/b2b/login",303)
            selected=shipment(conn,order_id,email)
            rows=history(conn,order_id,p)
            latest=history(conn,order_id,1)
            latest=latest[0] if latest else None
        lang=language(request)
        idx=list(LANGS).index(lang)
        return templates.TemplateResponse(request,"logistics_tracking_customer.html",dict(
            lang=lang,langs=LANGS,ui=UI[lang],selected=selected,latest=latest,rows=rows[:40],p=p,more=len(rows)>40,
            statuses={k:TEXT[k][lang] for k in ("confirmed","preparing","shipped","delivered","cancelled")},
            map_search=map_search,map_route=map_route,labels={k:v[idx] for k,v in EVENTS.items()},stamp=stamp),headers={"Cache-Control":"no-store"})
