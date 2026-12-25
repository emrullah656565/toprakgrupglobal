"""Private CMR company profile and per-document, non-cryptographic visual marks."""
import base64
import io
import json
import re
import secrets
from starlette.concurrency import run_in_threadpool
from urllib.parse import urlencode
from fastapi import Form, File, UploadFile, HTTPException, Request
from fastapi.responses import RedirectResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from cmr_mark_display import print_stamp

ROOT="/admin/logistics/cmr"
PROFILE=ROOT+"/profile"
ROLES={"sender":"Gönderici","carrier":"Taşıyıcı","consignee":"Alıcı"}

def init(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS logistics_cmr_profile(
        id INTEGER PRIMARY KEY, company_name TEXT NOT NULL, address TEXT NOT NULL,
        default_role TEXT NOT NULL, image BYTEA, revision TEXT NOT NULL)""")
    conn.execute("""CREATE TABLE IF NOT EXISTS logistics_cmr_visual_marks(
        draft_id TEXT NOT NULL, order_id TEXT NOT NULL, revision TEXT NOT NULL,
        role TEXT NOT NULL, image BYTEA NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
        PRIMARY KEY(draft_id,order_id,revision))""")

def get_profile(conn):
    row=conn.execute("SELECT company_name,address,default_role,image,revision FROM logistics_cmr_profile WHERE id=1").fetchone()
    if row:
        return dict(company=row[0],address=row[1],role=row[2],image=bytes(row[3]) if row[3] else None,revision=row[4])
    settings=dict(conn.execute("SELECT key,value FROM settings WHERE key IN ('company_name','address')").fetchall())
    return dict(company=settings.get("company_name","")[:200],address=settings.get("address","")[:250],role="",image=None,revision="")

def company_text(profile):
    return "\n".join(x for x in (profile["company"],profile["address"]) if x)

def same_company(value, profile):
    # HTML textareas submit CRLF; tolerate whitespace only, never different parties.
    return bool(profile["company"].strip() and profile["address"].strip()) and " ".join(value.split()) == " ".join(company_text(profile).split())

def uri(data):
    return "data:image/png;base64,"+base64.b64encode(data).decode("ascii") if data else ""

def current_mark(conn,draft_id,order_id,revision):
    if not draft_id: return None
    row=conn.execute("SELECT role,image FROM logistics_cmr_visual_marks WHERE draft_id=%s AND order_id=%s AND revision=%s",(draft_id,order_id,revision)).fetchone()
    return (row[0],bytes(row[1])) if row else None

MAX_UPLOAD=10*1024*1024
MAX_STORED=2*1024*1024
MAX_PIXELS=40_000_000
MAX_EDGE=2000

def normalize_png(raw):
    # Preserve the actual photographed mark and orientation. Never infer or
    # recreate faded letters; downscale only and strip EXIF metadata.
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in ("PNG","JPEG") or source.width*source.height>MAX_PIXELS or max(source.size)>10000:
                raise ValueError()
            if getattr(source,"n_frames",1)!=1: raise ValueError()
            source.thumbnail((MAX_EDGE,MAX_EDGE),Image.Resampling.LANCZOS)
            oriented=ImageOps.exif_transpose(source)
            mode="RGBA" if "A" in oriented.getbands() or "transparency" in oriented.info else "RGB"
            image=oriented.convert(mode)
            image.info.clear()
            # Large photographic PNGs can expand; keep shrinking until safely
            # within the existing per-document storage and rendering budget.
            for _ in range(10):
                buf=io.BytesIO()
                image.save(buf,format="PNG",optimize=True)
                if buf.tell()<=MAX_STORED:
                    return buf.getvalue()
                image.thumbnail((max(1,int(image.width*.8)),max(1,int(image.height*.8))),Image.Resampling.LANCZOS)
            raise ValueError()
    except (UnidentifiedImageError,OSError,ValueError,Image.DecompressionBombError):
        raise HTTPException(400,"Geçerli, tek kareli PNG veya JPEG görseli yükleyin (en fazla 40 megapiksel).")

async def validated_png(upload):
    if not upload or not upload.filename: return None
    raw=await upload.read(MAX_UPLOAD+1)
    if not raw or len(raw)>MAX_UPLOAD:
        raise HTTPException(400,"PNG veya JPEG dosyası en fazla 10 MB olmalıdır.")
    return await run_in_threadpool(normalize_png,raw)

def install(app,db,csrf,verify_csrf,require_user,templates):
    def render_profile(request,profile,error="",status_code=200):
        return templates.TemplateResponse(request,"cmr_profile.html",dict(section="logistics_cmr",csrf=csrf(request),profile=profile,roles=ROLES,preview=uri(profile["image"]),print_preview=uri(print_stamp(profile["image"])),error=error),status_code=status_code,headers={"Cache-Control":"no-store"})

    @app.get(PROFILE)
    def profile_page(request:Request):
        try: require_user(request)
        except HTTPException as ex:
            if ex.status_code==401: return RedirectResponse("/admin/login",303)
            raise
        with db() as conn: profile=get_profile(conn)
        return render_profile(request,profile)

    @app.post(PROFILE)
    async def save_profile(request:Request,csrf_token:str=Form(...),company:str=Form(...,max_length=200),
                           address:str=Form(...,max_length=250),role:str=Form("",max_length=12),revision:str=Form("",max_length=32),
                           image:UploadFile|None=File(None),remove_image:str=Form(""),image_authorized:str=Form("")):
        actor=require_user(request); verify_csrf(request,csrf_token)
        company=company.strip(); address=address.strip()
        if not company or not address or (role and role not in ROLES): raise HTTPException(400,"Şirket unvanı, adresi ve geçerli rol gerekli.")
        try:
            if image and image.filename and image_authorized!="yes":
                raise HTTPException(400,"Görseli kullanma yetkinizi onaylayın.")
            if image and image.filename and remove_image:
                raise HTTPException(400,"Aynı anda görsel yükleyip kaldıramazsınız.")
            new_img=await validated_png(image)
        except HTTPException as ex:
            with db() as conn:
                profile=get_profile(conn)
            # Preserve entered values only if the saved profile version has not changed.
            if profile["revision"]==revision:
                profile.update(company=company,address=address,role=role)
            return render_profile(request,profile,str(ex.detail),ex.status_code)
        with db() as conn:
            old=get_profile(conn)
            if old["revision"]!=revision: raise HTTPException(409,"Profil değişmiş; sayfayı yeniden açın.")
            data=None if remove_image=="yes" else new_img or old["image"]
            new=secrets.token_hex(16)
            if revision:
                changed=conn.execute("""UPDATE logistics_cmr_profile SET company_name=%s,address=%s,default_role=%s,image=%s,revision=%s
                    WHERE id=1 AND revision=%s RETURNING id""",(company,address,role,data,new,revision)).fetchone()
            else:
                changed=conn.execute("""INSERT INTO logistics_cmr_profile(id,company_name,address,default_role,image,revision)
                    VALUES (1,%s,%s,%s,%s,%s) ON CONFLICT(id) DO NOTHING RETURNING id""",(company,address,role,data,new)).fetchone()
            if not changed: raise HTTPException(409)
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(actor["username"],"cmr.profile.update","company"))
        return RedirectResponse(PROFILE,303)

    @app.post(ROOT+"/visual-mark")
    def apply_mark(request:Request,csrf_token:str=Form(...),draft_id:str=Form(...,max_length=32),
                   order_id:str=Form("",max_length=64),revision:str=Form(...,max_length=32),
                   role:str=Form(...,max_length=12),confirm:str=Form(""),profile_revision:str=Form("",max_length=32)):
        actor=require_user(request); verify_csrf(request,csrf_token)
        if not re.fullmatch("[a-f0-9]{32}",draft_id) or role not in ROLES or confirm!="yes":
            raise HTTPException(400,"Yalnızca yetkili olduğunuz şirket alanına görsel ekleme işlemini onaylayın.")
        with db() as conn:
            if order_id:
                conn.execute("UPDATE logistics_cmr_drafts SET revision=revision WHERE id=%s AND order_id=%s",(draft_id,order_id))
                row=conn.execute("SELECT fields,revision FROM logistics_cmr_drafts WHERE id=%s AND order_id=%s",(draft_id,order_id)).fetchone()
            else:
                conn.execute("UPDATE logistics_cmr_standalone SET revision=revision WHERE id=%s",(draft_id,))
                row=conn.execute("SELECT fields,revision FROM logistics_cmr_standalone WHERE id=%s",(draft_id,)).fetchone()
            if not row: raise HTTPException(404)
            if row[1]!=revision: raise HTTPException(409,"Belge değişmiş; tekrar açıp kontrol edin.")
            if role=="sender" and conn.execute("SELECT 1 FROM logistics_cmr_sender_marks WHERE draft_id=%s AND order_id=%s AND revision=%s",(draft_id,order_id,revision)).fetchone():
                raise HTTPException(409,"Gönderici kutusunda zaten kayıtlı gönderici görselleri var.")
            profile=get_profile(conn)
            if profile["revision"]!=profile_revision or not profile["image"]: raise HTTPException(409,"Kaşe/imza görseli veya profil değişmiş.")
            fields=json.loads(row[0])
            if not same_company(fields.get(role,""),profile):
                raise HTTPException(400,"Seçilen tarafın şirket unvanı ve adresi kayıtlı profilinizle birebir eşleşmeli.")
            changed=conn.execute("""INSERT INTO logistics_cmr_visual_marks(draft_id,order_id,revision,role,image)
                VALUES (%s,%s,%s,%s,%s) ON CONFLICT(draft_id,order_id,revision) DO NOTHING RETURNING draft_id""",
                (draft_id,order_id,revision,role,profile["image"])).fetchone()
            if not changed: raise HTTPException(409,"Bu belge sürümüne görsel zaten eklenmiş.")
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(actor["username"],"cmr.visual_mark."+role,draft_id))
        return RedirectResponse(ROOT+"?"+urlencode({"order_id":order_id,"draft_id":draft_id,"print_view":1}),303)
