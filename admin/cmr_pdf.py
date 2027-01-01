"""Trilingual printable CMR working copy. No signatures are generated."""
from io import BytesIO
from pathlib import Path
from unicodedata import bidirectional
from xml.sax.saxutils import escape
from arabic_reshaper import ArabicReshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether, Image
from brand_logo import BrandMark
from cmr_layout import BOXES, ROWS, PLATE_LABEL, TITLE, NOTICE_UNSIGNED, NOTICE_MARK, CONVENTION

FONT="CMRDejaVu"
pdfmetrics.registerFont(TTFont(FONT,str(Path(__file__).parent/"static"/"cmr-font.ttf")))
RESHAPER=ArabicReshaper(configuration={"delete_harakat":False,"shift_harakat_position":True})
RTL={"R","AL","AN"}

def visual(s):
    return get_display(RESHAPER.reshape(s)) if any(bidirectional(c) in RTL for c in s) else s

def supported(values):
    glyphs=pdfmetrics.getFont(FONT).face.charToGlyph
    try:
        return all(c in "\r\n\t" or ord(c) in glyphs for v in values for c in visual(str(v)))
    except (AssertionError,ValueError):
        return False

def make_pdf(fields,values,reference,order_id="",mark=None,sender_marks=None):
    buf=BytesIO()
    navy=colors.HexColor("#142c42")
    gold=colors.HexColor("#C6A15A")
    pale=colors.HexColor("#F1F5F8")
    muted=colors.HexColor("#40576a")
    line=colors.HexColor("#7890a3")
    def style(name,size,color=navy,align=0):
        return ParagraphStyle(name,fontName=FONT,fontSize=size,leading=size*1.16,textColor=color,alignment=align,spaceAfter=0,splitLongWords=True)
    label=style("label",6.8,muted)
    label_fa=style("label-fa",7,muted,2)
    body=style("body",8.7)
    body_rtl=style("body-rtl",8.7,navy,2)
    tiny=style("notice",6.7,muted)
    tiny_fa=style("notice-fa",7,muted,2)
    title=style("title",15)
    def p(s,sty=body):
        return Paragraph(escape(visual(str(s))).replace("\n","<br/>"),sty)
    # Break the logical text before shaping, preventing RTL words from
    # wrapping in reverse order. No field contents are truncated.
    def lines(value,width,sty=body,rtl_sty=body_rtl):
        runs=[]
        for paragraph in str(value).replace("\r\n","\n").replace("\r","\n").split("\n"):
            current=""
            first=next((bidirectional(c) for c in paragraph if bidirectional(c) in ("L","R","AL")),"L")
            st=rtl_sty if first in ("R","AL") else sty
            def fits(t):
                return pdfmetrics.stringWidth(visual(t),FONT,st.fontSize) <= width-2
            for word in paragraph.split():
                candidate=(current+" "+word).strip()
                if current and not fits(candidate):
                    runs.append(p(current,st));current=""
                if not fits(word):
                    piece=""
                    for char in word:
                        if piece and not fits(piece+char):
                            runs.append(p(piece,st));piece=""
                        piece+=char
                    current=piece
                else:
                    current=(current+" "+word).strip()
            if current or not paragraph:
                runs.append(p(current or " ",st))
        return runs
    doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=24,rightMargin=24,topMargin=20,bottomMargin=24,
                          title="CMR - "+reference,author="Toprak Grup Global")
    width=doc.width-12 # ReportLab's default frame has six-point internal padding.
    story=[Table([[BrandMark(43),[p("TOPRAK GRUP GLOBAL",title),p("CMR / CONSIGNMENT NOTE",label)]]],colWidths=[54,width-54]),
           p(TITLE[0]+" · "+TITLE[1],label),p(TITLE[2],label_fa),
           p("Belge no / Reference: "+reference+(" · Order: "+order_id if order_id else "")),Spacer(1,4)]
    accent=Table([[""]],colWidths=[width],rowHeights=[3])
    accent.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),gold)]))
    story.extend([accent,Spacer(1,5)])
    for notice in (NOTICE_MARK if mark or sender_marks else NOTICE_UNSIGNED,CONVENTION):
        story.extend(lines(notice[0],width,tiny,tiny_fa))
        story.extend(lines(notice[1],width,tiny,tiny_fa))
        story.extend(lines(notice[2],width,tiny,tiny_fa))
        story.append(Spacer(1,2))
    for row in ROWS:
        cw=width/len(row)
        boxes=[]
        for n in row:
            key,tr,en,fa=BOXES[n]
            content=[p(f"{n}. {tr}",label),p(en,label),*lines(fa,cw-10,label,label_fa),Spacer(1,2)]
            if n<22:
                content.extend(lines(values.get(key) or "—",cw-10))
                if n==18:
                    content.extend([Spacer(1,2),p(PLATE_LABEL[0]+" / "+PLATE_LABEL[1],label),*lines(PLATE_LABEL[2],cw-10,label,label_fa)])
                    content.extend(lines(values.get("plate") or "—",cw-10))
            else:
                if n==24 and values.get("delivery_confirmation"):
                    content.extend(lines(values["delivery_confirmation"],cw-10))
                if key=="sender" and sender_marks:
                    for index,raw in enumerate(sender_marks):
                        image=Image(BytesIO(raw))
                        scale=min((cw-12)/image.imageWidth,(58 if index==0 else 60)/image.imageHeight)
                        image.drawWidth=image.imageWidth*scale;image.drawHeight=image.imageHeight*scale;image.hAlign="CENTER"
                        content.extend([Spacer(1,2),image])
                elif mark and key==mark[0]:
                    image=Image(BytesIO(mark[1]))
                    scale=min((cw-12)/image.imageWidth,67/image.imageHeight)
                    image.drawWidth=image.imageWidth*scale; image.drawHeight=image.imageHeight*scale
                    content.extend([Spacer(1,2),image])
                else:
                    content.append(Spacer(1,60))
            boxes.append(content)
        table=Table([boxes],colWidths=[cw]*len(row),minRowHeights=[40 if row[0]<22 else 111])
        table.setStyle(TableStyle([("GRID",(0,0),(-1,-1),.55,line),("VALIGN",(0,0),(-1,-1),"TOP"),
                                   ("TOPPADDING",(0,0),(-1,-1),3),("BOTTOMPADDING",(0,0),(-1,-1),3),
                                   ("LEFTPADDING",(0,0),(-1,-1),5),("RIGHTPADDING",(0,0),(-1,-1),5)]))
        if row[0]>=22:
            table.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,-1),pale)]))
        story.append(KeepTogether([table]))
    def footer(c,d):
        c.saveState();c.setFont(FONT,7);c.setFillColor(muted)
        c.drawString(26,15,reference);c.drawRightString(A4[0]-26,15,str(d.page));c.restoreState()
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buf.getvalue()
