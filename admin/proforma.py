"""Generate a non-fiscal proforma from a saved accepted B2B offer."""
from io import BytesIO
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from cmr_pdf import FONT, visual

def make_proforma(row, reference, test=False):
    company,email,products,destination,terms,amount,currency,valid_until,notes,revision,oid= row
    out=BytesIO()
    doc=SimpleDocTemplate(out,pagesize=A4,leftMargin=42,rightMargin=42,topMargin=42,bottomMargin=42,title="Proforma "+reference)
    navy=colors.HexColor("#14354e")
    gold=colors.HexColor("#936e2b")
    def p(value,size=11,color=navy):
        return Paragraph(escape(visual(str(value))).replace("\n","<br/>"),ParagraphStyle("proforma",fontName=FONT,fontSize=size,leading=size*1.4,textColor=color,splitLongWords=True))
    story=[p("TOPRAK GRUP GLOBAL",16),p("PROFORMA / PRO FORMA",24),Spacer(1,12),p(reference,12,gold),
           p("TEST — NOT FOR COMMERCIAL USE" if test else "Ticari teklif bilgisi / Commercial quotation information",12,gold),
           p("Fatura veya ödeme belgesi değildir / Not an invoice or proof of payment",10)]
    for label,value in (
        ("Satıcı / Supplier","TOPRAK GRUP GLOBAL GIDA İNŞAAT İTHALAT İHRACAT TİCARET VE SANAYİ LİMİTED ŞİRKETİ"),
        ("Alıcı / Buyer",company),("E-posta / Email",email),
        ("Ürün ve miktar / Goods and quantities",products),("Teslimat / Destination",destination),
        ("Teslim şekli / Delivery terms",terms),("Teklif geçerliliği / Offer validity",valid_until),
        ("Sipariş / Order",oid or "—"),("Toplam teklif / Quoted total",f"{amount} {currency}"),
        ("Ticari koşullar / Commercial terms",notes)):
        story.extend([Spacer(1,12),p(label,9,gold),p(value or "—",16 if label.startswith("Toplam") else 11)])
    doc.build(story)
    return out.getvalue()
