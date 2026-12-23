"""Quiet surprises. Cursor samples are reduced to a short-lived angle sum."""
import math,time
from PyQt5.QtCore import QPointF,Qt
from PyQt5.QtGui import QColor,QPen,QPainterPath,QPolygonF

def festival(cfg,stamp):
    md=time.strftime("%m-%d",stamp)
    if md==cfg.get("birthday53"):return "cake"
    return {"01-01":"new","12-25":"tree","12-24":"tree","10-31":"pumpkin"}.get(md)

class Secrets:
    def __init__(self):
        self.gift=0
        self.orbit=0
        self.angle=None
        self.last=0
        self.after=0
        self.hide_after=0
        self.peek=0
        self.date=None
        self.stamp=None
        self.badge=None
        self.checked=0
        self.spark=None
        self.heart=0
        self.shown=None

    def circle(self,x,y,t):
        radius=math.hypot(x,y)
        if not .46<radius<2.25:
            self.angle=None
            self.orbit=0
            return False
        angle=math.atan2(y,x)
        if self.angle is None or t-self.last>1.1:
            self.orbit=0
            self.start=t
            self.last=t
            self.angle=angle
            return False
        delta=math.remainder(angle-self.angle,math.tau)
        if abs(delta)<.012:return False
        if abs(delta)>1.45 or t-self.start>6:
            self.orbit=0
            self.start=t
        else:
            self.orbit+=delta
        self.last=t
        self.angle=angle
        if abs(self.orbit)>=math.radians(135):
            self.orbit=0
            self.angle=None
            return True
        return False

    def tick(self,p,t,dt,busy,delta):
        m=p.motion
        cfg=p._cfg
        if not cfg.get("secrets53",True) or cfg.get("reduce_motion") or p.remaining:
            self.badge=self.angle=None
            self.peek=self.orbit=self.heart=self.checked=0
            if m.action in ("hide53","gift53","pout53","party53"):m.play(None)
            return
        self.gift+=max(0,min(dt,1))
        if t>=self.checked:
            self.checked=t+1
            clock=time.localtime()
            self.date=time.strftime("%Y-%m-%d",clock)
            self.badge=festival(cfg,clock)
            self.stamp=(self.date,clock.tm_hour) if clock.tm_hour in (5,17) and clock.tm_min==21 else None
        if self.heart and t-self.heart>=5:self.heart=0
        # Read the gesture before passive bubbles, idle expressions and auto-chase.
        eligible=(not busy and not p.napping and not p.pokes and not p.voice.audio
                  and not p.walker.route and not p.walker.visit and not m.walk
                  and m.action in (None,"wink","curious","daydream","lookdown","wave","happy")
                  and t>=self.after)
        if not eligible:
            self.angle=None
            self.orbit=0
        elif self.circle(delta.x()/p.width(),delta.y()/p.height(),t):
            self.after=t+12
            p._hover_start=None
            p.last_touch=t
            p.walker.stop()
            m.side=1 if delta.x()>=0 else -1
            m.play("pout53")
            return
        elif abs(self.orbit)>.15:
            return
        if busy or p.pokes or p.bubble.isVisible() or p.voice.audio or p.walker.route or p.walker.dest is not None or p.walker.visit or m.walk:
            self.peek=0
            return
        if self.stamp and self.spark!=self.stamp:
            self.spark=self.stamp
            self.heart=t
        if self.peek and t>=self.peek:
            self.peek=0
            if p.napping and not m.action and t>=p.peek_after:
                p.peek_after=t+18
                m.play("peek")
        if p.napping or m.action or p._hover_start or t-p.last_touch>p.day.nap-27:
            return
        if self.badge and self.shown!=(self.date,self.badge) and t-p.last_touch>5:
            self.shown=(self.date,self.badge)
            m.play("party53")
        elif self.gift>=1800 and t-p.last_touch>2:
            self.gift=0
            m.play("gift53")
        elif (p.walker.edge=="taskbar" and p.walker.anchor and cfg.get("roam",True)
              and t>=self.hide_after and t-p.last_touch>10 and p.day.phase!="night"):
            self.hide_after=t+90
            if m.rng.random()<.35:m.play("hide53")

    def draw(self,p,m,t,cat=False):
        if self.badge and not (cat and self.badge=="cake"):
            p.save()
            p.translate(-85,-103)
            p.rotate(-12)
            p.setPen(QPen(QColor("#624876"),3))
            if self.badge=="tree":
                polygon(p,[(-30,10),(0,-36),(29,10)],"#68c698")
                star(p,0,-33,10)
            elif self.badge=="pumpkin":
                dot(p,0,0,23,"#ff9652")
                polygon(p,[(-12,-2),(-7,-10),(-3,-2)],"#583c58")
                polygon(p,[(3,-2),(7,-10),(12,-2)],"#583c58")
            else:
                polygon(p,[(-25,10),(0,-36),(25,10)],"#ff95bc" if self.badge=="cake" else "#fa635e")
                dot(p,0,-36,7,"#fff378")
                star(p,0,-6,10)
            p.restore()
        if m.mode in ("gift53","party53"):
            u=m.age/4
            k=min(1,u*6,(1-u)*6)
            if m.mode=="gift53":
                star(p,0,95-54*math.sin(u*math.pi),32*k)
            for i in range(9):
                a=i*math.tau/9
                star(p,113*math.cos(a),106*math.sin(a)-16*math.sin(5*u+i),k*(6+3*math.cos(i+13*u)))
        if self.heart:
            u=(t-self.heart)/5
            if 0<=u<1:
                for i in (-1,0,1):
                    p.save()
                    p.translate(i*62,-45-75*u+abs(i)*15)
                    k=math.sin(math.pi*u)*(.7 if i else 1)
                    p.scale(k,k)
                    path=QPainterPath(QPointF(0,22))
                    path.cubicTo(-54,-10,-15,-37,0,-15)
                    path.cubicTo(15,-37,54,-10,0,22)
                    p.setPen(QPen(QColor("#fff5fa"),4))
                    p.setBrush(QColor("#ff739f"))
                    p.drawPath(path)
                    p.restore()

def polygon(p,points,color):
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF([QPointF(x,y) for x,y in points]))

def dot(p,x,y,r,color):
    p.setBrush(QColor(color))
    p.drawEllipse(QPointF(x,y),r,r)

def star(p,x,y,r):
    p.setPen(QPen(QColor("#96567a"),2))
    polygon(p,[(x+k*math.sin(i*math.pi/5),y-k*math.cos(i*math.pi/5)) for i,k in enumerate([r,r*.49]*5)],"#ffdc6b")
