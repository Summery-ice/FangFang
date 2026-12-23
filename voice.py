"""Chinese speech output and optional local command recognition."""
import random
import base64,io,os,re,time,wave
from array import array
from PyQt5.QtCore import QProcess,QTimer,QBuffer,QIODevice
from PyQt5.QtWidgets import QMessageBox
from PyQt5.QtMultimedia import QAudioOutput,QAudioFormat,QAudio

def decode_audio(data):
    with wave.open(io.BytesIO(base64.b64decode(data))) as wav:
        rate=wav.getframerate()
        if wav.getnchannels()!=1 or wav.getsampwidth()!=2: raise ValueError()
        raw=wav.readframes(wav.getnframes())
    samples=array('h',raw)
    stride=rate//50
    levels=[sum(abs(v) for v in samples[i:i+stride])/stride for i in range(0,len(samples),stride)]
    peak=max(500,max(levels))
    return rate,raw,[min(1,max(0,(v-50)/(peak*.48))**.55) for v in levels]

class Voice:
    def __init__(self,p,folder,save):
        self.p=p
        self.save=save
        self.path=os.path.join(folder,'Voice5.exe')
        self.job=self.audio=self.buf=None
        self.awake=0
        self.once=False
        self.deadline=0
        self.resume=QTimer(p)
        self.resume.setSingleShot(True)
        self.resume.timeout.connect(self.listen)
        menu=p.menu.addMenu("声音与唤醒")
        self.pack=os.path.join(folder,"sweet01")
        self.cooldown=0.  # Ambient lines only
        self.playing_scene=None
        self.groups={}
        self.bags={}
        self.last_clip={}
        self.events=menu.addAction("糯铃 · 软糯清甜 01")
        self.events.setCheckable(True)
        self.events.setChecked(bool(p._cfg.get("sweet01",True)))
        self.events.triggered.connect(self.switch_pack)
        preview=menu.addMenu("试听糯铃的声音")
        for key,label in [("welcome","你回来啦"),("shy","摸摸耳朵"),("jump","跳一下"),("sulk","闹别扭"),("sleep","打盹"),("starwish","接住星星"),("rest","专注结束"),("original","原始试听 · 01")]:
            if os.path.isfile(os.path.join(self.pack,key+".wav")):
                clips=[key]+[key+"_"+str(i) for i in (2,3) if os.path.isfile(os.path.join(self.pack,key+"_"+str(i)+".wav"))]
                self.groups[key]=clips
                if len(clips)==1:
                    preview.addAction(label).triggered.connect(lambda _,k=key:self.scene(k,True))
                else:
                    options=preview.addMenu(label)
                    for i,clip in enumerate(clips):
                        options.addAction("%s · %d"%(label,i+1)).triggered.connect(lambda _,k=clip:self.scene(k,True))
        volume=menu.addMenu("音量")
        self.volumes={}
        for amount in (20,40,65,85,100):
            act=volume.addAction(str(amount)+"%")
            act.setCheckable(True)
            act.setChecked(amount==p._cfg.get("voice_volume",40))
            act.triggered.connect(lambda _,v=amount:self.volume(v))
            self.volumes[amount]=act
        menu.addAction("停止播放",self.silence)
        menu.addSeparator()
        self.enabled=menu.addAction("用系统声音朗读聊天回复")
        self.enabled.setCheckable(True)
        self.enabled.setChecked(bool(p._cfg.get("read_aloud",False)))
        self.enabled.triggered.connect(self.toggle)
        menu.addAction("试听系统声音",self.preview)
        choices=menu.addMenu("系统音色")
        self.names={}
        for name in ("Yaoyao","Huihui","Kangkang"):
            act=choices.addAction(name)
            act.setCheckable(True)
            act.setChecked(name==p._cfg.get("speaker","Yaoyao"))
            act.triggered.connect(lambda _,n=name:self.choose(n))
            self.names[name]=act
        menu.addSeparator()
        menu.addAction("听一次口令…",self.single)
        self.wake=menu.addAction("语音唤醒 · 仅本次运行")
        self.wake.setCheckable(True)
        self.wake.triggered.connect(self.switch)
        menu.addAction("查看口令",self.help)
        self.indicator=p.menu.addAction("正在听 · 点击关闭麦克风",self.disable)
        self.indicator.setVisible(False)

    def volume(self,value):
        for v,act in self.volumes.items(): act.setChecked(v==value)
        self.p._cfg["voice_volume"]=value
        if self.audio: self.audio.setVolume(value/100)
        if not self.save(self.p._cfg):self.p._notice("音量未保存")

    def switch_pack(self,value):
        self.p._cfg["sweet01"]=value
        if not self.save(self.p._cfg):self.p._notice("声音设置未保存")
        if value:self.scene("welcome",True)
        else:self.silence()

    def pick(self,key):
        clips=self.groups.get(key,[key])
        if len(clips)==1:return key
        if not self.bags.get(key):
            bag=clips.copy()
            random.shuffle(bag)
            if bag[-1]==self.last_clip.get(key):
                bag[0],bag[-1]=bag[-1],bag[0]
            self.bags[key]=bag
        chosen=self.bags[key].pop()
        self.last_clip[key]=chosen
        return chosen

    def scene(self,key,preview=False):
        p=self.p
        if not p.isVisible():return False
        direct=key in ("jump","shy","sulk")
        if not preview:
            # Explicit gestures may replace a passive line, never speech or another gesture.
            replaceable=direct and self.playing_scene in ("welcome","sleep","starwish")
            if (not self.events.isChecked() or self.job or (self.audio and not replaceable)
                or self.once or self.wake.isChecked()
                or p._pending or (p.remaining and key!="rest") or not 8<=time.localtime().tm_hour<23
                or (not direct and key!="rest" and time.monotonic()<self.cooldown)):return False
        try:
            clip=key if preview else self.pick(key)
            with open(os.path.join(self.pack,clip+".wav"),"rb") as f:
                data=f.read()
            self.silence()
            self.play(base64.b64encode(data))
            self.playing_scene="preview" if preview else key
            if not preview:
                delay=90 if key in ("sleep","starwish") else 7
                self.cooldown=max(self.cooldown,time.monotonic()+delay)
            return True
        except Exception:
            self.silence()
            if preview:p._notice("这段声音暂时无法播放")
            return False

    def help(self):
        QMessageBox.information(self.p,"糯铃 · 语音口令",
            "开启唤醒后，先说「糯铃」，等她回应再说一句口令。听一次口令可直接说。\n\n跳一下、去散步、追毛线球、跳到窗沿、回到任务栏、洗洗脸、伸懒腰、早上好、晚安、陪陪我、我好累、我好开心、好可爱、安静。\n\n口令由 Windows 本地识别，不录音到文件，不发给聊天接口。隐藏或退出会关闭麦克风。")

    def toggle(self,value):
        self.p._cfg["read_aloud"]=value
        if not self.save(self.p._cfg): self.p._notice("声音设置未保存")
        if value: self.preview()
        else: self.silence()

    def choose(self,name):
        for key,act in self.names.items(): act.setChecked(key==name)
        self.p._cfg["speaker"]=name
        if not self.save(self.p._cfg): self.p._notice("音色未保存")
        self.preview()

    def preview(self):
        self.say("你好呀，我是糯铃。今天也给我留个窗边的位置，好不好？",True)

    def kill(self):
        self.playing_scene=None
        j,self.job=self.job,None
        if j:
            j.kill()
            j.waitForFinished(400)
            j.deleteLater()
        if self.audio:
            self.audio.stop()
            self.audio.deleteLater()
            self.audio=None
        if self.buf:
            self.buf.close()
            self.buf.deleteLater()
            self.buf=None
        self.p.motion.lip=None
        self.resume.stop()

    def silence(self):
        self.kill()
        self.once=False
        self.status()
        if self.wake.isChecked(): self.resume.start(500)

    def disable(self):
        self.wake.setChecked(False)
        self.awake=0
        self.silence()

    def status(self):
        active=self.wake.isChecked() or self.once
        self.indicator.setVisible(active)
        self.wake.setText("关闭语音唤醒" if self.wake.isChecked() else "语音唤醒 · 仅本次运行")
        self.p.tray.setToolTip(self.p.windowTitle()+(" · 麦克风已启用" if active else ""))
        self.p.motion.mic=active

    def switch(self,on):
        if not on:
            self.disable()
            return
        if QMessageBox.question(self.p,"开启语音唤醒？","将持续使用麦克风，在本机识别「糯铃」和固定口令，直到关闭、隐藏或退出。不会保存录音。现在开启吗？",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            self.wake.setChecked(False)
            return
        self.kill()
        self.once=False
        self.status()
        self.listen()

    def single(self):
        if QMessageBox.question(self.p,"听一次口令","打开麦克风听一句本地口令，例如「跳一下」。等待约 7 秒无声音后停止。",QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
            return
        self.kill()
        self.once=True
        self.status()
        self.listen()

    def listen(self):
        if not (self.wake.isChecked() or self.once) or self.job or self.audio: return
        if not self.p.isVisible():
            self.disable()
            return
        self.run("listen")

    def run(self,mode,text=""):
        j=QProcess(self.p)
        self.job=j
        j.finished.connect(lambda code,status:self.finished(j,mode,code))
        j.errorOccurred.connect(lambda err:self.finished(j,mode,1) if err==QProcess.FailedToStart else None)
        j.start(self.path,[mode,self.p._cfg.get("speaker","Yaoyao")])
        if text:
            j.write(base64.b64encode(text.encode("utf8"))+b"\n")
            j.closeWriteChannel()
        watchdog=QTimer(j)
        watchdog.setSingleShot(True)
        watchdog.timeout.connect(j.kill)
        watchdog.start(20000)

    def say(self,text,force=False):
        if not force and not self.enabled.isChecked(): return
        clean=re.sub(r'https?://\S+|`{3}[\s\S]*?`{3}|[\U00010000-\U0010ffff*#_`]',' ',text).strip()[:240]
        if not clean or not self.p.isVisible(): return
        self.kill()
        self.once=False
        self.status()
        self.run("say",clean)

    def finished(self,j,mode,code):
        if j is not self.job:return
        self.job=None
        data=bytes(j.readAllStandardOutput()).strip()
        j.deleteLater()
        try:
            if code or not data: raise ValueError()
            if mode=="say":
                self.play(data)
                return
            direct=self.once
            self.once=False
            self.status()
            if data==b"NONE":
                if direct:self.p._notice("没听清，可以再试一次。")
            else:
                words=base64.b64decode(data).decode("utf8")
                self.handle(words,direct)
            if self.wake.isChecked() and not self.job: self.resume.start(150)
        except Exception:
            self.disable()
            self.p._notice("请检查中文语音包和声音输出设备" if mode=="say" else "请检查麦克风权限和 Windows 中文语音识别")

    def handle(self,words,direct=False):
        p=self.p
        if words in ("糯铃","小糯铃","糯铃你好"):
            self.awake=time.monotonic()+12
            p._set_state("wink")
            p._notice("我在呀，想玩什么？")
            self.say("我在呀，想玩什么？",True)
            return
        if not direct and time.monotonic()>self.awake:return
        self.awake=0
        if words=="安静":
            self.disable()
            p._notice("麦克风已关闭")
            return
        if p._pending or p._dragging:return
        if words in ("跳到窗沿","回到任务栏"):
            p.adventure("window" if words=="跳到窗沿" else "bar")
            return
        if words in ("去散步","追毛线球"):
            p.go(words=="追毛线球")
            return
        actions={"跳一下":("jump","看我跳！"),"洗洗脸":("wash","洗洗小脸。"),"伸懒腰":("stretch","让我伸个懒腰。"),
            "早上好":("wave","早呀，今天也见到你啦！"),"晚安":("sleep","晚安，做个好梦。"),
            "陪陪我":("wink","我在这里，陪你坐一会儿。"),"我好累":("lookdown","辛苦啦，先歇一小会儿吧。"),
            "我好开心":("starwish","那我也跟着开心啦！"),"好可爱":("shy","哎呀，我会害羞的。")}
        if words in actions:
            action,line=actions[words]
            p.walker.stop()
            p._set_state(action)
            p._notice(line)
            self.say(line,True)

    def play(self,data):
        rate,raw,self.levels=decode_audio(data)
        fmt=QAudioFormat()
        fmt.setSampleRate(rate)
        fmt.setChannelCount(1)
        fmt.setSampleSize(16)
        fmt.setCodec("audio/pcm")
        fmt.setSampleType(QAudioFormat.SignedInt)
        fmt.setByteOrder(QAudioFormat.LittleEndian)
        self.buf=QBuffer(self.p)
        self.buf.setData(raw)
        self.buf.open(QIODevice.ReadOnly)
        self.audio=QAudioOutput(fmt,self.p)
        self.audio.setVolume(self.p._cfg.get("voice_volume",40)/100)
        self.audio.setBufferSize(rate//5)
        self.deadline=time.monotonic()+len(self.levels)/50+3
        self.audio.start(self.buf)

    def tick(self):
        if not self.audio:return
        if self.audio.error() not in (QAudio.NoError,QAudio.UnderrunError):
            self.silence()
            self.p._notice("暂时找不到可用的声音输出设备")
            return
        if self.audio.state() in (QAudio.IdleState,QAudio.StoppedState) or time.monotonic()>self.deadline:
            self.silence()
            return
        i=max(0,int(self.audio.processedUSecs()//20000))
        self.p.motion.lip=self.levels[i] if i<len(self.levels) else 0.
