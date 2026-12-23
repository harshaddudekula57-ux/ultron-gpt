from __future__ import annotations
import math, random
from pathlib import Path
import numpy as np
from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt
from PyQt6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient

def _clamp(v, lo, hi): return max(lo, min(hi, v))

class UltronAvatar:
    SPAN = 1.35
    def __init__(self, image_path=None):
        self._t = self._amp = self._amp_raw = self._jaw_open = 0.0
        self._jaw_wide = self._vocal_flare = self._speech_nod = 0.0
        self._speaking = self._muted = False
        self._state = "IDLE"
        self._yaw = self._pitch = self._sway_phase = self._breath = 0.0
        self._energy_phase = self._hud_angle = self._scan_y = 0.0
        self._gaze_x = self._gaze_y = self._tgt_gaze_x = self._tgt_gaze_y = 0.0
        self._gaze_timer = 0.0
        self._shutter = self._tgt_shutter = 0.90
        self._cursor_active = False
        self._cursor_x = self._cursor_y = self._cursor_timeout = 0.0
        self._cache_key = None
        self._cached_skull = self._cached_chin = self._cached_glow = None
        self._load_layers(image_path)

    def _load_layers(self, image_path):
        rp = None
        for c in ([Path(image_path)] if image_path else []) + [Path("ultron_avatar.png"), Path("ultron.jpeg"), Path(__file__).resolve().parent.parent / "ultron_avatar.png"]:
            if c.is_file(): rp = c; break
        base_img = QImage(str(rp)) if rp else QImage(474, 530, QImage.Format.Format_ARGB32_Premultiplied)
        if not rp: base_img.fill(QColor(30, 36, 48))
        w, h = base_img.width(), base_img.height()
        X = lambda v: v / 474.0 * w
        Y = lambda v: v / 530.0 * h
        path_chin = QPainterPath()
        path_chin.moveTo(X(236), Y(273))
        path_chin.cubicTo(X(255), Y(271), X(285), Y(271), X(312), Y(273))
        path_chin.cubicTo(X(320), Y(298), X(322), Y(340), X(314), Y(380))
        path_chin.cubicTo(X(304), Y(396), X(285), Y(404), X(274), Y(404))
        path_chin.cubicTo(X(260), Y(404), X(246), Y(396), X(237), Y(380))
        path_chin.cubicTo(X(228), Y(340), X(229), Y(298), X(236), Y(273))
        path_chin.closeSubpath()
        self._path_chin = path_chin
        chin_img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
        chin_img.fill(Qt.GlobalColor.transparent)
        p = QPainter(chin_img); p.setRenderHint(QPainter.RenderHint.Antialiasing, True); p.setClipPath(path_chin); p.drawImage(0, 0, base_img); p.end()
        self._chin_img = chin_img
        skull_img = QImage(base_img); p = QPainter(skull_img)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Clear); p.setRenderHint(QPainter.RenderHint.Antialiasing, True); p.setClipPath(path_chin); p.fillRect(0, 0, w, h, Qt.GlobalColor.transparent); p.end()
        throat = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied); throat.fill(Qt.GlobalColor.transparent)
        p = QPainter(throat); p.setClipPath(path_chin); p.fillRect(0, 0, w, h, QColor(8, 10, 14, 255)); p.end()
        sf = QImage(throat); p = QPainter(sf); p.drawImage(0, 0, skull_img); p.end()
        self._skull_img = sf
        glow_mask = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied); glow_mask.fill(Qt.GlobalColor.transparent)
        try:
            conv = base_img if base_img.format() == QImage.Format.Format_ARGB32_Premultiplied else base_img.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
            ptr = conv.bits(); ptr.setsize(h * conv.bytesPerLine())
            arr = np.frombuffer(ptr, np.uint8).reshape((h, conv.bytesPerLine() // 4, 4))[:, :w, :]
            b, g, r, a = arr[:,:,0].astype(np.float32), arr[:,:,1].astype(np.float32), arr[:,:,2].astype(np.float32), arr[:,:,3].astype(np.float32)
            redness = np.clip(r - np.maximum(g, b) * 1.3, 0, 255)
            alpha = np.clip((redness - 15) / 65, 0, 1) * (a / 255) * 255
            ga = np.zeros_like(arr)
            ga[:,:,0] = np.clip(b * 0.8, 0, 255).astype(np.uint8)
            ga[:,:,1] = np.clip(g * 1.2, 0, 255).astype(np.uint8)
            ga[:,:,2] = np.clip(r * 1.45, 0, 255).astype(np.uint8)
            ga[:,:,3] = alpha.astype(np.uint8)
            glow_mask = QImage(ga.data, w, h, conv.bytesPerLine(), QImage.Format.Format_ARGB32_Premultiplied).copy()
        except Exception: pass
        self._glow_mask = glow_mask

    def set_cursor(self, nx, ny, active=True):
        if active:
            self._cursor_active = True; self._cursor_x = _clamp(float(nx), -1, 1); self._cursor_y = _clamp(float(ny), -1, 1); self._cursor_timeout = 1.6
        else: self._cursor_active = False

    def step(self, dt, amp, speaking=False, muted=False, state="IDLE", v_open=0.0, v_wide=0.0, v_level=0.0, cursor_x=None, cursor_y=None, cursor_active=None, **_kwargs):
        dt = max(1e-4, min(0.1, float(dt) if dt else 0.016))
        self._t += dt; self._speaking = bool(speaking); self._muted = bool(muted); self._state = (state or "IDLE").upper()
        if cursor_x is not None and cursor_y is not None: self.set_cursor(cursor_x, cursor_y, active=True if cursor_active is None else bool(cursor_active))
        elif cursor_active is False: self.set_cursor(0, 0, active=False)
        amp = float(amp) if amp is not None else 0.0; v_open = float(v_open) if v_open is not None else 0.0; v_wide = float(v_wide) if v_wide is not None else 0.0
        self._amp_raw = amp; self._amp += (amp - self._amp) * (0.45 if amp > self._amp else 0.20)
        raw_jaw = 0.0
        if self._speaking:
            if v_open > 0.02: raw_jaw = _clamp(0.35 * v_open + 0.65 * max(v_open, amp * 1.35), 0, 1)
            else:
                sc = 0.85 + 0.15 * math.sin(self._t * 22) * math.cos(self._t * 9.5)
                raw_jaw = _clamp(amp * 1.45 * sc, 0, 1)
                if amp < 0.04: raw_jaw = 0.0
        tau = 0.022 if raw_jaw > self._jaw_open else (0.012 if self._speaking else 0.055)
        self._jaw_open += (raw_jaw - self._jaw_open) * (1 - math.exp(-dt / tau))
        tgt_wide = _clamp(v_wide if v_wide else 0, -0.6, 0.8)
        self._jaw_wide += (tgt_wide - self._jaw_wide) * (1 - math.exp(-dt / 0.035))
        tgt_flare = max(self._jaw_open, amp * 1.35 if self._speaking else 0)
        self._vocal_flare += (tgt_flare - self._vocal_flare) * 0.35
        self._speech_nod = (-math.sin(self._t * 16) * (self._amp * 0.024)) if self._speaking else self._speech_nod + (0 - self._speech_nod) * 0.18
        b_speed = 1.8 if self._speaking else (1.2 if self._state == "LISTENING" else 0.9)
        self._breath += dt * b_speed; self._sway_phase += dt * 0.75
        if self._cursor_active:
            self._cursor_timeout -= dt
            if self._cursor_timeout <= 0: self._cursor_active = False
        if self._cursor_active:
            tgt_yaw = self._cursor_x * 0.14; tgt_pitch = self._cursor_y * 0.10 + (self._speech_nod if self._speaking else 0)
            tgt_gaze_x = self._cursor_x * 0.85; tgt_gaze_y = self._cursor_y * 0.70
            if math.hypot(self._cursor_x, self._cursor_y) < 0.25: self._tgt_shutter = 0.65
            elif self._state in ("THINKING", "PROCESSING"): self._tgt_shutter = 0.55
            elif self._speaking: self._tgt_shutter = 0.88 + 0.12 * math.sin(self._breath * 3)
            elif self._muted: self._tgt_shutter = 0.25
            else: self._tgt_shutter = 0.95
        else:
            if self._state in ("THINKING", "PROCESSING"):
                tgt_yaw = 0.07 * math.sin(self._sway_phase); tgt_pitch = -0.05 + 0.02 * math.cos(self._breath); self._tgt_shutter = 0.55
            elif self._speaking:
                tgt_yaw = 0.035 * math.sin(self._sway_phase * 1.4); tgt_pitch = self._speech_nod
                self._tgt_shutter = 0.88 + 0.12 * math.sin(self._breath * 3) - 0.15 * self._vocal_flare
            elif self._state == "LISTENING": tgt_yaw = 0.0; tgt_pitch = 0.02; self._tgt_shutter = 1.05
            elif self._muted: tgt_yaw = 0.0; tgt_pitch = 0.06; self._tgt_shutter = 0.25
            else:
                tgt_yaw = 0.025 * math.sin(self._sway_phase); tgt_pitch = 0.015 * math.cos(self._breath)
                self._tgt_shutter = 0.90 + 0.10 * math.sin(self._breath)
            self._gaze_timer -= dt
            if self._gaze_timer <= 0:
                self._gaze_timer = random.uniform(1.2, 3.5)
                self._tgt_gaze_x = random.uniform(-0.15, 0.15); self._tgt_gaze_y = random.uniform(-0.10, 0.10)
            tgt_gaze_x = self._tgt_gaze_x; tgt_gaze_y = self._tgt_gaze_y
        self._yaw += (tgt_yaw - self._yaw) * (1 - math.exp(-dt / 0.08))
        self._pitch += (tgt_pitch - self._pitch) * (1 - math.exp(-dt / 0.08))
        self._gaze_x += (tgt_gaze_x - self._gaze_x) * (1 - math.exp(-dt / 0.045))
        self._gaze_y += (tgt_gaze_y - self._gaze_y) * (1 - math.exp(-dt / 0.045))
        self._shutter += (self._tgt_shutter - self._shutter) * 0.18
        self._hud_angle = (self._hud_angle + dt * (36 if self._speaking else (55 if self._state in ("THINKING","PROCESSING") else 18))) % 360
        self._scan_y = (self._scan_y + dt * 0.45) % 1.0
        self._energy_phase = (self._energy_phase + dt * (4.5 if self._state in ("THINKING","PROCESSING") else (3.2 if self._speaking else 1.5))) % (2 * math.pi)

    def paint(self, p, cx, cy, r, primary, accent, bg=None):
        if r <= 10: return
        p.save(); p.setRenderHint(QPainter.RenderHint.Antialiasing, True); p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        red_core = QColor(255, 31, 67); red_dim = QColor(140, 16, 36)
        if self._muted: red_core, red_dim = QColor(100,70,80), QColor(60,40,48)
        elif self._state in ("THINKING", "PROCESSING"): red_core, red_dim = QColor(255,170,34), QColor(160,90,16)
        amp = self._amp
        ar = r * 1.35
        g_aura = QRadialGradient(cx, cy - r * 0.05, ar)
        a0 = 12 if self._muted else int(_clamp(32 + 45*amp + (30 if self._speaking else 0), 10, 110))
        g_aura.setColorAt(0, QColor(red_core.red(), red_core.green(), red_core.blue(), a0))
        g_aura.setColorAt(0.5, QColor(red_dim.red(), red_dim.green(), red_dim.blue(), int(a0*0.35)))
        g_aura.setColorAt(1, QColor(0,0,0,0))
        p.setBrush(QBrush(g_aura)); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QRectF(cx - ar, cy - r*0.05 - ar, ar*2, ar*2))
        self._hud_rings(p, cx, cy, r, red_core, red_dim, amp)
        head_w = r * 1.85; head_h = head_w * (530.0 / 474.0)
        tw, th = max(16, int(head_w)), max(16, int(head_h))
        if self._cache_key != (tw, th):
            def scale(img): return QPixmap.fromImage(img).scaled(tw, th, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            self._cached_skull = scale(self._skull_img); self._cached_chin = scale(self._chin_img); self._cached_glow = scale(self._glow_mask); self._cache_key = (tw, th)
        px = cx + self._yaw * (r * 0.18); py = cy - head_h * 0.44 + self._pitch * (r * 0.15) + self._speech_nod * r * 0.12
        hr = QRectF(px - head_w/2, py, head_w, head_h)
        if self._cached_skull: p.drawPixmap(hr.topLeft(), self._cached_skull)
        if self._cached_glow:
            p.save(); p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            pulse = 0.5 + 0.5 * math.sin(self._energy_phase * 2)
            if self._muted: op = 0.08
            elif self._state in ("THINKING","PROCESSING"): op = 0.35 + 0.45*pulse
            elif self._speaking: op = 0.25 + 0.55*amp + 0.20*pulse
            else: op = 0.15 + 0.15*pulse
            p.setOpacity(_clamp(op, 0, 1)); p.drawPixmap(hr.topLeft(), self._cached_glow); p.restore()
        jaw_drop = self._jaw_open * (hr.height() * 0.034)
        if self._jaw_open > 0.005:
            mcx = hr.x() + hr.width() * (274/474); mcy = hr.y() + hr.height() * (272.5/530)
            ap_w = hr.width() * (0.155 + 0.02 * self._jaw_wide); ap_h = jaw_drop + hr.height() * 0.004
            p.save(); p.translate(mcx, mcy + jaw_drop * 0.48)
            p.setBrush(QBrush(QColor(4,2,6,255))); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QRectF(-ap_w/2, -ap_h/2, ap_w, ap_h))
            flare = self._vocal_flare
            g_core = QRadialGradient(0,0, ap_w*0.45)
            af = 20 if self._muted else int(_clamp(220*flare, 0, 255))
            g_core.setColorAt(0, QColor(255,130,90,af))
            g_core.setColorAt(0.45, QColor(red_core.red(), red_core.green(), red_core.blue(), int(af*0.8)))
            g_core.setColorAt(1, QColor(0,0,0,0))
            p.setBrush(QBrush(g_core)); p.drawEllipse(QRectF(-ap_w/2, -ap_h*0.7, ap_w, ap_h*1.4))
            p.restore()
        if self._cached_chin:
            chx = hr.x() + self._yaw * (hr.width() * 0.02); chy = hr.y() + jaw_drop + self._pitch * (hr.height() * 0.015)
            p.drawPixmap(QPointF(chx, chy), self._cached_chin)
        self._eyes(p, hr, red_core, amp); self._tactical(p, cx, cy, r, red_core); p.restore()

    def _eyes(self, p, hr, red, amp):
        sh = self._shutter
        if self._state in ("THINKING","PROCESSING"): bi = 1.15 + 0.35 * math.sin(self._energy_phase * 4)
        elif self._speaking: bi = 1.05 + 0.55 * self._vocal_flare
        elif self._muted: bi = 0.20
        else: bi = 0.75 + 0.25 * math.sin(self._breath * 1.2)
        intensity = _clamp(bi, 0.15, 1.8)
        for exn, eyn, slant in [(224/474, 150/530, -10), (324/474, 158/530, 10)]:
            ex = hr.x() + hr.width() * exn + self._gaze_x * hr.width() * 0.018
            ey = hr.y() + hr.height() * eyn + self._gaze_y * hr.height() * 0.014
            p.save(); p.translate(ex, ey); p.rotate(slant)
            fr = hr.width() * 0.038 * intensity
            ge = QRadialGradient(0,0,fr)
            ag = 25 if self._muted else int(_clamp(135*intensity, 0, 200))
            ge.setColorAt(0, QColor(255,120,90, ag)); ge.setColorAt(0.4, QColor(red.red(), red.green(), red.blue(), int(ag*0.45))); ge.setColorAt(1, QColor(0,0,0,0))
            p.setBrush(QBrush(ge)); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QRectF(-fr, -fr*sh, fr*2, fr*2*sh))
            p.restore()

    def _hud_rings(self, p, cx, cy, r, red, red_dim, amp):
        p.setBrush(Qt.BrushStyle.NoBrush); ro = r * 1.15
        p.setPen(QPen(QColor(red_dim.red(), red_dim.green(), red_dim.blue(), 65), 1.0)); p.drawEllipse(QRectF(cx-ro, cy-ro, ro*2, ro*2))
        p.setPen(QPen(QColor(red.red(), red.green(), red.blue(), 80), 1.0))
        for deg in range(0, 360, 15):
            rad = math.radians(deg); tl = 5 if deg % 90 == 0 else (3 if deg % 45 == 0 else 1.5)
            p.drawLine(QLineF(cx+(ro-tl)*math.cos(rad), cy+(ro-tl)*math.sin(rad), cx+ro*math.cos(rad), cy+ro*math.sin(rad)))
        rm = r * 1.05; p.save(); p.translate(cx, cy); p.rotate(self._hud_angle)
        p.setPen(QPen(QColor(red.red(), red.green(), red.blue(), 130), 1.6))
        for ang in (0, 120, 240): p.drawArc(QRectF(-rm,-rm,rm*2,rm*2), int((ang+10)*16), int(45*16))
        p.restore()

    def _tactical(self, p, cx, cy, r, red):
        p.setBrush(Qt.BrushStyle.NoBrush); p.setPen(QPen(QColor(red.red(), red.green(), red.blue(), 120), 1.2))
        bw, bh = r * 0.88, r * 0.82
        for sx, sy in ((-1,-1),(1,-1),(-1,1),(1,1)):
            bx, by = cx + sx*bw, cy + sy*bh
            p.drawLine(QLineF(bx, by, bx - sx*16, by)); p.drawLine(QLineF(bx, by, bx, by - sy*16))
        spy = (cy - bh) + self._scan_y * (bh * 2)
        gs = QLinearGradient(cx - bw, spy, cx + bw, spy)
        gs.setColorAt(0, QColor(red.red(), red.green(), red.blue(), 0)); gs.setColorAt(0.5, QColor(red.red(), red.green(), red.blue(), 40)); gs.setColorAt(1, QColor(red.red(), red.green(), red.blue(), 0))
        p.setPen(QPen(QBrush(gs), 1.0)); p.drawLine(QLineF(cx - bw*0.9, spy, cx + bw*0.9, spy))
