"""Local daily rhythm, hand-placed corners and silent dreams."""
import math
from PyQt5.QtCore import Qt,QPointF,QRectF
from PyQt5.QtGui import QColor,QPen,QPolygonF

def period(h):
    if 6<=h<9:return "dawn"
    if 9<=h<12:return "morning"
    if 12<=h<16:return "noon"
    if 16<=h<22:return "evening"
    return "night"

def greeting(gap,phase):
    if gap>=86400:return "jump","好久不见！给你看，我还记得怎么跳这么高！"
    if gap>=14400:return "happy","你回来啦，给你留了个暖乎乎的位置。"
    if phase=="dawn":return "wash","早呀，等我揉揉眼睛……"
    if gap>=0:return "wink","又见面啦。"
    return "wave","我是糯铃。长按摸摸我，双击看我跳！"

class Day:
    def __init__(self,cfg,now,hour):
        self.cfg=cfg
        self.set_phase(hour)
        last=cfg.get("seen52")
        self.gap=now-last if isinstance(last,(int,float)) and 0<last<=now else -1
        self.dream=None
        self.sleep_start=None
        self.morning=[]
        self.next_check=0
        self.next_save=0

    def set_phase(self,h):
        self.phase=period(h) if self.cfg.get("daily52",True) else "normal"
        self.nap={"morning":125,"evening":112,"noon":68,"night":48}.get(self.phase,90)
        self.pace={"morning":.65,"evening":.8,"night":2.4}.get(self.phase,1)

    def learn(self,point,area):
        if not self.cfg.get("daily52",True):return
        x=(point.x()-area.left())/area.width()
        y=(point.y()-area.top())/area.height()
        if .3<x<.7 or .3<y<.7:return
        key=("t" if y<.5 else "b")+("l" if x<.5 else "r")
        scores=self.scores()
        self.cfg["corners52"]={k:round(v*.82+(k==key),3) for k,v in scores.items()}

    def scores(self):
        d=self.cfg.get("corners52",{})
        if not isinstance(d,dict):d={}
        return {k:d[k] if isinstance(d.get(k),(float,int)) else 0 for k in ("tl","tr","bl","br")}

    def corner(self):
        scores=self.scores()
        k=max(scores,key=scores.get)
        if self.phase!="normal" and scores[k]>=1.65:return k

    def destination(self,limits,x):
        k=self.corner()
        if k:return limits[int(k[1]=="r")]
        return min(limits,key=lambda a:abs(a-x))

    def dreams(self,t,asleep,rng):
        if not asleep:
            self.sleep_start=self.dream=None
            return
        if self.sleep_start is None:
            self.sleep_start=t
            self.due=t+rng.uniform(8,16)
        if t>=self.due:
            self.dream=rng.choice(("fish","star","yarn","cursor"))
            self.began=t
            self.due=t+rng.uniform(28,58)
        if self.dream:
            self.age=t-self.began
            if self.age>=5:self.dream=None

def draw_dream(p,kind,age):
    p.save()
    p.setOpacity(max(0,min(1,age*2,(5-age)*2)))
    p.translate(105,-111+3*math.sin(age*2))
    def dot(x,y,r,color):
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(x,y),r,r)
    def poly(points,color):
        p.setBrush(QColor(color))
        p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in points]))
    ink=QColor("#65527e")
    p.setPen(QPen(ink,3))
    for x,y,r in [(-42,52,4),(-33,39,8),(0,0,39)]:dot(x,y,r,"#fffafc")
    if kind=="twin":
        poly([(-21,-4),(-21,-24),(-6,-16),(6,-16),(21,-24),(21,-4)],"#ffd4e9")
        p.setBrush(QColor("#ffe7f1"))
        p.drawEllipse(QRectF(-23,-16,46,36))
        for side in (-1,1):
            dot(9*side,0,2,"#65527e")
        p.drawLine(-5,8,0,11)
        p.drawLine(0,11,5,8)
        dot(14,-16,4,"#ffda6b")
    elif kind=="fish":
        poly([(-8,0),(-24,-12),(-24,12)],"#ff9991")
        p.setBrush(QColor("#ffb77b"))
        p.drawEllipse(QRectF(-13,-12,37,24))
        dot(13,-2,2,"#65527e")
    elif kind=="star":
        poly([(r*math.sin(i*math.pi/5),-r*math.cos(i*math.pi/5)) for i,r in enumerate([25,12]*5)],"#ffdb68")
    elif kind=="cursor":
        poly([(-15,-21),(-12,17),(-3,9),(6,23),(15,17),(6,4),(20,2)],"#a7deff")
    else:
        dot(0,0,21,"#ff99bc")
        p.setPen(QPen(QColor("#fff3df"),3))
        for a in (-9,0,9):p.drawLine(-14,a+5,14,a-5)
    p.restore()
