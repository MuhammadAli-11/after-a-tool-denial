"""Vector diagram of affected case counts from a paired comparison."""
from pathlib import Path
import json,sys
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
import reportlab
root=Path(__file__).resolve().parent
data=json.loads((root/"holdout_analysis.json").read_bytes())["overlap"]
out=Path(sys.argv[1]) if len(sys.argv)>1 else root
for alias,f in (("V","Vera.ttf"),("B","VeraBd.ttf")):
    pdfmetrics.registerFont(TTFont(alias,str(Path(reportlab.__file__).parent/"fonts"/f)))
p=Canvas(str(out/"overlap.pdf"),pagesize=(396,90),invariant=1)
p.setTitle("Changes by wording")
p.setAuthor("Anonymous")
def text(x,y,s,face="V",col="#183147",size=8.3,central=False):
    p.setFillColor(HexColor(col))
    p.setFont(face,size)
    (p.drawCentredString if central else p.drawString)(x,y,str(s))
def values(name):
    row=data[name]
    return [row.get(k,0) for k in ("(-1, 0)","(-1, -1)","(0, -1)")]
colors=["#DEE7F1","#125E60","#F9DCC9"]
for x,i,s in [(91,0,"Check only"),(178,1,"Both wordings"),(278,2,"Verify only")]:
    p.setFillColor(HexColor(colors[i]))
    p.rect(x,73,10,9,fill=1,stroke=0)
    text(x+15,74,s)
text(377,74,"Total","B",size=8,central=True)
p.setLineWidth(.55)
p.setStrokeColor(HexColor("#9AB4C3"))
p.line(1,65,394,65)
scale=264/max(sum(values(k)) for k in ("joint","exact"))
for y,k,title in [(39,"exact","Lost recovery"),(11,"joint","Lost joint pass")]:
    text(1,y+6,title,"B")
    x=91
    for i,n in enumerate(values(k)):
        w=n*scale
        p.setFillColor(HexColor(colors[i]))
        p.rect(x,y,w-1,20,stroke=0,fill=1)
        text(x+w/2,y+6,n,"B","#FFFFFF" if i==1 else "#183147",9,True)
        x+=w
    text(377,y+6,sum(values(k)),"B",size=9,central=True)
p.save()
