"""Reusable vector Toprak Grup Global globe-and-orbit mark for private PDFs."""
from reportlab.platypus import Flowable
from reportlab.lib.colors import HexColor

NAVY=HexColor("#0b2846")
GOLD=HexColor("#d7b45b")
PALE=HexColor("#c6dae9")
GRID=HexColor("#789ab6")

def draw_mark(c,x,y,size):
    """Draw at (x,y) bottom-left in PDF points, no external resources."""
    c.saveState()
    c.translate(x,y)
    k=size/170.0
    c.scale(k,k)
    c.setFillColor(NAVY);c.circle(85,83,58,stroke=0,fill=1)
    c.setStrokeColor(GRID);c.setLineWidth(2.5)
    c.line(28,83,142,83)
    for yy in (52,114):
        p=c.beginPath()
        p.moveTo(40,yy);p.curveTo(65,yy+9,107,yy+9,130,yy)
        c.drawPath(p,stroke=1,fill=0)
    for xx,curve in ((85,15),(85,-15)):
        p=c.beginPath();p.moveTo(85,25)
        p.curveTo(85+curve,42,85+curve,122,85,141)
        c.drawPath(p,stroke=1,fill=0)
    c.setFillColor(PALE)
    p=c.beginPath();p.moveTo(58,42);p.lineTo(71,33);p.lineTo(89,38)
    p.lineTo(95,52);p.lineTo(84,58);p.lineTo(80,75);p.lineTo(67,71)
    p.lineTo(59,59);p.lineTo(45,57);p.close()
    c.drawPath(p,stroke=0,fill=1)
    p=c.beginPath();p.moveTo(105,78);p.lineTo(118,70);p.lineTo(130,79)
    p.lineTo(126,96);p.lineTo(117,104);p.lineTo(109,127)
    p.lineTo(99,116);p.lineTo(101,100);p.lineTo(94,91);p.close()
    c.drawPath(p,stroke=0,fill=1)
    c.setStrokeColor(GOLD);c.setLineWidth(9);c.setLineCap(1)
    p=c.beginPath();p.moveTo(12,111);p.curveTo(52,62,125,55,161,73)
    c.drawPath(p,stroke=1,fill=0)
    c.restoreState()

class BrandMark(Flowable):
    def __init__(self,size=48):
        super().__init__()
        self.width=size;self.height=size
    def draw(self):
        draw_mark(self.canv,0,0,self.width)
