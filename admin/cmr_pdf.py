"""PDF export for the private, unsigned CMR working copy."""
from io import BytesIO
from pathlib import Path
from unicodedata import bidirectional
from xml.sax.saxutils import escape
import reportlab
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether

FONT="CMRVera"
pdfmetrics.registerFont(TTFont(FONT,str(Path(reportlab.__file__).parent/"fonts"/"Vera.ttf")))

def supported(values):
    glyphs=pdfmetrics.getFont(FONT).face.charToGlyph
    return all(c in "\r\n\t" or (ord(c) in glyphs and bidirectional(c) not in ("R","AL","AN")) for v in values for c in str(v))

def make_pdf(fields,values,reference,order_id=""):
    buf=BytesIO()
    navy=colors.HexColor("#12283C")
    muted=colors.HexColor("#536678")
    title=ParagraphStyle("title",fontName=FONT,fontSize=16,leading=21,textColor=navy,spaceAfter=8)
    label=ParagraphStyle("label",fontName=FONT,fontSize=9,leading=12,textColor=muted,spaceAfter=2)
    body=ParagraphStyle("body",fontName=FONT,fontSize=10,leading=14,textColor=navy,splitLongWords=True)
    def para(v,style=body):
        return Paragraph(escape(str(v)).replace("\r\n","\n").replace("\r","\n").replace("\n","<br/>"),style)
    doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=36,rightMargin=36,topMargin=36,bottomMargin=42,
                          title="CMR TASLAK - "+reference,author="Toprak Grup Global")
    story=[para("TOPRAK GRUP GLOBAL",label),para("CMR / CONSIGNMENT NOTE — TASLAK",title),
           para("Belge referansı: "+reference+(" · Sipariş: "+order_id if order_id else "")),
           Spacer(1,6),para("İmzasız çalışma nüshası. Taraflarca doğrulanmalı; resmî veya imzalı CMR yerine geçmez.",label),Spacer(1,10)]
    for key,name in fields:
        story.append(KeepTogether([para(name,label),para(values.get(key) or "—"),Spacer(1,7)]))
    story.append(Spacer(1,12))
    sig=Table([[para("Gönderici imza alanı",label),para("Taşıyıcı imza alanı",label),para("Alıcı / teslim tarihi ve imza",label)]],
              colWidths=[doc.width/3]*3,rowHeights=[68])
    sig.setStyle(TableStyle([("GRID",(0,0),(-1,-1),.6,colors.HexColor("#B8C2CC")),("VALIGN",(0,0),(-1,-1),"TOP"),("TOPPADDING",(0,0),(-1,-1),8)]))
    story.append(KeepTogether([sig]))
    def footer(c,d):
        c.saveState(); c.setFont(FONT,8); c.setFillColor(muted)
        c.drawString(36,23,reference+" · TASLAK")
        c.drawRightString(A4[0]-36,23,str(d.page))
        c.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buf.getvalue()
