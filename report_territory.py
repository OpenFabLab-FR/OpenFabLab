"""Export-safe territorial presentation shared by the existing PDF and DOCX."""
import io
import re
from datetime import date
from pathlib import Path

from family_model import setting
from territory_statistics import ATTRIBUTION, DIFFUSION_LABELS, PALETTE, aggregate, diffusion_shapes, territory_codes

EXPLANATION='Les exports de diffusion masquent les effectifs inférieurs à trois et regroupent les autres valeurs par tranches.'
ALTERNATIVE='Configurez les territoires et actualisez les contours pour afficher la carte.'
NO_VISITS='Aucune fréquentation identifiée sur cette période.'


def geographic_labels(communes, preferred='', normalize=str.casefold):
    """Pick only geographic landmarks; rank never depends on any count or band."""
    priority=normalize(preferred) if preferred else None
    labels=[]
    def rank(town):
        area=0
        for points in rings(town['path']):
            area+=abs(sum(x1*y2-x2*y1 for (x1,y1),(x2,y2) in zip(points,points[1:]+points[:1])))
        return (normalize(town['name'])!=priority,-area,town['name'].casefold(),town['code'])
    for town in sorted(communes,key=rank):
        name=town['name']
        if len(name)>43:continue
        x,y=town['x'],town['y']
        radius=max(32,len(name)*5.5)
        if x-radius<7 or x+radius>893 or y<18 or y>512:continue
        if any(abs(x-old['x'])<max(125,radius+old['radius']+16) and abs(y-old['y'])<63 for old in labels):
            continue
        labels.append(dict(name=name,x=x,y=y,radius=radius))
        if len(labels)==5:break
    return [{k:v for k,v in label.items() if k!='radius'} for label in labels]


def protected_map(db, coverage, year):
    """Return no individual data, percentages, raw counts or geographic totals."""
    first,last=coverage.get('selected_first'),coverage.get('selected_last')
    if not first or not last:return {'note':NO_VISITS}
    if not territory_codes(db):return {'note':ALTERNATIVE}
    start,end=(first,last) if year=='total' else (date(year,1,1).isoformat(),date(year,12,31).isoformat())
    try:
        result=aggregate(db,'people',start,end,with_geometry=True)
    except (ValueError,TypeError,KeyError,OverflowError):
        return {'note':ALTERNATIVE}
    shapes=diffusion_shapes(result)
    if not shapes:return {'note':ALTERNATIVE}
    from app import normalize_text_key
    preferred=setting(db,'structure_city')
    return {'shapes':shapes,'period':coverage.get('period',''),
            'labels':geographic_labels(result['geo']['commune'],preferred,normalize_text_key),
            'note':'Certains contours ne sont pas disponibles localement.' if result['missing_contours'] else '',
            'attribution':ATTRIBUTION}


def rings(path):
    """Read the numeric M/L/Z subset emitted by the local territorial projector."""
    for subpath in path.split('M')[1:]:
        values=re.findall(r'(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)',subpath)
        if len(values)>=3:yield [(float(x),float(y)) for x,y in values]


def vector_map(data,width):
    from reportlab.graphics.shapes import Drawing, Path, Rect, String
    from reportlab.lib.colors import HexColor
    scale=width/900
    height=530*scale
    chart=Drawing(width,height)
    chart.add(Rect(0,0,width,height,fillColor=HexColor('#f4f8f9'),strokeColor=None))
    for item in data['shapes']:
        shape=Path(fillColor=HexColor(PALETTE[item['band']]),strokeColor=HexColor('#466a79' if item['main'] else '#64827d'),
                   strokeWidth=.45 if item['main'] else .34,fillMode=0)
        for ring in rings(item['path']):
            for index,(x,y) in enumerate(ring):
                (shape.moveTo if index==0 else shape.lineTo)(x*scale,height-y*scale)
            shape.closePath()
        chart.add(shape)
    for item in data.get('labels',()):
        x,y=item['x']*scale,height-item['y']*scale
        width=(len(item['name'])*10.7+14)*scale
        chart.add(Rect(x-width/2,y-13*scale,width,27*scale,fillColor=HexColor('#f4f8f9'),strokeColor=None))
        chart.add(String(x,y-6*scale,item['name'],textAnchor='middle',fontName='Helvetica-Bold',
                         fontSize=19*scale,fillColor=HexColor('#223c4a')))
    return chart


def docx_map(data):
    from PIL import Image, ImageChops, ImageDraw, ImageFont
    canvas=Image.new('RGB',(1350,795),'#f4f8f9')
    for item in data['shapes']:
        outlines=[[(round(x*1.5),round(y*1.5)) for x,y in ring] for ring in rings(item['path'])]
        if not outlines:continue
        x1=min(p[0] for ring in outlines for p in ring);x2=max(p[0] for ring in outlines for p in ring)
        y1=min(p[1] for ring in outlines for p in ring);y2=max(p[1] for ring in outlines for p in ring)
        mask=Image.new('1',(x2-x1+1,y2-y1+1))
        for ring in outlines:
            piece=Image.new('1',mask.size)
            ImageDraw.Draw(piece).polygon([(x-x1,y-y1) for x,y in ring],fill=1)
            mask=ImageChops.logical_xor(mask,piece)
        canvas.paste(PALETTE[item['band']],(x1,y1,x2+1,y2+1),mask)
        for ring in outlines:
            ImageDraw.Draw(canvas).line(ring+[ring[0]],fill='#466a79' if item['main'] else '#64827d',width=2)
    draw=ImageDraw.Draw(canvas)
    font=ImageFont.truetype(str(Path(__file__).with_name('static')/'fonts/LibreFranklin-Bold.ttf'),28)
    for item in data.get('labels',()):
        draw.text((item['x']*1.5,item['y']*1.5),item['name'],font=font,anchor='mm',
                  fill='#223c4a',stroke_width=3,stroke_fill='#f4f8f9')
    png=io.BytesIO()
    canvas.save(png,format='PNG',optimize=True)
    png.seek(0)
    return png


def pdf_legend(width,labels=DIFFUSION_LABELS):
    from reportlab.graphics.shapes import Drawing, Rect, String
    from reportlab.lib.colors import HexColor
    legend=Drawing(width,28)
    for i,(label,color) in enumerate(zip(labels,PALETTE)):
        x=i*width/4 if i<4 else (i-4)*width/4
        y=16 if i<4 else 3
        legend.add(Rect(x,y,10,9,fillColor=HexColor(color),strokeColor=HexColor('#466a79'),strokeWidth=.5))
        legend.add(String(x+14,y+1,label,fontName='Helvetica',fontSize=8,fillColor=HexColor('#243c49')))
    return legend
