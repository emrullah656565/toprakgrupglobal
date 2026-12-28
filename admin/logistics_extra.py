"""Private logistics reporting, printable CMR drafts and transactional mail diagnostics."""
import asyncio
import csv
import logging
import os
import io
import json
import re
import secrets
import time
from datetime import date, datetime, timedelta, timezone
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from fastapi import Form, HTTPException, Query, Request
from fastapi.responses import RedirectResponse, Response
import delivery
from cmr_pdf import supported as pdf_supported, make_pdf
import cmr_profile
import cmr_sender
from cmr_mark_display import print_stamp, fit_print_mark
from logistics_ops import money, STATES

REPORT="/admin/logistics/reports"
CMR="/admin/logistics/cmr"
MAIL="/admin/logistics/mail"
TZ=ZoneInfo("Europe/Istanbul")
from cmr_layout import FIELDS, BOXES, ROWS, PLATE_LABEL, TITLE, NOTICE_MARK, NOTICE_UNSIGNED, CONVENTION

def day(v):
    if isinstance(v,str):
        v=datetime.fromisoformat(v.replace("Z","+00:00"))
    if v.tzinfo is None:
        v=v.replace(tzinfo=timezone.utc)
    return v.astimezone(TZ).date()

def map_search(place):
    return "https://www.google.com/maps/search/?"+urlencode({"api":"1","query":place})

def map_route(origin,destination):
    return "https://www.google.com/maps/dir/?"+urlencode({"api":"1","origin":origin,"destination":destination,"travelmode":"driving"})

def safe_csv(value):
    s=str(value if value is not None else "")
    return "'"+s if s.lstrip().startswith(("=","+","-","@")) else s

def install(app,db,csrf,verify_csrf,require_user,templates):
    @app.on_event("startup")
    def init_extra():
        with db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_cmr_drafts(
                id TEXT PRIMARY KEY, order_id TEXT NOT NULL REFERENCES b2b_orders(order_id),
                fields TEXT NOT NULL, revision TEXT NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
            conn.execute("CREATE INDEX IF NOT EXISTS logistics_cmr_order ON logistics_cmr_drafts(order_id)")
            # Standalone drafts do not create fake orders or alter existing foreign keys.
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_cmr_standalone(
                id TEXT PRIMARY KEY, fields TEXT NOT NULL, revision TEXT NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW())""")
            cmr_profile.init(conn)
            cmr_sender.init(conn)
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_mail_tests(
                id TEXT PRIMARY KEY, result TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())""")

    cmr_profile.install(app,db,csrf,verify_csrf,require_user,templates)
    cmr_sender.install(app,db,csrf,verify_csrf,require_user,templates)

    def deploy_probe():
        # One authorized test, only on the existing production service. The DB
        # claim precedes sending, so restarts and multi-worker launches cannot
        # repeat it. No customer information or order is created.
        if os.getenv("RENDER_SERVICE_ID")!="srv-daksk061egvs73boj790" or not delivery.configured():
            return
        mid="logistics-deploy-check-20261224"
        with db() as conn:
            claimed=conn.execute("INSERT INTO logistics_mail_tests(id,result) VALUES (%s,%s) ON CONFLICT(id) DO NOTHING RETURNING id",(mid,"pending")).fetchone()
        if not claimed:
            return
        try:
            delivery.send(mid,delivery.MAILBOX,"Toprak Grup Global · Lojistik bildirim testi",
                          "Bu, lojistik sisteminin kurulum doğrulama e-postasıdır. Gerçek sipariş, müşteri verisi veya ödeme içermez.\nTest: "+mid)
            result="accepted"
        except Exception:
            result="failed"
        with db() as conn:
            conn.execute("UPDATE logistics_mail_tests SET result=%s WHERE id=%s",(result,mid))
        logging.warning("Logistics deployment email test: %s",result)

    @app.on_event("startup")
    async def start_probe():
        if os.getenv("RENDER_SERVICE_ID")=="srv-daksk061egvs73boj790":
            app.state.logistics_probe=asyncio.create_task(asyncio.to_thread(deploy_probe))

    def auth(request):
        try:
            return require_user(request)
        except HTTPException as exc:
            if exc.status_code==401:
                return None
            raise

    def render(request,template,section,**kwargs):
        return templates.TemplateResponse(request,template,dict(section=section,csrf=csrf(request),**kwargs),headers={"Cache-Control":"no-store"})

    def shipment(conn,oid):
        row=conn.execute("""SELECT o.order_id,r.company,l.origin,l.destination,l.cargo,l.weight,l.packages,l.mode
            FROM b2b_orders o JOIN logistics_requests l ON l.token_hash=o.token_hash
            JOIN b2b_rfq r ON r.token_hash=o.token_hash WHERE o.order_id=%s""",(oid,)).fetchone()
        if not row:
            raise HTTPException(404)
        return row

    def cmr_ref(draft_id):
        return "CMR-"+draft_id[:12].upper()

    @app.get(CMR)
    def cmr(request:Request,order_id:str=Query("",max_length=64),draft_id:str=Query("",max_length=32),
            print_view:int=Query(0,ge=0,le=1),new:int=Query(0,ge=0,le=1),pdf:int=Query(0,ge=0,le=1),original_mark:int=Query(0,ge=0,le=1),
            p:int=Query(1,ge=1,le=100000)):
        if not auth(request):
            return RedirectResponse("/admin/login",303)
        if draft_id and not re.fullmatch("[a-f0-9]{32}",draft_id):
            raise HTTPException(404)
        with db() as conn:
            # The default menu is the combined archive: independent + order-linked drafts.
            if not (order_id or draft_id or new or print_view or pdf):
                records=conn.execute("""SELECT id,order_id,fields,updated_at FROM (
                    SELECT id,order_id,fields,updated_at FROM logistics_cmr_drafts
                    UNION ALL SELECT id,'' AS order_id,fields,updated_at FROM logistics_cmr_standalone
                    ) AS all_drafts ORDER BY updated_at DESC,id LIMIT 31 OFFSET %s""",((p-1)*30,)).fetchall()
                drafts=[(d[0],d[1],json.loads(d[2]),d[3],cmr_ref(d[0])) for d in records[:30]]
                return render(request,"logistics_cmr.html","logistics_cmr",listing=True,drafts=drafts,p=p,more=len(records)>30)
            profile=cmr_profile.get_profile(conn)
            mode=""
            values={}
            revision=""
            if order_id:
                row=shipment(conn,order_id)
                mode=row[7]
                values={"collection":row[2],"destination":row[3],"cargo":row[4],"weight":row[5],"packages":row[6]}
            if draft_id:
                if order_id:
                    draft=conn.execute("SELECT fields,revision FROM logistics_cmr_drafts WHERE order_id=%s AND id=%s",(order_id,draft_id)).fetchone()
                else:
                    draft=conn.execute("SELECT fields,revision FROM logistics_cmr_standalone WHERE id=%s",(draft_id,)).fetchone()
                if not draft: raise HTTPException(404)
                values=json.loads(draft[0])
                revision=draft[1]
            elif print_view or pdf:
                raise HTTPException(400)
            elif profile["role"] in cmr_profile.ROLES:
                values[profile["role"]]=cmr_profile.company_text(profile)
            mark=cmr_profile.current_mark(conn,draft_id,order_id,revision)
            sender_profile=cmr_sender.get_profile(conn)
            if not (draft_id or order_id or print_view or pdf) and sender_profile["revision"] and not values.get("sender"):
                values["sender"]=cmr_profile.company_text(sender_profile)
            sender_marks=cmr_sender.current(conn,draft_id,order_id,revision)
        if mark and (print_view or pdf) and not original_mark:
            mark=(mark[0],print_stamp(mark[1]))
        if sender_marks and (print_view or pdf) and not original_mark:
            sender_marks=tuple(fit_print_mark(x) for x in sender_marks)
        ref=cmr_ref(draft_id) if draft_id else ""
        can_pdf=bool(draft_id) and pdf_supported([*values.values(),ref,order_id])
        if pdf:
            if not can_pdf:
                raise HTTPException(400,"Bazı karakterler doğrudan PDF için desteklenmiyor. Yazdırılabilir taslağı açıp PDF olarak kaydedin.")
            return Response(make_pdf(FIELDS,values,ref,order_id,mark=mark,sender_marks=sender_marks),media_type="application/pdf",
                            headers={"Content-Disposition":'attachment; filename="'+ref+'.pdf"',"Cache-Control":"no-store"})
        query=urlencode({"order_id":order_id,"draft_id":draft_id,**({"original_mark":1} if original_mark else {})})
        return render(request,"logistics_cmr.html","logistics_cmr",listing=False,oid=order_id,fields=FIELDS,values=values,boxes=BOXES,rows=ROWS,plate_label=PLATE_LABEL,cmr_title=TITLE,cmr_notice=NOTICE_MARK if mark or sender_marks else NOTICE_UNSIGNED,cmr_convention=CONVENTION,
                      revision=revision,draft_id=draft_id,print_view=print_view,mode=mode,ref=ref,query=query,can_pdf=can_pdf,original_mark=original_mark,mark_toggle_query=urlencode({"order_id":order_id,"draft_id":draft_id,"print_view":1,"original_mark":0 if original_mark else 1}),profile=profile,company_text=cmr_profile.company_text(profile),roles=cmr_profile.ROLES,matching_roles=[k for k in cmr_profile.ROLES if cmr_profile.same_company(values.get(k,""),profile)],mark=mark[0] if mark else None,mark_uri=cmr_profile.uri(mark[1]) if mark else "",
                      sender_profile=sender_profile,sender_text=cmr_profile.company_text(sender_profile),
                      sender_matches=cmr_profile.same_company(values.get("sender",""),sender_profile),
                      sender_marks=[cmr_profile.uri(x) for x in sender_marks] if sender_marks else [])

    @app.post(CMR)
    async def save_cmr(request:Request,csrf_token:str=Form(...),order_id:str=Form("",max_length=64),draft_id:str=Form("",max_length=32),revision:str=Form("",max_length=32)):
        actor=require_user(request); verify_csrf(request,csrf_token)
        if draft_id and not re.fullmatch("[a-f0-9]{32}",draft_id):
            raise HTTPException(404)
        form=await request.form()
        fields={}
        for key,_ in FIELDS:
            v=form.get(key,"")
            if not isinstance(v,str) or len(v)>500 or any(ord(c)<32 and c not in "\r\n\t" for c in v): raise HTTPException(400)
            fields[key]=v.strip()
        if not fields["sender"] or not fields["consignee"] or not fields["carrier"]:
            raise HTTPException(400,"Gönderici, alıcı ve taşıyıcı bilgileri gerekli.")
        with db() as conn:
            new=secrets.token_hex(16)
            data=json.dumps(fields,ensure_ascii=False)
            if order_id:
                shipment(conn,order_id)
                conn.execute("UPDATE b2b_orders SET status=status WHERE order_id=%s",(order_id,))
                if draft_id:
                    changed=conn.execute("""UPDATE logistics_cmr_drafts SET fields=%s,revision=%s,updated_at=NOW()
                        WHERE id=%s AND order_id=%s AND revision=%s RETURNING id""",(data,new,draft_id,order_id,revision)).fetchone()
                else:
                    draft_id=secrets.token_hex(16)
                    changed=conn.execute("INSERT INTO logistics_cmr_drafts(id,order_id,fields,revision) VALUES (%s,%s,%s,%s) RETURNING id",(draft_id,order_id,data,new)).fetchone()
            elif draft_id:
                changed=conn.execute("""UPDATE logistics_cmr_standalone SET fields=%s,revision=%s,updated_at=NOW()
                    WHERE id=%s AND revision=%s RETURNING id""",(data,new,draft_id,revision)).fetchone()
            else:
                draft_id=secrets.token_hex(16)
                changed=conn.execute("INSERT INTO logistics_cmr_standalone(id,fields,revision) VALUES (%s,%s,%s) RETURNING id",(draft_id,data,new)).fetchone()
            if not changed: raise HTTPException(409,"Taslak değişmiş; sayfayı yeniden açın.")
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(actor["username"],"logistics.cmr.draft",draft_id))
        return RedirectResponse(CMR+"?"+urlencode({"order_id":order_id,"draft_id":draft_id}),303)

    @app.get(REPORT)
    def report(request:Request,start:str=Query("",max_length=10),end:str=Query("",max_length=10),export:str=Query("",max_length=3)):
        if not auth(request): return RedirectResponse("/admin/login",303)
        today=datetime.now(TZ).date()
        try:
            lo=date.fromisoformat(start) if start else today.replace(day=1)
            hi=date.fromisoformat(end) if end else today
            if hi<lo or (hi-lo).days>366: raise ValueError()
        except ValueError: raise HTTPException(400,"En fazla 367 günlük geçerli bir dönem seçin.")
        # Cohort is the first order event, not date of revenue recognition.
        lower=datetime.combine(lo,datetime.min.time(),TZ).astimezone(timezone.utc)
        upper=datetime.combine(hi+timedelta(days=1),datetime.min.time(),TZ).astimezone(timezone.utc)
        def sqltime(v): return v.strftime("%Y-%m-%d %H:%M:%S")
        with db() as conn:
            rows=conn.execute("""SELECT o.order_id,o.status,l.origin,l.destination,o.eta,
                (SELECT MIN(e.created_at) FROM b2b_events e WHERE e.order_id=o.order_id AND e.status='delivered'),
                f.currency,f.stage,f.revenue,f.freight+f.fuel+f.tolls+f.insurance+f.other,
                (SELECT MIN(e.created_at) FROM b2b_events e WHERE e.order_id=o.order_id)
                FROM b2b_orders o JOIN logistics_requests l ON l.token_hash=o.token_hash
                LEFT JOIN logistics_finance f ON f.order_id=o.order_id
                WHERE EXISTS(SELECT 1 FROM b2b_events e WHERE e.order_id=o.order_id AND e.id=(SELECT MIN(t.id) FROM b2b_events t WHERE t.order_id=o.order_id) AND e.created_at >= %s AND e.created_at < %s)
                ORDER BY o.order_id LIMIT 10001""",(sqltime(lower),sqltime(upper)) if hasattr(conn,"conn") else (lower,upper)).fetchall()
        if len(rows)>10000: raise HTTPException(400,"Lütfen daha kısa dönem seçin.")
        counts={s:0 for s in STATES}; totals={}; ontime=late=overdue=missing=0
        for r in rows:
            counts[r[1]]+=1
            if r[1]=="cancelled": continue
            if r[4]:
                try: eta=date.fromisoformat(r[4])
                except ValueError: eta=None
            else: eta=None
            if eta and r[1]=="delivered" and r[5]:
                if day(r[5])<=eta: ontime+=1
                else: late+=1
            elif eta and r[1]!="delivered" and eta<today: overdue+=1
            elif r[1]=="delivered": missing+=1
            if r[6]:
                key=(r[6],r[7]); a=totals.setdefault(key,[0,0,0]); a[0]+=1; a[1]+=int(r[8]); a[2]+=int(r[9])
        if export=="csv":
            buf=io.StringIO(); writer=csv.writer(buf,delimiter=";")
            writer.writerow(["Sipariş","Durum","Çıkış","Varış","Tahmini teslim","Gerçek teslim","Para birimi","Maliyet türü","Gelir","Gider","Fark"])
            for r in rows:
                writer.writerow([safe_csv(v) for v in [r[0],STATES[r[1]],r[2],r[3],r[4],day(r[5]) if r[5] else "",r[6],r[7],money(r[8]) if r[6] else "",money(r[9]) if r[6] else "",money(r[8]-r[9]) if r[6] else ""]])
            return Response("\ufeff"+buf.getvalue(),media_type="text/csv",headers={"Content-Disposition":"attachment; filename=logistics-report.csv","Cache-Control":"no-store"})
        return render(request,"logistics_reports.html","logistics_reports",rows=rows[:100],total=len(rows),counts=counts,states=STATES,totals=sorted(totals.items()),money=money,day=day,ontime=ontime,late=late,overdue=overdue,missing=missing,start=lo.isoformat(),end=hi.isoformat())

    @app.get(MAIL)
    def mail(request:Request):
        if not auth(request): return RedirectResponse("/admin/login",303)
        with db() as conn:
            tests=conn.execute("SELECT id,result,created_at FROM logistics_mail_tests ORDER BY created_at DESC,id DESC LIMIT 20").fetchall()
            # Sent action links remain in the outbox until use/expiry; they are not pending mail.
            now=int(time.time())
            queue=conn.execute("""SELECT
                COALESCE(SUM(CASE WHEN NOT (kind IN ('verify','reset') AND due=expires)
                    AND attempts<6 AND due<expires THEN 1 ELSE 0 END),0),
                COALESCE(SUM(CASE WHEN NOT (kind IN ('verify','reset') AND due=expires)
                    AND (attempts>=6 OR due>=expires) THEN 1 ELSE 0 END),0),
                COALESCE(SUM(CASE WHEN kind IN ('verify','reset') AND due=expires THEN 1 ELSE 0 END),0)
                FROM b2b_mail WHERE expires>%s""",(now,)).fetchone()
        provider="Brevo" if delivery.brevo_configured() else "Gmail" if delivery.configured() else "Yapılandırılmamış"
        return render(request,"logistics_mail.html","logistics_mail",tests=tests,queue=queue,provider=provider,configured=delivery.configured(),mailbox=delivery.MAILBOX)

    @app.post(MAIL)
    def test_mail(request:Request,csrf_token:str=Form(...)):
        actor=require_user(request); verify_csrf(request,csrf_token)
        if not delivery.configured(): raise HTTPException(409,"E-posta sağlayıcısı yapılandırılmamış.")
        delivery.limit(db,request,"logistics-mail-test",2,600)
        mid=secrets.token_hex(20)
        try:
            delivery.send(mid,delivery.MAILBOX,"Toprak Grup Global · Lojistik bildirim testi",
                          "Bu, yönetim panelinden başlatılan bir test e-postasıdır. Gerçek sevkiyat veya ödeme işlemi değildir.\nTest: "+mid)
            result="accepted"
        except Exception:
            result="failed"
        with db() as conn:
            conn.execute("INSERT INTO logistics_mail_tests(id,result) VALUES (%s,%s)",(mid,result))
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",(actor["username"],"logistics.mail."+result,mid))
        return RedirectResponse(MAIL,303)
