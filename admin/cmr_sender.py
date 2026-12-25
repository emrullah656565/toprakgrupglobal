"""Private registered sender profile and explicit per-revision sender mark."""
import json
import re
import secrets
from urllib.parse import urlencode
from fastapi import File, Form, HTTPException, Request, UploadFile
from fastapi.responses import RedirectResponse
from cmr_profile import ROOT, company_text, same_company, uri, validated_png, current_mark

PROFILE = ROOT + "/sender-profile"
APPLY = ROOT + "/sender-mark"
SUGGESTED_NAME = "Shahab Sahar Azar International Transport Co. (Ltd)"

def init(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS logistics_cmr_sender_profile(
        id INTEGER PRIMARY KEY, company_name TEXT NOT NULL, address TEXT NOT NULL,
        stamp BYTEA, signature BYTEA, revision TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS logistics_cmr_sender_marks(
        draft_id TEXT NOT NULL, order_id TEXT NOT NULL, revision TEXT NOT NULL,
        stamp BYTEA NOT NULL, signature BYTEA NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY(draft_id,order_id,revision))""")

def get_profile(conn):
    row=conn.execute("SELECT company_name,address,stamp,signature,revision FROM logistics_cmr_sender_profile WHERE id=1").fetchone()
    if not row:
        return dict(company="",address="",stamp=None,signature=None,revision="")
    return dict(company=row[0],address=row[1],stamp=bytes(row[2]) if row[2] else None,signature=bytes(row[3]) if row[3] else None,revision=row[4])

def current(conn,draft_id,order_id,revision):
    if not draft_id: return None
    row=conn.execute("SELECT stamp,signature FROM logistics_cmr_sender_marks WHERE draft_id=%s AND order_id=%s AND revision=%s",(draft_id,order_id,revision)).fetchone()
    return tuple(bytes(x) for x in row) if row else None

def install(app,db,csrf,verify_csrf,require_user,templates):
    def page(request,profile,error="",status=200):
        return templates.TemplateResponse(request,"cmr_sender_profile.html",dict(section="logistics_cmr",csrf=csrf(request),profile=profile,suggested_name=SUGGESTED_NAME,stamp_uri=uri(profile["stamp"]),signature_uri=uri(profile["signature"]),error=error),status_code=status,headers={"Cache-Control":"no-store"})
    @app.get(PROFILE)
    def profile_page(request:Request):
        try: require_user(request)
        except HTTPException as ex:
            if ex.status_code==401: return RedirectResponse("/admin/login",303)
            raise
        with db() as conn: profile=get_profile(conn)
        return page(request,profile)

    @app.post(PROFILE)
    async def save_profile(request:Request,csrf_token:str=Form(...),company:str=Form(...,max_length=200),address:str=Form(...,max_length=250),
                           revision:str=Form("",max_length=32),stamp:UploadFile|None=File(None),signature:UploadFile|None=File(None),
                           authorized:str=Form(""),remove_images:str=Form("")):
        actor=require_user(request);verify_csrf(request,csrf_token)
        company=company.strip();address=address.strip()
        try:
            if remove_images not in ("","yes"): raise HTTPException(400,"Geçersiz görsel kaldırma seçeneği.")
            if not company or not address: raise HTTPException(400,"Göndericinin doğrulanmış unvanı ve adresi gerekli.")
            if authorized!="yes": raise HTTPException(400,"Firma bilgilerini ve görselleri kaydetme yetkinizi onaylayın.")
            if remove_images and ((stamp and stamp.filename) or (signature and signature.filename)):
                raise HTTPException(400,"Görselleri aynı anda yükleyip kaldıramazsınız.")
            new_stamp=await validated_png(stamp)
            new_signature=await validated_png(signature)
            with db() as conn:
                old=get_profile(conn)
                if old["revision"]!=revision: raise HTTPException(409,"Gönderici profili değişmiş; tekrar açın.")
                # Never silently transfer a company's signature to a different legal identity.
                identity_changed=bool(old["revision"]) and not same_company(company_text(dict(company=company,address=address)),old)
                if identity_changed and (old["stamp"] or old["signature"]) and not remove_images and not (new_stamp and new_signature):
                    raise HTTPException(400,"Gönderici bilgileri değişti. İki görseli yeniden yükleyin veya kaldırın.")
                a,b=(None,None) if remove_images=="yes" else (new_stamp or old["stamp"],new_signature or old["signature"])
                rev=secrets.token_hex(16)
                if revision:
                    changed=conn.execute("""UPDATE logistics_cmr_sender_profile SET company_name=%s,address=%s,stamp=%s,signature=%s,revision=%s
                        WHERE id=1 AND revision=%s RETURNING id""",(company,address,a,b,rev,revision)).fetchone()
                else:
                    changed=conn.execute("""INSERT INTO logistics_cmr_sender_profile(id,company_name,address,stamp,signature,revision)
                        VALUES (1,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING RETURNING id""",(company,address,a,b,rev)).fetchone()
                if not changed: raise HTTPException(409,"Gönderici profili değişmiş.")
                conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(actor["username"],"cmr.sender_profile.update","sender"))
        except HTTPException as ex:
            with db() as conn: profile=get_profile(conn)
            if profile["revision"]==revision: profile.update(company=company,address=address)
            return page(request,profile,str(ex.detail),ex.status_code)
        return RedirectResponse(PROFILE,303)

    @app.post(APPLY)
    def apply(request:Request,csrf_token:str=Form(...),draft_id:str=Form(...,max_length=32),order_id:str=Form("",max_length=64),
              revision:str=Form(...,max_length=32),profile_revision:str=Form(...,max_length=32),confirm:str=Form("")):
        actor=require_user(request); verify_csrf(request,csrf_token)
        if not re.fullmatch("[a-f0-9]{32}",draft_id) or confirm!="yes":
            raise HTTPException(400,"Göndericinin bu belgeye özel onayını doğrulayın.")
        with db() as conn:
            if order_id:
                conn.execute("UPDATE logistics_cmr_drafts SET revision=revision WHERE id=%s AND order_id=%s",(draft_id,order_id))
                row=conn.execute("SELECT fields,revision FROM logistics_cmr_drafts WHERE id=%s AND order_id=%s",(draft_id,order_id)).fetchone()
            else:
                conn.execute("UPDATE logistics_cmr_standalone SET revision=revision WHERE id=%s",(draft_id,))
                row=conn.execute("SELECT fields,revision FROM logistics_cmr_standalone WHERE id=%s",(draft_id,)).fetchone()
            if not row: raise HTTPException(404)
            if row[1]!=revision: raise HTTPException(409,"Belge değişmiş; tekrar açıp kontrol edin.")
            own=current_mark(conn,draft_id,order_id,revision)
            if own and own[0]=="sender": raise HTTPException(409,"Gönderici kutusunda zaten şirket görseli var.")
            profile=get_profile(conn)
            if profile["revision"]!=profile_revision or not profile["stamp"] or not profile["signature"]:
                raise HTTPException(409,"Gönderici kaşesi, imzası veya profili eksik ya da değişmiş.")
            if not same_company(json.loads(row[0]).get("sender",""),profile):
                raise HTTPException(400,"Belgedeki gönderici unvanı ve adresi kayıtlı göndericiyle eşleşmeli.")
            changed=conn.execute("""INSERT INTO logistics_cmr_sender_marks(draft_id,order_id,revision,stamp,signature)
                VALUES (%s,%s,%s,%s,%s) ON CONFLICT(draft_id,order_id,revision) DO NOTHING RETURNING draft_id""",
                (draft_id,order_id,revision,profile["stamp"],profile["signature"])).fetchone()
            if not changed: raise HTTPException(409,"Bu belge sürümüne gönderici görselleri zaten eklenmiş.")
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(actor["username"],"cmr.sender_mark.approved",draft_id))
        return RedirectResponse(ROOT+"?"+urlencode({"order_id":order_id,"draft_id":draft_id,"print_view":1}),303)
