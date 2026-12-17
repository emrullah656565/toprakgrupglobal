"""B2B RFQ routes; mount from app.py after existing helpers are defined."""
import secrets
import hashlib
from html import escape
from fastapi import Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse

def install(app, db, csrf, verify_csrf, require_user):
    @app.on_event("startup")
    def init_rfq():
        with db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS b2b_rfq (
                token_hash TEXT PRIMARY KEY, company TEXT NOT NULL, email TEXT NOT NULL,
                products TEXT NOT NULL, destination TEXT NOT NULL, terms TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'received', created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())""")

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
