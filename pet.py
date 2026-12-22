# -*- coding: utf-8 -*-
"""
方方 · 镂空流彩透明桌宠
- 透明置顶无边框窗口，鼠标拖拽移动
- 单击聊天、双击跳跃、长按害羞。打包和素材说明见 README。
"""
import sys
import os
import json
import time
import math
import random
import colorsys
import threading
import tempfile
from urllib.parse import urlsplit
from PyQt5.QtGui import QConicalGradient
from PyQt5.QtWidgets import QTabWidget, QMessageBox

from PyQt5.QtCore import (Qt, QTimer, QSize, QPoint, QPointF, QRect, QRectF,
                          pyqtSignal, QObject)
from PyQt5.QtGui import (QPixmap, QPainter, QPainterPath, QColor, QFont,
                         QIcon, QPen)
from PyQt5.QtWidgets import (QApplication, QWidget, QMenu, QSystemTrayIcon,
                             QDialog, QVBoxLayout, QHBoxLayout, QFormLayout,
                             QLineEdit, QTextEdit, QPushButton, QSpinBox,
                             QLabel, QDialogButtonBox, QComboBox, QSlider)

APP_NAME = "方方"
CONFIG_NAME = "config.json"
TICK_MS = 60   # 动画帧间隔(ms)


def app_base():
    """exe 运行时用 exe 所在目录(放 config/自定义帧)，源码运行用脚本目录"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def res_base():
    """内置帧资源目录：PyInstaller --onefile 时为解包临时目录"""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", app_base())
    return os.path.dirname(os.path.abspath(__file__))


CONFIG_PATH = os.path.join(app_base(), CONFIG_NAME)
LOG_PATH = os.path.join(app_base(), "pet.log")

# ---- 方方矢量框参数(与 prep.py 保持同步) ----
S = 320          # 素材画布
H = 118          # 外框半宽
RAD = 30         # 圆角半径
FRAME_W = 16     # 边框粗细
TICK_DEFAULT = 60

# ---- 流彩配色方案：色相 key stop 序列 ----
PALETTES = {
    "蓝粉炫彩": [225, 280, 330],
    "红蓝炫彩": [355, 300, 250],
    "彩虹": [0, 60, 120, 180, 240, 300],
    "青绿炫彩": [155, 195, 260],
}
FLOW_MAX = 3.0    # 最大流速(度/帧)

# ---- 各动作逐帧 (缩放, 纵向偏移)；待机保持 1.00 静止不闪烁 ----
ACTION_SCALES = {
    "idle":  [(1.00, 0), (1.00, 0), (1.00, 0), (1.00, 0)],
    "happy": [(1.08, 0), (1.14, 0), (1.08, 0), (1.12, 0)],
    "jump":  [(0.93, -16), (0.95, -28), (1.03, -54), (1.10, -64),
              (1.04, -46), (0.98, -18), (0.93, -5)],
    "shy":   [(1.02, 0), (0.97, 0)],
}
IDLE_PERIOD = 30.0      # 待机表情周期(秒)：每 30s 平滑切换到下一个表情
IDLE_TRANS = 3.5        # 过渡渐变时长(秒)：线条数值插值，非图片闪切
ACTION_FRAME_DT = 150   # 动作帧间隔(ms)：动作播放放缓，便于看清
ACTION_HOLD = {         # 动作播完后最后一帧的停留时长(ms)
    "happy": 2000,      # 开心：蹦跳后定格微笑 2s
    "jump": 1200,       # 跳跃：落地后停留 1.2s
    "shy": 3500,        # 害羞：红晕表情停留 3.5s
}
HOLD_PRESS_MS = 850     # 长按触发害羞的按住时长(ms)
SETTLE_MS = 350         # 动作定格结束前回到待机位的平滑时长(ms)
BLINK_EVERY = (5500, 9500)   # 眨眼事件间隔(ms)范围
BLINK_DUR = 500              # 眨眼事件时长(ms)
BLINK_EYE = {"dot": 0.0, "line": 1.0, "arc": 0.0}

# ---- 待机表情序列（颜文字极简系：眼=弧线，嘴=微笑弧；无眼球无色块）----
# eye.arc>0 上弯(^)，<0 下弯(⌒)；mouth.down = 微笑弧度
IDLE_FACE_CYCLE = [
    ({"dot": 0.0, "line": 0.0, "arc": 0.55}, {"down": 0.85}),   # ( ＾▽＾) 温和微笑
    ({"dot": 0.0, "line": 0.0, "arc": 0.95}, {"down": 1.15}),   # (＾▽＾) 开心
    ({"dot": 0.0, "line": 0.0, "arc": 0.30}, {"down": 0.55}),   # (´▽`) 慵懒浅笑
    ({"dot": 0.0, "line": 0.0, "arc": -0.60}, {"down": 1.0}),   # (⌒▽⌒) 软萌讨好
]
INK_PINK = QColor(250, 105, 148)


def hue_for_stops(stops, t):
    n = len(stops)
    x = t * n
    i = int(x) % n
    j = (i + 1) % n
    f = x - int(x)
    h1, h2 = stops[i], stops[j]
    d = ((h2 - h1 + 180) % 360) - 180
    return (h1 + d * f) % 360


def hsv_color(h, s=0.80, v=0.98):
    r, g, b = colorsys.hsv_to_rgb(h / 360, s, v)
    return QColor(int(r * 255), int(g * 255), int(b * 255))


def log(*a):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("[%s] %s\n" % (time.strftime("%H:%M:%S"),
                                   " ".join(str(x) for x in a)))
    except Exception:
        pass


def _exc_hook(tp, val, tb):
    import traceback
    log("EXCEPTION", "".join(traceback.format_exception(tp, val, tb)))
    sys.__excepthook__(tp, val, tb)


sys.excepthook = _exc_hook

# ---------------------------------------------------------------- 配置
DEFAULT_CONFIG = {
    "api_url": "https://api.deepseek.com/v1",
    "api_key": "",
    "model": "deepseek-chat",
    "system_prompt": ("你是方方，一个精致镂空的正方形小精灵，边框闪着流彩的光。"
                      "性格软萌温柔，回答要简短治愈、语气软软的，控制在40字以内，可以带可爱的emoji。"),
    "pet_size": 220,
    "color_scheme": "蓝粉炫彩",
    "flow_speed": 0,      # 0-100 流动速度档位(0=静止)
    "auto_chat_sec": 0,   # 自言自语间隔（秒），0=关闭
    "pos": None,
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        data = {}
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
        # 旧版 auto_chat_min(分钟) → auto_chat_sec(秒) 迁移(基于文件原始数据判定)
        if "auto_chat_min" in data and "auto_chat_sec" not in data:
            data["auto_chat_sec"] = max(0, int(data.pop("auto_chat_min"))) * 60
        for key, low, high in (("flow_speed", 0, 100), ("pet_size", 100, 500),
                               ("auto_chat_sec", 0, 3600)):
            try:
                data[key] = min(high, max(low, int(data.get(key, cfg[key]))))
            except (ValueError, TypeError, OverflowError):
                data.pop(key, None)
        for key, default in cfg.items():
            if isinstance(default, str) and not isinstance(data.get(key), str):
                data.pop(key, None)
        cfg.update(data)
    except Exception as e:
        log("加载配置失败", e)
    return cfg


def save_config(cfg):
    temp = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf8", delete=False,
                                         dir=os.path.dirname(CONFIG_PATH)) as f:
            temp = f.name
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(temp, CONFIG_PATH)
        return True
    except (OSError, ValueError, TypeError) as exc:
        log("保存设置失败", type(exc).__name__)
        if temp:
            try:
                os.unlink(temp)
            except OSError:
                pass
        return False


def work_area(rect):
    screen = QApplication.screenAt(rect.center()) or QApplication.primaryScreen()
    return screen.availableGeometry().adjusted(4, 4, -4, -4)


def fit(window, rect):
    area = work_area(rect)
    window.move(max(area.left(), min(rect.x(), area.right() - window.width() + 1)),
                max(area.top(), min(rect.y(), area.bottom() - window.height() + 1)))


def ring(painter, center, half, radius, width, stops, phase):
    gradient = QConicalGradient(center, phase)
    for step in range(73):
        gradient.setColorAt(step / 72, hsv_color(hue_for_stops(stops, step / 72)))
    painter.setPen(QPen(gradient, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(Qt.NoBrush)
    painter.drawRoundedRect(QRectF(center.x()-half, center.y()-half, 2*half, 2*half),
                            radius, radius)


# ---------------------------------------------------------------- 素材加载
def _load_dir_pixmaps(paths, want):
    """按顺序在候选目录找 <动作>/帧；优先第一个存在的；返回 {动作:[QPixmap]}"""
    out = {}
    for name in want:
        pixs = []
        for src in paths:
            d = os.path.join(src, name)
            if not os.path.isdir(d):
                continue
            files = sorted(f for f in os.listdir(d)
                           if f.lower().endswith((".png", ".jpg", ".jpeg")))
            for f in files:
                pm = QPixmap(os.path.join(d, f))
                if not pm.isNull():
                    pixs.append(pm)
            if pixs:
                break
        if not pixs:
            raise RuntimeError("缺少动作帧: %s" % name)
        out[name] = pixs
    return out


def load_faces():
    """表情层：优先 exe 同目录 sprites/faces，其次内置 assets/faces"""
    cands = []
    ov = os.path.join(app_base(), "sprites", "faces")
    if os.path.isdir(ov):
        cands.append(ov)
    cands.append(os.path.join(res_base(), "assets", "faces"))
    return _load_dir_pixmaps(cands, ["idle", "happy", "jump", "shy"])


def load_full_sprites():
    """热替换整帧模式：exe 同目录 sprites/<动作>/fNN.png 存在时使用"""
    ov = os.path.join(app_base(), "sprites")
    if os.path.isdir(ov):
        try:
            return _load_dir_pixmaps([ov], ["idle", "happy", "jump", "shy"])
        except RuntimeError:
            log("整套动作不完整，使用默认动画")
    return None


def load_shadow():
    p = os.path.join(res_base(), "assets", "shadow.png")
    pm = QPixmap(p)
    return pm if not pm.isNull() else QPixmap()


# ================================================================ 聊天气泡
class Bubble(QWidget):
    """宠物上方圆角气泡：显示用户消息 + 流式回复。
    回复文本用子 QLabel 承载，高度由 heightForWidth 精确计算，杜绝裁剪。"""

    FONT = QFont("Microsoft YaHei", 10)

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint
                         | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFocusPolicy(Qt.NoFocus)
        self.setFont(self.FONT)
        self.max_w = 360
        self._sub = None          # "我：xxx"
        self._full = ""
        self._label = QLabel(self)
        self._label.setTextFormat(Qt.PlainText)
        self._label.setFont(self.FONT)
        self._label.setWordWrap(True)
        self._label.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self._label.setStyleSheet("background: transparent; color: #323232; border: none;")

        self.keep_t = QTimer(self); self.keep_t.setSingleShot(True)
        self.keep_t.timeout.connect(self.hide)

    def _text_rect(self):
        return self.rect().adjusted(4, 4, -4, -4)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        r = QRectF(self._text_rect())
        path = QPainterPath()
        path.addRoundedRect(r, 14, 14)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 238))
        p.drawPath(path)
        # 小尾巴
        bx = r.center().x() + 4
        tail = QPainterPath()
        tail.moveTo(bx - 10, r.bottom())
        tail.lineTo(bx + 2, r.bottom())
        tail.lineTo(bx - 4, r.bottom() + 10)
        tail.closeSubpath()
        p.setBrush(QColor(255, 255, 255, 238))
        p.drawPath(tail)
        # "我" 一行灰字（回复文字由子 QLabel 绘制）
        if self._sub:
            p.setPen(QColor(150, 150, 150))
            p.drawText(self._text_rect().adjusted(12, 6, -12, 0),
                       Qt.AlignLeft | Qt.AlignTop, "我：" + self._sub)

    def _sync_size(self):
        """用真实字体度量精确计算气泡高度并摆放回复文本标签"""
        cw = self.max_w - 24                     # 与文字左右边距一致
        fm = self.fontMetrics()
        sub_h = (fm.height() + 8) if self._sub else 8
        self._label.setFixedWidth(cw)
        self._label.setText(self._full or " ")
        hw = self._label.heightForWidth(cw)      # 换行后的真实高度
        if hw <= 0:
            hw = fm.height()
        h = 6 + sub_h + hw + 6 + 14              # 上距 + 标题区 + 正文 + 下距 + 尾巴
        self.setFixedSize(self.max_w, max(54, h))
        r = self._text_rect()
        self._label.setGeometry(int(r.left() + 12), int(r.top() + sub_h),
                                cw, max(10, int(r.height() - sub_h - 8)))

    def show_bubble(self, text, near_rect, sub=None, keep_ms=0):
        """完整/更新气泡内容。sub 传 None 沿用上一条。"""
        if sub is not None:
            self._sub = sub
        self._full = text or ""

        self.keep_t.stop()
        self._sync_size()
        self._place(near_rect)
        self.show()
        self.raise_()
        if keep_ms > 0:
            self.keep_t.start(keep_ms)

    def _place(self, near_rect, above=None):
        """把气泡放到宠物上方（有输入框时摞在输入框上方；上方没空间则落到宠物下方）"""
        scr = work_area(near_rect)
        x = near_rect.center().x() - self.width() // 2
        x = max(scr.left() + 4, min(x, scr.right() - self.width() - 4))
        above = near_rect.top() if above is None else min(above, near_rect.top())
        y = above - self.height() - 8
        if y < scr.top() + 4:
            y = near_rect.bottom() + 8
            if y + self.height() > scr.bottom() - 4:
                y = max(scr.top() + 4, above - self.height() - 8)
        y = max(scr.top() + 4, min(y, scr.bottom() - self.height() - 4))
        self.move(x, y)

    def hide_bubble(self):
        self.hide()


# ================================================================ 聊天输入框
class ChatInput(QWidget):
    submitted = pyqtSignal(str)

    def __init__(self):
        super().__init__(None, Qt.FramelessWindowHint
                         | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(360)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("和方方说说话吧…（Enter 发送）")
        self.edit.setStyleSheet(_INPUT_SS)
        self.edit.returnPressed.connect(self._send)
        self.send = send = QPushButton("发送")
        send.setStyleSheet(_BTN_SS)
        send.clicked.connect(self._send)
        row = QHBoxLayout()
        row.addWidget(self.edit, 1)
        row.addWidget(send)
        lay.addLayout(row)

    def place_near(self, pet_rect):
        self.adjustSize()
        scr = work_area(pet_rect)
        x = pet_rect.center().x() - self.width() // 2
        y = pet_rect.top() - self.height() - 14
        x = max(scr.left() + 4, min(x, scr.right() - self.width() - 4))
        if y < scr.top():
            y = min(pet_rect.bottom() + 10, scr.bottom() - self.height())
        self.move(x, y)
        self.show()
        self.raise_()
        self.edit.setFocus()

    def _send(self):
        txt = self.edit.text().strip()
        if not txt or not self.send.isEnabled():
            return
        self.submitted.emit(txt)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)


_INPUT_SS = ("QLineEdit { background: rgba(255,255,255,238);"
             " border: 2px solid #c3c8ef; border-radius: 12px;"
             " padding: 7px 12px; font: 10pt 'Microsoft YaHei'; color: #3a3a3a; }"
             "QLineEdit:focus { border-color: #6554cf; }")
_BTN_SS = ("QPushButton { background: #6554cf; color: white; border: none;"
           " border-radius: 12px; padding: 7px 16px; font: 10pt 'Microsoft YaHei'; }"
           "QPushButton:hover { background: #8067dc; }")


# ================================================================ 设置面板
class SettingsDialog(QDialog):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.setWindowFlags(self.windowFlags() | Qt.WindowStaysOnTopHint)
        self._cfg = cfg
        self.setWindowTitle("方方  ·  偏好设置")
        self.setMinimumWidth(520)
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(14)
        tabs = QTabWidget()
        root.addWidget(tabs)
        appearance, chat = QWidget(), QWidget()
        tabs.addTab(appearance, "外观与动作")
        tabs.addTab(chat, "聊天与连接")
        look, f = QFormLayout(appearance), QFormLayout(chat)
        for form in (look, f):
            form.setContentsMargins(18, 20, 18, 20)
            form.setSpacing(14)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        look.addRow(self.preview)
        self.url = QLineEdit(cfg.get("api_url", ""))
        self.url.setPlaceholderText("https://api.xxx.com/v1")
        self.key = QLineEdit(cfg.get("api_key", ""))
        self.key.setEchoMode(QLineEdit.Password)
        self.model = QLineEdit(cfg.get("model", ""))
        self.prompt = QTextEdit()
        self.prompt.setPlainText(cfg.get("system_prompt", ""))
        self.prompt.setFixedHeight(112)

        # 外观
        self.scheme = QComboBox()
        self.scheme.addItems(list(pet_palettes()))
        cur = cfg.get("color_scheme", "蓝粉炫彩")
        if self.scheme.findText(cur) >= 0:
            self.scheme.setCurrentText(cur)
        self.flow = QSlider(Qt.Horizontal)
        self.flow.setRange(0, 100)
        self.flow.setValue(int(cfg.get("flow_speed", 18)))
        self.flow_lb = QLabel(self._flow_text(self.flow.value()))
        self.flow.valueChanged.connect(
            lambda v: self.flow_lb.setText(self._flow_text(v)))
        flow_row = QHBoxLayout()
        flow_row.addWidget(self.flow, 1)
        flow_row.addWidget(self.flow_lb)

        self.size_slider = QSlider(Qt.Horizontal)
        self.size_slider.setRange(100, 500)
        self.size_slider.setValue(int(cfg.get("pet_size", 220)))
        self.size_lb = QLabel("%d px" % self.size_slider.value())
        self.size_slider.valueChanged.connect(
            lambda v: self.size_lb.setText("%d px" % v))
        size_row = QHBoxLayout()
        size_row.addWidget(self.size_slider, 1)
        size_row.addWidget(self.size_lb)

        # 自言自语（秒）
        self.auto = QSpinBox()
        self.auto.setRange(0, 3600)
        self.auto.setSingleStep(5)
        self.auto.setValue(int(cfg.get("auto_chat_sec", 0)))
        self.auto.setSuffix(" 秒（0=关闭，建议≥10）")
        self.auto.setToolTip("每隔多少秒让方方用大模型自言自语一句")

        f.addRow("API 地址", self.url)
        f.addRow("API Key", self.key)
        f.addRow("模型名称", self.model)
        f.addRow("人设提示词", self.prompt)
        look.addRow("色彩方案", self.scheme)
        look.addRow("流彩速度", flow_row)
        look.addRow("宠物大小", size_row)
        f.addRow("自言自语", self.auto)
        btns = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        f.addRow(QLabel("密钥以明文保存在本机 config.json，请勿分享。"))
        look.addRow(QLabel("单击聊天    ·    双击跳跃    ·    长按害羞"))
        btns.button(QDialogButtonBox.Ok).setText("保存")
        btns.button(QDialogButtonBox.Ok).setObjectName("save")
        btns.button(QDialogButtonBox.Cancel).setText("取消")
        root.addWidget(btns)
        self.setStyleSheet("""
            QDialog {background:#f2f5ff}
            QWidget {font:10pt 'Microsoft YaHei UI';color:#293653}
            QTabWidget::pane {border:1px solid #dbe1f4;background:white;border-radius:12px}
            QTabBar::tab {background:#f2f5ff;border:none;padding:10px 18px;color:#68728d}
            QTabBar::tab:selected {color:#5044be;background:white;border-radius:8px}
            QLineEdit,QTextEdit,QSpinBox,QComboBox {background:white;border:1px solid #cbd4e9;
                border-radius:7px;padding:6px}
            QLineEdit:focus,QTextEdit:focus {border-color:#7464df}
            QPushButton {background:white;border-radius:8px;padding:8px 20px}
            QPushButton#save {background:#594bc3;color:white}
            QPushButton:hover {background:#8067dc;color:white}
            QSlider::groove:horizontal {height:5px;background:#dce2fa;border-radius:2px}
            QSlider::handle:horizontal {background:#6554cf;width:16px;margin:-6px 0;border-radius:8px}
        """)
        self.phase = 0
        self.animation = QTimer(self)
        self.animation.timeout.connect(self.render_preview)
        self.scheme.currentTextChanged.connect(self.render_preview)
        self.size_slider.valueChanged.connect(self.render_preview)
        self.flow.valueChanged.connect(self.render_preview)
        self.render_preview()

    def render_preview(self, *_):
        speed = self.flow.value()
        if speed and not self.animation.isActive():
            self.animation.start(TICK_MS)
        elif not speed:
            self.animation.stop()
        self.phase = (self.phase + FLOW_MAX * speed / 100) % 360
        pix = QPixmap(280, 144)
        pix.fill(Qt.transparent)
        p = QPainter(pix)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(140, 72)
        scale = 0.22 + self.size_slider.value() / 2000
        p.scale(scale, scale)
        ring(p, QPointF(), H, RAD, FRAME_W, PALETTES[self.scheme.currentText()], self.phase)
        p.setPen(QPen(INK_PINK, 9, Qt.SolidLine, Qt.RoundCap))
        for x in (-36, 36):
            p.drawArc(QRectF(x-11, -9, 22, 18), 0, 180*16)
        p.drawArc(QRectF(-20, 10, 40, 22), 180*16, 180*16)
        p.end()
        self.preview.setPixmap(pix)

    def accept(self):
        url = self.url.text().strip()
        if self.key.text().strip():
            try:
                parsed = urlsplit(url)
                valid = (parsed.hostname and parsed.scheme in ("https", "http")
                         and not parsed.username and not parsed.query and not parsed.fragment
                         and parsed.port != 0)
            except ValueError:
                valid = False
            if not valid or not self.model.text().strip():
                QMessageBox.warning(self, "检查聊天设置", "请填写有效的 API 地址和模型名称。")
                return
            if url.rstrip("/") != self._cfg["api_url"].rstrip("/") and self.key.text().strip() == self._cfg["api_key"]:
                if QMessageBox.question(self, "确认更换接口", "继续使用原密钥访问新地址？",
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No) != QMessageBox.Yes:
                    return
        super().accept()

    @staticmethod
    def _flow_text(v):
        speed = 360.0 / (FLOW_MAX * v / 100.0 * (1000.0 / TICK_MS)) if v else 0
        tag = "静止" if v == 0 else ("慢" if v < 30 else ("中" if v < 60 else "快"))
        txt = "·%s·" % tag
        if v:
            txt += " 一圈 ≈ %d 秒" % round(speed)
        return txt

    def get_cfg(self):
        self._cfg["api_url"] = self.url.text().strip()
        self._cfg["api_key"] = self.key.text().strip()
        self._cfg["model"] = self.model.text().strip()
        self._cfg["system_prompt"] = self.prompt.toPlainText().strip()
        self._cfg["color_scheme"] = self.scheme.currentText()
        self._cfg["flow_speed"] = int(self.flow.value())
        self._cfg["pet_size"] = int(self.size_slider.value())
        self._cfg["auto_chat_sec"] = int(self.auto.value())
        return self._cfg


def pet_palettes():
    """供设置面板使用（避免导入名冲突）"""
    return list(PALETTES)


# ================================================================ LLM 线程
class LLMBridge(QObject):
    chunk = pyqtSignal(str)   # 文本增量
    done = pyqtSignal(str)    # 完成(完整回复)
    failed = pyqtSignal(str)  # 错误

    def __init__(self, cfg_holder):
        super().__init__()
        self._cfg = cfg_holder
        self._hist = []
        self._busy = False

    def ask(self, text):
        if self._busy:
            self.chunk.emit("")   # 让上层感知忙碌
            return
        cfg = self._cfg()
        if not cfg.get("api_key"):
            self.failed.emit("还没有填 API Key 呢~ 右键方方 → API 设置 ⚙️")
            return
        self._busy = True
        threading.Thread(target=self._work, args=(dict(cfg), False, text), daemon=True).start()

    def ask_self(self):
        """自言自语：不掺入对话历史，用固定小提示生成一句"""
        if self._busy:
            return
        cfg = self._cfg()
        if not cfg.get("api_key"):
            return
        self._busy = True
        threading.Thread(target=self._work, args=(dict(cfg), True), daemon=True).start()

    def _work(self, cfg, self_talk=False, text=""):
        try:
            resp = self._stream(cfg, self_talk, text)
            if not resp.strip():
                raise ValueError("empty response")
        except Exception as exc:
            log("聊天请求失败", type(exc).__name__)
            if self_talk:
                self.done.emit("")
            else:
                self.failed.emit("没有收到有效回复，请检查网络、模型和 API 设置后重试。")
        else:
            if not self_talk:
                self._hist.extend([{"role": "user", "content": text},
                                   {"role": "assistant", "content": resp}])
                self._hist = self._hist[-10:]
            self.done.emit(resp)
        finally:
            self._busy = False

    def _stream(self, cfg, self_talk, text):
        import requests
        base = cfg["api_url"].rstrip("/")
        url = base if base.endswith("/chat/completions") else base + "/chat/completions"
        if self_talk:
            messages = [
                {"role": "system",
                 "content": cfg.get("system_prompt") or DEFAULT_CONFIG["system_prompt"]},
                {"role": "user",
                 "content": "现在没人陪你说话，你小声自言自语一句。要简短治愈、软萌可爱，不超过30个字。"},
            ]
        else:
            messages = [{"role": "system",
                         "content": cfg.get("system_prompt") or DEFAULT_CONFIG["system_prompt"]}]
            messages.extend(self._hist)
            messages.append({"role": "user", "content": text})
        parts = []
        with requests.post(
            url, headers={"Authorization": "Bearer " + cfg["api_key"]},
            json={"model": cfg["model"], "messages": messages,
                  "stream": True, "temperature": 0.8, "max_tokens": 200},
            stream=True, timeout=(10, 90),
        ) as response:
            response.raise_for_status()
            for line in response.iter_lines(chunk_size=1):
                if not line.startswith(b"data:"):
                    continue
                data = line[5:].strip()
                if data == b"[DONE]":
                    break
                if not data:
                    continue
                event = json.loads(data)
                if "error" in event:
                    raise ValueError("stream error")
                choices = event.get("choices")
                if not choices:
                    continue
                delta = (choices[0].get("delta") or {}).get("content")
                if isinstance(delta, str) and delta:
                    parts.append(delta)
                    self.chunk.emit(delta)
        return "".join(parts)


# ================================================================ 主桌宠窗口
class PetWindow(QWidget):
    def __init__(self, cfg):
        super().__init__(None, Qt.FramelessWindowHint
                         | Qt.WindowStaysOnTopHint | Qt.Tool)
        self._cfg = cfg
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle(APP_NAME)
        self.setToolTip(APP_NAME)
        # 帧模式: full=整帧素材(sprites热替换) / compose=矢量环+表情层
        self._full_sprites = load_full_sprites()
        self._faces = self._full_sprites or load_faces()
        self._shadow = load_shadow()
        self._ring_key = None
        self._scheme_name = cfg.get("color_scheme", "蓝粉炫彩")
        self._scheme_ok = self._scheme_name in PALETTES
        self._stops = PALETTES.get(self._scheme_name, PALETTES["蓝粉炫彩"])
        self._flow = 0.0
        self._flow_step = FLOW_MAX * int(cfg.get("flow_speed", 0)) / 100.0

        self._state = "idle"       # idle / jump / happy / shy
        self._idx = 0
        # 表情渐变控制器：从上一表情向下一表情插值(每 30s 一个)
        self._mrph_from, self._mrph_to = 3, 0   # 起始显示第0个表情(微笑)
        self._mrph_t = IDLE_TRANS + 0.5         # 初始已过过渡期 -> 直接定格在微笑
        self._cur_eye = dict(IDLE_FACE_CYCLE[0][0])
        self._cur_mouth = dict(IDLE_FACE_CYCLE[0][1])
        # 眨眼事件（叠加在表情之上，独立于渐变周期）
        self._next_blink = random.randint(*BLINK_EVERY)
        self._blink_left = 0
        self._was_moving = True
        self._dragging = False
        self._drag_delta = QPoint()
        self._press_pos = None
        self._suppress_click = False
        self._click_timer = QTimer(self)
        self._click_timer.setSingleShot(True)
        self._click_timer.timeout.connect(self._on_single_click)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(TICK_MS)

        # 自言自语定时器
        self._auto_timer = QTimer(self)
        self._auto_timer.setSingleShot(True)
        self._auto_timer.timeout.connect(self._on_auto_chat)
        self._schedule_auto_chat()

        # 气泡 & 输入框
        self.bubble = Bubble()
        self.chat = ChatInput()
        self.chat.submitted.connect(self._on_chat)
        # 动作节奏
        self._act_acc = 0
        self._hold_left = 0
        self._hold_timer = QTimer(self)
        self._hold_timer.setSingleShot(True)
        self._hold_timer.timeout.connect(self._on_hold_shy)

        # LLM
        self.llm = LLMBridge(lambda: self._cfg)
        self.llm.chunk.connect(self._on_chunk)
        self.llm.done.connect(self._on_done)
        self.llm.failed.connect(self._on_fail)
        self._acc = ""
        self._pending = False
        self._draft = ""
        self._flush = QTimer(self)
        self._flush.setSingleShot(True)
        self._flush.timeout.connect(self._refresh_reply)

        # 右键菜单 & 托盘
        self.menu = QMenu()
        a1 = self.menu.addAction("显示 / 隐藏")
        a1.triggered.connect(self.toggle_visible)
        a_shy = self.menu.addAction("害羞一下 (长按同理)")
        a_shy.triggered.connect(self._play_shy)
        asz = self.menu.addMenu("尺寸")
        asz.addAction("+ 放大").triggered.connect(lambda: self._change_size(20))
        asz.addAction("- 缩小").triggered.connect(lambda: self._change_size(-20))
        self.menu.addSeparator()
        self.menu.addAction("复制上一条回复").triggered.connect(self._copy_reply)
        self.clear_action = self.menu.addAction("清空对话")
        self.clear_action.triggered.connect(self._clear_history)
        self.menu.addAction("回到主屏").triggered.connect(self._home)
        a2 = self.menu.addAction("偏好设置…")
        a2.triggered.connect(self.open_settings)
        self.menu.addSeparator()
        a3 = self.menu.addAction("退出")
        a3.triggered.connect(self.quit_app)

        self.tray = QSystemTrayIcon(self._make_icon(), self)
        self.tray.setToolTip(APP_NAME)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(
            lambda r: self.toggle_visible() if r == QSystemTrayIcon.Trigger else None)
        self.tray.show()

        self._apply_size()
        self._apply_pos()
        QTimer.singleShot(0, self._schedule_auto_chat)
        log("桌宠就绪")

    # ---------------- 基础 ----------------
    def _make_icon(self):
        pm = QPixmap(os.path.join(res_base(), "assets", "sprite_base.png"))
        if pm.isNull():
            pm = self._faces["idle"][0]
        pm = pm.scaled(64, 64, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        return QIcon(pm)

    def _apply_size(self):
        s = int(self._cfg.get("pet_size", 220))
        self.setFixedSize(max(80, s), max(80, s))
        if self.isVisible():
            fit(self, self.frameGeometry())
            self._place_chrome()

    def _apply_pos(self):
        p = self._cfg.get("pos")
        if isinstance(p, list) and len(p) == 2:
            try:
                fit(self, QRect(QPoint(int(p[0]), int(p[1])), self.size()))
                return
            except Exception:
                pass
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.right() - self.width() - 40,
                  scr.bottom() - self.height() - 30)

    # ---------------- 帧渲染 ----------------
    def _frame_index(self):
        return min(self._idx, len(self._faces[self._state]) - 1)

    def _action_scale_dy(self):
        """动作的缩放/位移在关键帧间【连续插值】，避免按帧跳变卡顿。
        帧索引管表情，位移/缩放走平滑曲线；定格结束前平滑回落待机位。"""
        if self._full_sprites:
            return 1.0, 0
        seq = ACTION_SCALES[self._state]
        i = min(self._frame_index(), len(seq) - 1)
        j = min(i + 1, len(seq) - 1)
        if self._hold_left > 0:
            s0, d0 = seq[i]
            if self._hold_left <= SETTLE_MS:      # 收尾 350ms 回落待机位
                k = 1.0 - self._hold_left / float(SETTLE_MS)
                return (s0 + (1.0 - s0) * k, d0 * (1.0 - k))
            return s0, d0
        if i == j or ACTION_FRAME_DT <= 0:
            return seq[i]
        ft = min(1.0, self._act_acc / ACTION_FRAME_DT)   # 帧内进度 0..1
        s0, d0 = seq[i]
        s1, d1 = seq[j]
        return (s0 + (s1 - s0) * ft, d0 + (d1 - d0) * ft)

    def _draw_flow_ring(self, p, scale_px):
        """矢量绘制流彩圆角环(纯边框，无多余装饰)"""
        ring(p, QPointF(), H * scale_px, RAD * scale_px,
             FRAME_W * scale_px, self._stops, self._flow)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        if self._full_sprites:
            p.drawPixmap(self.rect(), self._full_sprites[self._state][self._frame_index()])
            return
        w = self.width()
        s, dy = self._action_scale_dy()
        k = w / S * s
        cx = cy = w / 2
        if self._state == "jump":
            cy += max(dy * k, (H + FRAME_W / 2) * k - cy + 2)
            dy = 0
        # 柔影
        if not self._shadow.isNull():
            p.save()
            p.setOpacity(0.6)
            p.translate(cx + 5 * k, cy + 8 * k)
            p.scale(k, k)
            p.drawPixmap(-S // 2, -S // 2, self._shadow)
            p.restore()
            p.setOpacity(1.0)
        # 流彩环
        p.save()
        p.translate(cx, cy)
        if self._flow_step or self._state != "idle":
            self._draw_flow_ring(p, k)
        else:
            ratio = self.devicePixelRatioF()
            key = (w, ratio, self._scheme_name, self._flow)
            if self._ring_key != key:
                self._ring_cache = QPixmap(round(w * ratio), round(w * ratio))
                self._ring_cache.setDevicePixelRatio(ratio)
                self._ring_cache.fill(Qt.transparent)
                brush = QPainter(self._ring_cache)
                brush.setRenderHint(QPainter.Antialiasing)
                brush.translate(cx, cy)
                self._draw_flow_ring(brush, k)
                brush.end()
                self._ring_key = key
            p.drawPixmap(QPointF(-cx, -cy), self._ring_cache)
        p.restore()
        # 表情层：待机=参数化线条渐变；动作=PNG表情帧
        p.save()
        p.translate(cx, cy + dy * k)
        p.scale(k, k)
        if self._state == "idle" and not self._full_sprites:
            self._draw_morph_face(p)
        else:
            p.drawPixmap(-S // 2, -S // 2,
                         self._faces[self._state][self._frame_index()])
        p.restore()
        p.setOpacity(1.0)

    def _draw_morph_face(self, p):
        """颜文字极简表情：眼=短弧(^/⌒)/线(眨眼)，嘴=微笑弧。无眼球无色块。
        与流彩环一样采用【居中坐标系】(中心=原点)。"""
        e, m = self._cur_eye, self._cur_mouth
        pen = QPen(INK_PINK, 9, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        ey = 2
        for sgn in (-1, 1):
            ex = sgn * 36
            if abs(e["arc"]) > 0.03:
                # 短弧线眼睛：弦长22，弯度随 arc 平滑
                depth = 3 + 13 * e["arc"]
                pa = QPainterPath()
                pa.moveTo(ex - 11, ey)
                pa.quadTo(ex, ey - depth, ex + 11, ey)
                p.setPen(pen); p.setBrush(Qt.NoBrush); p.strokePath(pa, pen)
            if e["line"] > 0.03:          # 眨眼
                p.setPen(pen)
                p.drawLine(QPointF(ex - 9, ey), QPointF(ex + 9, ey))
        # 微笑弧(嘴)
        if m["down"] > 0.05:
            pa = QPainterPath()
            pa.moveTo(-24, 30)
            pa.quadTo(0, 30 + 6 + 12 * m["down"], 24, 30)
            p.setPen(pen); p.setBrush(Qt.NoBrush); p.strokePath(pa, pen)

    def _tick(self):
        self._flow = (self._flow + self._flow_step) % 360.0   # 流彩前进
        if self._state == "idle":
            # ① 表情数值插值：30s 一周期，前 3.5s 线条渐变，其余停留
            self._mrph_t += TICK_MS / 1000.0
            if self._mrph_t >= IDLE_PERIOD:
                self._mrph_t -= IDLE_PERIOD
                self._mrph_from = self._mrph_to
                self._mrph_to = (self._mrph_to + 1) % len(IDLE_FACE_CYCLE)
            tt = min(1.0, self._mrph_t / IDLE_TRANS)
            ease = tt * tt * (3 - 2 * tt)
            a = IDLE_FACE_CYCLE[self._mrph_from]
            b = IDLE_FACE_CYCLE[self._mrph_to]
            for key in a[0]:
                self._cur_eye[key] = a[0][key] + (b[0][key] - a[0][key]) * ease
            for key in a[1]:
                self._cur_mouth[key] = a[1][key] + (b[1][key] - a[1][key]) * ease
            # ② 眨眼事件叠加（短促、平滑：上升~180ms/回落~320ms）
            if self._blink_left > 0:
                prog = 1.0 - self._blink_left / BLINK_DUR
                f = min(prog / 0.36, (1.0 - prog) / 0.64, 1.0)
                f = max(0.0, f)
                for key in BLINK_EYE:
                    self._cur_eye[key] = (self._cur_eye[key]
                                          + (BLINK_EYE[key] - self._cur_eye[key]) * f)
                self._blink_left -= TICK_MS
            else:
                self._next_blink -= TICK_MS
                if self._next_blink <= 0:
                    self._blink_left = BLINK_DUR
                    self._next_blink = random.randint(*BLINK_EVERY)
        elif self._state in ("jump", "happy", "shy"):
            # 慢速播放动作帧，播完定格在最后一帧再停留片刻
            if self._hold_left > 0:
                self._hold_left -= TICK_MS
                if self._hold_left <= 0:
                    self._state = "idle"
                    self._idx = 0
            else:
                self._act_acc += TICK_MS
                if self._act_acc >= ACTION_FRAME_DT:
                    self._act_acc -= ACTION_FRAME_DT   # 保留余量，插值相位连续
                    self._idx += 1
                    if self._idx >= len(self._faces[self._state]):
                        self._idx = len(self._faces[self._state]) - 1
                        self._hold_left = ACTION_HOLD[self._state]
        if (self._flow_step or self._state != "idle" or self._mrph_t <= IDLE_TRANS + 0.12
                or self._blink_left > 0 or self._next_blink <= TICK_MS or self._was_moving):
            self.update()
        self._was_moving = self._blink_left > 0 or self._state != "idle"

    def _set_state(self, st):
        self._state = st
        self._idx = 0
        self._act_acc = 0
        self._hold_left = 0

    # ---------------- 鼠标交互 ----------------
    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        self._press_pos = e.globalPos()
        self._drag_delta = e.globalPos() - self.pos()
        self._suppress_click = False
        self._click_timer.stop()
        self._hold_timer.start(HOLD_PRESS_MS)  # 长按触发害羞

    def mouseMoveEvent(self, e):
        if (e.buttons() & Qt.LeftButton) and self._press_pos is not None:
            if not self._dragging:
                if (e.globalPos() - self._press_pos).manhattanLength() > 7:
                    self._dragging = True
                    self._click_timer.stop()
                    self._hold_timer.stop()
            if self._dragging:
                self.move(e.globalPos() - self._drag_delta)
                self._place_chrome()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_delta = QPoint()
            self._hold_timer.stop()
            self._press_pos = None
            if self._dragging:
                fit(self, self.frameGeometry())
                self._place_chrome()
                self._cfg["pos"] = [self.x(), self.y()]
                save_config(self._cfg)
            if self._dragging or self._suppress_click:
                self._dragging = False
                return
            self._dragging = False
            self._click_timer.start(280)   # 释放后短延迟：区分单击/双击

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._click_timer.stop()
            self._hold_timer.stop()
            self._suppress_click = True
            self._play_jump()

    def contextMenuEvent(self, e):
        self.menu.exec_(e.globalPos())

    def _on_single_click(self):
        self._play_happy()
        self.chat.place_near(self.frameGeometry())
        self.chat.activateWindow()
        self._place_chrome()

    def _on_hold_shy(self):
        """长按 → 害羞（区别于单击/双击/拖拽）"""
        if self._dragging:
            return
        self._suppress_click = True
        self._click_timer.stop()
        self._play_shy()

    # ---------------- 动作 ----------------
    def _play_happy(self):
        self._set_state("happy")
        self.bubble.hide_bubble()

    def _play_jump(self):
        self.bubble.hide_bubble()
        self.chat.hide()
        self._set_state("jump")

    def _play_shy(self):
        self.bubble.hide_bubble()
        self._set_state("shy")

    def _schedule_auto_chat(self):
        self._auto_timer.stop()
        ms = int(self._cfg.get("auto_chat_sec", 0)) * 1000
        if ms > 0 and self.isVisible():
            self._auto_timer.start(ms)

    def _home(self):
        self._cfg["pos"] = None
        self._apply_pos()
        if not self.isVisible():
            self.toggle_visible()
        self._place_chrome()
        save_config(self._cfg)

    def _copy_reply(self):
        if self.llm._hist:
            QApplication.clipboard().setText(self.llm._hist[-1]["content"])
            self._notice("已复制上一条回复")
        else:
            self._notice("还没有可复制的回复")

    def _notice(self, text):
        if self.isVisible() and not self._pending:
            self.bubble.show_bubble(text, self.frameGeometry(), sub="", keep_ms=2500)
            self._place_chrome()

    def _clear_history(self):
        if self._pending:
            return
        self.llm._hist.clear()
        self._acc = self._draft = ""
        self.bubble._full = self.bubble._sub = ""
        self.bubble._label.clear()
        self._notice("已清空对话")

    def _set_pending(self, value):
        self._pending = value
        self.clear_action.setEnabled(not value)
        self.chat.send.setEnabled(not value)
        self.chat.send.setText("回复中" if value else "发送")
        self.chat.edit.setPlaceholderText("可以先写下一条…" if value else "和方方说说话吧…")
        self._place_chrome()

    def _on_auto_chat(self):
        self._schedule_auto_chat()
        if (self.isVisible() and not self._pending and self._cfg.get("api_key")
                and not self.chat.isVisible() and not self.bubble.isVisible()
                and not QApplication.activeModalWidget()):
            self._acc = self._draft = ""
            self._set_pending(True)
            self.llm.ask_self()

    def _on_chat(self, text):
        if self._pending or self.llm._busy:
            return
        if not self._cfg.get("api_key"):
            self._notice("右键打开偏好设置，在「聊天与连接」填写 API Key")
            return
        self.chat.edit.clear()
        self._draft, self._acc = text, ""
        self.bubble.show_bubble("…", self.frameGeometry(), sub=text)
        self._set_pending(True)
        self.llm.ask(text)

    def _on_chunk(self, delta):
        self._acc += delta
        if not self._flush.isActive():
            self._flush.start(40)

    def _refresh_reply(self):
        if self.isVisible() and self._acc:
            self.bubble.show_bubble(self._acc, self.frameGeometry(), sub=self._draft)
            self._place_chrome()

    def _on_done(self, resp):
        self._flush.stop()
        self._acc = resp
        self._set_pending(False)
        if self.isVisible() and resp:
            self.bubble.show_bubble(resp, self.frameGeometry(), sub=self._draft,
                                    keep_ms=min(30000, max(8000, len(resp)*140)))
            self._place_chrome()
        else:
            self.bubble.hide_bubble()
        self._draft = ""

    def _on_fail(self, msg):
        self._flush.stop()
        self._set_pending(False)
        if not self.chat.edit.text():
            self.chat.edit.setText(self._draft)
        self._draft = self._acc = ""
        self._notice(msg)

    def _place_chrome(self):
        r = self.frameGeometry()
        # 输入框紧贴宠物上方；气泡摞在输入框上方(输入框隐藏时摞在宠物上方)
        if self.chat.isVisible():
            self.chat.place_near(r)
        if self.bubble.isVisible():
            if self.chat.isVisible():
                r = r.united(self.chat.frameGeometry())
            self.bubble._place(r)

    # ---------------- 菜单 ----------------
    def toggle_visible(self):
        if self.isVisible():
            self.timer.stop()
            self._auto_timer.stop()
            self._click_timer.stop()
            self.hide()
            self.bubble.hide_bubble()
            self.chat.hide()
        else:
            self.show()
            self.timer.start(TICK_MS)
            self._schedule_auto_chat()
            self.raise_()

    def open_settings(self):
        cfg = dict(self._cfg)
        dlg = SettingsDialog(cfg, self)
        try:
            if dlg.exec_() != QDialog.Accepted:
                return
            new = dlg.get_cfg()
            changed = any(new[k] != self._cfg[k] for k in
                          ("api_url", "api_key", "model", "system_prompt"))
            if changed and self._pending:
                QMessageBox.information(self, "正在回复", "请在回复完成后重新修改连接设置。")
                return
            if not save_config(new):
                QMessageBox.warning(self, "保存失败", "请检查程序目录的写入权限。")
                return
            if changed:
                self._clear_history()
            self._cfg.update(new)
            self._apply_appearance()
            self._notice("偏好设置已保存")
        finally:
            dlg.animation.stop()
            dlg.deleteLater()

    def _apply_appearance(self):
        self._apply_size()
        self._scheme_name = self._cfg.get("color_scheme", "蓝粉炫彩")
        self._stops = PALETTES.get(self._scheme_name, PALETTES["蓝粉炫彩"])
        self._flow_step = FLOW_MAX * int(self._cfg.get("flow_speed", 0)) / 100.0
        if not self._flow_step:
            self._flow = 0.0
        self._schedule_auto_chat()
        self.update()

    def _change_size(self, delta):
        s = max(100, min(500, int(self._cfg.get("pet_size", 220)) + delta))
        self._cfg["pet_size"] = s
        self._apply_size()
        save_config(self._cfg)

    def quit_app(self):
        self._cfg["pos"] = [self.x(), self.y()]
        save_config(self._cfg)
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, e):
        self.quit_app()
        e.accept()


# ================================================================ 入口
def main():
    QApplication.setQuitOnLastWindowClosed(False)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    cfg = load_config()
    w = PetWindow(cfg)
    w.show()
    w.raise_()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()