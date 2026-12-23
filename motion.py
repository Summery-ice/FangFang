"""Mochime 5.0 — continuous pose controller and transparent Qt renderer."""
from math import sin, cos, exp, pi
from random import Random
from PyQt5.QtCore import Qt, QPointF, QRectF
from PyQt5.QtGui import QColor, QPen, QPainterPath, QConicalGradient, QLinearGradient, QBrush

# Aperture L/R, eyelid arch, smile, mouth width/opening, blush, tilt, brow, accent
POSES = {
    "idle":    (1, 1, 0, 10, 15, 0, .36, 0, 0, 0),
    "curious": (1.19, 1.08, 0, 2, 8, 10, .25, -7, .85, 0),
    "happy":   (0, 0, 13, 12, 21, 18, .85, 3, 0, 1),
    "wink":    (1.12, 0, 11, 12, 17, 4, .8, -6, 0, 1),
    "shy":     (.22, .22, -6, 6, 11, 0, 1, 6, .2, 0),
    "jump":    (1.2, 1.2, 0, 9, 17, 23, .76, -3, .5, 1),
    "sleep":   (0, 0, -7, 4, 12, 0, .3, 5, 0, 0),
    "think":   (.86, .95, 0, -2, 10, 0, .15, -5, .7, 0),
    "talk":    (.97, .97, 0, 9, 16, 9, .52, 1, 0, 0),
    "oops":    (.73, .73, 0, -9, 14, 0, .24, -3, 1, 0),
    "drag":    (1.25, 1.25, 0, 0, 10, 15, .56, 0, 1, 0),
}
MOODS = {"happy":"开心", "wink":"眨眼", "shy":"害羞", "jump":"跳跃",
         "curious":"好奇", "sleep":"打盹", "think":"思考", "talk":"说话", "oops":"委屈"}
DURATION = dict(happy=1.65, wink=1.32, shy=2.5, jump=1.12, curious=2,
                sleep=3.5, think=2.8, talk=2.4, oops=2.1)
THEMES = {
    "蓝粉炫彩": ("#65cdff","#8283ff","#d58bfa","#ff86b2","#bf9cff","#678dff"),
    "红蓝炫彩": ("#67afff","#5369ed","#ba6ee4","#ff658c","#ff916b","#c584ff"),
    "彩虹": ("#5cc8ff","#9a86ff","#ff83bf","#ffad66","#ffdf68","#54e2bb"),
    "青绿炫彩": ("#4edac7","#5bafff","#678ae8","#74e4cd","#a1f1bc","#50dfca"),
    "桃子汽水": ("#ff92ab","#ffb285","#ffd58f","#ffacaa","#ff80af","#ed8fc7"),
    "晚安月光": ("#8c98eb","#656cc6","#8584dd","#c8a5fa","#baa0ec","#849ff4"),
}


def mix(a, b, k):
    return a + (b-a)*k


def pulse(x):
    return sin(pi*x)**2 if 0 < x < 1 else 0.


POSES.update(peek=(.72,0,-6,3,10,0,.45,3,0,0),
             sulk=(.55,.55,0,-10,10,0,.95,-4,1,0),
             wave=(0,1,9,10,15,3,.6,6,0,0))
DURATION.update(peek=1.45,sulk=4.8,wave=2.3)
MOODS.update(peek="睁眼偷看",sulk="闹别扭",wave="挥爪打招呼")


POSES.update(airborne=(1.16,1.16,0,6,11,15,.56,-3,.35,0),wash=(0,.26,-5,7,10,1,.72,6,0,0),
             stretch=(0,0,9,9,13,15,.5,0,0,0),
             lookdown=(1.07,1.07,0,3,7,5,.38,-5,.5,0),
             pounce=(1.13,1.13,0,9,14,13,.65,2,0,0),
             starwish=(0,0,12,10,16,8,.78,-3,0,0))
DURATION.update(wash=3.2,stretch=2.6,lookdown=2.45,pounce=1.1,starwish=3.8)
MOODS.update(wash="洗洗脸",stretch="伸懒腰",lookdown="探头看看",pounce="扑一下",starwish="接住星星")


DURATION.update(nuzzle=2.25, visit=2.4, tailplay=3.4, daydream=3.6, firefly=3.8)
MOODS.update(nuzzle="蹭蹭",visit="偷偷探头",tailplay="玩尾巴",daydream="发呆",firefly="追光点")
POSES.update(nuzzle=POSES["shy"],visit=POSES["curious"],tailplay=POSES["wink"],
             daydream=(.72,.72,0,3,7,5,.28,4,0,0),firefly=POSES["curious"])

def light_pos(a):
    return 116*sin(3*a), -98+34*cos(4*a)

POSES["drowsy"]=(.28,.28,-4,2,9,9,.34,7,0,0)

POSES.update(hide53=POSES["curious"],gift53=POSES["happy"],party53=POSES["wave"],pout53=(1.04,1.04,0,2,10,0,1,0,1,0))
DURATION.update(hide53=4.4,gift53=4.,party53=4.,pout53=2.6)
MOODS.update(hide53="捉迷藏",gift53="送星星",party53="庆祝",pout53="鼓脸颊")

class Motion:
    side=1
    def __init__(self, seed=None):
        self.mic=False
        self.lip=None
        self.air = self.walk = self.stride = 0
        self.toy = self.perched = False
        self.outfit = "星星发夹"
        self.rng = Random(seed)
        self.time = self.age = self.phase = self.blink = 0.
        self.action = None
        self.mode = "idle"
        self.pose = POSES["idle"]
        self.next_blink = 2.1
        self.next_look = 1.5
        self.look = (0, 0)
        self.x = self.y = self.lift = self.squeeze = self.lean = 0.
        self.idle_until = 0.
        self.next_mood = 7.
        self.idle_mood = "idle"
        self.turn = self.nap = self.paw = 0.

    def play(self, name):
        if name == "jump" and self.action == "jump" and self.age < .88:
            return
        self.action = name
        self.age = 0.
        self.idle_until = 0.
        self.next_mood = self.time + self.rng.uniform(7, 13)

    def step(self, dt, speed=0, gaze=None, task=None, reduced=False):
        dt = max(0., dt)
        self.time += dt
        self.age += dt
        t = self.time
        self.phase = (self.phase + dt*speed*.5) % 360 if speed else 0
        if self.action and self.age >= DURATION[self.action]:
            self.action = None
        if t >= self.next_mood:
            self.idle_mood = self.rng.choice(("curious", "wink", "shy"))
            self.idle_until = t + DURATION[self.idle_mood]
            self.next_mood = t + self.rng.uniform(9, 16)
        idle = self.idle_mood if t < self.idle_until and not reduced else "idle"
        self.mode = task or self.action or idle
        target = POSES[self.mode]
        sulk = self.mode=="sulk" and not reduced
        if sulk:
            a = self.age
            self.turn = max(0,min(1,(a-.48)/.54,(4.24-a)/.64))
            if a>3.6:
                target = POSES["peek" if a<4.3 else "shy"]
        else:
            self.turn = 0.
        rest = self.mode in ("sleep","peek") and not reduced
        self.nap = mix(self.nap,float(rest),1-exp(-dt*5))
        self.paw = pulse(self.age/2.3) if self.mode in ("wave","party53") and not reduced else 0.
        k = 1 - exp(-dt*15)
        if self.mode=="pout53" and self.age>1.85:
            target=(1.09,1.02,0,5,11,0,.7,0,.18,0)
        self.pose = tuple(mix(a,b,k) for a,b in zip(self.pose,target))
        if t >= self.next_look:
            self.look = (self.rng.uniform(-6,6), self.rng.uniform(-3,4))
            self.next_look = t + self.rng.uniform(1.6, 3.6)
        gx, gy = gaze if gaze is not None else self.look
        if self.mode=="firefly" and not reduced:
            x,y=light_pos(self.age)
            gx,gy=x*.12,y*.1
        elif self.mode=="tailplay" and not reduced:
            gx,gy=13,9
        elif self.mode=="daydream":
            gx,gy=-4,-6
        elif self.mode=="lookdown" and not reduced:
            gx,gy=13*sin(3*t),22*pulse(self.age/2.45)
        elif self.mode=="starwish":
            gx,gy=0,-9
        elif self.mode == "think":
            gx, gy = 10*sin(t*3), -10
        elif self.mode == "shy":
            gx, gy = -6, 9
        elif self.mode in ("sleep","peek") or reduced:
            gx, gy = 0, 0
        if self.mode=="pout53" and not reduced:
            if self.age<1.8:
                gx,gy=-self.side*11,-2
            elif self.age<2.42:
                gx,gy=self.side*12,-5
        self.x = mix(self.x, gx, 1-exp(-dt*10))
        self.y = mix(self.y, gy, 1-exp(-dt*10))
        elapsed = t-self.next_blink
        self.blink = pulse(elapsed/.18)
        if elapsed >= .18:
            self.next_blink = t + self.rng.uniform(2.3, 5.8)
        # Anticipation, ballistic flight, landing and a smaller rebound.
        a = self.age
        if self.mode=="pounce" and not reduced:
            self.lift=19*pulse((a-.15)/.5)
            self.squeeze=.07*pulse(a/.16)+.07*pulse((a-.65)/.25)
        elif self.mode == "jump" and not reduced:
            u = max(0., min(1., (a-.16)/.54))
            self.lift = 32*4*u*(1-u) + 5*pulse((a-.80)/.22)
            self.squeeze = .13*pulse(a/.16) - .035*pulse(u) + .14*pulse((a-.70)/.16)
        else:
            self.lift *= exp(-dt*18)
            self.squeeze *= exp(-dt*20)
        tilt=self.pose[7]
        if self.mode=="pout53":
            tilt=-self.side*8*min(1,self.age/.4,max(0,(2.53-self.age)/.75))
        self.lean = mix(self.lean, .0 if reduced else tilt, 1-exp(-dt*12))


def oval(p, x, y, rx, ry, color):
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(color))
    p.drawEllipse(QPointF(x,y), rx, ry)


def stroke(p, path, color, width):
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(QColor(color),width,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
    p.drawPath(path)


def curve(x, y, w, bend):
    path = QPainterPath(QPointF(x-w, y))
    path.quadTo(x, y+2*bend, x+w, y)
    return path


def twinkle(p, x, y, r, color):
    path = QPainterPath(QPointF(x,y-r))
    for dx,dy in ((.74,0),(0,1),(-.74,0),(0,-1)):
        path.quadTo(x,y,x+dx*r,y+dy*r)
    p.fillPath(path,QColor(color))


def face(p, m, reduced):
    left,right,arch,smile,width,opening,blush,_,brow,accent = m.pose
    ink = "#493759"
    p.save()
    pout=m.mode=="pout53" and not reduced
    if pout:
        p.save()
        p.translate(-m.side*116,-111)
        k=min(1,m.age/.19,max(0,(1.92-m.age)/.24))*(1+.085*sin(13*m.age))
        p.scale(k,k)
        p.rotate(-12*m.side)
        for color,size in (("#fff9fa",10),("#f04458",5.5)):
            for i in range(4):
                mark=QPainterPath(QPointF(5,-18))
                mark.quadTo(4,-4,18,-5)
                stroke(p,mark,color,size)
                p.rotate(90)
        p.restore()
    p.translate(m.x,m.y)
    for side, eye in ((-1,left),(1,right)):
        x = side*45
        p.save()
        p.setOpacity(blush)
        if m.mode=="pout53" and not reduced:
            k=min(1,m.age/.28,max(0,(2.4-m.age)/.64))
            oval(p,side*64,18,17+8*k,8+11*k,"#ff91a8")
            oval(p,side*64-6,18-10*k,5*k,2*k,"#ffd6df")
        else:oval(p, side*64, 18, 17, 8, "#ff88ab")
        for i in (-1,0,1):
            p.setPen(QPen(QColor("#ff557e"),2.4,Qt.SolidLine,Qt.RoundCap))
            p.drawLine(QPointF(side*64+i*7-1.5,21),QPointF(side*64+i*7+1.5,15))
        p.restore()
        h = eye*(1-m.blink)
        cy = -9 + (1-h)*3
        # A single Bézier contour collapses into the closed eyelid.
        w = 14-3*h
        if pout:w+=4
        depth = 16*h
        bend = -arch*max(0,1-h)
        shape = QPainterPath(QPointF(x-w,cy))
        control = w*(.34+.66*min(1,h*1.6))
        upper = cy+(bend-depth)*4/3
        lower = cy+(bend+depth)*4/3
        shape.cubicTo(x-control,upper,x+control,upper,x+w,cy)
        shape.cubicTo(x+control,lower,x-control,lower,x-w,cy)
        stroke(p,shape,"#bbffffff",9)
        p.fillPath(shape,QColor(ink))
        stroke(p,shape,ink,5.6)
        if h > .23:
            p.save()
            p.setClipPath(shape, Qt.IntersectClip)
            p.setOpacity(min(1,(h-.23)*2))
            oval(p,x,cy+depth*.93,11,6,"#9779d6")
            oval(p,x-3,cy-depth*.36,4.1,4.1,"white")
            oval(p,x+4,cy+2,1.8,1.8,"#ffeeff")
            p.restore()
        if brow>.03:
            p.save()
            p.setOpacity(brow)
            p.translate(x,-39)
            p.rotate(-side*26 if pout else side*(12 if smile<0 else -7))
            stroke(p,curve(0,0,14 if pout else 10,-1 if pout else -3),ink,4.5)
            p.restore()
    if m.lip is not None and not reduced:
        opening=1+18*m.lip
        width=11+6*m.lip
    elif m.mode=="talk" and not reduced:
        opening *= 1+.7*sin(m.time*23)*cos(m.time*6)
    y = 18
    if pout and m.lip is None:
        line=QPainterPath(QPointF(-14,15))
        line.cubicTo(-14,26,-3,26,0,16)
        line.cubicTo(3,26,14,26,14,15)
        stroke(p,line,"#bbffffff",9)
        stroke(p,line,ink,5)
    else:
        mouth = curve(0,y,width,smile-opening*.42)
        mouth.quadTo(0,y+2*(smile+opening*.67),-width,y)
        stroke(p,mouth,"#bbffffff",9)
        p.fillPath(mouth,QColor("#702f53"))
        stroke(p,mouth,ink,5.5)
        if opening>3:
            p.save()
            p.setClipPath(mouth,Qt.IntersectClip)
            oval(p,0,y+smile+opening*.76,width*.8,opening*.61,"#ff91a4")
            p.restore()
    p.restore()
    if accent>.02:
        p.save()
        p.setOpacity(accent)
        r = 10 if reduced else 10+3*sin(m.time*8)
        twinkle(p,76,-57,r,"#ffbb45")
        twinkle(p,88,-38,r*.56,"#ffaa72")
        twinkle(p,-79,-39,r*.72,"#b799ff")
        p.restore()
    if m.mode == "sleep":
        p.save()
        p.translate(44,-47 if reduced else -48+4*sin(m.time*3))
        for i in range(2):
            z = QPainterPath(QPointF(0,0))
            z.lineTo(11,0)
            z.lineTo(0,10)
            z.lineTo(11,10)
            stroke(p,z,"#9081cd",3.5)
            p.translate(15,-15)
            p.scale(1.18,1.18)
        p.restore()
    if m.mode == "think":
        for i in range(3):
            oval(p,12+i*16,-61,4,4 if reduced else 4+1.7*sin(m.time*6-i),ink)


def cat(p, m, colors, grad, wave, reduced):
    edge = "#62537f"
    light = QColor(colors[0]).lighter(120)
    pink = QColor(colors[3]).lighter(113)
    # A curled tail behind the body. Keep its silhouette inside the canvas.
    p.save()
    p.translate(72,55)
    if m.turn>=.5: p.setOpacity(0)
    p.rotate(0 if reduced else 9*sin(m.time*3)+m.lean)
    if not reduced and m.mode=="pout53" and m.age<1.65:
        u=m.age/1.65
        p.rotate(42*sin(4*pi*u)*sin(pi*u)**.45)
    if not reduced and m.mode=="tailplay":
        p.rotate(38*sin(m.age*6)*pulse(m.age/3.4))
    tail = QPainterPath(QPointF(0,8))
    tail.cubicTo(34,27,75,-7,49,-33)
    tail.cubicTo(40,-43,31,-37,32,-30)
    stroke(p,tail,edge,32)
    stroke(p,tail,light,23)
    oval(p,34,-31,11,11,"#fffaff")
    p.restore()
    for side in (-1,1):
        p.save()
        p.translate(side*63,-55)
        p.scale(side,1)
        flick = 0 if reduced else pulse(((m.time+side*.12)%4.6)/.33)
        p.rotate(6+flick*12+max(0,-m.pose[2])*2+wave*2)
        ear = QPainterPath(QPointF(-45,-27))
        ear.cubicTo(-30,-48,2,-78,14,-72)
        ear.cubicTo(25,-68,34,-22,30,17)
        ear.closeSubpath()
        p.fillPath(ear,light if side<0 else pink)
        stroke(p,ear,edge,5)
        inner=QPainterPath(QPointF(-23,-26))
        inner.quadTo(3,-56,10,-54)
        inner.quadTo(16,-50,16,-10)
        if m.turn<.5:
            p.fillPath(inner,QColor("#ff9eb8"))
        p.restore()
    body = QPainterPath()
    body.moveTo(0,-92)
    body.cubicTo(79,-92,99,-66,104,-2)
    body.cubicTo(120,85,76,100,0,100)
    body.cubicTo(-76,100,-120,85,-104,-2)
    body.cubicTo(-99,-66,-79,-92,0,-92)
    body.closeSubpath()
    p.fillPath(body,grad)
    stroke(p,body,edge,5)
    p.save()
    p.setClipPath(body,Qt.IntersectClip)
    p.translate(0,2)
    p.scale(.932,.904)
    fur=QLinearGradient(0,-90,0,104)
    fur.setColorAt(0,QColor("#ffffff"))
    fur.setColorAt(.62,QColor("#fffafb"))
    fur.setColorAt(1,QColor("#e9e2ff"))
    p.fillPath(body,fur)
    p.restore()
    if m.turn>=.5:
        for i in (-1,0,1):
            oval(p,i*21,-68,7,17-abs(i)*4,"#d8cff9")
        p.save()
        p.translate(0,82)
        p.rotate(12*sin(m.time*7))
        curl=QPainterPath(QPointF(0,0))
        curl.cubicTo(-80,-5,-76,-91,-29,-72)
        curl.cubicTo(-6,-62,-26,-39,-36,-48)
        stroke(p,curl,edge,30)
        stroke(p,curl,light,21)
        oval(p,-36,-48,10,10,"#fffaff")
        p.restore()
        if 2.65<m.age<3.48:
            x=83
            oval(p,x,-7,10,14,edge)
            oval(p,x+3,-12,3,4,"white")
            oval(p,x-10,14,12,5,"#ffa7bf")
        return
    # Forehead markings and whiskers.
    for i in (-1,0,1):
        oval(p,i*15,-78,5,10 if i==0 else 7,"#dbd4fb")
    for side in (-1,1):
        for i in (0,1):
            p.setPen(QPen(QColor(edge),4,Qt.SolidLine,Qt.RoundCap))
            p.drawLine(QPointF(side*88,12+i*11),QPointF(side*111,7+i*22))
        p.save()
        lift = 0 if reduced else m.pose[-1]*(10+7*sin(m.time*8+side))
        if not reduced and m.mode=="tailplay" and side==1:
            reach=pulse(m.age/3.4)*(.5+.5*cos(m.age*6))
            p.translate(46*reach,-39*reach)
        if not reduced and m.mode=="wash" and side==-1:
            lift=83*pulse(m.age/3.2)**.35+11*sin(m.age*11)*pulse(m.age/3.2)
        if not reduced and m.mode=="stretch":
            p.translate(side*24*pulse(m.age/2.6),9*pulse(m.age/2.6))
        if m.air:
            p.translate(side*15*m.air,-15*m.air)
        if m.walk:
            lift += max(0,side*sin(m.stride))*19
            p.translate(-side*m.walk*12*cos(m.stride),0)
        elif m.perched:
            lift -= 10
        if side==1 and m.paw:
            lift += m.paw*61
            p.translate(m.paw*(20+10*sin(m.age*13)),0)
            p.rotate(10*m.paw*sin(m.age*13))
        p.translate(side*47,86-lift+side*wave)
        paw=QPainterPath()
        paw.addRoundedRect(QRectF(-22,-17,44,32),16,16)
        p.fillPath(paw,QColor("#fffaff"))
        stroke(p,paw,edge,4.5)
        for dx in (-5,5):
            p.setPen(QPen(QColor("#b9a5d6"),3,Qt.SolidLine,Qt.RoundCap))
            p.drawLine(QPointF(dx,8),QPointF(dx,13))
        p.restore()
    p.save()
    if m.outfit=="樱桃蝴蝶结":
        p.translate(-69,-72)
        p.rotate(-20)
        for sign in (-1,1):
            p.save()
            p.scale(sign,1)
            loop=QPainterPath(QPointF(0,0))
            loop.cubicTo(33,-38,42,-10,31,11)
            loop.cubicTo(23,23,7,8,0,0)
            p.fillPath(loop,QColor("#ff83a0"))
            stroke(p,loop,edge,4)
            oval(p,24,-6,5,3,"#ffd3d5")
            p.restore()
        oval(p,0,0,11,11,edge)
        oval(p,0,0,7,7,"#ffe392")
        p.restore()
        return
    if m.outfit=="薄荷围巾":
        band=QPainterPath(QPointF(-76,51))
        band.quadTo(0,82,76,51)
        end=QPainterPath(QPointF(20,66))
        end.quadTo(15,90,27+wave*5,102)
        for line in (end,band):
            stroke(p,line,edge,24)
            stroke(p,line,"#62d6be",16)
        oval(p,17,65,12,12,edge)
        oval(p,17,65,8,8,"#ffd973")
        oval(p,14,62,3,3,"white")
        p.restore()
        return
    if m.outfit=="月夜小帽" and not getattr(m,"birthday",False):
        p.translate(-22,-83)
        p.rotate(-10)
        hat=QPainterPath(QPointF(-44,0))
        hat.quadTo(-28,-73,40,-55)
        hat.quadTo(14,-45,39,0)
        hat.closeSubpath()
        p.fillPath(hat,QColor("#7560b9"))
        stroke(p,hat,edge,5)
        oval(p,0,0,53,11,edge)
        oval(p,0,0,48,7,"#b7a2ff")
        oval(p,40,-55,10,10,"#ffdc80")
        oval(p,-6,-27,13,13,"#ffe588")
        oval(p,-1,-31,11,11,"#7560b9")
        p.restore()
        return
    p.translate(-72,-68)
    p.rotate(-14+wave*4)
    star = QPainterPath(QPointF(0,-22))
    for i in range(1,11):
        a = pi*i/5
        r = 12 if i%2 else 22
        star.lineTo(r*sin(a),-r*cos(a))
    star.closeSubpath()
    p.fillPath(star,QColor("#ffdd71"))
    stroke(p,star,edge,4)
    oval(p,-4,-5,4,3,"#fff9cb")
    p.restore()


def draw(p, m, scheme, reduced=False, custom=None, skin="cat"):
    """Painter origin at pet center, 320 logical units across."""
    t = m.time
    wave = 0 if reduced else sin(t*2.35)
    bounce = 0 if reduced or m.action!="happy" else 9*pulse(m.age/.38)+4*pulse((m.age-.38)/.32)
    p.save()
    p.translate(0, 2+3*wave-m.lift-bounce+96*m.squeeze)
    if m.walk:
        p.translate(0,-6*abs(sin(m.stride)))
        p.rotate(3*m.walk+2*sin(m.stride))
    if not reduced and m.mode=="stretch":
        k=pulse(m.age/2.6)
        p.translate(0,-10*k)
        p.scale(1-.035*k,1+.055*k)
    if not reduced and m.mode in ("visit","nuzzle"):
        u=pulse(m.age/DURATION[m.mode])
        rub=sin(8*m.age) if m.mode=="nuzzle" else 0
        p.translate(m.side*u*(19+6*rub),u*(-7+5*rub))
        p.rotate(m.side*u*(10+5*rub))
    if not reduced and m.mode=="firefly":
        p.translate(15*sin(3*m.age),-9*abs(sin(3*m.age)))
    p.rotate(m.lean)
    p.scale(1+.007*wave+.48*m.squeeze, 1-.012*wave-m.squeeze)
    colors = THEMES.get(scheme,THEMES["蓝粉炫彩"])
    grad = QConicalGradient(QPointF(), 45+m.phase)
    for i,c in enumerate(colors+(colors[0],)):
        grad.setColorAt(i/len(colors), QColor(c))
    if skin == "cat":
        p.translate(-7,7)
        p.scale(.88,.88)
        p.translate(0,4*m.nap)
        p.scale(1-.23*sin(pi*m.turn),1)
        cat(p,m,colors,grad,wave,reduced)
        if getattr(m,"birthday",False):
            p.save()
            p.translate(4,-86)
            p.rotate(5)
            edge="#624876"
            cone=QPainterPath(QPointF(-31,0))
            cone.lineTo(0,-58)
            cone.lineTo(31,0)
            cone.closeSubpath()
            p.fillPath(cone,QColor("#ff94b7"))
            stroke(p,cone,edge,4)
            oval(p,0,-58,9,9,edge)
            oval(p,0,-58,5.7,5.7,"#ffdf75")
            oval(p,0,0,35,8,edge)
            oval(p,0,0,31,4.6,"#fff0c5")
            twinkle(p,0,-22,12,"#fff29a")
            p.restore()
        if m.turn>=.5:
            p.restore()
            return
        if m.toy:
            p.save()
            p.translate(129*m.walk,83-abs(sin(m.stride))*26)
            p.rotate(m.walk*m.stride*47)
            oval(p,0,0,23,23,"#62537f")
            oval(p,0,0,19,19,"#ff92b8")
            for off in (-8,0,8):
                thread=QPainterPath(QPointF(-14,off-5))
                thread.quadTo(0,off+8,14,off+2)
                stroke(p,thread,"#ffe2dd",3)
            p.restore()
        if m.mode=="firefly" and not reduced:
            for i in (3,2,1,0):
                x,y=light_pos(m.age-.045*i)
                r=(10-2*i)*pulse(m.age/3.8)**.4
                oval(p,x,y,2*r,2*r,"#55ffcd58")
                oval(p,x,y,r,r,"#fff497")
                oval(p,x,y,r*.55,r*.55,"#ffffff")
        if m.mode=="starwish" and not reduced:
            for i in range(7):
                u=(m.age-i*.31)/1.65
                if 0<u<1:
                    twinkle(p,(-1)**i*(95+28*sin(u*pi)),52-174*u,19*pulse(u)**.5,
                            ("#ffbf47","#ff88b9","#8e84fa")[i%3])
        p.translate(66*m.turn,8*m.nap)
        p.scale(1-.75*m.turn,1)
        p.translate(0,4)
        if custom is None:
            face(p,m,reduced)
        else:
            p.drawPixmap(QRectF(-160,-160,320,320),custom,QRectF(custom.rect()))
        p.restore()
        return
    path = QPainterPath()
    path.addRoundedRect(QRectF(-109,-109,218,218),47,47)
    p.save()
    p.translate(0,4)
    stroke(p,path,"#17453585",22)
    p.restore()
    stroke(p,path,"#aaffffff",21)
    p.setPen(QPen(QBrush(grad),17))
    p.drawPath(path)
    sheen = QLinearGradient(0,-113,0,115)
    sheen.setColorAt(0,QColor("#82ffffff"))
    sheen.setColorAt(.45,QColor("#00ffffff"))
    sheen.setColorAt(1,QColor("#36ffffff"))
    p.setPen(QPen(QBrush(sheen),5))
    p.drawPath(path)
    shine = QPainterPath(QPointF(-96,-90))
    shine.quadTo(-85,-107,-64,-108)
    stroke(p,shine,"#ccffffff",4)
    oval(p,-51,-108,3,2.3,"#ccffffff")
    if custom is None:
        face(p,m,reduced)
    else:
        p.drawPixmap(QRectF(-160,-160,320,320),custom,QRectF(custom.rect()))
    p.restore()

