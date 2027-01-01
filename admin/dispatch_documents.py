"""Private shipment-document drafts. Does not issue GIB e-Irsaliye or e-CMR."""
import re
import secrets
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from xml.sax.saxutils import escape as xml_escape
from fastapi import Form, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from pathlib import Path
from brand_logo import BrandMark

ROOT = "/admin/logistics/dispatch-documents"
COMPANY = "TOPRAK GRUP GLOBAL GIDA İNŞAAT İTHALAT İHRACAT TİCARET VE SANAYİ LTD. ŞTİ."
ADDRESS = "KIŞLA MAH. TURGUT ÖZAL BLV. A BLOK NO:21 İÇ KAPI NO:16 ERCİŞ / VAN"
KINDS = {"DOMESTIC":"Sevk irsaliyesi TASLAĞI", "CMR":"CMR taşıma senedi TASLAĞI"}
FONT = "DispatchDejaVu"
pdfmetrics.registerFont(TTFont(FONT,str(Path(__file__).parent/"static"/"cmr-font.ttf")))

def check_text(value, limit=300):
    value = value.strip()
    if len(value) > limit or any(ord(ch) < 32 and ch not in "\n\t" for ch in value):
        raise HTTPException(400,"Geçersiz metin")
    return value

def pdf_document(row, extra=None):
    extra=extra or {}
    def v(key): return extra.get(key, '')
    (doc_id,kind,created,recipient,recipient_address,origin,destination,product,
     quantity,unit,weight,packages,vehicle,trailer,driver,carrier,notes,order_id) = row
    buf=BytesIO()
    doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=34,rightMargin=34,topMargin=32,bottomMargin=46)
    dark=colors.HexColor("#17304A")
    styles={
        "title":ParagraphStyle("dtitle",fontName=FONT,fontSize=14,leading=19,textColor=dark),
        "body":ParagraphStyle("dbody",fontName=FONT,fontSize=9,leading=15),
        "small":ParagraphStyle("dsmall",fontName=FONT,fontSize=8,leading=12,textColor=colors.HexColor("#555555")),
    }
    def p(value,sty="body"):
        return Paragraph(xml_escape(str(value or "—")).replace("\n","<br/>"),styles[sty])
    story=[Table([[BrandMark(52),[p("TOPRAK GRUP GLOBAL","title"),p(COMPANY,"small"),p(ADDRESS,"small"),p("Gönderici VKN / Tax ID: "+(v("sender_vkn") or "—")+" · Vergi dairesi: "+(v("sender_tax_office") or "—"),"small")]]],colWidths=[66,459]),Spacer(1,16),
           p(KINDS[kind],"title"),p("Belge referansı: "+doc_id+" | Oluşturulma: "+str(created)[:19]),Spacer(1,10)]
    fields=[("Gönderici / Sender",COMPANY),("Alıcı / Consignee",recipient),
            ("Alıcı adresi / Address",recipient_address),
            ("Alıcı VKN / Tax ID",v("recipient_vkn")),
            ("Alıcı vergi dairesi / Tax office",v("recipient_tax_office")),
            ("Fiilî sevk tarihi ve saati / Dispatch time",(v("dispatch_date")+" "+v("dispatch_time")).strip()),("Yükleme yeri / Place of loading",origin),
            ("Teslim yeri / Place of delivery",destination),("Ürün / Goods",product),
            ("Miktar / Quantity",quantity+" "+unit),("Brüt ağırlık (kg) / Gross weight",weight),
            ("Ambalaj / Packages",packages),("Çekici plakası / Vehicle",vehicle),
            ("Dorse plakası / Trailer",trailer),("Sürücü / Driver",driver),
            ("Taşıyıcı / Carrier",carrier),("İlgili sipariş / Order",order_id),
            ("Fatura referansı / Invoice reference",v("invoice_ref")),
            ("Notlar / Remarks",notes)]
    rows=[[p(a),p(b)] for a,b in fields]
    table=Table(rows,colWidths=[175,350],hAlign="LEFT")
    table.setStyle(TableStyle([("GRID",(0,0),(-1,-1),0.45,colors.HexColor("#B9C5D0")),
        ("VALIGN",(0,0),(-1,-1),"TOP"),("BACKGROUND",(0,0),(0,-1),colors.HexColor("#EDF2F6")),
        ("TOPPADDING",(0,0),(-1,-1),7),("BOTTOMPADDING",(0,0),(-1,-1),7)]))
    story.extend([table,Spacer(1,10),
      p("Gönderici imzası ve kaşesi / Sender signature and stamp: ____________________"),Spacer(1,7),
      p("Teslim alan imzası / Consignee signature: ____________________")])
    # Repeat the mandatory draft notice in a reserved footer on every sheet.
    # Keeping it out of the Platypus story prevents an orphaned second page.
    def draft_footer(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(colors.HexColor("#B9C5D0"))
        canvas.setLineWidth(.45)
        canvas.line(34, 31, A4[0]-34, 31)
        canvas.setFont(FONT, 6.7)
        canvas.setFillColor(colors.HexColor("#555555"))
        canvas.drawString(34, 19, "TASLAKTIR. GİB e-İrsaliye, e-CMR veya imzalı taşıma belgesi değildir.")
        canvas.drawRightString(A4[0]-34, 19, str(document.page))
        canvas.restoreState()
    doc.build(story,onFirstPage=draft_footer,onLaterPages=draft_footer)
    return buf.getvalue()

def install(app, db, csrf, verify_csrf, require_user, templates):
    @app.on_event("startup")
    def init_dispatch_documents():
        with db() as conn:
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_dispatch_documents (
                id TEXT PRIMARY KEY, kind TEXT NOT NULL, recipient TEXT NOT NULL,
                recipient_address TEXT NOT NULL, origin TEXT NOT NULL, destination TEXT NOT NULL,
                product TEXT NOT NULL, quantity TEXT NOT NULL, unit TEXT NOT NULL,
                gross_weight TEXT NOT NULL, packages TEXT NOT NULL, vehicle TEXT NOT NULL,
                trailer TEXT NOT NULL, driver TEXT NOT NULL, carrier TEXT NOT NULL,
                notes TEXT NOT NULL, order_id TEXT NOT NULL DEFAULT '',
                created_by TEXT NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
            conn.execute("CREATE INDEX IF NOT EXISTS logistics_dispatch_document_created ON logistics_dispatch_documents(created_at)")
            conn.execute("""CREATE TABLE IF NOT EXISTS logistics_dispatch_document_details (
                document_id TEXT PRIMARY KEY REFERENCES logistics_dispatch_documents(id),
                sender_vkn TEXT NOT NULL DEFAULT '', sender_tax_office TEXT NOT NULL DEFAULT '',
                recipient_vkn TEXT NOT NULL DEFAULT '', recipient_tax_office TEXT NOT NULL DEFAULT '',
                dispatch_date TEXT NOT NULL DEFAULT '', dispatch_time TEXT NOT NULL DEFAULT '',
                invoice_ref TEXT NOT NULL DEFAULT ''
            )""")

    @app.get(ROOT)
    def index(request: Request):
        require_user(request)
        with db() as conn:
            rows=conn.execute("SELECT id,kind,recipient,origin,destination,product,created_at FROM logistics_dispatch_documents ORDER BY created_at DESC,id DESC LIMIT 100").fetchall()
            company=dict(conn.execute("SELECT key,value FROM settings WHERE key IN (\'company_name\',\'address\')").fetchall())
        return templates.TemplateResponse(request,"dispatch_documents.html",
            {"section":"dispatch_documents","csrf":csrf(request),"rows":rows,"kinds":KINDS,"company":company},
            headers={"Cache-Control":"no-store"})

    @app.post(ROOT)
    def create(request: Request,csrf_token: str=Form(...),kind: str=Form(...),
               recipient: str=Form(...,max_length=200),recipient_address: str=Form("",max_length=400),
               origin: str=Form(...,max_length=200),destination: str=Form(...,max_length=200),
               product: str=Form(...,max_length=200),quantity: str=Form(...,max_length=30),
               unit: str=Form("TON"),gross_weight: str=Form("",max_length=30),
               packages: str=Form("",max_length=120),vehicle: str=Form("",max_length=40),
               trailer: str=Form("",max_length=40),driver: str=Form("",max_length=120),
               carrier: str=Form("",max_length=200),notes: str=Form("",max_length=800),
               order_id: str=Form("",max_length=100),
               sender_vkn: str=Form("",max_length=11),sender_tax_office: str=Form("",max_length=100),
               recipient_vkn: str=Form("",max_length=11),recipient_tax_office: str=Form("",max_length=100),
               dispatch_date: str=Form("",max_length=10),dispatch_time: str=Form("",max_length=5),
               invoice_ref: str=Form("",max_length=80)):
        actor=require_user(request)
        verify_csrf(request,csrf_token)
        for number in (sender_vkn,recipient_vkn):
            if number and not re.fullmatch(r"[0-9]{10,11}",number):
                raise HTTPException(400,"Vergi numarası yalnızca 10 veya 11 rakam içermeli")
        if dispatch_date or dispatch_time:
            try:
                datetime.strptime(dispatch_date+" "+dispatch_time,"%Y-%m-%d %H:%M")
            except ValueError:
                raise HTTPException(400,"Sevk tarihi ve saati birlikte geçerli girilmeli")
        if kind=="DOMESTIC" and not (dispatch_date and dispatch_time):
            raise HTTPException(400,"Yurt içi irsaliye taslağında sevk tarihi ve saati gereklidir")
        extra=[check_text(x) for x in (sender_vkn,sender_tax_office,recipient_vkn,
                    recipient_tax_office,dispatch_date,dispatch_time,invoice_ref)]
        if kind not in KINDS or unit not in ("TON","KG","ADET","PALET","KOLİ"):
            raise HTTPException(400,"Geçersiz belge türü veya birim")
        try:
            for n in (quantity,gross_weight):
                if n and (not re.fullmatch(r"[0-9]{1,10}(?:[.,][0-9]{1,3})?",n) or Decimal(n.replace(",","."))<=0):
                    raise ValueError()
        except (InvalidOperation,ValueError):
            raise HTTPException(400,"Miktar ve ağırlık pozitif sayı olmalı")
        if not quantity:
            raise HTTPException(400,"Miktar gerekli")
        values=[check_text(v) for v in (recipient,recipient_address,origin,destination,product,quantity,
                                      gross_weight,packages,vehicle,trailer,driver,carrier,notes,order_id)]
        if any(not values[i] for i in (0,2,3,4)):
            raise HTTPException(400,"Alıcı, yükleme, varış ve ürün gerekli")
        doc_id=("TGG-IRS-" if kind=="DOMESTIC" else "TGG-CMR-")+date.today().strftime("%Y")+"-"+secrets.token_hex(6).upper()
        with db() as conn:
            conn.execute("""INSERT INTO logistics_dispatch_documents
                (id,kind,recipient,recipient_address,origin,destination,product,quantity,unit,gross_weight,
                packages,vehicle,trailer,driver,carrier,notes,order_id,created_by)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (doc_id,kind,*values[:6],unit,*values[6:],actor["username"]))
            conn.execute("""INSERT INTO logistics_dispatch_document_details
                (document_id,sender_vkn,sender_tax_office,recipient_vkn,recipient_tax_office,
                 dispatch_date,dispatch_time,invoice_ref)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",(doc_id,*extra))
            conn.execute("INSERT INTO audit_log(actor,action,target) VALUES (%s,%s,%s)",
                         (actor["username"],"logistics.dispatch_document.create",doc_id))
        return RedirectResponse(ROOT,303)

    @app.get(ROOT+"/{doc_id}/pdf")
    def download(request: Request,doc_id: str):
        require_user(request)
        with db() as conn:
            row=conn.execute("""SELECT id,kind,created_at,recipient,recipient_address,origin,destination,
                product,quantity,unit,gross_weight,packages,vehicle,trailer,driver,carrier,notes,order_id
                FROM logistics_dispatch_documents WHERE id=%s""",(doc_id,)).fetchone()
        if not row: raise HTTPException(404)
        with db() as conn:
            details=conn.execute("""SELECT sender_vkn,sender_tax_office,recipient_vkn,
                recipient_tax_office,dispatch_date,dispatch_time,invoice_ref
                FROM logistics_dispatch_document_details WHERE document_id=%s""",(doc_id,)).fetchone()
        keys=("sender_vkn","sender_tax_office","recipient_vkn","recipient_tax_office",
              "dispatch_date","dispatch_time","invoice_ref")
        pdf=pdf_document(row,dict(zip(keys,details)) if details else {})
        return Response(content=pdf,media_type="application/pdf",headers={
            "Cache-Control":"no-store",
            "Content-Disposition":'attachment; filename="'+doc_id+'.pdf"'})
