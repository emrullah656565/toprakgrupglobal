"""Private operations register; separate from customer quotes, payments and shipment status."""
import re
import secrets
from decimal import Decimal
from fastapi import Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse

ROOT = "/admin/logistics/operations"
CURRENCIES = ("TRY", "USD", "EUR", "GBP", "AED")
STATES = {"confirmed":"Onaylandı", "preparing":"Hazırlanıyor", "shipped":"Yolda", "delivered":"Teslim edildi", "cancelled":"İptal edildi"}
REGISTRY = {
    "carriers": ("logistics_carriers", "Nakliyeciler"),
    "vehicles": ("logistics_vehicles", "Araçlar"),
    "drivers": ("logistics_drivers", "Sürücüler"),
}
FINANCE_FIELDS = ("revenue", "freight", "fuel", "tolls", "insurance", "other")
FINANCE_LABELS = ("Navlun geliri", "Nakliyeci / araç maliyeti", "Yakıt", "Yol / geçiş", "Sigorta", "Diğer doğrudan giderler")

def cents(v):
    v = v.strip().replace(",", ".")
    if not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?",v):
        raise HTTPException(400,"Tutarları 0 veya pozitif ve en fazla iki ondalık basamakla girin.")
    return int(Decimal(v)*100)

def money(n):
    return f"{Decimal(n)/100:,.2f}".replace(",","~").replace(".",",").replace("~",".")

def inputmoney(n):
    return f"{Decimal(n)/100:.2f}"

def install(app, db, csrf, verify_csrf, require_user, templates):
    @app.on_event("startup")
    def init_operations():
        with db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_carriers (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, contact TEXT NOT NULL, phone TEXT NOT NULL,
                notes TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_vehicles (
                id TEXT PRIMARY KEY, carrier_id TEXT NOT NULL REFERENCES logistics_carriers(id),
                plate TEXT UNIQUE NOT NULL, trailer TEXT NOT NULL, vehicle_type TEXT NOT NULL,
                capacity TEXT NOT NULL, notes TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_drivers (
                id TEXT PRIMARY KEY, carrier_id TEXT NOT NULL REFERENCES logistics_carriers(id),
                name TEXT NOT NULL, phone TEXT NOT NULL, notes TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_dispatches (
                id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES b2b_orders(order_id),
                carrier_id TEXT NOT NULL REFERENCES logistics_carriers(id),
                vehicle_id TEXT REFERENCES logistics_vehicles(id), driver_id TEXT REFERENCES logistics_drivers(id),
                notes TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_finance (
                order_id TEXT PRIMARY KEY REFERENCES b2b_orders(order_id),
                currency TEXT NOT NULL, stage TEXT NOT NULL, revenue BIGINT NOT NULL, freight BIGINT NOT NULL,
                fuel BIGINT NOT NULL, tolls BIGINT NOT NULL, insurance BIGINT NOT NULL, other BIGINT NOT NULL,
                notes TEXT NOT NULL, revision TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS logistics_dispatch_order ON logistics_dispatches(order_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS logistics_vehicle_carrier ON logistics_vehicles(carrier_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS logistics_driver_carrier ON logistics_drivers(carrier_id)")

    def auth(request):
        try:
            return require_user(request)
        except HTTPException as exc:
            if exc.status_code == 401:
                return None
            raise

    def render(request, **values):
        return templates.TemplateResponse(request,"logistics_operations.html",dict(
            csrf=csrf(request), section="logistics_operations", root=ROOT, registry=REGISTRY,
            states=STATES, currencies=CURRENCIES, fields=zip(FINANCE_FIELDS,FINANCE_LABELS),
            money=money, inputmoney=inputmoney, **values),headers={"Cache-Control":"no-store"})

    def audit(conn, actor, action, target):
        conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",
                     (actor["username"],"logistics."+action,target))

    def shipment(conn, oid):
        row=conn.execute("""SELECT o.order_id,o.status,r.company,l.origin,l.destination,l.cargo,l.weight,
            f.amount,f.currency,f.decision FROM b2b_orders o
            JOIN logistics_requests l ON l.token_hash=o.token_hash JOIN b2b_rfq r ON r.token_hash=o.token_hash
            LEFT JOIN b2b_offers f ON f.token_hash=o.token_hash WHERE o.order_id=%s""",(oid,)).fetchone()
        if not row:
            raise HTTPException(404)
        return row

    def active_carrier(conn,id):
        if not conn.execute("SELECT id FROM logistics_carriers WHERE id=%s AND active=1",(id,)).fetchone():
            raise HTTPException(400,"Aktif bir nakliyeci seçin.")

    @app.get(ROOT)
    def operations(request: Request, view: str = "shipments", p: int = Query(1,ge=1,le=1000000)):
        if not auth(request):
            return RedirectResponse("/admin/login",303)
        if view not in ("shipments",*REGISTRY):
            view="shipments"
        offset=(p-1)*20
        with db() as conn:
            carriers=conn.execute("SELECT id,name,active FROM logistics_carriers ORDER BY name,id").fetchall()
            if view=="shipments":
                rows=conn.execute("""SELECT o.order_id,o.status,r.company,l.origin,l.destination,l.cargo,
                    f.currency,f.stage,f.revenue,f.freight+f.fuel+f.tolls+f.insurance+f.other,
                    (SELECT COUNT(*) FROM logistics_dispatches a WHERE a.order_id=o.order_id AND a.active=1)
                    FROM b2b_orders o JOIN logistics_requests l ON l.token_hash=o.token_hash
                    JOIN b2b_rfq r ON r.token_hash=o.token_hash LEFT JOIN logistics_finance f ON f.order_id=o.order_id
                    ORDER BY r.created_at DESC,o.order_id LIMIT 21 OFFSET %s""",(offset,)).fetchall()
                totals=conn.execute("""SELECT f.currency,f.stage,COUNT(*),SUM(f.revenue),
                    SUM(f.freight+f.fuel+f.tolls+f.insurance+f.other) FROM logistics_finance f
                    JOIN b2b_orders o ON o.order_id=f.order_id WHERE o.status!='cancelled'
                    GROUP BY f.currency,f.stage ORDER BY f.currency,f.stage""").fetchall()
            else:
                table=REGISTRY[view][0]
                cols={"carriers":"id,name,contact,phone,notes,active",
                      "vehicles":"id,carrier_id,plate,trailer,vehicle_type,capacity,notes,active",
                      "drivers":"id,carrier_id,name,phone,notes,active"}[view]
                rows=conn.execute(f"SELECT {cols} FROM {table} ORDER BY created_at DESC,id LIMIT 21 OFFSET %s",(offset,)).fetchall()
                totals=[]
        return render(request,view=view,rows=rows[:20],more=len(rows)>20,p=p,carriers=carriers,totals=totals,selected=None)

    @app.post(ROOT+"/registry")
    def save_registry(request: Request, csrf_token: str = Form(...), view: str = Form(...),
                      id: str = Form("",max_length=32), name: str = Form("",max_length=160),
                      carrier_id: str = Form("",max_length=32), contact: str = Form("",max_length=120),
                      phone: str = Form("",max_length=50), plate: str = Form("",max_length=30),
                      trailer: str = Form("",max_length=30), vehicle_type: str = Form("",max_length=90),
                      capacity: str = Form("",max_length=50), notes: str = Form("",max_length=500),
                      active: str = Form("1")):
        actor=require_user(request)
        verify_csrf(request,csrf_token)
        if view not in REGISTRY or active not in ("0","1") or (id and not re.fullmatch("[0-9a-f]{32}",id)):
            raise HTTPException(400)
        table=REGISTRY[view][0]
        new=not id
        id=id or secrets.token_hex(16)
        name=name.strip()
        if view in ("drivers","carriers") and not name:
            raise HTTPException(400,"Ad gerekli.")
        plate=re.sub(r"\s+","",plate).upper()
        trailer=re.sub(r"\s+","",trailer).upper()
        if view=="vehicles" and (not plate or not vehicle_type.strip() or not all(c.isalnum() or c=="-" for c in plate+trailer)):
            raise HTTPException(400,"Geçerli plaka ve araç türü gerekli.")
        with db() as conn:
            if not new and not conn.execute(f"SELECT id FROM {table} WHERE id=%s",(id,)).fetchone():
                raise HTTPException(404)
            if view!="carriers":
                # Keep historical association stable even when parent is archived.
                existing=conn.execute(f"SELECT carrier_id FROM {table} WHERE id=%s",(id,)).fetchone()
                if existing and existing[0]!=carrier_id:
                    raise HTTPException(409,"Nakliyeci değişiyorsa yeni kayıt oluşturun.")
                if new or active=="1":
                    active_carrier(conn,carrier_id)
            if view=="vehicles":
                if conn.execute("SELECT id FROM logistics_vehicles WHERE plate=%s AND id!=%s",(plate,id)).fetchone():
                    raise HTTPException(409,"Plaka zaten kayıtlı.")
                columns=("carrier_id","plate","trailer","vehicle_type","capacity","notes","active")
                values=(carrier_id,plate,trailer,vehicle_type.strip(),capacity.strip(),notes.strip(),int(active))
            elif view=="drivers":
                columns=("carrier_id","name","phone","notes","active")
                values=(carrier_id,name,phone.strip(),notes.strip(),int(active))
            else:
                columns=("name","contact","phone","notes","active")
                values=(name,contact.strip(),phone.strip(),notes.strip(),int(active))
            if new:
                # ON CONFLICT handles parallel duplicate plates without leaking SQL errors.
                args=",".join(["%s"]*(len(columns)+1))
                result=conn.execute(f"INSERT INTO {table}(id,{','.join(columns)}) VALUES ({args}) ON CONFLICT DO NOTHING RETURNING id",(id,*values)).fetchone()
                if not result:
                    raise HTTPException(409,"Kayıt zaten mevcut.")
            else:
                conn.execute(f"UPDATE {table} SET "+",".join(c+"=%s" for c in columns)+" WHERE id=%s",(*values,id))
            audit(conn,actor,"registry."+view,id)
        return RedirectResponse(ROOT+"?view="+view,303)

    @app.get(ROOT+"/shipment")
    def shipment_page(request: Request, order_id: str = Query(...,max_length=64)):
        if not auth(request):
            return RedirectResponse("/admin/login",303)
        with db() as conn:
            selected=shipment(conn,order_id)
            carriers=conn.execute("SELECT id,name,active FROM logistics_carriers ORDER BY name,id").fetchall()
            vehicles=conn.execute("""SELECT v.id,v.plate,c.name,v.carrier_id FROM logistics_vehicles v
                JOIN logistics_carriers c ON c.id=v.carrier_id WHERE v.active=1 AND c.active=1 ORDER BY v.plate""").fetchall()
            drivers=conn.execute("""SELECT d.id,d.name,c.name,d.carrier_id FROM logistics_drivers d
                JOIN logistics_carriers c ON c.id=d.carrier_id WHERE d.active=1 AND c.active=1 ORDER BY d.name""").fetchall()
            assignments=conn.execute("""SELECT a.id,c.name,v.plate,v.trailer,d.name,a.notes,a.active
                FROM logistics_dispatches a JOIN logistics_carriers c ON c.id=a.carrier_id
                LEFT JOIN logistics_vehicles v ON v.id=a.vehicle_id LEFT JOIN logistics_drivers d ON d.id=a.driver_id
                WHERE a.order_id=%s ORDER BY a.created_at DESC,a.id""",(order_id,)).fetchall()
            finance=conn.execute("""SELECT currency,stage,revenue,freight,fuel,tolls,insurance,other,notes,revision
                FROM logistics_finance WHERE order_id=%s""",(order_id,)).fetchone()
        return render(request,view="detail",selected=selected,carriers=carriers,vehicles=vehicles,drivers=drivers,
                      assignments=assignments,finance=finance)

    @app.post(ROOT+"/dispatch")
    def dispatch(request: Request, csrf_token: str = Form(...), order_id: str = Form(...,max_length=64),
                 carrier_id: str = Form(...,max_length=32), vehicle_id: str = Form("",max_length=32),
                 driver_id: str = Form("",max_length=32), notes: str = Form("",max_length=500)):
        actor=require_user(request)
        verify_csrf(request,csrf_token)
        with db() as conn:
            if shipment(conn,order_id)[1] in ("delivered","cancelled"):
                raise HTTPException(409,"Tamamlanan veya iptal edilen sevkiyata araç atanamaz.")
            # Serialize assignments per order. Do not imply GPS, reservation or availability.
            conn.execute("UPDATE b2b_orders SET status=status WHERE order_id=%s",(order_id,))
            if shipment(conn,order_id)[1] in ("delivered","cancelled"):
                raise HTTPException(409)
            active_carrier(conn,carrier_id)
            for table,id in (("logistics_vehicles",vehicle_id),("logistics_drivers",driver_id)):
                if id and not conn.execute(f"SELECT id FROM {table} WHERE id=%s AND carrier_id=%s AND active=1",(id,carrier_id)).fetchone():
                    raise HTTPException(400,"Araç/sürücü seçilen aktif nakliyeciye ait olmalıdır.")
            if vehicle_id and conn.execute("SELECT id FROM logistics_dispatches WHERE order_id=%s AND vehicle_id=%s AND active=1",(order_id,vehicle_id)).fetchone():
                raise HTTPException(409,"Araç zaten bu sevkiyata atanmış.")
            id=secrets.token_hex(16)
            conn.execute("INSERT INTO logistics_dispatches(id,order_id,carrier_id,vehicle_id,driver_id,notes) VALUES (%s,%s,%s,%s,%s,%s)",(id,order_id,carrier_id,vehicle_id or None,driver_id or None,notes.strip()))
            audit(conn,actor,"dispatch.create",id)
        return RedirectResponse(ROOT+"/shipment?order_id="+order_id,303)

    @app.post(ROOT+"/dispatch/archive")
    def archive(request: Request, csrf_token: str = Form(...), order_id: str = Form(...,max_length=64), id: str = Form(...,max_length=32)):
        actor=require_user(request)
        verify_csrf(request,csrf_token)
        with db() as conn:
            shipment(conn,order_id)
            changed=conn.execute("UPDATE logistics_dispatches SET active=0 WHERE id=%s AND order_id=%s AND active=1 RETURNING id",(id,order_id)).fetchone()
            if not changed:
                raise HTTPException(404)
            audit(conn,actor,"dispatch.archive",id)
        return RedirectResponse(ROOT+"/shipment?order_id="+order_id,303)

    @app.post(ROOT+"/finance")
    def finance_save(request: Request, csrf_token: str = Form(...), order_id: str = Form(...,max_length=64),
                     currency: str = Form(...), stage: str = Form(...), revision: str = Form("",max_length=32),
                     revenue: str = Form(...,max_length=16), freight: str = Form(...,max_length=16),
                     fuel: str = Form(...,max_length=16), tolls: str = Form(...,max_length=16),
                     insurance: str = Form(...,max_length=16), other: str = Form(...,max_length=16),
                     notes: str = Form("",max_length=500)):
        actor=require_user(request)
        verify_csrf(request,csrf_token)
        if currency not in CURRENCIES or stage not in ("estimated","actual"):
            raise HTTPException(400)
        amounts=tuple(cents(v) for v in (revenue,freight,fuel,tolls,insurance,other))
        with db() as conn:
            shipment(conn,order_id)
            conn.execute("UPDATE b2b_orders SET status=status WHERE order_id=%s",(order_id,))
            new_revision=secrets.token_hex(16)
            values=(currency,stage,*amounts,notes.strip(),new_revision)
            if revision:
                changed=conn.execute("""UPDATE logistics_finance SET currency=%s,stage=%s,revenue=%s,freight=%s,
                    fuel=%s,tolls=%s,insurance=%s,other=%s,notes=%s,revision=%s,updated_at=NOW()
                    WHERE order_id=%s AND revision=%s RETURNING order_id""",(*values,order_id,revision)).fetchone()
            else:
                changed=conn.execute("""INSERT INTO logistics_finance(currency,stage,revenue,freight,fuel,tolls,insurance,other,notes,revision,order_id)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(order_id) DO NOTHING RETURNING order_id""",(*values,order_id)).fetchone()
            if not changed:
                raise HTTPException(409,"Kayıt başka bir oturumda güncellendi. Sayfayı yeniden açın.")
            audit(conn,actor,"finance."+stage,order_id)
        return RedirectResponse(ROOT+"/shipment?order_id="+order_id,303)
