"""Local desktop movement and window and taskbar attachment."""
import ctypes
from ctypes import wintypes as wt
import math
from PyQt5.QtGui import QCursor
from PyQt5.QtCore import QPoint, QRect, QTimer, Qt
from PyQt5.QtWidgets import QApplication

user = ctypes.WinDLL("user32")
def bind(name, result, *args):
    fn = getattr(user,name)
    fn.restype=result
    fn.argtypes=args
    return fn
visible=bind("IsWindowVisible",wt.BOOL,wt.HWND)
mini=bind("IsIconic",wt.BOOL,wt.HWND)
maxi=bind("IsZoomed",wt.BOOL,wt.HWND)
rect=bind("GetWindowRect",wt.BOOL,wt.HWND,ctypes.POINTER(wt.RECT))

below=bind("GetWindow",wt.HWND,wt.HWND,wt.UINT)

def bounds(hwnd, screen):
    r=wt.RECT()
    if not hwnd or not visible(hwnd) or mini(hwnd) or maxi(hwnd) or not rect(hwnd,ctypes.byref(r)):
        return None
    origin=screen.geometry().topLeft()
    scale=screen.devicePixelRatio()
    return QRect(origin.x()+round((r.left-origin.x())/scale),origin.y()+round((r.top-origin.y())/scale),
                 round((r.right-r.left)/scale),round((r.bottom-r.top)/scale))

hit=bind("WindowFromPoint",wt.HWND,wt.POINT)
ancestor=bind("GetAncestor",wt.HWND,wt.HWND,wt.UINT)

class Stroll:
    def __init__(self,pet,now):
        self.pet=pet
        self.next=now+8
        self.dest=None
        self.anchor=None
        self.edge=None
        self.tracker=QTimer(pet)
        self.tracker.setTimerType(Qt.PreciseTimer)
        self.tracker.setInterval(8)
        self.tracker.timeout.connect(self.follow)
        self.request=False
        self.step=0
        self.ball=False
        self.route=None
        self.command=None
        self.cursor=QCursor.pos()
        self.chase_after=now+10
        self.surprise=now+35
        self.rested=False
        self.manual=False

    def stop(self):
        self.route=None
        self.command=None
        self.pet.motion.air=0
        self.request=False
        self.manual=False
        self.dest=None
        self.pet.motion.walk=0
        self.pet.motion.toy=False

    def release(self):
        self.tracker.stop()
        self.anchor=None
        self.edge=None
        self.pet.motion.perched=False
        self.stop()

    def screen(self):
        return QApplication.screenAt(self.pet.frameGeometry().center()) or QApplication.primaryScreen()

    def pin_taskbar(self):
        self.release()
        self.request=False
        self.edge="taskbar"
        self.anchor=(None,self.pet.x())
        self.follow()
        self.tracker.start(250)

    def attach(self):
        self.release()
        p=self.pet
        screen=self.screen()
        area=screen.availableGeometry()
        foot=p.y()+round(p.height()*.82)
        cx=p.frameGeometry().center().x()
        tolerance=max(32,min(55,round(p.height()*.20)))
        gap=area.bottom()+1-foot
        if gap<=tolerance and foot<=screen.geometry().bottom()+tolerance:
            self.pin_taskbar()
            return True
        # Query z-order only on drop. A bottom edge can be hidden by our own body.
        hwnd=int(p.winId())
        seen={hwnd}
        for _ in range(256):
            hwnd=below(hwnd,2)
            if not hwnd or hwnd in seen: break
            seen.add(hwnd)
            r=bounds(hwnd,screen)
            if not r or r.width()<p.width() or r.height()<80 or not r.left()<=cx<=r.right():
                continue
            edges=[(abs(r.top()-foot),"top"),(abs(r.bottom()+1-foot),"bottom")]
            dist,side=min(edges)
            if dist<=tolerance:
                self.edge=side
                self.anchor=(hwnd,max(0,min(p.x()-r.x(),r.width()-p.width())))
                self.follow()
                if self.anchor: self.tracker.start(8)
                return bool(self.anchor)
            if r.top()<foot<r.bottom(): break
        return False

    def follow(self):
        if not self.anchor: return
        p=self.pet
        hwnd,dx=self.anchor
        screen=self.screen()
        if self.edge=="taskbar":
            area=screen.availableGeometry()
            target=QPoint(max(area.left(),min(dx,area.right()+1-p.width())),
                          max(area.top(),area.bottom()+1-round(p.height()*.82)))
            p.motion.perched=True
            if p.pos()!=target:
                p.move(target)
                p._place_chrome()
            return
        r=bounds(hwnd,screen)
        if not r:
            self.release()
            return
        # Keep the original horizontal offset, even when the host is temporarily squeezed.
        x=r.x()+min(dx,max(0,r.width()-p.width()))
        other=QApplication.screenAt(QPoint(x+p.width()//2,r.bottom() if self.edge=="bottom" else r.top()))
        if other and other!=screen:
            screen=other
            r=bounds(hwnd,screen)
            if not r: return
            x=r.x()+min(dx,max(0,r.width()-p.width()))
        area=screen.availableGeometry()
        y=(r.bottom()+1 if self.edge=="bottom" else r.top())-round(p.height()*.82)
        target=QPoint(max(area.left(),min(x,area.right()-p.width()+1)),
                      max(area.top(),min(y,area.bottom()+1-round(p.height()*.875))))
        p.motion.perched=True
        if p.pos()!=target:
            p.move(target)
            p._place_chrome()

    def landing(self):
        p=self.pet
        screen=self.screen()
        area=screen.availableGeometry()
        scale=screen.devicePixelRatio()
        origin=screen.geometry().topLeft()
        own=int(p.winId())
        hwnd=own
        seen={own}
        choices=[]
        for _ in range(96):
            hwnd=below(hwnd,2)
            if not hwnd or hwnd in seen: break
            seen.add(hwnd)
            if self.anchor and hwnd==self.anchor[0]: continue
            r=bounds(hwnd,screen)
            if not r or r.height()<100 or r.width()<p.width()+20: continue
            y=r.top()-round(.82*p.height())
            if y<area.top() or r.top()>area.bottom()-50: continue
            lo=max(area.left(),r.left())+8
            hi=min(area.right(),r.right())-p.width()-8
            if hi<lo: continue
            for x in (max(lo,min(hi,p.x())),lo,hi):
                def exposed(px):
                    pt=wt.POINT(origin.x()+round((px-origin.x())*scale),
                                origin.y()+round((r.top()+15-origin.y())*scale))
                    return ancestor(hit(pt),2)==hwnd
                if all(exposed(x+int(p.width()*k)) for k in (.26,.5,.74)):
                    choices.append((math.hypot(x-p.x(),y-p.y()),hwnd,x-r.left()))
                    break
            if len(choices)>=4: break
        if choices:
            _,hwnd,dx=min(choices)
            return (hwnd,dx)

    def launch(self,window,goal=None):
        p=self.pet
        area=self.screen().availableGeometry()
        if window and not goal: goal=self.landing()
        if window and not goal:
            p._notice("没找到露出的窗沿，试试把窗口往下挪一点。")
            return False
        if not goal:
            x=max(area.left(),min(p.x(),area.right()-p.width()+1))
            goal=(None,x)
        self.release()
        self.route=("leap",goal)
        self.origin=p.pos()
        self.elapsed=0
        self.duration=.82
        self.request=False
        p.motion.play(None)
        return True

    def leap(self,dt):
        p=self.pet
        upper=len(self.route)>2 and self.route[2]=="upper"
        hwnd,dx=self.route[1]
        screen=self.screen()
        area=screen.availableGeometry()
        r=bounds(hwnd,screen) if hwnd else None
        foot=round(p.height()*.82)
        if hwnd and (not r or r.width()<p.width() or r.y()-foot<area.top() or
                     r.top()>area.bottom() or not r.intersects(area)):
            self.launch(False)
            return
        x=r.x()+min(dx,r.width()-p.width()) if r else dx
        y=area.top()+4 if upper else (r.top() if r else area.bottom()+1)-foot
        x=max(area.left(),min(x,area.right()-p.width()+1))
        self.elapsed+=min(dt,.05)
        u=min(1,self.elapsed/self.duration)
        a=self.origin
        arc=min(p.height()*.65,max(0,min(a.y(),y)-area.top()))
        # Constant downward acceleration; the apex stays inside the work area.
        height=(math.sqrt(max(0,a.y()-min(a.y(),y)+arc))+math.sqrt(max(0,y-min(a.y(),y)+arc)))**2
        p.move(round(a.x()+(x-a.x())*u),max(area.top(),round(a.y()+(y-a.y())*u-height*u*(1-u))))
        p.motion.air=math.sin(math.pi*u)
        if u>=1:
            self.stop()
            if hwnd:
                self.anchor=(hwnd,dx)
                self.edge="top"
                self.follow()
                if self.anchor: self.tracker.start(8)
            elif not upper: self.pin_taskbar()
            p.motion.play("lookdown" if hwnd else "wink")

    def move_x(self,x):
        p=self.pet
        m=p.motion
        dx=x-p.x()
        if not dx: return
        self.step+=abs(dx)*math.pi*2/(p.width()*.48)
        m.stride=self.step
        m.walk=1 if dx>0 else -1
        if self.anchor:
            hwnd,offset=self.anchor
            self.anchor=(hwnd,x if not hwnd else offset+dx)
            self.follow()
        else: p.move(x,p.y())

    def limits(self):
        p=self.pet
        area=self.screen().availableGeometry()
        left,right=area.left()+4,area.right()-p.width()-3
        if self.anchor and self.anchor[0]:
            r=bounds(self.anchor[0],self.screen())
            if not r: return p.x(),p.x()
            left=max(left,r.left())
            right=min(right,r.right()-p.width()+1)
        return left,right

    def tick(self,now,dt,busy,near):
        p=self.pet
        m=p.motion
        cur=QCursor.pos()
        moved=(cur-self.cursor).manhattanLength()
        self.cursor=cur
        if busy or p.pokes or p.napping or p._cfg.get("reduce_motion") or p.remaining:
            if self.route and self.route[0]=="leap" and not (p._dragging or p._press_pos or p._cfg.get("reduce_motion")):
                self.leap(dt)
                return
            if self.route or self.dest is not None: self.stop()
            self.next=max(self.next,now+3)
            return
        if self.route and self.route[0]=="leap":
            self.leap(dt)
            return
        if m.action:
            if m.walk: self.stop()
            return
        if self.command:
            self.request=False
            cmd=self.command
            self.command=None
            self.next=now+18
            if cmd=="chase":
                self.route=("chase",now+5)
                self.chase_after=now+60
                self.fx=float(p.x())
            else:
                self.launch(cmd=="window")
                return
        roam=p._cfg.get("roam",True)
        if self.route and self.route[0]=="chase":
            dx=cur.x()-p.frameGeometry().center().x()
            if now>=self.route[1] or abs(dx)<p.width()*.68 or not self.screen().geometry().contains(cur):
                self.stop()
                m.play("pounce")
                return
            l,r=self.limits()
            self.fx+=math.copysign(min(abs(dx),dt*p.width()*1.35),dx)
            self.move_x(round(max(l,min(r,self.fx))))
            return
        if not near: self.manual=False
        if near and not (self.request or self.manual):
            self.stop()
            self.next=max(self.next,now+2)
            return
        idle=now-p.last_touch
        if idle<30: self.rested=False
        if self.dest is None:
            if not self.request:
                if (roam and not (p.day.corner() or "b").startswith("t") and idle>=p.day.nap-22 and not self.rested and self.edge!="taskbar" and
                        p._cfg.get("leaps",True) and p._cfg.get("snap",True)):
                    self.launch(False)
                    self.next=now+6
                    return
                if not roam: return
                if p.day.phase=="night" and idle<p.day.nap-22:return
                if now>=self.surprise:
                    self.surprise=now+m.rng.uniform(45,90)
                    m.play(m.rng.choice(("wash","stretch","starwish","lookdown")))
                    return
                if (p._cfg.get("chase",True) and p._cfg.get("follow_cursor",True) and now>self.chase_after
                    and moved>5 and abs(cur.y()-p.frameGeometry().center().y())<p.height()
                    and p.width()<abs(cur.x()-p.frameGeometry().center().x())<p.width()*3):
                    self.command="chase"
                    return
                if idle>=p.day.nap-16 and not self.rested and self.edge=="taskbar":
                    self.rested=True
                elif now<self.next: return
                self.next=now+m.rng.uniform(18,28)*p.day.pace
                if p._cfg.get("leaps",True) and p._cfg.get("snap",True):
                    if not self.anchor and m.rng.random()<.52:
                        self.launch(False)
                        return
                    if self.edge=="taskbar" and idle<62 and m.rng.random()<.5:
                        goal=self.landing()
                        if goal:
                            self.launch(True,goal)
                            return
                    if self.edge in ("top","bottom") and idle>=60:
                        self.launch(False)
                        return
            self.manual=self.request and near
            self.ball=self.ball if self.request else m.rng.random()<.3
            self.request=False
            left,right=self.limits()
            self.next=now+m.rng.uniform(18,28)*p.day.pace
            if right-left<32:
                self.next=now+15
                m.play("lookdown")
                return
            self.start=p.x()
            choices=[x for x in (left,right) if abs(x-self.start)>p.width()*.65]
            edge=m.rng.choice(choices or [left,right])
            self.dest=max(left,min(right,self.start+math.copysign(min(abs(edge-self.start),m.rng.uniform(1,2)*p.width()),edge-self.start)))
            if self.rested and idle>=p.day.nap-16 and self.edge=="taskbar":
                self.dest=p.day.destination((left,right),self.start)
                self.ball=False
            self.elapsed=0
            self.duration=min(9,max(.7,abs(self.dest-self.start)/(p.width()*(.78 if self.ball else .44))))
            self.reference=p.x()
        if self.anchor and abs(p.x()-self.reference)>2:
            self.stop()
            return
        self.elapsed+=min(dt,.06)
        u=min(1,self.elapsed/self.duration)
        x=round(self.start+(self.dest-self.start)*u*u*(3-2*u))
        self.move_x(x)
        self.reference=p.x()
        m.toy=self.ball and bool(m.walk)
        if u>=1:
            self.stop()
            m.play("stretch" if self.rested else ("happy" if self.ball else m.rng.choice(("wink","wash","lookdown"))))
