"""Generate editable procedural 2D VFX source outputs. Requires Pillow."""
from __future__ import annotations

import argparse
import json
from math import cos, pi, sin
from pathlib import Path
import random

from PIL import Image, ImageDraw

TILE = 128
SS = 3
GRID = 4
N = GRID * GRID
PI2 = 2 * pi
C = (0.5, 0.5)
PALE = (233, 245, 255)
WHITE = (255, 255, 255)
INK = (29, 35, 91)
VIOLET = (116, 88, 245)
LILAC = (192, 176, 255)
SKY = (99, 222, 255)
GOLD = (255, 180, 75)
LEMON = (255, 243, 167)
CREAM = (243, 230, 210)
TERRA = (124, 84, 94)
MIST = (201, 176, 170)

def sat(x):
    return max(0.0, min(x, 1.0))

def mix(a, b, t):
    return a + (b - a) * t

def fade(t, start=.15, end=1.0):
    return 1.0 - sat((t - start) / (end - start))

def radial(center, r, a):
    return (center[0] + r * cos(a), center[1] + r * sin(a))

class Tile:
    def __init__(self):
        self.im = Image.new('RGBA', (TILE*SS, TILE*SS))
    def points(self, points):
        return [tuple(round(c*TILE*SS) for c in p) for p in points]
    def poly(self, points, color, opacity):
        if opacity <= 0: return
        layer = Image.new('RGBA', self.im.size)
        ImageDraw.Draw(layer).polygon(self.points(points), (*color, round(sat(opacity)*255)))
        self.im.alpha_composite(layer)
    def line(self, points, width, color, opacity):
        if opacity <= 0: return
        layer = Image.new('RGBA', self.im.size)
        ImageDraw.Draw(layer).line(self.points(points), (*color, round(sat(opacity)*255)), width=max(1, round(width*TILE*SS)), joint='curve')
        self.im.alpha_composite(layer)
    def lozenge(self,p,l,w,a,col,alpha):
        self.poly([radial(p,l,a), radial(p,w,a+pi/2), radial(p,l*.58,a+pi), radial(p,w,a-pi/2)], col, alpha)
    def arc(self,p,r,a,b,width,col,alpha):
        if width <= 0: return
        angles=[mix(a,b,k/36) for k in range(37)]
        upper=[radial(p,r+width*(sin(pi*k/36)**.7),v) for k,v in enumerate(angles)]
        lower=[radial(p,r-width*(sin(pi*k/36)**.7)*.45,v) for k,v in enumerate(angles)]
        self.poly(upper+lower[::-1],col,alpha)
    def output(self):
        return self.im.resize((TILE,TILE), Image.Resampling.LANCZOS)

def dash_dust(c, i):
    t=i/(N-1)
    rnd = random.Random(8051)
    for j in range(7):
        direction = -1 if j%2 else 1
        for d in [0]:
            x=.49+direction*(.037+(.11+rnd.uniform(0,.16))*(t**.65))
            y=.68-(.03+rnd.uniform(0,.14))*(t**.8)+rnd.uniform(-.035,.035)
            r=(.025+rnd.random()*.011)+(.027+rnd.random()*.013)*t
            op=.88*fade(t,.2,.98)*sat((i+2-j*.33)/4)
            shape=[radial((x,y),r*rnd.uniform(.8,1.15),a*PI2/9) for a in range(9)]
            c.poly(shape,TERRA,op*.8)
            c.poly([(mix(x,px,.84),mix(y,py,.78)-r*.13) for px,py in shape], MIST, op)
            c.poly([(mix(x,px,.58)-r*.07,mix(y,py,.50)-r*.32) for px,py in shape], CREAM,op*.7)
    for j in range(7):
        a=-.23-j*.42
        p=radial((.5,.70), .07 + (.15+rnd.random()*.14)*t, a)
        c.lozenge(p,.009+.005*rnd.random(),.004,a,CREAM,.72*fade(t,.26,.96))
    c.arc((.5,.70), .04+.22*t, .12,3.03,.015,CREAM,.45*fade(t,0,.53))

def hatch_spark(c, i):
    t=i/(N-1)
    for j in range(8):
        a=j*pi/4+.12
        p=radial(C,.035+(t**.65)*(.22+((j+1)%3)*.038),a)
        q = fade(t,.15,.99)
        l = .054*(.74+.26*(j%2))*q+.004
        c.lozenge(p,l,.013*q,a,GOLD,q)
        c.lozenge(p,l*.66,.005*q,a,LEMON,q)
    for j in range(3):
        a=j*PI2/3 + .42
        p=radial(C,.065+.24*t,a)
        c.lozenge(p,.027,.010,-pi/2,LEMON,.70*fade(t,.40,.97))
        c.lozenge(p,.019,.006,0,WHITE,.53*fade(t,.27,.85))
    core = fade(t,0,.37)
    c.lozenge(C,.113*core+.013,.030*core,-pi/2,LEMON,core)
    c.lozenge(C,.092*core+.011,.021*core,0,WHITE,core)

def wind_slash(c, i):
    t=i/(N-1)
    op=fade(t,.29,1)
    spin=.20+t*.69
    r=.145+.19*(t**.66)
    a=2.91+spin
    b=6.54+spin
    c.arc(C,r,a,b,.046*(.56+.44*sin(pi*t)),INK,op*.85)
    c.arc(C,r+.012,a+.19,b-.22,.033,VIOLET,op)
    c.arc(C,r+.023,a+.55,b-.27,.016,SKY,op)
    c.arc(C,r+.023,a+1.1,b-.28,.007,WHITE,op)
    c.arc(C,r+.068,a+.75,b-.08,.009,LILAC,op*.76)
    for k in range(4):
        a1=a+.7+k*.69
        p=radial(C,r+.067+(k%2)*.006,a1)
        c.lozenge(p,.022-.018*t,.006,a1+.83,PALE,op*.62)

def air_shatter(c,i):
    t=i/(N-1)
    r=.047+.316*(t**.7)
    for j,(a,b) in enumerate([(-2.9,-1.67),(-1.48,-.61),(-.35,.48),(.86,1.47),(1.69,2.89)]):
        a+=.20*t
        b+=.18*t
        op=fade(t,.24+j*.039,.97)
        c.arc(C,r,a,b,.021*(1-t)+.005,INK,op*.9)
        c.arc(C,r+.011,a+.04,b-.07,.012*(1-t)+.003,LILAC,op)
        c.arc(C,r+.015,a+.11,b-.24,.006,PALE,op*(1-t)*.9)
    rnd=random.Random(188)
    for j in range(10):
        a=j*PI2/10+rnd.uniform(-.18,.15)
        p=radial(C,r*(.91+rnd.uniform(-.18,.14)),a)
        ln=(.021+.026*rnd.random())*(1-.60*t)
        op=fade(t,.22+(j%3)*.098,1.0)
        c.lozenge(p,ln, .012*(1-t)+.003,a+.21,INK,op)
        c.lozenge(radial(p,.006,a+.58),ln*.82,.006,a+.21,LILAC,op)
    op=fade(t,.0,.30)
    c.lozenge(C,.12,.02,-pi/9,PALE,op)

def zap(c,i):
    t=i/(N-1)
    phase = min(4, i//3)
    rnd = random.Random(510+phase)
    points=[]
    for j in range(8):
        x=.16+j*.096
        y=.67-(j*.048)+rnd.uniform(-.076,.076)-(phase*.013)
        points.append((x,y))
    op=fade(t,.33,1)
    for j in (1,3,5):
        a=points[j]
        side=(-1)**j if j!=3 else 1
        b=(a[0]+.065,a[1]+side*(.095+(.034*sin(j+t*2))))
        d=(b[0]+.073,b[1]+side*.039)
        c.line([a,b,d],.016,INK,op*.8)
        c.line([a,b,d],.006,SKY,op*.95)
    c.line(points,.044,INK,op*.9)
    c.line(points,.025,VIOLET,op)
    c.line(points,.014,LILAC,op)
    c.line(points,.006,WHITE,op*(.99-t*.34))
    for j in (2,5,6):
        p=points[j]
        c.lozenge((p[0]+.021,p[1]+.036*(1 if j%2 else -1)),.013,.004,-.81,SKY,op)

def steady_spark():
    c=Tile()
    c.lozenge(C,.23,.087,-pi/2,LILAC,1)
    c.lozenge(C,.19,.058,0,LILAC,1)
    c.lozenge(C,.153,.038,-pi/2,WHITE,1)
    c.lozenge(C,.133,.032,0,WHITE,1)
    return c.output()

def trail_feather():
    c=Tile()
    for yo, x0, x1, width, col in [(.5,.06,.94,.095,INK),(.48,.30,.94,.062,VIOLET),(.5,.37,.94,.029,PALE),(.42,.37,.91,.015,LILAC)]:
        c.poly([(x0,yo+.022), (x0+.35*(x1-x0),yo-width*.48),(x1-.105,yo-width),(x1,yo-width*.05),(x1-.057,yo+width*.36),(x0+.24*(x1-x0),yo+width*.49)],col,1)
    return c.output()

EFFECTS = {
  'dash_dust': (dash_dust,'dust',.46, ('movement','ground','cartoon','puff','neutral')),
  'hatch_spark': (hatch_spark,'pickup',.48, ('hatch','reward','spark','gold','stars')),
  'wind_slash': (wind_slash,'arc',.33, ('wind','crescent','violet','sharp','movement')),
  'air_shatter': (air_shatter,'shockwave',.43, ('air','ring','ink','impact','shards','violet')),
  'stylized_zap': (zap,'lightning',.40, ('static','cartoon','blue','bolt','forked'))
}
PRESETS = (
    ('DustStep', 'dash_dust', 3, [.30,.46], [.4,1.0], 0.0, [8,8]),
    ('HatchPop', 'hatch_spark', 1, [.48,.48], [1.6,1.6], .22, [0,0]),
    ('AirPressure', 'air_shatter', 1, [.43,.43], [2.8,2.8], .10, [0,0]),
    ('WindSweep', 'wind_slash', 1, [.33,.33], [2.5,2.5], .17, [0,0]),
    ('StaticAccent', 'stylized_zap', 1, [.40,.40], [1.3,1.3], .20, [0,0]),
)

def verify_image(image, size, cells=1):
    assert image.mode=='RGBA' and image.size==size, (image.mode,image.size)
    step=size[0]//cells
    for row in range(cells):
        for col in range(cells):
            tile=image.crop((col*step,row*step,(col+1)*step,(row+1)*step))
            bounds=tile.getchannel('A').getbbox()
            if bounds is None and cells > 1 and row == col == cells-1:
                continue  # a fully transparent terminal frame is an intentional stop
            if not bounds or min(bounds[0],bounds[1],step-bounds[2],step-bounds[3]) < 3:
                raise AssertionError(('empty tile or <3px transparent gutter',row,col,bounds))

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,default=Path(__file__).resolve().parents[1]/'assets'/'vfx')
    args=ap.parse_args()
    out=args.out
    (out/'textures').mkdir(parents=True, exist_ok=True)
    (out/'flipbooks').mkdir(exist_ok=True)
    rows=[]
    for k,(draw,group,lifetime,tags) in EFFECTS.items():
        sheet=Image.new('RGBA',(GRID*TILE,GRID*TILE))
        peak=None
        for i in range(N):
            c=Tile();draw(c,i);m=c.output()
            sheet.paste(m,((i%GRID)*TILE,(i//GRID)*TILE))
            if i==3: peak=m
        sheet_path=out/'flipbooks'/f'{k}_4x4.png'
        verify_image(sheet,(512,512),4)
        sheet.save(sheet_path)
        with Image.open(sheet_path) as restored: verify_image(restored,(512,512),4)
        peak.save(out/'textures'/f'{k}_still.png')
        rows.append({'id':k,'family':group,'type':'flipbook','file':f'flipbooks/{sheet_path.name}','dimensions':[512,512],'tile':[128,128],'frames':16,'layout':'Grid4x4','row_order':'left_to_right_top_to_bottom','fallback':f'textures/{k}_still.png','display_seconds':lifetime,'tags':list(tags),'provenance':'Original procedural art, no external input'})
    for k,render in (('spark_still',steady_spark),('trail_feather',trail_feather)):
        im=render()
        verify_image(im,(128,128))
        im.save(out/'textures'/f'{k}.png')
        with Image.open(out/'textures'/f'{k}.png') as restored: verify_image(restored,(128,128))
        rows.append({'id':k,'file':f'textures/{k}.png','type':'texture','dimensions':[128,128],'tags':['streak' if k=='trail_feather' else 'spark','transparent','violet'],'provenance':'Original procedural art, no external input'})
    (out/'fx-catalog.json').write_text(json.dumps({'assets':rows},indent=2)+'\n',encoding='utf-8')
    data = {name: {'texture_id_placeholder':'UPLOAD_THE_MATCHING_PNG', 'source':f'flipbooks/{asset}_4x4.png','fallback':f'textures/{asset}_still.png', 'particle_emitter':{'Enabled':False,'Rate':0,'FlipbookLayout':'Grid4x4','FlipbookMode':'OneShot','Lifetime_seconds':life,'Size_studs':size,'LightEmission':light,'SpreadAngle_degrees':spread}, 'emit_count':count} for name,asset,count,life,size,light,spread in PRESETS}
    data['TrailFeather']={'source':'textures/trail_feather.png','texture_id_placeholder':'UPLOAD_THE_MATCHING_PNG','trail':{'Lifetime_seconds':.14,'FaceCamera':True,'Enabled':False,'TextureMode':'Stretch'},'example_attachment_spacing_studs':.33}
    (out/'studio-presets.json').write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    print('Verified five 512x512 RGBA flipbooks (80 cells checked for transparent gutters) and seven 128x128 RGBA textures.')

if __name__=='__main__':
    main()
