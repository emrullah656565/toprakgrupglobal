"""Transactional mail outbox. Signed action links are generated only at send time."""

import asyncio, hashlib, hmac, http.client, json, logging, os, re, secrets, time
from base64 import urlsafe_b64encode
from email.message import EmailMessage
from email.policy import SMTP
from urllib.parse import urlencode
from fastapi import HTTPException
from portal_i18n import TEXT

MAILBOX = "toprake363@gmail.com"
GMAIL_KEYS = ("GMAIL_CLIENT_ID", "GMAIL_CLIENT_SECRET", "GMAIL_REFRESH_TOKEN")


def configured():
    return brevo_configured() or all(os.getenv(key, "").strip() for key in GMAIL_KEYS)


def brevo_configured():
    return bool(os.getenv("BREVO_API_KEY", "").strip() and os.getenv("BREVO_SENDER_EMAIL", "").strip())


def init(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS b2b_identity (
      email TEXT PRIMARY KEY REFERENCES b2b_customers(email), verified INTEGER NOT NULL DEFAULT 0,
      version INTEGER NOT NULL DEFAULT 0, lang TEXT NOT NULL DEFAULT 'tr')""")
    conn.execute(
        """INSERT INTO b2b_identity(email) SELECT email FROM b2b_customers WHERE TRUE ON CONFLICT(email) DO NOTHING"""
    )
    conn.execute(
        """CREATE TABLE IF NOT EXISTS b2b_mail (
      mid TEXT PRIMARY KEY, email TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL,
      lang TEXT NOT NULL, expires BIGINT NOT NULL, due BIGINT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0)"""
    )
    conn.execute("CREATE INDEX IF NOT EXISTS b2b_due ON b2b_mail(due)")
    conn.execute("""CREATE TABLE IF NOT EXISTS b2b_limits (
       fingerprint TEXT PRIMARY KEY, hits INTEGER NOT NULL, expires BIGINT NOT NULL)""")


def limit(db, request, scope, count, seconds=600):
    now = int(time.time())
    host = request.client.host if request.client else "unknown"
    key = hashlib.sha256(f"{scope}|{host}|{now//seconds}".encode()).hexdigest()
    with db() as conn:
        conn.execute("DELETE FROM b2b_limits WHERE expires<=%s", (now,))
        hits = conn.execute(
            """INSERT INTO b2b_limits(fingerprint,hits,expires) VALUES (%s,1,%s)
          ON CONFLICT(fingerprint) DO UPDATE SET hits=b2b_limits.hits+1 RETURNING hits""",
            (key, now + seconds),
        ).fetchone()[0]
    if hits > count:
        raise HTTPException(429, "Rate limit", headers={"Retry-After": str(seconds)})


def digest(secret, mid):
    return hmac.new(secret.encode(), mid.encode(), hashlib.sha256).hexdigest()


def queue(conn, email, kind, lang, detail=""):
    if not configured():
        return
    now = int(time.time())
    action = kind in ("verify", "reset")
    if action:
        conn.execute("DELETE FROM b2b_mail WHERE email=%s AND kind=%s", (email, kind))
    conn.execute(
        """INSERT INTO b2b_mail(mid,email,kind,lang,detail,expires,due)
       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (
            secrets.token_hex(20),
            email,
            kind,
            lang,
            detail,
            now + (1800 if action else 86400),
            now,
        ),
    )


def notify(conn, key, state, oid=""):
    # Never forward account action links or private RFQ tracking codes.
    queue(conn, MAILBOX, "staff_" + state, "tr", oid if oid else "rfq:" + key)
    row = conn.execute(
        """SELECT i.email,i.lang FROM b2b_identity i JOIN b2b_customer_requests r
       ON r.email=i.email WHERE i.verified=1 AND r.token_hash=%s""",
        (key,),
    ).fetchone()
    if row:
        queue(conn, row[0], state, row[1], oid)


GUEST_ACK = {
    "tr": ("Talebiniz alındı", "Toprak Grup Global teklif talebiniz alınmıştır. Talebiniz incelendikten sonra sizinle iletişime geçilecektir. Gönderim sonrasında ekranda gösterilen özel takip kodunu saklayın. Bu mesaj fiyat teklifi veya sipariş onayı değildir."),
    "en": ("Your request was received", "Toprak Grup Global has received your quotation request. We will contact you after reviewing it. Keep the private tracking code displayed after submission. This message is not a quotation or order confirmation."),
    "fa": ("درخواست شما دریافت شد", "درخواست قیمت شما توسط توپراک گروپ گلوبال دریافت شد. پس از بررسی با شما تماس خواهیم گرفت. کد خصوصی پیگیری نمایش داده شده پس از ارسال را نگه دارید. این پیام پیشنهاد قیمت یا تأیید سفارش نیست."),
    "ar": ("تم استلام طلبك", "استلمت توبراك جروب جلوبال طلب عرض السعر الخاص بك. سنتواصل معك بعد مراجعته. احتفظ برمز المتابعة الخاص الذي ظهر بعد الإرسال. هذه الرسالة ليست عرض سعر أو تأكيد طلب."),
}


LOGISTICS_TITLES={
    "logistics_update":{"tr":"Sevkiyat güncellendi","en":"Shipment updated","fa":"محموله به‌روزرسانی شد","ar":"تم تحديث الشحنة"},
    "logistics_document":{"tr":"Yeni taşıma belgesi","en":"New shipment document","fa":"سند حمل جدید","ar":"وثيقة شحن جديدة"},
}

def logistics_notify(conn,oid,kind):
    # Only verified owner; no location, private notes, or documents in email.
    row=conn.execute("""SELECT i.email,i.lang FROM b2b_identity i
        JOIN b2b_customer_requests c ON c.email=i.email JOIN b2b_orders o ON o.token_hash=c.token_hash
        WHERE o.order_id=%s AND i.verified=1""",(oid,)).fetchone()
    if row:
        queue(conn,row[0],kind,row[1] if row[1] in LOGISTICS_TITLES[kind] else "tr",oid)


def consume(conn, secret, token, kind):
    mid, _, mac = token.partition(".")
    if (
        not re.fullmatch("[a-f0-9]{40}", mid)
        or not mac.isascii()
        or not hmac.compare_digest(digest(secret, mid), mac)
    ):
        raise HTTPException(400)
    row = conn.execute(
        "DELETE FROM b2b_mail WHERE mid=%s AND kind=%s AND expires>%s RETURNING email",
        (mid, kind, int(time.time())),
    ).fetchone()
    if not row:
        raise HTTPException(400)
    return row[0]


def _post(host, path, payload, headers):
    client = http.client.HTTPSConnection(host, timeout=8)
    try:
        client.request("POST", path, payload, headers)
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Google mail request failed ({response.status})")
        return json.loads(response.read())
    finally:
        client.close()


def send_via_brevo(email, subject, body):
    """HTTPS transactional mail for Render Free, which blocks outbound SMTP ports."""
    sender = os.environ["BREVO_SENDER_EMAIL"].strip()
    key = os.environ["BREVO_API_KEY"].strip()
    client = http.client.HTTPSConnection("api.brevo.com", timeout=12)
    payload = json.dumps({
        "sender": {"name": "Toprak Grup Global", "email": sender},
        "to": [{"email": email}],
        "replyTo": {"email": MAILBOX},
        "subject": subject,
        "textContent": body,
    }, ensure_ascii=False).encode("utf-8")
    try:
        client.request("POST", "/v3/smtp/email", body=payload, headers={
            "accept": "application/json",
            "content-type": "application/json",
            "api-key": key,
        })
        response = client.getresponse()
        raw = response.read(4096)
        if response.status not in (200, 201, 202):
            raise RuntimeError(f"Transactional email API returned {response.status}")
        result = json.loads(raw)
        if not result.get("messageId"):
            raise RuntimeError("Transactional email API response did not contain a messageId")
    finally:
        client.close()


def send(mid, email, subject, body):
    if brevo_configured():
        return send_via_brevo(email, subject, body)
    msg = EmailMessage(policy=SMTP)
    msg["From"] = f"Toprak Grup Global <{MAILBOX}>"
    msg["Reply-To"] = MAILBOX
    msg["To"] = email
    msg["Subject"] = subject
    msg["Message-ID"] = f"<{mid}@toprakgrupglobal.com.tr>"
    msg.set_content(body)
    token = _post(
        "oauth2.googleapis.com",
        "/token",
        urlencode(
            {
                "client_id": os.environ["GMAIL_CLIENT_ID"],
                "client_secret": os.environ["GMAIL_CLIENT_SECRET"],
                "refresh_token": os.environ["GMAIL_REFRESH_TOKEN"],
                "grant_type": "refresh_token",
            }
        ),
        {"Content-Type": "application/x-www-form-urlencoded"},
    )["access_token"]
    # Name the authorized mailbox explicitly so credentials for another account fail.
    result = _post(
        "gmail.googleapis.com",
        f"/gmail/v1/users/{MAILBOX}/messages/send",
        json.dumps({"raw": urlsafe_b64encode(msg.as_bytes()).decode("ascii")}),
        {"Content-Type": "application/json", "Authorization": "Bearer " + token},
    )
    if not result.get("id"):
        raise RuntimeError("Missing Gmail message ID")


def drain(db, secret):
    now = int(time.time())
    with db() as conn:
        conn.execute("DELETE FROM b2b_mail WHERE expires<=%s", (now,))
        jobs = conn.execute(
            """SELECT mid,email,kind,lang,detail,attempts FROM b2b_mail
         WHERE due<=%s AND attempts<6 ORDER BY due,mid LIMIT 10""",
            (now,),
        ).fetchall()
    for mid, email, kind, lang, detail, attempt in jobs:
        with db() as conn:
            if not conn.execute(
                "UPDATE b2b_mail SET attempts=attempts+1,due=%s WHERE mid=%s AND due<=%s RETURNING mid",
                (now + 30 * 2**attempt, mid, now),
            ).fetchone():
                continue
        base = "https://portal.toprakgrupglobal.com.tr/b2b/"
        staff = kind.startswith("staff_")
        title = (LOGISTICS_TITLES[kind][lang] if kind in LOGISTICS_TITLES else GUEST_ACK[lang][0] if kind == "guest_received" else TEXT[kind.removeprefix("staff_")][lang])
        if staff:
            is_rfq = detail.startswith("rfq:")
            section = "/orders" if detail and not is_rfq else ""
            title = ("Sipariş" if section else "Teklif") + " · " + title
            body = f"{'' if is_rfq else detail} {title}\nhttps://toprak-grup-admin.onrender.com/admin/b2b{section}"
            if is_rfq:
                # Read the latest RFQ data only for the internal staff notification.
                # The private tracking token never appears in the message.
                with db() as conn:
                    rfq = conn.execute(
                        "SELECT company,email,products,destination,terms FROM b2b_rfq WHERE token_hash=%s",
                        (detail[4:],),
                    ).fetchone()
                if rfq:
                    def clean(value, limit=500):
                        return " ".join(str(value or "—").split())[:limit]

                    company, customer_email, products, destination, terms = rfq
                    title += " · " + clean(company, 80)
                    body = (
                        "Toprak Grup Global — B2B teklif bildirimi\n\n"
                        f"Durum: {TEXT[kind.removeprefix('staff_')][lang]}\n"
                        f"Firma: {clean(company, 200)}\n"
                        f"Müşteri e-postası: {clean(customer_email, 254)}\n"
                        f"Ürün ve miktar: {clean(products, 3000)}\n"
                        f"Teslimat yeri: {clean(destination, 200)}\n"
                        f"Teslim şekli: {clean(terms, 30)}\n\n"
                        "Teklif yönetimi: https://toprak-grup-admin.onrender.com/admin/b2b"
                    )
        elif kind in LOGISTICS_TITLES:
            section = "tracking" if kind=="logistics_update" else "documents"
            body = f"{detail} · {title}\n{base}logistics/{section}?"+urlencode({"order_id":detail,"lang":lang})
        elif kind == "guest_received":
            body = GUEST_ACK[lang][1] + "\n" + base + "track?lang=" + lang
        elif kind in ("verify", "reset"):
            body = (
                f"{title}\n{base}{kind}?lang={lang}#token={mid}.{digest(secret,mid)}\n\n"
                + TEXT["expires"][lang]
            )
        else:
            tab = "orders" if detail else "account"
            body = f"{detail} {title}\n{base}{tab}?lang={lang}"
        try:
            send(mid, email, "Toprak Grup Global · " + title, body)
        except Exception:
            logging.warning("Mail delivery failed on attempt %s", attempt + 1)
            continue
        with db() as conn:
            if kind in ("verify", "reset"):
                conn.execute("UPDATE b2b_mail SET due=expires WHERE mid=%s", (mid,))
            else:
                conn.execute("DELETE FROM b2b_mail WHERE mid=%s", (mid,))


def install_worker(app, db, secret):
    async def run():
        while True:
            try:
                await asyncio.to_thread(drain, db, secret)
            except Exception:
                logging.error("B2B mail worker unavailable")
            await asyncio.sleep(8)

    @app.on_event("startup")
    async def start():
        if configured():
            app.state.delivery = asyncio.create_task(run())

    @app.on_event("shutdown")
    async def stop():
        task = getattr(app.state, "delivery", None)
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


