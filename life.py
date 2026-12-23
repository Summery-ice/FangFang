"""Quiet visits on the current ledge, using the existing attachment tracker."""
from walking import Stroll as Base
from PyQt5.QtGui import QCursor

class Stroll(Base):
    visit=None
    bedtime=False
    next_visit=0
    next_rub=0
    remembered=0

    def stop(self):
        if self.visit and self.pet.motion.action in ("visit","nuzzle"):
            self.pet.motion.play(None)
        self.visit=None
        super().stop()

    def tick(self,now,dt,busy,near):
        p=self.pet
        m=p.motion
        cfg=p._cfg
        idle=now-p.last_touch
        if idle<30: self.bedtime=False
        blocked=(busy or near or p.pokes or p.napping or p.remaining or
                 cfg.get("reduce_motion") or not cfg.get("whims",True))
        social=p.day.phase!="night" and cfg.get("roam",True) and cfg.get("follow_cursor",True) and cfg.get("chase",True)
        hurt=getattr(p,"hurt_until",0)
        if self.visit and (blocked or not social or m.action not in (None,"visit","nuzzle")):
            self.stop()
        if blocked or self.route or self.command or self.request or self.dest is not None:
            return super().tick(now,dt,busy,near)
        if self.visit:
            self.advance(now,dt)
            return
        if m.action: return
        if now<hurt:
            if now>hurt-20 and self.remembered!=hurt:
                self.remembered=hurt
                m.play("oops")
            return
        if p.day.nap-16<=idle<p.day.nap-7 and not self.rested and cfg.get("roam",True):
            self.rested=True
            corner=p.day.corner()
            if corner and cfg.get("leaps",True) and cfg.get("snap",True):
                area=self.screen().availableGeometry()
                upper=corner[0]=="t"
                if (upper and abs(p.y()-area.top())>12) or (not upper and self.edge!="taskbar"):
                    x=area.left()+4 if corner[1]=="l" else area.right()-p.width()-3
                    self.launch(False,(None,x))
                    if upper:self.route+=("upper",)
                    self.next=now+20
                    return
            self.start=self.reference=p.x()
            self.dest=p.day.destination(self.limits(),self.start)
            self.ball=False
            self.elapsed=0
            self.duration=min(7,max(.7,abs(self.dest-self.start)/p.width()/.65))
            self.next=now+20
            return
        if idle>=p.day.nap-7 and not self.bedtime:
            self.bedtime=True
            m.play("wash")
            return
        if idle>=p.day.nap-7: return
        cur=QCursor.pos()
        delta=cur-p.frameGeometry().center()
        w=p.width()
        peek=48<=idle<60 and now>=self.next_visit
        rub=15<=idle<28 and now>=self.next_rub and (p.day.phase=="evening" or p.feeling in ("happy","shy"))
        if social and (peek or rub) and self.screen().geometry().contains(cur) and abs(delta.y())<1.45*w and .85*w<abs(delta.x())<4*w:
            side=1 if delta.x()>0 else -1
            left,right=self.limits()
            goal=p.x()+side*round(abs(delta.x())-.78*w)
            if left<=goal<=right:
                if peek: self.next_visit=now+140
                else: self.next_rub=now+95
                self.visit=("visit" if peek else "nuzzle",p.x(),goal,cur,now+11)
                self.fx=float(p.x())
                self.cursor=cur
                m.side=side
                self.advance(now,dt)
                return
        if cfg.get("roam",True) and now>=self.surprise and idle<p.day.nap-22 and p.day.phase!="night":
            self.surprise=now+m.rng.uniform(38,62)
            choices={"morning":("lookdown","curious","firefly"),"evening":("firefly","tailplay","starwish","wave"),"noon":("daydream","wash","stretch")}
            m.play(m.rng.choice(choices.get(p.day.phase,("daydream","tailplay","firefly","wash","stretch","starwish","lookdown"))))
            return
        super().tick(now,dt,busy,near)

    def advance(self,now,dt):
        p=self.pet
        m=p.motion
        phase,start,goal,cursor,deadline=self.visit
        cur=QCursor.pos()
        left,right=self.limits()
        if (now>=deadline or not left<=goal<=right or abs(p.x()-self.fx)>3
            or (cur-cursor).manhattanLength()>p.width()*.3):
            self.stop()
            self.next=now+4
            return
        if phase=="wait":
            if m.action: return
            phase,goal="return",start
            self.visit=(phase,start,goal,cursor,deadline)
        step=min(.06,dt)*p.width()*.88
        self.fx+=max(-step,min(step,goal-self.fx))
        x=round(self.fx)
        if p.frameGeometry().translated(x-p.x(),0).adjusted(-16,-16,16,16).contains(cur):
            self.stop()
            return
        self.move_x(x)
        if x==goal:
            m.walk=0
            self.next=now+5
            if phase=="visit":
                self.visit=("wait",start,goal,cursor,deadline)
                m.play("visit")
            else:
                self.stop()
                if phase=="nuzzle": m.play("nuzzle")
