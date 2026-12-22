from pathlib import Path
from fontTools.ttLib import TTFont
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
import resvg_py

root=Path(__file__).resolve().parent
lura=TTFont(root/'NotoSans-Thin.ttf')
icons=TTFont(root/'ChinoForm.ttf')
def fmt(x):return str(round(x,2)).removesuffix('.0')
def draw(data, preview):
    rows=data["clubs"]
    year=data["season"]
    day=data["day"]

    art=['''<svg xmlns="http://www.w3.org/2000/svg" width="1520" height="1957" viewBox="0 0 1600 2060">
<defs>
<linearGradient id="bezel" x2=".6" y2="1"><stop stop-color="#666"/><stop offset=".23" stop-color="#262626"/><stop offset=".7" stop-color="#121212"/><stop offset="1" stop-color="#555"/></linearGradient>
<linearGradient id="panel" x1=".1" y1="0" x2=".77" y2="1"><stop stop-color="#242424"/><stop offset=".31" stop-color="#141414"/><stop offset="1" stop-color="#0b0b0b"/></linearGradient>
<radialGradient id="shine" cx="0" cy="0" r="1"><stop stop-color="#fff" stop-opacity=".065"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
</defs>
<rect width="1600" height="2060" rx="55" fill="url(#bezel)"/>
<rect x="5" y="5" width="1590" height="2050" rx="50" fill="url(#panel)"/>
<rect x="7" y="7" width="1586" height="1190" rx="48" fill="url(#shine)"/>
<rect x="26" y="26" width="1548" height="2008" rx="32" stroke="#838383" stroke-width="2" fill="none"/>
''']
    add=art.append
    def txt(label,x,y,size,face=lura,color='#f7f7f7',stroke=.75,track=0,align='start',limit=0):
        label=str(label)
        glyphset=face.getGlyphSet(); lookup=face.getBestCmap()
        codes=[lookup[ord(c)] for c in label]
        s=size/face['head'].unitsPerEm
        width=sum(glyphset[k].width*s for k in codes)+(len(codes)-1)*track
        if limit and width>limit:
            scale=limit/width; track*=scale; s*=scale; width=limit
        cursor=x-{'start':0,'mid':.5,'end':1}[align]*width
        pen=SVGPathPen(glyphset,ntos=fmt)
        for k in codes:
            glyphset[k].draw(TransformPen(pen,(s,0,0,-s,cursor,y)))
            cursor+=s*glyphset[k].width+track
        attrs=' fill="'+color+'"'
        if stroke:attrs+=' stroke="'+color+'" stroke-width="'+str(stroke)+'" stroke-linejoin="round"'
        add(f'<path{attrs} d="{pen.getCommands()}"/>')
    def line(x1,y1,x2,y2,opacity=.19,wt=1):
        add(f'<path d="M{x1} {y1}L{x2} {y2}" fill="none" stroke="white" stroke-opacity="{opacity}" stroke-width="{wt}"/>')
    def icon(k,x,y,sz=46):
        txt(k,x,y+sz*.35,sz,icons,'#f1f1f1',0,0,'mid')
    txt("Chino's Room",81,96,26,lura,'#d6d6d6',1.05,5.8)
    line(357,87,1520 if preview else 1125,87,.32,1.4)
    if not preview:
        txt('UPDATED    '+data['updated'].split()[0],1520,96,21,lura,'#cfcfcf',.9,1,'end')
    txt('Premier League',75,192,82,lura,'#fff',1.0,2.4)
    txt(f"{year} / {(year+1)%100:02d}",1519,151,50,lura,'#f9f9f9',1.1,3.2,'end')
    txt(f"MATCHDAY   {day}  /  38",1520,195,23,lura,'#cfcfcf',.95,3.5,'end')
    pitch=80
    line(79,229,1521,229,.38,1.5)
    line(79,301,1521,301,.48,1.5)
    add('<rect x="1094" y="230" width="108" height="1671" fill="white" opacity=".056"/>')
    xs=[528,610,692,774,865,946,1040,1148]
    txt('NO',111,275,24,lura,'#d0d0d0',1.05,2.3,'mid')
    txt('CLUB',186,275,24,lura,'#e2e2e2',1.05,3.5)
    for i,k in enumerate(['MP','W','D','L','GF','GA','GD','PTS']):
        txt(k,xs[i],275,24,lura,'#f9f9f9' if i==7 else '#d6d6d6',1.1,2,'mid')
    txt('LAST  5',1374,275,24,lura,'#e2e2e2',1.05,3.3,'mid')
    for i,(club,w,d,l,gf,ga,pts,form) in enumerate(rows):
        cy=341+i*pitch
        txt(i+1,111,cy+12,33,lura,'#c6c6c6',1,0,'mid')
        txt(club,185,cy+13,37,lura,'#fff',1.36,1,limit=298)
        diff=gf-ga
        for j,num in enumerate((w+d+l,w,d,l,gf,ga,'+'+str(diff) if diff>0 else str(diff).replace('-','−'),pts)):
            if j<7:txt(num,xs[j],cy+12,34,lura,'#efefef',1.05,.5,'mid',limit=83)
            else:txt(num,xs[j],cy+13,37,lura,'#fff',2.65,.5,'mid')
        for j,ch in enumerate(form):icon(ch if j<4 or ch=='O' else ch.lower(),1258+j*58,cy,46)
        line(79,cy+40,1521,cy+40,.42 if i in [3,16,19] else .155,1.6 if i in [3,16,19] else 1)
    for i,(k,l,x) in enumerate([('W','Win',100),('D','Draw',244),('L','Loss',406)]):
        icon(k,x,1965,40)
        txt(l,x+34,1976,31,lura,'#ededed',1.0,1)
    line(605,1948,605,1982,.38,1.5)
    txt('Football data provided by the Football-Data.org API',1518,1975,29,lura,'#e0e0e0',1.05,1.0,'end')
    add('</svg>')
    markup='\n'.join(art)
    return resvg_py.svg_to_bytes(svg_string=markup)

