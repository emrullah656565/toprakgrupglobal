"""Administrator-only password recovery to the fixed, verified company mailbox."""
import hashlib
import logging
import re
import secrets
import time
from fastapi import Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

TTL = 1800
COOLDOWN = 300
PORTAL = "https://portal.toprakgrupglobal.com.tr"

def token_hash(token):
    return hashlib.sha256(token.encode("ascii")).hexdigest()

def init(db):
    with db() as conn:
        conn.execute("""CREATE TABLE IF NOT EXISTS admin_password_recovery (
           scope TEXT PRIMARY KEY, username TEXT NOT NULL, token_hash TEXT NOT NULL,
           requested_at BIGINT NOT NULL, expires BIGINT NOT NULL, consumed BOOLEAN NOT NULL DEFAULT FALSE)""")

def install(app, db, csrf, verify_csrf, password_hash, templates, delivery, admin_username):
    @app.on_event("startup")
    def recovery_startup():
        init(db)

    def page(request, view, message=None, status=200):
        return templates.TemplateResponse(request,"admin-recovery.html",
          {"csrf":csrf(request),"view":view,"message":message},status_code=status)

    @app.get("/admin/recovery", response_class=HTMLResponse)
    def recovery(request: Request):
        return page(request,"request")

    @app.post("/admin/recovery", response_class=HTMLResponse)
    def request_recovery(request: Request, csrf_token: str = Form(...)):
        verify_csrf(request,csrf_token)
        delivery.limit(db,request,"admin-recovery-request",5,seconds=600)
        generic = "Talebiniz alındı. Yetkili şirket e-posta kutusunda yenileme bağlantısını kontrol edin. Mevcut geçerli bir bağlantı varsa tekrar gönderilmez."
        if not delivery.configured():
            logging.warning("Admin recovery mail unavailable")
            return page(request,"request",generic)
        now = int(time.time())
        token = secrets.token_urlsafe(32)
        hashed = token_hash(token)
        with db() as conn:
            user = conn.execute("SELECT username FROM users WHERE username=%s AND role='admin' AND active=TRUE",(admin_username,)).fetchone()
            if not user:
                logging.warning("Admin recovery account unavailable")
                return page(request,"request",generic)
            accepted = conn.execute("""INSERT INTO admin_password_recovery(scope,username,token_hash,requested_at,expires,consumed)
               VALUES ('admin',%s,%s,%s,%s,FALSE)
               ON CONFLICT(scope) DO UPDATE SET username=EXCLUDED.username,token_hash=EXCLUDED.token_hash,
                    requested_at=EXCLUDED.requested_at,expires=EXCLUDED.expires,consumed=FALSE
               WHERE admin_password_recovery.requested_at<=%s AND
                    (admin_password_recovery.consumed=TRUE OR admin_password_recovery.expires<=%s)
               RETURNING scope""",(user[0],hashed,now,now+TTL,now-COOLDOWN,now)).fetchone()
        if accepted:
            try:
                delivery.send(secrets.token_hex(16),delivery.MAILBOX,"Toprak Grup Global · Yönetici şifre yenileme",
                    "Yönetici hesabınız için şifre yenileme talebi alınmıştır.\n"
                    f"Kullanıcı adınız: {user[0]}\n\n"
                    "Yeni şifrenizi aşağıdaki güvenli bağlantı üzerinden belirleyin. Bağlantı 30 dakika geçerlidir ve yalnızca bir kez kullanılabilir.\n"
                    f"{PORTAL}/admin/recovery/reset#token={token}\n\n"
                    "Bu talebi siz oluşturmadıysanız bağlantıyı kullanmayın.")
                logging.info("Admin recovery email accepted by delivery provider")
            except Exception:
                logging.warning("Admin recovery email delivery failed")
                with db() as conn:
                    conn.execute("UPDATE admin_password_recovery SET expires=%s WHERE scope='admin' AND token_hash=%s",(now+COOLDOWN,hashed))
        return page(request,"request",generic)

    @app.get("/admin/recovery/reset", response_class=HTMLResponse)
    def reset_page(request: Request):
        return page(request,"reset")

    @app.post("/admin/recovery/reset", response_class=HTMLResponse)
    def reset(request: Request, csrf_token: str=Form(...), token: str=Form("",max_length=100),
              new_password: str=Form(...,max_length=128), confirm_password: str=Form(...,max_length=128)):
        verify_csrf(request,csrf_token)
        delivery.limit(db,request,"admin-recovery-reset",10,seconds=600)
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}",token):
            return page(request,"invalid","Bağlantı geçersiz veya süresi dolmuş. Yeni bir bağlantı isteyin.",400)
        if not 12<=len(new_password)<=128 or new_password!=confirm_password:
            return page(request,"invalid","Şifreler eşleşmeli ve en az 12 karakter olmalıdır. E-postadaki bağlantıyı tekrar açın.",400)
        digest=token_hash(token)
        now=int(time.time())
        with db() as conn:
            row=conn.execute("""UPDATE admin_password_recovery SET consumed=TRUE
                 WHERE scope='admin' AND token_hash=%s AND consumed=FALSE AND expires>%s RETURNING username""",
                (digest,now)).fetchone()
            if not row or row[0]!=admin_username:
                raise HTTPException(400,"Bağlantı geçersiz, kullanılmış veya süresi dolmuş.")
            changed=conn.execute("UPDATE users SET password_hash=%s WHERE username=%s AND role='admin' AND active=TRUE RETURNING username",
                 (password_hash(new_password),row[0])).fetchone()
            if not changed:
                raise HTTPException(400,"Yönetici hesabı bulunamadı.")
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(row[0],"Şifre yenileme","Yönetici hesabı"))
        request.session.clear()
        return RedirectResponse("/admin/login?recovered=1",303)
