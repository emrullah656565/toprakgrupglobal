"""B2B RFQ routes; mount from app.py after existing helpers are defined."""
import secrets
import hashlib
from html import escape
from fastapi import Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

def install(app, db, csrf, verify_csrf, require_user, password_hash, password_ok):
    @app.on_event("startup")
    def init_rfq():
        with db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS b2b_customers (email TEXT PRIMARY KEY, company TEXT NOT NULL, password_hash TEXT NOT NULL)""")
            conn.execute("""CREATE TABLE IF NOT EXISTS b2b_customer_requests (token_hash TEXT PRIMARY KEY, email TEXT NOT NULL REFERENCES b2b_customers(email))""")
            conn.execute("""CREATE TABLE IF NOT EXISTS b2b_rfq (
                token_hash TEXT PRIMARY KEY, company TEXT NOT NULL, email TEXT NOT NULL,
                products TEXT NOT NULL, destination TEXT NOT NULL, terms TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'received', created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())""")

    @app.on_event("startup")
    def init_orders():
        with db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS b2b_orders (order_id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL REFERENCES b2b_rfq(token_hash), status TEXT NOT NULL DEFAULT 'confirmed', vehicle TEXT NOT NULL DEFAULT '', container TEXT NOT NULL DEFAULT '', eta TEXT NOT NULL DEFAULT '', document_refs TEXT NOT NULL DEFAULT '')""")

    def page(title, body):
        return HTMLResponse('<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>'+escape(title)+'</title><style>body{font:16px system-ui;background:#f5f7fa;color:#142c43;max-width:800px;margin:40px auto;padding:20px}form,article{background:white;padding:24px;border-radius:12px;margin:16px 0}label{display:block;margin:12px 0}input,textarea,select,button{box-sizing:border-box;width:100%;padding:12px;font:inherit}button{background:#142c43;color:white;border:0;border-radius:6px}a{color:#142c43}</style><h1>'+escape(title)+'</h1>'+body,headers={"Cache-Control":"no-store"})

    @app.get("/b2b/rfq")
    def form(request: Request, products: str = ""):
        if len(products) > 3000: raise HTTPException(400,"Product list too long")
        return page("Toprak Grup Global | RFQ", '<form method="post"><input type="hidden" name="csrf_token" value="'+csrf(request)+'"><label>Company / Şirket<input name="company" maxlength="200" required></label><label>Email<input type="email" name="email" maxlength="254" required></label><label>Products and quantities / Ürünler ve miktarlar<textarea name="products" maxlength="3000" required>'+escape(products)+'</textarea></label><label>Destination / Varış<input name="destination" maxlength="200" required></label><label>Incoterms<select name="terms"><option>EXW</option><option>FCA</option><option>FOB</option><option>CFR</option><option>CIF</option><option>DAP</option></select></label><p>Information will be used to evaluate your request. / Bilgileriniz teklif talebinizi değerlendirmek için kullanılacaktır.</p><button>Submit RFQ / Teklif iste</button></form>')

    @app.post("/b2b/rfq")
    def submit(request: Request, csrf_token: str=Form(...), company: str=Form(...,max_length=200), email: str=Form(...,max_length=254), products: str=Form(...,max_length=3000), destination: str=Form(...,max_length=200), terms: str=Form(...)):
        verify_csrf(request,csrf_token)
        if terms not in {"EXW","FCA","FOB","CFR","CIF","DAP"} or "@" not in email or not all(x.strip() for x in (company,products,destination)):
            raise HTTPException(400,"Invalid request")
        token=secrets.token_urlsafe(32)
        with db() as conn:
            conn.execute("INSERT INTO b2b_rfq(token_hash,company,email,products,destination,terms) VALUES (%s,%s,%s,%s,%s,%s)",(hashlib.sha256(token.encode()).hexdigest(),company,email,products,destination,terms))
            customer=request.session.get("b2b_customer")
            if customer:
                conn.execute("INSERT INTO b2b_customer_requests(token_hash,email) VALUES (%s,%s)",(hashlib.sha256(token.encode()).hexdigest(),customer))
        return page("Request received / Talep alındı", "<p>Save your private tracking code / Özel takip kodunuzu saklayın:</p><p>"+escape(token)+"</p><a href='/b2b/track'>Track request / Talep takibi</a>")

    @app.get("/b2b/track")
    def track_form(request: Request):
        return page("RFQ tracking / Teklif takibi",'<form method="post"><input type="hidden" name="csrf_token" value="'+csrf(request)+'"><label>Tracking code<input name="token" maxlength="100" required></label><button>Track / Sorgula</button></form>')

    @app.post("/b2b/track")
    def track(request: Request, token: str=Form(...,max_length=100), csrf_token: str=Form(...)):
        verify_csrf(request,csrf_token)
        with db() as conn:
            row=conn.execute("SELECT status FROM b2b_rfq WHERE token_hash=%s",(hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if not row: raise HTTPException(404,"Request not found")
        return page("RFQ status", "<p>"+escape(row[0])+"</p>")

    @app.get("/admin/b2b")
    def inbox(request: Request):
        require_user(request)
        with db() as conn:
            rows=conn.execute("SELECT token_hash,company,email,products,destination,terms,status FROM b2b_rfq ORDER BY created_at DESC LIMIT 100").fetchall()
        return page("B2B teklif talepleri","".join("<article>"+"<br>".join(escape(str(v)) for v in row[1:])+'<form method="post"><input type="hidden" name="csrf_token" value="'+csrf(request)+'"><input type="hidden" name="key" value="'+escape(row[0])+'"><select name="status"><option>received</option><option>reviewing</option><option>quoted</option><option>closed</option></select><button>Güncelle</button></form></article>' for row in rows))

    @app.post("/admin/b2b")
    def update(request: Request, key: str=Form(...), status: str=Form(...), csrf_token: str=Form(...)):
        require_user(request)
        verify_csrf(request,csrf_token)
        if status not in {"received","reviewing","quoted","closed"}: raise HTTPException(400)
        with db() as conn:
            conn.execute("UPDATE b2b_rfq SET status=%s WHERE token_hash=%s",(status,key))
        return RedirectResponse("/admin/b2b",303)

    def customer_form(request, register=False):
        return page("Müşteri kaydı" if register else "Müşteri girişi", '<form method="post"><input type="hidden" name="csrf_token" value="'+csrf(request)+'">'+('<label>Şirket<input name="company" required maxlength="200"></label>' if register else '')+'<label>E-posta<input type="email" name="email" required maxlength="254"></label><label>Şifre<input type="password" name="password" required maxlength="128" minlength="12"></label><button>Devam et</button></form><a href="/b2b/register">Kayıt ol</a> · <a href="/b2b/login">Giriş yap</a>')

    @app.get("/b2b/register")
    def register_form(request: Request):
        return customer_form(request,True)

    @app.post("/b2b/register")
    def register(request: Request, email: str=Form(...,max_length=254), company: str=Form(...,max_length=200), password: str=Form(...,min_length=12,max_length=128), csrf_token: str=Form(...)):
        verify_csrf(request,csrf_token)
        email=email.strip().lower()
        if "@" not in email or not company.strip(): raise HTTPException(400)
        with db() as conn:
            row=conn.execute("INSERT INTO b2b_customers(email,company,password_hash) VALUES (%s,%s,%s) ON CONFLICT(email) DO NOTHING RETURNING email",(email,company,password_hash(password))).fetchone()
        if not row: raise HTTPException(409,"Registration unavailable")
        return RedirectResponse("/b2b/login",303)

    @app.get("/b2b/login")
    def customer_login_form(request: Request):
        return customer_form(request)

    @app.post("/b2b/login")
    def customer_login(request: Request, email: str=Form(...,max_length=254), password: str=Form(...,max_length=128), csrf_token: str=Form(...)):
        verify_csrf(request,csrf_token)
        with db() as conn:
            row=conn.execute("SELECT email,password_hash FROM b2b_customers WHERE email=%s",(email.strip().lower(),)).fetchone()
        if not row or not password_ok(password,row[1]): raise HTTPException(401,"Invalid credentials")
        request.session.clear()
        request.session["b2b_customer"]=row[0]
        return RedirectResponse("/b2b/account",303)

    @app.get("/b2b/account")
    def account(request: Request):
        email=request.session.get("b2b_customer")
        if not email: return RedirectResponse("/b2b/login",303)
        with db() as conn:
            rows=conn.execute("SELECT r.products,r.destination,r.terms,r.status FROM b2b_rfq r JOIN b2b_customer_requests c ON c.token_hash=r.token_hash WHERE c.email=%s ORDER BY r.created_at DESC LIMIT 100",(email,)).fetchall()
        return page("Müşteri paneli",'<a href="/b2b/rfq">Yeni teklif</a> · <a href="/b2b/orders">Siparişlerim</a>'+''.join('<article>'+'<br>'.join(escape(str(v)) for v in row)+'</article>' for row in rows)+'<form method="post" action="/b2b/logout"><input type="hidden" name="csrf_token" value="'+csrf(request)+'"><button>Çıkış</button></form>')

    @app.post("/b2b/logout")
    def customer_logout(request: Request, csrf_token: str=Form(...)):
        verify_csrf(request,csrf_token)
        request.session.clear()
        return RedirectResponse("/b2b/login",303)

    @app.get("/admin/b2b/orders")
    def admin_orders(request: Request):
        require_user(request)
        with db() as conn:
            quotes=conn.execute("SELECT r.token_hash,r.company,r.products FROM b2b_rfq r JOIN b2b_customer_requests c ON c.token_hash=r.token_hash LEFT JOIN b2b_orders o ON o.token_hash=r.token_hash WHERE r.status='quoted' AND o.order_id IS NULL").fetchall()
            orders=conn.execute("SELECT order_id,status,vehicle,container,eta,document_refs FROM b2b_orders ORDER BY order_id").fetchall()
        hidden='<input type="hidden" name="csrf_token" value="'+escape(csrf(request))+'">'
        body='<h2>Onaylanmış tekliflerden sipariş oluştur</h2>'
        for key,company,products in quotes:
            body+='<article>'+escape(company)+' — '+escape(products)+'<form method="post" action="/admin/b2b/orders/create">'+hidden+'<input type="hidden" name="key" value="'+escape(key)+'"><button>Sipariş oluştur</button></form></article>'
        for oid,status,vehicle,container,eta,refs in orders:
            body+='<article><h2>'+escape(oid)+'</h2><p>'+escape(status)+'</p><form method="post" action="/admin/b2b/orders/update">'+hidden+'<input type="hidden" name="order_id" value="'+escape(oid)+'"><label>Durum<select name="status">'+''.join('<option'+(' selected' if s==status else '')+'>'+s+'</option>' for s in ("confirmed","preparing","shipped","delivered","cancelled"))+'</select></label>'+''.join('<label>'+label+'<input name="'+name+'" maxlength="200" value="'+escape(value,quote=True)+'"></label>' for label,name,value in (("Araç plakası","vehicle",vehicle),("Konteyner","container",container),("Tahmini teslimat","eta",eta),("CMR / fatura / gümrük belge referansları","document_refs",refs)))+'<button>Güncelle</button></form></article>'
        return page("Sipariş ve lojistik yönetimi",body)

    @app.post("/admin/b2b/orders/create")
    def create_order(request: Request, key: str=Form(...,max_length=64), csrf_token: str=Form(...)):
        require_user(request)
        verify_csrf(request,csrf_token)
        oid="TGG-"+secrets.token_hex(10).upper()
        with db() as conn:
            row=conn.execute("INSERT INTO b2b_orders(order_id,token_hash) SELECT %s,r.token_hash FROM b2b_rfq r JOIN b2b_customer_requests c ON c.token_hash=r.token_hash WHERE r.token_hash=%s AND r.status='quoted' ON CONFLICT(token_hash) DO NOTHING RETURNING order_id",(oid,key)).fetchone()
        if not row: raise HTTPException(409,"Order unavailable")
        return RedirectResponse("/admin/b2b/orders",303)

    @app.post("/admin/b2b/orders/update")
    def update_order(request: Request, order_id: str=Form(...,max_length=64), status: str=Form(...), vehicle: str=Form("",max_length=200), container: str=Form("",max_length=200), eta: str=Form("",max_length=200), document_refs: str=Form("",max_length=200), csrf_token: str=Form(...)):
        require_user(request)
        verify_csrf(request,csrf_token)
        if status not in {"confirmed","preparing","shipped","delivered","cancelled"}: raise HTTPException(400)
        with db() as conn:
            row=conn.execute("UPDATE b2b_orders SET status=%s,vehicle=%s,container=%s,eta=%s,document_refs=%s WHERE order_id=%s RETURNING order_id",(status,vehicle,container,eta,document_refs,order_id)).fetchone()
        if not row: raise HTTPException(404)
        return RedirectResponse("/admin/b2b/orders",303)

    @app.get("/b2b/orders")
    def customer_orders(request: Request):
        email=request.session.get("b2b_customer")
        if not email: return RedirectResponse("/b2b/login",303)
        with db() as conn:
            rows=conn.execute("SELECT o.order_id,r.products,o.status,o.vehicle,o.container,o.eta,o.document_refs FROM b2b_orders o JOIN b2b_customer_requests c ON c.token_hash=o.token_hash JOIN b2b_rfq r ON r.token_hash=o.token_hash WHERE c.email=%s",(email,)).fetchall()
        return page("Siparişlerim",'<a href="/b2b/account">Müşteri paneli</a>'+''.join('<article>'+'<br>'.join(escape(label)+': '+escape(str(v)) for label,v in zip(("Sipariş","Ürünler","Durum","Araç","Konteyner","Tahmini teslimat","Belge referansları"),row))+'</article>' for row in rows))
