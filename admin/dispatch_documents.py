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
KINDS = {"DOMESTIC":"Sevk İrsaliyesi", "CMR":"CMR Taşıma Senedi"}
FONT = "DispatchDejaVu"
pdfmetrics.registerFont(TTFont(FONT,str(Path(__file__).parent/"static"/"cmr-font.ttf")))

def check_text(value, limit=300):
    value = value.strip()
    if len(value) > limit or any(ord(ch) < 32 and ch not in "\n\t" for ch in value):
        raise HTTPException(400,"Geçersiz metin")
    return value

def pdf_document(row, extra=None):
    """Professional A4 cargo document with party cards, goods table and signature boxes."""
    extra=extra or {}
    def v(key):
        return str(extra.get(key) or "")
    (doc_id,kind,created,recipient,recipient_address,origin,destination,product,
     quantity,unit,weight,packages,vehicle,trailer,driver,carrier,notes,order_id) = row
    if kind not in KINDS:
        raise ValueError("Unknown document kind")
    buf=BytesIO()
    navy=colors.HexColor("#102B45")
    ink=colors.HexColor("#172B3D")
    muted=colors.HexColor("#587087")
    gold=colors.HexColor("#C6A15A")
    line=colors.HexColor("#C9D4DD")
    pale=colors.HexColor("#F1F5F8")
    W=A4[0]-68
    doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=34,rightMargin=34,
                          topMargin=28,bottomMargin=39,
                          title=KINDS[kind]+" - "+doc_id,author="Toprak Grup Global")
    styles={
        "brand":ParagraphStyle("brand",fontName=FONT,fontSize=14.5,leading=19,textColor=navy),
        "sub":ParagraphStyle("sub",fontName=FONT,fontSize=6.8,leading=10,textColor=muted),
        "label":ParagraphStyle("label",fontName=FONT,fontSize=7.0,leading=10,textColor=muted),
        "body":ParagraphStyle("body",fontName=FONT,fontSize=8,leading=11.3,textColor=ink,splitLongWords=True),
        "strong":ParagraphStyle("strong",fontName=FONT,fontSize=8.5,leading=12,textColor=navy,splitLongWords=True),
        "section":ParagraphStyle("section",fontName=FONT,fontSize=8,leading=11,textColor=navy),
        "headline":ParagraphStyle("headline",fontName=FONT,fontSize=12,leading=17,textColor=navy),
    }
    def p(value,style="body"):
        return Paragraph(xml_escape(str(value if value not in (None,"") else "—")).replace("\n","<br/>"),styles[style])
    def box(title,entries,width):
        content=[p(title,"section"),Spacer(1,6)]
        for name,value in entries:
            content.append(p(name,"label"))
            content.append(p(value))
            content.append(Spacer(1,3))
        t=Table([[content]],colWidths=[width],hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BOX",(0,0),(-1,-1),.65,line),("BACKGROUND",(0,0),(-1,-1),colors.white),
            ("LEFTPADDING",(0,0),(-1,-1),10),("RIGHTPADDING",(0,0),(-1,-1),10),
            ("TOPPADDING",(0,0),(-1,-1),9),("BOTTOMPADDING",(0,0),(-1,-1),7)
        ]))
        return t
    # The layout is based on the company's approved navy / gold visual identity.
    header=Table([[BrandMark(51),[
        p("TOPRAK GRUP GLOBAL","brand"),
        p(COMPANY,"sub"),p(ADDRESS,"sub")
    ],[
        p(KINDS[kind],"headline"),
        p("BELGE NO / REFERENCE","label"),p(doc_id,"strong"),
        p("Oluşturulma: "+str(created)[:19],"sub")
    ]]],colWidths=[58,259,W-317],hAlign="LEFT")
    header.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("LEFTPADDING",(0,0),(-1,-1),3),
        ("RIGHTPADDING",(0,0),(-1,-1),3),
        ("BOTTOMPADDING",(0,0),(-1,-1),10),
    ]))
    story=[header]
    accent=Table([[""]],colWidths=[W],rowHeights=[3])
    accent.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),gold)]))
    story.extend([accent,Spacer(1,12)])
    half=(W-10)/2
    parties=Table([[
        box("GÖNDERİCİ / SENDER",[
            ("Ticari unvan",COMPANY),("Adres",ADDRESS),
            ("VKN / Vergi dairesi",(v("sender_vkn") or "—")+" / "+(v("sender_tax_office") or "—"))
        ],half),
        box("ALICI / CONSIGNEE",[
            ("Firma",recipient),("Adres",recipient_address),
            ("VKN / Vergi dairesi",(v("recipient_vkn") or "—")+" / "+(v("recipient_tax_office") or "—"))
        ],half)
    ]],colWidths=[half+5,half+5])
    parties.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(0,0),10),
        ("RIGHTPADDING",(1,0),(1,0),0),
        ("TOPPADDING",(0,0),(-1,-1),0),
        ("BOTTOMPADDING",(0,0),(-1,-1),0),
    ]))
    story.extend([parties,Spacer(1,11)])
    locations=Table([[
        box("YÜKLEME / LOADING",[
            ("Yükleme yeri",origin),
            ("Fiilî sevk", (v("dispatch_date")+" "+v("dispatch_time")).strip() or "—")
        ],half),
        box("TESLİMAT / DELIVERY",[
            ("Teslim yeri",destination),
            ("İlgili sipariş",order_id)
        ],half)
    ]],colWidths=[half+5,half+5])
    locations.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(0,0),10),
        ("RIGHTPADDING",(1,0),(1,0),0),
        ("TOPPADDING",(0,0),(-1,-1),0),
        ("BOTTOMPADDING",(0,0),(-1,-1),0),
    ]))
    story.extend([locations,Spacer(1,12),p("ÜRÜN / YÜK BİLGİLERİ","section"),Spacer(1,5)])
    widths=[35,170,70,62,53,W-390]
    headings=["Sıra","Ürün / Malzeme","Ambalaj","Miktar","Birim","Brüt kg"]
    goods=Table([[p(h,"label") for h in headings],
                 [p("1"),p(product),p(packages),p(quantity),p(unit),p(weight)]],
                colWidths=widths,repeatRows=1,hAlign="LEFT")
    goods.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,0),pale),("GRID",(0,0),(-1,-1),.55,line),
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("TOPPADDING",(0,0),(-1,-1),8),("BOTTOMPADDING",(0,0),(-1,-1),8),
        ("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6)
    ]))
    story.extend([goods,Spacer(1,12)])
    transport=Table([[
        box("TAŞIYICI / TRANSPORT",[
            ("Taşıyıcı firma",carrier),("Sürücü",driver)
        ],half),
        box("ARAÇ / REFERANSLAR",[
            ("Çekici / Dorse",(vehicle or "—")+" / "+(trailer or "—")),
            ("Fatura / Ticari belge",v("invoice_ref"))
        ],half)
    ]],colWidths=[half+5,half+5])
    transport.setStyle(TableStyle([
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),0),
        ("RIGHTPADDING",(0,0),(0,0),10),
        ("RIGHTPADDING",(1,0),(1,0),0),
        ("TOPPADDING",(0,0),(-1,-1),0),
        ("BOTTOMPADDING",(0,0),(-1,-1),0)
    ]))
    story.extend([transport,Spacer(1,8)])
    if notes:
        story.extend([p("AÇIKLAMALAR / REMARKS","section"),p(notes),Spacer(1,6)])
    sign_width=W/3
    signature_data=[
        ("SEVK EDEN","İmza / Kaşe"),
        ("TAŞIYICI","İmza"),
        ("TESLİM ALAN","İmza / Kaşe"),
    ]
    signatures=Table([[[
        p(heading,"section"),p(subtitle,"label"),Spacer(1,38)
    ] for heading,subtitle in signature_data]],colWidths=[sign_width]*3,hAlign="LEFT")
    signatures.setStyle(TableStyle([
        ("BOX",(0,0),(-1,-1),.6,line),("INNERGRID",(0,0),(-1,-1),.6,line),
        ("VALIGN",(0,0),(-1,-1),"TOP"),
        ("LEFTPADDING",(0,0),(-1,-1),10),("TOPPADDING",(0,0),(-1,-1),9),
        ("BOTTOMPADDING",(0,0),(-1,-1),6)
    ]))
    story.extend([Spacer(1,8),signatures])
    def footer(canvas,document):
        canvas.saveState()
        canvas.setStrokeColor(line)
        canvas.line(34,28,A4[0]-34,28)
        canvas.setFont(FONT,7)
        canvas.setFillColor(muted)
        canvas.drawString(34,16,"TOPRAK GRUP GLOBAL")
        canvas.drawRightString(A4[0]-34,16,str(document.page))
        canvas.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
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
