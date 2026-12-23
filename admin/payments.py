"""Hosted iyzico CheckoutForm for accepted B2B offers. No card data is handled here."""
import base64
import hashlib
import hmac
import http.client
import json
import os
import re
import secrets
from datetime import date
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit

from fastapi import Body, Form, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
import delivery

INIT = "/payment/iyzipos/checkoutform/initialize/auth/ecom"
RETRIEVE = "/payment/iyzipos/checkoutform/auth/ecom/detail"
CALLBACK = "https://toprak-grup-admin.onrender.com/b2b/payment/callback"
INIT_FIELDS = ("conversationId", "token")
RESULT_FIELDS = ("paymentStatus", "paymentId", "currency", "basketId", "conversationId", "paidPrice", "price", "token")
HOSTS = {"sandbox": "sandbox-api.iyzipay.com", "live": "api.iyzipay.com"}
STATE_LABELS = {"starting":"payment_review", "checkout":"payment_pending", "review":"payment_review", "paid":"payment_paid"}


def config():
    mode = os.getenv("B2B_IYZICO_MODE", "sandbox").strip()
    api = os.getenv("B2B_IYZICO_API_KEY", "").strip()
    secret = os.getenv("B2B_IYZICO_SECRET_KEY", "").strip()
    if (os.getenv("B2B_IYZICO_ENABLED") != "1" or mode not in HOSTS or not api or not secret
            or (mode == "live" and os.getenv("B2B_IYZICO_LIVE_APPROVED") != "1")):
        return None
    currencies = {"TRY", "USD", "EUR"} & set(os.getenv("B2B_IYZICO_CURRENCIES", "TRY").upper().split(","))
    return mode, api, secret, currencies


def signed_request(api, secret, path, body, nonce):
    digest = hmac.new(secret.encode(), (nonce + path).encode() + body, hashlib.sha256).hexdigest()
    auth = f"apiKey:{api}&randomKey:{nonce}&signature:{digest}"
    return "IYZWSv2 " + base64.b64encode(auth.encode()).decode()


def call(cfg, path, payload):
    mode, api, secret, _ = cfg
    nonce = secrets.token_hex(18)
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    conn = http.client.HTTPSConnection(HOSTS[mode], timeout=15)
    try:
        conn.request("POST", path, body, {"Content-Type":"application/json",
            "Authorization":signed_request(api, secret, path, body, nonce), "x-iyzi-rnd":nonce})
        res = conn.getresponse()
        data = res.read(1024*1024+1)
        if res.status != 200 or len(data)>1024*1024:
            raise ValueError("payment provider HTTP response")
        result = json.loads(data, parse_float=Decimal)
        if not isinstance(result, dict):
            raise ValueError("payment provider response")
        return result
    finally:
        conn.close()


def number(value):
    d = Decimal(str(value))
    if not d.is_finite():
        raise ValueError("invalid amount")
    return d


def sig_value(key, value):
    if key in {"price", "paidPrice"}:
        s = format(number(value), "f")
        return s.rstrip("0").rstrip(".") if "." in s else s
    if value is None or not isinstance(value, (str, int)):
        raise ValueError("invalid signature field")
    return str(value)


def verify_signature(result, fields, secret):
    try:
        msg = ":".join(sig_value(k, result[k]) for k in fields)
        actual = hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()
        sig = result.get("signature")
        return isinstance(sig, str) and sig.isascii() and hmac.compare_digest(actual, sig.lower())
    except (KeyError, ValueError, InvalidOperation, TypeError):
        return False


def allowed_url(value, mode):
    if not isinstance(value, str) or len(value)>2048:
        return False
    try:
        u = urlsplit(value)
        host = u.hostname or ""
        if u.scheme != "https" or u.username or u.password or u.port not in (None,443):
            return False
        return host.endswith((".iyzipay.com", ".iyzico.com")) and (
            host.startswith("sandbox-") if mode == "sandbox" else not host.startswith("sandbox-"))
    except ValueError:
        return False


def test_record(company, email, products):
    return (company.strip().upper().startswith(("TEST","DENEME")) or
            email.lower().endswith((".invalid","@example.com")) or
            products.strip().upper().startswith(("TEST","DENEME")))


def eligible(cfg, row):
    # row: key, revision, amount, currency, valid_until, status, decision, company, email, products
    return (cfg and row and row[3] in cfg[3] and row[4]>=date.today().isoformat()
            and row[5]=="quoted" and row[6]=="accepted" and not row[10]
            and test_record(row[7],row[8],row[9])==(cfg[0]=="sandbox"))


def init(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS b2b_payments (
        offer_key TEXT NOT NULL REFERENCES b2b_offers(token_hash),
        mode TEXT NOT NULL, revision TEXT NOT NULL, amount TEXT NOT NULL, currency TEXT NOT NULL,
        conversation_id TEXT NOT NULL UNIQUE, state TEXT NOT NULL DEFAULT 'starting',
        checkout_token TEXT UNIQUE, checkout_url TEXT, payment_id TEXT UNIQUE,
        transaction_id TEXT, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY(offer_key,mode))""")


def owned(conn, key, email):
    return conn.execute("""SELECT o.token_hash,o.revision,o.amount,o.currency,o.valid_until,
        r.status,o.decision,r.company,c.email,r.products,EXISTS(SELECT 1 FROM b2b_orders z WHERE z.token_hash=o.token_hash) FROM b2b_offers o
        JOIN b2b_rfq r ON r.token_hash=o.token_hash JOIN b2b_customer_requests c ON c.token_hash=o.token_hash
        WHERE o.token_hash=%s AND c.email=%s""",(key,email)).fetchone()


def account_view(conn, rows, email):
    cfg = config()
    result = {}
    for row in rows:
        key = row[4]
        existing = conn.execute("""SELECT state,mode,checkout_token FROM b2b_payments
           WHERE offer_key=%s ORDER BY CASE mode WHEN 'live' THEN 0 ELSE 1 END""",(key,)).fetchone()
        quote = owned(conn,key,email) if cfg and not existing else None
        if existing:
            state,mode,token = existing
            result[key] = {"label":STATE_LABELS.get(state,"payment_review"),"mode":mode,
                "resume":bool(cfg and cfg[0]==mode and state=="checkout"),
                "refresh":bool(cfg and cfg[0]==mode and token and state!="paid")}
        elif eligible(cfg,quote):
            result[key] = {"start":True,"mode":cfg[0]}
    return result


def admin_status(conn, key):
    rows=conn.execute("SELECT mode,state,payment_id,amount,currency,checkout_token IS NOT NULL FROM b2b_payments WHERE offer_key=%s",(key,)).fetchall()
    return rows


def reconcile(db, cfg, token):
    with db() as conn:
        row=conn.execute("""SELECT offer_key,conversation_id,amount,currency,state FROM b2b_payments
            WHERE checkout_token=%s AND mode=%s""",(token,cfg[0])).fetchone()
    if not row:
        return False
    key,conversation,amount,currency,state=row
    if state=="paid":
        return True
    try:
        result=call(cfg,RETRIEVE,{"locale":"tr","conversationId":conversation,"token":token})
        if (result.get("status")!="success" or not verify_signature(result,RESULT_FIELDS,cfg[2])
                or result.get("token")!=token or result.get("conversationId")!=conversation
                or result.get("basketId")!=conversation or result.get("currency")!=currency
                or number(result.get("price"))!=number(amount) or number(result.get("paidPrice"))!=number(amount)):
            return False
        if result.get("paymentStatus")!="SUCCESS" or result.get("fraudStatus")!=1:
            return False
        payment_id=result.get("paymentId")
        items=result.get("itemTransactions")
        if not isinstance(payment_id,str) or not payment_id or not isinstance(items,list) or len(items)!=1:
            return False
        item=items[0]
        if not isinstance(item,dict) or item.get("itemId")!=conversation or not isinstance(item.get("paymentTransactionId"),str) or not item["paymentTransactionId"]:
            return False
        with db() as conn:
            changed=conn.execute("""UPDATE b2b_payments SET state='paid',payment_id=%s,transaction_id=%s,updated_at=NOW()
               WHERE checkout_token=%s AND mode=%s AND state!='paid' RETURNING offer_key""",
               (payment_id,item["paymentTransactionId"],token,cfg[0])).fetchone()
            if changed:
                conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",("iyzico","payment."+cfg[0]+".paid",key))
        return True
    except (OSError, ValueError, InvalidOperation, TypeError, http.client.HTTPException):
        return False


def install(app,db,identity,csrf,verify_csrf,portal,require_user):
    def lookup(request,key):
        with db() as conn:
            email=identity(request,conn)
            if not email:
                raise HTTPException(401)
            row=owned(conn,key,email)
        if not row:
            raise HTTPException(404)
        return row,email

    @app.get("/b2b/payment/start")
    def payment_form(request:Request,key:str):
        cfg=config()
        row,email=lookup(request,key)
        if not eligible(cfg,row):
            raise HTTPException(409)
        with db() as conn:
            exists=conn.execute("SELECT 1 FROM b2b_payments WHERE offer_key=%s AND mode=%s",(key,cfg[0])).fetchone()
        if exists:
            return RedirectResponse("/b2b/account",303)
        return portal(request,"payment",offer=row,mode=cfg[0])

    @app.post("/b2b/payment/start")
    def start(request:Request,key:str=Form(...,max_length=64),csrf_token:str=Form(...),
              name:str=Form(...,max_length=100),surname:str=Form(...,max_length=100),
              identity_number:str=Form(...,max_length=32),phone:str=Form(...,max_length=25),
              billing_address:str=Form(...,max_length=500),billing_city:str=Form(...,max_length=100),
              billing_country:str=Form(...,max_length=100),shipping_address:str=Form(...,max_length=500),
              shipping_city:str=Form(...,max_length=100),shipping_country:str=Form(...,max_length=100),
              consent:str=Form(...)):
        verify_csrf(request,csrf_token)
        cfg=config()
        row,email=lookup(request,key)
        if not eligible(cfg,row):
            raise HTTPException(409)
        if consent!="yes" or not all(v.strip() for v in (name,surname,identity_number,phone,billing_address,
            billing_city,billing_country,shipping_address,shipping_city,shipping_country)):
            raise HTTPException(400)
        delivery.limit(db,request,"payment_start",8)
        conversation=secrets.token_hex(20)
        with db() as conn:
            locked=conn.execute("UPDATE b2b_rfq SET status=status WHERE token_hash=%s AND status='quoted' RETURNING token_hash",(key,)).fetchone()
            check=owned(conn,key,email)
            if not locked or not eligible(cfg,check) or row!=check:
                raise HTTPException(409)
            reserved=conn.execute("""INSERT INTO b2b_payments(offer_key,mode,revision,amount,currency,conversation_id)
                VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT(offer_key,mode) DO NOTHING RETURNING offer_key""",
                (key,cfg[0],row[1],row[2],row[3],conversation)).fetchone()
        if not reserved:
            return RedirectResponse("/b2b/account",303)
        # Sensitive buyer fields are sent directly to the provider over TLS, never stored or logged.
        billing={"address":billing_address.strip(),"city":billing_city.strip(),"country":billing_country.strip(),"contactName":name.strip()+" "+surname.strip()}
        shipping={"address":shipping_address.strip(),"city":shipping_city.strip(),"country":shipping_country.strip(),"contactName":name.strip()+" "+surname.strip()}
        payload={"locale":"tr" if request.session.get("lang","tr")=="tr" else "en",
            "conversationId":conversation,"basketId":conversation,"price":row[2],"paidPrice":row[2],
            "currency":row[3],"paymentGroup":"PRODUCT","enabledInstallments":[1],"callbackUrl":CALLBACK,
            "buyer":{"id":hashlib.sha256(email.encode()).hexdigest(),"name":name.strip(),"surname":surname.strip(),
            "identityNumber":identity_number.strip(),"email":email,"gsmNumber":phone.strip(),
            "registrationAddress":billing["address"],"city":billing["city"],"country":billing["country"],
            "ip":request.client.host if request.client else ""},
            "billingAddress":billing,"shippingAddress":shipping,
            "basketItems":[{"id":conversation,"price":row[2],"name":"Toprak Grup Global B2B offer","category1":"Wholesale","itemType":"PHYSICAL"}]}
        try:
            result=call(cfg,INIT,payload)
            token=result.get("token")
            url=result.get("paymentPageUrl")
            if (result.get("status")!="success" or result.get("conversationId")!=conversation
                or not isinstance(token,str) or not 1<=len(token)<=512
                or not verify_signature(result,INIT_FIELDS,cfg[2]) or not allowed_url(url,cfg[0])):
                raise ValueError("invalid checkout response")
            with db() as conn:
                conn.execute("""UPDATE b2b_payments SET checkout_token=%s,checkout_url=%s,state='checkout',updated_at=NOW()
                    WHERE conversation_id=%s AND state='starting'""",(token,url,conversation))
            return RedirectResponse(url,303)
        except (OSError,ValueError,TypeError,http.client.HTTPException):
            with db() as conn:
                conn.execute("UPDATE b2b_payments SET state='review',updated_at=NOW() WHERE conversation_id=%s AND state='starting'",(conversation,))
            return RedirectResponse("/b2b/account",303)

    @app.post("/b2b/payment/resume")
    def resume(request:Request,key:str=Form(...,max_length=64),csrf_token:str=Form(...)):
        verify_csrf(request,csrf_token)
        cfg=config()
        row,email=lookup(request,key)
        if not eligible(cfg,row):
            raise HTTPException(409)
        with db() as conn:
            record=conn.execute("SELECT checkout_url FROM b2b_payments WHERE offer_key=%s AND mode=%s AND state='checkout'",(key,cfg[0])).fetchone()
        if not record or not allowed_url(record[0],cfg[0]):
            raise HTTPException(409)
        return RedirectResponse(record[0],303)

    @app.post("/b2b/payment/refresh")
    def refresh(request:Request,key:str=Form(...,max_length=64),csrf_token:str=Form(...)):
        verify_csrf(request,csrf_token)
        cfg=config()
        row,email=lookup(request,key)
        if not cfg:
            raise HTTPException(409)
        delivery.limit(db,request,"payment_refresh",12)
        with db() as conn:
            record=conn.execute("SELECT checkout_token FROM b2b_payments WHERE offer_key=%s AND mode=%s",(key,cfg[0])).fetchone()
        if record and record[0]:
            reconcile(db,cfg,record[0])
        return RedirectResponse("/b2b/account",303)

    @app.post("/admin/b2b/payment/refresh")
    def admin_refresh(request:Request,key:str=Form(...,max_length=64),csrf_token:str=Form(...)):
        require_user(request)
        verify_csrf(request,csrf_token)
        cfg=config()
        if not cfg or not re.fullmatch("[a-f0-9]{64}",key):
            raise HTTPException(409)
        delivery.limit(db,request,"admin_payment_refresh",30)
        with db() as conn:
            record=conn.execute("SELECT checkout_token FROM b2b_payments WHERE offer_key=%s AND mode=%s",(key,cfg[0])).fetchone()
        if record and record[0]:
            reconcile(db,cfg,record[0])
        return RedirectResponse("/admin/b2b/offer?key="+key,303)

    @app.post("/b2b/payment/callback")
    def callback(request:Request,token:str=Form(...,max_length=512)):
        cfg=config()
        if cfg:
            delivery.limit(db,request,"payment_callback",100)
            reconcile(db,cfg,token)
        # Cross-site callbacks need no customer cookie. Only signed API results can update payment state.
        return RedirectResponse("/b2b/account",303)

    @app.post("/b2b/payment/webhook")
    def webhook(request:Request,payload:dict=Body(...)):
        cfg=config()
        if not cfg:
            return Response(status_code=503)
        fields=("iyziEventType","iyziPaymentId","token","paymentConversationId","status")
        try:
            values=[payload[k] for k in fields]
            if not all(isinstance(v,(str,int)) and 0<len(str(v))<=512 for v in values):
                raise ValueError
            expected=hmac.new(cfg[2].encode(),(cfg[2]+"".join(map(str,values))).encode(),hashlib.sha256).hexdigest()
            signature=request.headers.get("X-IYZ-SIGNATURE-V3","")
            if not signature.isascii() or not hmac.compare_digest(expected,signature.lower()):
                raise ValueError
        except (KeyError,ValueError,TypeError):
            return Response(status_code=400)
        token=str(payload["token"])
        with db() as conn:
            exists=conn.execute("SELECT 1 FROM b2b_payments WHERE checkout_token=%s AND conversation_id=%s AND mode=%s",
                (token,str(payload["paymentConversationId"]),cfg[0])).fetchone()
        if not exists:
            return Response(status_code=404)
        return Response(status_code=204 if reconcile(db,cfg,token) else 503)
