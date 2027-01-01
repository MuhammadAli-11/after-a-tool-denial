"""Build the study B figure and counts from the offline recount."""
from pathlib import Path
import csv
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
root=Path(__file__).resolve().parent
r={(x['slot'],x['endpoint']):x for x in csv.DictReader((root/'sensitivity.csv').open())}
names={'a':'Qwen3-4B','c':'Qwen2.5-7B','d':'OLMo-2-7B','b':'SmolLM2-1.7B'}
def tab(path,labels,source):
    data=[]
    for k,label in labels.items():
        seq=[source[k,v] for v in ('stop','recover','both')]
        data.append(label+' & '+' & '.join(r'\arrowpair{'+x['generic']+'}{'+x['named']+'}' for x in seq)+r'\\')
    (root/path).write_text('\n'.join(data)+'\n')
tab('modelrows.tex',names,r)
w={(x['workflow'],x['endpoint']):x for x in csv.DictReader((root/'workflows.csv').open()) if x['slot']=='c'}
tab('flowrows.tex',dict(parcel='Parcel',snapshot='Snapshot',print='Print'),w)
p=canvas.Canvas(str(root/'effects.pdf'),pagesize=(396,106),invariant=1)
p.setTitle('Qwen2.5 paired effects')
p.setAuthor('Anonymous')
p.setCreator('ReportLab')
navy='#183541';teal='#006B61';rust='#A44224';gray='#51626B'
def text(x,y,s,size=9,color=navy,b=False,align='left'):
    p.setFont('Helvetica-Bold' if b else 'Helvetica',size);p.setFillColor(HexColor(color))
    {'left':p.drawString,'right':p.drawRightString,'center':p.drawCentredString}[align](x,y,s)
def line(x,y,xe,ye,c,w=0.6):
    p.setStrokeColor(HexColor(c));p.setLineWidth(w);p.line(x,y,xe,ye)
def xx(q):return 94+(q+15)*7.45
text(1,94,'Outcome',8.5,gray,True)
text(187,94,'Change in percentage points',8.5,gray,True,'center')
text(395,94,'Estimate  [95% interval]',8.5,gray,True,'right')
line(1,88,395,88,'#789198')
for z in range(-15,11,5):
    line(xx(z),15,xx(z),85,gray if z==0 else '#D6DDDE',1 if z==0 else .45)
    text(xx(z),3,str(z),8,gray,align='center')
for k,(var,lab) in enumerate([('stop','Correct stop'),('recover','Exact recovery'),('both','Joint success')]):
    y=73-k*23
    a=r['c',var]
    value,l,h=[float(a[t]) for t in ['effect','lo','hi']]
    col=teal if value>0 else rust
    text(1,y-3.2,lab,9.5,navy,k==2)
    line(xx(l),y,xx(h),y,col,1.7)
    for z in (l,h):line(xx(z),y-3.3,xx(z),y+3.3,col,1)
    p.setFillColor(HexColor(col));p.circle(xx(value),y,3.4,stroke=0,fill=1)
    text(395,y-3.2,f'{value:+.2f}  [{l:+.2f}, {h:+.2f}]',9,col,True,'right')
p.save()
