# ba_meta require api 9
import re
import time
import math
import threading
import socket
import weakref
import babase
import bauiv1 as bui
import bascenev1 as bs
from bauiv1lib import party
teck = babase.apptimer
gsw = bui.get_special_widget

def push(message, color=None, *args, **kwargs):
    kwargs.pop('transient', None)
    return bui.screenmessage(message, *args, color=color, **kwargs)
Plugin = babase.Plugin
bw = bui.buttonwidget


import colorsys
import random
from typing import Any, Dict, List, Optional, Tuple

# ═══════════ StudioBon skin layer (BetterParty-style look) ═══════════
_SK_T0 = time.time()
_SK_CFG_THEME = 'BetterParty_Theme'
_SK_CFG_FX = 'BetterParty_FX'
_SK_CFG_SPEED = 'BetterParty_Speed'
_SK_RTL = re.compile('[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]')

_SK_THEMES: Dict[str, Dict[str, Any]] = {
    'Aurora': dict(a=(0.16, 0.38, 0.92), b=(0.16, 0.75, 0.35), mode='wave', tex=('circleSoft', 'star'), dir=1),
    'Neon Pink': dict(a=(1.0, 0.12, 0.62), b=(0.55, 0.15, 1.0), mode='wave', tex=('heart', 'star', 'circleSoft'), dir=1),
    'Lava': dict(a=(1.0, 0.28, 0.05), b=(0.75, 0.05, 0.12), mode='wave', tex=('star', 'circleSoft'), dir=1),
    'Ocean': dict(a=(0.05, 0.40, 0.95), b=(0.02, 0.78, 0.80), mode='wave', tex=('circleOutline', 'circleSoft'), dir=1),
    'Toxic': dict(a=(0.25, 0.95, 0.12), b=(0.75, 0.90, 0.10), mode='wave', tex=('circleSoft', 'star'), dir=1),
    'Galaxy': dict(a=(0.40, 0.10, 0.85), b=(0.08, 0.15, 0.55), mode='wave', tex=('star', 'star', 'circleSoft'), dir=1),
    'Candy': dict(a=(1.0, 0.55, 0.80), b=(0.50, 0.80, 1.0), mode='wave', tex=('heart', 'circleSoft'), dir=1),
    'Gold Rush': dict(a=(1.0, 0.78, 0.12), b=(0.95, 0.45, 0.05), mode='wave', tex=('star', 'circleSoft'), dir=1),
    'Frost': dict(a=(0.55, 0.85, 1.0), b=(0.85, 0.93, 1.0), mode='wave', tex=('circleSoft', 'star'), dir=-1),
    'Sunset': dict(a=(1.0, 0.35, 0.25), b=(0.65, 0.20, 0.90), mode='wave', tex=('circleSoft', 'star'), dir=1),
    'Matrix': dict(a=(0.05, 0.80, 0.25), b=(0.0, 0.45, 0.15), mode='wave', tex=('circleSoft',), dir=-1),
    'Midnight': dict(a=(0.08, 0.10, 0.30), b=(0.22, 0.12, 0.48), mode='wave', tex=('star', 'circleSoft'), dir=1),
    'Rainbow': dict(a=(1.0, 0.2, 0.2), b=(0.2, 0.2, 1.0), mode='rainbow', tex=('star', 'heart', 'circleSoft'), dir=1),
}
_SK_THEME_ORDER = list(_SK_THEMES.keys())


def _sk_get_theme(name: str) -> Dict[str, Any]:
    th = _SK_THEMES.get(name)
    if th is not None:
        return th
    a, b = _SK_THEMES['Aurora']['a'], _SK_THEMES['Aurora']['b']
    try:
        saved = babase.app.config.get('PartyWindow_Wave_Colors')
        if (isinstance(saved, (list, tuple)) and len(saved) == 2
                and all(isinstance(c, (list, tuple)) and len(c) == 3 for c in saved)):
            a = tuple(float(x) for x in saved[0])
            b = tuple(float(x) for x in saved[1])
    except Exception:
        pass
    return dict(a=a, b=b, mode='wave', tex=('star', 'circleSoft'), dir=1)


def _sk_theme_rgb(theme, elapsed: float, speed: float = 1.0):
    period = 4.0 / max(0.25, speed)
    if theme.get('mode') == 'rainbow':
        h = (elapsed / (period * 2.5)) % 1.0
        s, v = 0.80, 0.95
    else:
        phase = (elapsed % period) / period
        t = (1 - math.cos(phase * 2 * math.pi)) / 2
        h_a, s_a, v_a = colorsys.rgb_to_hsv(*theme['a'])
        h_b, s_b, v_b = colorsys.rgb_to_hsv(*theme['b'])
        dh = h_b - h_a
        if dh > 0.5:
            dh -= 1.0
        elif dh < -0.5:
            dh += 1.0
        h = (h_a + dh * t) % 1.0
        s = s_a + (s_b - s_a) * t
        v = v_a + (v_b - v_a) * t
    v = min(1.0, v * (0.94 + 0.06 * math.sin(elapsed * 2.3)))
    return colorsys.hsv_to_rgb(h, s, v)


def _sk_accent(rgb, sat: float = 0.55, val: float = 0.88):
    h, s, _v = colorsys.rgb_to_hsv(*rgb)
    return colorsys.hsv_to_rgb(h, min(1.0, 0.25 + s * sat), val)


def _sk_light(rgb, k: float = 0.5):
    h, s, _v = colorsys.rgb_to_hsv(*rgb)
    return colorsys.hsv_to_rgb(h, s * k, 1.0)


def _sk_hsv(h: float, s: float, v: float):
    return colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))


def _sk_palette(rgb) -> Dict[str, Any]:
    h, s, _v = colorsys.rgb_to_hsv(*rgb)
    s = min(1.0, 0.15 + s * 0.8)
    return dict(
        body=_sk_hsv(h, s * 0.9, 0.13), card=_sk_hsv(h, s * 0.8, 0.21),
        head=_sk_hsv(h, s * 0.8, 0.29), field=_sk_hsv(h, s * 0.8, 0.10),
        edge=_sk_hsv(h, s * 0.65, 0.72), edge_dim=_sk_hsv(h, s * 0.65, 0.46),
        accent=_sk_accent(rgb), light=_sk_light(rgb, 0.45), text=_sk_light(rgb, 0.16))


def _sk_kind_colors(pal):
    return {'body': (pal['body'], pal['edge']), 'card': (pal['card'], pal['edge_dim']),
            'head': (pal['head'], pal['edge']), 'field': (pal['field'], pal['edge_dim'])}


def _sk_join_color(rgb):
    h, s, _v = colorsys.rgb_to_hsv(*rgb)
    return _sk_hsv(h, 0.35 + s * 0.7, 1.0)


def _sk_danger_color(rgb):
    h, s, _v = colorsys.rgb_to_hsv(*rgb)
    return _sk_hsv(h, 0.3 + s * 0.5, 0.58)


class _sk_rrect:
    def __init__(self, parent, x, y, w, h, r, color=(1, 1, 1)) -> None:
        r = max(1.0, min(r, w / 2.0, h / 2.0))
        white = bui.gettexture('white')
        disc = bui.gettexture('circle')
        self.parts: List[Any] = []

        def add(px, py, pw, ph, tex):
            self.parts.append(bui.imagewidget(
                parent=parent, position=(px, py), size=(pw, ph),
                texture=tex, color=color, opacity=1.0))

        add(x + r, y, w - 2 * r, h, white)
        add(x, y + r, r, h - 2 * r, white)
        add(x + w - r, y + r, r, h - 2 * r, white)
        tile = 2 * r / 0.97
        for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
            add(cx - tile / 2, cy - tile / 2, tile, tile, disc)

    def recolor(self, rgb) -> None:
        for p in self.parts:
            bui.imagewidget(edit=p, color=rgb)


class _sk_card:
    def __init__(self, parent, x, y, w, h, r, bw: float = 1.6) -> None:
        self.edge = _sk_rrect(parent, x, y, w, h, r)
        self.fill = _sk_rrect(parent, x + bw, y + bw, w - 2 * bw, h - 2 * bw, max(1.0, r - bw))

    def recolor(self, edge, fill) -> None:
        self.edge.recolor(edge)
        self.fill.recolor(fill)


def _sk_rounded_rim(w, h, radius, inset, spacing=18.0):
    rr = max(2.0, radius - inset)
    x0, x1, y0, y1 = inset, w - inset, inset, h - inset
    lh = (x1 - x0) - 2 * rr
    lv = (y1 - y0) - 2 * rr
    arc = math.pi * rr / 2
    total = 2 * lh + 2 * lv + 4 * arc
    n = max(24, int(round(total / spacing)))
    pts = []
    for k in range(n):
        d = total * k / n
        if d < lh:
            p = (x0 + rr + d, y0)
        else:
            d -= lh
            if d < arc:
                a = -math.pi / 2 + d / rr
                p = (x1 - rr + rr * math.cos(a), y0 + rr + rr * math.sin(a))
            else:
                d -= arc
                if d < lv:
                    p = (x1, y0 + rr + d)
                else:
                    d -= lv
                    if d < arc:
                        a = d / rr
                        p = (x1 - rr + rr * math.cos(a), y1 - rr + rr * math.sin(a))
                    else:
                        d -= arc
                        if d < lh:
                            p = (x1 - rr - d, y1)
                        else:
                            d -= lh
                            if d < arc:
                                a = math.pi / 2 + d / rr
                                p = (x0 + rr + rr * math.cos(a), y1 - rr + rr * math.sin(a))
                            else:
                                d -= arc
                                if d < lv:
                                    p = (x0, y1 - rr - d)
                                else:
                                    d -= lv
                                    a = math.pi + d / rr
                                    p = (x0 + rr + rr * math.cos(a), y0 + rr + rr * math.sin(a))
        pts.append((p[0] / w, p[1] / h))
    return pts


class _sk_fxlayer:
    N_PART = 14
    N_ORB = 5
    N_TWINKLE = 16
    N_RING = 3
    N_BURST = 14
    TAIL = 0.20

    def __init__(self, root, width, height, level, theme, halos=None, rim=None) -> None:
        self._w = float(width)
        self._h = float(height)
        self._level = level
        self._theme = theme
        self._n = 0
        self._rnd = random.Random()
        self._last_pulse = -9.0
        w, h = self._w, self._h
        rnd = random.Random(7)
        soft = bui.gettexture('circleSoft')
        star = bui.gettexture('star')

        def img(tex, size=(10, 10)):
            return bui.imagewidget(parent=root, position=(0, 0), size=size, texture=tex,
                                   color=(1, 1, 1), opacity=0.0)

        self._orbs: List[Dict[str, Any]] = []
        for i in range(self.N_ORB):
            self._orbs.append(dict(
                x=rnd.uniform(0.15, 0.85) * w, y=rnd.uniform(0.2, 0.8) * h,
                r=rnd.uniform(50, 100), fx=rnd.uniform(0.12, 0.3),
                fy=rnd.uniform(0.1, 0.25), ph=rnd.uniform(0, 6.28), w=img(soft)))
        self._twk: List[Dict[str, Any]] = []
        for i in range(self.N_TWINKLE):
            self._twk.append(dict(
                x=rnd.uniform(0.06, 0.94) * w, y=rnd.uniform(0.08, 0.92) * h,
                s=rnd.uniform(5, 10), f=rnd.uniform(0.6, 1.8),
                ph=rnd.uniform(0, 6.28), op=-1.0, w=img(star)))

        self._glow = bui.imagewidget(
            parent=root, position=(w * 0.12, h - 80), size=(w * 0.76, 90),
            texture=soft, color=(1, 1, 1), opacity=0.0)
        self._shine = bui.imagewidget(
            parent=root, position=(-80, 6), size=(46, h - 12),
            texture=bui.gettexture('softRectVertical'), color=(1, 1, 1), opacity=0.0)
        self._tshine = bui.imagewidget(
            parent=root, position=(-80, h - 62), size=(30, 46),
            texture=bui.gettexture('softRectVertical'), color=(1, 1, 1), opacity=0.0)
        self._tshine_on = False

        self._halos: List[Dict[str, Any]] = []
        for cx, cy, sz in (halos or []):
            self._halos.append(dict(x=cx, y=cy, s=sz, w=img(soft, (sz, sz))))

        self._dots: List[Dict[str, Any]] = []
        for i, (u, v) in enumerate(rim or []):
            x, y = u * w, v * h
            bloom = None
            if i % 2 == 0:
                bloom = bui.imagewidget(
                    parent=root, position=(x - 9, y - 9), size=(18, 18),
                    texture=soft, color=(1, 1, 1), opacity=0.0)
            self._dots.append(dict(x=x, y=y, op=-1.0, bloom=bloom, w=None))
        for d in self._dots:
            d['w'] = bui.imagewidget(
                parent=root, position=(d['x'] - 3, d['y'] - 3), size=(6, 6),
                texture=soft, color=(1, 1, 1), opacity=0.0)

        self._parts: List[Dict[str, Any]] = []
        for i in range(self.N_PART):
            self._parts.append(dict(
                x=rnd.uniform(0.07, 0.93) * w, speed=rnd.uniform(0.035, 0.10), off=rnd.random(),
                amp=rnd.uniform(4, 18), freq=rnd.uniform(0.6, 1.8), ph=rnd.uniform(0, 6.28),
                size=rnd.uniform(9, 22), maxop=rnd.uniform(0.35, 0.8), tex_i=i, w=img(soft, (12, 12))))

        self._shoot_w = [img(star, (14, 14)), img(soft, (10, 10)), img(soft, (8, 8)), img(soft, (6, 6))]
        self._shoot: Optional[Dict[str, float]] = None
        self._next_shoot = 3.0

        self._rings = [dict(t0=None, x=0.0, y=0.0,
                            w=bui.imagewidget(parent=root, position=(0, 0), size=(20, 20),
                                              texture=bui.gettexture('circleOutline'),
                                              color=(1, 1, 1), opacity=0.0))
                       for _ in range(self.N_RING)]
        self._bursts = [dict(t0=None, x=0.0, y=0.0, vx=0.0, vy=0.0, col=(1, 1, 1),
                             w=img(star if i % 2 else soft, (12, 12)))
                        for i in range(self.N_BURST)]
        self.set_theme(theme)
        self.set_level(level)

    def set_theme(self, theme) -> None:
        self._theme = theme
        texs = theme.get('tex') or ('circleSoft',)
        for p in self._parts:
            try:
                bui.imagewidget(edit=p['w'], texture=bui.gettexture(texs[p['tex_i'] % len(texs)]))
            except Exception:
                pass

    def _hi_widgets(self):
        wl = [o['w'] for o in self._orbs] + [t['w'] for t in self._twk]
        wl += [hh['w'] for hh in self._halos] + list(self._shoot_w)
        wl += [d['bloom'] for d in self._dots if d['bloom'] is not None]
        wl.append(self._tshine)
        return wl

    def _active_count(self) -> int:
        return 0 if self._level <= 0 else (6 if self._level == 1 else self.N_PART)

    def set_level(self, level: int) -> None:
        self._level = level
        hide = []
        if level <= 0:
            hide += self._hi_widgets() + [self._glow, self._shine]
            hide += [p['w'] for p in self._parts] + [d['w'] for d in self._dots]
            hide += [r['w'] for r in self._rings] + [b['w'] for b in self._bursts]
            self._shoot = None
            for r in self._rings:
                r['t0'] = None
            for b in self._bursts:
                b['t0'] = None
        else:
            if level < 2:
                hide += self._hi_widgets()
                self._shoot = None
                self._tshine_on = False
                for b in self._bursts:
                    b['t0'] = None
                hide += [b['w'] for b in self._bursts]
            hide += [p['w'] for p in self._parts[self._active_count():]]
        for d in self._dots:
            d['op'] = -1.0
        for t in self._twk:
            t['op'] = -1.0
        for wd in hide:
            try:
                bui.imagewidget(edit=wd, opacity=0.0)
            except Exception:
                pass

    def pulse(self, x=None, y=None) -> None:
        if self._level <= 0:
            return
        now = time.time() - _sk_fx_t0
        if now - self._last_pulse < 0.35:
            return
        self._last_pulse = now
        ring = min(self._rings, key=lambda r: -1.0 if r['t0'] is None else r['t0'])
        ring.update(t0=now, x=self._w / 2 if x is None else x, y=self._h / 2 if y is None else y)

    def burst(self, x=None, y=None) -> None:
        if self._level < 2:
            return
        now = time.time() - _sk_fx_t0
        cx = self._w / 2 if x is None else x
        cy = self._h * 0.6 if y is None else y
        rnd = self._rnd
        for b in self._bursts:
            a = rnd.uniform(0, 6.283)
            sp = rnd.uniform(70, 200)
            b.update(t0=now, x=cx, y=cy, vx=math.cos(a) * sp, vy=math.sin(a) * sp,
                     col=colorsys.hsv_to_rgb(rnd.random(), 0.55, 1.0))

    def tick(self, elapsed: float, rgb, speed: float) -> None:
        if self._level <= 0:
            return
        self._n += 1
        n = self._n
        w, h = self._w, self._h
        hi = self._level >= 2
        light = _sk_light(rgb, 0.45)
        pulse = (1 + math.sin(elapsed * 1.6 * speed)) / 2

        bui.imagewidget(edit=self._glow, color=light, opacity=0.12 + 0.22 * pulse)
        sx = ((elapsed * 0.13 * speed) % 1.6 - 0.3) * w
        bui.imagewidget(edit=self._shine, position=(sx, 6), opacity=0.07)

        if n % (2 if hi else 3) == 0:
            cnt = len(self._dots)
            base = 0.30 + 0.10 * pulse
            h1 = (elapsed * 0.10 * speed) % 1.0
            h2 = (h1 + 0.5) % 1.0
            recolor = (n % 12 == 0)
            for i, d in enumerate(self._dots):
                t = i / cnt
                k = 0.0
                for head in (h1, h2):
                    dist = (head - t) % 1.0
                    if dist < self.TAIL:
                        k = max(k, (1.0 - dist / self.TAIL) ** 1.6)
                op = base + (0.98 - base) * k
                if k > 0.0 or abs(op - d['op']) > 0.02 or recolor:
                    sz = 6.0 + 5.0 * k
                    col = tuple(c + (1.0 - c) * 0.75 * k for c in light)
                    bui.imagewidget(edit=d['w'], position=(d['x'] - sz / 2, d['y'] - sz / 2),
                                    size=(sz, sz), color=col, opacity=op)
                    if hi and d['bloom'] is not None:
                        bs_ = 16.0 + 16.0 * k
                        bui.imagewidget(edit=d['bloom'],
                                        position=(d['x'] - bs_ / 2, d['y'] - bs_ / 2),
                                        size=(bs_, bs_), color=light, opacity=0.05 + 0.30 * k)
                    d['op'] = op

        direction = self._theme.get('dir', 1)
        span = h - 2 * 17 - 20
        for p in self._parts[:self._active_count()]:
            prog = (p['off'] + elapsed * p['speed'] * speed) % 1.0
            if direction < 0:
                prog = 1.0 - prog
            sz = p['size'] * (0.75 + 0.25 * math.sin(elapsed * 2 + p['ph']))
            x = p['x'] + math.sin(elapsed * p['freq'] + p['ph']) * p['amp']
            y = 17 + 10 + prog * span
            op = math.sin(math.pi * min(1.0, max(0.0, prog))) * p['maxop']
            bui.imagewidget(edit=p['w'], position=(x - sz / 2, y - sz / 2),
                            size=(sz, sz), opacity=op, color=light)

        for r in self._rings:
            if r['t0'] is None:
                continue
            age = elapsed - r['t0']
            if age >= 1.2:
                r['t0'] = None
                bui.imagewidget(edit=r['w'], opacity=0.0)
                continue
            f = age / 1.2
            sz = 30 + f * max(w, h) * 0.95
            bui.imagewidget(edit=r['w'], position=(r['x'] - sz / 2, r['y'] - sz / 2),
                            size=(sz, sz), color=light, opacity=0.65 * (1 - f) ** 1.5)

        if not hi:
            return

        if n % 2 == 0:
            for i, o in enumerate(self._orbs):
                x = o['x'] + math.sin(elapsed * o['fx'] + o['ph']) * 45
                y = o['y'] + math.cos(elapsed * o['fy'] + o['ph']) * 30
                sz = o['r'] * (1 + 0.08 * math.sin(elapsed * 0.9 + o['ph']))
                hh, ss, _vv = colorsys.rgb_to_hsv(*light)
                col = colorsys.hsv_to_rgb((hh + 0.07 * i) % 1.0, min(1.0, ss + 0.3), 1.0)
                bui.imagewidget(edit=o['w'], position=(x - sz / 2, y - sz / 2), size=(sz, sz),
                                color=col,
                                opacity=0.05 + 0.05 * (1 + math.sin(elapsed * 0.6 + o['ph'])) / 2)
            for t in self._twk:
                k = max(0.0, math.sin(elapsed * t['f'] + t['ph'])) ** 3
                op = 0.05 + 0.75 * k
                if abs(op - t['op']) > 0.04:
                    sz = t['s'] * (0.7 + 0.5 * k)
                    bui.imagewidget(edit=t['w'], position=(t['x'] - sz / 2, t['y'] - sz / 2),
                                    size=(sz, sz), color=light, opacity=op)
                    t['op'] = op

        for i, hl in enumerate(self._halos):
            ph = math.sin(elapsed * 2.2 * speed + i * 1.3)
            sz = hl['s'] * (1 + 0.10 * ph)
            bui.imagewidget(edit=hl['w'], position=(hl['x'] - sz / 2, hl['y'] - sz / 2),
                            size=(sz, sz), color=light, opacity=0.10 + 0.14 * (1 + ph) / 2)

        cyc = ((elapsed * speed) % 7.0) / 7.0
        if cyc < 0.22:
            f = cyc / 0.22
            bui.imagewidget(edit=self._tshine, position=(w * 0.2 + f * w * 0.6, h - 62),
                            color=(1, 1, 1), opacity=0.30 * math.sin(math.pi * f))
            self._tshine_on = True
        elif self._tshine_on:
            bui.imagewidget(edit=self._tshine, opacity=0.0)
            self._tshine_on = False

        sh = self._shoot
        if sh is None:
            if elapsed >= self._next_shoot:
                rn = self._rnd
                self._shoot = dict(t0=elapsed, x=rn.uniform(0.08, 0.5) * w, y=rn.uniform(0.7, 0.95) * h,
                                   vx=rn.uniform(260, 340), vy=-rn.uniform(120, 190))
        else:
            age = elapsed - sh['t0']
            if age > 1.0:
                for wd in self._shoot_w:
                    bui.imagewidget(edit=wd, opacity=0.0)
                self._shoot = None
                self._next_shoot = elapsed + self._rnd.uniform(5.0, 10.0)
            else:
                for j, wd in enumerate(self._shoot_w):
                    a = age - 0.05 * j
                    if a < 0:
                        continue
                    x = sh['x'] + sh['vx'] * a
                    y = sh['y'] + sh['vy'] * a
                    sz = (14, 10, 8, 6)[j]
                    bui.imagewidget(edit=wd, position=(x - sz / 2, y - sz / 2), color=light,
                                    opacity=(1 - age) * (0.95, 0.55, 0.35, 0.2)[j])

        for b in self._bursts:
            if b['t0'] is None:
                continue
            age = elapsed - b['t0']
            if age >= 1.1:
                b['t0'] = None
                bui.imagewidget(edit=b['w'], opacity=0.0)
                continue
            x = b['x'] + b['vx'] * age
            y = b['y'] + b['vy'] * age - 70.0 * age * age
            sz = 16 * (1 - 0.4 * age / 1.1)
            bui.imagewidget(edit=b['w'], position=(x - sz / 2, y - sz / 2), size=(sz, sz),
                            color=b['col'], opacity=0.9 * (1 - age / 1.1) ** 1.2)


class _sk_skin:
    def __init__(self, root, w, h, theme, level, cards, halos=None, radius=18.0) -> None:
        self._items: List[Tuple[_sk_card, str]] = []
        self._items.append((_sk_card(root, 0, 0, w, h, radius, bw=2.0), 'body'))
        for x, y, cw, ch, r, kind in cards:
            self._items.append((_sk_card(root, x, y, cw, ch, r), kind))
        self.fx = _sk_fxlayer(root, w, h, level, theme, halos, rim=_sk_rounded_rim(w, h, radius, 5.0))
        self.pal: Dict[str, Any] = _sk_palette(theme['a'])
        self.recolor(theme['a'])

    def recolor(self, rgb) -> None:
        pal = _sk_palette(rgb)
        self.pal = pal
        kinds = _sk_kind_colors(pal)
        for card, kind in self._items:
            fill, edge = kinds[kind]
            card.recolor(edge, fill)




def _sk_cfg():
    cfg = babase.app.config
    theme = _sk_get_theme(cfg.get(_SK_CFG_THEME, 'Aurora'))
    try:
        speed = float(cfg.get(_SK_CFG_SPEED, 1.0))
    except Exception:
        speed = 1.0
    lvl = cfg.get(_SK_CFG_FX, 2)
    return theme, speed, (lvl if lvl in (0, 1, 2) else 2)


def _sk_color_now():
    theme, speed, _lvl = _sk_cfg()
    return _sk_theme_rgb(theme, time.time() - _SK_T0, speed)


_SK_LIVE = []


class _SkRoot:
    """Draws the animated skin behind a window's own widgets."""

    def __init__(self, root, w, h):
        theme, self.speed, lvl = _sk_cfg()
        self.root = root
        self.theme = theme
        self.alive = True
        self._n = 0
        self.color = _sk_theme_rgb(theme, time.time() - _SK_T0, self.speed)
        self.skin = _sk_skin(root, w, h, theme, lvl, [], None)
        self.skin.recolor(self.color)
        self._timer = bui.AppTimer(0.05, bui.WeakCall(self._tick), repeat=True)

    def _tick(self):
        try:
            if not self.root.exists():
                self.alive = False
                self._timer = None
                return
            el = time.time() - _SK_T0
            self.color = _sk_theme_rgb(self.theme, el, self.speed)
            self._n += 1
            self.skin.fx.tick(el, self.color, self.speed)
            if self._n % 4 == 0:
                self.skin.recolor(self.color)
        except Exception:
            pass


def _sk_plain(**kw):
    return bui.containerwidget(**kw)


def _sk_root(**kw):
    color = kw.pop('color', None)
    kw['background'] = False
    root = bui.containerwidget(**kw)
    try:
        w, h = kw['size']
        _SK_LIVE[:] = [x for x in _SK_LIVE if x.alive]
        _SK_LIVE.append(_SkRoot(root, float(w), float(h)))
    except Exception:
        try:
            if color is not None:
                bui.containerwidget(edit=root, background=True, color=color)
        except Exception:
            pass
    return root


def _sk_remap(color):
    """Map an old hard-coded button color onto the themed palette."""
    r, g, b = color[0], color[1], color[2]
    pal = _sk_palette(_sk_color_now())
    rgb = _sk_color_now()
    if r > 0.3 and r > g * 1.7 and r > b * 1.7:
        return _sk_danger_color(rgb), pal['text']
    if g > 0.3 and g > r * 1.4 and g > b * 1.2:
        return _sk_join_color(rgb), (1, 1, 1)
    return pal['accent'], pal['text']


def _sk_btn(**kw):
    try:
        if kw.get('label', None) != '' and kw.get('color') is not None:
            c, t = _sk_remap(kw['color'])
            kw['color'] = c
            if 'edit' not in kw or 'textcolor' in kw:
                kw['textcolor'] = t
        elif 'edit' not in kw and kw.get('label', None) != '':
            c, t = _sk_remap((0.5, 0.5, 0.5))
            kw['color'] = c
            kw['textcolor'] = t
    except Exception:
        pass
    return bw(**kw)


def _sk_txt(**kw):
    """Anchor-based text: never spills out of its original box.

    Every static label that had a box (size) is turned into a point-anchored
    label (like the Ally Manager mod) with maxwidth = box width, so long
    text is squeezed instead of sticking out. Persian labels are RTL."""
    try:
        size = kw.get('size')
        pos = kw.get('position')
        if (size and pos and size[0] > 0 and 'text' in kw
                and not kw.get('editable') and not kw.get('selectable')):
            w, h = size
            x, y = pos
            text = kw.get('text')
            ha = kw.get('h_align', 'left')
            va = kw.get('v_align', 'center')
            if isinstance(text, str) and ha == 'left' and _SK_RTL.search(text):
                ha = 'right'
            ax = x if ha == 'left' else (x + w / 2 if ha == 'center' else x + w)
            ay = y + h / 2 if va == 'center' else (y + h if va == 'top' else y)
            mw = kw.get('maxwidth')
            kw['position'] = (ax, ay)
            kw['size'] = (0, 0)
            kw['h_align'] = ha
            kw['v_align'] = va
            kw['maxwidth'] = min(mw, w) if mw else w
    except Exception:
        pass
    return bui.textwidget(**kw)


def _widget_exists(widget):
    if widget is None:
        return False
    try:
        return bui.exists(widget)
    except AttributeError:
        pass
    except Exception:
        return False
    try:
        return babase.exists(widget)
    except AttributeError:
        pass
    except Exception:
        return False
    return True
X_OFFSET = -350
Y_FROM_TOP = 363
BTN_SIZE = 34
IP_X_OFFSET = -290
IP_Y_FROM_TOP = 363
IP_BTN_SIZE = 34
FIX_X_OFFSET = -230
FIX_Y_FROM_TOP = 363
FIX_BTN_SIZE = 34
CALC_X_OFFSET = -170
CALC_Y_FROM_TOP = 363
CALC_BTN_SIZE = 34
BON_X_OFFSET = -110
BON_Y_FROM_TOP = 363
BON_BTN_SIZE = 34
MLON_X_OFFSET = -50
MLON_Y_FROM_TOP = 363
MLON_BTN_SIZE = 34
CALC_PANEL_WIDTH = 900
CALC_PANEL_HEIGHT = 700
CALC_PANEL_X_OFFSET = 0
CALC_PANEL_COLOR = (1.0, 0.78, 0.08)
CALC_KEY_COLOR = (0.015, 0.015, 0.02)
CALC_EQUALS_COLOR = (0.015, 0.015, 0.02)
CALC_EQUALS_ARMED_COLOR = (0.7, 0.15, 0.2)
CALC_CLOSE_COLOR = (0.015, 0.015, 0.02)
CALC_DISPLAY_COLOR = (0.15, 0.85, 0.9)
CALC_CONFIRM_TIMEOUT = 2.5
_DEFAULT_COLORS = {'ping': {'bg': (0.0, 0.0, 0.0), 'text': (1.0, 0.9, 0.0)}, 'ip': {'bg': (0.0, 0.0, 0.0), 'text': (0.2, 1.0, 0.2)}, 'calc': {'bg': (0.0, 0.0, 0.0), 'text': (1.0, 1.0, 1.0)}, 'bon': {'bg': (0.0, 0.0, 0.0), 'text': (1.0, 1.0, 1.0)}, 'mlon': {'bg': (0.0, 0.0, 0.0), 'text': (0.2, 1.0, 0.2)}, 'fix': {'bg': (0.0, 0.0, 0.0), 'text': (0.55, 0.85, 1.0)}, 'radar': {'bg': (0.0, 0.0, 0.0), 'text': (0.2, 0.95, 0.7)}}
_LABELS = {'ping': '📶', 'ip': '🎯', 'calc': '🧮', 'bon': '⌛', 'mlon': 'Bon', 'fix': '💳', 'radar': 'Radar'}
_CONFIG_KEY = 'StudioBon Icon Colors'

def _load_colors():
    saved = {}
    try:
        raw = babase.app.config.get(_CONFIG_KEY)
        if isinstance(raw, dict):
            saved = raw
    except Exception:
        saved = {}
    colors = {}
    for key, default in _DEFAULT_COLORS.items():
        entry = saved.get(key) if isinstance(saved.get(key), dict) else {}
        try:
            bg = tuple(entry.get('bg', default['bg']))
            if len(bg) != 3:
                bg = default['bg']
        except Exception:
            bg = default['bg']
        try:
            text = tuple(entry.get('text', default['text']))
            if len(text) != 3:
                text = default['text']
        except Exception:
            text = default['text']
        colors[key] = {'bg': bg, 'text': text}
    return colors
_colors = _load_colors()
_live_buttons = {'ping': None, 'ip': None, 'calc': None, 'bon': None, 'mlon': None, 'fix': None, 'radar': None}

def _save_colors():
    try:
        babase.app.config[_CONFIG_KEY] = {key: {'bg': list(val['bg']), 'text': list(val['text'])} for key, val in _colors.items()}
        babase.app.config.commit()
    except Exception as e:
        try:
            push(f'StudioBon: خطا در ذخیره\u200cی تنظیمات: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass

def _apply_color(key, which, color):
    _colors[key][which] = color
    _save_colors()
    widget = _live_buttons.get(key)
    if widget is not None and _widget_exists(widget):
        try:
            if which == 'bg':
                _sk_btn(edit=widget, color=color)
            else:
                _sk_btn(edit=widget, textcolor=color)
        except Exception:
            pass
_DEFAULT_LAYOUT = {'ping': {'x': X_OFFSET, 'y': Y_FROM_TOP, 'size': BTN_SIZE, 'shape': 'square'}, 'ip': {'x': IP_X_OFFSET, 'y': IP_Y_FROM_TOP, 'size': IP_BTN_SIZE, 'shape': 'square'}, 'calc': {'x': CALC_X_OFFSET, 'y': CALC_Y_FROM_TOP, 'size': CALC_BTN_SIZE, 'shape': 'square'}, 'bon': {'x': BON_X_OFFSET, 'y': BON_Y_FROM_TOP, 'size': BON_BTN_SIZE, 'shape': 'square'}, 'mlon': {'x': MLON_X_OFFSET, 'y': MLON_Y_FROM_TOP, 'size': MLON_BTN_SIZE, 'shape': 'square'}, 'fix': {'x': FIX_X_OFFSET, 'y': FIX_Y_FROM_TOP, 'size': FIX_BTN_SIZE, 'shape': 'square'}, 'radar': {'x': -410, 'y': 363, 'size': 34, 'shape': 'square'}}
_LAYOUT_LIMITS = {'x': (-500, 0), 'y': (20, 600), 'size': (18, 70)}
_LAYOUT_STEP = {'x': 10, 'y': 10, 'size': 4}
_SHAPES = ['square', 'rectangle']
_SHAPE_LABELS = {'square': '🔲 مربع', 'rectangle': '▭ مستطیل'}
_CONFIG_KEY_LAYOUT = 'StudioBon Icon Layout'

def _load_layout():
    saved = {}
    try:
        raw = babase.app.config.get(_CONFIG_KEY_LAYOUT)
        if isinstance(raw, dict):
            saved = raw
    except Exception:
        saved = {}
    layout = {}
    for key, default in _DEFAULT_LAYOUT.items():
        entry = saved.get(key) if isinstance(saved.get(key), dict) else {}
        try:
            x = int(entry.get('x', default['x']))
        except Exception:
            x = default['x']
        try:
            y = int(entry.get('y', default['y']))
        except Exception:
            y = default['y']
        try:
            size = int(entry.get('size', default['size']))
        except Exception:
            size = default['size']
        shape = entry.get('shape', default['shape'])
        if shape not in _SHAPES:
            shape = default['shape']
        layout[key] = {'x': x, 'y': y, 'size': size, 'shape': shape}
    return layout
_layout = _load_layout()
_live_party_window_ref = None
_live_party_root = None
_live_party_dims = (0, 0)

def _get_live_party_window():
    if _live_party_window_ref is None:
        return None
    return _live_party_window_ref()

def _save_layout():
    try:
        babase.app.config[_CONFIG_KEY_LAYOUT] = {key: {'x': val['x'], 'y': val['y'], 'size': val['size'], 'shape': val['shape']} for key, val in _layout.items()}
        babase.app.config.commit()
    except Exception as e:
        try:
            push(f'StudioBon: خطا در ذخیره\u200cی جا/اندازه: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass

def _clamp(value, field):
    lo, hi = _LAYOUT_LIMITS[field]
    return max(lo, min(hi, value))

def _shape_button_type(shape):
    return 'square'

def _shape_size(base_size, shape):
    if shape == 'rectangle':
        return (int(base_size * 1.6), base_size)
    return (base_size, base_size)

def _create_icon_button(key):
    if _live_party_root is None or not _widget_exists(_live_party_root):
        return None
    cfg = _layout[key]
    size = _shape_size(cfg['size'], cfg['shape'])
    px, py = _live_party_dims
    try:
        btn = bw(parent=_live_party_root, position=(px + cfg['x'], py - cfg['y']), size=size, button_type=_shape_button_type(cfg['shape']), label=_LABELS[key], text_scale=0.9 if key == 'calc' else 1.1, color=_colors[key]['bg'], textcolor=_colors[key]['text'], autoselect=True, on_activate_call=_BUTTON_CALLBACKS[key])
    except Exception:
        return None
    _live_buttons[key] = btn
    return btn

def _refresh_icon_button(key, shape_changed):
    widget = _live_buttons.get(key)
    cfg = _layout[key]
    if widget is None or not _widget_exists(widget):
        return
    if shape_changed:
        deleted = False
        try:
            bui.widget(edit=widget, delete=True)
            deleted = True
        except Exception:
            deleted = False
        if deleted:
            _create_icon_button(key)
            return
    try:
        size = _shape_size(cfg['size'], cfg['shape'])
        px, py = _live_party_dims
        bw(edit=widget, position=(px + cfg['x'], py - cfg['y']), size=size)
    except Exception:
        pass

def _apply_layout(key, **updates):
    for field in ('x', 'y', 'size'):
        if field in updates:
            _layout[key][field] = _clamp(int(updates[field]), field)
    shape_changed = False
    if 'shape' in updates and updates['shape'] in _SHAPES:
        shape_changed = _layout[key]['shape'] != updates['shape']
        _layout[key]['shape'] = updates['shape']
    _save_layout()
    _refresh_icon_button(key, shape_changed)
_server_ip = '127.0.0.1'
_server_port = 43210
current_ping = 0.0
_orig_connect_to_party = bs.connect_to_party
_orig_disconnect_from_host = bs.disconnect_from_host

def _new_connect_to_party(address, port=43210, print_progress=False):
    global _server_ip, _server_port, _game_session_started_at
    _server_ip = address
    _server_port = port
    result = _orig_connect_to_party(address, port, print_progress)
    _game_session_started_at = time.time()
    try:
        _sb_schedule_welcome()
        _sb_reset_radar_stats()
        _sb_enemy_announced_this_session.clear()
        teck(2.0, _sb_check_enemy_roster)
    except Exception:
        pass
    return result

def _new_disconnect_from_host():
    global _server_ip, _server_port, _game_session_started_at
    try:
        _sb_cancel_welcome()
    except Exception:
        pass
    _server_ip = '127.0.0.1'
    _server_port = 43210
    _game_session_started_at = None
    return _orig_disconnect_from_host()
bs.connect_to_party = _new_connect_to_party
bs.disconnect_from_host = _new_disconnect_from_host

class _PingThread(threading.Thread):

    def __init__(self):
        super().__init__(daemon=True)
        self.running = True

    def run(self):
        global current_ping
        while self.running:
            try:
                if _server_ip != '127.0.0.1' and _server_port != 43210:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    sock.settimeout(1)
                    start = time.time()
                    sock.sendto(b'\x0b', (_server_ip, _server_port))
                    try:
                        data, _addr = sock.recvfrom(10)
                        current_ping = round((time.time() - start) * 1000.0) if data == b'\x0c' else 999
                    except socket.timeout:
                        current_ping = 999
                    except Exception:
                        current_ping = 0
                    finally:
                        sock.close()
                else:
                    current_ping = 0
            except Exception:
                current_ping = 0
            time.sleep(1)

    def stop(self):
        self.running = False
_ping_thread = _PingThread()
_ping_thread.start()

def _on_ping_press():
    try:
        ping = int(current_ping)
        n = '\u200e%d\u200ems' % ping
        if ping > 39:
            bs.chatmessage('❌️ Pingam Rid ! : %s' % n)
        else:
            bs.chatmessage('📶 My Ping Now : %s' % n)
    except Exception as e:
        try:
            push(f'StudioBon error: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass

def _on_ip_press():
    try:
        _open_smart_target()
    except Exception as e:
        try:
            push(f'StudioBon error: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass
_J_MONTH_NAMES = ['فروردین', 'اردیبهشت', 'خرداد', 'تیر', 'مرداد', 'شهریور', 'مهر', 'آبان', 'آذر', 'دی', 'بهمن', 'اسفند']
_WEEKDAY_EN = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
_OP_MAP = {'÷': '/', '×': '*', '−': '-'}
_calc_window = None
_autobuy_enabled = False
_autobuy_seen_messages = {}
_autobuy_poll_running = False
_autobuy_recent_codes = {}
_sb_v3_handled_purchase_codes = {}
_SB_BUY_CODE_TTL = 20.0
_SB_BUY_CONFIRM_DELAY = 0.2
_SB_BUY_SLOW_SCAN = 0.2
_SB_BUY_FAST_SCAN = 0.01
_AUTOBUY_CODE_RE = re.compile('(?<![A-Za-z0-9])s(\\d{2,4})(?!\\d)', re.I)
_sb_buy_last_list = []
_sb_buy_generation = 0

def _autobuy_snapshot():
    try:
        getter = getattr(bs, 'get_chat_messages', None)
        vals = getter() if callable(getter) else []
        return [str(x) for x in vals or []]
    except Exception:
        return []

def _sb_buy_overlap(previous, current):
    limit = min(len(previous), len(current))
    for count in range(limit, 0, -1):
        if previous[-count:] == current[:count]:
            return count
    return 0

def _sb_buy_any_mode():
    return bool(_autobuy_enabled or _sb_v3_danger_enabled or _sb_v3_secure_enabled)

def _sb_buy_dispatch(msg):
    if _sb_v3_secure_enabled:
        _sb_v3_process_secure_message(msg)
    elif _sb_v3_danger_enabled:
        _sb_v3_process_danger_message(msg)
    elif _autobuy_enabled:
        _autobuy_process_message(msg)

def _sb_buy_process_new():
    global _sb_buy_last_list
    current = _autobuy_snapshot()
    if current == _sb_buy_last_list:
        return
    fresh = current[_sb_buy_overlap(_sb_buy_last_list, current):]
    _sb_buy_last_list = current
    for message in fresh:
        if not _sb_buy_any_mode():
            break
        try:
            _sb_buy_dispatch(message)
        except Exception:
            pass

def _sb_buy_scan(generation):
    global _autobuy_poll_running
    if generation != _sb_buy_generation:
        return
    if not _sb_buy_any_mode():
        _autobuy_poll_running = False
        return
    try:
        _sb_buy_process_new()
    except Exception:
        pass
    teck(_SB_BUY_FAST_SCAN if _sb_v3_secure_enabled else _SB_BUY_SLOW_SCAN, lambda g=generation: _sb_buy_scan(g))

def _sb_buy_begin():
    global _sb_buy_last_list, _sb_buy_generation, _autobuy_poll_running
    _sb_buy_last_list = _autobuy_snapshot()
    _sb_buy_generation += 1
    _autobuy_poll_running = True
    teck(0.0, lambda g=_sb_buy_generation: _sb_buy_scan(g))

def _sb_buy_poke():
    if _sb_buy_any_mode():
        try:
            _sb_buy_process_new()
        except Exception:
            pass

def _autobuy_toggle():
    global _autobuy_enabled
    _autobuy_enabled = not _autobuy_enabled
    if _autobuy_enabled:
        global _sb_v3_danger_enabled, _sb_v3_secure_enabled
        global _sb_v3_secure_waiting_code, _sb_v3_secure_pending
        _sb_v3_danger_enabled = False
        _sb_v3_secure_enabled = False
        _sb_v3_secure_waiting_code = False
        _sb_v3_secure_pending = None
        _sb_buy_begin()
        try:
            push('AutoBuy ON 💸', color=(0.2, 1.0, 0.35))
        except Exception:
            pass
    else:
        try:
            push('AutoBuy OFF 📤', color=(1.0, 0.65, 0.2))
        except Exception:
            pass
    try:
        _sb_v3_refresh_status()
    except Exception:
        pass

def _autobuy_process_message(msg):
    if not _autobuy_enabled or _sb_v3_danger_enabled or _sb_v3_secure_enabled:
        return
    try:
        match = _AUTOBUY_CODE_RE.search(str(msg))
        if not match:
            return
        code = 's' + match.group(1)
        if not _sb_v3_claim_purchase_code(code):
            return
        _autobuy_recent_codes[code] = time.monotonic()
        bs.chatmessage('b ' + code)
    except Exception:
        pass

def _autobuy_handle_incoming(msg):
    _sb_buy_poke()
_sb_v3_danger_enabled = False
_sb_v3_secure_enabled = False
_sb_v3_secure_waiting_code = False
_sb_v3_secure_pending = None
_sb_v3_items = {}
_sb_v3_config_key = 'StudioBon V3-A Item Limits'
_sb_v3_main_window = None
_sb_v3_settings_window = None
_sb_v3_item_name_widget = None
_sb_v3_item_price_widget = None
_sb_v3_item_quantity_widget = None
_sb_v3_danger_seen = {}
_sb_v3_status_widgets = {}
try:
    _saved_v3_items = babase.app.config.get(_sb_v3_config_key, {})
    if isinstance(_saved_v3_items, dict):
        for _k, _v in _saved_v3_items.items():
            try:
                _price = float(_v.get('price', 0)) if isinstance(_v, dict) else float(_v)
                _qty = int(_v.get('quantity', 1)) if isinstance(_v, dict) else 1
                if str(_k).strip() and _price > 0 and (_qty > 0):
                    _sb_v3_items[str(_k).strip()] = {'price': _price, 'quantity': _qty}
            except Exception:
                pass
except Exception:
    _sb_v3_items = {}

def _sb_v3_close(win):
    try:
        if win is not None and _widget_exists(win):
            bui.containerwidget(edit=win, transition='out_scale')
    except Exception:
        pass

def _sb_v3_status_text():
    return ('وضعیت خرید عادی: ' + ('روشن' if _autobuy_enabled else 'خاموش'), 'وضعیت خرید خطرناک: ' + ('روشن' if _sb_v3_danger_enabled else 'خاموش'), 'وضعیت خرید امن: ' + ('روشن' if _sb_v3_secure_enabled else 'خاموش'))

def _sb_v3_refresh_status():
    try:
        for i, label in enumerate(_sb_v3_status_text()):
            widget = _sb_v3_status_widgets.get(i)
            if widget is not None and _widget_exists(widget):
                bui.textwidget(edit=widget, text=label)
    except Exception:
        pass

def _atm_play(name):
    try:
        if not globals().get('_bm_sound_on', True):
            return
        bui.getsound(name).play()
    except Exception:
        pass

def _atm_mix(a, b, t):
    return tuple((a[i] + (b[i] - a[i]) * t for i in range(3)))

def _atm_ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

class _SBATMPanel:
    W, H = (560, 700)
    GLASS = (44, 340, 472, 278)

    def __init__(self):
        W, H = (self.W, self.H)
        self._closed = False
        self._t0 = time.monotonic()
        self._skip = 0.0
        self._last = 0.0
        self._n = 0
        self._delay = 0.05
        self._cost = 0.0
        self.errors = 0
        self.status_widgets = {}
        self._glass_bands = []
        self._marquee = []
        self._leds = []
        self._scan = None
        self._events = []
        self._card_next = 3.0
        self._card_t0 = None
        self._flash = 0.0
        self.root = bui.containerwidget(size=(W, H), scale=0.8, stack_offset=(0, 0), color=(0.12, 0.14, 0.18), transition='in_scale')
        root = self.root
        self._build_body(root, W, H)
        self._build_sign(root)
        self._build_screen(root)
        self._build_deck(root)
        self._build_particles(root)
        self._build_bottom(root)
        self._schedule(0.15, lambda: _atm_play('swish'))
        self._schedule(0.45, lambda: _atm_play('ding'))
        self._tick()

    def img(self, tex, x, y, w, h, color, op=1.0):
        return _bsl_img(self.root, tex, (x, y), (w, h), color, op)

    def box(self, x, y, w, h, base, light=0.35, dark=0.45, op=1.0):
        self.img('white', x, y, w, h, base, op)
        self.img('white', x, y + h - 2, w, 2, (1, 1, 1), light * op)
        self.img('white', x, y, w, 2, (0, 0, 0), dark * op)
        self.img('white', x, y, 2, h, (1, 1, 1), light * 0.4 * op)
        self.img('white', x + w - 2, y, 2, h, (0, 0, 0), dark * 0.6 * op)

    def _schedule(self, delay, fn):
        self._events.append((time.monotonic() - self._t0 + self._skip + delay, fn))

    def raised(self, x, y, w, h, label, text_col, color, callback, scale=0.74, depth=5):
        self.img('white', x - 2, y - depth - 4, w + 4, h + 3, (0, 0, 0), 0.45)
        self.img('white', x, y - depth, w, h, tuple((c * 0.38 for c in color)), 1.0)
        btn = bui.buttonwidget(parent=self.root, position=(x, y), size=(w, h), button_type='square', label=label, text_scale=scale, color=color, textcolor=text_col, autoselect=True, on_activate_call=callback)
        self.img('white', x + 2, y + h - 4, w - 4, 2.5, (1, 1, 1), 0.5)
        self.img('white', x + 2, y + h * 0.5, w - 4, h * 0.5 - 4, (1, 1, 1), 0.07)
        self.img('white', x + 1, y + 3, 2, h - 8, (1, 1, 1), 0.22)
        self.img('white', x + w - 3, y + 3, 2, h - 8, (0, 0, 0), 0.4)
        return btn

    def _build_body(self, root, W, H):
        bands = 22
        bh = (H - 12) / float(bands)
        top, bottom = ((0.27, 0.31, 0.37), (0.07, 0.09, 0.12))
        for i in range(bands):
            self.img('white', 6, H - 6 - (i + 1) * bh, W - 12, bh + 1, _atm_mix(top, bottom, i / float(bands - 1)))
        for i in range(6):
            self.img('white', 10, 30 + i * 105 + i * 37 % 40, W - 20, 1.4, (1, 1, 1), 0.035)
        self.img('white', 6, 6, 3, H - 12, (1, 1, 1), 0.2)
        self.img('white', W - 9, 6, 3, H - 12, (0, 0, 0), 0.45)
        for sx, sy in ((16, 16), (W - 28, 16), (16, H - 28), (W - 28, H - 28)):
            self.img('circle', sx, sy, 12, 12, (0.2, 0.21, 0.24))
            self.img('circle', sx + 1, sy + 1.5, 10, 10, (0.62, 0.65, 0.7))
            self.img('white', sx + 2, sy + 5.2, 8, 1.8, (0.18, 0.18, 0.2))

    def _build_sign(self, root):
        self.img('white', 28, 634, 504, 60, (0.02, 0.03, 0.03))
        self.img('white', 28, 692, 504, 2, (1, 1, 1), 0.3)
        bands = 8
        top, bottom = ((0.17, 0.75, 0.32), (0.05, 0.3, 0.12))
        self._sign_bands = []
        for i in range(bands):
            h = 48 / float(bands)
            self._sign_bands.append(self.img('white', 33, 640 + 48 - (i + 1) * h, 494, h + 0.6, _atm_mix(top, bottom, i / float(bands - 1))))
        self.img('white', 33, 664, 494, 24, (1, 1, 1), 0.1)
        bui.textwidget(parent=root, text='💶سرویس آسان پرداخت بانک استودیوبون💳', position=(280, 664), size=(0, 0), h_align='center', v_align='center', color=(1, 1, 1), scale=0.95, maxwidth=470, shadow=1.0, flatness=0.0)
        for i in range(16):
            x = 44 + i * 31
            self._marquee.append((self.img('circle', x, 640.5, 6, 6, (1.0, 0.95, 0.5), 0.2), self.img('circle', x, 683.5, 6, 6, (1.0, 0.95, 0.5), 0.2)))

    def _build_screen(self, root):
        gx, gy, gw, gh = self.GLASS
        self.img('white', 26, 322, 508, 314, (0.02, 0.025, 0.03))
        self.img('white', 26, 634, 508, 2, (1, 1, 1), 0.22)
        self.img('white', 26, 322, 508, 2, (1, 1, 1), 0.1)
        self.img('white', 30, 326, 500, 306, (0.07, 0.08, 0.1))
        self.img('white', 30, 326, 500, 3, (0, 0, 0), 0.6)
        bands = 16
        self._glass_top, self._glass_bot = ((0.04, 0.27, 0.38), (0.01, 0.07, 0.13))
        for i in range(bands):
            h = gh / float(bands)
            self._glass_bands.append(self.img('white', gx, gy + gh - (i + 1) * h, gw, h + 0.6, _atm_mix(self._glass_top, self._glass_bot, i / float(bands - 1))))
        self.img('circle', gx + 14, gy + gh * 0.45, gw * 0.58, gh * 0.62, (1, 1, 1), 0.035)
        self._scan = self.img('white', gx, gy, gw, 9, (0.45, 0.92, 1.0), 0.07)
        self.img('white', gx, gy + gh - 2, gw, 2, (0.5, 0.9, 1.0), 0.25)
        self._tiles = [('روشن/خاموش کردن آسان خرید عادی', (1.0, 0.92, 0.25), (0, 0, 0), self._on_normal), ('خرید در لحظه بدون نیاز به ارسال عدد ۱', (1.0, 0.92, 0.25), (0, 0, 0), self._on_warning), ('تنظیم قیمت خرید/خرید سریع امن', (0.12, 0.45, 0.95), (1, 1, 1), self._on_settings), ('غیرفعال کردن خرید خودکار خطرناک', (1.0, 0.82, 0.15), (1, 0, 0), self._on_disable_danger)]
        for i, (label, color, tcol, call) in enumerate(self._tiles):
            self.raised(64, 566 - i * 46, 432, 38, label, tcol, color, call, 0.72, 4)
        self.img('white', 64, 416, 432, 1.5, (0.5, 0.9, 1.0), 0.3)
        texts = _sb_v3_status_text()
        for i, label in enumerate(texts):
            y = 400 - i * 24
            self.status_widgets[i] = bui.textwidget(parent=self.root, text=label, position=(280, y), size=(0, 0), h_align='center', v_align='center', color=(1, 1, 1), scale=0.72, maxwidth=380)
            led = self.img('circle', 470, y - 7, 14, 14, (0.5, 0.1, 0.1))
            halo = self.img('circle', 466, y - 11, 22, 22, (1, 1, 1), 0.0)
            self._leds.append((led, halo))
            self.img('circle', 63, y - 5, 10, 10, (0.5, 0.9, 1.0), 0.45)

    def _build_deck(self, root):
        self.box(30, 92, 500, 226, (0.13, 0.15, 0.18), 0.1, 0.6)
        self.box(40, 158, 214, 154, (0.05, 0.06, 0.08), 0.12, 0.5)
        keys = ['۱', '۲', '۳', '۴', '۵', '۶', '۷', '۸', '۹', '*', '۰', '#']
        for i, k in enumerate(keys):
            r, c = divmod(i, 3)
            self.raised(50 + c * 68, 274 - r * 36, 62, 28, k, (0.08, 0.09, 0.12), (0.74, 0.77, 0.82), lambda k=k: self._on_key(k), 0.8, 4)
        self.raised(48, 106, 200, 44, 'بستن', (1, 1, 1), (0.82, 0.1, 0.1), self._on_close, 0.85, 6)
        self.box(284, 236, 240, 86, (0.06, 0.07, 0.09), 0.14, 0.5)
        self.img('white', 296, 242, 216, 44, (0.02, 0.02, 0.03))
        self._card = [self.img('white', 340, 246, 62, 30, (0.18, 0.4, 0.85)), self.img('white', 340, 261, 62, 6, (0.06, 0.06, 0.08)), self.img('white', 348, 266, 12, 7, (1.0, 0.82, 0.3))]
        self.img('white', 296, 244, 216, 40, (0.1, 0.11, 0.14))
        self.img('white', 296, 282, 216, 2, (1, 1, 1), 0.18)
        self.img('white', 310, 256, 188, 7, (0, 0, 0))
        self._reader_led = [self.img('circle', 300 + i * 22, 257.5, 8, 8, (0.1, 0.5, 0.2)) for i in range(2)]
        self._reader_led += [self.img('circle', 492 - i * 22, 257.5, 8, 8, (0.1, 0.5, 0.2)) for i in range(2)]
        self.box(284, 144, 240, 88, (0.06, 0.07, 0.09), 0.14, 0.5)
        self.img('white', 298, 150, 212, 38, (0.015, 0.02, 0.025))
        self.img('white', 298, 150, 212, 2, (1, 1, 1), 0.12)
        self._notes = []
        for k in range(3):
            parts = [self.img('white', 0, -200, 92, 32, (0.55, 0.82, 0.55), 0.0), self.img('white', 0, -200, 84, 24, (0.38, 0.65, 0.42), 0.0), self.img('circle', 0, -200, 18, 18, (0.85, 0.95, 0.8), 0.0)]
            self._notes.append(dict(parts=parts, t0=None, x=0.0))
        self.img('white', 298, 186, 212, 40, (0.1, 0.11, 0.14))
        self.img('white', 298, 224, 212, 2, (1, 1, 1), 0.22)
        self.img('white', 298, 186, 212, 3, (0, 0, 0), 0.7)
        self.img('white', 312, 194, 184, 6, (0, 0, 0))
        self._disp_led = self.img('circle', 396, 206, 12, 12, (0.1, 0.5, 0.2))
        self.box(284, 100, 240, 34, (0.06, 0.07, 0.09), 0.14, 0.5)
        self.img('white', 330, 114, 148, 6, (0, 0, 0))
        self.img('white', 334, 120, 140, 1.5, (1, 1, 1), 0.2)

    def _build_particles(self, root):
        self._coins = []
        for k in range(8):
            parts = [self.img('circle', 0, -200, 18, 18, (0.78, 0.55, 0.08), 0.0), self.img('circle', 0, -200, 14, 14, (1.0, 0.82, 0.22), 0.0), self.img('circle', 0, -200, 6, 6, (1.0, 0.97, 0.7), 0.0)]
            self._coins.append(dict(parts=parts, active=False, x=0.0, y=0.0, vx=0.0, vy=0.0, t0=0.0, bounced=False))

    def _build_bottom(self, root):
        self.box(30, 14, 500, 70, (0.08, 0.09, 0.11), 0.1, 0.5)
        for row in range(2):
            for i in range(28):
                self.img('white', 52 + i * 16, 52 - row * 14, 10, 4, (0, 0, 0), 0.8)
                self.img('white', 52 + i * 16, 55.5 - row * 14, 10, 1, (1, 1, 1), 0.1)
        self._power_led = self.img('circle', 506, 22, 9, 9, (0.2, 1.0, 0.4))

    def _on_key(self, k):
        _atm_play('deek')

    def _on_close(self):
        _atm_play('swish')
        self._closed = True
        _sb_v3_close(self.root)

    def _on_normal(self):
        _autobuy_toggle()
        if _autobuy_enabled:
            self.dispense(3)
            self.coins(6)
            _atm_play('cashRegister')
            for d in (0.35, 0.5, 0.68):
                self._schedule(d, lambda: _atm_play('ding'))
        else:
            _atm_play('deek')

    def _on_warning(self):
        _atm_play('swish')
        self._flash = 1.0
        _sb_v3_open_warning()

    def _on_settings(self):
        _atm_play('ding')
        self.coins(3)
        self._schedule(0.18, lambda: _atm_play('ding'))
        _sb_v3_open_settings()

    def _on_disable_danger(self):
        _atm_play('deek')
        _sb_v3_disable_danger()

    def dispense(self, count):
        now = time.monotonic() - self._t0 + self._skip
        for k in range(min(count, len(self._notes))):
            note = self._notes[k]
            note['t0'] = now + 0.12 + k * 0.28
            note['x'] = 330 + k * 38 + k % 2 * 6
            self._schedule(0.12 + k * 0.28, lambda: _atm_play('swish'))

    def coins(self, count):
        now = time.monotonic() - self._t0 + self._skip
        import random as _atm_random
        for k, coin in enumerate(self._coins[:count]):
            coin.update(active=True, t0=now + 0.25 + k * 0.07, x=330 + _atm_random.uniform(0, 150), y=160.0, vx=_atm_random.uniform(-40, 40), vy=_atm_random.uniform(210, 330), bounced=False)

    def _guard(self, fn, *args):
        try:
            fn(*args)
        except Exception:
            self.errors += 1

    def _tick(self):
        if self._closed:
            return
        try:
            if not _widget_exists(self.root):
                self._closed = True
                return
        except Exception:
            pass
        began = time.perf_counter()
        t = time.monotonic() - self._t0 + self._skip
        dt = max(0.0, min(0.25, t - self._last))
        self._last = t
        self._n += 1
        due = [e for e in self._events if e[0] <= t]
        if due:
            self._events = [e for e in self._events if e[0] > t]
            for _when, fn in due:
                self._guard(fn)
        self._guard(self._update_screen, t)
        self._guard(self._update_leds, t)
        self._guard(self._update_card, t)
        self._guard(self._update_notes, t)
        self._guard(self._update_coins, t, dt)
        if self._n % 2 == 0:
            self._guard(self._update_marquee, t)
        cost = time.perf_counter() - began
        self._cost = self._cost * 0.8 + cost * 0.2
        if self._cost > 0.03:
            self._delay = min(0.09, self._delay * 1.15)
        elif self._cost < 0.012:
            self._delay = max(0.045, self._delay * 0.95)
        try:
            teck(self._delay, bui.WeakCall(self._tick))
        except Exception:
            pass

    def _update_screen(self, t):
        gx, gy, gw, gh = self.GLASS
        boot = min(1.0, t / 1.1)
        if boot < 1.0:
            level = boot * (0.55 + 0.45 * (1 if int(t * 22) % 3 else 0.4))
        else:
            level = 0.94 + 0.06 * math.sin(t * 1.6)
        if self._flash > 0.0:
            self._flash = max(0.0, self._flash - 0.08)
        n = len(self._glass_bands)
        for i, w in enumerate(self._glass_bands):
            col = _atm_mix(self._glass_top, self._glass_bot, i / float(n - 1))
            col = tuple((c * level for c in col))
            if self._flash > 0.0:
                col = (min(1.0, col[0] + 0.35 * self._flash), col[1], col[2])
            _bsl_edit(w, color=col)
        sweep = t % 3.2 / 3.2
        _bsl_edit(self._scan, position=(gx, gy + (gh - 9) * (1.0 - sweep)), opacity=0.07 * boot)

    def _update_leds(self, t):
        states = (bool(globals().get('_autobuy_enabled')), bool(globals().get('_sb_v3_danger_enabled')), bool(globals().get('_sb_v3_secure_enabled')))
        blink = 0.6 + 0.4 * math.sin(t * 7.0)
        on_colors = ((0.2, 1.0, 0.35), (1.0, 0.2, 0.15), (0.3, 0.8, 1.0))
        for i, (led, halo) in enumerate(self._leds):
            if states[i]:
                col = on_colors[i]
                k = blink if i == 1 else 1.0
                _bsl_edit(led, color=tuple((c * (0.75 + 0.25 * k) for c in col)))
                _bsl_edit(halo, color=col, opacity=0.3 * k)
            else:
                _bsl_edit(led, color=(0.3, 0.07, 0.07))
                _bsl_edit(halo, opacity=0.0)
        _bsl_edit(self._power_led, opacity=0.65 + 0.35 * math.sin(t * 2.4))
        any_on = any(states)
        _bsl_edit(self._disp_led, color=(0.2, 1.0, 0.35) if any_on else (0.1, 0.45, 0.2))

    def _update_marquee(self, t):
        n = len(self._marquee)
        head = t * 9.0 % n
        for i, (top, bot) in enumerate(self._marquee):
            d = (head - i) % n
            op = 0.95 if d < 1.0 else max(0.18, 0.75 - d * 0.11)
            _bsl_edit(top, opacity=op)
            _bsl_edit(bot, opacity=op)

    def _update_card(self, t):
        if self._card_t0 is None:
            if t >= self._card_next:
                self._card_t0 = t
                _atm_play('swish')
            else:
                return
        p = t - self._card_t0
        if p < 0.55:
            lift = _atm_ease(p / 0.55)
        elif p < 2.1:
            lift = 1.0
        elif p < 2.65:
            lift = 1.0 - _atm_ease((p - 2.1) / 0.55)
        else:
            self._card_t0 = None
            self._card_next = t + 8.0
            lift = 0.0
        y = 246 + 34 * lift
        for w, dx, dy in zip(self._card, (340, 340, 348), (0, 15, 20)):
            _bsl_edit(w, position=(dx, y + dy))
        blink = 0.5 + 0.5 * math.sin(t * 9.0)
        for k, led in enumerate(self._reader_led):
            if lift > 0.05:
                _bsl_edit(led, color=(0.2, 1.0, 0.35), opacity=0.55 + 0.45 * blink)
            else:
                _bsl_edit(led, color=(0.1, 0.5, 0.2), opacity=1.0)

    def _update_notes(self, t):
        for note in self._notes:
            t0 = note['t0']
            if t0 is None:
                continue
            p = t - t0
            if p < 0:
                continue
            if p > 2.6:
                for w in note['parts']:
                    _bsl_edit(w, opacity=0.0)
                note['t0'] = None
                continue
            slide = _atm_ease(p / 0.6)
            y = 190 - 36 * slide
            fade = 1.0 if p < 2.0 else max(0.0, (2.6 - p) / 0.6)
            x = note['x']
            body, inner, seal = note['parts']
            _bsl_edit(body, position=(x, y), opacity=fade)
            _bsl_edit(inner, position=(x + 4, y + 4), opacity=fade)
            _bsl_edit(seal, position=(x + 37, y + 7), opacity=0.8 * fade)

    def _update_coins(self, t, dt):
        for coin in self._coins:
            if not coin['active']:
                continue
            p = t - coin['t0']
            if p < 0:
                continue
            if p > 2.2:
                for w in coin['parts']:
                    _bsl_edit(w, opacity=0.0)
                coin['active'] = False
                continue
            coin['vy'] -= 900.0 * dt
            coin['x'] += coin['vx'] * dt
            coin['y'] += coin['vy'] * dt
            if coin['y'] < 160.0:
                coin['y'] = 160.0
                if not coin['bounced']:
                    coin['bounced'] = True
                    coin['vy'] = abs(coin['vy']) * 0.38
                    _atm_play('dingSmall')
                else:
                    coin['vy'] = 0.0
            fade = 1.0 if p < 1.6 else max(0.0, (2.2 - p) / 0.6)
            x, y = (coin['x'], coin['y'])
            a, b, c = coin['parts']
            squash = 0.55 + 0.45 * abs(math.cos(p * 9.0))
            _bsl_edit(a, position=(x - 9 * squash, y), size=(18 * squash, 18), opacity=fade)
            _bsl_edit(b, position=(x - 7 * squash, y + 2), size=(14 * squash, 14), opacity=fade)
            _bsl_edit(c, position=(x - 3 * squash - 2, y + 9), size=(6 * squash, 6), opacity=0.9 * fade)

def _sb_v3_open_main():
    global _sb_v3_main_window, _sb_v3_status_widgets
    try:
        panel = _SBATMPanel()
        _sb_v3_main_window = panel.root
        _sb_v3_status_widgets = panel.status_widgets
    except Exception:
        _sb_v3_open_main_classic()

def _sb_v3_open_main_classic():
    global _sb_v3_main_window, _sb_v3_status_widgets
    try:
        w = bui.containerwidget(size=(520, 610), scale=0.85, stack_offset=(0, 0), color=(0.2, 0.78, 0.3), transition='in_scale')
        _sb_v3_main_window = w
        _sb_v3_status_widgets = {}
        _sk_txt(parent=w, text='💶سرویس آسان پرداخت بانک استودیوبون💳', position=(260, 565), size=(480, 32), h_align='center', color=(1, 1, 1), scale=1.0)
        bui.buttonwidget(parent=w, position=(45, 505), size=(430, 42), label='روشن/خاموش کردن آسان خرید عادی', color=(1.0, 0.92, 0.25), textcolor=(0, 0, 0), on_activate_call=_autobuy_toggle)
        bui.buttonwidget(parent=w, position=(45, 445), size=(430, 42), label='خرید در لحظه بدون نیاز به ارسال عدد ۱', color=(1.0, 0.92, 0.25), textcolor=(0, 0, 0), on_activate_call=_sb_v3_open_warning)
        bui.buttonwidget(parent=w, position=(45, 385), size=(430, 42), label='تنظیم قیمت خرید/خرید سریع امن', color=(0.12, 0.45, 0.95), textcolor=(1, 1, 1), on_activate_call=_sb_v3_open_settings)
        bui.buttonwidget(parent=w, position=(45, 325), size=(430, 38), label='غیرفعال کردن خرید خودکار خطرناک', color=(1.0, 0.82, 0.15), textcolor=(1, 0, 0), on_activate_call=_sb_v3_disable_danger)
        for i, label in enumerate(_sb_v3_status_text()):
            _sb_v3_status_widgets[i] = _sk_txt(parent=w, text=label, position=(260, 265 - i * 32), size=(460, 25), h_align='center', color=(1, 1, 1), scale=0.75)
        bui.buttonwidget(parent=w, position=(170, 35), size=(180, 38), label='بستن', color=(0.15, 0.45, 0.2), textcolor=(1, 1, 1), on_activate_call=lambda: _sb_v3_close(w))
    except Exception as exc:
        try:
            push('StudioBon payment panel error: ' + str(exc), color=(1, 0.2, 0.2))
        except Exception:
            pass

def _sb_v3_open_warning():
    try:
        w = bui.containerwidget(size=(540, 650), scale=0.82, color=(0.78, 0.06, 0.08), transition='in_scale')
        _sk_txt(parent=w, text='⚠️ هشدار ⚠️', position=(270, 610), size=(490, 36), h_align='center', color=(1, 1, 1), scale=1.2)
        _warn_close = bui.buttonwidget(parent=w, position=(478, 602), size=(44, 40), button_type='square', label='✕', text_scale=0.9, color=(0.35, 0.04, 0.06), textcolor=(1, 1, 1), on_activate_call=lambda: _sb_v3_close(w))
        try:
            bui.containerwidget(edit=w, cancel_button=_warn_close)
        except Exception:
            pass
        scroll = bui.scrollwidget(parent=w, position=(25, 105), size=(490, 475), color=(0.62, 0.02, 0.04))
        content = bui.containerwidget(parent=scroll, size=(470, 800), background=False)
        warning = 'با فعال کردن این دکمه هر کد بعدی که\nارسال بشود به طور خودکار و بدون\nاجازه از شما خریداری میشود پس\nاطمینان حاصل فرمایید که به جز شما\nو شخص فروشنده قابل اعتمادتان\nفرد دیگری داخل سرور حضور نداشته باشد\nتا از کلاهبرداری جلوگیری شود\n\nمسئولیت استفاده از این قابلیت بر عهده\nخودتان است پس نهایت احتیاط را به خرج دهید\n\nارسال کد اشتباه یا قیمت اشتباه در چت بازی\nباعث میشود ایتم اشتباه با قیمت اشتباه خریداری شود.\nپس این قابلیت را همیشه خاموش نگهدارید مگر مواقع ضروری'
        _sk_txt(parent=content, text=warning, position=(20, 25), size=(430, 740), h_align='center', v_align='top', color=(1, 1, 1), scale=0.78)
        bui.buttonwidget(parent=w, position=(25, 35), size=(305, 45), label='مطلب رو خوندم/فعال کردن❗️', color=(0.12, 0.85, 0.2), textcolor=(1, 0, 0), on_activate_call=lambda: _sb_v3_enable_danger(w))
        bui.buttonwidget(parent=w, position=(345, 35), size=(170, 45), label='غیرفعال کردن', color=(0.95, 0.78, 0.12), textcolor=(1, 0, 0), on_activate_call=lambda: (_sb_v3_disable_danger(), _sb_v3_close(w)))
    except Exception as exc:
        try:
            push('Warning panel error: ' + str(exc), color=(1, 0.2, 0.2))
        except Exception:
            pass

def _sb_v3_enable_danger(win):
    global _sb_v3_danger_enabled, _sb_v3_danger_seen
    global _autobuy_enabled, _sb_v3_secure_enabled
    global _sb_v3_secure_waiting_code, _sb_v3_secure_pending
    _autobuy_enabled = False
    _sb_v3_secure_enabled = False
    _sb_v3_secure_waiting_code = False
    _sb_v3_secure_pending = None
    _sb_v3_danger_enabled = True
    _sb_v3_danger_seen = {}
    _sb_buy_begin()
    _sb_v3_close(win)
    _sb_v3_refresh_status()
    try:
        push('قابلیت خرید خودکار خطرناک فعال شد!', color=(1, 0.1, 0.1))
    except Exception:
        pass

def _sb_v3_disable_danger():
    global _sb_v3_danger_enabled
    _sb_v3_danger_enabled = False
    _sb_v3_refresh_status()
    try:
        push('خرید خودکار خطرناک غیر فعال شد✅️', color=(0.1, 1, 0.25))
    except Exception:
        pass

def _sb_v3_open_settings():
    global _sb_v3_settings_window
    try:
        w = bui.containerwidget(size=(590, 610), scale=0.82, color=(0.6, 0.6, 0.62), transition='in_scale')
        _sb_v3_settings_window = w
        _sk_txt(parent=w, text='آسان پرداخت ویژه و امن', position=(295, 570), size=(540, 35), h_align='center', color=(0.05, 0.75, 0.18), scale=1.1)
        bui.buttonwidget(parent=w, position=(30, 510), size=(250, 38), label='فعال کردن خرید امن', color=(0.08, 0.72, 0.2), textcolor=(1, 1, 1), on_activate_call=_sb_v3_enable_secure)
        bui.buttonwidget(parent=w, position=(300, 510), size=(250, 38), label='غیر فعال کردن', color=(0.82, 0.08, 0.1), textcolor=(1, 1, 1), on_activate_call=_sb_v3_disable_secure)
        scroll = bui.scrollwidget(parent=w, position=(25, 115), size=(540, 370), color=(0.78, 0.78, 0.8))
        height = max(350, len(_sb_v3_items) * 65 + 20)
        content = bui.containerwidget(parent=scroll, size=(520, height), background=False)
        if not _sb_v3_items:
            _sk_txt(parent=content, text='هنوز مشخصات خریدی ثبت نشده', position=(260, height - 65), size=(480, 30), h_align='center', color=(0.18, 0.18, 0.18), scale=0.8)
        else:
            y = height - 48
            for item, data in list(_sb_v3_items.items()):
                _sk_txt(parent=content, text=f'{item} — تعداد: {data['quantity']} — حداکثر قیمت: {data['price']}', position=(12, y), size=(390, 30), color=(0.08, 0.08, 0.08), scale=0.7)
                bui.buttonwidget(parent=content, position=(410, y - 5), size=(90, 32), label='حذف', color=(0.85, 0.15, 0.15), textcolor=(1, 1, 1), on_activate_call=lambda item=item, win=w: _sb_v3_delete_item(item, win))
                y -= 65
        bui.buttonwidget(parent=w, position=(35, 45), size=(330, 42), label='اضافه کردن مشخصات خرید', color=(0.12, 0.7, 0.25), textcolor=(1, 1, 1), on_activate_call=lambda: _sb_v3_open_add_item(w))
        bui.buttonwidget(parent=w, position=(390, 45), size=(150, 42), label='بستن', color=(0.35, 0.35, 0.35), textcolor=(1, 1, 1), on_activate_call=lambda: _sb_v3_close(w))
    except Exception as exc:
        try:
            push('Settings panel error: ' + str(exc), color=(1, 0.2, 0.2))
        except Exception:
            pass

def _sb_v3_open_add_item(parent_window=None):
    global _sb_v3_item_name_widget, _sb_v3_item_price_widget, _sb_v3_item_quantity_widget
    try:
        w = bui.containerwidget(size=(490, 390), scale=0.9, color=(0.36, 0.36, 0.38), transition='in_scale')
        _sk_txt(parent=w, text='افزودن مشخصات خرید', position=(245, 345), size=(440, 30), h_align='center', color=(1, 1, 1), scale=1.0)
        _sk_txt(parent=w, text='اسم آیتم (مثلاً pun)', position=(40, 295), color=(1, 1, 1), scale=0.78)
        _sb_v3_item_name_widget = _sk_txt(parent=w, text='', position=(40, 260), size=(410, 28), editable=True, color=(1, 1, 1), max_chars=40)
        _sk_txt(parent=w, text='تعداد آیتم', position=(40, 220), color=(1, 1, 1), scale=0.78)
        _sb_v3_item_quantity_widget = _sk_txt(parent=w, text='1', position=(40, 185), size=(410, 28), editable=True, color=(1, 1, 1), max_chars=8)
        _sk_txt(parent=w, text='حداکثر قیمت خرید', position=(40, 145), color=(1, 1, 1), scale=0.78)
        _sb_v3_item_price_widget = _sk_txt(parent=w, text='', position=(40, 110), size=(410, 28), editable=True, color=(1, 1, 1), max_chars=10)
        bui.buttonwidget(parent=w, position=(45, 35), size=(170, 38), label='ذخیره', color=(0.12, 0.75, 0.22), textcolor=(1, 1, 1), on_activate_call=lambda: _sb_v3_save_item(w, parent_window))
        bui.buttonwidget(parent=w, position=(265, 35), size=(170, 38), label='لغو', color=(0.8, 0.15, 0.15), textcolor=(1, 1, 1), on_activate_call=lambda: _sb_v3_close(w))
    except Exception as exc:
        try:
            push('Add item panel error: ' + str(exc), color=(1, 0.2, 0.2))
        except Exception:
            pass

def _sb_v3_save_item(win, parent_window=None):
    global _sb_v3_items
    try:
        item = str(bui.textwidget(query=_sb_v3_item_name_widget)).strip()
        qty = int(str(bui.textwidget(query=_sb_v3_item_quantity_widget)).replace(',', '').strip())
        price = float(str(bui.textwidget(query=_sb_v3_item_price_widget)).replace(',', '').strip())
        if not item or qty <= 0 or price <= 0:
            raise ValueError('مقادیر باید مثبت باشند')
        _sb_v3_items[item] = {'quantity': qty, 'price': price}
        babase.app.config[_sb_v3_config_key] = dict(_sb_v3_items)
        babase.app.config.commit()
        _sb_v3_close(win)
        if parent_window is not None:
            _sb_v3_close(parent_window)
        push('مشخصات خرید ذخیره شد ✅', color=(0.2, 1, 0.3))
        _sb_v3_open_settings()
    except Exception as exc:
        try:
            push('اطلاعات نامعتبر است: ' + str(exc), color=(1, 0.2, 0.2))
        except Exception:
            pass

def _sb_v3_delete_item(item, win):
    _sb_v3_items.pop(item, None)
    try:
        babase.app.config[_sb_v3_config_key] = dict(_sb_v3_items)
        babase.app.config.commit()
    except Exception:
        pass
    _sb_v3_close(win)
    _sb_v3_open_settings()

def _sb_v3_claim_purchase_code(code):
    code = str(code).casefold()
    now = time.monotonic()
    for old_code, stamp in list(_sb_v3_handled_purchase_codes.items()):
        if now - stamp > _SB_BUY_CODE_TTL:
            _sb_v3_handled_purchase_codes.pop(old_code, None)
    if code in _sb_v3_handled_purchase_codes:
        return False
    _sb_v3_handled_purchase_codes[code] = now
    return True

def _sb_v3_process_danger_message(msg):
    if not _sb_v3_danger_enabled or _sb_v3_secure_enabled:
        return
    try:
        raw = str(msg)
        if re.search('\\bb\\s*s\\d{2,4}\\b', raw, re.I) or raw.strip() == '1':
            return
        match = _AUTOBUY_CODE_RE.search(raw)
        if not match:
            return
        code = 's' + match.group(1)
        if not _sb_v3_claim_purchase_code(code):
            return
        _sb_v3_danger_seen[code] = time.monotonic()
        bs.chatmessage('b ' + code)
        teck(_SB_BUY_CONFIRM_DELAY, lambda: bs.chatmessage('1'))
    except Exception:
        pass

def _sb_v3_secure_notice(message, color):
    try:
        push(message, color=color, transient=True)
    except Exception:
        try:
            push(message, color=color)
        except Exception:
            pass

def _sb_v3_enable_secure():
    global _sb_v3_secure_enabled, _sb_v3_secure_waiting_code, _sb_v3_secure_pending
    global _autobuy_enabled, _sb_v3_danger_enabled
    _autobuy_enabled = False
    _sb_v3_danger_enabled = False
    _sb_v3_secure_enabled = True
    _sb_v3_secure_waiting_code = False
    _sb_v3_secure_pending = None
    _sb_buy_begin()
    _sb_v3_refresh_status()
    _sb_v3_secure_notice('خرید امن فعال شد', (0.15, 1.0, 0.25))

def _sb_v3_disable_secure():
    global _sb_v3_secure_enabled, _sb_v3_secure_waiting_code, _sb_v3_secure_pending
    _sb_v3_secure_enabled = False
    _sb_v3_secure_waiting_code = False
    _sb_v3_secure_pending = None
    _sb_v3_refresh_status()
    _sb_v3_secure_notice('خرید امن غیرفعال شد', (1.0, 0.2, 0.2))
_SB_SALE_RE = re.compile('Sell\\s*<\\s*(\\d+)\\s+(.+?)\\s*>\\s*for\\s*([\\d,]+)', re.I)
_SB_SECURE_WAIT_LIMIT = 120.0

def _sb_v3_secure_purchase(code):
    global _sb_v3_secure_enabled, _sb_v3_secure_waiting_code, _sb_v3_secure_pending
    if not _sb_v3_claim_purchase_code(code):
        return
    _sb_v3_secure_enabled = False
    _sb_v3_secure_waiting_code = False
    bs.chatmessage('b ' + code)

    def _finish_secure_purchase():
        global _sb_v3_secure_enabled, _sb_v3_secure_waiting_code, _sb_v3_secure_pending
        try:
            bs.chatmessage('1')
            _sb_v3_secure_notice('خرید امن انجام شد/قابلیت خاموش شد', (1.0, 0.85, 0.05))
            try:
                bui.getsound('cashRegister').play()
            except Exception:
                pass
        finally:
            _sb_v3_secure_enabled = False
            _sb_v3_secure_waiting_code = False
            _sb_v3_secure_pending = None
            _sb_v3_refresh_status()
    teck(_SB_BUY_CONFIRM_DELAY, _finish_secure_purchase)

def _sb_v3_process_secure_message(msg):
    global _sb_v3_secure_enabled, _sb_v3_secure_waiting_code, _sb_v3_secure_pending
    if not _sb_v3_secure_enabled:
        return
    try:
        raw = str(msg).strip()
        sale = _SB_SALE_RE.search(raw)
        if sale:
            quantity = int(sale.group(1))
            item_name = re.split('[\\s(]', sale.group(2).strip(), maxsplit=1)[0].casefold()
            price = int(sale.group(3).replace(',', ''))
            matched = None
            for configured_name, data in list(_sb_v3_items.items()):
                if configured_name.casefold() != item_name:
                    continue
                if quantity == int(data.get('quantity', 1)) and price <= float(data.get('price', 0)):
                    matched = configured_name
                    break
            if matched is None:
                _sb_v3_secure_waiting_code = False
                _sb_v3_secure_pending = None
                return
            _sb_v3_secure_pending = {'item': item_name, 'quantity': quantity, 'price': price, 'time': time.monotonic()}
            _sb_v3_secure_waiting_code = True
            _sb_v3_secure_notice('آیتم مطابق پیدا شد؛ منتظر کد خرید...', (1.0, 0.9, 0.1))
            code_match = _AUTOBUY_CODE_RE.search(raw[sale.end():])
            if code_match:
                _sb_v3_secure_purchase('s' + code_match.group(1))
            return
        if _sb_v3_secure_waiting_code:
            pending = _sb_v3_secure_pending or {}
            if time.monotonic() - pending.get('time', time.monotonic()) > _SB_SECURE_WAIT_LIMIT:
                _sb_v3_secure_waiting_code = False
                _sb_v3_secure_pending = None
                return
            code_match = _AUTOBUY_CODE_RE.search(raw)
            if code_match:
                _sb_v3_secure_purchase('s' + code_match.group(1))
    except Exception:
        pass

def _on_fix_press():
    _sb_v3_open_main()

    def _show_payment_hint():
        try:
            push('پنل باز شد/لطفا سمت چپ صفحه گوشی را لمس کنید', color=(1, 1, 1), transient=True)
        except Exception:
            try:
                push('پنل باز شد/لطفا سمت چپ صفحه گوشی را لمس کنید', color=(1, 1, 1))
            except Exception:
                pass
    try:
        teck(0.25, _show_payment_hint)
    except Exception:
        _show_payment_hint()

class _CalcWindow:

    def __init__(self, party_window):
        self._expr = ''
        self._problem = ''
        self._confirm_armed = False
        w = CALC_PANEL_WIDTH
        h = CALC_PANEL_HEIGHT
        self._width = w
        self._height = h
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (party_window._width, party_window._height)
        pos_x = (sw - w) / 2 + CALC_PANEL_X_OFFSET
        pos_y = (sh - h) / 2
        self.root_widget = _sk_root(parent=gsw('overlay_stack'), position=(pos_x, pos_y), size=(w, h), transition='in_scale', scale=1.0, color=CALC_PANEL_COLOR)
        self._root_widget = self.root_widget
        margin = 16
        _sk_txt(parent=self._root_widget, position=(0, h - 32), size=(w, 24), text='🧮  STUDIOBON CALCULATOR', h_align='center', v_align='center', scale=1.1, color=(1.0, 0.9, 0.5))
        _sk_btn(parent=self._root_widget, position=(w - margin - 66, h - 54), size=(66, 66), button_type='square', label='✕', text_scale=1.55, color=CALC_CLOSE_COLOR, textcolor=(1.0, 0.85, 0.08), autoselect=True, on_activate_call=bui.WeakCall(self._close))
        self._display_margin = margin + 22
        self._display_box = bui.containerwidget(parent=self._root_widget, position=(self._display_margin, h - 112), size=(w - 2 * self._display_margin, 74), background=True, color=CALC_DISPLAY_COLOR)
        self._display = _sk_txt(parent=self._display_box, position=(0, 6), size=(w - 2 * self._display_margin, 62), text='0', h_align='center', v_align='center', scale=2.4, color=(0.02, 0.02, 0.02))
        rows = [['7', '8', '9', '÷'], ['4', '5', '6', '×'], ['1', '2', '3', '−'], ['❌', '0', '.', '+']]
        btn_w, btn_h, gap = (150, 78, 18)
        grid_left = (w - (4 * btn_w + 3 * gap)) / 2
        grid_top = h - 245
        for r, row in enumerate(rows):
            for c, label in enumerate(row):
                x = grid_left + c * (btn_w + gap)
                y = grid_top - r * (btn_h + gap)
                _sk_btn(parent=self._root_widget, position=(x, y), size=(btn_w, btn_h), button_type='square', label=label, text_scale=1.35, color=CALC_KEY_COLOR, textcolor=(1.0, 0.85, 0.08), autoselect=True, on_activate_call=bui.WeakCall(self._append, label))
        last_row_bottom = grid_top - (len(rows) - 1) * (btn_h + gap)
        equals_y = last_row_bottom - gap - 52
        self._equals_btn = _sk_btn(parent=self._root_widget, position=(grid_left, equals_y), size=(4 * btn_w + 3 * gap, 64), button_type='square', label='=', text_scale=1.45, color=CALC_EQUALS_COLOR, textcolor=(1.0, 0.85, 0.08), autoselect=True, on_activate_call=bui.WeakCall(self._on_equals_press))

    def _append(self, ch):
        if self._confirm_armed:
            self._reset_confirm_state()
        if ch == '❌':
            self._expr = self._expr[:-1]
        else:
            self._expr += _OP_MAP.get(ch, ch)
        self._update_display()

    def _update_display(self):
        text = self._expr if self._expr else '0'
        max_chars = 10
        shown = text if len(text) <= max_chars else '…' + text[-(max_chars - 1):]
        try:
            bui.textwidget(edit=self._display, text=shown, scale=2.4)
        except Exception:
            pass

    def _show_error(self, msg):
        try:
            bui.textwidget(edit=self._display, text=msg)
        except Exception:
            pass
        self._expr = ''

    def _calculate(self):
        expr = self._expr.strip()
        if not expr:
            return False
        if not re.fullmatch('[0-9+\\-*/(). ]+', expr):
            self._show_error('عبارت نامعتبره')
            return False
        try:
            result = eval(expr, {'__builtins__': {}}, {})
            if isinstance(result, float) and result.is_integer():
                result = int(result)
            self._problem = expr
            self._expr = str(result)
            self._update_display()
            return True
        except ZeroDivisionError:
            self._show_error('تقسیم بر صفر!')
            return False
        except Exception:
            self._show_error('خطا در محاسبه')
            return False

    def _on_equals_press(self):
        if not self._confirm_armed:
            if self._calculate():
                self._confirm_armed = True
                try:
                    _sk_btn(edit=self._equals_btn, label='ارسال برای نمایش💠', color=CALC_EQUALS_ARMED_COLOR, textcolor=(1.0, 0.85, 0.08))
                except Exception:
                    pass
                teck(CALC_CONFIRM_TIMEOUT, bui.WeakCall(self._confirm_timeout))
        else:
            self._send_to_chat()
            self._reset_confirm_state()

    def _confirm_timeout(self):
        if _widget_exists(self._root_widget):
            self._reset_confirm_state()

    def _reset_confirm_state(self):
        self._confirm_armed = False
        try:
            _sk_btn(edit=self._equals_btn, label='=', color=CALC_EQUALS_COLOR, textcolor=(1.0, 0.85, 0.08))
        except Exception:
            pass

    def _send_to_chat(self):
        try:
            problem = self._problem if self._problem else self._expr
            bs.chatmessage(f'🧮 {problem} = {self._expr}')
        except Exception as e:
            try:
                push(f'CalcMod error: {e}', color=(1, 0.3, 0.3))
            except Exception:
                pass

    def _close(self):
        try:
            bui.containerwidget(edit=self._root_widget, transition='out_scale')
        except Exception:
            pass
        global _calc_window
        _calc_window = None

def _on_calc_press(party_window):
    global _calc_window
    try:
        if _calc_window is not None and _widget_exists(_calc_window.root_widget):
            return
        _calc_window = _CalcWindow(party_window)
    except Exception as e:
        try:
            push(f'CalcMod error: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass
_PALETTE = [(0.0, 0.0, 0.0), (1.0, 1.0, 1.0), (0.5, 0.5, 0.5), (1.0, 0.2, 0.2), (1.0, 0.55, 0.1), (1.0, 0.85, 0.1), (0.3, 0.85, 0.3), (0.2, 0.85, 0.85), (0.3, 0.5, 1.0), (0.7, 0.3, 1.0)]
SETTINGS_PANEL_WIDTH = 840
SETTINGS_PANEL_HEIGHT = 690
SETTINGS_PANEL_COLOR = (0.12, 0.12, 0.17)
SWATCH_SIZE = 32
SWATCH_GAP = 12
_SECTION_ORDER = ['ping', 'ip', 'calc', 'bon', 'mlon', 'fix', 'radar']
_color_window = None

class _ColorSettingsWindow:

    def __init__(self):
        w = SETTINGS_PANEL_WIDTH
        h = SETTINGS_PANEL_HEIGHT
        self._width = w
        self._height = h
        self._previews = {}
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (w, h)
        pos_x = (sw - w) / 2
        pos_y = (sh - h) / 2
        self.root_widget = _sk_root(parent=gsw('overlay_stack'), position=(pos_x, pos_y), size=(w, h), transition='in_scale', scale=1.0, color=SETTINGS_PANEL_COLOR)
        self._root_widget = self.root_widget
        _sk_txt(parent=self._root_widget, position=(0, h - 34), size=(w, 24), text='🎨 تنظیمات ۱ - رنگ آیکون\u200cها', h_align='center', v_align='center', scale=1.1, color=(1, 1, 1))
        _sk_btn(parent=self._root_widget, position=(w - 18 - 52, h - 64), size=(52, 52), button_type='square', label='✕', text_scale=1.25, color=CALC_CLOSE_COLOR, textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._close))
        margin = 20
        bottom_bar_h = 56
        scroll_y = bottom_bar_h
        scroll_h = h - 60 - bottom_bar_h
        scroll_w = w - 2 * margin
        sec_h = 140
        content_h = max(scroll_h, 20 + len(_SECTION_ORDER) * sec_h)
        try:
            self._scroll = bui.scrollwidget(parent=self._root_widget, position=(margin, scroll_y), size=(scroll_w, scroll_h), highlight=False, capture_arrows=True)
            self._content = bui.containerwidget(parent=self._scroll, size=(scroll_w, content_h), background=False)
        except Exception:
            self._scroll = None
            self._content = self._root_widget
        sec_top = content_h - 20
        for key in _SECTION_ORDER:
            self._build_section(key, 10, sec_top)
            sec_top -= sec_h
        _sk_btn(parent=self._root_widget, position=(margin, 14), size=(160, 34), button_type='square', label='بازنشانی همه', text_scale=0.8, color=(0.35, 0.35, 0.4), textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._reset_all))
        _sk_btn(parent=self._root_widget, position=(w - margin - 160, 14), size=(160, 34), button_type='square', label='بستن', text_scale=0.85, color=(0.2, 0.45, 0.25), textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._close))

    def _build_section(self, key, x, top):
        c = _colors[key]
        label = _LABELS[key]
        _sk_txt(parent=self._content, position=(x, top), size=(70, 22), text=label, h_align='left', v_align='center', scale=1.0, color=(1, 1, 1))
        preview = _sk_btn(parent=self._content, position=(x + 60, top - 4), size=(54, 28), button_type='square', label=label, text_scale=0.8, color=c['bg'], textcolor=c['text'], autoselect=True, on_activate_call=lambda: None)
        self._previews[key] = preview
        self._add_swatch_row(x, top - 44, 'زمینه', key, 'bg')
        self._add_swatch_row(x, top - 44 - (SWATCH_SIZE + 16), 'متن', key, 'text')

    def _add_swatch_row(self, x, y, row_label, key, which):
        _sk_txt(parent=self._content, position=(x, y + SWATCH_SIZE / 2 - 8), size=(52, 18), text=row_label, h_align='left', v_align='center', scale=0.75, color=(0.8, 0.8, 0.85))
        sx = x + 56
        for color in _PALETTE:
            bw(parent=self._content, position=(sx, y), size=(SWATCH_SIZE, SWATCH_SIZE), button_type='square', label='', color=color, autoselect=True, on_activate_call=bui.WeakCall(self._pick, key, which, color))
            sx += SWATCH_SIZE + SWATCH_GAP

    def _pick(self, key, which, color):
        _apply_color(key, which, color)
        preview = self._previews.get(key)
        if preview is not None and _widget_exists(preview):
            try:
                if which == 'bg':
                    bw(edit=preview, color=color)
                else:
                    bw(edit=preview, textcolor=color)
            except Exception:
                pass

    def _reset_all(self):
        for key, default in _DEFAULT_COLORS.items():
            _apply_color(key, 'bg', default['bg'])
            _apply_color(key, 'text', default['text'])
            preview = self._previews.get(key)
            if preview is not None and _widget_exists(preview):
                try:
                    _sk_btn(edit=preview, color=default['bg'], textcolor=default['text'])
                except Exception:
                    pass

    def _close(self):
        try:
            bui.containerwidget(edit=self._root_widget, transition='out_scale')
        except Exception:
            pass
        global _color_window
        _color_window = None

def _open_color_settings():
    global _color_window
    try:
        if _color_window is not None and _widget_exists(_color_window.root_widget):
            return
        _color_window = _ColorSettingsWindow()
    except Exception as e:
        try:
            push(f'StudioBon settings error: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass
LAYOUT_PANEL_WIDTH = SETTINGS_PANEL_WIDTH
LAYOUT_PANEL_HEIGHT = SETTINGS_PANEL_HEIGHT
LAYOUT_PANEL_COLOR = SETTINGS_PANEL_COLOR
_layout_window = None

class _LayoutSettingsWindow:

    def __init__(self):
        w = LAYOUT_PANEL_WIDTH
        h = LAYOUT_PANEL_HEIGHT
        self._width = w
        self._height = h
        self._previews = {}
        self._preview_pos = {}
        self._value_labels = {}
        self._shape_buttons = {}
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (w, h)
        pos_x = (sw - w) / 2
        pos_y = (sh - h) / 2
        self.root_widget = _sk_root(parent=gsw('overlay_stack'), position=(pos_x, pos_y), size=(w, h), transition='in_scale', scale=1.0, color=LAYOUT_PANEL_COLOR)
        self._root_widget = self.root_widget
        _sk_txt(parent=self._root_widget, position=(0, h - 34), size=(w, 24), text='📐 تنظیمات ۲ - جا / اندازه / شکل آیکون\u200cها', h_align='center', v_align='center', scale=1.1, color=(1, 1, 1))
        _sk_btn(parent=self._root_widget, position=(w - 18 - 52, h - 64), size=(52, 52), button_type='square', label='✕', text_scale=1.25, color=CALC_CLOSE_COLOR, textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._close))
        margin = 20
        bottom_bar_h = 56
        scroll_y = bottom_bar_h
        scroll_h = h - 60 - bottom_bar_h
        scroll_w = w - 2 * margin
        self._row_w = scroll_w - 20
        sec_h = 205
        content_h = max(scroll_h, 20 + len(_SECTION_ORDER) * sec_h)
        try:
            self._scroll = bui.scrollwidget(parent=self._root_widget, position=(margin, scroll_y), size=(scroll_w, scroll_h), highlight=False, capture_arrows=True)
            self._content = bui.containerwidget(parent=self._scroll, size=(scroll_w, content_h), background=False)
        except Exception:
            self._scroll = None
            self._content = self._root_widget
        sec_top = content_h - 20
        for key in _SECTION_ORDER:
            self._build_section(key, 10, sec_top)
            sec_top -= sec_h
        _sk_btn(parent=self._root_widget, position=(margin, 14), size=(160, 34), button_type='square', label='بازنشانی همه', text_scale=0.8, color=(0.35, 0.35, 0.4), textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._reset_all))
        _sk_btn(parent=self._root_widget, position=(w - margin - 160, 14), size=(160, 34), button_type='square', label='بستن', text_scale=0.85, color=(0.2, 0.45, 0.25), textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._close))

    def _build_section(self, key, x, top):
        cfg = _layout[key]
        label = _LABELS[key]
        row_w = self._row_w
        _sk_txt(parent=self._content, position=(x, top), size=(70, 22), text=label, h_align='left', v_align='center', scale=1.0, color=(1, 1, 1))
        preview_pos = (x + 60, top - 4)
        self._preview_pos[key] = preview_pos
        preview = _sk_btn(parent=self._content, position=preview_pos, size=(44, 44), button_type=_shape_button_type(cfg['shape']), label=label, text_scale=0.7, color=_colors[key]['bg'], textcolor=_colors[key]['text'], autoselect=True, on_activate_call=lambda: None)
        self._previews[key] = preview
        row1_y = top - 56
        self._build_stepper(key, 'x', 'X', x, row1_y, row_w / 2 - 10)
        self._build_stepper(key, 'y', 'Y', x + row_w / 2 + 10, row1_y, row_w / 2 - 10)
        row2_y = row1_y - 42
        self._build_stepper(key, 'size', 'اندازه', x, row2_y, row_w)
        row3_y = row2_y - 48
        self._build_shape_row(key, x, row3_y, row_w)

    def _build_stepper(self, key, field, label, x, y, width):
        cfg = _layout[key]
        btn_size = 26
        minus_x = x + width - (btn_size * 2 + 6)
        plus_x = x + width - btn_size
        text_w = max(40, width - 2 * btn_size - 14)
        value_widget = _sk_txt(parent=self._content, position=(x, y + 4), size=(text_w, 18), text=f'{label}: {cfg[field]}', h_align='left', v_align='center', scale=0.8, color=(0.85, 0.85, 0.9))
        self._value_labels[f'{key}_{field}'] = value_widget
        _sk_btn(parent=self._content, position=(minus_x, y), size=(btn_size, btn_size), button_type='square', label='-', text_scale=1.0, color=(0.3, 0.3, 0.38), textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._step, key, field, -1, label))
        _sk_btn(parent=self._content, position=(plus_x, y), size=(btn_size, btn_size), button_type='square', label='+', text_scale=1.0, color=(0.3, 0.3, 0.38), textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._step, key, field, 1, label))

    def _build_shape_row(self, key, x, y, width):
        btn_w = (width - 2 * 10) / 3
        bx = x
        self._shape_buttons[key] = {}
        for shape in _SHAPES:
            selected = _layout[key]['shape'] == shape
            btn = _sk_btn(parent=self._content, position=(bx, y), size=(btn_w, 30), button_type='square', label=_SHAPE_LABELS[shape], text_scale=0.75, color=(0.25, 0.55, 0.3) if selected else (0.25, 0.25, 0.32), textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._pick_shape, key, shape))
            self._shape_buttons[key][shape] = btn
            bx += btn_w + 10

    def _step(self, key, field, direction, label):
        step = _LAYOUT_STEP[field]
        current = _layout[key][field]
        _apply_layout(key, **{field: current + direction * step})
        new_val = _layout[key][field]
        widget = self._value_labels.get(f'{key}_{field}')
        if widget is not None and _widget_exists(widget):
            try:
                bui.textwidget(edit=widget, text=f'{label}: {new_val}')
            except Exception:
                pass

    def _pick_shape(self, key, shape):
        _apply_layout(key, shape=shape)
        for s, btn in self._shape_buttons.get(key, {}).items():
            if _widget_exists(btn):
                try:
                    _sk_btn(edit=btn, color=(0.25, 0.55, 0.3) if s == shape else (0.25, 0.25, 0.32))
                except Exception:
                    pass
        self._rebuild_preview(key)

    def _rebuild_preview(self, key):
        old = self._previews.get(key)
        pos = self._preview_pos.get(key)
        if old is None or pos is None or (not _widget_exists(old)):
            return
        cfg = _layout[key]
        try:
            bui.widget(edit=old, delete=True)
        except Exception:
            return
        try:
            new_preview = bw(parent=self._content, position=pos, size=(44, 44), button_type=_shape_button_type(cfg['shape']), label=_LABELS[key], text_scale=0.7, color=_colors[key]['bg'], textcolor=_colors[key]['text'], autoselect=True, on_activate_call=lambda: None)
            self._previews[key] = new_preview
        except Exception:
            pass

    def _reset_all(self):
        field_labels = {'x': 'X', 'y': 'Y', 'size': 'اندازه'}
        for key, default in _DEFAULT_LAYOUT.items():
            _apply_layout(key, x=default['x'], y=default['y'], size=default['size'], shape=default['shape'])
            for field, flabel in field_labels.items():
                widget = self._value_labels.get(f'{key}_{field}')
                if widget is not None and _widget_exists(widget):
                    try:
                        bui.textwidget(edit=widget, text=f'{flabel}: {default[field]}')
                    except Exception:
                        pass
            for s, btn in self._shape_buttons.get(key, {}).items():
                if _widget_exists(btn):
                    try:
                        _sk_btn(edit=btn, color=(0.25, 0.55, 0.3) if s == default['shape'] else (0.25, 0.25, 0.32))
                    except Exception:
                        pass
            self._rebuild_preview(key)

    def _close(self):
        try:
            bui.containerwidget(edit=self._root_widget, transition='out_scale')
        except Exception:
            pass
        global _layout_window
        _layout_window = None

def _open_layout_settings():
    global _layout_window
    try:
        if _layout_window is not None and _widget_exists(_layout_window.root_widget):
            return
        _layout_window = _LayoutSettingsWindow()
    except Exception as e:
        try:
            push(f'StudioBon settings error: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass
_SETTINGS_MODULES = [{'title': 'رنگ دکمه ها', 'icon': '🎨', 'open': _open_color_settings}, {'title': 'مکان/سایز/شکل دکمه ها', 'icon': '📐', 'open': _open_layout_settings}]
HUB_PANEL_WIDTH = 840
HUB_PANEL_HEIGHT = 600
HUB_PANEL_COLOR = (0.12, 0.12, 0.17)
_hub_window = None

class _SettingsHubWindow:

    def __init__(self):
        w = HUB_PANEL_WIDTH
        h = max(HUB_PANEL_HEIGHT, 110 + len(_SETTINGS_MODULES) * 56)
        self._width = w
        self._height = h
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (w, h)
        pos_x = (sw - w) / 2
        pos_y = (sh - h) / 2
        self.root_widget = _sk_root(parent=gsw('overlay_stack'), position=(pos_x, pos_y), size=(w, h), transition='in_scale', scale=1.0, color=HUB_PANEL_COLOR)
        self._root_widget = self.root_widget
        _sk_txt(parent=self._root_widget, position=(0, h - 34), size=(w, 24), text='⚙️ BonMod', h_align='center', v_align='center', scale=1.1, color=(1, 1, 1))
        _sk_btn(parent=self._root_widget, position=(w - 16 - 26, h - 40), size=(26, 26), button_type='square', label='✕', text_scale=0.8, color=CALC_CLOSE_COLOR, textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._close))
        margin = 20
        row_top = h - 74
        row_h = 56
        for i, module in enumerate(_SETTINGS_MODULES, start=1):
            self._build_row(i, module, margin, row_top)
            row_top -= row_h

    def _build_row(self, number, module, margin, top):
        icon = module.get('icon', '🔧')
        label = f'{number}. {icon}  {module['title']}'
        _sk_btn(parent=self._root_widget, position=(margin, top - 40), size=(self._width - 2 * margin, 40), button_type='square', label=label, text_scale=0.95, color=(0.2, 0.2, 0.28), textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._open_module, module))

    def _open_module(self, module):
        self._close()
        module['open']()

    def _close(self):
        try:
            bui.containerwidget(edit=self._root_widget, transition='out_scale')
        except Exception:
            pass
        global _hub_window
        _hub_window = None

def _open_settings_hub():
    global _hub_window
    try:
        if _hub_window is not None and _widget_exists(_hub_window.root_widget):
            return
        _hub_window = _SettingsHubWindow()
    except Exception as e:
        try:
            push(f'StudioBon settings error: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass
_game_session_started_at = None

def _format_game_timer():
    if _game_session_started_at is None:
        return (0, 0)
    elapsed = max(0, int(time.time() - _game_session_started_at))
    return (elapsed // 60, elapsed % 60)

def _on_timer_press():
    try:
        minutes, seconds = _format_game_timer()
        bs.chatmessage('Game Timer ⏲️ : %dmin/%ds' % (minutes, seconds))
    except Exception as e:
        try:
            push(f'StudioBon error: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass
_mlon_window = None

class _BonWindow:

    def __new__(cls):
        return _BonV2Window()

def _on_mlon_press():
    global _mlon_window
    try:
        if _mlon_window is not None and _widget_exists(_mlon_window.root_widget):
            return
        _mlon_window = _BonWindow()
    except Exception as e:
        try:
            push(f'StudioBon error: {e}', color=(1, 0.3, 0.3))
        except Exception:
            pass
_net_mode = False
_spam_mode = False
_spam_token = 0
_spam_text = ''

def _finglish_convert_text(msg):
    return msg

def _show_toggle(text):
    try:
        push(text, color=(0.2, 1.0, 0.2), transient=True)
    except Exception:
        push(text, color=(0.2, 1.0, 0.2))

def _on_net_toggle():
    global _net_mode
    _net_mode = not _net_mode
    try:
        if _net_mode:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 65536)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
                if hasattr(socket, 'IPPROTO_IP') and hasattr(socket, 'IP_TOS'):
                    s.setsockopt(socket.IPPROTO_IP, socket.IP_TOS, 16)
            finally:
                s.close()
    except Exception:
        pass
    _show_toggle('UntiLag ON♻️' if _net_mode else 'UntiLag OFF🚫')

def _spam_step(token, index):
    global _spam_mode
    if not _spam_mode or token != _spam_token or index >= 1000:
        return
    msg = _spam_text + ('-' if index % 2 == 1 else '')
    try:
        bs.chatmessage(msg)
    except Exception:
        pass
    if index + 1 < 1000:
        teck(2.0, lambda: _spam_step(token, index + 1))

def _on_spam_toggle():
    global _spam_mode, _spam_token, _spam_text
    if _spam_mode:
        _spam_mode = False
        _spam_token += 1
        _show_toggle('spam off')
        return
    text = ''
    try:
        if _spam_window is not None and _widget_exists(_spam_window.root_widget):
            queried = bui.textwidget(query=_spam_window.input_widget)
            if queried is not None:
                text = str(queried).strip()
    except Exception as exc:
        print(f'StudioBon spam input read error: {exc}')
    if not text:
        _show_toggle('spam off')
        return
    _spam_text = text
    _spam_mode = True
    _spam_token += 1
    token = _spam_token
    _show_toggle('spam on')
    teck(0.01, lambda: _spam_step(token, 0))

def _open_spam_window():
    global _spam_window
    try:
        if _spam_window is not None and _widget_exists(_spam_window.root_widget):
            return
        _spam_window = _SpamWindow()
    except Exception as e:
        push(f'StudioBon error: {e}', color=(1, 0.3, 0.3))

def _on_finglish_toggle():
    push('این قابلیت به علت باگ حذف شد', color=(1.0, 0.55, 0.2))

class _SpamWindow:

    def __init__(self):
        self._width = 560
        self._height = 340
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (self._width, self._height)
        x = max(20, (sw - self._width) * 0.5)
        y = max(20, (sh - self._height) * 0.5)
        self.root_widget = _sk_root(parent=gsw('overlay_stack'), position=(x, y), size=(self._width, self._height), transition='in_scale', scale=1.0, color=(0.1, 0.06, 0.1))
        _sk_txt(parent=self.root_widget, position=(0, 270), size=(self._width, 40), text='spam massage', h_align='center', v_align='center', scale=1.3, color=(1.0, 0.55, 0.8))
        self.input_widget = _sk_txt(parent=self.root_widget, position=(35, 105), size=(self._width - 70, 130), editable=True, text='', maxwidth=self._width - 90, v_align='top', h_align='left', color=(1, 1, 1), flatness=1.0, shadow=0.3)
        _sk_btn(parent=self.root_widget, position=(150, 45), size=(260, 50), button_type='square', label='on/off', text_scale=1.0, color=(0.15, 0.45, 1.0), textcolor=(1, 1, 1), autoselect=True, on_activate_call=_on_spam_toggle)
        _sk_btn(parent=self.root_widget, position=(self._width - 55, self._height - 45), size=(30, 30), button_type='square', label='✕', text_scale=0.8, color=(0.45, 0.12, 0.12), textcolor=(1, 1, 1), on_activate_call=bui.WeakCall(self._close))

    def _close(self):
        global _spam_window
        try:
            bui.containerwidget(edit=self.root_widget, transition='out_scale')
        except Exception:
            pass
        _spam_window = None
_character_party_mode = False
_character_party_token = 0
_CHARACTER_PARTY_SEQUENCE = ['Bon', 'Nin', 'Spa', 'Ber', 'Tao', 'Fro', 'Pix', 'Kro', 'Zoe', 'San', 'B90']
_CHARACTER_PARTY_DELAY = 1.5

def _character_party_step(token, index=0):
    if not _character_party_mode or token != _character_party_token:
        return
    try:
        bs.chatmessage(_CHARACTER_PARTY_SEQUENCE[index])
    except Exception as exc:
        try:
            print('StudioBon Character Party send error: ' + str(exc))
        except Exception:
            pass
    next_index = (index + 1) % len(_CHARACTER_PARTY_SEQUENCE)
    teck(_CHARACTER_PARTY_DELAY, lambda: _character_party_step(token, next_index))

def _on_character_party_toggle():
    global _character_party_mode, _character_party_token
    _character_party_mode = not _character_party_mode
    _character_party_token += 1
    if _character_party_mode:
        try:
            push('Character Party Start🎭', color=(1.0, 1.0, 1.0), transient=True)
        except Exception:
            push('Character Party Start🎭', color=(1.0, 1.0, 1.0))
        _character_party_step(_character_party_token, 0)
    else:
        try:
            push('Character Party Ended🪬', color=(0.2, 0.45, 1.0), transient=True)
        except Exception:
            push('Character Party Ended🪬', color=(0.2, 0.45, 1.0))
_party_mode = False
_party_token = 0
_party_cycle_started = 0.0
_PARTY_SEQUENCE = ['Cel a', 't 1 0 2', 't 0 0 0', 't 3 3 3', 'Cel a', 't 22 0 0', 't 1 4 9', 'Cel a', 't 2 9 0 0', 't 1 9 0 0', 'Cel a', 't 1 9 4 9', 't 1 0 0 1']
_PARTY_DELAY = 2.5
_PARTY_CM_INTERVAL = 120.0
_PARTY_MIN_SEND_INTERVAL = 2.0
_party_send_queue = []
_party_send_busy = False
_party_last_send_time = 0.0

def _party_send_pump():
    global _party_send_busy, _party_last_send_time
    if not _party_send_queue:
        _party_send_busy = False
        return
    text = _party_send_queue.pop(0)
    try:
        bs.chatmessage(text)
    except Exception:
        pass
    _party_last_send_time = time.monotonic()
    if _party_send_queue:
        teck(_PARTY_MIN_SEND_INTERVAL, _party_send_pump)
    else:
        _party_send_busy = False

def _party_send(text):
    global _party_send_busy
    try:
        _party_send_queue.append(str(text))
        if not _party_send_busy:
            _party_send_busy = True
            elapsed = time.monotonic() - _party_last_send_time
            wait = max(0.0, _PARTY_MIN_SEND_INTERVAL - elapsed)
            teck(wait, _party_send_pump)
    except Exception:
        pass

def _party_cm_cycle(token):
    if not _party_mode or token != _party_token:
        return
    _party_send('cm')
    teck(_PARTY_DELAY, lambda: _party_send_flya(token))
    teck(_PARTY_CM_INTERVAL, lambda: _party_cm_cycle(token))

def _party_send_flya(token):
    if not _party_mode or token != _party_token:
        return
    _party_send('fly a')

def _party_sequence_step(token, index):
    if not _party_mode or token != _party_token:
        return
    if index >= len(_PARTY_SEQUENCE):
        teck(0.0, lambda: _party_sequence_step(token, 0))
        return
    _party_send(_PARTY_SEQUENCE[index])
    teck(_PARTY_DELAY, lambda: _party_sequence_step(token, index + 1))

def _party_cycle(token):
    if not _party_mode or token != _party_token:
        return
    _party_cm_cycle(token)
    _party_sequence_step(token, 0)

def _on_party_toggle():
    global _party_mode, _party_token
    _party_mode = not _party_mode
    _party_token += 1
    if _party_mode:
        _show_toggle('Party Started🎉🥳')
        _party_cycle(_party_token)
    else:
        _show_toggle('Party Ended🥲')

def _party_label_widget(parent, x, y):
    letters = [('P', (0.25, 1.0, 0.35)), ('a', (1.0, 0.85, 0.1)), ('r', (1.0, 0.2, 0.2)), ('t', (0.3, 0.65, 1.0)), ('y', (0.75, 0.35, 1.0)), ('🪩', (1.0, 0.7, 0.2))]
    curx = x
    for ch, col in letters:
        _sk_txt(parent=parent, position=(curx, y), size=(34, 50), text=ch, h_align='center', v_align='center', scale=1.0, color=col)
        curx += 34
_channel_window = None

def _open_studiobon_channel():
    global _channel_window
    try:
        if _channel_window is not None and _widget_exists(_channel_window.root_widget):
            return
        _channel_window = _StudioBonChannelWindow()
    except Exception as exc:
        try:
            push(f'StudioBon channel error: {exc}', color=(1, 0.3, 0.3))
        except Exception:
            pass

def _join_studiobon_channel():
    url = 'https://t.me/StudioBon'
    for owner in (babase, bui):
        try:
            opener = getattr(owner, 'open_url', None)
            if callable(opener):
                opener(url)
                return
        except Exception:
            pass
    try:
        push('Telegram: https://t.me/StudioBon', color=(0.2, 0.8, 1.0))
    except Exception:
        pass
_SB_CFG_ADS = 'StudioBon Ads Enabled'
_SB_AD_TEXT = '📢 StudioBon Mod | Telegram: @StudioBon 💛'
_SB_AD_INTERVAL = 120.0
_SB_AD_FIRST_DELAY = 5.0
_sb_ads_generation = 0
_support_window = None

def _sb_ads_is_on():
    try:
        return bool(babase.app.config.get(_SB_CFG_ADS, False))
    except Exception:
        return False

def _sb_ads_tick(generation):
    if generation != _sb_ads_generation or not _sb_ads_is_on():
        return
    try:
        _party_send(_SB_AD_TEXT)
    except Exception:
        pass
    teck(_SB_AD_INTERVAL, lambda g=generation: _sb_ads_tick(g))

def _sb_ads_start(first_delay=_SB_AD_FIRST_DELAY):
    global _sb_ads_generation
    _sb_ads_generation += 1
    teck(first_delay, lambda g=_sb_ads_generation: _sb_ads_tick(g))

def _sb_ads_set(enabled):
    global _sb_ads_generation
    try:
        babase.app.config[_SB_CFG_ADS] = bool(enabled)
        babase.app.config.commit()
    except Exception:
        pass
    if enabled:
        _sb_ads_start()
    else:
        _sb_ads_generation += 1

def _sb_ads_resume():
    if _sb_ads_is_on():
        _sb_ads_start(60.0)

def _open_support_panel():
    global _support_window
    try:
        if _support_window is not None and _widget_exists(_support_window.root_widget):
            return
        _support_window = _SBSupportPanel()
    except Exception as exc:
        try:
            push('Support panel error: %s' % exc, color=(1, 0.3, 0.3))
        except Exception:
            pass

class _SBSupportPanel:
    ON = (0.04, 0.48, 0.16)
    OFF = (0.58, 0.035, 0.08)

    def __init__(self):
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (900, 700)
        w = min(560, max(340, int(sw - 40)))
        h = min(560, max(430, int(sh - 40)))
        self._w, self._h = (w, h)
        x, y = (max(20, (sw - w) * 0.5), max(20, (sh - h) * 0.5))
        self.root_widget = _sk_root(parent=gsw('overlay_stack'), position=(x, y), size=(w, h), transition='in_scale', scale=1.0, color=(0.02, 0.1, 0.42))
        root = self.root_widget
        _sk_txt(parent=root, position=(45, h - 58), size=(w - 90, 40), text='حمایت از سازنده', h_align='center', v_align='center', scale=1.15, color=(1.0, 0.85, 0.35))
        close = _sk_btn(parent=root, position=(w - 58, h - 58), size=(38, 38), button_type='square', label='✕', text_scale=0.9, color=(0.45, 0.12, 0.12), textcolor=(1, 1, 1), on_activate_call=bui.WeakCall(self._close))
        try:
            bui.containerwidget(edit=root, cancel_button=close)
        except Exception:
            pass
        lines = [('دوستان این مود محشر رو من حتی روش تبلیغات اجباری هم نزاشتم براتون\u200c\u200c.\u200c', (1, 1, 1), 0.78), ('ولی جدا از انصاف هست که از من حمایت نکنید💔', (1.0, 0.75, 0.8), 0.78), ('حمایت شما باعث میشه که مود های بعدی ساخته بشن', (1, 1, 1), 0.78), ('برای حمایت از ما یا دکمه فعال کردن تبلیغات رو بزنید', (0.75, 0.95, 1.0), 0.78), ('یا به اسم خاص سازنده هر مبلغی دلتون خواست', (0.75, 0.95, 1.0), 0.78), ('عشقی کمک کنید 😘', (1.0, 0.85, 0.4), 0.85), ('(Bon)', (1.0, 0.9, 0.5), 0.9)]
        top = h - 78
        step = (top - 110) / float(len(lines))
        for index, (text, color, scale) in enumerate(lines):
            _sk_txt(parent=root, position=(14, top - (index + 1) * step + 4), size=(w - 28, step - 6), text=text, h_align='center', v_align='center', scale=scale, color=color, maxwidth=w - 40)
        self._ads_button = _sk_btn(parent=root, position=(30, 26), size=(w - 60, 56), button_type='square', label='فعال/غیرفعال کردن تبلیغات', text_scale=0.95, color=self.ON if _sb_ads_is_on() else self.OFF, textcolor=(1, 1, 1), autoselect=True, on_activate_call=self._toggle_ads)

    def _toggle_ads(self):
        enabled = not _sb_ads_is_on()
        _sb_ads_set(enabled)
        try:
            _sk_btn(edit=self._ads_button, color=self.ON if enabled else self.OFF)
        except Exception:
            pass
        _sb_notice('تبلیغات فعال شد؛ ممنون از حمایتتون💛' if enabled else 'تبلیغات غیرفعال شد', (0.3, 1.0, 0.5) if enabled else (1.0, 0.45, 0.4))

    def _close(self):
        global _support_window
        try:
            bui.containerwidget(edit=self.root_widget, transition='out_scale')
        except Exception:
            pass
        _support_window = None

class _StudioBonChannelWindow:

    def __init__(self):
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (900, 700)
        self._width = min(620, max(340, int(sw - 40)))
        self._height = min(560, max(400, int(sh - 40)))
        x = max(20, (sw - self._width) * 0.5)
        y = max(20, (sh - self._height) * 0.5)
        self.root_widget = _sk_root(parent=gsw('overlay_stack'), position=(x, y), size=(self._width, self._height), transition='in_scale', scale=1.0, color=(0.02, 0.1, 0.42))
        _sk_txt(parent=self.root_widget, position=(45, self._height - 58), size=(self._width - 90, 40), text='StudioBon Channel', h_align='center', v_align='center', scale=1.15, color=(0.45, 0.9, 1.0))
        _sk_btn(parent=self.root_widget, position=(self._width - 58, self._height - 58), size=(38, 38), button_type='square', label='✕', text_scale=0.9, color=(0.45, 0.12, 0.12), textcolor=(1, 1, 1), on_activate_call=bui.WeakCall(self._close))
        _sk_btn(parent=self.root_widget, position=(25, self._height - 120), size=(self._width - 50, 46), button_type='square', label='Join channel', text_scale=1.0, color=(0.0, 0.55, 0.95), textcolor=(1, 1, 1), autoselect=True, on_activate_call=_join_studiobon_channel)
        _sk_btn(parent=self.root_widget, position=(25, self._height - 180), size=(self._width - 50, 46), button_type='square', label='حمایت از سازنده', text_scale=1.0, color=(0.85, 0.55, 0.05), textcolor=(1, 1, 1), autoselect=True, on_activate_call=_open_support_panel)
        margin = 22
        scroll_y = 22
        scroll_h = self._height - 210
        scroll_w = self._width - 2 * margin
        lines = [('چنل سازنده در تلگرام :', (0.75, 0.95, 1.0), 0.9), ('@StudioBon', (1.0, 1.0, 1.0), 1.1), ('خاص سازنده:', (1.0, 0.9, 0.5), 0.9), ('Bon', (1.0, 1.0, 1.0), 1.1), ('برای اطلاع از آخرین آپدیت های این مود در چنل ما عضو باشید💛❤️', (1.0, 1.0, 1.0), 0.85), ('نسخه این مود: ورژن ۳', (0.9, 0.95, 1.0), 0.9), ('متناسب با نسخه جدید بمب اسکواد API 9', (0.9, 0.95, 1.0), 0.9), ('آیدی سازنده در تلگرام :', (1.0, 0.9, 0.5), 0.9), ('@IR_TV2', (1.0, 1.0, 1.0), 1.1), ('❤️با تشکر ویژه از ایده پردازان مود:', (1.0, 0.85, 0.35), 0.85), ('Translation', (1.0, 1.0, 1.0), 0.95), ('Jahangard', (1.0, 1.0, 1.0), 0.95), ('yellowglow', (1.0, 1.0, 1.0), 0.95), ('Singler', (1.0, 1.0, 1.0), 0.95), ('بخش پدافند ۸۰٪ الهام گرفته شده از مود', (0.9, 0.95, 1.0), 0.8), ('Morteza', (1.0, 1.0, 1.0), 0.95)]
        row_h = 62
        content_h = max(scroll_h, len(lines) * row_h + 20)
        try:
            scroll = bui.scrollwidget(parent=self.root_widget, position=(margin, scroll_y), size=(scroll_w, scroll_h), highlight=False, capture_arrows=True)
            content = bui.containerwidget(parent=scroll, size=(scroll_w, content_h), background=False)
        except Exception:
            content = self.root_widget
            content_h = self._height - 190
        y_pos = content_h - 10
        for text, color, scale in lines:
            _sk_txt(parent=content, position=(12, y_pos - row_h + 6), size=(scroll_w - 24, row_h - 12), text=text, h_align='center', v_align='center', maxwidth=scroll_w - 35, scale=scale, color=color)
            y_pos -= row_h

    def _close(self):
        global _channel_window
        try:
            bui.containerwidget(edit=self.root_widget, transition='out_scale')
        except Exception:
            try:
                bui.widget(edit=self.root_widget, delete=True)
            except Exception:
                pass
        _channel_window = None
import colorsys as _bm_cs
import random as _bm_random
_BM_THEMES = (('Toxic', 0.36, 0.9), ('Ocean', 0.57, 0.85), ('Crimson', 0.99, 0.85), ('Violet', 0.76, 0.75), ('Gold', 0.12, 0.9), ('Cyber', 0.5, 0.9), ('Sunset', 0.06, 0.85), ('Rose', 0.9, 0.65))
_BM_CFG_THEME = 'StudioBon BonMenu Theme'
_BM_CFG_SOUND = 'StudioBon BonMenu Sound'
_BM_FLY_EVERY = 13.0
_bm_sound_on = True

def _bm_hsv(h, s, v):
    return _bm_cs.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))

def _bm_theme(idx, drift=0.0, bright=1.0):
    _name, h, s = _BM_THEMES[idx % len(_BM_THEMES)]
    h = h + drift
    return {'accent': _bm_hsv(h, s, 1.0), 'light': _bm_hsv(h, s * 0.35, 1.0), 'mid': _bm_hsv(h, s * 0.7, 0.34 * bright), 'dark': _bm_hsv(h, s * 0.85, 0.11 * bright), 'deep': _bm_hsv(h, s * 0.9, 0.045 * bright), 'btn': _bm_hsv(h, s * 0.6, 0.28 * bright), 'btn_edge': _bm_hsv(h, s * 0.85, 0.12 * bright)}

def _bm_mix(a, b, t):
    return tuple((a[i] + (b[i] - a[i]) * t for i in range(3)))

def _bm_play(name):
    if not _bm_sound_on:
        return
    try:
        bui.getsound(name).play()
    except Exception:
        pass

def _bm_ease(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)

class _BMSkull:
    BONE = (0.9, 0.88, 0.8)

    def __init__(self, parent, cx, cy, s, reg):
        self.parent, self.cx, self.cy, self.s = (parent, cx, cy, s)
        self.open = 0.0
        self.jaw = []
        self.pupils = []
        self.flares = []
        self.sockets = []
        self._reg = reg
        bone, shade = (self.BONE, (0.55, 0.52, 0.45))
        dark = (0.015, 0.015, 0.02)
        for d, op in ((300, 0.07), (250, 0.09), (205, 0.12)):
            self._reg('img', self._el(0, 8, d, d * 0.92, (1, 1, 1), op), 'accent', 0.55)
        self._el(5, 10, 132, 118, (0.3, 0.28, 0.24))
        self._el(0, 14, 130, 116, bone)
        self._el(-10, 32, 96, 70, (1.0, 0.99, 0.94), 0.45)
        self._el(50, 6, 34, 92, shade, 0.3)
        for sx in (-1, 1):
            self._el(sx * 39 + 2, -24, 44, 42, (0.3, 0.28, 0.24))
            self._el(sx * 38, -22, 42, 40, (0.86, 0.84, 0.76))
        self.mouth = self._el(0, -58, 62, 8, dark)
        self.mouth_glow = self._el(0, -58, 36, 6, (1, 1, 1), 0.0)
        self._reg('img', self.mouth_glow, 'accent', 1.0)
        self.jaw.append((self._el(0, -64, 74, 36, (0.62, 0.6, 0.53)), 0, -64, 74, 36, 1.0))
        self.jaw.append((self._el(0, -62, 70, 33, (0.84, 0.82, 0.74)), 0, -62, 70, 33, 1.0))
        for i in range(5):
            dx = (i - 2) * 9.6
            self.jaw.append((self._rect(dx, -52, 8, 10, (0.95, 0.94, 0.88)), dx, -52, 8, 10, 1.0))
        self._el(0, -36, 86, 46, (0.8, 0.78, 0.7))
        self._el(0, -34, 82, 42, (0.89, 0.87, 0.79))
        for i in range(6):
            dx = (i - 2.5) * 9.6
            self._rect(dx, -52, 8.4, 13, (0.97, 0.96, 0.9))
        for sx in (-1, 1):
            ex = sx * 27
            self._el(ex, 8, 44, 48, (0.5, 0.47, 0.4))
            self.sockets.append(self._el(ex, 8, 38, 43, dark))
            flare = self._el(ex, 8, 20, 20, (1, 1, 1), 0.35)
            pupil = self._el(ex, 8, 10, 10, (1, 1, 1), 0.95)
            self._reg('img', flare, 'accent', 1.0)
            self._reg('img', pupil, 'light', 1.0)
            self.flares.append((flare, ex, 8))
            self.pupils.append((pupil, ex, 8))
        self._el(0, -12, 13, 19, dark)
        self._rect(-30, 44, 2, 17, (0.5, 0.47, 0.4), 0.55)
        self._rect(36, 40, 2, 12, (0.5, 0.47, 0.4), 0.45)
        self.set_open(0.0)

    def _pos(self, dx, dy, w, h):
        s = self.s
        return ((self.cx + (dx - w / 2.0) * s, self.cy + (dy - h / 2.0) * s), (w * s, h * s))

    def _el(self, dx, dy, w, h, color, opacity=1.0):
        pos, size = self._pos(dx, dy, w, h)
        return _bsl_img(self.parent, 'circle', pos, size, color, opacity)

    def _rect(self, dx, dy, w, h, color, opacity=1.0):
        pos, size = self._pos(dx, dy, w, h)
        return _bsl_img(self.parent, 'white', pos, size, color, opacity)

    def eye_pos(self, index):
        sx = -1 if index == 0 else 1
        return (self.cx + sx * 27 * self.s, self.cy + 8 * self.s)

    def mouth_pos(self):
        return (self.cx, self.cy + (-58 - self.open * 0.5) * self.s)

    def set_open(self, value):
        self.open = value
        for widget, dx, dy, w, h, f in self.jaw:
            pos, _size = self._pos(dx, dy - f * value, w, h)
            _bsl_edit(widget, position=pos)
        mh = 8 + value * 1.05
        pos, size = self._pos(0, -58 - value * 0.5, 62, mh)
        _bsl_edit(self.mouth, position=pos, size=size)
        pos, size = self._pos(0, -58 - value * 0.5, 38, max(2.0, mh - 6))
        _bsl_edit(self.mouth_glow, position=pos, size=size)

    def set_eyes(self, level, red):
        for (flare, ex, ey), (pupil, _px, _py) in zip(self.flares, self.pupils):
            d = 16 + 26 * level
            pos, size = self._pos(ex, ey, d, d)
            _bsl_edit(flare, position=pos, size=size, opacity=0.25 + 0.55 * level)
            d2 = 9 + 8 * level
            pos, size = self._pos(ex, ey, d2, d2)
            _bsl_edit(pupil, position=pos, size=size)
            if red > 0.01:
                _bsl_edit(flare, color=(1.0, 0.18 + 0.1 * (1 - red), 0.1))
                _bsl_edit(pupil, color=(1.0, 0.75 + 0.2 * (1 - red), 0.6))

class _BonV2Window:

    def __init__(self):
        global _bm_sound_on
        target_w, target_h = (1080, 760)
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (target_w, target_h)
        self._width = min(target_w, max(420, int(sw - 40)))
        self._height = min(target_h, max(500, int(sh - 40)))
        W, H = (self._width, self._height)
        x = max(20, (sw - W) * 0.5)
        y = max(20, (sh - H) * 0.5)
        try:
            self._theme = int(babase.app.config.get(_BM_CFG_THEME, 0)) % len(_BM_THEMES)
            _bm_sound_on = bool(babase.app.config.get(_BM_CFG_SOUND, True))
        except Exception:
            self._theme = 0
        self._closed = False
        self._reg_list = []
        self._t0 = time.monotonic()
        self._skip = 0.0
        self._last_t = 0.0
        self._n = 0
        self._delay = 0.05
        self._cost = 0.0
        self._errors = 0
        self._energy = 0.0
        self._jaw_target = 0.0
        self._jaw_force = None
        self._next_jaw = 1.2
        self._chatter = 0
        self._chatter_next = 0.0
        self._last_clack = -9.0
        self._laser_t0 = None
        self._next_laser = 4.5
        self._fly_t0 = None
        self._next_fly = 2.5
        self._fly_phase = 0
        self._light = 1.0
        u = max(0.62, min(1.12, H / 760.0))
        self._u = u
        s = u
        cx = W / 2.0
        cy = H - 0.215 * H
        title_y = cy - 135 * s
        self.root_widget = bui.containerwidget(parent=gsw('overlay_stack'), position=(x, y), size=(W, H), transition='in_scale', scale=1.0, color=(0.05, 0.1, 0.07))
        root = self.root_widget
        self._build_background(root, W, H, cx, cy, s)
        self._skull = _BMSkull(root, cx, cy, s, self._reg)
        self._build_title(root, W, title_y, u)
        decor_y = title_y - 14
        bui.textwidget(parent=root, position=(35, decor_y), size=(180, 35), text='🕸', h_align='left', v_align='center', scale=1.2, color=(0.55, 0.55, 0.55))
        bui.textwidget(parent=root, position=(W - 215, decor_y), size=(180, 35), text='🦇', h_align='right', v_align='center', scale=1.2, color=(0.55, 0.55, 0.55))
        self._build_buttons(root, W, H, u, title_y)
        self._build_equalizer(root, W, u)
        self._build_top_controls(root, W, H)
        self._build_effects(root, W, H, cx, cy, s)
        self._apply_theme(0.0, 1.0)
        self._tick()

    def _reg(self, kind, widget, key, mult=1.0, extra=None):
        if widget is not None:
            self._reg_list.append((kind, widget, key, mult, extra))
        return widget

    def _apply_theme(self, drift, bright):
        C = _bm_theme(self._theme, drift, bright)
        self._colors = C
        for kind, widget, key, mult, extra in self._reg_list:
            try:
                if key == 'band':
                    col = _bm_mix(_bm_mix(C['mid'], C['dark'], 0.25), C['deep'], extra)
                elif key == 'ext':
                    col = _bm_mix(tuple((c * 0.55 for c in C['accent'])), tuple((c * 1.2 for c in C['deep'])), extra)
                else:
                    col = tuple((min(1.0, c * mult) for c in C[key]))
                if kind == 'img':
                    bui.imagewidget(edit=widget, color=col)
                elif kind == 'btn':
                    bui.buttonwidget(edit=widget, color=col)
                elif kind == 'txt':
                    bui.textwidget(edit=widget, color=col)
            except Exception:
                pass
        try:
            bui.containerwidget(edit=self.root_widget, color=C['deep'])
        except Exception:
            pass

    def _build_background(self, root, W, H, cx, cy, s):
        bands = 24
        bh = (H - 16) / float(bands)
        for i in range(bands):
            w = _bsl_img(root, 'white', (8, H - 8 - (i + 1) * bh), (W - 16, bh + 1.0), (0.1, 0.1, 0.1), 1.0)
            self._reg('img', w, 'band', 1.0, i / float(bands - 1))
        self._glows = []
        for gx, gy, dia, op in ((cx, cy - 30, W * 0.85, 0.07), (W * 0.12, H * 0.16, W * 0.55, 0.06), (W * 0.88, H * 0.16, W * 0.55, 0.06)):
            g = _bsl_img(root, 'circle', (gx - dia / 2, gy - dia * 0.35), (dia, dia * 0.7), (1, 1, 1), op)
            self._reg('img', g, 'accent', 0.7)
            self._glows.append((g, op))
        for pos, size in (((14, H - 12), (W - 28, 2)), ((14, 10), (W - 28, 2)), ((10, 14), (2, H - 28)), ((W - 12, 14), (2, H - 28))):
            self._reg('img', _bsl_img(root, 'white', pos, size, (1, 1, 1), 0.85), 'accent', 0.9)

    def _build_title(self, root, W, title_y, u):
        self._title_layers = []
        K = 8
        scale = 1.65 * max(0.75, u)
        for k in range(K, -1, -1):
            front = k == 0
            off = k * 1.25 * u
            w = bui.textwidget(parent=root, position=(W / 2 + off, title_y - off * 1.15), size=(0, 0), text='Bon Menu', h_align='center', v_align='center', scale=scale, color=(0.95, 0.8, 0.12), shadow=1.0 if front else 0.0, flatness=0.0)
            if front:
                self._reg('txt', w, 'light', 1.0)
            else:
                self._reg('txt', w, 'ext', 1.0, (k - 1) / float(K))
            self._title_layers.append((w, k))
        self._title_scale = scale

    def _build_buttons(self, root, W, H, u, title_y):
        gap = 14
        cols = 2
        bwid = int((W - 3 * gap) / cols)
        bh = int(round(50 * u))
        pitch = bh + int(round(11 * u))
        top_y = int(title_y - 40 * u - bh)
        labels = [('Net', (0.15, 1.0, 0.35), _on_net_toggle), ('Spam', (1.0, 0.25, 0.65), _open_spam_window), ('Finglish', (0.75, 0.55, 1.0), _on_finglish_toggle), ('Party🪩', (0.8, 0.8, 0.8), _on_party_toggle), ('Live Ping', (0.25, 0.95, 1.0), _open_live_ping), ('Channel', (0.05, 0.82, 0.88), _open_studiobon_channel), ('Party🎭', (1.0, 0.12, 0.12), _on_character_party_toggle), ('Welcome', (1.0, 0.75, 0.2), _open_welcome_settings), ('📁File Manager', (1.0, 0.84, 0.12), _open_file_manager), ('Bslife Reset', (0.62, 0.88, 1.0), _open_bslife_reset)]
        self._button_bottom = top_y - 4 * pitch
        for idx, (label, text_col, callback) in enumerate(labels):
            row, col = (idx // cols, idx % cols)
            bx = gap + col * (bwid + gap)
            by = top_y - row * pitch
            fixed = (0.02, 0.32, 0.38) if label == 'Channel' else None
            btn = self._raised_button(root, bx, by, bwid, bh, label, text_col, callback, 0.74, fixed)
            if label.startswith('Party'):
                _party_label_widget(root, bx + 8, by + 8)

    def _raised_button(self, root, bx, by, bw_, bh_, label, text_col, callback, text_scale, fixed=None):
        depth = max(5, int(bh_ * 0.11))
        _bsl_img(root, 'white', (bx - 2, by - depth - 5), (bw_ + 4, bh_ + 3), (0, 0, 0), 0.4)
        base = _bsl_img(root, 'white', (bx, by - depth), (bw_, bh_), (0.1, 0.1, 0.1), 1.0)
        self._reg('img', base, 'btn_edge', 1.0)
        btn = bw(parent=root, position=(bx, by), size=(bw_, bh_), button_type='square', label=label, text_scale=text_scale, color=fixed or (0.2, 0.2, 0.2), textcolor=text_col, autoselect=True, on_activate_call=callback)
        if fixed is None:
            self._reg('btn', btn, 'btn', 1.0)
        _bsl_img(root, 'white', (bx + 2, by + bh_ - 4), (bw_ - 4, 2.5), (1, 1, 1), 0.5)
        _bsl_img(root, 'white', (bx + 2, by + bh_ * 0.5), (bw_ - 4, bh_ * 0.5 - 4), (1, 1, 1), 0.06)
        _bsl_img(root, 'white', (bx + 1, by + 3), (2, bh_ - 8), (1, 1, 1), 0.22)
        _bsl_img(root, 'white', (bx + bw_ - 3, by + 3), (2, bh_ - 8), (0, 0, 0), 0.4)
        _bsl_img(root, 'white', (bx + 3, by + 1), (bw_ - 6, 2), (0, 0, 0), 0.35)
        return btn

    def _build_top_controls(self, root, W, H):
        self._colour_btn = self._raised_button(root, 22, H - 64, 108, 40, 'Colour', (1, 1, 1), bui.WeakCall(self._cycle_theme), 0.8)
        self._sound_btn = self._raised_button(root, 142, H - 64, 100, 40, self._sound_label(), (1, 1, 1), bui.WeakCall(self._toggle_sound), 0.7)
        close_btn = self._raised_button(root, W - 72, H - 64, 48, 42, '✕', (1, 1, 1), bui.WeakCall(self._close), 0.9, (0.45, 0.12, 0.12))
        try:
            bui.containerwidget(edit=root, cancel_button=close_btn)
        except Exception:
            pass

    def _sound_label(self):
        return '🔊 On' if _bm_sound_on else '🔇 Off'

    def _build_equalizer(self, root, W, u):
        self._eq = []
        n = 34
        inner = W - 80
        step = inner / float(n)
        self._eq_max = max(24.0, 52.0 * u)
        self._eq_y = 26
        for i in range(n):
            w = _bsl_img(root, 'white', (40 + i * step, self._eq_y), (max(4.0, step * 0.62), 6), (1, 1, 1), 0.85)
            self._reg('img', w, 'accent', 0.85)
            self._eq.append(w)
        self._eq_step = step
        bui.textwidget(parent=root, position=(0, 8), size=(W, 16), text='STUDIOBON  •  BON MENU', h_align='center', v_align='center', scale=0.45, color=(0.6, 0.7, 0.75))

    def _build_effects(self, root, W, H, cx, cy, s):
        sk = self._skull
        self._beams = []
        n = 16
        length = min(0.4 * W, 380 * s)
        for eye, sign in ((0, -1), (1, 1)):
            ex, ey = sk.eye_pos(eye)
            dx, dy = (sign * 0.8, -0.6)
            glow, core = ([], [])
            for k in range(n):
                frac = k / float(n - 1)
                px, py = (ex + dx * length * frac, ey + dy * length * frac)
                d1 = (26 - 12 * frac) * s
                d2 = (10 - 5 * frac) * s
                glow.append(_bsl_img(root, 'circle', (px - d1 / 2, py - d1 / 2), (d1, d1), (1.0, 0.12, 0.08), 0.0))
                core.append(_bsl_img(root, 'circle', (px - d2 / 2, py - d2 / 2), (d2, d2), (1.0, 0.9, 0.75), 0.0))
            self._beams.append((glow, core))
        self._fly_layers = []
        K = 7
        for k in range(K, -1, -1):
            w = bui.textwidget(parent=root, position=(-500, -500), size=(0, 0), text='', h_align='center', v_align='center', scale=1.6, color=(1, 1, 1), shadow=1.0 if k == 0 else 0.0, flatness=0.0)
            if k == 0:
                self._reg('txt', w, 'light', 1.0)
            else:
                self._reg('txt', w, 'ext', 1.0, (k - 1) / float(K))
            self._fly_layers.append((w, k))
        self._fly_glow = _bsl_img(root, 'circle', (-500, -500), (10, 10), (1, 1, 1), 0.0)
        self._reg('img', self._fly_glow, 'accent', 1.0)
        self._fly_shown = False

    def _cycle_theme(self):
        self._theme = (self._theme + 1) % len(_BM_THEMES)
        try:
            babase.app.config[_BM_CFG_THEME] = self._theme
            babase.app.config.commit()
        except Exception:
            pass
        self._apply_theme(0.0, self._light)
        _bm_play('ding')
        self._energy = 1.0
        try:
            push('Colour: ' + _BM_THEMES[self._theme][0], color=self._colors['accent'], transient=True)
        except Exception:
            pass

    def _toggle_sound(self):
        global _bm_sound_on
        _bm_sound_on = not _bm_sound_on
        try:
            babase.app.config[_BM_CFG_SOUND] = _bm_sound_on
            babase.app.config.commit()
        except Exception:
            pass
        try:
            bui.buttonwidget(edit=self._sound_btn, label=self._sound_label())
        except Exception:
            pass
        _bm_play('ding')

    def _close(self):
        global _mlon_window
        self._closed = True
        try:
            bui.containerwidget(edit=self.root_widget, transition='out_scale')
        except Exception:
            try:
                bui.widget(edit=self.root_widget, delete=True)
            except Exception:
                pass
        _mlon_window = None

    def _guard(self, fn, *args):
        try:
            fn(*args)
        except Exception:
            self._errors += 1

    def _tick(self):
        if self._closed:
            return
        try:
            if not _widget_exists(self.root_widget):
                self._closed = True
                return
        except Exception:
            pass
        began = time.perf_counter()
        t = time.monotonic() - self._t0 + self._skip
        dt = max(0.0, min(0.25, t - self._last_t))
        self._last_t = t
        self._n += 1
        self._energy *= 0.93
        self._guard(self._update_light, t)
        self._guard(self._update_jaw, t, dt)
        self._guard(self._update_laser, t)
        self._guard(self._update_fly, t)
        self._guard(self._update_title, t)
        self._guard(self._update_eq, t)
        cost = time.perf_counter() - began
        self._cost = self._cost * 0.8 + cost * 0.2
        if self._cost > 0.03:
            self._delay = min(0.09, self._delay * 1.15)
        elif self._cost < 0.012:
            self._delay = max(0.045, self._delay * 0.95)
        try:
            teck(self._delay, bui.WeakCall(self._tick))
        except Exception:
            pass

    def _update_light(self, t):
        self._light = 0.95 + 0.1 * math.sin(t * 0.7)
        if self._n % 3 == 0:
            self._apply_theme(0.012 * math.sin(t * 0.45), self._light)
        for i, (g, base) in enumerate(self._glows):
            _bsl_edit(g, opacity=max(0.0, base * (0.75 + 0.45 * math.sin(t * (0.9 + i * 0.37) + i * 1.7))))

    def _update_title(self, t):
        bounce = 1.0 + 0.012 * math.sin(t * 2.0)
        for w, k in self._title_layers:
            try:
                bui.textwidget(edit=w, scale=self._title_scale * bounce)
            except Exception:
                pass

    def _update_eq(self, t):
        base = 0.25 + 0.75 * min(1.0, self._energy + 0.18)
        for i, w in enumerate(self._eq):
            v = 0.25 + 0.75 * abs(math.sin(t * (1.3 + 0.17 * (i % 11)) + i * 0.9))
            h = 4.0 + v * base * self._eq_max
            _bsl_edit(w, size=(max(4.0, self._eq_step * 0.62), h))

    def _update_jaw(self, t, dt):
        sk = self._skull
        if self._jaw_force is not None:
            target = self._jaw_force
        else:
            if self._chatter > 0:
                if t >= self._chatter_next:
                    self._jaw_target = 0.0 if self._jaw_target > 4 else _bm_random.uniform(10, 21)
                    self._chatter_next = t + _bm_random.uniform(0.12, 0.22)
                    self._chatter -= 1
            elif t >= self._next_jaw:
                self._chatter = _bm_random.randint(4, 8)
                self._chatter_next = t
                self._next_jaw = t + _bm_random.uniform(2.2, 4.8)
            else:
                self._jaw_target = 0.0
            target = self._jaw_target
        prev = sk.open
        new = prev + (target - prev) * min(1.0, dt * 14.0)
        if abs(new - prev) > 0.15:
            sk.set_open(new)
        if prev > 11 and new <= 11 and (t - self._last_clack > 0.7) and (self._jaw_force is None):
            self._last_clack = t
            self._energy = max(self._energy, 0.4)
            if _bm_random.random() < 0.35:
                _bm_play('deek')

    def _update_laser(self, t):
        sk = self._skull
        busy = self._fly_t0 is not None and t - self._fly_t0 > 1.2 and (t - self._fly_t0 < 3.2)
        if self._laser_t0 is None:
            if t >= self._next_laser and (not busy):
                self._laser_t0 = t
                self._energy = 1.0
                _bm_play('shieldUp')
            else:
                return
        p = t - self._laser_t0
        dur = 1.15
        n = len(self._beams[0][0])
        if p >= dur:
            for glow, core in self._beams:
                for w in glow + core:
                    _bsl_edit(w, opacity=0.0)
            sk.set_eyes(0.0, 0.0)
            self._laser_t0 = None
            self._next_laser = t + _bm_random.uniform(5.0, 9.0)
            return
        grow = min(1.0, p / 0.22)
        fade = 1.0 if p < dur - 0.25 else max(0.0, (dur - p) / 0.25)
        for glow, core in self._beams:
            for k in range(n):
                frac = k / float(n - 1)
                if frac <= grow:
                    flick = 0.82 + 0.18 * _bm_random.random()
                    _bsl_edit(glow[k], opacity=0.55 * fade * flick * (1.0 - 0.3 * frac))
                    _bsl_edit(core[k], opacity=0.95 * fade * flick)
                else:
                    _bsl_edit(glow[k], opacity=0.0)
                    _bsl_edit(core[k], opacity=0.0)
        sk.set_eyes(min(1.0, 0.4 + 0.6 * fade), min(1.0, p / 0.15) * fade)

    def _fly_show(self, shown):
        if shown == self._fly_shown:
            return
        self._fly_shown = shown
        for w, k in self._fly_layers:
            try:
                bui.textwidget(edit=w, text='StudioBon' if shown else '')
            except Exception:
                pass
        if not shown:
            _bsl_edit(self._fly_glow, opacity=0.0)

    def _fly_move(self, x, y, scale, glow_op):
        off = 1.7 * max(0.25, scale)
        for w, k in self._fly_layers:
            try:
                bui.textwidget(edit=w, position=(x + k * off, y - k * off * 1.1), scale=scale)
            except Exception:
                pass
        d = 190 * scale
        _bsl_edit(self._fly_glow, position=(x - d / 2, y - d * 0.3), size=(d, d * 0.6), opacity=glow_op)

    def _update_fly(self, t):
        W, H = (self._width, self._height)
        sk = self._skull
        if self._fly_t0 is None:
            if t < self._next_fly:
                return
            self._fly_t0 = t
            self._next_fly = t + _BM_FLY_EVERY
            self._fly_phase = 0
            _bm_play('swish')
        p = t - self._fly_t0
        ex, ey = sk.eye_pos(0)
        if p < 1.9:
            e = _bm_ease(p / 1.9)
            sx, sy = (-230.0, ey + 70.0 * self._u)
            x = sx + (ex - sx) * e
            y = sy + (ey - sy) * e + 24 * math.sin(p * 3.3) * (1.0 - e)
            self._fly_show(True)
            self._fly_move(x, y, 1.7 * (1.0 - e) + 0.16 * e, 0.28)
            sk.set_eyes(min(1.0, e * 1.1), 0.0)
        elif p < 2.45:
            if self._fly_phase == 0:
                self._fly_phase = 1
                self._energy = 1.0
                _bm_play('powerup01')
            self._fly_show(False)
            self._jaw_force = 24.0 if p > 2.1 else None
            sk.set_eyes(1.0, 0.0)
        elif p < 4.6:
            if self._fly_phase == 1:
                self._fly_phase = 2
                _bm_play('gunCocking')
            self._jaw_force = 24.0 if p < 3.4 else None
            q = _bm_ease((p - 2.45) / 2.15)
            mx, my = sk.mouth_pos()
            cx1, cy1 = (mx + 0.12 * W, my - 0.22 * H)
            ex2, ey2 = (W + 260.0, 70.0)
            x = (1 - q) ** 2 * mx + 2 * (1 - q) * q * cx1 + q * q * ex2
            y = (1 - q) ** 2 * my + 2 * (1 - q) * q * cy1 + q * q * ey2
            self._fly_show(True)
            self._fly_move(x, y, 0.2 + 1.5 * q, 0.3 * min(1.0, q * 3.0))
            sk.set_eyes(max(0.0, 1.0 - q * 1.4), 0.0)
        else:
            self._fly_show(False)
            self._jaw_force = None
            self._fly_t0 = None
            sk.set_eyes(0.0, 0.0)
_spam_window = None
_spam_mode = False
_net_mode = False
import collections as _sb_collections
import os as _sb_os
_SB_ACCENT = (0.08, 0.78, 0.82)
_SB_PANEL_BG = (0.025, 0.055, 0.095)
_SB_PANEL_INNER = (0.035, 0.085, 0.13)
_SB_TEXT = (0.86, 0.95, 1.0)
_SB_CONFIG_WELCOME = 'StudioBon Welcome Settings'
_SB_CONFIG_AUTOCHAT = 'StudioBon Auto Chat Rules'
_sb_selected_target = None
_sb_ping_cache = {}
_sb_server_local_ping = None
_sb_ping_history = []
_sb_kills_by_name = {}
_sb_deaths_by_name = {}
_sb_local_kills = 0
_sb_death_seen = {}
_sb_last_incoming = {}
_sb_autochat_last_rule = {}
_sb_autochat_recent_outgoing = {}
_sb_autochat_fields = {}
_sb_autochat_rule_buttons = {}
_sb_welcome_field = None
_sb_welcome_toggle_widget = None
_sb_welcome_enabled = True
_sb_welcome_message = 'سلام به همگی! ❤️'
_sb_autochat_enabled = False
_sb_autochat_rules = []

def _sb_config_get(key, default=None):
    try:
        value = babase.app.config.get(key, default)
        return value if value is not None else default
    except Exception:
        return default

def _sb_config_set(key, value):
    try:
        babase.app.config[key] = value
        babase.app.config.commit()
        return True
    except Exception:
        return False

def _sb_roster():
    try:
        raw = bs.get_game_roster() or []
    except Exception:
        raw = []
    result = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        players = [p for p in entry.get('players') or [] if isinstance(p, dict)]
        if not players:
            continue
        cid = entry.get('client_id', entry.get('clientID', entry.get('clientid', -1)))
        try:
            cid = int(cid)
        except Exception:
            cid = -1
        names = []
        for player in players:
            name = player.get('name_full') or player.get('nameFull') or player.get('name') or player.get('name_full_raw')
            if name:
                names.append(str(name))
        name = names[0] if names else 'Player'
        result.append({'client_id': cid, 'name': name, 'names': names, 'account_id': entry.get('account_id', entry.get('accountID')), 'raw': entry})
    return result

def _sb_player_name(player):
    if player is None:
        return 'Unknown'
    for full in (True, False):
        try:
            fn = getattr(player, 'getname', None)
            if callable(fn):
                try:
                    name = fn(full=full)
                except TypeError:
                    name = fn()
                if name:
                    return str(name)
        except Exception:
            pass
    for attr in ('name', 'name_full', 'nameFull'):
        try:
            value = getattr(player, attr, None)
            if value:
                return str(value)
        except Exception:
            pass
    try:
        sessionplayer = getattr(player, 'sessionplayer', None)
        fn = getattr(sessionplayer, 'getname', None)
        if callable(fn):
            value = fn()
            if value:
                return str(value)
    except Exception:
        pass
    return 'Unknown'

def _sb_direct_player_ping(client_id):
    if client_id is None or client_id < 0:
        return None
    candidates = [bs, babase]
    for obj in (getattr(bs, '_ba', None), getattr(babase, '_ba', None)):
        if obj is not None:
            candidates.append(obj)
    for obj in candidates:
        try:
            fn = getattr(obj, 'get_client_ping', None)
            if callable(fn):
                value = fn(client_id)
                if isinstance(value, (int, float)) and 0 <= value < 10000:
                    _sb_ping_cache[client_id] = int(value)
                    return int(value)
        except Exception:
            continue
    return _sb_ping_cache.get(client_id)

def _sb_ping_label(client_id):
    value = _sb_direct_player_ping(client_id)
    return '%d ms' % value if value is not None else '— / server ping'

def _sb_request_player_ping(client_id):
    try:
        if client_id is None or int(client_id) < 0:
            push('Player ID is not available', color=(1.0, 0.5, 0.3))
            return
        _party_send('/ping %d' % int(client_id))
        push('Ping request sent to server', color=(0.25, 0.9, 1.0))
    except Exception:
        pass

def _sb_parse_server_ping_message(msg):
    global _sb_server_local_ping
    try:
        text = str(msg)
        if (re.search('(?i)(your|my|self|local)\\s+ping', text) or re.search('(?i)^\\s*ping\\s*[:=]', text)) and (not re.search('(?i)ping\\s+(of|for)\\b', text)):
            local_match = re.search('(?i)ping[^0-9]{0,20}(\\d{1,4})\\s*ms\\b', text)
            if local_match:
                _sb_server_local_ping = int(local_match.group(1))
        patterns = [re.compile('(?i)([^:\\n]{1,40})\\s*[:\\-]\\s*(\\d{1,4})\\s*ms\\b'), re.compile('(?i)ping\\s+(?:of|for)\\s+(.{1,40}?)\\s*[:\\-]?\\s*(\\d{1,4})\\s*ms\\b'), re.compile('(?i)(\\d{1,4})\\s*ms\\s*(?:ping)?\\s*(?:for|of)\\s+(.{1,40})$')]
        for idx, pattern in enumerate(patterns):
            match = pattern.search(text)
            if not match:
                continue
            if idx == 2:
                ping, name = (match.group(1), match.group(2))
            else:
                name, ping = (match.group(1), match.group(2))
            name = name.strip().strip('[]() ')
            value = int(ping)
            for person in _sb_roster():
                if person['name'].strip().lower() == name.lower() or any((n.strip().lower() == name.lower() for n in person['names'])):
                    if person['client_id'] >= 0:
                        _sb_ping_cache[person['client_id']] = value
            break
    except Exception:
        pass

class _SBPanel:

    def __init__(self, title, accent=_SB_ACCENT, width=980, height=680):
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (width, height)
        self._width = min(width, max(420, int(sw - 30)))
        self._height = min(height, max(440, int(sh - 30)))
        x = max(10, (sw - self._width) * 0.5)
        y = max(10, (sh - self._height) * 0.5)
        self._closed = False
        self.root_widget = (_sk_root if getattr(self, '_SK_SKIN', True) else _sk_plain)(parent=gsw('overlay_stack'), position=(x, y), size=(self._width, self._height), transition='in_scale', scale=1.0, color=_SB_PANEL_BG)
        _sk_txt(parent=self.root_widget, position=(18, self._height - 62), size=(self._width - 90, 42), text=title, h_align='left', v_align='center', scale=1.15, color=accent, shadow=1.0, flatness=0.2)
        _sk_txt(parent=self.root_widget, position=(18, self._height - 88), size=(self._width - 36, 20), text='STUDIOBON  //  API 9  •  LIVE TOOLS', h_align='left', v_align='center', scale=0.55, color=(0.35, 0.68, 0.82))
        _sk_btn(parent=self.root_widget, position=(self._width - 58, self._height - 66), size=(38, 38), button_type='square', label='✕', text_scale=0.9, color=(0.35, 0.07, 0.12), textcolor=(1, 1, 1), on_activate_call=bui.WeakCall(self.close))

    def make_scroll(self, content_height):
        margin = 18
        sy = 54
        sh = self._height - 160
        sw = self._width - 2 * margin
        scroll = bui.scrollwidget(parent=self.root_widget, position=(margin, sy), size=(sw, sh), highlight=False, capture_arrows=True)
        content = bui.containerwidget(parent=scroll, size=(sw, max(sh, int(content_height))), background=False)
        return (content, sw, max(sh, int(content_height)))

    def close(self):
        self._closed = True
        try:
            bui.containerwidget(edit=self.root_widget, transition='out_scale')
        except Exception:
            try:
                bui.widget(edit=self.root_widget, delete=True)
            except Exception:
                pass
_smart_target_window = None

def _open_smart_target():
    global _smart_target_window
    try:
        if _smart_target_window is not None:
            _smart_target_window.close()
        _smart_target_window = _SmartTargetWindow()
    except Exception as exc:
        try:
            push('Smart Target error: %s' % exc, color=(1, 0.3, 0.3))
        except Exception:
            pass
_sb_electronic_target_id = None
_sb_electronic_target_generation = 0
_sb_electronic_last_step_time = 0.0
_SB_ELECTRONIC_MIN_STEP_GAP = 9.5
_sb_air_defense_enabled = False

def _sb_notice(text, color=(1.0, 1.0, 1.0)):
    try:
        push(text, color=color, transient=True)
        return
    except TypeError:
        pass
    except Exception:
        return
    try:
        push(text, color=color)
    except Exception:
        pass
_sb_life_msg_enabled = False
_sb_life_msg_poll_running = False
_sb_life_msg_seen_messages = []
_SB_ELECTRONIC_COMMAND_GROUPS = (('fr', 'hug'), ('fl',), ('sl',), ('cu', 'bo'))
_SB_ELECTRONIC_STEP_DELAYS = (12.0, 10.0, 22.0, 26.0)
_SB_ELECTRONIC_PAIR_GAP = 0.03

def _sb_electronic_identity(person):
    ident = _sb_person_stable_id(person)
    if ident:
        return str(ident).strip()
    account = person.get('account_id') if isinstance(person, dict) else None
    if account is not None:
        account = str(account).strip()
        if account and account.casefold() not in ('none', 'unknown', 'server'):
            return 'account:' + account
    return None

def _sb_electronic_find_live_target():
    wanted = str(_sb_electronic_target_id or '').casefold()
    if not wanted:
        return None
    for person in _sb_roster():
        ident = _sb_electronic_identity(person)
        if ident and ident.casefold() == wanted:
            try:
                cid = int(person.get('client_id', -1))
            except Exception:
                cid = -1
            if cid >= 0:
                return (person, cid)
    return None

def _sb_electronic_stop(show_notice=True):
    global _sb_electronic_target_id, _sb_electronic_target_generation
    global _sb_electronic_last_step_time
    _sb_electronic_target_id = None
    _sb_electronic_target_generation += 1
    _sb_electronic_last_step_time = 0.0
    if show_notice:
        _sb_notice('سامانه غیرفعال شد فرمانده🫡', (1.0, 0.35, 0.35))
_sb_air_mode = None
_sb_air_generation = 0
_sb_air_last_send = 0.0
_sb_air_schedule = []
_sb_air_panel = None
_sb_air_ids_cache = (0.0, frozenset(), 0)
_sb_air_log_lines = 0
_SB_AIR_MIN_GAP = 2.0
_SB_AIR_AUTO_MESSAGES = (('pun', 20.0), ('h', 22.0), ('sh', 38.0))
_SB_AIR_REPLIES = (('fr', 'u'), ('cu', 'h'), ('sl', 'sh'))
_SB_AIR_ALERTS = {'r': '({device}) Tried to Remove you ⚠️', 'd': "🤏don't try To kill Me ({device})", 'k': '({device}) Wants Kick me Out! 😆'}
_SB_AIR_DEBUG_LOG = True

def _sb_air_log(text):
    global _sb_air_log_lines
    if not _SB_AIR_DEBUG_LOG or _sb_air_log_lines > 400:
        return
    try:
        import os as _air_os
        path = _air_os.path.join(_air_os.path.dirname(_air_os.path.abspath(__file__)), 'studiobon_air_defense.log')
        _sb_air_log_lines += 1
        with open(path, 'a', encoding='utf-8') as handle:
            handle.write('[%s] %s\n' % (time.strftime('%H:%M:%S'), text))
    except Exception:
        pass

def _sb_air_clean(text):
    out = []
    for ch in str(text if text is not None else ''):
        o = ord(ch)
        if 57344 <= o <= 63743 or o == 65279 or 8203 <= o <= 8207 or (8234 <= o <= 8238) or (8294 <= o <= 8297):
            continue
        out.append(ch)
    return ''.join(out).strip().casefold()

def _sb_air_strings(value, depth=0):
    found = []
    if depth > 4 or value is None:
        return found
    if isinstance(value, str):
        found.append(value)
        text = value.strip()
        if text[:1] in '{[':
            try:
                import json as _air_json
                found.extend(_sb_air_strings(_air_json.loads(text), depth + 1))
            except Exception:
                pass
    elif isinstance(value, dict):
        for item in value.values():
            found.extend(_sb_air_strings(item, depth + 1))
    elif isinstance(value, (list, tuple)):
        for item in value:
            found.extend(_sb_air_strings(item, depth + 1))
    return found

def _sb_air_account_names():
    names = set()
    try:
        plus = getattr(babase.app, 'plus', None)
        if plus is not None:
            for method_name in ('get_v1_account_name', 'get_v1_account_display_string'):
                method = getattr(plus, method_name, None)
                if callable(method):
                    value = _sb_air_clean(method())
                    if value and value not in ('none', 'unknown'):
                        names.add(value)
    except Exception:
        pass
    return names

def _sb_air_resolve_identity():
    accounts = _sb_air_account_names()
    try:
        roster = bs.get_game_roster() or []
    except Exception:
        roster = []
    matches = []
    for entry in roster:
        if not isinstance(entry, dict):
            continue
        fields = [entry.get('display_string'), entry.get('spec_string')]
        for player in entry.get('players') or []:
            if isinstance(player, dict):
                fields.extend((player.get('name'), player.get('name_full')))
        folded = set()
        for field in fields:
            for text in _sb_air_strings(field):
                cleaned = _sb_air_clean(text)
                if cleaned:
                    folded.add(cleaned)
        if accounts & folded:
            matches.append(entry)
    if len(matches) > 1:
        exact = [e for e in matches if _sb_air_clean(e.get('display_string')) in accounts]
        if exact:
            matches = exact
    ids = set()
    for account in accounts:
        ids.add(account)
        ids.add(account.split(' ')[0])
    for entry in matches:
        cid = entry.get('client_id', entry.get('clientID'))
        if cid is not None:
            ids.add(str(cid).strip())
        shown = _sb_air_clean(entry.get('display_string'))
        if shown:
            ids.add(shown.split(' ')[0])
        for player in entry.get('players') or []:
            if isinstance(player, dict):
                for key in ('name_full', 'name'):
                    cleaned = _sb_air_clean(player.get(key))
                    if cleaned:
                        ids.add(cleaned.split(' ')[0])
    ids.discard('')
    return (frozenset(ids), matches)

def _sb_air_ids(force=False):
    global _sb_air_ids_cache
    now = time.monotonic()
    stamp, ids, _count = _sb_air_ids_cache
    if force or now - stamp > 2.5:
        try:
            ids, matches = _sb_air_resolve_identity()
            _sb_air_ids_cache = (now, ids, len(matches))
        except Exception:
            _sb_air_ids_cache = (now, ids, 0)
    return _sb_air_ids_cache[1]

def _sb_air_send(text):
    global _sb_air_last_send
    _sb_air_last_send = time.monotonic()
    bs.chatmessage(text)

def _sb_air_note_send():
    global _sb_air_last_send
    _sb_air_last_send = time.monotonic()

def _sb_air_sender_account(sender):
    sender = str(sender or '').strip()
    wanted = _sb_air_clean(sender)
    first = wanted.split(' ')[0] if wanted else ''
    try:
        roster = _sb_roster()
    except Exception:
        roster = []
    exact, loose = ([], [])
    for person in roster:
        names = [str(n).strip() for n in person.get('names') or [] if n]
        raw = person.get('raw') if isinstance(person.get('raw'), dict) else {}
        for key in ('display_string', 'displayString', 'account_name'):
            value = raw.get(key)
            if value:
                names.append(str(value).strip())
        folded = [_sb_air_clean(n) for n in names if n]
        if wanted and wanted in folded:
            exact.append(person)
        elif first and any((n.split(' ')[0] == first for n in folded)):
            loose.append(person)
    pool = exact or loose
    if len(pool) == 1:
        person = pool[0]
        try:
            ident = _sb_person_device_id(person)
        except Exception:
            ident = None
        if ident:
            return str(ident)
        raw = person.get('raw') if isinstance(person.get('raw'), dict) else {}
        shown = raw.get('display_string') or raw.get('displayString')
        if shown:
            return ''.join((ch for ch in str(shown) if not 57344 <= ord(ch) <= 63743)).strip()
    return sender

def _sb_life_msg_handle_incoming(msg):
    if not _sb_life_msg_enabled:
        return
    try:
        split_message = str(msg).split(': ', 1)
        if len(split_message) != 2:
            return
        parts = split_message[1].strip().split()
        if len(parts) < 2:
            return
        word = parts[0].casefold()
        plain = word.strip('%.,:;!?')
        reply = None
        alert = None
        for command, answer in _SB_AIR_REPLIES:
            if command in word:
                reply = answer
                break
        if reply is None and plain in _SB_AIR_ALERTS:
            alert = plain
        if reply is None and alert is None:
            return
        target = _sb_air_clean(parts[1].strip('%.,:;!?'))
        if not target:
            return
        ids = _sb_air_ids()
        if target not in ids:
            ids = _sb_air_ids(force=True)
        _sb_air_log('cmd=%r target=%r mine=%s sender=%r' % (word, target, target in ids, split_message[0][:40]))
        if target not in ids:
            return
        if reply is not None:
            _sb_air_send(reply)
        else:
            device = _sb_air_sender_account(split_message[0])
            _sb_air_send(_SB_AIR_ALERTS[alert].replace('{device}', device))
    except Exception as exc:
        _sb_air_log('handler error: %s' % exc)

def _sb_air_poll(generation):
    global _sb_life_msg_seen_messages
    if generation != _sb_air_generation or _sb_air_mode is None:
        return
    try:
        getter = getattr(bs, 'get_chat_messages', None)
        current = [str(item) for item in getter() or []] if callable(getter) else []
        if current:
            overlap = _sb_life_msg_overlap(_sb_life_msg_seen_messages, current)
            for message in current[overlap:]:
                _sb_life_msg_handle_incoming(message)
            _sb_life_msg_seen_messages = current[-40:]
    except Exception as exc:
        _sb_air_log('poll error: %s' % exc)
    teck(0.1, lambda g=generation: _sb_air_poll(g))

def _sb_life_msg_overlap(previous, current):
    limit = min(len(previous), len(current))
    for count in range(limit, 0, -1):
        if previous[-count:] == current[:count]:
            return count
    return 0

def _sb_air_auto_tick(generation):
    if generation != _sb_air_generation or _sb_air_mode != 'code':
        return
    try:
        now = time.monotonic()
        if now - _sb_air_last_send >= _SB_AIR_MIN_GAP:
            due = [item for item in _sb_air_schedule if item['due'] <= now]
            if due:
                due.sort(key=lambda item: item['due'])
                item = due[0]
                _sb_air_send(item['text'])
                item['due'] += item['interval']
                while item['due'] <= now:
                    item['due'] += item['interval']
    except Exception:
        pass
    teck(0.1, lambda g=generation: _sb_air_auto_tick(g))

def _sb_air_apply_mode(mode):
    global _sb_air_mode, _sb_air_defense_enabled, _sb_life_msg_enabled
    global _sb_life_msg_seen_messages, _sb_air_generation, _sb_air_schedule
    was_on = _sb_life_msg_enabled
    _sb_air_generation += 1
    generation = _sb_air_generation
    _sb_air_mode = mode
    _sb_air_defense_enabled = mode is not None
    _sb_life_msg_enabled = mode is not None
    _sb_air_schedule = []
    if mode is None:
        return
    if not was_on:
        try:
            getter = getattr(bs, 'get_chat_messages', None)
            _sb_life_msg_seen_messages = [str(item) for item in getter() or []][-40:] if callable(getter) else []
        except Exception:
            _sb_life_msg_seen_messages = []
    ids = _sb_air_ids(force=True)
    _sb_air_log('mode=%s ids=%s roster_matches=%d' % (mode, sorted(ids), _sb_air_ids_cache[2]))
    if _sb_air_ids_cache[2] == 0:
        _sb_air_log_roster_shape()
    teck(0.1, lambda g=generation: _sb_air_poll(g))
    if mode == 'code':
        now = time.monotonic()
        _sb_air_schedule = [{'text': text, 'interval': interval, 'due': now + interval} for text, interval in _SB_AIR_AUTO_MESSAGES]
        teck(0.1, lambda g=generation: _sb_air_auto_tick(g))

def _sb_air_log_roster_shape():
    try:
        roster = bs.get_game_roster() or []
        _sb_air_log('account candidates=%s roster_size=%d' % (sorted(_sb_air_account_names()), len(roster)))
        for entry in roster[:6]:
            if isinstance(entry, dict):
                players = [(p.get('name'), p.get('name_full')) for p in entry.get('players') or [] if isinstance(p, dict)]
                _sb_air_log('entry keys=%s client_id=%s display=%r spec=%r players=%r' % (sorted(entry.keys()), entry.get('client_id'), entry.get('display_string'), str(entry.get('spec_string'))[:90], players))
    except Exception as exc:
        _sb_air_log('roster dump failed: %s' % exc)

def _sb_air_toggle_mode(mode):
    target = None if _sb_air_mode == mode else mode
    _sb_air_apply_mode(target)
    if target is None:
        _sb_notice('پدافند غیرفعال شد', (1.0, 0.35, 0.35))
        return
    _sb_notice('🚀پدافند عادی فعال شد✨️' if target == 'normal' else '🚀پدافند همراه با کد فعال شد✨️', (0.2, 1.0, 0.4))
    ids = sorted((i for i in _sb_air_ids() if len(i) > 0))
    if _sb_air_ids_cache[2] > 0:
        _sb_notice('🆔 ' + ' | '.join(ids[:4]), (0.6, 0.9, 1.0))
    else:
        _sb_notice('⚠️ هویت شما در لیست بازیکنان پیدا نشد؛ فقط با اسم اکانت جواب می\u200cدهد', (1.0, 0.7, 0.25))

class _SBAirDefensePanel:
    ON = (0.04, 0.48, 0.16)
    OFF = (0.58, 0.035, 0.08)

    def __init__(self, on_change=None):
        self._on_change = on_change
        self._buttons = {}
        w, h = (440, 262)
        self.root_widget = _sk_root(parent=gsw('overlay_stack'), size=(w, h), scale=0.9, stack_offset=(0, 0), color=(0.012, 0.035, 0.075), transition='in_scale')
        root = self.root_widget
        _sk_txt(parent=root, position=(w / 2, h - 34), size=(0, 0), text='Air defense 🚀', h_align='center', v_align='center', scale=0.95, color=(0.7, 0.95, 1.0))
        _bsl_img(root, 'white', (28, h - 58), (w - 56, 2), (0.3, 0.7, 1.0), 0.8)
        close = _sk_btn(parent=root, position=(w - 58, h - 52), size=(40, 36), button_type='square', label='✕', text_scale=0.8, color=(0.35, 0.07, 0.12), textcolor=(1, 1, 1), on_activate_call=bui.WeakCall(self.close))
        try:
            bui.containerwidget(edit=root, cancel_button=close)
        except Exception:
            pass
        for key, label, y in (('code', 'پدافند همراه با کد', 118), ('normal', 'پدافند عادی', 38)):
            _bsl_img(root, 'white', (38, y - 6), (364, 66), (0, 0, 0), 0.45)
            self._buttons[key] = _sk_btn(parent=root, position=(40, y), size=(360, 62), button_type='square', label=label, text_scale=0.85, color=self.ON if _sb_air_mode == key else self.OFF, textcolor=(1, 1, 1), autoselect=True, on_activate_call=bui.WeakCall(self._pick, key))
            _bsl_img(root, 'white', (42, y + 56), (356, 2), (1, 1, 1), 0.35)

    def _pick(self, key):
        _sb_air_toggle_mode(key)
        self._refresh()

    def _refresh(self):
        for key, button in self._buttons.items():
            try:
                _sk_btn(edit=button, color=self.ON if _sb_air_mode == key else self.OFF)
            except Exception:
                pass
        try:
            if self._on_change:
                self._on_change()
        except Exception:
            pass

    def close(self):
        try:
            bui.containerwidget(edit=self.root_widget, transition='out_scale')
        except Exception:
            pass

def _sb_electronic_server_supports_commands():
    try:
        info = bs.get_connection_to_host_info_2()
        name = str(getattr(info, 'name', '') or '')
        return info is not None and ('BSLIFE' in name or 'Test' in name)
    except Exception:
        return False

def _sb_electronic_send_pair_second(generation, client_id, command):
    if generation != _sb_electronic_target_generation or _sb_electronic_target_id is None:
        return
    if not _sb_electronic_server_supports_commands():
        return
    live = _sb_electronic_find_live_target()
    if live is None or int(live[1]) != int(client_id):
        return
    try:
        bs.chatmessage('%%%s %s' % (command, client_id))
        _sb_air_note_send()
    except Exception as exc:
        try:
            push('Electronic War error: %s' % str(exc)[:90], color=(1.0, 0.3, 0.3), transient=True)
        except Exception:
            pass

def _sb_electronic_run_step(generation, step=0):
    global _sb_electronic_last_step_time
    if generation != _sb_electronic_target_generation or _sb_electronic_target_id is None:
        return
    now = time.time()
    if _sb_electronic_last_step_time and now - _sb_electronic_last_step_time < _SB_ELECTRONIC_MIN_STEP_GAP:
        teck(_SB_ELECTRONIC_MIN_STEP_GAP - (now - _sb_electronic_last_step_time) + 0.05, lambda gen=generation, st=step: _sb_electronic_run_step(gen, st))
        return
    _sb_electronic_last_step_time = now
    if not _sb_electronic_server_supports_commands():
        try:
            push('برای اجرای فرمان\u200cها باید در سرور BSLife باشید', color=(1.0, 0.45, 0.25), transient=True)
        except Exception:
            pass
        _sb_electronic_stop(show_notice=False)
        return
    live = _sb_electronic_find_live_target()
    if live is None:
        _sb_electronic_stop(show_notice=True)
        return
    _person, client_id = live
    if _sb_special_rank(_person) in ('vip', 'owner', 'owner2'):
        _sb_electronic_stop(show_notice=False)
        _sb_special_block(_person)
        return
    commands = _SB_ELECTRONIC_COMMAND_GROUPS[step]
    try:
        bs.chatmessage('%%%s %s' % (commands[0], client_id))
        _sb_air_note_send()
        for offset, extra_command in enumerate(commands[1:], 1):
            teck(_SB_ELECTRONIC_PAIR_GAP * offset, lambda gen=generation, cid=client_id, cmd=extra_command: _sb_electronic_send_pair_second(gen, cid, cmd))
    except Exception as exc:
        try:
            push('Electronic War error: %s' % str(exc)[:90], color=(1.0, 0.3, 0.3), transient=True)
        except Exception:
            pass
    delay = _SB_ELECTRONIC_STEP_DELAYS[step]
    next_step = (step + 1) % len(_SB_ELECTRONIC_COMMAND_GROUPS)
    teck(delay, lambda gen=generation, nxt=next_step: _sb_electronic_run_step(gen, nxt))
_SB_SPECIAL_VIP = frozenset((x.casefold() for x in ('Singler', 'AradDemon', 'AradDEM0N', 'Themolana', 'Messmer', 'Oly0happny', 'Android63313503', 'PC1042311', 'Tohi', 'Jahangard', 'Alipv', 'Vexfall', 'PC1052252', 'PC1011111', 'FREEDOM', 'PC1045355', 'NaPoLeoN', 'Ravani7733', 'Ariel', 'Bdje', 'LLeon', 'Proved', 'Xyntrax', 'PC1010911', 'PC1010810', 'Emprym', 'yellowglow')))
_SB_SPECIAL_OWNER = frozenset((x.casefold() for x in ('Ostokhon',)))
_SB_SPECIAL_OWNER2 = frozenset((x.casefold() for x in ('PC81500',)))
_SB_SPECIAL_VIOLATORS = frozenset((x.casefold() for x in ('Hair', 'Create', 'Sibzamini', 'Otoya')))
_SB_SPECIAL_STYLES = {'vip': {'title': 'فرد ویژه', 'bright': (0.4, 1.0, 0.58), 'row': (0.02, 0.22, 0.08), 'badge': (0.05, 0.55, 0.18), 'badge_text': (1, 1, 1), 'dim': (0.3, 0.8, 0.45)}, 'owner': {'title': 'ادمین و سازنده', 'bright': (1.0, 0.84, 0.25), 'row': (0.3, 0.2, 0.02), 'badge': (0.85, 0.62, 0.05), 'badge_text': (0.12, 0.07, 0.0), 'dim': (0.85, 0.68, 0.25)}, 'owner2': {'title': 'ادمین', 'bright': (1.0, 0.84, 0.25), 'row': (0.3, 0.2, 0.02), 'badge': (0.85, 0.62, 0.05), 'badge_text': (0.12, 0.07, 0.0), 'dim': (0.85, 0.68, 0.25)}, 'violator': {'title': 'متخلف', 'bright': (1.0, 0.45, 0.45), 'row': (0.38, 0.03, 0.05), 'badge': (0.85, 0.06, 0.1), 'badge_text': (1, 1, 1), 'dim': (0.9, 0.42, 0.45)}}
_SB_SPECIAL_KEYS = ('account_display_string', 'account_display_name', 'account_name', 'device_name', 'device_display_string', 'device_display_name', 'v2_name', 'v2name', 'v2_alias', 'device_alias', 'device', 'device_id', 'deviceid', 'display_string', 'account_id_string')

def _sb_special_clean(text):
    out = []
    for ch in str(text if text is not None else ''):
        o = ord(ch)
        if 57344 <= o <= 63743 or o == 65279 or 8203 <= o <= 8207 or (8234 <= o <= 8238) or (8294 <= o <= 8297):
            continue
        out.append(ch)
    return ''.join(out).strip().casefold()

def _sb_special_candidates(person_or_ident):
    found = []

    def add(value):
        if value is None or isinstance(value, (dict, list, tuple)):
            return
        text = str(value)
        found.append(text)
        for inner in re.findall('[\\(\\[]([^)\\]]{2,40})[\\)\\]]', text):
            found.append(inner)
    if isinstance(person_or_ident, str):
        add(person_or_ident)
    elif isinstance(person_or_ident, dict):
        raw = person_or_ident.get('raw', person_or_ident)

        def walk(obj, depth=0):
            if depth > 6:
                return
            if isinstance(obj, dict):
                for key, value in obj.items():
                    if str(key).casefold() in _SB_SPECIAL_KEYS:
                        add(value)
                    elif str(key).casefold() == 'spec_string' and isinstance(value, str):
                        try:
                            import json as _sp_json
                            spec = _sp_json.loads(value)
                            if isinstance(spec, dict):
                                for spec_key in ('d', 'a'):
                                    add(spec.get(spec_key))
                        except Exception:
                            pass
                    if isinstance(value, (dict, list, tuple)):
                        walk(value, depth + 1)
            elif isinstance(obj, (list, tuple)):
                for value in obj:
                    if isinstance(value, (dict, list, tuple)):
                        walk(value, depth + 1)
        walk(raw)
        for key in _SB_SPECIAL_KEYS:
            add(person_or_ident.get(key))
        try:
            add(_sb_person_stable_id(person_or_ident))
        except Exception:
            pass
    cleaned = set()
    for text in found:
        key = _sb_special_clean(text)
        if key:
            cleaned.add(key)
    return cleaned

def _sb_special_rank(person_or_ident):
    try:
        keys = _sb_special_candidates(person_or_ident)
    except Exception:
        return None
    if not keys:
        return None
    if keys & _SB_SPECIAL_OWNER:
        return 'owner'
    if keys & _SB_SPECIAL_OWNER2:
        return 'owner2'
    if keys & _SB_SPECIAL_VIP:
        return 'vip'
    if keys & _SB_SPECIAL_VIOLATORS:
        return 'violator'
    return None

def _sb_special_style(rank):
    return _SB_SPECIAL_STYLES.get(rank)

def _sb_special_block(person_or_ident):
    rank = _sb_special_rank(person_or_ident)
    if rank == 'vip':
        _sb_notice('افراد ویژه را نمیتوانید هدف قرار دهید📛', (0.35, 1.0, 0.5))
        return True
    if rank in ('owner', 'owner2'):
        _sb_notice('☠️ادمین و سازنده را نمیتوانید هدف قرار دهید❤️', (1.0, 0.84, 0.25))
        return True
    return False

class _SBMissileShow:
    FLIGHT = 2.0

    def __init__(self):
        import random as _ms_random
        self._rand = _ms_random.Random()
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (1280, 720)
        self.sw, self.sh = (sw, sh)
        self.s = max(0.7, min(1.3, sh / 720.0))
        self._closed = False
        self._t0 = time.monotonic()
        self.root = gsw('overlay_stack')
        self._widgets = []
        self.missiles = []
        for index, (fx, delay) in enumerate(((0.42, 0.0), (0.58, 0.28))):
            self.missiles.append(self._build_missile(sw * fx, delay, index))
        try:
            _atm_play('swish')
            teck(0.28, lambda: _atm_play('swish'))
            teck(0.1, lambda: _atm_play('shieldUp'))
        except Exception:
            pass
        self._tick()

    def _img(self, tex, color, op=1.0):
        widget = _bsl_img(self.root, tex, (-300, -300), (8, 8), color, op)
        if widget is not None:
            self._widgets.append(widget)
        return widget

    def _build_missile(self, x0, delay, index):
        puffs = []
        for _ in range(14):
            puffs.append({'w': self._img('circle', (0.78, 0.78, 0.8), 0.0), 't': -9.0, 'x': 0.0, 'y': 0.0})
        glow = self._img('circle', (1.0, 0.55, 0.1), 0.0)
        flames = [self._img('circle', (1.0, 0.42, 0.05), 0.0), self._img('circle', (1.0, 0.8, 0.22), 0.0), self._img('circle', (1.0, 0.98, 0.85), 0.0)]
        parts = []

        def add(tex, dx, dy, w, h, color, op=1.0):
            parts.append((self._img(tex, color, op), dx, dy, w, h, tex))
        add('white', -6, -7, 12, 7, (0.16, 0.16, 0.19))
        add('white', -19, -2, 8, 30, (0.62, 0.08, 0.08))
        add('white', 11, -2, 8, 30, (0.62, 0.08, 0.08))
        add('white', -15, 24, 5, 10, (0.5, 0.06, 0.06))
        add('white', 10, 24, 5, 10, (0.5, 0.06, 0.06))
        add('white', -8, 0, 16, 88, (0.82, 0.84, 0.88))
        add('white', -8, 0, 4, 88, (0.5, 0.52, 0.58))
        add('white', 3, 0, 3, 88, (1.0, 1.0, 1.0), 0.55)
        add('white', -8, 52, 16, 9, (0.86, 0.1, 0.1))
        add('white', -8, 28, 16, 4, (0.25, 0.26, 0.32))
        add('circle', -8, 70, 16, 46, (0.88, 0.14, 0.1))
        add('circle', -4, 92, 5, 14, (1.0, 0.85, 0.8), 0.55)
        return {'x0': x0, 'delay': delay, 'parts': parts, 'flames': flames, 'glow': glow, 'puffs': puffs, 'next_puff': 0.0, 'seed': index * 1.7, 'done': False}

    def _place(self, widget, x, y, w, h):
        _bsl_edit(widget, position=(x, y), size=(w, h))

    def _tick(self):
        if self._closed:
            return
        now = time.monotonic() - self._t0
        s = self.s
        all_done = True
        for m in self.missiles:
            t = now - m['delay']
            if t < 0:
                all_done = False
                continue
            frac = min(1.0, t / self.FLIGHT)
            flying = frac < 1.0
            travel = self.sh + 360 * s
            y = -140 * s + travel * frac ** 1.65
            x = m['x0'] + 7 * s * math.sin(t * 8 + m['seed']) * frac
            for widget, dx, dy, w, h, _tex in m['parts']:
                self._place(widget, x + dx * s, y + dy * s, w * s, h * s)
            flick = 0.85 + 0.3 * self._rand.random()
            for k, (widget, w, h, op) in enumerate(zip(m['flames'], (19, 12, 6), (62, 44, 26), (0.8, 0.9, 1.0))):
                self._place(widget, x - w / 2 * s, y - (4 + h * flick) * s, w * s, h * flick * s)
                _bsl_edit(widget, opacity=op if flying else 0.0)
            self._place(m['glow'], x - 30 * s, y - 62 * s, 60 * s, 78 * s)
            _bsl_edit(m['glow'], opacity=0.3 + 0.1 * flick if flying else 0.0)
            if flying and t >= m['next_puff']:
                m['next_puff'] = t + 0.05
                puff = min(m['puffs'], key=lambda p: p['t'])
                puff.update(t=t, x=x + self._rand.uniform(-3, 3) * s, y=y - 10 * s)
            for puff in m['puffs']:
                age = t - puff['t']
                if 0 <= age < 1.3:
                    size = (10 + 34 * age) * s
                    shade = 0.82 - 0.35 * min(1.0, age / 1.3)
                    _bsl_edit(puff['w'], position=(puff['x'] - size / 2, puff['y'] - size / 2 - 30 * age * s), size=(size, size), color=(shade, shade, shade + 0.02), opacity=0.55 * (1.0 - age / 1.3))
                else:
                    _bsl_edit(puff['w'], opacity=0.0)
            if flying or any((0 <= t - p['t'] < 1.3 for p in m['puffs'])):
                all_done = False
            if not flying:
                for widget, *_rest in m['parts']:
                    _bsl_edit(widget, opacity=0.0)
        if all_done:
            self._finish()
            return
        try:
            teck(0.04, self._tick)
        except Exception:
            self._finish()

    def _finish(self):
        self._closed = True
        for widget in self._widgets:
            try:
                widget.delete()
            except Exception:
                pass
        self._widgets = []

def _sb_launch_missiles():
    try:
        _SBMissileShow()
    except Exception:
        pass

class _SmartTargetWindow(_SBPanel):
    _SK_SKIN = False
    BG = (0.004, 0.02, 0.018)
    TRACE = (0.07, 0.34, 0.24)
    AMBER = (1.0, 0.72, 0.12)

    def __init__(self):
        super().__init__('Electronic War System 🛰', accent=(1.0, 1.0, 1.0), width=900, height=680)
        import random as _ew_random
        W, H = (self._width, self._height)
        try:
            bui.containerwidget(edit=self.root_widget, background=False)
        except Exception:
            pass
        self._rand = _ew_random.Random(21)
        self._started = time.monotonic()
        self._roster_content = None
        self._roster_scroll = None
        self._last_roster_signature = None
        self._pulses = []
        self._leds = []
        self._nets = []
        self._cost = 0.0
        self._delay = 0.06
        self._scan = None
        self._edge_lines = []
        self._draw_board(W, H)
        self._draw_header(W, H)
        self._air_button = bw(parent=self.root_widget, position=(18, H - 142), size=(190, 38), button_type='square', label='Air defense', text_scale=0.65, color=(0.04, 0.48, 0.16) if _sb_air_defense_enabled else (0.58, 0.035, 0.08), textcolor=(1, 1, 1), on_activate_call=self._toggle_air_defense)
        bw(parent=self.root_widget, position=(W - 180, H - 142), size=(160, 38), button_type='square', label='↻ REFRESH', text_scale=0.62, color=(0.05, 0.27, 0.18), textcolor=(1, 1, 1), on_activate_call=self.refresh_roster)
        self._status = bui.textwidget(parent=self.root_widget, position=(220, H - 142), size=(W - 420, 38), text='ONLINE PLAYER LIST', h_align='center', v_align='center', scale=0.62, color=(0.55, 1.0, 0.7), maxwidth=W - 430)
        self._image('white', (14, 50), (W - 28, H - 214), (0.003, 0.016, 0.014), 0.7)
        for px, py, pw, ph in ((14, 50, W - 28, 2), (14, H - 166, W - 28, 2), (14, 50, 2, H - 214), (W - 16, 50, 2, H - 214)):
            self._edge_lines.append(self._image('white', (px, py), (pw, ph), self.AMBER, 0.55))
        self._roster_scroll = bui.scrollwidget(parent=self.root_widget, position=(18, 54), size=(W - 36, H - 220), highlight=False, capture_arrows=True)
        close = bw(parent=self.root_widget, position=(W - 58, H - 66), size=(38, 38), button_type='square', label='✕', text_scale=0.9, color=(0.35, 0.07, 0.12), textcolor=(1, 1, 1), on_activate_call=bui.WeakCall(self.close))
        try:
            bui.containerwidget(edit=self.root_widget, cancel_button=close)
        except Exception:
            pass
        self.refresh_roster()
        self._roster_tick()
        self._anim_tick()

    def _image(self, tex, pos, size, color=(1, 1, 1), opacity=1.0):
        return _bsl_img(self.root_widget, tex, pos, size, color, opacity)

    def _make_net(self, x, y, W, H):
        pts = [(x, y)]
        horizontal = self._rand.random() < 0.5
        for _ in range(self._rand.randint(3, 6)):
            length = self._rand.choice((36, 48, 60, 84, 120, 156))
            sign = self._rand.choice((-1, 1))
            nx, ny = (x, y)
            if horizontal:
                nx = x + sign * length
                if not 16 < nx < W - 16:
                    nx = x - sign * length
            else:
                ny = y + sign * length
                if not 16 < ny < H - 16:
                    ny = y - sign * length
            if not (16 < nx < W - 16 and 16 < ny < H - 16):
                break
            x, y = (nx, ny)
            pts.append((x, y))
            horizontal = not horizontal
        return pts

    def _draw_board(self, W, H):
        self._image('white', (0, 0), (W, H), self.BG, 1.0)
        bands = 12
        for i in range(bands):
            h = (H - 16) / float(bands)
            self._image('white', (8, H - 8 - (i + 1) * h), (W - 16, h + 1), (0.02, 0.07, 0.055), 0.3 * (1 - i / float(bands)))
        for k in range(30):
            x = 16 + k * 197 % (W - 32)
            y = 16 + k * 131 % (H - 32)
            x, y = (int(x / 12) * 12, int(y / 12) * 12)
            net = self._make_net(x, y, W, H)
            if len(net) < 3:
                continue
            self._nets.append(net)
            for (x0, y0), (x1, y1) in zip(net, net[1:]):
                if x0 == x1:
                    self._image('white', (x0 - 1, min(y0, y1)), (2, abs(y1 - y0)), self.TRACE, 0.6)
                    self._image('white', (x0 + 1, min(y0, y1)), (1, abs(y1 - y0)), (0.2, 0.6, 0.42), 0.18)
                else:
                    self._image('white', (min(x0, x1), y0 - 1), (abs(x1 - x0), 2), self.TRACE, 0.6)
                    self._image('white', (min(x0, x1), y0 + 1), (abs(x1 - x0), 1), (0.2, 0.6, 0.42), 0.18)
            for px, py in net[1:-1]:
                self._image('circle', (px - 2.5, py - 2.5), (5, 5), (0.15, 0.55, 0.38), 0.65)
            ex, ey = net[-1]
            self._image('circle', (ex - 5, ey - 5), (10, 10), (0.55, 0.42, 0.1), 0.55)
            self._image('circle', (ex - 2, ey - 2), (4, 4), self.BG, 1.0)
        chips = ((W - 340, H - 90, 104, 40, 'EWS-01'), (W - 220, H - 90, 104, 40, 'RF-CORE'), (40, 8, 120, 34, 'SIG-9'), (W / 2 - 60, 8, 120, 34, 'T-LOCK'), (W - 170, 8, 120, 34, 'ARM-7'))
        for cx, cy, cw, ch, label in chips:
            for i in range(6):
                px = cx + 10 + i * (cw - 20) / 5.0
                self._image('white', (px - 2, cy - 5), (4, 6), (0.62, 0.62, 0.55), 0.95)
                self._image('white', (px - 2, cy + ch - 1), (4, 6), (0.62, 0.62, 0.55), 0.95)
            self._image('white', (cx - 1, cy - 1), (cw + 2, ch + 2), (0.55, 0.42, 0.1), 0.9)
            self._image('white', (cx, cy), (cw, ch), (0.05, 0.07, 0.065), 1.0)
            self._image('white', (cx, cy + ch - 3), (cw, 3), (1, 1, 1), 0.12)
            bui.textwidget(parent=self.root_widget, position=(cx + 6, cy), size=(cw - 22, ch), text=label, h_align='left', v_align='center', scale=0.5, color=(1.0, 0.76, 0.2))
            self._leds.append((self._image('circle', (cx + cw - 12, cy + ch - 12), (7, 7), (0.2, 1.0, 0.4), 1.0), len(self._leds) * 0.8))
        import math as _m
        for index, net in enumerate(self._nets[:16]):
            lengths = [abs(b[0] - a[0]) + abs(b[1] - a[1]) for a, b in zip(net, net[1:])]
            total = sum(lengths) or 1.0
            glow = self._image('circle', (-50, -50), (14, 14), (0.3, 1.0, 0.6) if index % 3 else (1.0, 0.75, 0.2), 0.0)
            core = self._image('circle', (-50, -50), (5, 5), (1, 1, 1), 0.0)
            self._pulses.append({'net': net, 'lengths': lengths, 'total': total, 'glow': glow, 'core': core, 'speed': 70 + index * 23 % 110, 'phase': index * 37.0})
        self._scan = self._image('white', (8, 0), (W - 16, 6), (0.3, 1.0, 0.6), 0.05)

    def _draw_header(self, W, H):
        self._image('white', (0, H - 100), (W, 100), (0.005, 0.03, 0.025), 0.82)
        self._image('white', (16, H - 102), (W - 32, 2), self.AMBER, 0.9)
        bui.textwidget(parent=self.root_widget, position=(25, H - 66), size=(W - 400, 38), text='ELECTRONIC WAR SYSTEM 🛰', h_align='left', v_align='center', scale=1.0, color=(0.12, 0.35, 0.2))
        self._title = bui.textwidget(parent=self.root_widget, position=(24, H - 65), size=(W - 400, 38), text='ELECTRONIC WAR SYSTEM 🛰', h_align='left', v_align='center', scale=1.0, color=(1.0, 0.8, 0.25), shadow=1.0, flatness=0.2)
        bui.textwidget(parent=self.root_widget, position=(26, H - 90), size=(W - 400, 18), text='COMBAT NETWORK  //  TARGET ACQUISITION  •  API 9', h_align='left', v_align='center', scale=0.5, color=(0.35, 0.85, 0.55))

    def _anim_tick(self):
        if self._closed:
            return
        try:
            if not _widget_exists(self.root_widget):
                self._closed = True
                return
        except Exception:
            pass
        began = time.perf_counter()
        t = time.monotonic() - self._started
        engaged = _sb_electronic_target_id is not None
        for p in self._pulses:
            dist = (p['phase'] + t * p['speed']) % p['total']
            x = y = None
            for (a, b), seg in zip(zip(p['net'], p['net'][1:]), p['lengths']):
                if dist <= seg or seg == 0:
                    f = dist / seg if seg else 0.0
                    x = a[0] + (b[0] - a[0]) * f
                    y = a[1] + (b[1] - a[1]) * f
                    break
                dist -= seg
            if x is None:
                x, y = p['net'][-1]
            _bsl_edit(p['glow'], position=(x - 7, y - 7), opacity=0.55)
            _bsl_edit(p['core'], position=(x - 2.5, y - 2.5), opacity=0.95)
        for led, phase in self._leds:
            on = 0.5 + 0.5 * math.sin(t * 3.0 + phase)
            _bsl_edit(led, color=(1.0, 0.2, 0.15) if engaged else (0.2, 1.0, 0.4), opacity=0.35 + 0.65 * on)
        edge = (1.0, 0.18, 0.15) if engaged and int(t * 3) % 2 == 0 else self.AMBER
        for line in self._edge_lines:
            _bsl_edit(line, color=edge)
        _bsl_edit(self._scan, position=(8, (self._height - 10) * (1.0 - t % 4.0 / 4.0)), opacity=0.05)
        try:
            glow = 0.82 + 0.18 * math.sin(t * 2.2)
            bui.textwidget(edit=self._title, color=(1.0 * glow, 0.8 * glow, 0.25 * glow))
        except Exception:
            pass
        cost = time.perf_counter() - began
        self._cost = self._cost * 0.8 + cost * 0.2
        self._delay = min(0.12, self._delay * 1.1) if self._cost > 0.03 else max(0.05, self._delay * 0.95)
        try:
            teck(self._delay, bui.WeakCall(self._anim_tick))
        except Exception:
            pass

    def _toggle_air_defense(self):
        global _sb_air_panel
        try:
            if _sb_air_panel is not None:
                _sb_air_panel.close()
        except Exception:
            pass
        _sb_air_panel = _SBAirDefensePanel(on_change=self._refresh_air_button)
        _sb_launch_missiles()

    def _refresh_air_button(self):
        try:
            bw(edit=self._air_button, color=(0.04, 0.48, 0.16) if _sb_air_defense_enabled else (0.58, 0.035, 0.08))
        except Exception:
            pass

    def _roster_tick(self):
        try:
            if getattr(self, '_closed', False) or not _widget_exists(self.root_widget):
                return
            roster = _sb_roster()
            signature = tuple(((_sb_electronic_identity(p), p.get('client_id'), p.get('name')) for p in roster))
            if signature != self._last_roster_signature:
                self.refresh_roster()
            teck(1.5, bui.WeakCall(self._roster_tick))
        except Exception:
            try:
                teck(1.5, bui.WeakCall(self._roster_tick))
            except Exception:
                pass

    def refresh_roster(self):
        try:
            old = self._roster_content
            if old is not None:
                old.delete()
        except Exception:
            pass
        roster = _sb_roster()
        self._last_roster_signature = tuple(((_sb_electronic_identity(p), p.get('client_id'), p.get('name')) for p in roster))
        W, H = (self._width, self._height)
        h = max(H - 220, len(roster) * 58 + 12)
        self._roster_content = bui.containerwidget(parent=self._roster_scroll, size=(W - 36, h), background=False)
        content = self._roster_content
        try:
            bui.textwidget(edit=self._status, text='TARGET LOCKED  •  %s' % str(_sb_electronic_target_id)[:30] if _sb_electronic_target_id else 'ONLINE PLAYER LIST  •  %02d' % len(roster), color=(1.0, 0.45, 0.4) if _sb_electronic_target_id else (0.55, 1.0, 0.7))
        except Exception:
            pass
        if not roster:
            bui.textwidget(parent=content, position=(15, h - 60), size=(W - 66, 42), text='NO PLAYERS FOUND  •  Join a server and refresh', h_align='center', v_align='center', scale=0.68, color=(0.75, 0.95, 0.85))
            return
        for idx, person in enumerate(roster):
            ident = _sb_electronic_identity(person)
            device = _sb_person_stable_id(person)
            account = str(device or person.get('account_id') or 'ACCOUNT ID N/A')
            client_id = str(person.get('client_id', -1))
            name = str(person.get('name', 'Player'))[:30]
            selected = bool(ident and str(ident).casefold() == str(_sb_electronic_target_id or '').casefold())
            rank = _sb_special_rank(person)
            style = _sb_special_style(rank)
            y = h - 54 - idx * 58
            if selected:
                row_color = (0.3, 0.03, 0.05)
            elif style:
                row_color = style['row']
            else:
                row_color = (0.02, 0.11, 0.09) if idx % 2 == 0 else (0.014, 0.075, 0.065)
            bw(parent=content, position=(5, y), size=(W - 48, 50), button_type='square', label='', color=row_color, enable_sound=False)
            pin = (1.0, 0.45, 0.4) if selected else style['dim'] if style else (0.62, 0.62, 0.52)
            for k in range(4):
                _bsl_img(content, 'white', (0, y + 7 + k * 10), (6, 4), pin, 0.9)
                _bsl_img(content, 'white', (W - 48 + 4, y + 7 + k * 10), (6, 4), pin, 0.9)
            _bsl_img(content, 'circle', (14, y + 40), (6, 6), (1.0, 0.25, 0.2) if selected else style['bright'] if style else (0.2, 0.85, 0.4), 0.9)
            name_color = (1.0, 0.45, 0.48) if selected else style['bright'] if style else (0.9, 0.98, 0.93)
            bui.textwidget(parent=content, position=(26, y + 25), size=(W - 330, 18), text='%02d  •  %s' % (idx + 1, name), h_align='left', v_align='center', scale=0.62, color=name_color, maxwidth=W - 330)
            bui.textwidget(parent=content, position=(26, y + 5), size=(W - 330, 16), text='CLIENT %s  •  DEVICE/ACCOUNT %s' % (client_id, account[:36]), h_align='left', v_align='center', scale=0.46, color=(1.0, 0.55, 0.58) if selected else style['dim'] if style else (0.45, 0.85, 0.65), maxwidth=W - 330)
            if style:
                bx = W - 48 - 125 - 118
                _bsl_img(content, 'white', (bx, y + 12), (108, 26), style['badge'], 0.95)
                _bsl_img(content, 'white', (bx, y + 34), (108, 2), (1, 1, 1), 0.35)
                bui.textwidget(parent=content, position=(bx, y + 12), size=(108, 26), text=style['title'], h_align='center', v_align='center', scale=0.6, color=style['badge_text'], maxwidth=100)
            bw(parent=content, position=(W - 155, y + 8), size=(125, 34), button_type='square', label='TURN OFF' if selected else 'Electronic War', text_scale=0.52, color=(0.55, 0.035, 0.08) if selected else (0.04, 0.32, 0.22), textcolor=(1, 1, 1), on_activate_call=lambda p=dict(person): self._select_player(p))

    def _select_player(self, person):
        global _sb_electronic_target_id, _sb_electronic_target_generation
        ident = _sb_electronic_identity(person)
        if not ident:
            push('شناسهٔ پایدار این بازیکن در دسترس نیست', color=(1, 0.4, 0.3), transient=True)
            return
        if _sb_special_block(person):
            return
        if str(_sb_electronic_target_id or '').casefold() == str(ident).casefold():
            _sb_electronic_stop(show_notice=True)
        elif _sb_electronic_target_id is None:
            _sb_electronic_target_id = str(ident)
            _sb_electronic_target_generation += 1
            generation = _sb_electronic_target_generation
            _sb_notice('💻سامانه جنگ الکترونیک فعال شد فرمانده🪖', (0.1, 0.85, 1.0))
            device = _sb_person_stable_id(person) or person.get('account_id') or ident
            try:
                bs.chatmessage('🛰Electronic War Starts on (%s)' % str(device))
            except Exception:
                pass
            _sb_electronic_run_step(generation, 0)
        else:
            push('ابتدا سامانهٔ بازیکن فعلی را خاموش کنید', color=(1, 0.4, 0.3), transient=True)
        self.refresh_roster()

def _sb_select_target(person):
    global _sb_selected_target
    _sb_selected_target = dict(person)
    try:
        push('Target selected: %s' % person.get('name', 'Player'), color=(0.2, 1, 0.8))
    except Exception:
        pass
_live_ping_window = None

def _sb_current_ping_value():
    try:
        value = int(current_ping)
        if 0 < value < 999:
            return value
    except Exception:
        pass
    return None

def _sb_request_local_ping():
    try:
        _party_send('/ping')
        push('Asked server for local ping (if supported)', color=(0.25, 0.9, 1.0))
    except Exception:
        pass

def _sb_send_live_ping_to_chat():
    value = _sb_current_ping_value()
    if value is None:
        push('پینگ زنده فعلاً در دسترس نیست', color=(1.0, 0.55, 0.2), transient=True)
        return
    _party_send('🟢Live Ping : %dms' % value)
    try:
        push('پینگ زنده در چت فرستاده شد', color=(0.2, 1.0, 0.45), transient=True)
    except Exception:
        pass

def _sb_send_max_ping_to_chat():
    vals = [v for _, v in _sb_ping_history]
    if not vals:
        push('هنوز پینگ معتبری برای MAX ثبت نشده', color=(1.0, 0.55, 0.2), transient=True)
        return
    value = max(vals)
    _party_send('🔴My Max Ping Recently : %dms !!' % value)
    try:
        push('بالاترین پینگ ثبت شده به چت فرستاده شد', color=(1.0, 0.25, 0.25), transient=True)
    except Exception:
        pass

def _open_live_ping():
    global _live_ping_window
    try:
        if _live_ping_window is not None:
            _live_ping_window.close()
        _live_ping_window = _LivePingWindow()
    except Exception as exc:
        try:
            push('Live Ping error: %s' % exc, color=(1, 0.3, 0.3))
        except Exception:
            pass

class _LivePingWindow(_SBPanel):

    def __init__(self):
        super().__init__('⌁ LIVE PING MONITOR', accent=(0.25, 0.95, 1.0), height=620)
        self._readout = _sk_txt(parent=self.root_widget, position=(28, self._height - 180), size=(self._width - 56, 78), text='Measuring connection…', h_align='center', v_align='center', scale=1.1, color=(0.25, 1.0, 0.75))
        self._stats = _sk_txt(parent=self.root_widget, position=(28, self._height - 225), size=(self._width - 56, 32), text='MIN —   AVG —   MAX —', h_align='center', v_align='center', scale=0.8, color=(0.45, 0.8, 1.0))
        self._history_widget = _sk_txt(parent=self.root_widget, position=(28, self._height - 275), size=(self._width - 56, 32), text='Last 60 valid samples', h_align='center', v_align='center', scale=0.65, color=(0.6, 0.75, 0.85))
        gap = 10
        half = (self._width - 48 - gap) // 2
        _sk_btn(parent=self.root_widget, position=(24, 20), size=(half, 42), button_type='square', label='🟢Send Live Ping on Chat', text_scale=0.57, color=(0.02, 0.38, 0.18), textcolor=(1, 1, 1), on_activate_call=_sb_send_live_ping_to_chat)
        _sk_btn(parent=self.root_widget, position=(24 + half + gap, 20), size=(half, 42), button_type='square', label='🔴Send Max Ping on Chat', text_scale=0.57, color=(0.48, 0.035, 0.08), textcolor=(1, 1, 1), on_activate_call=_sb_send_max_ping_to_chat)
        self._tick()

    def _tick(self):
        if self._closed:
            return
        value = _sb_current_ping_value()
        if value is not None:
            _sb_ping_history.append((time.monotonic(), value))
            del _sb_ping_history[:-60]
            text = 'LOCAL PING\n%d ms' % value
            color = (0.2, 1.0, 0.45) if value < 60 else (1.0, 0.72, 0.12) if value < 130 else (1.0, 0.25, 0.3)
        elif isinstance(_sb_server_local_ping, int) and 0 <= _sb_server_local_ping < 10000:
            text = 'LAST SERVER PING\n%d ms  •  press /ping to refresh' % _sb_server_local_ping
            color = (0.25, 0.85, 1.0)
        else:
            text = 'LOCAL PING\nNO RESPONSE / UNAVAILABLE'
            color = (1.0, 0.65, 0.18)
        try:
            bui.textwidget(edit=self._readout, text=text, color=color)
            vals = [v for _, v in _sb_ping_history]
            if vals:
                avg = sum(vals) / float(len(vals))
                bui.textwidget(edit=self._stats, text='MIN %d ms    AVG %.1f ms    MAX %d ms' % (min(vals), avg, max(vals)))
                bars = '▁▂▃▄▅▆▇█'
                graph = ' '.join((bars[min(7, int(v / max(1, max(vals)) * 7))] for v in vals[-24:]))
                bui.textwidget(edit=self._history_widget, text='HISTORY  ' + graph)
            else:
                bui.textwidget(edit=self._stats, text='MIN —    AVG —    MAX —')
                bui.textwidget(edit=self._history_widget, text='No valid ping samples yet')
        except Exception:
            pass
        try:
            if not getattr(self, '_remote_label', None):
                self._remote_label = _sk_txt(parent=self.root_widget, position=(25, 85), size=(self._width - 50, 110), text='OTHER PLAYERS\nUse Smart Target → PING CHECK. Remote latency requires server support.', h_align='left', v_align='center', scale=0.68, color=(0.55, 0.85, 0.95))
            remote = []
            for person in _sb_roster()[:5]:
                p = _sb_direct_player_ping(person['client_id'])
                if p is None:
                    p = _sb_ping_cache.get(person['client_id'])
                remote.append('%s: %s' % (person['name'], '%d ms' % p if p is not None else '—'))
            bui.textwidget(edit=self._remote_label, text='OTHER PLAYERS\n' + ('  •  '.join(remote) if remote else 'No roster data'))
        except Exception:
            pass
        teck(1.0, self._tick)

def _sb_load_autochat():
    global _sb_autochat_enabled, _sb_autochat_rules
    raw = _sb_config_get(_SB_CONFIG_AUTOCHAT, {})
    if not isinstance(raw, dict):
        raw = {}
    _sb_autochat_enabled = bool(raw.get('enabled', False))
    rules = raw.get('rules', [])
    cleaned = []
    for idx in range(5):
        item = rules[idx] if isinstance(rules, list) and idx < len(rules) and isinstance(rules[idx], dict) else {}
        cleaned.append({'trigger': str(item.get('trigger', ''))[:120], 'reply': str(item.get('reply', ''))[:160], 'enabled': bool(item.get('enabled', False)), 'mode': 'contains' if item.get('mode') == 'contains' else 'exact', 'delay': max(0.0, min(60.0, float(item.get('delay', 0.0) or 0.0)))})
    _sb_autochat_rules = cleaned

def _sb_save_autochat():
    _sb_config_set(_SB_CONFIG_AUTOCHAT, {'enabled': _sb_autochat_enabled, 'rules': _sb_autochat_rules})
_sb_load_autochat()

def _sb_expand_autochat_reply(reply, sender=''):
    from datetime import datetime
    import random
    now = datetime.now()
    try:
        account = babase.app.plus.get_v1_account_display_string() or 'Player'
    except Exception:
        account = 'Player'
    try:
        info = bs.get_connection_to_host_info_2() or {}
        server_ip = str(info.get('address', info.get('host', '')))
        server_port = str(info.get('port', ''))
        server = server_ip + (':' + server_port if server_port else '') if server_ip else 'Unknown'
    except Exception:
        server = 'Unknown'
    text = str(reply)
    replacements = {'%t': now.strftime('%H:%M:%S'), '%d': now.strftime('%Y-%m-%d'), '%s': sender or 'Unknown', '%m': account, '%ip': server, '%j': random.choice(['پدر: درس خوندی؟ گفتم: دارم تلاش می\u200cکنم!', 'کار امروز را به فردا ننداز!', 'خنده بر هر درد بی\u200cدرمان دواست.']), '%z': random.choice(['وقت طلاست.', 'با یک گل بهار نمی\u200cشود.', 'پایان شب سیه سپید است.'])}
    for token, value in replacements.items():
        text = text.replace(token, value)
    return text[:160].strip()

def _sb_auto_chat_handle_incoming(msg):
    if not _sb_autochat_enabled:
        return
    try:
        raw = str(msg).strip()
        if not raw:
            return
        sender, body = ('', raw)
        for pattern in ('^\\[([^\\]]{1,64})\\]\\s*(.*)$', '^<([^>]{1,64})>\\s*(.*)$', '^([^:\\n]{1,64}):\\s*(.*)$', '^([^\\n]{1,48})\\s+>\\s*(.*)$'):
            match = re.match(pattern, raw)
            if match:
                sender, body = (match.group(1).strip(), match.group(2).strip())
                break
        if not body:
            return
        now = time.monotonic()
        normalized_body = body.casefold()
        normalized_sender = sender.casefold() or '<unknown-sender>'
        event_key = (normalized_sender, normalized_body)
        previous = _sb_last_incoming.get(event_key, 0.0)
        if now - previous < 1.25:
            return
        _sb_last_incoming[event_key] = now
        for old, stamp in list(_sb_last_incoming.items()):
            if now - stamp > 12.0:
                _sb_last_incoming.pop(old, None)
        if now - _sb_autochat_recent_outgoing.get(normalized_body, 0.0) < 3.0:
            return
        for idx, rule in enumerate(_sb_autochat_rules):
            trigger = str(rule.get('trigger', '')).strip()
            reply = str(rule.get('reply', '')).strip()
            if not rule.get('enabled') or not trigger or (not reply):
                continue
            trigger_norm = trigger.casefold()
            matched = trigger_norm in normalized_body if rule.get('mode') == 'contains' else normalized_body == trigger_norm
            if not matched:
                continue
            rule_key = (idx, normalized_sender, normalized_body)
            if now - _sb_autochat_last_rule.get(rule_key, 0.0) < 2.0:
                return
            _sb_autochat_last_rule[rule_key] = now
            response = _sb_expand_autochat_reply(reply, sender)
            if not response:
                return
            _sb_autochat_recent_outgoing[response.casefold()] = time.monotonic()
            delay = max(0.0, min(60.0, float(rule.get('delay', 0.0) or 0.0)))
            teck(delay, lambda response=response: _party_send(response))
            break
    except Exception as exc:
        try:
            print('StudioBon Auto Chat error:', repr(exc))
        except Exception:
            pass
_auto_chat_window = None

def _open_auto_chat():
    global _auto_chat_window
    try:
        if _auto_chat_window is not None:
            _auto_chat_window.close()
        _auto_chat_window = _AutoChatWindow()
    except Exception as exc:
        try:
            push('Auto Chat error: %s' % exc, color=(1, 0.3, 0.3))
        except Exception:
            pass

class _AutoChatWindow(_SBPanel):

    def __init__(self):
        super().__init__('⌘ AUTO CHAT', accent=(0.72, 0.32, 1.0), height=700)
        try:
            bui.containerwidget(edit=self.root_widget, color=(0.2, 0.015, 0.36))
        except Exception:
            pass
        self._enable_button = _sk_btn(parent=self.root_widget, position=(22, self._height - 128), size=(170, 38), button_type='square', label='AUTO CHAT: ' + ('ON' if _sb_autochat_enabled else 'OFF'), text_scale=0.7, color=(0.05, 0.35, 0.22) if _sb_autochat_enabled else (0.3, 0.08, 0.15), textcolor=(1, 1, 1), on_activate_call=self._toggle_master)
        _sk_btn(parent=self.root_widget, position=(self._width - 205, self._height - 128), size=(180, 38), button_type='square', label='SAVE RESPONSES', text_scale=0.68, color=(0.34, 0.12, 0.55), textcolor=(1, 1, 1), on_activate_call=self._save)
        margin, viewport_y = (18, 46)
        viewport_h = max(220, self._height - 225)
        sw = self._width - 2 * margin
        scroll = bui.scrollwidget(parent=self.root_widget, position=(margin, viewport_y), size=(sw, viewport_h), highlight=False, capture_arrows=True)
        ch = max(viewport_h, 5 * 144 + 20)
        content = bui.containerwidget(parent=scroll, size=(sw, ch), background=False)
        self._rule_widgets = []
        for idx, rule in enumerate(_sb_autochat_rules):
            y = ch - 138 - idx * 144
            _sk_txt(parent=content, position=(8, y + 105), size=(sw - 16, 20), text='RESPONSE %02d' % (idx + 1), h_align='left', v_align='center', scale=0.65, color=(0.82, 0.55, 1.0))
            trigger = _sk_txt(parent=content, position=(92, y + 75), size=(sw - 104, 27), text=rule['trigger'], editable=True, max_chars=120, color=(1, 1, 1), h_align='left', v_align='center', scale=0.7)
            reply = _sk_txt(parent=content, position=(92, y + 42), size=(sw - 104, 27), text=rule['reply'], editable=True, max_chars=160, color=(1, 1, 1), h_align='left', v_align='center', scale=0.7)
            _sk_txt(parent=content, position=(8, y + 72), size=(76, 27), text='TRIGGER', h_align='center', v_align='center', scale=0.52, color=(0.95, 0.8, 1.0))
            _sk_txt(parent=content, position=(8, y + 39), size=(76, 27), text='REPLY', h_align='center', v_align='center', scale=0.58, color=(0.95, 0.8, 1.0))
            enabled_btn = _sk_btn(parent=content, position=(8, y + 4), size=(68, 29), button_type='square', label='ON' if rule['enabled'] else 'OFF', text_scale=0.58, color=(0.04, 0.35, 0.2) if rule['enabled'] else (0.3, 0.08, 0.13), textcolor=(1, 1, 1), on_activate_call=lambda i=idx: self._toggle_rule(i))
            mode_btn = _sk_btn(parent=content, position=(82, y + 4), size=(82, 29), button_type='square', label='PART' if rule['mode'] == 'contains' else 'EXACT', text_scale=0.52, color=(0.3, 0.16, 0.48), textcolor=(1, 1, 1), on_activate_call=lambda i=idx: self._toggle_mode(i))
            delay = _sk_txt(parent=content, position=(sw - 115, y + 5), size=(42, 27), text=str(rule.get('delay', 0.0)), editable=True, max_chars=5, color=(1, 1, 1), h_align='center', v_align='center', scale=0.62)
            _sk_txt(parent=content, position=(sw - 70, y + 5), size=(62, 27), text='SEC delay', h_align='left', v_align='center', scale=0.48, color=(0.9, 0.78, 1.0))
            self._rule_widgets.append({'trigger': trigger, 'reply': reply, 'delay': delay, 'mode': mode_btn, 'enabled': enabled_btn})
        _sk_txt(parent=self.root_widget, position=(22, 12), size=(self._width - 44, 28), text='Use %s sender, %m you, %t time, %d date, %ip server | Save after edits', h_align='left', v_align='center', scale=0.55, color=(0.75, 0.62, 1.0))

    def _toggle_master(self):
        global _sb_autochat_enabled
        _sb_autochat_enabled = not _sb_autochat_enabled
        self._save()
        try:
            bui.buttonwidget(edit=self._enable_button, label='AUTO CHAT: ' + ('ON' if _sb_autochat_enabled else 'OFF'), color=(0.05, 0.35, 0.22) if _sb_autochat_enabled else (0.3, 0.08, 0.15))
        except Exception:
            pass
        try:
            push('Auto Chat روشن شد' if _sb_autochat_enabled else 'Auto Chat خاموش شد', color=(0.78, 0.4, 1.0), transient=True)
        except Exception:
            pass

    def _toggle_rule(self, idx):
        _sb_autochat_rules[idx]['enabled'] = not _sb_autochat_rules[idx]['enabled']
        try:
            btn = self._rule_widgets[idx]['enabled']
            bui.buttonwidget(edit=btn, label='ON' if _sb_autochat_rules[idx]['enabled'] else 'OFF', color=(0.04, 0.35, 0.2) if _sb_autochat_rules[idx]['enabled'] else (0.3, 0.08, 0.13))
        except Exception:
            pass
        self._save()

    def _toggle_mode(self, idx):
        rule = _sb_autochat_rules[idx]
        rule['mode'] = 'exact' if rule.get('mode') == 'contains' else 'contains'
        try:
            bui.buttonwidget(edit=self._rule_widgets[idx]['mode'], label='EXACT' if rule['mode'] == 'exact' else 'PART')
        except Exception:
            pass
        self._save()

    def _save(self):
        global _sb_autochat_rules
        try:
            for idx, widgets in enumerate(self._rule_widgets):
                rule = _sb_autochat_rules[idx]
                rule['trigger'] = str(bui.textwidget(query=widgets['trigger']))[:120].strip()
                rule['reply'] = str(bui.textwidget(query=widgets['reply']))[:160].strip()
                try:
                    rule['delay'] = max(0.0, min(60.0, float(bui.textwidget(query=widgets['delay']) or 0)))
                except Exception:
                    rule['delay'] = 0.0
        except Exception:
            pass
        _sb_save_autochat()
        try:
            push('Auto Chat responses saved ✓', color=(0.8, 0.55, 1.0), transient=True)
        except Exception:
            try:
                push('Auto Chat responses saved ✓', color=(0.8, 0.55, 1.0))
            except Exception:
                pass

def _sb_is_local_player(player):
    if player is None:
        return False
    for attr in ('is_local_player', 'is_local'):
        try:
            value = getattr(player, attr, None)
            if callable(value):
                value = value()
            if isinstance(value, bool):
                return value
        except Exception:
            pass
    try:
        sessionplayer = getattr(player, 'sessionplayer', None)
        device = getattr(sessionplayer, 'inputdevice', None)
        for attr in ('is_local', 'is_local_device'):
            value = getattr(device, attr, None)
            if callable(value):
                value = value()
            if isinstance(value, bool):
                return value
    except Exception:
        pass
    return False

def _sb_record_death(actor, msg):
    global _sb_local_kills
    try:
        now = time.monotonic()
        key = id(actor)
        if now - _sb_death_seen.get(key, 0.0) < 1.0:
            return
        _sb_death_seen[key] = now
        for old_key, stamp in list(_sb_death_seen.items()):
            if now - stamp > 20:
                _sb_death_seen.pop(old_key, None)
        victim = _sb_player_name(getattr(actor, 'player', None))
        if victim != 'Unknown':
            _sb_deaths_by_name[victim] = _sb_deaths_by_name.get(victim, 0) + 1
        killer = getattr(msg, 'killerplayer', None)
        if killer is not None:
            killer_name = _sb_player_name(killer)
            if killer_name != 'Unknown':
                _sb_kills_by_name[killer_name] = _sb_kills_by_name.get(killer_name, 0) + 1
            if _sb_is_local_player(killer):
                _sb_local_kills += 1
    except Exception:
        pass
try:
    import bascenev1lib.actor.playerspaz as _sb_playerspaz_module
    _sb_original_spaz_handlemessage = _sb_playerspaz_module.PlayerSpaz.handlemessage
    if not getattr(_sb_original_spaz_handlemessage, '_studiobon_tracker', False):

        def _sb_tracked_spaz_handlemessage(self, msg):
            try:
                if msg.__class__.__name__ == 'DieMessage' or isinstance(msg, getattr(bs, 'DieMessage', ())):
                    _sb_record_death(self, msg)
            except Exception:
                pass
            return _sb_original_spaz_handlemessage(self, msg)
        _sb_tracked_spaz_handlemessage._studiobon_tracker = True
        _sb_playerspaz_module.PlayerSpaz.handlemessage = _sb_tracked_spaz_handlemessage
except Exception:
    _sb_playerspaz_module = None
_SB_CONFIG_ENEMIES = 'StudioBon Radar Enemies'
_SB_CONFIG_RADAR_ENABLED = 'StudioBon Radar Enabled'
_SB_CONFIG_ENEMY_CASES = 'StudioBon Radar Enemy Case Notes'
_sb_enemy_case_notes = {}
try:
    _raw_enemy_cases = _sb_config_get(_SB_CONFIG_ENEMY_CASES, {})
    if isinstance(_raw_enemy_cases, dict):
        _sb_enemy_case_notes = {str(k): str(v)[:3000] for k, v in _raw_enemy_cases.items()}
except Exception:
    _sb_enemy_case_notes = {}

def _sb_save_enemy_cases():
    _sb_config_set(_SB_CONFIG_ENEMY_CASES, dict(_sb_enemy_case_notes))

def _sb_open_enemy_case(ident, name=None):
    try:
        _EnemyCaseWindow(ident, name)
    except Exception as exc:
        try:
            push('خطا در پرونده: ' + str(exc)[:90], color=(1, 0.25, 0.25))
        except Exception:
            pass

class _EnemyCaseWindow:

    def __init__(self, ident, name=None):
        import textwrap as _case_textwrap
        self._wrap = _case_textwrap.wrap
        self.ident = str(ident)
        self.person = str(name or '')
        sw, sh = bui.get_virtual_screen_size()
        self.width, self.height = (min(560, int(sw - 30)), min(620, int(sh - 30)))
        w, h = (self.width, self.height)
        x, y = ((sw - w) / 2, (sh - h) / 2)
        self._closed = False
        self._last_text = None
        self.root = _sk_root(parent=gsw('overlay_stack'), position=(x, y), size=(w, h), transition='in_scale', color=(0.015, 0.06, 0.28))
        _sk_txt(parent=self.root, position=(12, h - 55), size=(w - 24, 38), text='🚔یگان دادگستری🚨', h_align='center', v_align='center', color=(1, 1, 1), scale=1.0)
        title = 'پرونده: ' + (self.person[:24] + '  •  ' if self.person else '') + self.ident[:38]
        _sk_txt(parent=self.root, position=(20, h - 95), size=(w - 40, 25), text=title, h_align='left', color=(1, 1, 1), scale=0.65, maxwidth=w - 40)
        self.list_y, self.list_h = (222, max(120, h - 105 - 222))
        scroll = bui.scrollwidget(parent=self.root, position=(18, self.list_y), size=(w - 36, self.list_h), highlight=False, capture_arrows=True)
        self.content_w = w - 36 - 16
        self.content = bui.containerwidget(parent=scroll, size=(self.content_w, self.list_h), background=False)
        _bsl_img(self.root, 'white', (18, 142), (w - 36, 70), (0.02, 0.07, 0.25), 1.0)
        self.preview = _sk_txt(parent=self.root, position=(28, 144), size=(w - 56, 66), text='', h_align='left', v_align='center', color=(0.82, 0.9, 1.0), scale=0.62, maxwidth=w - 56)
        field_bg = bui.containerwidget(parent=self.root, position=(18, 94), size=(w - 36, 40), background=True, color=(0.025, 0.09, 0.34))
        self.field = _sk_txt(parent=field_bg, position=(8, 2), size=(w - 56, 36), text='', editable=True, max_chars=160, maxwidth=w - 60, h_align='left', v_align='center', color=(1, 1, 1), scale=0.7, flatness=1.0, shadow=0.3, description='یادداشت')
        _sk_btn(parent=self.root, position=(18, 28), size=(300, 42), label='ذخیره پرونده مجرم📋', color=(1.0, 0.78, 0.08), textcolor=(0.05, 0.05, 0.05), on_activate_call=self._save)
        _sk_btn(parent=self.root, position=(w - 115, 28), size=(95, 42), label='بستن', color=(0.45, 0.12, 0.12), textcolor=(1, 1, 1), on_activate_call=self._close)
        self._render()
        self._tick()

    def _entries(self):
        return [ln.strip() for ln in _sb_enemy_case_notes.get(self.ident, '').split('\n') if ln.strip()]

    def _store(self, entries):
        entries = list(entries)
        while len('\n'.join(entries)) > 3000 and len(entries) > 1:
            entries.pop(0)
        _sb_enemy_case_notes[self.ident] = '\n'.join(entries)
        _sb_save_enemy_cases()

    def _render(self):
        try:
            for child in self.content.get_children():
                child.delete()
        except Exception:
            pass
        cw = self.content_w
        entries = self._entries()
        if not entries:
            bui.containerwidget(edit=self.content, size=(cw, self.list_h))
            _sk_txt(parent=self.content, position=(10, self.list_h / 2 - 20), size=(cw - 20, 40), text='هنوز چیزی ثبت نشده است', h_align='center', v_align='center', color=(0.7, 0.8, 1.0), scale=0.75)
            return
        per_line = max(14, int((cw - 120) / 9.6))
        blocks = []
        for index in range(len(entries) - 1, -1, -1):
            lines = self._wrap(entries[index], width=per_line, break_long_words=True, break_on_hyphens=False) or [entries[index]]
            blocks.append((index, lines, max(42, 17 * len(lines) + 16)))
        total = sum((b[2] + 6 for b in blocks)) + 6
        full = max(self.list_h, total)
        bui.containerwidget(edit=self.content, size=(cw, full))
        y = full
        for index, lines, height in blocks:
            y -= height + 6
            _bsl_img(self.content, 'white', (2, y), (cw - 4, height), (0.03, 0.11, 0.4), 0.95)
            _bsl_img(self.content, 'white', (2, y), (4, height), (1.0, 0.78, 0.08), 0.9)
            _sk_txt(parent=self.content, position=(10, y + 2), size=(34, height - 4), text=str(index + 1), h_align='center', v_align='center', scale=0.62, color=(1.0, 0.85, 0.3))
            _sk_txt(parent=self.content, position=(44, y + 4), size=(cw - 124, height - 8), text='\n'.join(lines), h_align='left', v_align='center', scale=0.68, color=(1, 1, 1), maxwidth=cw - 124)
            _sk_btn(parent=self.content, position=(cw - 70, y + (height - 32) / 2), size=(58, 32), button_type='square', label='🗑', text_scale=0.6, color=(0.55, 0.05, 0.1), textcolor=(1, 1, 1), on_activate_call=lambda i=index: self._delete(i))

    def _update_preview(self, force=False):
        try:
            text = str(bui.textwidget(query=self.field))
        except Exception:
            return
        if text == self._last_text and (not force):
            return
        self._last_text = text
        per_line = max(16, int((self.width - 70) / 8.0))
        lines = self._wrap(text, width=per_line, break_long_words=True, break_on_hyphens=False) if text else []
        try:
            bui.textwidget(edit=self.preview, text='\n'.join(lines[:4]))
        except Exception:
            pass

    def _tick(self):
        if self._closed:
            return
        try:
            if not _widget_exists(self.root):
                self._closed = True
                return
        except Exception:
            pass
        self._update_preview()
        teck(0.25, self._tick)

    def _save(self):
        try:
            text = ' '.join(str(bui.textwidget(query=self.field)).split())
            if not text:
                push('ابتدا متنی بنویسید ✍️', color=(1.0, 0.8, 0.3))
                return
            entries = self._entries()
            entries.append(text[:400])
            self._store(entries)
            bui.textwidget(edit=self.field, text='')
            self._render()
            self._update_preview(force=True)
            push('پرونده مجرم ذخیره شد💾', color=(0.25, 1, 0.35))
        except Exception:
            try:
                push('پرونده ذخیره نشد؛ دوباره تلاش کنید', color=(1, 0.25, 0.25))
            except Exception:
                pass

    def _delete(self, index):
        try:
            entries = self._entries()
            if 0 <= index < len(entries):
                entries.pop(index)
                self._store(entries)
                self._render()
        except Exception:
            pass

    def _close(self):
        self._closed = True
        try:
            bui.containerwidget(edit=self.root, transition='out_scale')
        except Exception:
            pass
_sb_enemies = []
_sb_enemy_announced_this_session = set()

def _sb_load_enemies():
    global _sb_enemies
    raw = _sb_config_get(_SB_CONFIG_ENEMIES, [])
    cleaned = []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                ident = str(item.get('id', '')).strip()[:100]
                label = str(item.get('name', 'Player')).strip()[:60]
                if ident and (not any((x.get('id', '').casefold() == ident.casefold() for x in cleaned))):
                    cleaned.append({'id': ident, 'name': label or 'Player'})
    _sb_enemies = cleaned

def _sb_save_enemies():
    _sb_config_set(_SB_CONFIG_ENEMIES, _sb_enemies)

def _sb_person_device_id(person):
    if not isinstance(person, dict):
        return None
    raw = person.get('raw', person)
    wanted = ('account_display_string', 'account_display_name', 'account_name', 'device_name', 'device_display_string', 'device_display_name', 'v2_name', 'v2name', 'v2_alias', 'device_alias', 'device', 'device_id', 'deviceid', 'display_string', 'account_id_string', 'account_id', 'accountid')
    values = []

    def walk(obj, depth=0):
        if depth > 6:
            return
        if isinstance(obj, dict):
            for key in wanted:
                for actual_key, value in obj.items():
                    if str(actual_key).casefold() == key.casefold() and value is not None:
                        values.append((key, value))
            for value in obj.values():
                if isinstance(value, (dict, list, tuple)):
                    walk(value, depth + 1)
        elif isinstance(obj, (list, tuple)):
            for value in obj:
                if isinstance(value, (dict, list, tuple)):
                    walk(value, depth + 1)
    walk(raw)
    for key in wanted:
        value = person.get(key)
        if value is not None:
            values.append((key, value))
    visible_name = str(person.get('name', '')).strip().casefold()
    for key, value in values:
        try:
            ident = str(value).strip()
        except Exception:
            continue
        if not ident or ident.casefold() in ('none', 'unknown', 'player', 'server'):
            continue
        if ident.casefold() == visible_name:
            continue
        if ident.isdigit() and len(ident) < 6:
            continue
        if re.search('(?i)(android|pc)\\d{3,}|^[0-9a-f]{12,}$|^pb-[a-z0-9-]{6,}$', ident):
            return ident
        if key.casefold() not in ('account_id', 'accountid') and len(ident) >= 4 and re.search('[A-Za-z]', ident):
            return ident
    return None

def _sb_person_stable_id(person):
    return _sb_person_device_id(person)

def _sb_add_enemy(person):
    try:
        if _sb_special_block(person):
            return
        ident = _sb_person_stable_id(person)
        if not ident:
            push('Device/V2 این بازیکن از اطلاعات سرور پیدا نشد؛ چیزی ذخیره نشد.', color=(1, 0.25, 0.25))
            return
        if any((str(item.get('id', '')).casefold() == ident.casefold() for item in _sb_enemies)):
            push('این Device/V2 از قبل در لیست دشمنان است', color=(1, 0.4, 0.25))
            return
        player_name = str(person.get('name', 'Player'))[:60] if isinstance(person, dict) else 'Player'
        _sb_enemies.append({'id': ident, 'name': player_name})
        _sb_save_enemies()
        push('این شخص (%s) متخلف به لیست دشمنان اضافه شد☢️' % ident, color=(1, 0.18, 0.18))
        try:
            _party_send('🚫(%s) Added to ENEMYIES !' % ident)
        except Exception:
            pass
        _open_studiobon_radar()
    except Exception as exc:
        try:
            push('Radar add error: %s' % str(exc)[:100], color=(1, 0.2, 0.2))
        except Exception:
            pass

def _sb_remove_enemy(ident):
    global _sb_enemies
    _sb_enemies = [item for item in _sb_enemies if item.get('id', '').casefold() != str(ident).casefold()]
    _sb_save_enemies()
    _open_enemy_list()
_enemy_list_window = None

def _open_enemy_list():
    global _enemy_list_window
    try:
        if _enemy_list_window is not None:
            _enemy_list_window.close()
        _enemy_list_window = _EnemyListWindow()
    except Exception as exc:
        try:
            push('Enemy list error: %s' % exc, color=(1, 0.3, 0.3))
        except Exception:
            pass

def _sb_check_enemy_roster():
    try:
        if _server_ip != '127.0.0.1':
            known = {item['id'].casefold(): item for item in _sb_enemies}
            for person in _sb_roster():
                ident = _sb_person_stable_id(person)
                if not ident or ident.casefold() not in known or _sb_special_rank(person) in ('vip', 'owner', 'owner2'):
                    continue
                key = ident.casefold()
                if key not in _sb_enemy_announced_this_session:
                    _sb_enemy_announced_this_session.add(key)
                    _party_send('📡 StudioBon Radar | (%s) is ENEMY' % ident)
    except Exception:
        pass
    try:
        if _server_ip != '127.0.0.1':
            teck(2.0, _sb_check_enemy_roster)
    except Exception:
        pass
_sb_load_enemies()

class _EnemyListWindow(_SBPanel):

    def __init__(self):
        super().__init__('Enemies list🚫', accent=(1.0, 0.3, 0.3), height=820)
        try:
            bui.containerwidget(edit=self.root_widget, color=(0.3, 0.015, 0.035))
        except Exception:
            pass
        margin = 18
        viewport_y = 48
        viewport_h = max(180, self._height - 205)
        sw = self._width - 2 * margin
        scroll = bui.scrollwidget(parent=self.root_widget, position=(margin, viewport_y), size=(sw, viewport_h), highlight=False, capture_arrows=True)
        ch = max(viewport_h, len(_sb_enemies) * 66 + 20)
        content = bui.containerwidget(parent=scroll, size=(sw, ch), background=False)
        _sk_txt(parent=self.root_widget, position=(20, self._height - 128), size=(self._width - 180, 30), text='تعداد دشمنان من : %s' % str(len(_sb_enemies)).translate(str.maketrans('0123456789', '۰۱۲۳۴۵۶۷۸۹')), h_align='left', v_align='center', scale=0.72, color=(1.0, 0.84, 0.84))
        _sk_btn(parent=self.root_widget, position=(self._width - 145, self._height - 128), size=(125, 30), button_type='square', label='↻ REFRESH', text_scale=0.55, color=(0.5, 0.04, 0.08), textcolor=(1, 1, 1), on_activate_call=_open_enemy_list)
        if not _sb_enemies:
            _sk_txt(parent=content, position=(12, ch - 70), size=(sw - 24, 50), text='No saved enemy IDs yet.', h_align='center', v_align='center', scale=0.8, color=(1, 0.85, 0.85))
        for idx, item in enumerate(_sb_enemies):
            y = ch - 78 - idx * 66
            _sk_txt(parent=content, position=(10, y + 12), size=(sw - 90, 42), text='%02d. %s\n%s' % (idx + 1, item.get('name', 'Player'), item['id']), h_align='left', v_align='center', scale=0.62, color=(1, 0.88, 0.88))
            _sk_btn(parent=content, position=(sw - 140, y + 15), size=(58, 38), button_type='square', label='📝', text_scale=0.7, color=(0.03, 0.18, 0.48), textcolor=(1, 1, 1), on_activate_call=lambda ident=item['id'], nm=item.get('name'): _sb_open_enemy_case(ident, nm))
            _sk_btn(parent=content, position=(sw - 72, y + 15), size=(60, 38), button_type='square', label='🗑', text_scale=0.7, color=(0.55, 0.03, 0.08), textcolor=(1, 1, 1), on_activate_call=lambda ident=item['id']: _sb_remove_enemy(ident))
_radar_window = None

def _open_studiobon_radar():
    global _radar_window
    try:
        if _radar_window is not None:
            _radar_window.close()
        _radar_window = _StudioBonRadarWindow()
    except Exception as exc:
        try:
            push('Radar error: %s' % exc, color=(1, 0.3, 0.3))
        except Exception:
            pass

class _StudioBonRadarWindow(_SBPanel):
    _SK_SKIN = False

    def __init__(self):
        super().__init__('STUDIOBON // ADVANCED RADAR', accent=(0.35, 0.92, 1.0), width=980, height=720)
        self._closed = False
        self._radar_enabled = bool(_sb_config_get(_SB_CONFIG_RADAR_ENABLED, True))
        self._radar_toggle_widget = None
        self._started = time.monotonic()
        self._images = []
        self._stars = []
        self._sweep_dots = []
        self._contacts = []
        self._ripples = []
        self._ripple_index = 0
        self._roster = []
        self._scale = min(1.0, max(0.68, (self._width - 30.0) / 950.0))
        self._radius = min(188.0 * self._scale, (self._height - 150.0) * 0.36, max(95.0, (self._width - 220.0) * 0.32))
        self._radar_cx = 24.0 + self._radius + 18.0
        self._radar_cy = self._height * 0.49
        self._radar_d = self._radius * 2.0
        self._right_x = int(self._radar_cx + self._radius + 24)
        self._right_w = max(250, self._width - self._right_x - 20)
        self._draw_shell()
        self._draw_radar()
        self._draw_controls()
        self._build_roster()
        self._draw_ripples()
        self._tick()

    def _texture(self, name):
        try:
            return bui.gettexture(name)
        except Exception:
            return None

    def _image(self, texture_name, position, size, color=(1, 1, 1), opacity=1.0):
        texture = self._texture(texture_name)
        if texture is None:
            return None
        try:
            widget = bui.imagewidget(parent=self.root_widget, position=position, size=size, texture=texture, color=color, opacity=opacity)
        except Exception:
            try:
                widget = bui.imagewidget(parent=self.root_widget, position=position, size=size, texture=texture, color=color)
            except Exception:
                return None
        self._images.append(widget)
        return widget

    def _edit_image(self, widget, **kwargs):
        if widget is None:
            return
        try:
            bui.imagewidget(edit=widget, **kwargs)
        except Exception:
            pass

    def _draw_shell(self):
        try:
            bui.containerwidget(edit=self.root_widget, background=False)
        except Exception:
            pass
        self._image('white', (0, 0), (self._width, self._height), color=(0.008, 0.025, 0.075), opacity=1.0)
        self._image('white', (0, self._height - 96), (self._width, 96), color=(0.012, 0.055, 0.12), opacity=1.0)
        self._image('white', (12, 12), (self._width - 24, self._height - 24), color=(0.015, 0.065, 0.12), opacity=0.22)
        self._image('white', (16, self._height - 98), (self._width - 32, 2), color=(0.08, 0.72, 0.95), opacity=0.9)
        bui.textwidget(parent=self.root_widget, position=(24, self._height - 65), size=(self._width - 110, 38), text='STUDIOBON  /  ADVANCED RADAR', h_align='left', v_align='center', scale=0.95, color=(0.55, 0.95, 1.0), shadow=1.0, flatness=0.2)
        bui.textwidget(parent=self.root_widget, position=(26, self._height - 88), size=(self._width - 120, 18), text='LIVE ROSTER MONITOR  •  API 9', h_align='left', v_align='center', scale=0.52, color=(0.32, 0.72, 0.86))
        self._radar_toggle_widget = bw(parent=self.root_widget, position=(self._width - 178, self._height - 70), size=(108, 38), button_type='square', label='RADAR: ON' if self._radar_enabled else 'RADAR: OFF', text_scale=0.58, color=(0.04, 0.48, 0.16) if self._radar_enabled else (0.58, 0.035, 0.08), textcolor=(1, 1, 1), on_activate_call=self._toggle_radar)
        bw(parent=self.root_widget, position=(self._width - 58, self._height - 70), size=(38, 38), button_type='square', label='✕', text_scale=0.85, color=(0.36, 0.045, 0.12), textcolor=(1, 1, 1), on_activate_call=bui.WeakCall(self.close))

    def _toggle_radar(self):
        self._radar_enabled = not self._radar_enabled
        _sb_config_set(_SB_CONFIG_RADAR_ENABLED, self._radar_enabled)
        try:
            bw(edit=self._radar_toggle_widget, label='RADAR: ON' if self._radar_enabled else 'RADAR: OFF', color=(0.04, 0.48, 0.16) if self._radar_enabled else (0.58, 0.035, 0.08))
            push('رادار روشن شد' if self._radar_enabled else 'رادار خاموش شد', color=(0.2, 1.0, 0.45) if self._radar_enabled else (1.0, 0.35, 0.35), transient=True)
        except Exception:
            pass

    def _draw_radar(self):
        cx, cy, r = (self._radar_cx, self._radar_cy, self._radius)
        d = self._radar_d
        try:
            bw(parent=self.root_widget, position=(cx - r, cy - r), size=(d, d), button_type='square', label='', text_scale=0.1, color=(0.006, 0.035, 0.065), textcolor=(0, 0, 0), enable_sound=False, on_activate_call=self._radar_tap)
        except Exception:
            pass
        self._image('circle', (cx - r, cy - r), (d, d), color=(0.005, 0.075, 0.105), opacity=1.0)
        for fraction, alpha in ((1.0, 0.95), (0.75, 0.58), (0.5, 0.42), (0.25, 0.32)):
            rr = r * fraction
            self._image('circleOutline', (cx - rr, cy - rr), (rr * 2, rr * 2), color=(0.1, 0.78, 0.88), opacity=alpha)
        self._image('circleOutline', (cx - r - 5, cy - r - 5), (d + 10, d + 10), color=(0.18, 0.94, 1.0), opacity=0.55)
        self._image('white', (cx - r, cy - 1), (d, 2), color=(0.12, 0.6, 0.72), opacity=0.24)
        self._image('white', (cx - 1, cy - r), (2, d), color=(0.12, 0.6, 0.72), opacity=0.24)
        for angle in (0.785398, 2.35619):
            x1 = cx - r * 0.7
            y1 = cy - r * 0.7
            self._image('white', (x1, y1), (r * 1.4, 1), color=(0.08, 0.45, 0.58), opacity=0.16)
        for i in range(24):
            sx = cx - r + (i * 73 + 31) % max(1, int(d - 14))
            sy = cy - r + (i * 47 + 19) % max(1, int(d - 14))
            if (sx - cx) ** 2 + (sy - cy) ** 2 > (r - 10) ** 2:
                continue
            star = self._image('star', (sx, sy), (5 + i % 3, 5 + i % 3), color=(0.35, 0.82, 0.96), opacity=0.28)
            if star is not None:
                self._stars.append((star, i * 0.71))
        for i in range(18):
            dot_size = max(5, 15 - i * 0.48)
            dot = self._image('circleSoft', (cx, cy), (dot_size, dot_size), color=(0.12, 1.0, 0.82), opacity=max(0.025, 0.42 - i * 0.021))
            self._sweep_dots.append((dot, i))
        try:
            self._roster = _sb_roster()
        except Exception:
            self._roster = []
        known = {str(item.get('id', '')).casefold() for item in _sb_enemies}
        for idx, person in enumerate(self._roster[:18]):
            ident = _sb_person_stable_id(person)
            seed_text = str(ident or person.get('name', 'Player')) + str(person.get('client_id', idx))
            seed = sum(((i + 1) * ord(ch) for i, ch in enumerate(seed_text)))
            angle = seed % 6283 / 1000.0
            distance = r * (0.28 + seed // 11 % 55 / 100.0)
            px = cx + math.cos(angle) * distance
            py = cy + math.sin(angle) * distance
            is_enemy = bool(ident and ident.casefold() in known)
            _rank_style = _sb_special_style(_sb_special_rank(person))
            tint = _rank_style['bright'] if _rank_style else (1.0, 0.2, 0.24) if is_enemy else (0.68, 0.98, 1.0)
            halo = self._image('circleSoft', (px - 13, py - 13), (26, 26), color=tint, opacity=0.36)
            core = self._image('circle', (px - 4, py - 4), (8, 8), color=tint, opacity=0.95)
            self._contacts.append((halo, core, idx, is_enemy))
        bui.textwidget(parent=self.root_widget, position=(cx - r, cy - r - 28), size=(d, 20), text='SCANNING FIELD  /  %02d CONTACTS' % len(self._roster), h_align='center', v_align='center', scale=0.55, color=(0.42, 0.88, 0.94))

    def _draw_controls(self):
        x = self._right_x
        w = self._right_w
        self._image('white', (x, 106), (w, self._height - 222), color=(0.012, 0.045, 0.09), opacity=1.0)
        self._image('white', (x, self._height - 132), (w, 2), color=(0.1, 0.72, 0.88), opacity=0.75)
        bui.textwidget(parent=self.root_widget, position=(x + 14, self._height - 126), size=(w - 28, 25), text='ONLINE PLAYER DATABASE', h_align='left', v_align='center', scale=0.7, color=(0.5, 0.92, 1.0))
        self._count_label = bui.textwidget(parent=self.root_widget, position=(x + 14, self._height - 158), size=(w - 28, 20), text='CONTACTS: %02d' % len(self._roster), h_align='left', v_align='center', scale=0.55, color=(0.4, 0.76, 0.88))
        btn_w = max(100, int((w - 34) / 2))
        bw(parent=self.root_widget, position=(x + 12, 54), size=(btn_w, 38), button_type='square', label='ENEMY DATABASE', text_scale=0.58, color=(0.38, 0.035, 0.09), textcolor=(1, 1, 1), on_activate_call=lambda: self._run_action(_open_enemy_list))
        bw(parent=self.root_widget, position=(x + 20 + btn_w, 54), size=(max(85, w - btn_w - 32), 38), button_type='square', label='RESCAN SERVER', text_scale=0.58, color=(0.025, 0.24, 0.34), textcolor=(0.8, 1.0, 1.0), on_activate_call=lambda: self._run_action(_open_studiobon_radar))
        bui.textwidget(parent=self.root_widget, position=(24, 28), size=(self._right_x - 36, 18), text='SWEEP ACTIVE  •  CONTACT POSITIONS ARE VISUAL INDICATORS', h_align='left', v_align='center', scale=0.43, color=(0.3, 0.66, 0.75))

    def _build_roster(self):
        x = self._right_x + 10
        y = 145
        w = max(220, self._right_w - 20)
        h = max(180, self._height - 330)
        try:
            self._scroll = bui.scrollwidget(parent=self.root_widget, position=(x, y), size=(w, h), highlight=False, capture_arrows=True)
            content_h = max(h, len(self._roster) * 58 + 18)
            self._content = bui.containerwidget(parent=self._scroll, size=(w, content_h), background=False)
        except Exception:
            self._scroll = None
            self._content = self.root_widget
            content_h = self._height - 170
        known = {str(item.get('id', '')).casefold() for item in _sb_enemies}
        if not self._roster:
            bui.textwidget(parent=self._content, position=(12, content_h - 65), size=(w - 24, 48), text='NO PLAYERS FOUND\nJoin a server and rescan.', h_align='center', v_align='center', scale=0.65, color=(0.55, 0.78, 0.86))
            return
        for idx, person in enumerate(self._roster):
            row_y = content_h - 54 - idx * 58
            ident = _sb_person_stable_id(person)
            name = str(person.get('name', 'Player'))[:28]
            cid = str(person.get('client_id', -1))
            is_enemy = bool(ident and ident.casefold() in known)
            rank_style = _sb_special_style(_sb_special_rank(person))
            if rank_style:
                row_color = rank_style['row']
            else:
                row_color = (0.19, 0.035, 0.07) if is_enemy else (0.025, 0.12, 0.18) if idx % 2 == 0 else (0.018, 0.085, 0.14)
            bw(parent=self._content, position=(4, row_y), size=(w - 8, 50), button_type='square', label='', color=row_color, enable_sound=False)
            name_color = rank_style['bright'] if rank_style else (1.0, 0.42, 0.45) if is_enemy else (0.86, 0.98, 1.0)
            id_color = rank_style['dim'] if rank_style else (0.95, 0.48, 0.52) if is_enemy else (0.4, 0.76, 0.86)
            bui.textwidget(parent=self._content, position=(12, row_y + 24), size=(w - 270, 20), text=name, h_align='left', v_align='center', scale=0.61, color=name_color, maxwidth=w - 270)
            bui.textwidget(parent=self._content, position=(12, row_y + 5), size=(w - 270, 16), text='CLIENT %s  •  %s' % (cid, (ident or 'DEVICE/V2 N/A')[:34]), h_align='left', v_align='center', scale=0.43, color=id_color, maxwidth=w - 270)
            if rank_style:
                badge_x = w - 91 - 46 - 112
                bui.imagewidget(parent=self._content, position=(badge_x, row_y + 12), size=(106, 26), texture=bui.gettexture('white'), color=rank_style['badge'])
                bui.textwidget(parent=self._content, position=(badge_x, row_y + 12), size=(106, 26), text=rank_style['title'], h_align='center', v_align='center', scale=0.58, color=rank_style['badge_text'], maxwidth=100)
            has_note = bool(ident and str(_sb_enemy_case_notes.get(ident, '')).strip())
            bw(parent=self._content, position=(w - 91 - 46, row_y + 8), size=(40, 34), button_type='square', label='📝', text_scale=0.6, color=(0.62, 0.42, 0.03) if has_note else (0.03, 0.18, 0.48), textcolor=(1, 1, 1), on_activate_call=lambda i=ident, n=name: self._run_action(lambda: _sb_open_enemy_case(i, n) if i else push('Device/V2 این بازیکن از اطلاعات سرور پیدا نشد', color=(1, 0.4, 0.3))))
            bw(parent=self._content, position=(w - 91, row_y + 8), size=(82, 34), button_type='square', label='TRACKED' if is_enemy else 'ADD +', text_scale=0.48, color=(0.34, 0.035, 0.08) if is_enemy else (0.02, 0.28, 0.34), textcolor=(1, 1, 1), on_activate_call=lambda p=person: self._run_action(lambda: _sb_add_enemy(p)))

    def _draw_ripples(self):
        for _ in range(4):
            widget = self._image('circleOutline', (self._radar_cx - 10, self._radar_cy - 10), (20, 20), color=(0.28, 1.0, 0.92), opacity=0.0)
            self._ripples.append({'widget': widget, 'start': -100.0, 'x': self._radar_cx, 'y': self._radar_cy})

    def _radar_tap(self):
        if self._closed:
            return
        now = time.monotonic()
        ripple = self._ripples[self._ripple_index % len(self._ripples)]
        self._ripple_index += 1
        ripple['start'] = now
        ripple['x'] = self._radar_cx
        ripple['y'] = self._radar_cy

    def _run_action(self, callback):
        self._radar_tap()
        try:
            callback()
        except Exception as exc:
            try:
                push('Radar action error: %s' % str(exc)[:80], color=(1, 0.35, 0.35))
            except Exception:
                pass

    def _tick(self):
        if self._closed:
            return
        try:
            if not _widget_exists(self.root_widget):
                self._closed = True
                return
        except Exception:
            pass
        if not self._radar_enabled:
            try:
                teck(0.15, bui.WeakCall(self._tick))
            except Exception:
                pass
            return
        now = time.monotonic()
        elapsed = now - self._started
        for widget, phase in self._stars:
            alpha = 0.18 + 0.28 * (0.5 + 0.5 * math.sin(elapsed * 2.2 + phase))
            self._edit_image(widget, opacity=alpha)
        angle = elapsed * 1.18 - 1.15
        for widget, idx in self._sweep_dots:
            distance = self._radius * (0.08 + 0.88 * (idx + 1) / 18.0)
            px = self._radar_cx + math.cos(angle) * distance
            py = self._radar_cy + math.sin(angle) * distance
            dot_size = max(5, 15 - idx * 0.48)
            self._edit_image(widget, position=(px - dot_size / 2, py - dot_size / 2), size=(dot_size, dot_size), opacity=max(0.025, 0.42 - idx * 0.021))
        for halo, core, idx, is_enemy in self._contacts:
            pulse = 0.25 + 0.18 * (0.5 + 0.5 * math.sin(elapsed * 3.0 + idx))
            self._edit_image(halo, opacity=pulse)
            self._edit_image(core, opacity=0.72 + 0.25 * (0.5 + 0.5 * math.sin(elapsed * 4.0 + idx)))
        for ripple in self._ripples:
            age = now - ripple['start']
            if age < 0.0 or age > 1.15:
                self._edit_image(ripple['widget'], opacity=0.0)
                continue
            phase = age / 1.15
            size = 18.0 + phase * self._radius * 1.95
            self._edit_image(ripple['widget'], position=(ripple['x'] - size / 2, ripple['y'] - size / 2), size=(size, size), opacity=(1.0 - phase) * 0.78)
        try:
            teck(0.05, bui.WeakCall(self._tick))
        except Exception:
            pass

def _sb_reset_radar_stats():
    global _sb_local_kills
    _sb_local_kills = 0
    _sb_kills_by_name.clear()
    _sb_deaths_by_name.clear()
    _sb_death_seen.clear()

def _sb_load_welcome():
    global _sb_welcome_enabled, _sb_welcome_message
    raw = _sb_config_get(_SB_CONFIG_WELCOME, {})
    if not isinstance(raw, dict):
        raw = {}
    _sb_welcome_enabled = bool(raw.get('enabled', True))
    _sb_welcome_message = str(raw.get('message', 'سلام به همگی! ❤️'))[:180]

def _sb_save_welcome():
    _sb_config_set(_SB_CONFIG_WELCOME, {'enabled': _sb_welcome_enabled, 'message': _sb_welcome_message})
_sb_load_welcome()
_sb_welcome_connect_token = 0

def _sb_welcome_after_connect(token):
    if token != _sb_welcome_connect_token or not _sb_welcome_enabled:
        return
    if not _sb_welcome_message.strip():
        return
    try:
        if _server_ip == '127.0.0.1':
            return
        _party_send(_sb_welcome_message.strip())
    except Exception:
        pass

def _sb_schedule_welcome():
    global _sb_welcome_connect_token
    _sb_welcome_connect_token += 1
    token = _sb_welcome_connect_token
    try:
        teck(2.0, lambda t=token: _sb_welcome_after_connect(t))
    except Exception:
        pass

def _sb_cancel_welcome():
    global _sb_welcome_connect_token
    _sb_welcome_connect_token += 1
_welcome_window = None

def _open_welcome_settings():
    global _welcome_window
    try:
        if _welcome_window is not None:
            _welcome_window.close()
        _welcome_window = _WelcomeSettingsWindow()
    except Exception as exc:
        try:
            push('Welcome settings error: %s' % exc, color=(1, 0.3, 0.3))
        except Exception:
            pass
_BSLIFE_RESET_URL = 'https://bslife.ir/index.php?post=RankingReset'
_BSL_POLL_SECONDS = 1.0
_BSL_PAGE_ROWS = 10
_BSL_GLOBE_CELLS = 56
_BSL_GLOBE_SPEED = 7.0
_bslife_reset_window = None
_BSL_EARTH_RLE = ('i180', 'i180', 'i180', 'i47li132', 'o44l11o4i21o100', 'o44l9o2i26o99', 'o45l6o4i26o58l4o37', 'o60i20o40lo13l11o35', 'o32l6o9l4o10i19o50l23o27', 'o11l2o18l8o3lo6l5o8i17o45l42o14', 'o8l21o2l5o6l6o2l7o6i15o21l8o13l60', 'o6l42o3l7o5i11o23l4ol8o2l68', 'o8l38o4l9o5i6o8l5o12l5o2t2l3o4l68o', 'o8l3t7l26o12l2o7i4o25l4to2t4l34t7l28o6', 'o8l4t4l27o8l4o11i3o24l3t3o2tl29t23l19o7', 'o10l5o6l4t11l7o8l7o35l6o3l9t7l8t34lo8l3o8', 'o9l3o11l3t15l4o6l8o28l2o5lol2o3l6t13l2t37lo8l3o9', 'o24l3t17l5o2l9o26lolo5lo5l6t9l23t14l5o11l2o10', 'o25l6t15l15o24l2ol2o2l68olo6lo11', 'o26l12t18l5o27l72olo18', 'o28l15t14o4l2o26l71olo18', 'o28l30o4lo26l26ol44o20', 'o28l30o31l7ol8ol2ol5o2l43o21', 'o28l27o31l5o4l2o2l5o6l4ol25d6l11o3l3o17', 'o28l26o32l5o6l2ol14o2l19d13l7o5lo19', 'o28l24o34l4o8lolo2l12o2l19d10l5o2lo6lo19', 'o29l23o35l2o4l2o2lo3lo2l11ol3d2l30o2l2o4l2o19', 'o30ld5l16o35l8o13l8d7l26o4lo2l4o20', 'o31ld5l14o35l10o12l8d7l27o5lo24', 'o32lold2l7j5lo35l13o2l6ol9d6l29o29', 'o34l9o5jlo35ld18l3od5lol2d4l30o29', 'o35l6o8jo33ld22lod6lo2l9dl9jl13o30', 'o34lol5o41ld24o2d6o2lo5l2dl9j3l11o31', 'o37l4o41ld24lod9l2o5l10j2l11o2lo29', 'o37l4o4lo5lo29ld25l2od9o6l8o3l9o35', 'o38l4o3lo7l2o27d26lo2d7lo7l6o5l2j4o37', 'o40l4j2o36d23l4o2ld5o10l4o6lj5o7lo29', 'o44l3jo33l31d2lo12l3o9j5o6lo29', 'o46ljo34l29olo14l3o9joj2lo36', 'o47lo5lo28l30ol2o13l2o9jo2l2o36', 'o48ljlol8o23j6l26o13lo10lo2lo9lo27', 'o51l10o23l3j6l19d2o16lo17lo2l2o27', 'o51l13o21l4o4l17d3lo24lolo7jo31', 'o51l2j7l5o30j8l7d2lo25j2olo4lj2o31', 'o50l3j11lo30j9l8o27j2o4j4ol2o28', 'o50l3j11l2o28l2j9l6o29j2o3j3lolo5lo23', 'o50l3j12l5o25lj9l5o31jlo3l2o2lo5l5o19', 'o49l4j12l6o25lj7l6o32lo16j3lo17', 'o50l3j11l8o24l3j5l6o33l3o13lj3lo16', 'o51l3j10l8o25l13o70', 'o51l4j7l10o25l13o70', 'o52l19o26l13o4lo40l3o3lo18', 'o53l17o26l14o4jo37l6o3l2o17', 'o54dl15o26l12o4l2jo37l7ol3o17', 'o55l15o26dl2d2l6o5l3o36l12o17', 'o55l15o27d5l6o4l2o34l17o15', 'o55l13o29dld3l6o4l2o33l4d10l4o15', 'o55l11o31dld3l5o5lo34l4d10l5o14', 'o54l12o32l8o41l5d9l6o13', 'o54l11o33l8o41l7d6l7o13', 'o54l11o34l6o42l20o13', 'o54l10o35l5o43l5o5l9o14', 'o54l8o97l6o11lo3', 'o53l8o99l5o15', 'o53l6o118l2o', 'o53l2dlo105l2o12l2o2', 'o53l2dlo106lo11lo4', 'o53ld3o117l2o4', 'o52l3do124', 'o52l4o124', 'o53l3o124', 'o53l3o124', 'o180', 'o180', 'o180', 'o180', 'o180', 'o58i3o119', 'o58i2o54i4o19i24o19', 'o57i3o48i59o8i5', 'o56i3o26i95', 'i180', 'i180', 'i180', 'i180', 'i180', 'i180', 'i180', 'i180', 'i180')
_bsl_mask_cache = []
_bsl_cloud_cache = []

def _bsl_earth_mask():
    if _bsl_mask_cache:
        return _bsl_mask_cache[0]
    codes = {'o': 0, 'l': 1, 'i': 2, 'd': 3, 'j': 4, 't': 5}
    rows = []
    for text in _BSL_EARTH_RLE:
        row = []
        for letter, count in re.findall('([oldijt])(\\d*)', text):
            row.extend([codes[letter]] * (int(count) if count else 1))
        row = (row + [0] * 180)[:180]
        rows.append(row)
    while len(rows) < 90:
        rows.append([0] * 180)
    _bsl_mask_cache.append(rows)
    return rows

def _bsl_cloud_mask():
    if _bsl_cloud_cache:
        return _bsl_cloud_cache[0]
    import random as _random
    rng = _random.Random(11)
    grid = [[0] * 180 for _ in range(90)]
    for _ in range(62):
        lat = rng.choice((rng.uniform(-60, -15), rng.uniform(-12, 12), rng.uniform(15, 65)))
        lon = rng.uniform(-180, 180)
        rx = rng.uniform(4, 13)
        ry = rng.uniform(1.5, 4.2)
        for j in range(90):
            la = 89 - 2 * j
            dy = (la - lat) / ry
            if abs(dy) > 1.0:
                continue
            span = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            i0 = int((lon - span + 180) / 2.0)
            i1 = int((lon + span + 180) / 2.0)
            for i in range(i0, i1 + 1):
                grid[j][i % 180] = 1
    _bsl_cloud_cache.append(grid)
    return grid
_BSL_DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩', '01234567890123456789')
_BSL_HEADER_WORDS = ('نام سرور', 'زمان ریست', 'زمان باقی', 'تاریخ', 'ردیف', 'سرورها', 'سرور ها', 'server', 'reset', 'date', 'remaining', 'days', 'rank', 'name', 'time', '#')
_BSL_RE_DATE = re.compile('\\b(20\\d\\d|14\\d\\d)[-/](\\d{1,2})[-/](\\d{1,2})\\b')
_BSL_RE_TIME = re.compile('(?<!\\d)(\\d{1,2}):(\\d{2})(?!\\d)')
_BSL_RE_DAYS = re.compile('(\\d+)\\s*(?:روز|days?\\b)', re.I)
_BSL_RE_HOURS = re.compile('(\\d+)\\s*(?:ساعت\\s*(?:دیگر|مانده|باقی)|hours?\\b|hrs?\\b)', re.I)
_BSL_RE_DAYAFTER = re.compile('پس\\s*[\\u200c]?\\s*فردا|day after tomorrow', re.I)
_BSL_RE_TOMORROW = re.compile('فردا|tomorrow', re.I)
_BSL_RE_TODAY = re.compile('امروز|today|اکنون|الان|\\bnow\\b', re.I)

def _bsl_norm(text):
    try:
        from html import unescape as _unescape
        text = _unescape(text)
    except Exception:
        pass
    text = text.translate(_BSL_DIGITS)
    text = re.sub('[\\u200b-\\u200f\\u202a-\\u202e\\u2066-\\u2069\\ufeff]', '', text)
    return re.sub('\\s+', ' ', text).strip()

def _bsl_j2g(jy, jm, jd):
    jy += 1595
    days = -355668 + 365 * jy + jy // 33 * 8 + (jy % 33 + 3) // 4 + jd + ((jm - 1) * 31 if jm < 7 else (jm - 7) * 30 + 186)
    gy = 400 * (days // 146097)
    days %= 146097
    if days > 36524:
        days -= 1
        gy += 100 * (days // 36524)
        days %= 36524
        if days >= 365:
            days += 1
    gy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        gy += (days - 1) // 365
        days = (days - 1) % 365
    gd = days + 1
    leap = gy % 4 == 0 and gy % 100 != 0 or gy % 400 == 0
    months = [0, 31, 29 if leap else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    gm = 0
    while gm < 13 and gd > months[gm]:
        gd -= months[gm]
        gm += 1
    return (gy, gm, gd)

def _bsl_days_from_date(text, today=None):
    match = _BSL_RE_DATE.search(text)
    if not match:
        return None
    try:
        import datetime as _dt
        y, m, d = (int(match.group(1)), int(match.group(2)), int(match.group(3)))
        if y < 1700:
            y, m, d = _bsl_j2g(y, m, d)
        if today is None:
            now = _dt.datetime.fromtimestamp(time.time() + 3.5 * 3600, _dt.timezone.utc)
            today = _dt.date(now.year, now.month, now.day)
        return (_dt.date(y, m, d) - today).days
    except Exception:
        return None

def _bsl_parse_remaining(text):
    text = _bsl_norm(text)
    days = None
    match = _BSL_RE_DAYS.search(text)
    if match:
        days = int(match.group(1))
    elif _BSL_RE_DAYAFTER.search(text):
        days = 2
    elif _BSL_RE_TOMORROW.search(text):
        days = 1
    elif _BSL_RE_TODAY.search(text) or _BSL_RE_HOURS.search(text):
        days = 0
    if days is None:
        return (None, None)
    tmatch = _BSL_RE_TIME.search(text)
    minutes = int(tmatch.group(1)) * 60 + int(tmatch.group(2)) if tmatch else None
    return (days, minutes)

def _bsl_label(days, minutes):
    clock = ''
    if minutes is not None:
        clock = ' %02d:%02d' % (minutes // 60, minutes % 60)
    if days <= 0:
        return 'امروز' + clock
    if days == 1:
        return 'فردا' + clock
    return '%d روز دیگر' % days + clock

def _bsl_is_header(text):
    low = text.casefold()
    for w in _BSL_HEADER_WORDS:
        if low == w or (not w.isascii() and w in low):
            return True
    return False

def _bsl_looks_like_server(text):
    if not text or len(text) < 2 or len(text) > 70:
        return False
    if not re.search('[A-Za-z\\u0600-\\u06ff]', text):
        return False
    if _bsl_is_header(text):
        return False
    if _bsl_parse_remaining(text)[0] is not None and len(text) < 24 and (not re.search('[A-Za-z]{3}', text)):
        return False
    if _BSL_RE_DATE.fullmatch(text):
        return False
    return True

def _bsl_make_row(server, remaining_text, date_text):
    days, minutes = _bsl_parse_remaining(remaining_text or '')
    if days is None:
        days = _bsl_days_from_date(date_text or remaining_text or '')
        minutes = None
        if days is None:
            return None
        days = max(0, days)
    server = _bsl_norm(server)
    server = re.sub('^\\d+\\s*[\\.\\-)\\]]\\s*', '', server).strip(' -|•:')
    if not _bsl_looks_like_server(server):
        return None
    date = ''
    dmatch = _BSL_RE_DATE.search(_bsl_norm(date_text or ''))
    if dmatch:
        date = dmatch.group(0)
    return dict(server=server, days=days, minutes=minutes, date=date, label=_bsl_label(days, minutes))

def _bsl_strip_tags(fragment):
    fragment = re.sub('(?is)<script\\b.*?</script>|<style\\b.*?</style>|<!--.*?-->', ' ', fragment)
    fragment = re.sub('(?is)<br\\s*/?>', ' ', fragment)
    return _bsl_norm(re.sub('(?is)<[^>]+>', ' ', fragment))

def _bsl_rows_from_tables(page):
    rows = []
    for tr in re.findall('(?is)<tr\\b[^>]*>(.*?)</tr>', page):
        cells = [_bsl_strip_tags(c) for c in re.findall('(?is)<t[dh]\\b[^>]*>(.*?)</t[dh]>', tr)]
        cells = [c for c in cells if c]
        if len(cells) < 2:
            continue
        remaining = next((c for c in cells if _bsl_parse_remaining(c)[0] is not None), '')
        date = next((c for c in cells if _BSL_RE_DATE.search(c)), '')
        server = next((c for c in cells if c not in (remaining, date) and _bsl_looks_like_server(c)), '')
        if server and (remaining or date):
            row = _bsl_make_row(server, remaining, date)
            if row:
                rows.append(row)
    return rows

def _bsl_rows_from_lines(page):
    text = re.sub('(?is)<script\\b.*?</script>|<style\\b.*?</style>|<!--.*?-->', ' ', page)
    text = re.sub('(?is)<\\s*/?\\s*(?:br|tr|td|th|li|div|p|h[1-6]|section|article|ul|ol|table|dt|dd)\\b[^>]*>', '\n', text)
    text = re.sub('(?is)<[^>]+>', ' ', text)
    lines = [_bsl_norm(x) for x in text.splitlines()]
    lines = [x for x in lines if x]
    rows, used = ([], set())
    for i, line in enumerate(lines):
        days, _m = _bsl_parse_remaining(line)
        has_date = _BSL_RE_DATE.search(line)
        if days is None and (not has_date):
            continue
        server = ''
        stripped = _BSL_RE_DAYS.sub(' ', line)
        stripped = re.sub('روز\\s*دیگر|امروز|فردا|پس\\s*فردا|ساعت\\s*\\d{1,2}:\\d{2}|\\d{1,2}:\\d{2}|دیگر|today|tomorrow', ' ', stripped, flags=re.I)
        stripped = _BSL_RE_DATE.sub(' ', stripped)
        stripped = _bsl_norm(stripped).strip(' -|•:—–')
        if _bsl_looks_like_server(stripped):
            server = stripped
        else:
            for k in range(i - 1, max(-1, i - 4), -1):
                if k in used:
                    continue
                if _bsl_looks_like_server(lines[k]) and _bsl_parse_remaining(lines[k])[0] is None and (not _BSL_RE_DATE.search(lines[k])):
                    server = lines[k]
                    used.add(k)
                    break
        if not server:
            continue
        near = line
        if not has_date:
            for k in (i + 1, i - 1):
                if 0 <= k < len(lines) and _BSL_RE_DATE.search(lines[k]) and (_bsl_parse_remaining(lines[k])[0] is None) and (not _bsl_looks_like_server(_BSL_RE_DATE.sub(' ', lines[k]))):
                    near = lines[k]
                    break
        row = _bsl_make_row(server, line if days is not None else '', near)
        if row:
            rows.append(row)
    return rows

def _bsl_rows_from_json(page):
    import json as _json
    rows = []
    for blob in re.findall('\\{[^{}]{6,400}\\}', page):
        try:
            obj = _json.loads(blob)
        except Exception:
            continue
        if not isinstance(obj, dict):
            continue
        name = next((str(v) for k, v in obj.items() if re.search('name|server|title', k, re.I) and isinstance(v, str)), '')
        when = next((str(v) for k, v in obj.items() if re.search('day|remain|left|date|time|reset', k, re.I)), '')
        if not name or not when:
            continue
        if re.fullmatch('\\d+', when):
            when = when + ' روز'
        row = _bsl_make_row(name, when, when)
        if row:
            rows.append(row)
    return rows

def _bsl_parse_page(page):
    best = []
    for fn in (_bsl_rows_from_tables, _bsl_rows_from_lines, _bsl_rows_from_json):
        try:
            rows = fn(page)
        except Exception:
            rows = []
        if len(rows) > len(best):
            best = rows
    seen, unique = (set(), [])
    for row in best:
        key = (row['server'].casefold(), row['days'])
        if key not in seen:
            seen.add(key)
            unique.append(row)
    unique.sort(key=lambda r: (r['days'], r['minutes'] if r['minutes'] is not None else 99999, r['server'].casefold()))
    return unique

class _BSLEarth:
    BASE = ((0.03, 0.19, 0.46), (0.28, 0.52, 0.2), (0.92, 0.96, 1.0), (0.8, 0.67, 0.38), (0.08, 0.36, 0.15), (0.17, 0.34, 0.24))

    def __init__(self, parent, cx, cy, radius, across=56, bg=(0.01, 0.02, 0.05), vis=0.72):
        self.parent = parent
        self.theta = 0.0
        self.speed = _BSL_GLOBE_SPEED
        self.mask = _bsl_earth_mask()
        self.clouds = _bsl_cloud_mask()
        self.widgets = []
        self.states = []
        self.jr = []
        self.lon0 = []
        self.pal = []
        self.light = []
        self.bg = bg
        self.vis = vis
        self.specs = []
        self.size = 2.0 * radius / max(20, across)
        self._halo(cx, cy, radius)
        self._plan(cx, cy, radius, across, bg, vis)

    def _halo(self, cx, cy, radius):
        for scale, opacity, color in ((2.34, 0.05, (0.25, 0.5, 1.0)), (2.2, 0.07, (0.3, 0.55, 1.0)), (2.1, 0.1, (0.3, 0.6, 1.0)), (2.04, 0.16, (0.25, 0.5, 0.95))):
            d = radius * scale
            _bsl_img(self.parent, 'circle', (cx - d / 2, cy - d / 2), (d, d), color, opacity)
        d = radius * 2.0
        _bsl_img(self.parent, 'circle', (cx - d / 2, cy - d / 2), (d, d), (0.02, 0.07, 0.18), 1.0)

    def _plan(self, cx, cy, radius, across, bg, vis):
        roll = math.radians(-18.0)
        tilt = math.radians(20.0)
        cr, sr = (math.cos(roll), math.sin(roll))
        ct, st = (math.cos(tilt), math.sin(tilt))
        light = (-0.55, 0.42, 0.72)
        ll = math.sqrt(sum((v * v for v in light)))
        light = tuple((v / ll for v in light))
        half = (light[0], light[1], light[2] + 1.0)
        hl = math.sqrt(sum((v * v for v in half)))
        half = tuple((v / hl for v in half))
        cells = int(across)
        p = self.size
        for iy in range(cells):
            for ix in range(cells):
                x = (ix + 0.5) / cells * 2.0 - 1.0
                y = (iy + 0.5) / cells * 2.0 - 1.0
                r2 = x * x + y * y
                if r2 > 1.0:
                    continue
                z = math.sqrt(1.0 - r2)
                x1, y1 = (x * cr - y * sr, x * sr + y * cr)
                y2 = y1 * ct - z * st
                z2 = y1 * st + z * ct
                lat = math.degrees(math.asin(max(-1.0, min(1.0, y2))))
                lon = math.degrees(math.atan2(x1, z2))
                jr = min(89, max(0, int((90.0 - lat) / 2.0)))
                lam = max(0.0, x * light[0] + y * light[1] + z * light[2])
                shade = 0.2 + 0.85 * lam
                spec = max(0.0, x * half[0] + y * half[1] + z * half[2]) ** 70 * 0.55
                limb = (1.0 - z) ** 2.3 * 0.62
                atm = (0.34, 0.62, 1.0)
                self.light.append((shade, spec, limb, lam))
                px = cx + x * radius - p / 2.0
                py = cy + y * radius - p / 2.0
                self.specs.append((px, py))
                self.jr.append(jr)
                self.lon0.append(lon)
                self.pal.append({})
                self.states.append(-1)
        self._made = 0
        self.total = len(self.specs)
        self._apply_all()

    def _color(self, i, st):
        cache = self.pal[i]
        col = cache.get(st)
        if col is not None:
            return col
        shade, spec, limb, lam = self.light[i]
        base = self.BASE[st % 6]
        col = [c * shade for c in base]
        if st % 6 == 0:
            col = [col[0] + spec * 0.9, col[1] + spec * 0.95, col[2] + spec]
        if st >= 6:
            col = [c * 0.5 + (0.95 * shade + 0.04) * 0.5 for c in col]
        atm = (0.34, 0.62, 1.0)
        glow = limb * (0.3 + 0.7 * lam)
        bg, vis = (self.bg, self.vis)
        out = []
        for k in range(3):
            v = col[k] * (1.0 - limb) + atm[k] * glow
            v = bg[k] + (v - bg[k]) * vis
            out.append(max(0.0, min(1.0, v)))
        col = (out[0], out[1], out[2])
        cache[st] = col
        return col

    def _state_at(self, i, th, cth):
        j = self.jr[i]
        idx = int((self.lon0[i] - th + 180.0) % 360.0 * 0.5) % 180
        st = self.mask[j][idx]
        cidx = int((self.lon0[i] - cth + 180.0) % 360.0 * 0.5) % 180
        if self.clouds[j][cidx] and st != 2:
            st += 6
        return st

    def _apply_all(self):
        th, cth = (self.theta, self.theta * 0.82 + 11.0)
        for i in range(self.total):
            self.states[i] = self._state_at(i, th, cth)

    def build(self, count=320):
        end = min(self.total, self._made + count)
        p = self.size + 0.6
        for i in range(self._made, end):
            px, py = self.specs[i]
            w = _bsl_img(self.parent, 'white', (px - 0.3, py - 0.3), (p, p), self._color(i, self.states[i]), 1.0)
            self.widgets.append(w)
        self._made = end
        return self._made < self.total

    def update(self, dt):
        self.theta = (self.theta + self.speed * dt) % 360.0
        th, cth = (self.theta, self.theta * 0.82 + 11.0)
        widgets, states = (self.widgets, self.states)
        for i in range(len(widgets)):
            st = self._state_at(i, th, cth)
            if st != states[i]:
                states[i] = st
                w = widgets[i]
                if w is not None:
                    try:
                        bui.imagewidget(edit=w, color=self._color(i, st))
                    except Exception:
                        pass

def _bsl_img(parent, texture_name, position, size, color=(1, 1, 1), opacity=1.0):
    try:
        texture = bui.gettexture(texture_name)
    except Exception:
        return None
    try:
        return bui.imagewidget(parent=parent, position=position, size=size, texture=texture, color=color, opacity=opacity)
    except Exception:
        try:
            return bui.imagewidget(parent=parent, position=position, size=size, texture=texture, color=color)
        except Exception:
            return None

def _bsl_edit(widget, **kwargs):
    if widget is None:
        return
    try:
        bui.imagewidget(edit=widget, **kwargs)
    except Exception:
        pass

def _open_bslife_reset():
    global _bslife_reset_window
    try:
        if _bslife_reset_window is not None:
            _bslife_reset_window.close()
    except Exception:
        pass
    try:
        _bslife_reset_window = _BSLifeResetWindow()
    except Exception as exc:
        _bslife_reset_window = None
        try:
            push('Bslife Reset error: %s' % str(exc)[:100], color=(1, 0.3, 0.3))
        except Exception:
            pass

def _bsl_urgency(days):
    if days <= 0:
        return (1.0, 0.3, 0.3)
    if days == 1:
        return (1.0, 0.58, 0.2)
    if days <= 3:
        return (1.0, 0.85, 0.3)
    if days <= 7:
        return (0.45, 0.95, 0.6)
    return (0.5, 0.78, 1.0)

class _BSLifeResetWindow:
    ROW_H = 46

    def __init__(self):
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (980, 700)
        self._width = min(980, max(520, int(sw - 30)))
        self._height = min(700, max(460, int(sh - 30)))
        W, H = (self._width, self._height)
        x = max(10, (sw - W) * 0.5)
        y = max(10, (sh - H) * 0.5)
        self._closed = False
        self._rows = []
        self._page = 0
        self._fails = 0
        self._last_ok = None
        self._err = None
        self._debug_path = ''
        self._force = False
        self._started = time.monotonic()
        self._last_tick = self._started
        self._tick_delay = 0.12
        self._cost = 0.0
        self._globe_on = True
        self._pulse = []
        self._stars = []
        self._row_widgets = []
        self.root_widget = bui.containerwidget(parent=gsw('overlay_stack'), position=(x, y), size=(W, H), transition='in_scale', scale=1.0, background=False)
        root = self.root_widget
        _bsl_img(root, 'white', (0, 0), (W, H), (0.006, 0.014, 0.04), 1.0)
        for k in range(46):
            sx = (k * 197.3 + 31.0) % W
            sy = (k * 113.7 + 17.0) % H
            size = 1.5 + k % 3
            self._stars.append((_bsl_img(root, 'circle', (sx, sy), (size, size), (0.8, 0.9, 1.0), 0.3), k * 0.9))
        self._globe_box = bui.containerwidget(parent=root, position=(0, 0), size=(W, H), background=False)
        radius = min(W * 0.46, H * 0.47)
        self._earth = _BSLEarth(self._globe_box, W * 0.5, H * 0.47, radius, across=_BSL_GLOBE_CELLS)
        _bsl_img(root, 'white', (0, 0), (W, H), (0.01, 0.02, 0.06), 0.22)
        _bsl_img(root, 'white', (0, H - 96), (W, 96), (0.01, 0.03, 0.08), 0.78)
        _bsl_img(root, 'white', (0, 0), (W, 74), (0.01, 0.03, 0.08), 0.78)
        _bsl_img(root, 'white', (16, H - 98), (W - 32, 2), (0.3, 0.7, 1.0), 0.85)
        _bsl_img(root, 'white', (16, 74), (W - 32, 2), (0.3, 0.7, 1.0), 0.45)
        self._build_header()
        self._build_table_frame()
        self._build_footer()
        self._set_status()
        self._start_polling()
        self._tick()

    def _build_header(self):
        W, H, root = (self._width, self._height, self.root_widget)
        bui.textwidget(parent=root, position=(24, H - 62), size=(W - 260, 40), text='BSLIFE  •  RANKING RESET', h_align='left', v_align='center', scale=1.1, color=(0.62, 0.88, 1.0), shadow=1.0, flatness=0.2)
        self._sub = bui.textwidget(parent=root, position=(26, H - 88), size=(W - 260, 20), text='Connecting...', h_align='left', v_align='center', scale=0.55, color=(0.7, 0.84, 0.95), maxwidth=W - 270)
        self._dot = _bsl_img(root, 'circle', (W - 188, H - 49), (13, 13), (0.35, 1.0, 0.5), 1.0)
        self._live = bui.textwidget(parent=root, position=(W - 170, H - 54), size=(100, 22), text='LIVE', h_align='left', v_align='center', scale=0.75, color=(0.55, 1.0, 0.65))
        self._age = bui.textwidget(parent=root, position=(W - 238, H - 80), size=(176, 20), text='', h_align='right', v_align='center', scale=0.5, color=(0.7, 0.84, 0.95))
        close = bw(parent=root, position=(W - 58, H - 66), size=(38, 38), button_type='square', label='✕', text_scale=0.9, color=(0.35, 0.07, 0.12), textcolor=(1, 1, 1), on_activate_call=bui.WeakCall(self.close))
        try:
            bui.containerwidget(edit=root, cancel_button=close)
        except Exception:
            pass

    def _build_table_frame(self):
        W, H, root = (self._width, self._height, self.root_widget)
        self._list_x, self._list_w = (16, W - 32)
        self._list_top = H - 132
        self._list_y = 84
        self._list_h = self._list_top - self._list_y
        cols = bui.textwidget
        head_y = H - 128
        _bsl_img(root, 'white', (16, head_y - 4), (W - 32, 26), (0.02, 0.06, 0.12), 0.7)
        cols(parent=root, position=(26, head_y - 2), size=(40, 22), text='#', h_align='left', v_align='center', scale=0.6, color=(0.62, 0.8, 0.95))
        cols(parent=root, position=(74, head_y - 2), size=(W * 0.4, 22), text='SERVER', h_align='left', v_align='center', scale=0.6, color=(0.62, 0.8, 0.95))
        cols(parent=root, position=(W * 0.52, head_y - 2), size=(W * 0.24, 22), text='RESET IN', h_align='center', v_align='center', scale=0.6, color=(0.62, 0.8, 0.95))
        cols(parent=root, position=(W * 0.76, head_y - 2), size=(W * 0.2, 22), text='DATE', h_align='right', v_align='center', scale=0.6, color=(0.62, 0.8, 0.95))
        self._scroll = bui.scrollwidget(parent=root, position=(self._list_x, self._list_y), size=(self._list_w, self._list_h - 30), highlight=False, capture_arrows=True)
        self._scroll_h = self._list_h - 30
        self._content = bui.containerwidget(parent=self._scroll, size=(self._list_w - 8, self._scroll_h), background=False)
        self._empty = bui.textwidget(parent=root, position=(30, self._list_y + self._scroll_h * 0.45), size=(W - 60, 60), text='Connecting to bslife.ir ...', h_align='center', v_align='center', scale=0.8, color=(0.8, 0.9, 1.0), maxwidth=W - 70)

    def _build_footer(self):
        W, root = (self._width, self.root_widget)
        bw(parent=root, position=(20, 18), size=(130, 40), button_type='square', label='<  PREV', text_scale=0.7, color=(0.06, 0.16, 0.3), textcolor=(0.8, 0.95, 1.0), on_activate_call=bui.WeakCall(self._prev_page), autoselect=True)
        bw(parent=root, position=(160, 18), size=(130, 40), button_type='square', label='NEXT  >', text_scale=0.7, color=(0.06, 0.16, 0.3), textcolor=(0.8, 0.95, 1.0), on_activate_call=bui.WeakCall(self._next_page), autoselect=True)
        self._page_label = bui.textwidget(parent=root, position=(W / 2 - 130, 18), size=(260, 40), text='', h_align='center', v_align='center', scale=0.75, color=(0.85, 0.95, 1.0), maxwidth=250)
        self._globe_btn = bw(parent=root, position=(W - 300, 18), size=(130, 40), button_type='square', label='🌍 ON', text_scale=0.7, color=(0.06, 0.2, 0.22), textcolor=(0.7, 1.0, 0.85), on_activate_call=bui.WeakCall(self._toggle_globe), autoselect=True)
        bw(parent=root, position=(W - 160, 18), size=(140, 40), button_type='square', label='⟳  REFRESH', text_scale=0.7, color=(0.1, 0.26, 0.12), textcolor=(0.8, 1.0, 0.8), on_activate_call=bui.WeakCall(self._refresh_now), autoselect=True)

    def close(self):
        self._closed = True
        try:
            bui.containerwidget(edit=self.root_widget, transition='out_scale')
        except Exception:
            try:
                bui.widget(edit=self.root_widget, delete=True)
            except Exception:
                pass

    def _pages(self):
        return max(1, (len(self._rows) + _BSL_PAGE_ROWS - 1) // _BSL_PAGE_ROWS)

    def _prev_page(self):
        if self._page > 0:
            self._page -= 1
            self._render_rows()

    def _next_page(self):
        if self._page < self._pages() - 1:
            self._page += 1
            self._render_rows()

    def _refresh_now(self):
        self._force = True
        push('Refreshing...', color=(0.7, 0.9, 1.0), transient=True)

    def _toggle_globe(self):
        self._globe_on = not self._globe_on
        try:
            bui.buttonwidget(edit=self._globe_btn, label='🌍 ON' if self._globe_on else '🌍 OFF')
        except Exception:
            pass

    def _render_rows(self):
        try:
            for child in self._content.get_children():
                child.delete()
        except Exception:
            pass
        self._pulse = []
        rows = self._rows
        pages = self._pages()
        self._page = max(0, min(self._page, pages - 1))
        start = self._page * _BSL_PAGE_ROWS
        chunk = rows[start:start + _BSL_PAGE_ROWS]
        try:
            bui.textwidget(edit=self._page_label, text='Page %d / %d  •  %d servers' % (self._page + 1, pages, len(rows)))
        except Exception:
            pass
        try:
            bui.textwidget(edit=self._empty, text='' if rows else self._empty_text())
        except Exception:
            pass
        cw = self._list_w - 8
        total_h = max(self._scroll_h, len(chunk) * self.ROW_H + 8)
        try:
            bui.containerwidget(edit=self._content, size=(cw, total_h))
        except Exception:
            pass
        for k, row in enumerate(chunk):
            y = total_h - (k + 1) * self.ROW_H
            color = _bsl_urgency(row['days'])
            alt = 0.55 if k % 2 == 0 else 0.42
            _bsl_img(self._content, 'white', (2, y + 3), (cw - 4, self.ROW_H - 6), (0.02, 0.06, 0.13), alt)
            stripe = _bsl_img(self._content, 'white', (2, y + 3), (4, self.ROW_H - 6), color, 0.95)
            if row['days'] <= 0 and stripe is not None:
                self._pulse.append(stripe)
            bui.textwidget(parent=self._content, position=(14, y + 5), size=(46, self.ROW_H - 10), text=str(start + k + 1), h_align='center', v_align='center', scale=0.7, color=(0.62, 0.8, 0.95))
            bui.textwidget(parent=self._content, position=(70, y + 5), size=(cw * 0.42, self.ROW_H - 10), text=row['server'], h_align='left', v_align='center', scale=0.78, color=(1, 1, 1), maxwidth=cw * 0.42)
            bx = cw * 0.53
            _bsl_img(self._content, 'white', (bx, y + 8), (42, self.ROW_H - 16), color, 0.88)
            bui.textwidget(parent=self._content, position=(bx, y + 8), size=(42, self.ROW_H - 16), text=str(row['days']), h_align='center', v_align='center', scale=0.85, color=(0.03, 0.05, 0.1))
            bui.textwidget(parent=self._content, position=(bx + 48, y + 5), size=(cw * 0.22, self.ROW_H - 10), text=row['label'], h_align='left', v_align='center', scale=0.7, color=color, maxwidth=cw * 0.22)
            bui.textwidget(parent=self._content, position=(cw * 0.76, y + 5), size=(cw * 0.22, self.ROW_H - 10), text=row['date'], h_align='right', v_align='center', scale=0.55, color=(0.72, 0.86, 1.0))

    def _empty_text(self):
        if self._err:
            return 'Could not load the schedule:\n' + self._err
        return 'Connecting to bslife.ir ...'

    def _set_status(self):
        rows = self._rows
        if rows:
            first = rows[0]
            sub = '%d servers  •  next reset: %s  (%s)' % (len(rows), first['server'], first['label'])
        else:
            sub = 'Waiting for the schedule from bslife.ir'
        try:
            bui.textwidget(edit=self._sub, text=sub)
        except Exception:
            pass

    def _start_polling(self):
        thread = threading.Thread(target=self._poll_loop, name='StudioBonBSLifeLive', daemon=True)
        thread.start()

    def _fetch_page(self, state):
        import urllib.request as _req
        import urllib.error as _err
        headers = {'User-Agent': 'Mozilla/5.0 (Linux; Android 14) StudioBon/FIXG1', 'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8', 'Accept-Language': 'fa-IR,fa;q=0.9,en;q=0.7', 'Cache-Control': 'no-cache', 'Pragma': 'no-cache'}
        if state.get('etag'):
            headers['If-None-Match'] = state['etag']
        if state.get('modified'):
            headers['If-Modified-Since'] = state['modified']
        url = _BSLIFE_RESET_URL
        if state.get('http_fallback'):
            url = url.replace('https://', 'http://', 1)
        request = _req.Request(url, headers=headers)
        try:
            with _req.urlopen(request, timeout=8) as response:
                raw = response.read(1500000)
                ctype = response.headers.get('Content-Type', '') or ''
                state['etag'] = response.headers.get('ETag')
                state['modified'] = response.headers.get('Last-Modified')
        except _err.HTTPError as exc:
            if exc.code == 304:
                return (None, True)
            raise
        match = re.search('charset\\s*=\\s*([\\w-]+)', ctype, re.I) or re.search(b'charset\\s*=\\s*[\'\\"]?([\\w-]+)', raw[:4096], re.I)
        charset = 'utf-8'
        if match:
            value = match.group(1)
            charset = value.decode('ascii', 'ignore') if isinstance(value, bytes) else value
        try:
            return (raw.decode(charset, 'replace'), False)
        except Exception:
            return (raw.decode('utf-8', 'replace'), False)

    def _poll_loop(self):
        state = {}
        fails = 0
        while not self._closed:
            started = time.monotonic()
            result = {'error': None, 'rows': None, 'same': False}
            try:
                page, same = self._fetch_page(state)
                if same:
                    result['same'] = True
                else:
                    rows = _bsl_parse_page(page)
                    if rows:
                        result['rows'] = rows
                    else:
                        result['error'] = 'page loaded but no schedule rows were recognised'
                        result['debug'] = self._save_debug(page)
                fails = 0
            except Exception as exc:
                fails += 1
                if fails >= 3 and (not state.get('http_fallback')):
                    state['http_fallback'] = True
                elif fails >= 6:
                    state['http_fallback'] = False
                result['error'] = str(exc)[:90] or 'connection failed'
            try:
                bui.pushcall(lambda r=result: self._on_result(r), from_other_thread=True)
            except Exception:
                pass
            delay = _BSL_POLL_SECONDS if not result['error'] else min(1.0 + fails * 1.5, 10.0)
            deadline = started + delay
            while not self._closed and time.monotonic() < deadline and (not self._force):
                time.sleep(0.05)
            self._force = False
            if self._closed:
                break

    @staticmethod
    def _save_debug(page):
        try:
            import os as _bsl_os
            folder = _bsl_os.path.dirname(_bsl_os.path.abspath(__file__))
            path = _bsl_os.path.join(folder, 'bslife_reset_debug.html')
            with open(path, 'w', encoding='utf-8') as handle:
                handle.write(page[:250000])
            return path
        except Exception:
            return ''

    def _on_result(self, result):
        if self._closed:
            return
        if result.get('error'):
            self._fails += 1
            self._err = result['error']
            if result.get('debug'):
                self._debug_path = result['debug']
                self._err += '\nDebug copy saved: ' + self._debug_path[-70:]
            if not self._rows:
                try:
                    bui.textwidget(edit=self._empty, text=self._empty_text())
                except Exception:
                    pass
            return
        self._fails = 0
        self._err = None
        self._last_ok = time.monotonic()
        rows = result.get('rows')
        if rows is not None and rows != self._rows:
            self._rows = rows
            self._render_rows()
            self._set_status()

    def _tick(self):
        if self._closed:
            return
        try:
            if not _widget_exists(self.root_widget):
                self._closed = True
                return
        except Exception:
            pass
        began = time.perf_counter()
        now = time.monotonic()
        dt = min(0.6, now - self._last_tick)
        self._last_tick = now
        elapsed = now - self._started
        earth = self._earth
        try:
            if earth._made < earth.total:
                earth.build(360)
            elif self._globe_on:
                earth.update(dt)
        except Exception:
            pass
        for widget, phase in self._stars:
            _bsl_edit(widget, opacity=0.18 + 0.3 * (0.5 + 0.5 * math.sin(elapsed * 1.7 + phase)))
        pulse = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(elapsed * 5.0))
        for stripe in self._pulse:
            _bsl_edit(stripe, opacity=pulse)
        live = self._last_ok is not None and now - self._last_ok < 6.0 + _BSL_POLL_SECONDS * 2
        try:
            if live:
                _bsl_edit(self._dot, color=(0.35, 1.0, 0.5), opacity=0.55 + 0.45 * (0.5 + 0.5 * math.sin(elapsed * 4.0)))
                bui.textwidget(edit=self._live, text='LIVE', color=(0.55, 1.0, 0.65))
                bui.textwidget(edit=self._age, text='updated %ds ago' % int(now - self._last_ok))
            elif self._last_ok is None:
                _bsl_edit(self._dot, color=(1.0, 0.8, 0.3), opacity=0.9)
                bui.textwidget(edit=self._live, text='CONNECTING', color=(1.0, 0.85, 0.4))
                bui.textwidget(edit=self._age, text='')
            else:
                _bsl_edit(self._dot, color=(1.0, 0.3, 0.3), opacity=0.9)
                bui.textwidget(edit=self._live, text='OFFLINE', color=(1.0, 0.45, 0.4))
                bui.textwidget(edit=self._age, text='last update %ds ago' % int(now - self._last_ok))
        except Exception:
            pass
        cost = time.perf_counter() - began
        self._cost = self._cost * 0.8 + cost * 0.2
        if earth._made < earth.total:
            delay = 0.03
        elif self._cost > 0.035:
            delay = min(0.35, self._tick_delay * 1.25)
        elif self._cost < 0.012:
            delay = max(0.1, self._tick_delay * 0.9)
        else:
            delay = self._tick_delay
        self._tick_delay = delay
        try:
            teck(delay, bui.WeakCall(self._tick))
        except Exception:
            pass
_file_manager_window = None

def _open_file_manager():
    global _file_manager_window
    try:
        if _file_manager_window is not None:
            _file_manager_window.close()
        _file_manager_window = _StudioBonFileManagerWindow()
    except Exception as exc:
        try:
            push('File Manager error: %s' % str(exc)[:100], color=(1, 0.3, 0.3))
        except Exception:
            pass

class _StudioBonFileManagerWindow(_SBPanel):

    def __init__(self):
        super().__init__('📁 FILE MANAGER', accent=(1.0, 0.84, 0.12), width=760, height=560)
        try:
            bui.containerwidget(edit=self.root_widget, color=(0.025, 0.055, 0.17))
        except Exception:
            pass
        try:
            env = babase.env()
            self.mod_path = str(env.get('python_directory_user') or '')
        except Exception:
            self.mod_path = ''
        if not self.mod_path:
            self.mod_path = _sb_os.path.dirname(_sb_os.path.abspath(__file__))
        _sk_txt(parent=self.root_widget, position=(18, self._height - 125), size=(self._width - 36, 24), text="INSTALLED MOD FILES  •  Tap a row's trash icon to remove a file", h_align='left', v_align='center', scale=0.58, color=(0.72, 0.86, 1.0))
        self._status = _sk_txt(parent=self.root_widget, position=(18, 18), size=(self._width - 210, 26), text='Ready', h_align='left', v_align='center', scale=0.58, color=(0.58, 0.88, 1.0))
        _sk_btn(parent=self.root_widget, position=(self._width - 180, 14), size=(88, 32), button_type='square', label='↻ Refresh', text_scale=0.55, color=(0.08, 0.35, 0.62), textcolor=(1, 1, 1), on_activate_call=self.refresh_files)
        _sk_btn(parent=self.root_widget, position=(self._width - 88, 14), size=(70, 32), button_type='square', label='PYC', text_scale=0.58, color=(0.45, 0.12, 0.24), textcolor=(1, 1, 1), on_activate_call=self.confirm_delete_all_pyc)
        self._scroll = bui.scrollwidget(parent=self.root_widget, position=(16, 56), size=(self._width - 32, self._height - 194), highlight=False, capture_arrows=True)
        self._scroll_w = self._width - 32
        self._scroll_h = self._height - 194
        self._content = bui.containerwidget(parent=self._scroll, size=(self._scroll_w, self._scroll_h), background=False)
        self.refresh_files()

    def refresh_files(self):
        try:
            for child in self._content.get_children():
                child.delete()
        except Exception:
            pass
        try:
            files = []
            for name in _sb_os.listdir(self.mod_path):
                path = _sb_os.path.join(self.mod_path, name)
                if _sb_os.path.isfile(path):
                    files.append({'name': name, 'path': path, 'size': _sb_os.path.getsize(path)})
            files.sort(key=lambda item: item['name'].casefold())
            if not files:
                _sk_txt(parent=self._content, position=(12, self._scroll_h - 55), size=(self._scroll_w - 24, 42), text='No files found in the mods folder', h_align='center', v_align='center', scale=0.72, color=(1.0, 0.78, 0.25))
                bui.textwidget(edit=self._status, text='0 files')
                return
            row_h = 34
            content_h = max(self._scroll_h, len(files) * row_h + 20)
            bui.containerwidget(edit=self._content, size=(self._scroll_w, content_h))
            for idx, item in enumerate(files):
                y = content_h - row_h - 8 - idx * row_h
                row_bg = (0.055, 0.12, 0.27) if idx % 2 == 0 else (0.04, 0.085, 0.21)
                _sk_btn(parent=self._content, position=(5, y - 2), size=(self._scroll_w - 10, row_h - 2), button_type='square', label='', color=row_bg, enable_sound=False)
                name = item['name']
                if len(name) > 42:
                    name = name[:39] + '...'
                if item['name'].endswith('.py'):
                    file_color = (0.45, 1.0, 0.64)
                elif item['name'].endswith('.pyc'):
                    file_color = (1.0, 0.63, 0.65)
                elif item['name'].endswith('.json'):
                    file_color = (1.0, 0.88, 0.35)
                else:
                    file_color = (0.86, 0.93, 1.0)
                _sk_txt(parent=self._content, position=(14, y + 2), size=(self._scroll_w - 230, 24), text=name, h_align='left', v_align='center', scale=0.59, color=file_color)
                size = item['size']
                size_text = '%0.1f MB' % (size / 1048576.0) if size >= 1048576 else '%0.1f KB' % (size / 1024.0) if size >= 1024 else '%d B' % size
                _sk_txt(parent=self._content, position=(self._scroll_w - 195, y + 2), size=(90, 24), text=size_text, h_align='right', v_align='center', scale=0.52, color=(0.62, 0.78, 0.96))
                _sk_btn(parent=self._content, position=(self._scroll_w - 88, y + 1), size=(32, 25), button_type='square', label='🗑', text_scale=0.55, color=(0.55, 0.07, 0.14), textcolor=(1, 1, 1), on_activate_call=lambda p=item['path'], n=item['name']: self.confirm_delete_file(p, n))
            bui.textwidget(edit=self._status, text='%d files • mods folder' % len(files))
        except Exception as exc:
            try:
                _sk_txt(parent=self._content, position=(12, self._scroll_h - 55), size=(self._scroll_w - 24, 42), text='Error: ' + str(exc)[:100], h_align='center', v_align='center', scale=0.65, color=(1.0, 0.5, 0.5))
                bui.textwidget(edit=self._status, text='Could not read mods folder')
            except Exception:
                pass

    def _confirm_window(self, title, confirm_label, callback):
        width, height = (360, 150)
        try:
            sw, sh = bui.get_virtual_screen_size()
        except Exception:
            sw, sh = (800, 600)
        x, y = (max(10, (sw - width) * 0.5), max(10, (sh - height) * 0.5))
        win = _sk_root(parent=gsw('overlay_stack'), position=(x, y), size=(width, height), transition='in_scale', scale=1.0, color=(0.055, 0.035, 0.12))
        _sk_txt(parent=win, position=(18, 82), size=(width - 36, 42), text=title, h_align='center', v_align='center', scale=0.68, color=(1.0, 0.86, 0.65))
        _sk_btn(parent=win, position=(width - 48, height - 48), size=(32, 32), button_type='square', label='✕', text_scale=0.7, color=(0.4, 0.08, 0.12), textcolor=(1, 1, 1), on_activate_call=lambda: bui.containerwidget(edit=win, transition='out_scale'))

        def confirmed():
            try:
                callback()
            finally:
                try:
                    bui.containerwidget(edit=win, transition='out_scale')
                except Exception:
                    pass
        _sk_btn(parent=win, position=(width / 2 - 65, 22), size=(130, 36), button_type='square', label=confirm_label, text_scale=0.65, color=(0.55, 0.07, 0.14), textcolor=(1, 1, 1), on_activate_call=confirmed)

    def confirm_delete_file(self, file_path, file_name):

        def delete():
            try:
                _sb_os.remove(file_path)
                push('Deleted: ' + file_name, color=(0.35, 1.0, 0.55))
                self.refresh_files()
            except Exception as exc:
                push('Delete failed: ' + str(exc)[:80], color=(1, 0.3, 0.3))
        self._confirm_window('Delete "%s"?' % file_name[:36], '🗑 DELETE', delete)

    def confirm_delete_all_pyc(self):

        def delete_all():
            deleted = 0
            try:
                for name in _sb_os.listdir(self.mod_path):
                    if name.endswith('.pyc'):
                        try:
                            _sb_os.remove(_sb_os.path.join(self.mod_path, name))
                            deleted += 1
                        except Exception:
                            pass
                push('Deleted %d .pyc files' % deleted, color=(0.35, 1.0, 0.55))
                self.refresh_files()
            except Exception as exc:
                push('Delete failed: ' + str(exc)[:80], color=(1, 0.3, 0.3))
        self._confirm_window('Delete all .pyc cache files?', 'DELETE PYC', delete_all)

class _WelcomeSettingsWindow(_SBPanel):

    def __init__(self):
        super().__init__('✉ SERVER WELCOME MESSAGE', accent=(1.0, 0.35, 0.72), height=520)
        try:
            bui.containerwidget(edit=self.root_widget, color=(0.24, 0.025, 0.13))
        except Exception:
            pass
        self._toggle = _sk_btn(parent=self.root_widget, position=(25, self._height - 155), size=(190, 42), button_type='square', label='WELCOME: ' + ('ON' if _sb_welcome_enabled else 'OFF'), text_scale=0.7, color=(0.04, 0.35, 0.2) if _sb_welcome_enabled else (0.32, 0.08, 0.1), textcolor=(1, 1, 1), on_activate_call=self._toggle_enabled)
        _sk_txt(parent=self.root_widget, position=(25, self._height - 215), size=(self._width - 50, 35), text='Message sent about 2 seconds after joining a server', h_align='left', v_align='center', scale=0.72, color=(0.65, 0.82, 0.92))
        _sk_txt(parent=self.root_widget, position=(25, self._height - 270), size=(self._width - 50, 28), text='EDIT YOUR WELCOME TEXT', h_align='left', v_align='center', scale=0.72, color=(1.0, 0.8, 0.25))
        self._field = _sk_txt(parent=self.root_widget, position=(25, self._height - 335), size=(self._width - 50, 50), text=_sb_welcome_message, editable=True, max_chars=180, color=(1.0, 1.0, 1.0), h_align='left', v_align='center', scale=0.8)
        _sk_btn(parent=self.root_widget, position=(25, 20), size=(self._width - 50, 44), button_type='square', label='SAVE WELCOME SETTINGS', text_scale=0.8, color=(0.38, 0.25, 0.04), textcolor=(1, 1, 1), on_activate_call=self._save)

    def _toggle_enabled(self):
        global _sb_welcome_enabled
        _sb_welcome_enabled = not _sb_welcome_enabled
        _sb_save_welcome()
        try:
            bui.buttonwidget(edit=self._toggle, label='WELCOME: ' + ('ON' if _sb_welcome_enabled else 'OFF'), color=(0.04, 0.35, 0.2) if _sb_welcome_enabled else (0.32, 0.08, 0.1))
        except Exception:
            pass

    def _save(self):
        global _sb_welcome_message
        try:
            _sb_welcome_message = str(bui.textwidget(query=self._field))[:180]
        except Exception:
            pass
        _sb_save_welcome()
        try:
            push('Welcome message saved ✓', color=(0.25, 1, 0.65))
        except Exception:
            pass
import json as _sb_extra_json
import os as _sb_extra_os
import random as _sb_extra_random
_SB_EXTRA_DIR = babase.env().get('python_directory_user', '.')
_SB_EXTRA_QUICKCHAT_FILE = _sb_extra_os.path.join(_SB_EXTRA_DIR, 'studiobon_quick_chat_msgs.json')
_SB_EXTRA_SERVERS_FILE = _sb_extra_os.path.join(_SB_EXTRA_DIR, 'studiobon_recent_servers.json')
_SB_EXTRA_DEFAULT_MESSAGES = ['Hi!', "Let's go!", 'GG!', 'Oops!', 'Good luck!', 'Fix 0']
_sb_extra_recent_servers = []
_sb_extra_current_server_ip = '127.0.0.1'
_sb_extra_current_server_port = 43210
_sb_extra_switch_orig_connect = None
_sb_extra_switch_orig_refresh = None

def _sb_extra_load_json(path, fallback):
    try:
        with open(path, 'r', encoding='utf-8') as infile:
            value = _sb_extra_json.load(infile)
        return value
    except Exception:
        return fallback

def _sb_extra_save_json(path, value):
    try:
        directory = _sb_extra_os.path.dirname(path)
        if directory:
            _sb_extra_os.makedirs(directory, exist_ok=True)
        with open(path, 'w', encoding='utf-8') as outfile:
            _sb_extra_json.dump(value, outfile, ensure_ascii=False)
        return True
    except Exception as exc:
        print('StudioBon FIXF: save failed:', exc)
        return False

def _sb_extra_load_quick_messages():
    values = _sb_extra_load_json(_SB_EXTRA_QUICKCHAT_FILE, list(_SB_EXTRA_DEFAULT_MESSAGES))
    if not isinstance(values, list):
        values = list(_SB_EXTRA_DEFAULT_MESSAGES)
    values = [str(item)[:180] for item in values if isinstance(item, (str, int, float)) and str(item).strip()]
    return values

def _sb_extra_quick_chat_send(message, root=None):
    try:
        bs.chatmessage(str(message))
    except Exception as exc:
        push('Quick Chat error: ' + str(exc)[:70], color=(1, 0.3, 0.3))
    if root is not None:
        try:
            bui.containerwidget(edit=root, transition='out_scale')
        except Exception:
            pass

def _sb_extra_quick_chat_open(window):
    messages = _sb_extra_load_quick_messages()
    width, height = (430, 340)
    root = _sk_root(parent=gsw('overlay_stack'), size=(width, height), transition='in_scale', scale=1.0, color=(0.025, 0.045, 0.085), on_outside_click_call=lambda: bui.containerwidget(edit=root, transition='out_scale'))
    _sk_txt(parent=root, position=(15, height - 38), size=(width - 30, 28), text='STUDIOBON  |  QUICK CHAT', h_align='center', v_align='center', scale=0.95, color=(0.45, 0.85, 1.0))
    scroll = bui.scrollwidget(parent=root, position=(15, 78), size=(width - 30, height - 130), color=(0.015, 0.025, 0.05))
    column = bui.columnwidget(parent=scroll, border=2, margin=3)

    def rebuild():
        try:
            for child in column.get_children():
                child.delete()
        except Exception:
            pass
        current = _sb_extra_load_quick_messages()
        for msg in current:
            _sk_btn(parent=column, size=(width - 48, 42), label=msg[:70], color=(0.12, 0.28, 0.42), textcolor=(1, 1, 1), on_activate_call=lambda m=msg: _sb_extra_quick_chat_send(m, root))

    def add_message():
        add_root = _sk_root(parent=gsw('overlay_stack'), size=(340, 170), transition='in_scale', scale=1.0, color=(0.025, 0.045, 0.085), on_outside_click_call=lambda: bui.containerwidget(edit=add_root, transition='out_scale'))
        _sk_txt(parent=add_root, position=(15, 125), size=(310, 25), text='New quick message', h_align='left', color=(0.65, 0.9, 1.0))
        field = _sk_txt(parent=add_root, position=(15, 82), size=(310, 32), text='', editable=True, max_chars=180)

        def save():
            value = str(bui.textwidget(query=field)).strip()
            if value:
                saved = _sb_extra_load_quick_messages()
                saved.append(value)
                _sb_extra_save_json(_SB_EXTRA_QUICKCHAT_FILE, saved)
                push('Quick message added', color=(0.3, 1.0, 0.5))
            bui.containerwidget(edit=add_root, transition='out_scale')
            rebuild()
        _sk_btn(parent=add_root, position=(55, 20), size=(100, 42), label='Save', color=(0.12, 0.42, 0.25), on_activate_call=save)
        _sk_btn(parent=add_root, position=(185, 20), size=(100, 42), label='Cancel', color=(0.35, 0.15, 0.15), on_activate_call=lambda: bui.containerwidget(edit=add_root, transition='out_scale'))

    def remove_message():
        current = _sb_extra_load_quick_messages()
        if not current:
            push('No quick messages to remove', color=(1, 0.5, 0.2))
            return
        remove_root = _sk_root(parent=gsw('overlay_stack'), size=(360, 360), transition='in_scale', scale=1.0, color=(0.025, 0.045, 0.085), on_outside_click_call=lambda: bui.containerwidget(edit=remove_root, transition='out_scale'))
        scroll_remove = bui.scrollwidget(parent=remove_root, position=(12, 55), size=(336, 285))
        col_remove = bui.columnwidget(parent=scroll_remove, border=2, margin=2)
        for msg in current:
            _sk_btn(parent=col_remove, size=(315, 42), label=('Delete: ' + msg)[:65], color=(0.38, 0.13, 0.16), textcolor=(1, 1, 1), on_activate_call=lambda m=msg: (_sb_extra_save_json(_SB_EXTRA_QUICKCHAT_FILE, [x for x in _sb_extra_load_quick_messages() if x != m]), bui.containerwidget(edit=remove_root, transition='out_scale'), rebuild()))
        _sk_btn(parent=remove_root, position=(105, 12), size=(150, 36), label='Close', on_activate_call=lambda: bui.containerwidget(edit=remove_root, transition='out_scale'))
    _sk_btn(parent=root, position=(15, 17), size=(120, 45), label='Add', color=(0.12, 0.35, 0.5), on_activate_call=add_message)
    _sk_btn(parent=root, position=(155, 17), size=(120, 45), label='Remove', color=(0.42, 0.16, 0.18), on_activate_call=remove_message)
    _sk_btn(parent=root, position=(295, 17), size=(120, 45), label='Close', color=(0.2, 0.2, 0.24), on_activate_call=lambda: bui.containerwidget(edit=root, transition='out_scale'))
    rebuild()

def _sb_extra_copy_chat_line(window, line):
    try:
        copy_method = getattr(window, '_copy_msg', None)
        if callable(copy_method):
            copy_method(line)
            return
    except Exception:
        pass
    try:
        clipboard = getattr(bui, 'clipboard_set', None)
        if callable(clipboard):
            clipboard(str(line))
            push('Chat message copied', color=(0.3, 1.0, 0.5))
        else:
            push('Copy is not supported by this game build', color=(1, 0.6, 0.2))
    except Exception:
        pass

def _sb_extra_riplay_step(window, direction=0):
    try:
        getter = getattr(bs, 'get_chat_messages', None)
        messages = [str(item) for item in getter() or []] if callable(getter) else []
        if not messages:
            push('Empty chat', color=(1, 0.55, 0.2))
            bui.getsound('block').play()
            window._sb_riplay_index = 0
            return
        if not getattr(window, '_sb_riplay_started', False):
            old_text = ''
            try:
                old_text = str(bui.textwidget(query=window._text_field))
            except Exception:
                pass
            window._sb_riplay_old_text = old_text
            window._sb_riplay_index = len(messages) if direction == 0 else -1
            window._sb_riplay_started = True
        index = (window._sb_riplay_index + (1 if direction else -1)) % len(messages)
        window._sb_riplay_index = index
        selected = messages[index]
        try:
            text = selected.split(': ', 1)[1]
        except Exception:
            text = selected
        try:
            bui.textwidget(edit=window._text_field, text=text)
        except Exception:
            pass
        column = getattr(window, '_columnwidget', None)
        if column is not None:
            try:
                for child in column.get_children():
                    child.delete()
                for i, line in enumerate(messages):
                    label = _sk_txt(parent=column, text=line, h_align='left', v_align='center', size=(900, 22), scale=0.55, color=(0.0, 0.8, 0.25) if i == index else (1, 1, 1), position=(-0.6, 0), selectable=True, autoselect=True, click_activate=True, maxwidth=getattr(window, '_scroll_width', 900) * 0.94, shadow=0.3, flatness=1.0)
                    bui.textwidget(edit=label, on_activate_call=lambda m=line: _sb_extra_copy_chat_line(window, m))
                bui.columnwidget(edit=column, visible_child=label if messages else None)
            except Exception:
                pass
        bui.getsound('deek').play()
    except Exception as exc:
        push('Riplay error: ' + str(exc)[:70], color=(1, 0.3, 0.3))

def _sb_extra_add_party_controls(window):
    if getattr(window, '_sb_fixf_controls_added', False):
        return
    window._sb_fixf_controls_added = True
    root = window._root_widget
    width = window._width
    height = window._height
    bui.buttonwidget(parent=root, position=(width - 180, height - 52), size=(150, 42), scale=0.72, label='Quick Chat', button_type='square', color=(0.0, 0.22, 0.38), textcolor=(1, 1, 1), on_activate_call=lambda: _sb_extra_quick_chat_open(window))
    for idx, direction in enumerate((0, 1)):
        bui.buttonwidget(parent=root, size=(30, 30), scale=0.8, label='↑' if idx == 0 else '↓', button_type='square', enable_sound=False, position=(8, 75 - idx * 38), color=(0.08, 0.25, 0.34), textcolor=(1, 1, 1), on_activate_call=lambda d=direction: _sb_extra_riplay_step(window, d))

def _sb_extra_load_servers():
    values = _sb_extra_load_json(_SB_EXTRA_SERVERS_FILE, [])
    if not isinstance(values, list):
        return []
    result = []
    for item in values[-3:]:
        if isinstance(item, dict) and item.get('ip') and isinstance(item.get('port', 43210), int):
            result.append({'name': str(item.get('name', item['ip']))[:40], 'ip': str(item['ip']), 'port': int(item.get('port', 43210))})
    return result

def _sb_extra_save_servers():
    _sb_extra_save_json(_SB_EXTRA_SERVERS_FILE, _sb_extra_recent_servers[-3:])

def _sb_extra_server_check_status():
    global _sb_extra_recent_servers
    try:
        info = bs.get_connection_to_host_info()
        if isinstance(info, dict) and info:
            name = info.get('name')
            if not name:
                teck(1.0, _sb_extra_server_check_status)
                return
            item = {'name': str(name), 'ip': str(_sb_extra_current_server_ip), 'port': int(_sb_extra_current_server_port)}
            _sb_extra_recent_servers = [old for old in _sb_extra_recent_servers if not (old['ip'] == item['ip'] and old['port'] == item['port'])]
            _sb_extra_recent_servers.append(item)
            _sb_extra_recent_servers = _sb_extra_recent_servers[-3:]
            _sb_extra_save_servers()
    except Exception as exc:
        print('StudioBon FIXF server history:', exc)

def _sb_extra_connect_to_party(address, port=43210, print_progress=False):
    global _sb_extra_current_server_ip, _sb_extra_current_server_port
    try:
        info = bs.get_connection_to_host_info()
        if info:
            bs.disconnect_from_host()
    except Exception:
        pass
    _sb_extra_current_server_ip = str(address)
    _sb_extra_current_server_port = int(port)
    result = _sb_extra_switch_orig_connect(address, port, print_progress)
    teck(1.0, _sb_extra_server_check_status)
    return result

def _sb_extra_public_servers(window=None):
    try:
        from bauiv1lib.gather import GatherWindow
        if window is None:
            window = bui.app.ui_v1.get_main_window()
        if window is not None:
            if not isinstance(window, GatherWindow) and window.main_window_has_control():
                window.main_window_replace(lambda: GatherWindow())
        else:
            bui.app.ui_v1.set_main_window(GatherWindow(), is_top_level=True, back_state=None, suppress_warning=True)
    except Exception as exc:
        push('Server list error: ' + str(exc)[:70], color=(1, 0.3, 0.3))

def _sb_extra_refresh_in_game(original):

    def wrapped(self, *args, **kwargs):
        result = original(self, *args, **kwargs)
        try:
            ui_scale = bui.app.ui_v1.uiscale
            bui.containerwidget(edit=self._root_widget, size=(self._width * 2, self._height), scale=2.15 if ui_scale is bui.UIScale.SMALL else 1.6 if ui_scale is bui.UIScale.MEDIUM else 1.0)
            x = 255
            y = self._height - 60.0
            info_text = 'IP: %s  PORT: %s' % (_sb_extra_current_server_ip, _sb_extra_current_server_port)
            _sk_txt(parent=self._root_widget, text=info_text, position=(x - self._button_width / 2 + 130, y + 60), h_align='center', v_align='center', size=(20, 60), scale=0.6)
            bui.buttonwidget(parent=self._root_widget, position=(x + self._button_width - 10, y + 80), size=(self._button_width / 4, self._button_height / 2), scale=1.0, label='~~~', color=(0.8, 0.45, 1), autoselect=self._use_autoselect, on_activate_call=lambda: _sb_extra_public_servers(self))
            for server in _sb_extra_recent_servers:
                bui.buttonwidget(parent=self._root_widget, position=(x - self._button_width / 2 + self._button_width + 20, y), size=(self._button_width, self._button_height), scale=1.0, label=server['name'][:22], color=(0.8, 0.0, 1.0), autoselect=self._use_autoselect, on_activate_call=lambda ip=server['ip'], prt=server['port']: bs.connect_to_party(ip, prt))
                y -= 50
        except Exception as exc:
            print('StudioBon FIXF Server Switcher UI:', exc)
        return result
    return wrapped

def _sb_extra_install_server_switcher():
    global _sb_extra_switch_orig_connect, _sb_extra_switch_orig_refresh
    try:
        _sb_extra_recent_servers[:] = _sb_extra_load_servers()
        if not getattr(bs.connect_to_party, '_sb_fixf_server_switcher', False):
            _sb_extra_switch_orig_connect = bs.connect_to_party

            def connect_wrapper(address, port=43210, print_progress=False):
                return _sb_extra_connect_to_party(address, port, print_progress)
            connect_wrapper._sb_fixf_server_switcher = True
            bs.connect_to_party = connect_wrapper
        from bauiv1lib.ingamemenu import InGameMenuWindow
        current = InGameMenuWindow._refresh_in_game
        if not getattr(current, '_sb_fixf_server_switcher', False):
            _sb_extra_switch_orig_refresh = current
            wrapped = _sb_extra_refresh_in_game(current)
            wrapped._sb_fixf_server_switcher = True
            InGameMenuWindow._refresh_in_game = wrapped
    except Exception as exc:
        print('StudioBon FIXF Server Switcher install:', exc)
_sb_extra_install_server_switcher()
_BUTTON_CALLBACKS = {'ping': _on_ping_press, 'ip': _on_ip_press, 'fix': _on_fix_press, 'calc': lambda: _on_calc_press(_get_live_party_window()) if _get_live_party_window() is not None else None, 'bon': _on_timer_press, 'mlon': _on_mlon_press, 'radar': _open_studiobon_radar}
_orig_party_init = party.PartyWindow.__init__

def _add_party_buttons():
    window = _get_live_party_window()
    if window is None:
        return
    try:
        root = window._root_widget
        if not _widget_exists(root):
            return
        global _live_party_root, _live_party_dims
        _live_party_root = root
        _live_party_dims = (window._width, window._height)
        for key in ('ping', 'ip', 'calc', 'bon', 'mlon', 'fix', 'radar'):
            try:
                if _create_icon_button(key) is None:
                    raise RuntimeError("couldn't create button widget")
            except Exception as e:
                try:
                    push(f'StudioBon error: {e}', color=(1, 0.3, 0.3))
                except Exception:
                    pass
                print(f"StudioBon: couldn't add {key} button: {e}")
        try:
            _sb_extra_add_party_controls(window)
        except Exception as e:
            print(f'StudioBon FIXF: extra PartyWindow controls failed: {e}')
            try:
                push('StudioBon FIXF UI error: ' + str(e)[:70], color=(1, 0.3, 0.3))
            except Exception:
                pass
    except Exception as e:
        print(f'StudioBon: party button setup failed: {e}')

def _patched_party_init(self, *args, **kwargs):
    _orig_party_init(self, *args, **kwargs)
    global _live_party_window_ref, _live_party_root, _live_party_dims
    _live_party_window_ref = weakref.ref(self)
    _live_party_root = self._root_widget
    _live_party_dims = (self._width, self._height)
    try:
        teck(0.05, _add_party_buttons)
    except Exception:
        _add_party_buttons()
party.PartyWindow.__init__ = _patched_party_init
_orig_party_on_chat_message = getattr(party.PartyWindow, 'on_chat_message', None)
_orig_party_add_msg = getattr(party.PartyWindow, '_add_msg', None)
_sb_incoming_dispatch_seen = {}

def _sb_dispatch_incoming(msg):
    try:
        key = str(msg)
        now = time.monotonic()
        previous = _sb_incoming_dispatch_seen.get(key, 0.0)
        if now - previous < 0.6:
            return
        _sb_incoming_dispatch_seen[key] = now
        for old_key, stamp in list(_sb_incoming_dispatch_seen.items()):
            if now - stamp > 5.0:
                _sb_incoming_dispatch_seen.pop(old_key, None)
    except Exception:
        key = None
    _sb_buy_poke()
    try:
        _sb_parse_server_ping_message(msg)
        _sb_auto_chat_handle_incoming(msg)
    except Exception:
        pass

def _sb_safe_convert_first_arg(args, kwargs):
    try:
        if args and isinstance(args[0], str):
            converted = list(args)
            converted[0] = _finglish_convert_text(args[0])
            return (tuple(converted), kwargs)
        for key in ('msg', 'message'):
            if key in kwargs and isinstance(kwargs[key], str):
                new_kwargs = dict(kwargs)
                new_kwargs[key] = _finglish_convert_text(kwargs[key])
                return (args, new_kwargs)
    except Exception:
        pass
    return (args, kwargs)

def _sb_first_text(args, kwargs):
    if args and isinstance(args[0], str):
        return args[0]
    for key in ('msg', 'message'):
        if isinstance(kwargs.get(key), str):
            return kwargs[key]
    return args[0] if args else None

def _patched_party_on_chat_message(self, *args, **kwargs):
    try:
        _sb_dispatch_incoming(_sb_first_text(args, kwargs))
    except Exception:
        pass
    if _orig_party_on_chat_message is not None:
        try:
            safe_args, safe_kwargs = _sb_safe_convert_first_arg(args, kwargs)
            return _orig_party_on_chat_message(self, *safe_args, **safe_kwargs)
        except Exception:
            return _orig_party_on_chat_message(self, *args, **kwargs)
    try:
        if not bui.app.config.resolve('Chat Muted'):
            safe_args, safe_kwargs = _sb_safe_convert_first_arg(args, kwargs)
            self._add_msg(*safe_args, **safe_kwargs)
    except Exception:
        pass
if _orig_party_on_chat_message is not None:
    party.PartyWindow.on_chat_message = _patched_party_on_chat_message
if _orig_party_add_msg is not None:

    def _patched_party_add_msg(self, *args, **kwargs):
        try:
            _sb_dispatch_incoming(_sb_first_text(args, kwargs))
        except Exception:
            pass
        try:
            safe_args, safe_kwargs = _sb_safe_convert_first_arg(args, kwargs)
            return _orig_party_add_msg(self, *safe_args, **safe_kwargs)
        except Exception:
            return _orig_party_add_msg(self, *args, **kwargs)
    party.PartyWindow._add_msg = _patched_party_add_msg
WATERMARK_TEXT = 'StudioBon-FIXE'

def _announce_loaded():
    try:
        push('@StudioBon on Telegram🤩', color=(0.3, 1, 0.3))
        teck(2.0, _announce_loaded_refresh)
    except Exception:
        pass

def _announce_loaded_refresh():
    try:
        push('@StudioBon on Telegram🤩', color=(0.3, 1, 0.3))
    except Exception:
        pass

# ba_meta export babase.Plugin
class StudioBon_Mod_v1(Plugin):

    def on_app_running(self) -> None:
        teck(1.5, _announce_loaded)
        teck(5.0, _sb_ads_resume)

    def has_settings_ui(self) -> bool:
        return True

    def show_settings_ui(self, source_widget) -> None:
        _open_settings_hub()

    def __del__(self):
        try:
            _ping_thread.stop()
        except Exception:
            pass
