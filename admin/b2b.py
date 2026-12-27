"""B2B RFQ routes; mount from app.py after existing helpers are defined."""

import re
import os
import delivery
import payments
from portal_i18n import LANGS, TEXT, language
from fastapi import Query
import secrets
import hashlib
from datetime import date
from decimal import Decimal, InvalidOperation
from html import escape
from fastapi import Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from proforma import make_proforma


def install(
    app,
    db,
    csrf,
    verify_csrf,
    require_user,
    password_hash,
    password_ok,
    templates,
    secret,
):
    dummy = password_hash(secrets.token_urlsafe(32))

    def address(value):
        value = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9_.+%-]+@[a-z0-9.-]+\.[a-z]{2,63}", value):
            raise HTTPException(400)
        return value

    def verification_required():
        # Never let a production mail outage disable identity verification.
        return bool(os.getenv("RENDER")) or delivery.configured()

    def identity(request, conn):
        email = request.session.get("b2b_customer")
        if email:
            row = conn.execute(
                "SELECT version,verified FROM b2b_identity WHERE email=%s", (email,)
            ).fetchone()
            if (
                not row
                or row[0] != request.session.get("version")
                or (verification_required() and not row[1])
            ):
                request.session.clear()
                return None
        return email

    def portal(request, title, status=200, **values):
        lang = language(request)
        context = dict(
            t={k: v[lang] for k, v in TEXT.items()},
            langs=LANGS,
            lang=lang,
            title=title,
            csrf_token=csrf(request),
            customer=request.session.get("b2b_customer"),
            **values,
        )
        return templates.TemplateResponse(
            request, "portal.html", context, status_code=status
        )

    app.state.portal = portal

    @app.on_event("startup")
    def init_rfq():
        with db() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS b2b_customers (email TEXT PRIMARY KEY, company TEXT NOT NULL, password_hash TEXT NOT NULL)"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS b2b_customer_requests (token_hash TEXT PRIMARY KEY, email TEXT NOT NULL REFERENCES b2b_customers(email))"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS b2b_rfq (
                token_hash TEXT PRIMARY KEY, company TEXT NOT NULL, email TEXT NOT NULL,
                products TEXT NOT NULL, destination TEXT NOT NULL, terms TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'received', created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())"""
            )

    @app.on_event("startup")
    def init_orders():
        with db() as conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS b2b_orders (order_id TEXT PRIMARY KEY, token_hash TEXT UNIQUE NOT NULL REFERENCES b2b_rfq(token_hash), status TEXT NOT NULL DEFAULT 'confirmed', vehicle TEXT NOT NULL DEFAULT '', container TEXT NOT NULL DEFAULT '', eta TEXT NOT NULL DEFAULT '', document_refs TEXT NOT NULL DEFAULT '')"""
            )

            conn.execute("""CREATE TABLE IF NOT EXISTS b2b_events (
                id BIGSERIAL PRIMARY KEY, order_id TEXT NOT NULL REFERENCES b2b_orders(order_id),
                status TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS order_history ON b2b_events(order_id,id)"
            )
            conn.execute(
                "CREATE INDEX IF NOT EXISTS customer_quotes ON b2b_customer_requests(email)"
            )

            delivery.init(conn)
            conn.execute("""CREATE TABLE IF NOT EXISTS b2b_offers (
                token_hash TEXT PRIMARY KEY REFERENCES b2b_rfq(token_hash),
                amount TEXT NOT NULL, currency TEXT NOT NULL, valid_until TEXT NOT NULL,
                notes TEXT NOT NULL DEFAULT '', revision TEXT NOT NULL,
                decision TEXT NOT NULL DEFAULT 'pending', updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")

            payments.init(conn)

    delivery.install_worker(app, db, secret)
    payments.install(app, db, identity, csrf, verify_csrf, portal, require_user)

    labels = dict(
        confirmed="Onaylandı",
        preparing="Hazırlanıyor",
        shipped="Yolda",
        delivered="Teslim edildi",
        cancelled="İptal edildi",
    )
    transitions = dict(
        confirmed=("preparing", "shipped", "cancelled"),
        preparing=("shipped", "cancelled"),
        shipped=("delivered",),
        delivered=(),
        cancelled=(),
    )

    def record(conn, request, oid, status):
        key = conn.execute(
            "SELECT token_hash FROM b2b_orders WHERE order_id=%s", (oid,)
        ).fetchone()[0]
        delivery.notify(conn, key, status, oid)
        conn.execute(
            "INSERT INTO b2b_events(order_id,status) VALUES (%s,%s)", (oid, status)
        )
        conn.execute(
            "INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",
            (require_user(request)["username"], "order." + status, oid),
        )

    def page(title, body):
        return HTMLResponse(
            '<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>'
            + escape(title)
            + '</title><link rel="stylesheet" href="/admin/static/b2b.css"><body><header>TOPRAK GRUP <strong>GLOBAL</strong></header><main><h1>'
            + escape(title)
            + "</h1>"
            + body
            + "</main></body></html>",
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/b2b/rfq")
    def form(request: Request, products: str = ""):
        if len(products) > 3000:
            raise HTTPException(400, "Product list too long")
        with db() as conn:
            identity(request, conn)
        return portal(request, "rfq", products=products)

    @app.post("/b2b/rfq")
    def submit(
        request: Request,
        csrf_token: str = Form(...),
        company: str = Form(..., max_length=200),
        email: str = Form(..., max_length=254),
        products: str = Form(..., max_length=3000),
        destination: str = Form(..., max_length=200),
        terms: str = Form(...),
    ):
        verify_csrf(request, csrf_token)
        if (
            terms not in {"EXW", "FCA", "FOB", "CFR", "CIF", "DAP"}
            or "@" not in email
            or not all(x.strip() for x in (company, products, destination))
            or re.fullmatch(r"\s*\d+(?:[.,]\d+)?\s*(?:ton|kg|adet|mt|pcs|koli)\s*", products, re.IGNORECASE)
        ):
            raise HTTPException(400, "Invalid request")
        delivery.limit(db, request, "rfq", 35)
        token = secrets.token_urlsafe(32)
        with db() as conn:
            customer = identity(request, conn)
            email = customer or address(email)
            conn.execute(
                "INSERT INTO b2b_rfq(token_hash,company,email,products,destination,terms) VALUES (%s,%s,%s,%s,%s,%s)",
                (
                    hashlib.sha256(token.encode()).hexdigest(),
                    company,
                    email,
                    products,
                    destination,
                    terms,
                ),
            )

            if customer:
                conn.execute(
                    "INSERT INTO b2b_customer_requests(token_hash,email) VALUES (%s,%s)",
                    (hashlib.sha256(token.encode()).hexdigest(), customer),
                )
            delivery.notify(
                conn, hashlib.sha256(token.encode()).hexdigest(), "received"
            )
            # For guest requests, send a plain acknowledgment without any secret tracking code.
            # Verified account holders already receive their existing notification above.
            if not customer:
                delivery.queue(conn, email, "guest_received", language(request))
        return portal(request, "received", token=token)

    @app.get("/b2b/track")
    def track_form(request: Request):
        return portal(request, "track")

    @app.post("/b2b/track")
    def track(
        request: Request,
        token: str = Form(..., max_length=100),
        csrf_token: str = Form(...),
    ):
        verify_csrf(request, csrf_token)
        delivery.limit(db, request, "track", 60)
        with db() as conn:
            row = conn.execute(
                "SELECT status FROM b2b_rfq WHERE token_hash=%s",
                (hashlib.sha256(token.encode()).hexdigest(),),
            ).fetchone()
            offer = conn.execute("SELECT amount,currency,valid_until,notes,decision FROM b2b_offers WHERE token_hash=%s", (hashlib.sha256(token.encode()).hexdigest(),)).fetchone()
        if not row:
            raise HTTPException(404, "Request not found")
        return portal(request, "track", result=row[0], offer=offer if row[0]=="quoted" else None)

    status_labels = {"received": "Talep alındı", "reviewing": "İnceleniyor", "quoted": "Teklif hazırlandı", "closed": "Kapatıldı"}

    def is_test_rfq(row):
        company, email, products = (str(row[i] or "").strip() for i in (1, 2, 3))
        return (company.upper().startswith(("TEST", "DENEME")) or
                email.lower().endswith((".invalid", "@example.com")) or
                products.upper().startswith(("TEST", "DENEME")))

    def rfq_card(row, request):
        key, company, email, products, destination, terms, state = row
        test = is_test_rfq(row)
        fields = (("Firma", company), ("E-posta", email), ("Ürün ve miktar", products),
                  ("Teslimat yeri", destination), ("Teslim şekli", terms))
        details = "".join("<dt>" + escape(label) + "</dt><dd>" + escape(str(value or "—")) + "</dd>"
                          for label, value in fields)
        choices = "".join('<option value="' + escape(code) + '"' +
                          (' selected' if code == state else '') + '>' + escape(label) + '</option>'
                          for code, label in status_labels.items())
        tag = '<p><strong style="color:#a15a00">TEST KAYDI — gerçek teklif değil</strong></p>' if test else ''
        return ('<article style="margin:18px 0;padding:20px;border:1px solid #cad4db;border-radius:16px;background:white">' +
                tag + '<h2 style="margin:0 0 12px">' + escape(str(company)) + '</h2>' +
                '<dl style="display:grid;grid-template-columns:minmax(95px,35%) 1fr;gap:10px;overflow-wrap:anywhere">' + details + '</dl>' +
                '<p><strong>Durum: ' + escape(status_labels.get(state, state)) + '</strong></p>' +
                '<form method="post"><input type="hidden" name="csrf_token" value="' + csrf(request) +
                '"><input type="hidden" name="key" value="' + escape(key) +
                '"><label>Teklif durumu <select name="status">' + choices +
                '</select></label><button>Durumu güncelle</button></form>' +
                '<p><a href="/admin/b2b/offer?key=' + escape(key) + '">Ticari teklif düzenle</a></p></article>')

    @app.get("/admin/b2b")
    def inbox(request: Request, p: int = Query(1, ge=1, le=1000000), view: str = Query("active")):
        view = "tests" if view == "tests" else "active"
        try:
            require_user(request)
        except HTTPException as exc:
            if exc.status_code == 401:
                return RedirectResponse("/admin/login", status_code=303)
            raise
        # Psycopg uses % for query placeholders: escape literal LIKE wildcards as %%.
        test_rule = ("UPPER(TRIM(company)) LIKE 'TEST%%' OR UPPER(TRIM(company)) LIKE 'DENEME%%' "
                     "OR LOWER(email) LIKE '%%.invalid' OR LOWER(email) LIKE '%%@example.com' "
                     "OR UPPER(TRIM(products)) LIKE 'TEST%%' OR UPPER(TRIM(products)) LIKE 'DENEME%%'")
        where = "(" + test_rule + ")" if view == "tests" else "NOT (" + test_rule + ")"
        with db() as conn:
            rows = conn.execute(
                "SELECT token_hash,company,email,products,destination,terms,status FROM b2b_rfq "
                "WHERE " + where + " ORDER BY created_at DESC,token_hash LIMIT 21 OFFSET %s",
                ((p - 1) * 20,),
            ).fetchall()
        filtered = rows
        active_link = '<a href="/admin/b2b?view=active">Gerçek talepler</a>'
        tests_link = '<a href="/admin/b2b?view=tests">Test kayıtları</a>'
        heading = 'Test kayıtları' if view == 'tests' else 'Gerçek teklif talepleri'
        return page(
            "B2B teklif talepleri",
            '<nav><a href="/admin">Panel</a> · <a href="/admin/b2b/orders">Sipariş ve sevkiyat</a> · <a href="/admin/b2b/reports">Satış raporları</a> · <a href="/admin/logistics">Lojistik Talepleri</a></nav>'
            + '<nav style="margin:18px 0">' + active_link + ' · ' + tests_link + '</nav>'
            + '<h2>' + heading + '</h2>'
            + ("".join(rfq_card(row, request) for row in filtered[:20]) or '<p>Bu bölümde kayıt bulunamadı.</p>')
            + (f'<a href="?view={view}&amp;p={p-1}">Önceki</a> ' if p > 1 else "")
            + (f'<a href="?view={view}&amp;p={p+1}">Sonraki</a>' if len(rows) > 20 else ""),
        )

    @app.post("/admin/b2b")
    def update(
        request: Request,
        key: str = Form(..., max_length=64),
        status: str = Form(..., max_length=32),
        csrf_token: str = Form(...),
    ):
        require_user(request)
        verify_csrf(request, csrf_token)
        if status not in {"received", "reviewing", "quoted", "closed"}:
            raise HTTPException(400)
        with db() as conn:
            previous = conn.execute(
                "SELECT status FROM b2b_rfq WHERE token_hash=%s", (key,)
            ).fetchone()
            changed = conn.execute(
                "UPDATE b2b_rfq SET status=%s WHERE token_hash=%s AND NOT EXISTS (SELECT 1 FROM b2b_orders WHERE token_hash=%s) AND (%s='quoted' OR NOT EXISTS (SELECT 1 FROM b2b_payments WHERE offer_key=%s AND mode='live')) RETURNING token_hash",
                (status, key, key, status, key),
            ).fetchone()
            if not changed:
                raise HTTPException(409, "Siparişe bağlı veya bulunamayan teklif")
            if previous and previous[0] != status:
                delivery.notify(conn, key, status)
                conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",
                    (require_user(request)["username"], "rfq." + status, key))
        return RedirectResponse("/admin/b2b", 303)


    @app.get("/admin/b2b/offer")
    def offer_form(request: Request, key: str = Query(..., max_length=64)):
        try:
            require_user(request)
        except HTTPException as exc:
            if exc.status_code == 401:
                return RedirectResponse("/admin/login", status_code=303)
            raise
        with db() as conn:
            rfq = conn.execute("SELECT company,products,status FROM b2b_rfq WHERE token_hash=%s", (key,)).fetchone()
            offer = conn.execute("SELECT amount,currency,valid_until,notes,decision FROM b2b_offers WHERE token_hash=%s", (key,)).fetchone()
            order = conn.execute("SELECT order_id FROM b2b_orders WHERE token_hash=%s", (key,)).fetchone()
            payment_rows = payments.admin_status(conn, key)
            payment_cfg = payments.config()
        if not rfq:
            raise HTTPException(404)
        return templates.TemplateResponse(request, "offer.html", dict(rfq=rfq, offer=offer, key=key, csrf_token=csrf(request), locked=bool(order or (offer and offer[4]=="accepted")), payment_rows=payment_rows, payment_mode=payment_cfg[0] if payment_cfg else ""))

    @app.post("/admin/b2b/offer")
    def save_offer(request: Request, key: str = Form(..., max_length=64), amount: str = Form(..., max_length=24),
        currency: str = Form(...), valid_until: str = Form(..., max_length=10), notes: str = Form("", max_length=3000),
        csrf_token: str = Form(...)):
        user = require_user(request)
        verify_csrf(request, csrf_token)
        try:
            value = Decimal(amount)
            until = date.fromisoformat(valid_until)
            if not value.is_finite() or not 0 < value <= Decimal("1000000000") or value.quantize(Decimal(".01")) != value or until < date.today():
                raise ValueError
        except (ValueError, InvalidOperation):
            raise HTTPException(400, "Tutar veya geçerlilik tarihi hatalı")
        if currency not in {"USD", "EUR", "TRY"} or not notes.strip():
            raise HTTPException(400, "Para birimi hatalı")
        with db() as conn:
            # Lock the RFQ using a no-op write in both supported databases.
            row = conn.execute("UPDATE b2b_rfq SET status=status WHERE token_hash=%s AND status!='closed' RETURNING token_hash", (key,)).fetchone()
            if not row or conn.execute("SELECT order_id FROM b2b_orders WHERE token_hash=%s", (key,)).fetchone():
                raise HTTPException(409)
            updated = conn.execute("""INSERT INTO b2b_offers(token_hash,amount,currency,valid_until,notes,revision)
                VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(token_hash) DO UPDATE SET amount=EXCLUDED.amount,
                currency=EXCLUDED.currency,valid_until=EXCLUDED.valid_until,notes=EXCLUDED.notes,
                revision=EXCLUDED.revision,decision='pending',updated_at=NOW()
                WHERE b2b_offers.decision!='accepted' RETURNING token_hash""",
                (key, format(value, ".2f"), currency, until.isoformat(), notes.strip(), secrets.token_hex(16))).fetchone()
            if not updated:
                raise HTTPException(409)
            conn.execute("UPDATE b2b_rfq SET status='quoted' WHERE token_hash=%s", (key,))
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,'offer.sent',%s)", (user["username"], key))
            delivery.notify(conn, key, "quoted")
        return RedirectResponse("/admin/b2b", 303)

    @app.post("/b2b/offer/decision")
    def decide_offer(request: Request, key: str = Form(..., max_length=64), revision: str = Form(..., max_length=32),
        decision: str = Form(...), csrf_token: str = Form(...)):
        verify_csrf(request, csrf_token)
        if decision not in {"accepted", "declined"}:
            raise HTTPException(400)
        with db() as conn:
            email = identity(request, conn)
            if not email:
                raise HTTPException(401)
            locked = conn.execute("""UPDATE b2b_rfq SET status=status WHERE token_hash=%s AND status='quoted'
                AND EXISTS (SELECT 1 FROM b2b_customer_requests c WHERE c.token_hash=b2b_rfq.token_hash AND c.email=%s)
                RETURNING token_hash""", (key,email)).fetchone()
            if not locked:
                raise HTTPException(409)
            row = conn.execute("""UPDATE b2b_offers SET decision=%s,updated_at=NOW()
                WHERE token_hash=%s AND revision=%s AND decision='pending' AND valid_until>=%s
                AND EXISTS (SELECT 1 FROM b2b_customer_requests c WHERE c.token_hash=b2b_offers.token_hash AND c.email=%s)
                AND EXISTS (SELECT 1 FROM b2b_rfq r WHERE r.token_hash=b2b_offers.token_hash AND r.status='quoted')
                RETURNING token_hash""", (decision,key,revision,date.today().isoformat(),email)).fetchone()
            if not row:
                raise HTTPException(409)
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)", (email,"offer."+decision,key))
            delivery.notify(conn,key,decision)
        return RedirectResponse("/b2b/account", 303)

    @app.get("/b2b/login")
    @app.get("/b2b/register")
    @app.get("/b2b/forgot")
    @app.get("/b2b/resend")
    @app.get("/b2b/reset")
    @app.get("/b2b/verify")
    def customer_form(request: Request):
        return portal(request, request.url.path.split("/")[-1])

    @app.post("/b2b/register")
    def register(
        request: Request,
        email: str = Form(..., max_length=254),
        company: str = Form(..., max_length=200),
        password: str = Form(..., min_length=12, max_length=128),
        csrf_token: str = Form(...),
    ):
        verify_csrf(request, csrf_token)
        delivery.limit(db, request, "register", 10)
        if os.getenv("RENDER") and not delivery.configured():
            return portal(request, "unavailable", 503)
        email = address(email)
        if not company.strip():
            raise HTTPException(400)
        lang = language(request)
        with db() as conn:
            row = conn.execute(
                "INSERT INTO b2b_customers(email,company,password_hash) VALUES (%s,%s,%s) ON CONFLICT(email) DO NOTHING RETURNING email",
                (email, company.strip(), password_hash(password)),
            ).fetchone()
            if row:
                conn.execute(
                    "INSERT INTO b2b_identity(email,lang) VALUES (%s,%s)", (email, lang)
                )
                delivery.queue(conn, email, "verify", lang)
        if delivery.configured():
            return portal(request, "sent")
        return RedirectResponse("/b2b/login", 303)

    @app.post("/b2b/forgot")
    @app.post("/b2b/resend")
    def link(
        request: Request,
        email: str = Form(..., max_length=254),
        csrf_token: str = Form(...),
    ):
        verify_csrf(request, csrf_token)
        delivery.limit(db, request, "link", 8)
        if not delivery.configured():
            return portal(request, "unavailable", 503)
        email = address(email)
        kind = "reset" if request.url.path.endswith("forgot") else "verify"
        with db() as conn:
            row = conn.execute(
                "SELECT verified FROM b2b_identity WHERE email=%s", (email,)
            ).fetchone()
            if row and (kind == "reset" or not row[0]):
                delivery.queue(conn, email, kind, language(request))
        return portal(request, "sent")

    @app.post("/b2b/verify")
    @app.post("/b2b/reset")
    def complete(
        request: Request,
        token: str = Form(..., max_length=128),
        password: str = Form("", max_length=128),
        csrf_token: str = Form(...),
    ):
        verify_csrf(request, csrf_token)
        delivery.limit(db, request, "complete", 20)
        kind = request.url.path.split("/")[-1]
        if kind == "reset" and len(password) < 12:
            raise HTTPException(400)
        with db() as conn:
            email = delivery.consume(conn, secret, token, kind)
            if kind == "verify":
                row = conn.execute(
                    "SELECT password_hash FROM b2b_customers WHERE email=%s", (email,)
                ).fetchone()
                if not row or not password_ok(password, row[0]):
                    raise HTTPException(400)
            if kind == "reset":
                conn.execute(
                    "UPDATE b2b_customers SET password_hash=%s WHERE email=%s",
                    (password_hash(password), email),
                )
                conn.execute(
                    "DELETE FROM b2b_mail WHERE email=%s AND kind IN ('verify','reset')",
                    (email,),
                )
            conn.execute(
                "UPDATE b2b_identity SET verified=1,version=version+1 WHERE email=%s",
                (email,),
            )
        lang = language(request)
        request.session.clear()
        request.session["lang"] = lang
        return portal(request, "updated" if kind == "reset" else "verified")

    @app.post("/b2b/login")
    def customer_login(
        request: Request,
        email: str = Form(..., max_length=254),
        password: str = Form(..., max_length=128),
        csrf_token: str = Form(...),
    ):
        verify_csrf(request, csrf_token)
        delivery.limit(db, request, "login", 25)
        with db() as conn:
            row = conn.execute(
                "SELECT c.email,c.password_hash,i.verified,i.version FROM b2b_customers c JOIN b2b_identity i ON i.email=c.email WHERE c.email=%s",
                (email.strip().lower(),),
            ).fetchone()
        if not password_ok(password, row[1] if row else dummy) or not row:
            raise HTTPException(401)
        if verification_required() and not row[2]:
            return portal(request, "pending", 403)
        lang = language(request)
        request.session.clear()
        request.session.update(b2b_customer=row[0], version=row[3], lang=lang)
        with db() as conn:
            conn.execute(
                "UPDATE b2b_identity SET lang=%s WHERE email=%s", (lang, row[0])
            )
        return RedirectResponse("/b2b/account", 303)

    @app.get("/b2b/account")
    def account(request: Request, p: int = Query(1, ge=1, le=1000000)):
        with db() as conn:
            email = identity(request, conn)
            if not email:
                return RedirectResponse("/b2b/login", 303)
            rows = conn.execute(
                """SELECT r.products,r.destination,r.terms,r.status,r.token_hash,o.amount,o.currency,o.valid_until,o.notes,o.decision,o.revision FROM b2b_rfq r
             JOIN b2b_customer_requests c ON c.token_hash=r.token_hash LEFT JOIN b2b_offers o ON o.token_hash=r.token_hash WHERE c.email=%s
             ORDER BY r.created_at DESC,r.token_hash LIMIT 21 OFFSET %s""",
                (email, (p - 1) * 20),
            ).fetchall()
            payment_views = payments.account_view(conn, rows[:20], email)
        return portal(request, "account", rows=rows[:20], p=p, more=len(rows) > 20, today=date.today().isoformat(), payment_views=payment_views)

    def proforma_response(request, key, administrator=False):
        with db() as conn:
            if administrator:
                require_user(request)
                owner = ""
                params = (key,)
            else:
                email = identity(request, conn)
                if not email:
                    raise HTTPException(401)
                owner = " AND EXISTS (SELECT 1 FROM b2b_customer_requests c WHERE c.token_hash=r.token_hash AND c.email=%s)"
                params = (key,email)
            row = conn.execute("""SELECT r.company,r.email,r.products,r.destination,r.terms,
                f.amount,f.currency,f.valid_until,f.notes,f.revision,o.order_id
                FROM b2b_rfq r JOIN b2b_offers f ON f.token_hash=r.token_hash
                LEFT JOIN b2b_orders o ON o.token_hash=r.token_hash
                WHERE r.token_hash=%s AND f.decision='accepted' AND r.status='quoted'
                AND (o.order_id IS NULL OR o.status!='cancelled')""" + owner,params).fetchone()
        if not row:
            raise HTTPException(404)
        reference="PF-"+row[9][:16].upper()
        test=is_test_rfq((key,row[0],row[1],row[2]))
        return Response(make_proforma(row,reference,test),media_type="application/pdf",
            headers={"Content-Disposition":f'attachment; filename="{reference}.pdf"',"Cache-Control":"private, no-store"})

    @app.get("/b2b/proforma")
    def customer_proforma(request: Request, key: str = Query(..., max_length=64)):
        return proforma_response(request,key)

    @app.get("/admin/b2b/proforma")
    def admin_proforma(request: Request, key: str = Query(..., max_length=64)):
        return proforma_response(request,key,True)

    @app.get("/admin/b2b/reports")
    def sales_reports(request: Request):
        require_user(request)
        with db() as conn:
            rows=conn.execute("""SELECT r.token_hash,r.company,r.email,r.products,r.status,
                f.decision,f.amount,f.currency,o.status
                FROM b2b_rfq r LEFT JOIN b2b_offers f ON f.token_hash=r.token_hash
                LEFT JOIN b2b_orders o ON o.token_hash=r.token_hash""").fetchall()
        counts={k:0 for k in status_labels}
        decisions={k:0 for k in ("pending","accepted","declined")}
        orders={k:0 for k in labels}
        totals={}
        for row in rows:
            if is_test_rfq(row): continue
            _,_,_,_,status,decision,amount,currency,order=row
            counts[status]=counts.get(status,0)+1
            if decision in decisions: decisions[decision]+=1
            if order in orders: orders[order]+=1
            if decision=="accepted" and status=="quoted" and order!="cancelled":
                totals[currency]=totals.get(currency,Decimal(0))+Decimal(amount)
        def summary(title,values):
            return '<article><h2>'+escape(title)+'</h2><dl>'+''.join('<dt>'+escape(str(k))+'</dt><dd>'+escape(str(v))+'</dd>' for k,v in values.items())+'</dl></article>'
        return page("B2B satış raporları",
            '<nav><a href="/admin">Panel</a> · <a href="/admin/b2b">Teklifler</a> · <a href="/admin/logistics/reports">Lojistik raporları</a></nav>'
            '<p>Test kayıtları hariç. Tutarlar kabul edilen iptal edilmemiş teklif toplamlarıdır; gerçekleşmiş gelir veya tahsilat değildir. Para birimleri ayrı gösterilir.</p>'
            +summary("Teklif talepleri",{status_labels[k]:v for k,v in counts.items()})
            +summary("Teklif kararları",{ {"pending":"Bekliyor","accepted":"Kabul","declined":"Red"}[k]:v for k,v in decisions.items()})
            +summary("Siparişler",{labels[k]:v for k,v in orders.items()})
            +summary("Kabul edilen teklif toplamları",{k:format(v,".2f") for k,v in sorted(totals.items())}))

    @app.post("/b2b/logout")
    def customer_logout(request: Request, csrf_token: str = Form(...)):
        verify_csrf(request, csrf_token)
        lang = language(request)
        with db() as conn:
            email = identity(request, conn)
            if email:
                conn.execute(
                    "UPDATE b2b_identity SET version=version+1 WHERE email=%s", (email,)
                )
        request.session.clear()
        request.session["lang"] = lang
        return RedirectResponse("/b2b/login", 303)

    @app.get("/admin/b2b/orders")
    def admin_orders(request: Request):
        try:
            require_user(request)
        except HTTPException as exc:
            if exc.status_code == 401:
                return RedirectResponse("/admin/login", status_code=303)
            raise
        with db() as conn:
            quotes = conn.execute(
                "SELECT r.token_hash,r.company,r.products FROM b2b_rfq r JOIN b2b_customer_requests c ON c.token_hash=r.token_hash LEFT JOIN b2b_orders o ON o.token_hash=r.token_hash WHERE r.status='quoted' AND o.order_id IS NULL AND NOT EXISTS (SELECT 1 FROM b2b_offers f WHERE f.token_hash=r.token_hash AND f.decision!='accepted') AND NOT EXISTS (SELECT 1 FROM b2b_payments pay WHERE pay.offer_key=r.token_hash AND pay.mode='live' AND pay.state!='paid')"
            ).fetchall()
            orders = conn.execute(
                "SELECT o.order_id,o.status,o.vehicle,o.container,o.eta,o.document_refs,r.company,r.products,r.destination,r.terms FROM b2b_orders o JOIN b2b_rfq r ON r.token_hash=o.token_hash ORDER BY r.created_at DESC"
            ).fetchall()
        hidden = (
            '<input type="hidden" name="csrf_token" value="'
            + escape(csrf(request))
            + '">'
        )
        body = '<nav><a href="/admin/b2b">Tekliflere dön</a><a href="/admin/logistics/cmr">CMR İşlemleri</a></nav><h2>Onaylanmış tekliflerden sipariş oluştur</h2>'
        for key, company, products in quotes:
            body += (
                "<article>"
                + escape(company)
                + " — "
                + escape(products)
                + '<form method="post" action="/admin/b2b/orders/create">'
                + hidden
                + '<input type="hidden" name="key" value="'
                + escape(key)
                + '"><button>Sipariş oluştur</button></form></article>'
            )
        for (
            oid,
            status,
            vehicle,
            container,
            eta,
            refs,
            company,
            products,
            destination,
            terms,
        ) in orders:
            body += (
                "<article><h2>"
                + escape(oid)
                + "</h2><p>"
                + labels[status]
                + "</p><p>"
                + escape(" · ".join((company, products, destination, terms)))
                + "</p>"
            )
            if not transitions[status]:
                body += (
                    escape(" · ".join(filter(None, (vehicle, container, eta, refs))))
                    + "</article>"
                )
                continue
            body += (
                '<form method="post" action="/admin/b2b/orders/update">'
                + hidden
                + '<input type="hidden" name="order_id" value="'
                + escape(oid)
                + '"><label>Durum<select name="status">'
                + "".join(
                    f'<option value="{v}">{labels[v]}</option>'
                    for v in (status, *transitions[status])
                )
                + "</select></label>"
                + "".join(
                    "<label>"
                    + label
                    + '<input name="'
                    + name
                    + '" type="'
                    + ("date" if name == "eta" else "text")
                    + '" maxlength="200" value="'
                    + escape(value, quote=True)
                    + '"></label>'
                    for label, name, value in (
                        ("Araç plakası", "vehicle", vehicle),
                        ("Konteyner", "container", container),
                        ("Tahmini teslimat", "eta", eta),
                        (
                            "CMR / fatura / gümrük belge referansları",
                            "document_refs",
                            refs,
                        ),
                    )
                )
                + '<button>Güncelle</button></form><p><a href="/admin/logistics/cmr?new=1">Bağımsız CMR oluştur</a></p></article>'
            )
        return page("Sipariş ve lojistik yönetimi", body)

    @app.post("/admin/b2b/orders/create")
    def create_order(
        request: Request,
        key: str = Form(..., max_length=64),
        csrf_token: str = Form(...),
    ):
        require_user(request)
        verify_csrf(request, csrf_token)
        oid = "TGG-" + secrets.token_hex(10).upper()
        with db() as conn:
            locked = conn.execute("UPDATE b2b_rfq SET status=status WHERE token_hash=%s AND status='quoted' RETURNING token_hash", (key,)).fetchone()
            if not locked:
                raise HTTPException(409)
            row = conn.execute(
                "INSERT INTO b2b_orders(order_id,token_hash) SELECT %s,r.token_hash FROM b2b_rfq r JOIN b2b_customer_requests c ON c.token_hash=r.token_hash WHERE r.token_hash=%s AND r.status='quoted' AND NOT EXISTS (SELECT 1 FROM b2b_offers f WHERE f.token_hash=r.token_hash AND f.decision!='accepted') AND NOT EXISTS (SELECT 1 FROM b2b_payments pay WHERE pay.offer_key=r.token_hash AND pay.mode='live' AND pay.state!='paid') ON CONFLICT(token_hash) DO NOTHING RETURNING order_id",
                (oid, key),
            ).fetchone()
            if not row:
                raise HTTPException(409, "Order unavailable")
            record(conn, request, oid, "confirmed")
        return RedirectResponse("/admin/b2b/orders", 303)

    @app.post("/admin/b2b/orders/update")
    def update_order(
        request: Request,
        order_id: str = Form(..., max_length=64),
        status: str = Form(...),
        vehicle: str = Form("", max_length=200),
        container: str = Form("", max_length=200),
        eta: str = Form("", max_length=200),
        document_refs: str = Form("", max_length=200),
        csrf_token: str = Form(...),
    ):
        require_user(request)
        verify_csrf(request, csrf_token)
        from datetime import date

        if status not in labels:
            raise HTTPException(400)
        if eta:
            try:
                eta = date.fromisoformat(eta).isoformat()
            except ValueError:
                raise HTTPException(400, "Geçersiz tarih")
        with db() as conn:
            current = conn.execute(
                "SELECT status,vehicle,container,eta,document_refs FROM b2b_orders WHERE order_id=%s",
                (order_id,),
            ).fetchone()
            if not current:
                raise HTTPException(404)
            previous = current[0]
            if not transitions[previous] or (
                status != previous and status not in transitions[previous]
            ):
                raise HTTPException(409, "Geçersiz durum değişikliği")
            if tuple(current) == (
                status,
                vehicle.strip(),
                container.strip(),
                eta,
                document_refs.strip(),
            ):
                return RedirectResponse("/admin/b2b/orders", 303)
            row = conn.execute(
                "UPDATE b2b_orders SET status=%s,vehicle=%s,container=%s,eta=%s,document_refs=%s WHERE order_id=%s AND status=%s RETURNING order_id",
                (
                    status,
                    vehicle.strip(),
                    container.strip(),
                    eta,
                    document_refs.strip(),
                    order_id,
                    previous,
                ),
            ).fetchone()
            if not row:
                raise HTTPException(409)
            record(conn, request, order_id, status)
        return RedirectResponse("/admin/b2b/orders", 303)

    @app.get("/b2b/orders")
    def customer_orders(request: Request, p: int = Query(1, ge=1, le=1000000)):
        with db() as conn:
            email = identity(request, conn)
            if not email:
                return RedirectResponse("/b2b/login", 303)
            rows = conn.execute(
                """SELECT o.order_id,r.products,o.status,o.vehicle,o.container,o.eta,o.document_refs
             FROM b2b_orders o JOIN b2b_customer_requests c ON c.token_hash=o.token_hash
             JOIN b2b_rfq r ON r.token_hash=o.token_hash WHERE c.email=%s
             ORDER BY r.created_at DESC,o.order_id LIMIT 21 OFFSET %s""",
                (email, (p - 1) * 20),
            ).fetchall()
            history = {}
            freight_orders = set()
            for row in rows[:20]:
                if conn.execute("SELECT 1 FROM b2b_orders o JOIN logistics_requests l ON l.token_hash=o.token_hash WHERE o.order_id=%s", (row[0],)).fetchone():
                    freight_orders.add(row[0])
                history[row[0]] = [
                    (status, str(stamp)[:16])
                    for status, stamp in conn.execute(
                        "SELECT status,created_at FROM b2b_events WHERE order_id=%s ORDER BY id",
                        (row[0],),
                    ).fetchall()
                ]
        return portal(
            request, "orders", rows=rows[:20], history=history, freight_orders=freight_orders, p=p, more=len(rows) > 20
        )

    from logistics import install as install_logistics
    install_logistics(app, db, csrf, verify_csrf, require_user, identity, address, portal, templates, record)


