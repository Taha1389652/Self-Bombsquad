# ba_meta require api 9
from __future__ import annotations
import math
import random
import babase
import bauiv1 as bui
import bascenev1 as bs
from bascenev1lib import maps
from typing import TYPE_CHECKING
from bascenev1lib.actor.zoomtext import ZoomText
from bascenev1lib.actor.playerspaz import PlayerSpaz
from bascenev1lib.actor.spaz import Spaz
from bascenev1lib.actor.flag import Flag
from bascenev1lib.gameutils import SharedObjects
if TYPE_CHECKING:
    from typing import Any, Sequence, Dict, Type, List, Optional, Union, Tuple



def _s(x) -> str:
    """Any text-ish value (str / babase.Lstr / other) -> plain string."""
    if isinstance(x, str):
        return x
    try:
        return x.evaluate()
    except Exception:
        return str(x)


def _tname(team) -> str:
    """Readable team name (team.name is an Lstr, not a str)."""
    return _s(team.name)


def _get_classic_ball_texture():
    # BombSquad only loads its own packaged textures, so the classic ball is
    # a clean white ball (custom PNG textures cannot be loaded).
    return bs.gettexture('white')


# ---------------------------------------------------------------------------
# Actors
# ---------------------------------------------------------------------------
class BallDiedMessage:
    def __init__(self, ball: Ball):
        self.ball = ball


class Ball(bs.Actor):
    def __init__(self, position: Sequence[float] = (0.0, 0.0, 0.0),
                 is_area_of_interest: bool = True):
        super().__init__()
        activity = self.getactivity()
        assert activity is not None
        assert isinstance(activity, SoccerGame)
        self.scale = 1
        self.mesh_scale = self.scale * 0.25
        self.gravity = 1.0
        shared = SharedObjects.get()
        ball_material = [shared.object_material, activity.ball_material]
        self.scored = False
        self.all_players_hitted: List[Player] = []
        self.all_players_touched: Dict[int, Player] = {}
        self.spawn_pos = (position[0], position[1] + 0.5, position[2])
        self.node = bs.newnode('prop', delegate=self, attrs={
            'mesh': activity.ball_model,
            'color_texture': activity.ball_tex,
            'body': 'sphere',
            'body_scale': self.scale,
            'mesh_scale': self.mesh_scale,
            'reflection': 'soft',
            'reflection_scale': [0.2],
            'shadow_size': 1.3,
            'is_area_of_interest': is_area_of_interest,
            'position': self.spawn_pos,
            'materials': ball_material,
            'gravity_scale': 0
        })
        bs.animate(self.node, 'mesh_scale',
                   {0: 0, 0.2: 0.33, 0.26: self.mesh_scale})

    def handlemessage(self, msg: Any) -> Any:
        if isinstance(msg, bs.DieMessage):
            if self.node:
                self.node.delete()
            activity = self.getactivity(doraise=False)
            if activity and not msg.immediate:
                activity.handlemessage(BallDiedMessage(self))
        elif isinstance(msg, bs.OutOfBoundsMessage):
            activity = self.getactivity(doraise=False)
            if activity is not None and activity.gk_mode:
                activity.handle_ball_wall_collide()
            if self.node:
                self.node.position = self.spawn_pos
        elif isinstance(msg, bs.HitMessage):
            assert self.node
            assert msg.force_direction is not None
            s_player = msg.get_source_player(Player)
            if s_player is not None:
                activity = self.getactivity(doraise=False)
                if activity:
                    if s_player in activity.players:
                        self.all_players_touched[s_player.team.id] = s_player
                        self.all_players_hitted.append(s_player)
                        activity.on_touch(s_player, True)
                        if activity.assistant_mode:
                            if activity.activated:
                                activity.left_right = 0
                                activity.up_down = 0
                            else:
                                activity.left_right = 1
                                activity.up_down = 1
                                activity.assistant_setup()
            self.node.handlemessage(
                'impulse',
                msg.pos[0], msg.pos[1], msg.pos[2],
                msg.velocity[0], msg.velocity[1], msg.velocity[2],
                1.0 * msg.magnitude,
                1.0 * msg.velocity_magnitude,
                msg.radius,
                0,
                msg.force_direction[0],
                msg.force_direction[1],
                msg.force_direction[2],
            )
        else:
            super().handlemessage(msg)


class Wall(bs.Actor):
    def __init__(self, position: Tuple[float, float, float] = (0, 0, 0),
                 scale: Tuple[int, int, int] = (10, 10, 10)):
        super().__init__()
        activity = self.getactivity()
        self.node = bs.newnode('region', attrs={
            'position': position,
            'scale': scale,
            'type': 'box',
            'materials': [activity.wall_material]
        })


class Dot(bs.Actor):
    def __init__(self, position: Tuple[float, float, float] = (0, 0, 0),
                 size: List[float] = [0.3],
                 color: Tuple[float, float, float] = (1, 0, 0)):
        super().__init__()
        self.node = bs.newnode('locator', attrs={
            'shape': 'circle',
            'color': color,
            'opacity': 1,
            'position': position,
            'size': size,
            'drawShadow': False
        })


class Text(bs.Actor):
    def __init__(self, text: str = '', scale: float = 1.0,
                 position: Tuple[float, float, float] = (0, 0, 0),
                 color: Tuple[float, float, float] = (1, 0, 0),
                 shadow: float = 1.0, h_align=None, v_attach=None,
                 in_world=True):
        super().__init__()
        self.node = bs.newnode('text', attrs={
            'text': text,
            'color': color,
            'opacity': 1,
            'position': position,
            'scale': scale,
            'in_world': in_world,
            'shadow': shadow
        })
        if h_align is not None:
            self.node.h_align = h_align
        if v_attach is not None:
            self.node.v_attach = v_attach

    def delete(self) -> None:
        self.node.delete()


class Player(bs.Player['Team']):
    pass


class Team(bs.Team[Player]):
    def __init__(self) -> None:
        self.score = 0


# ---------------------------------------------------------------------------
# Console-style broadcast UI (rounded shapes built from image nodes)
# ---------------------------------------------------------------------------
_ATT = {
    'topLeft': ('left', 'top'),
    'topCenter': ('center', 'top'),
    'bottomCenter': ('center', 'bottom'),
    'topRight': ('right', 'top'),
}
_TK: dict = {}   # (TimeType is not available in this API build)


class _UI:
    """A group of HUD nodes that fade / slide in and out together."""

    def __init__(self) -> None:
        self.items: list = []    # (node, opacity, (x, y))

    def img(self, attach, x, y, w, h, color, tex='white', opacity=1.0):
        n = bs.newnode('image', attrs={
            'texture': bs.gettexture(tex), 'absolute_scale': True,
            'attach': attach, 'position': (x, y), 'scale': (w, h),
            'color': tuple(color)[:3], 'opacity': 0.0})
        self.items.append((n, opacity, (x, y)))
        return n

    def rrect(self, attach, x, y, w, h, r, color, opacity=1.0) -> None:
        """Rounded rectangle (x, y = centre). r = h/2 gives a pill."""
        r = max(1.0, min(r, w / 2.0, h / 2.0))
        d = 2 * r / 0.97
        if w - 2 * r > 0.5:
            self.img(attach, x, y, w - 2 * r, h, color, 'white', opacity)
        if h - 2 * r > 0.5:
            for sx in (-1, 1):
                self.img(attach, x + sx * (w / 2 - r / 2), y, r, h - 2 * r,
                         color, 'white', opacity)
        for sx in (-1, 1):
            for sy in (-1, 1):
                self.img(attach, x + sx * (w / 2 - r), y + sy * (h / 2 - r),
                         d, d, color, 'circle', opacity)

    def text(self, attach, x, y, text, color=(1, 1, 1), scale=0.8,
             align='center', maxwidth=None, shadow=0.5, opacity=1.0):
        hh, vv = _ATT[attach]
        attrs = {
            'v_attach': vv, 'h_attach': hh, 'h_align': align,
            'v_align': 'center', 'color': tuple(color)[:3], 'flatness': 0.6,
            'shadow': shadow, 'position': (x, y), 'scale': scale,
            'text': _s(text), 'opacity': 0.0}
        if maxwidth:
            attrs['maxwidth'] = maxwidth
        n = bs.newnode('text', attrs=attrs)
        self.items.append((n, opacity, (x, y)))
        return n

    def show(self, dur: float = 0.25, slide: float = 0.0) -> None:
        for n, op, (x, y) in self.items:
            try:
                bs.animate(n, 'opacity', {0.0: 0.0, dur: op}, **_TK)
                if slide:
                    bs.animate_array(n, 'position', 2, {
                        0.0: (x, y + slide), dur: (x, y)}, **_TK)
            except Exception:
                pass

    def hide(self, dur: float = 0.3) -> None:
        for n, op, _p in self.items:
            try:
                bs.animate(n, 'opacity', {0.0: op, dur: 0.0}, **_TK)
            except Exception:
                pass
        items = self.items
        self.items = []

        def _kill():
            for n, _o, _p in items:
                try:
                    n.delete()
                except Exception:
                    pass
        bs.timer(dur + 0.05, _kill)

    def delete(self) -> None:
        for n, _o, _p in self.items:
            try:
                n.delete()
            except Exception:
                pass
        self.items = []


class _NodeRef:
    """Tiny holder so old code can keep using `.node.text` / `.node.color`."""

    def __init__(self, node) -> None:
        self.node = node


class _Broadcast:
    """Top-left scoreboard, event banners, ball-holder chip and stats card."""

    NAVY = (0.03, 0.04, 0.10)

    def __init__(self, act: 'SoccerGame') -> None:
        self.act = act
        self.panel: Optional[_UI] = None
        self.event: Optional[_UI] = None
        self.chip: Optional[_UI] = None
        self.stats: Optional[_UI] = None
        self._t_event = self._t_chip = self._t_stats = None
        self.info: Optional[_UI] = None
        self.mini: Optional[_UI] = None
        self._mm: dict = {}
        self._mm_ball = None
        self._mm_timer = None
        self._goal_nodes: list = []
        self._top_nodes: list = []
        self.clock = self.score = self.half = None

    # --- persistent top-left panel ---
    def build_panel(self) -> None:
        a = self.act
        t1, t2 = a.teams[0], a.teams[1]
        cx = 360
        ui = _UI()
        self.panel = ui
        ui.rrect('topLeft', cx, -22, 98, 22, 8, (0.85, 0.9, 1.0), 0.45)
        ui.rrect('topLeft', cx, -22, 94, 18, 7, (0.07, 0.12, 0.40))
        self.clock = ui.text('topLeft', cx, -22, '00:00', (1, 1, 1), 0.6)
        ui.rrect('topLeft', cx, -54, 408, 42, 15, (0.9, 0.93, 1.0), 0.55)
        ui.rrect('topLeft', cx, -54, 404, 38, 13, self.NAVY)
        ui.rrect('topLeft', cx - 189, -54, 6, 24, 3, tuple(t1.color))
        ui.rrect('topLeft', cx + 189, -54, 6, 24, 3, tuple(t2.color))
        ui.rrect('topLeft', cx, -54, 94, 32, 11, (1, 1, 1))
        self.score = ui.text('topLeft', cx, -54, '0 : 0', (0.03, 0.03, 0.1), 1.0)
        ui.text('topLeft', cx - 122, -54, _tname(t1), (1, 1, 1), 0.75, maxwidth=118)
        ui.text('topLeft', cx + 122, -54, _tname(t2), (1, 1, 1), 0.75, maxwidth=118)
        ui.rrect('topLeft', cx, -88, 96, 22, 11, (0.85, 0.1, 0.12))
        ui.img('topLeft', cx - 32, -88, 7, 7, (1, 1, 1), 'circle')
        ui.text('topLeft', cx + 4, -88, 'RANKED', (1, 1, 1), 0.45)
        self.half = ui.text('topLeft', cx + 78, -88, '', (0.8, 0.83, 0.92), 0.5)
        ui.show(0.5)

    def set_clock(self, text: str) -> None:
        try:
            if self.clock is not None:
                self.clock.text = text
        except Exception:
            pass

    def set_score(self, a: int, b: int) -> None:
        try:
            if self.score is not None:
                self.score.text = f'{a} : {b}'
        except Exception:
            pass

    def set_half(self, a: int, b: int) -> None:
        try:
            if self.half is not None:
                self.half.text = f'({a}:{b})'
        except Exception:
            pass

    # --- event banner (GOAL / SAVE / SHOT / PASS ...) ---
    def show_event(self, kind: str, title: str, sub: str = '',
                   color=(1, 1, 1), dur: float = 2.8) -> None:
        if self.event is not None:
            self.event.delete()
        ui = _UI()
        self.event = ui
        title = _s(title)
        w = min(660.0, max(270.0, 150 + 10.5 * len(title)))
        h = 52.0 if sub else 40.0
        y = -108
        ui.rrect('topCenter', 0, y, w + 4, h + 4, (h + 4) / 2, color, 0.95)
        ui.rrect('topCenter', 0, y, w, h, h / 2, self.NAVY, 0.94)
        tagw = max(70.0, 22 + 8.2 * len(kind))
        tx = -w / 2 + h / 2 - 2 + tagw / 2
        ui.rrect('topCenter', tx, y, tagw, 24, 12, color)
        ui.text('topCenter', tx, y, kind, (1, 1, 1), 0.52, shadow=0.8)
        left = tx + tagw / 2 + 10
        right = w / 2 - h / 2 + 4
        mid = (left + right) / 2
        if sub:
            ui.text('topCenter', mid, y + 9, title, (1, 1, 1), 0.82,
                    maxwidth=right - left)
            ui.text('topCenter', mid, y - 12, sub, (0.78, 0.83, 0.93), 0.46,
                    maxwidth=right - left)
        else:
            ui.text('topCenter', mid, y, title, (1, 1, 1), 0.82,
                    maxwidth=right - left)
        ui.show(0.25, slide=14)

        def _end():
            if self.event is ui:
                ui.hide(0.35)
                self.event = None
        self._t_event = bs.Timer(dur, _end)

    # --- "who has the ball" chip ---
    def show_chip(self, name: str, color) -> None:
        """Fixed-size 'BALL  name' chip; built once, then only edited."""
        ui = self.chip
        if ui is None:
            ui = _UI()
            self.chip = ui
            w, y = 250.0, -26
            ui.rrect('topCenter', 0, y, w + 3, 27, 13.5, (0.9, 0.93, 1.0), 0.5)
            ui.rrect('topCenter', 0, y, w, 24, 12, self.NAVY, 0.92)
            self._chip_dot = ui.img('topCenter', -w / 2 + 16, y, 14, 14,
                                    color, 'circle')
            ui.text('topCenter', -w / 2 + 32, y, 'BALL', (0.65, 0.72, 0.9),
                    0.42, align='left')
            self._chip_name = ui.text('topCenter', -w / 2 + 70, y, name,
                                      (1, 1, 1), 0.62, align='left',
                                      maxwidth=w - 84)
            ui.show(0.15)
        else:
            try:
                self._chip_name.text = str(name)
                self._chip_dot.color = tuple(color)[:3]
            except Exception:
                pass

        def _end():
            if self.chip is ui:
                ui.hide(0.4)
                self.chip = None
        self._t_chip = bs.Timer(4.0, _end)

    # --- console-style mini map (bottom centre) ---
    MM_W, MM_H, MM_Y = 250.0, 104.0, 70.0
    MM_XR, MM_ZR = 11.2, 5.6

    def build_minimap(self) -> None:
        act = self.act
        ui = _UI()
        self.mini = ui
        W, H, y = self.MM_W, self.MM_H, self.MM_Y
        sx, sz = W / (2 * self.MM_XR), H / (2 * self.MM_ZR)
        self._sx, self._sz = sx, sz
        ui.rrect('bottomCenter', 0, y, W + 22, H + 22, 18, (0.9, 0.93, 1.0), 0.5)
        ui.rrect('bottomCenter', 0, y, W + 18, H + 18, 16, self.NAVY, 0.92)
        ui.rrect('bottomCenter', 0, y, W, H, 8, (0.09, 0.42, 0.13))
        white = (1, 1, 1)

        def hl(x0, x1, z):
            ui.img('bottomCenter', (x0 + x1) / 2 * sx, y - z * sz,
                   abs(x1 - x0) * sx + 1.4, 1.4, white, 'white', 0.8)

        def vl(x, z0, z1):
            ui.img('bottomCenter', x * sx, y - (z0 + z1) / 2 * sz, 1.4,
                   abs(z1 - z0) * sz + 1.4, white, 'white', 0.8)

        L, Wz = 8.45, 5.3
        hl(-L, L, -Wz)
        hl(-L, L, Wz)
        vl(-L, -Wz, Wz)
        vl(L, -Wz, Wz)
        vl(0, -Wz, Wz)
        ui.img('bottomCenter', 0, y, 3.0 * sx, 3.0 * sz, white,
               'circleOutline', 0.8)
        for sgn in (-1, 1):
            front, back = sgn * L, sgn * (L - 3.0)
            vl(back, -3.8, 3.8)
            hl(front, back, -3.8)
            hl(front, back, 3.8)
        # goals coloured by the team that DEFENDS them
        for t in (0, 1):
            gx = act._goal_x.get(t)
            if gx is None or len(act.teams) < 2:
                continue
            col = tuple(act.teams[1 - t].color)
            sg = 1 if gx > 0 else -1
            ui.rrect('bottomCenter', gx * sx + sg * 3, y, 6, 3.0 * sz + 2, 3, col)
        ui.show(0.5)
        self._mm_timer = bs.Timer(0.04, self.update_minimap, repeat=True)

    def _mm_img(self, size, color, op=1.0):
        return bs.newnode('image', attrs={
            'texture': bs.gettexture('circle'), 'absolute_scale': True,
            'attach': 'bottomCenter', 'position': (0, 0),
            'scale': (size, size), 'color': tuple(color)[:3], 'opacity': op})

    def update_minimap(self) -> None:
        act = self.act
        if act._dying() or self.mini is None:
            self._mm_timer = None
            return
        XR, ZR, y = self.MM_XR, self.MM_ZR, self.MM_Y
        sx, sz = self._sx, self._sz
        seen = set()
        for p in list(act.players):
            try:
                actor = p.actor
                node = actor.node if actor is not None else None
                if node is None or not node.exists():
                    continue
                pos = node.position
                col = tuple(p.team.color)
            except Exception:
                continue
            k = id(p)
            seen.add(k)
            ent = self._mm.get(k)
            if ent is None:
                ent = (self._mm_img(11, (1, 1, 1), 0.95), self._mm_img(8, col))
                self._mm[k] = ent
            xx = max(-XR, min(XR, pos[0])) * sx
            yy = y - max(-ZR, min(ZR, pos[2])) * sz
            try:
                ent[0].position = (xx, yy)
                ent[1].position = (xx, yy)
                ent[1].color = col[:3]
            except Exception:
                pass
        for k in list(self._mm.keys()):
            if k not in seen:
                for n in self._mm.pop(k):
                    try:
                        n.delete()
                    except Exception:
                        pass
        # ball
        if self._mm_ball is None:
            self._mm_ball = (self._mm_img(10, (0.05, 0.05, 0.05), 0.95),
                             self._mm_img(7, (1, 1, 1)))
        ball = act.ball
        try:
            if ball is not None and ball.node and ball.node.exists():
                bp = ball.node.position
                bx = max(-XR, min(XR, bp[0])) * sx
                by = y - max(-ZR, min(ZR, bp[2])) * sz
                for n in self._mm_ball:
                    n.position = (bx, by)
                    n.opacity = 1.0
            else:
                for n in self._mm_ball:
                    n.opacity = 0.0
        except Exception:
            pass

    # --- bottom stats card ("SHOTS 8 ▬▬▬ 14") ---
    def show_stats(self, kind: str, a: float, b: float, dur: float = 6.0,
                   percent: bool = False) -> None:
        act = self.act
        if len(act.teams) < 2:
            return
        if self.stats is not None:
            self.stats.delete()
        t1, t2 = act.teams[0], act.teams[1]
        ui = _UI()
        self.stats = ui
        red = (0.9, 0.12, 0.12)
        y = 172
        ui.rrect('bottomCenter', 0, y + 33, 150, 26, 10, red, 0.9)
        ui.rrect('bottomCenter', 0, y + 33, 146, 22, 8, self.NAVY, 1.0)
        ui.text('bottomCenter', 0, y + 33, kind, (1, 1, 1), 0.55)
        ui.rrect('bottomCenter', 0, y, 604, 48, 24, red, 0.9)
        ui.rrect('bottomCenter', 0, y, 600, 44, 22, self.NAVY, 0.97)
        ui.rrect('bottomCenter', -272, y + 3, 6, 26, 3, tuple(t1.color))
        ui.rrect('bottomCenter', 272, y + 3, 6, 26, 3, tuple(t2.color))
        ui.text('bottomCenter', -246, y + 3, _tname(t1), (1, 1, 1), 0.85,
                align='left', maxwidth=120)
        ui.text('bottomCenter', 246, y + 3, _tname(t2), (1, 1, 1), 0.85,
                align='right', maxwidth=120)
        fa = f'{int(round(a))}%' if percent else str(int(round(a)))
        fb = f'{int(round(b))}%' if percent else str(int(round(b)))
        ui.text('bottomCenter', -118, y + 8, fa, (1, 1, 1), 0.85)
        ui.text('bottomCenter', 118, y + 8, fb, (1, 1, 1), 0.85)
        total = max(1e-6, a + b)
        share = 0.5 if (a + b) <= 0 else a / total
        bw, bh, by = 190.0, 8.0, y - 11
        ui.rrect('bottomCenter', 0, by, bw, bh, 4, (0.22, 0.24, 0.3))
        wl = max(0.0, min(bw, bw * share))
        if wl >= 8:
            ui.rrect('bottomCenter', -bw / 2 + wl / 2, by, wl, bh, 4,
                     tuple(t1.color))
        wr = bw - wl
        if wr >= 8:
            ui.rrect('bottomCenter', bw / 2 - wr / 2, by, wr, bh, 4,
                     tuple(t2.color))
        ui.show(0.3, slide=-14)

        def _end():
            if self.stats is ui:
                ui.hide(0.4)
                self.stats = None
        self._t_stats = bs.Timer(dur, _end)


# ---------------------------------------------------------------------------
# Game
# ---------------------------------------------------------------------------
PITCH_HALF_WIDTH = 6.8                # half width of the drawn pitch (z axis)
WALL_X, WALL_Y, WALL_Z, WALL_SIZE = 6.2, 1.9, -6.2, 2.7   # wall board panels (tweak if needed)
PLATFORM_POS = (0.0, 1.5, -5.9)          # referee platform (x, y, z), above the touchline


# ba_meta export bascenev1.GameActivity
class SoccerGame(bs.TeamGameActivity[Player, Team]):

    name = 'Soccer'
    description = "Hit the ball towards the goal to score."
    gk_easy, gk_medium, gk_hard = 300, 350, 380
    available_settings = [
        bs.IntSetting('Target Score', min_value=1, default=10, increment=1),
        bs.IntChoiceSetting('Game Time', choices=[
            ('None', 0),
            ('1 Minute', 60),
            ('2 Minutes', 120),
            ('5 Minutes', 300),
            ('10 Minutes', 600),
            ('15 Minutes', 900),
            ('20 Minutes', 1200)
        ], default=900),
        bs.FloatChoiceSetting('Respawn Times', choices=[
            ('Shorter', 0.1),
            ('Short', 0.5),
            ('Normal', 1.0),
            ('Long', 2.0),
            ('Longer', 4.0)
        ], default=0.1),
        bs.IntChoiceSetting('GK Practice Mode', choices=[
            ('Disabled', 0),
            ('Beginner', gk_easy),
            ('Amatuer', gk_medium),
            ('Intermediate', gk_hard),
        ], default=0),
        bs.IntChoiceSetting('Ball Texture', choices=[
            ('Blue Stripes', 1),
            ('Orange Stripes', 2),
            ('Yellow Stripes', 3),
            ('Black&White Stripes', 4),
            ('touchArrowsActions Texture', 5),
            ('Green Stripes', 6),
            ('Red Stripes', 7),
            ('Classic White', 8),
        ], default=8),
        bs.BoolSetting('Epic SlowMotion', True),
        bs.BoolSetting('Map Limits (Invisible Walls)', False),
        bs.BoolSetting('Invincible Players', True),
        bs.BoolSetting('Icy Ground', False),
        bs.BoolSetting('Assisted Ball', False),
        bs.BoolSetting('Referee', True),
        bs.BoolSetting('Stadium Screen', True),
        bs.BoolSetting('Mini Map', True),
        bs.BoolSetting('Football Clock (0-90)', True),
        bs.BoolSetting('Ball Trail', True),
        bs.BoolSetting('Broadcast Events', True),
    ]
    default_music = bs.MusicType.HOCKEY

    @classmethod
    def supports_session_type(cls, sessiontype: Type[bs.Session]) -> bool:
        return issubclass(sessiontype, bs.DualTeamSession)

    @classmethod
    def get_supported_maps(cls, sessiontype: Type[bs.Session]) -> List[str]:
        return ['Soccer Stadium']

    def __init__(self, settings: dict):
        super().__init__(settings)
        shared = SharedObjects.get()

        self.gk_mode = int(settings['GK Practice Mode'])
        self.gk_level = {0: None, self.gk_easy: 'Easy ★',
                         self.gk_medium: 'Medium ★★',
                         self.gk_hard: 'Hard ★★★'}[self.gk_mode]
        self.assistant_mode = bool(settings['Assisted Ball'])
        self.limited_map = bool(settings['Map Limits (Invisible Walls)'])
        self.invincible_mode = bool(settings['Invincible Players'])
        self.icy_ground = bool(settings['Icy Ground'])
        self.slow_motion = bool(settings['Epic SlowMotion'])
        self.score_to_win = int(settings['Target Score'])
        self.time_limit = float(settings['Game Time'])
        self.referee_enabled = bool(settings['Referee'])
        self.stadium_screen = bool(settings['Stadium Screen'])
        self.mini_map = bool(settings['Mini Map'])
        self.football_clock = bool(settings['Football Clock (0-90)'])
        self.ball_trail = bool(settings['Ball Trail'])
        self.broadcast_events = bool(settings['Broadcast Events'])

        # match / broadcast state
        self._ui: Optional[_Broadcast] = None
        self._mezo_player_stats: Dict[int, dict] = {}
        self._screen_actors: list = []
        self._goal_log: List[str] = []
        self._goal_x: Dict[int, float] = {}
        self._holder: Optional[Player] = None
        self._team_touch = {0: 0, 1: 0}
        self._team_shots = {0: 0, 1: 0}
        self._team_saves = {0: 0, 1: 0}
        self._ball_vel = (0.0, 0.0, 0.0)
        self._last_touch_t = -99.0
        self._last_touch_pid = None
        self._last_eval_t = -99.0
        self._trail_n = 0
        self._last_shot: Tuple[int, float] = (-1, -99.0)
        self._t_poss = self._t_shot = self._t_save = -99.0
        self._stats_idx = 0
        self._half_done = False
        self._started_once = False
        self._referee: Optional[Spaz] = None
        self._referee_timer: Optional[bs.Timer] = None
        self._referee_respawning = False
        self._platform = None
        self._decor: list = []
        self._wall_goal_nodes: list = []
        self._wall_top_nodes: list = []
        self._scr_t1 = self._scr_t2 = self._scr_s1 = self._scr_s2 = None
        self._scr_clock = self._scr_log = self._scr_top = None
        self._clock_timer = None
        self._stats_timer = None
        self._custom_time_start = 0.0
        self._custom_time_end = 0.0
        self._custom_time_end_timer: Optional[bs.Timer] = None

        self.cheer_sound = bui.getsound('cheer')
        self.chant_sound = bui.getsound('crowdChant')
        self.foghorn_sound = bui.getsound('foghorn')
        self.swipsound = bui.getsound('swip')
        self.whistle_sound = bui.getsound('refWhistle')
        self.ball_textures = {
            1: bs.gettexture('ouyaUButton'),
            2: bs.gettexture('ouyaIcon'),
            3: bs.gettexture('ouyaYButton'),
            4: bs.gettexture('smoke'),
            5: bs.gettexture('touchArrowsActions'),
            6: bs.gettexture('ouyaOButton'),
            7: bs.gettexture('ouyaAButton'),
            8: _get_classic_ball_texture(),
        }
        self.ball_tex = self.ball_textures[int(settings['Ball Texture'])]
        self.ball_model = bs.getmesh('shield')
        self.ball_sound = bs.getsound('footImpact01')
        self.ball_material = bs.Material()
        self.ball_material.add_actions(
            actions=(('modify_part_collision', 'friction', 0.5)))
        self.ball_material.add_actions(
            conditions=('they_have_material', shared.pickup_material),
            actions=('modify_part_collision', 'collide', True))
        self.ball_material.add_actions(
            conditions=(('we_are_younger_than', 100), 'and',
                        ('they_have_material', shared.object_material)),
            actions=('modify_node_collision', 'collide', True))
        self.ball_material.add_actions(
            conditions=('they_have_material', shared.player_material),
            actions=(('call', 'at_connect', self.handle_ball_player_collide)))
        self.score_region_material = bs.Material()
        self.score_region_material.add_actions(
            conditions=('they_have_material', self.ball_material),
            actions=(('modify_part_collision', 'collide', True),
                     ('modify_part_collision', 'physical', False),
                     ('call', 'at_connect',
                      self.handle_score_gk_mode if self.gk_mode
                      else self.handle_score)))
        self.wall_material = bs.Material()
        self.wall_material.add_actions(
            conditions=('they_have_material', self.ball_material),
            actions=(('modify_part_collision', 'collide', True),
                     ('call', 'at_connect', self.handle_ball_wall_collide)))
        self.item_material = bs.Material()
        self.item_material.add_actions(
            actions=(('modify_part_collision', 'collide', True),
                     ('modify_part_collision', 'physical', True)))

        self.score_regions: Optional[List[bs.NodeActor]] = []
        self.ball_spawn_pos: Optional[Sequence[float]] = None
        self.ball: Optional[Ball] = None
        self.scoreboard = None

        self.bsd = 3.0
        self.gmbsd = 0.5
        self.gd = "Hit The Ball Towards The Goal To Score."
        self.gmgd = f"Save Your Goal « LEVEL : {self.gk_level} »"
        self.activated = False
        self.left_right, self.up_down = 1, 1
        if self.gk_mode:
            self.tips = [bs.GameTip(
                'Shoot The Ball Towards Purple Lines So You Score.',
                icon=bs.gettexture('neoSpazIcon'),
                sound=bs.getsound('ding'))]

    # ------------------------------------------------------------------
    def on_begin(self) -> None:
        super().on_begin()
        self.team1 = self.teams[0]
        self.team2 = self.teams[1]

        goal1 = Wall(self.map.defs.boxes['goal1'][0:3],
                     self.map.defs.boxes['goal1'][6:9])
        goal2 = Wall(self.map.defs.boxes['goal2'][0:3],
                     self.map.defs.boxes['goal2'][6:9])
        goal1.node.materials = [self.score_region_material]
        goal2.node.materials = [self.score_region_material]
        self.score_regions.append(bs.NodeActor(goal1.node))
        self.score_regions.append(bs.NodeActor(goal2.node))
        # Team 0 scores in goal1, team 1 in goal2 (so team t attacks goal_x[t]).
        self._goal_x = {0: float(self.map.defs.boxes['goal1'][0]),
                        1: float(self.map.defs.boxes['goal2'][0])}
        bs.getsound('crowdChant').play()
        self.map_highlights()
        if not self.gk_mode and len(self.teams) >= 2:
            self._ui = _Broadcast(self)
            self._ui.build_panel()
        self._setup_clock()
        self._build_wall_panels()
        if self._ui is not None and self.mini_map:
            self._ui.build_minimap()
        self._spawn_decor()
        self._spawn_referee()
        self.ball_spawn_pos = self.map.get_flag_position(None)

        if self.gk_mode:
            self.gk_setup()
        else:
            self.update_scoreboard()
            self.spawn_ball()
            self._stats_timer = bs.Timer(50.0, self._periodic_stats,
                                             repeat=True)

    def on_transition_in(self) -> None:
        super().on_transition_in()
        shared = SharedObjects.get()
        if hasattr(self.map, 'node') and self.map.node:
            self.map.node.materials = [shared.footing_material]
        # Lighting is left exactly as the map defines it (no tint/vignette).
        bs.getactivity().globalsnode.slow_motion = self.slow_motion
        self.map.is_hockey = bool(self.icy_ground)

    def spawn_player(self, player: Player) -> None:
        spaz = self.spawn_player_spaz(player)
        if self.invincible_mode:
            spaz.impact_scale = 0
        spaz.equip_boxing_gloves()
        spaz.bomb_count = 0
        spaz.connect_controls_to_player(enable_pickup=True, enable_bomb=False)
        return spaz

    def end_game(self) -> None:
        if self.has_ended():
            return
        results = bs.GameResults()
        for team in self.teams:
            results.set_team_score(team, team.score)
        self.end(results=results)

    def _dying(self) -> bool:
        """True once the activity is ending / leaving / expired, so that no
        timer callback touches dead scene objects (that caused the endless
        black screen when leaving the game)."""
        try:
            return bool(self.expired or self.has_ended() or
                        self.is_transitioning_out())
        except Exception:
            return True

    def _cancel_timers(self) -> None:
        self._referee_respawning = True      # never respawn the referee again
        self._clock_timer = None
        self._stats_timer = None
        self._referee_timer = None
        self._custom_time_end_timer = None
        if self._ui is not None:
            self._ui._mm_timer = None
            self._ui._t_event = self._ui._t_chip = self._ui._t_stats = None

    def on_transition_out(self) -> None:
        self._cancel_timers()
        if self._ui is not None:
            self._ui._mm_timer = None
        try:
            super().on_transition_out()
        except Exception:
            pass

    def on_expire(self) -> None:
        self._cancel_timers()
        self._referee = None
        self._decor = []
        self._screen_actors = []
        self._platform = None
        self._ui = None
        try:
            super().on_expire()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Match clock
    # ------------------------------------------------------------------
    def _football_minute(self) -> float:
        elapsed = max(0.0, bs.basetime() - self._custom_time_start)
        if self.time_limit > 0:
            return min(90.0, elapsed / self.time_limit * 90.0)
        return min(90.0, elapsed / 60.0)

    def _score_line(self) -> str:
        if len(self.teams) < 2:
            return ''
        return (f'{_tname(self.teams[0])}  {self.teams[0].score} - '
                f'{self.teams[1].score}  {_tname(self.teams[1])}')

    def _setup_clock(self) -> None:
        self._custom_time_start = bs.basetime()
        self._custom_time_end = self._custom_time_start + self.time_limit
        self._clock_timer = bs.Timer(0.05, self._update_clock, repeat=True)
        self._update_clock()

    def _clock_text(self) -> str:
        if self.football_clock or self.time_limit <= 0:
            fm = self._football_minute()
            mm = int(fm)
            return f'{mm:02d}:{int((fm - mm) * 60):02d}'
        remaining = max(0.0, self._custom_time_end - bs.basetime())
        minutes, seconds = divmod(int(remaining + 0.999), 60)
        return f'{minutes:02d}:{seconds:02d}'

    def _update_clock(self) -> None:
        if self.expired:
            self._clock_timer = None
            return
        # Match end is driven by the (real-time) clock, not a sim timer.
        if (self.time_limit > 0 and not self._dying() and
                bs.basetime() >= self._custom_time_end):
            self.end_game()
            return
        text = self._clock_text()
        if self._ui is not None:
            self._ui.set_clock(text)
        if self._scr_clock is not None:
            try:
                self._scr_clock.text = text
            except Exception:
                pass
        if (not self._half_done and self._ui is not None and
                self._football_minute() >= 45.0 and not self.has_ended()):
            self._half_done = True
            a, b = self.teams[0].score, self.teams[1].score
            self._ui.set_half(a, b)
            self._broadcast_event('HALF TIME', self._score_line(), '',
                                  (0.35, 0.65, 1.0), 4.0)
            self.whistle_sound.play()
            bs.timer(2.0, lambda: self._periodic_stats(0))

    def update_scoreboard(self) -> None:
        if self.gk_mode or len(self.teams) < 2:
            return
        a, b = self.teams[0].score, self.teams[1].score
        if self._ui is not None:
            self._ui.set_score(a, b)
        try:
            if self._scr_s1 is not None:
                self._scr_s1.text = str(a)
                self._scr_s2.text = str(b)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Broadcast events (touch / pass / steal / shot / save / goal)
    # ------------------------------------------------------------------
    def _broadcast_event(self, kind, title, sub='', color=(1, 1, 1),
                         dur=2.8) -> None:
        if (self._ui is not None and self.broadcast_events and
                not self._dying()):
            try:
                self._ui.show_event(kind, title, sub, color, dur)
            except Exception:
                pass

    def _minute_label(self) -> str:
        return f"{max(1, int(self._football_minute()))}'"

    def on_touch(self, player: Player, punch: bool) -> None:
        if self.gk_mode or self._ui is None or self._dying():
            return
        try:
            now = bs.basetime()
            # Holding / dribbling the ball makes contacts fire every frame.
            # Ignore repeats from the same player so we never rebuild UI
            # nodes dozens of times per second (that caused the jitter).
            pid = id(player)
            if (pid == self._last_touch_pid and
                    now - self._last_touch_t < 0.6 and not punch):
                return
            self._last_touch_pid = pid
            self._last_touch_t = now
            team = player.team
            tid = team.id
            name = player.getname()
            col = tuple(team.color)
            self._team_touch[tid] = self._team_touch.get(tid, 0) + 1

            # SAVE: defender stops a fast ball heading to his own goal.
            own = self._goal_x.get(1 - tid)
            v = self._ball_vel
            sp = math.hypot(v[0], v[2])
            if (own is not None and now - self._t_save > 1.5 and sp > 7.0 and
                    self._last_shot[0] == 1 - tid and
                    now - self._last_shot[1] < 3.5 and
                    v[0] * (1 if own > 0 else -1) > 5.0):
                self._t_save = now
                self._team_saves[tid] += 1
                self._broadcast_event('SAVE', name, f'Great save · {self._minute_label()}',
                                      col, 2.6)

            prev = self._holder
            self._holder = player
            if prev is not player or self._ui.chip is None:
                self._ui.show_chip(name, col)
            if (prev is not None and prev is not player and
                    now - self._t_poss > 2.2 and now - self._t_save > 1.0):
                try:
                    pname = prev.getname()
                    if prev.team is team:
                        self._broadcast_event('PASS', f'{pname}  to  {name}', '', col, 1.8)
                    else:
                        self._broadcast_event('STEAL', f'{name}  wins the ball',
                                              f'from {pname}', col, 1.8)
                    self._t_poss = now
                except Exception:
                    pass
            if punch and now - self._last_eval_t > 0.25:
                self._last_eval_t = now
                bs.timer(0.08, lambda p=player: self._eval_shot(p))
        except Exception:
            pass

    def _eval_shot(self, player: Player) -> None:
        ball = self.ball
        if ball is None or not ball.node or self.has_ended():
            return
        try:
            now = bs.basetime()
            v = ball.node.velocity
            sp = math.hypot(v[0], v[2])
            tid = player.team.id
            gx = self._goal_x.get(tid)
            if gx is None:
                return
            toward = v[0] * (1 if gx > 0 else -1)
            if sp > 9.0 and toward > 5.0:
                self._team_shots[tid] += 1
                self._last_shot = (tid, now)
                if now - self._t_shot > 2.5:
                    self._t_shot = now
                    self._broadcast_event(
                        'SHOT', player.getname(), self._minute_label(),
                        tuple(player.team.color), 2.0)
        except Exception:
            pass

    def _periodic_stats(self, idx: Optional[int] = None) -> None:
        if self._ui is None or self._dying() or not self.broadcast_events:
            return
        if idx is None:
            idx = self._stats_idx
            self._stats_idx = (self._stats_idx + 1) % 3
        if idx == 0:
            self._ui.show_stats('SHOTS', self._team_shots[0], self._team_shots[1])
        elif idx == 1:
            t0, t1 = self._team_touch[0], self._team_touch[1]
            tot = max(1, t0 + t1)
            self._ui.show_stats('POSSESSION', 100.0 * t0 / tot, 100.0 * t1 / tot,
                                percent=True)
        else:
            self._ui.show_stats('SAVES', self._team_saves[0], self._team_saves[1])

    # ------------------------------------------------------------------
    # Wall panels (goal list + top players): black framed boards on the
    # stadium wall behind the far touchline.
    # ------------------------------------------------------------------
    def _wall_set(self, nodes, lines) -> None:
        for i, n in enumerate(nodes):
            try:
                n.text = lines[i] if i < len(lines) else (
                    '-' if (i == 0 and not lines) else '')
            except Exception:
                pass

    def _build_wall_panels(self) -> None:
        if not self.stadium_screen or self.gk_mode:
            return
        shared = SharedObjects.get()
        ghost = bs.Material()
        ghost.add_actions(actions=('modify_part_collision', 'collide', False))
        mesh = bs.getmesh('powerupSimple')

        def cube(x, y, z, size, tex):
            n = bs.newnode('prop', attrs={
                'mesh': mesh, 'color_texture': bs.gettexture(tex),
                'body': 'box', 'position': (x, y, z), 'mesh_scale': size,
                'body_scale': size, 'gravity_scale': 0.0,
                'is_area_of_interest': False, 'shadow_size': 0.0,
                'reflection': 'soft', 'reflection_scale': [0.0],
                'materials': [ghost]})
            self._screen_actors.append(bs.NodeActor(n))

        def label(x, y, z, text, color, scale, align='left'):
            n = bs.newnode('text', attrs={
                'text': text, 'in_world': True, 'position': (x, y, z),
                'scale': scale, 'color': color, 'h_align': align,
                'v_align': 'center', 'shadow': 1.0, 'flatness': 1.0})
            self._screen_actors.append(bs.NodeActor(n))
            return n

        for cx, title, store, rows in (
                (-WALL_X, 'GOALS', self._wall_goal_nodes, 5),
                (WALL_X, 'TOP PLAYERS', self._wall_top_nodes, 3)):
            zc = WALL_Z - WALL_SIZE * 0.5
            cube(cx, WALL_Y, zc - 0.08, WALL_SIZE + 0.22, 'white')   # frame
            cube(cx, WALL_Y, zc, WALL_SIZE, 'black')                  # board
            zt = zc + WALL_SIZE * 0.6 + 0.12
            label(cx, WALL_Y + WALL_SIZE * 0.34, zt, title,
                  (1.0, 0.85, 0.3), 0.016, 'center')
            for i in range(rows):
                store.append(label(
                    cx - WALL_SIZE * 0.4,
                    WALL_Y + WALL_SIZE * 0.12 - i * 0.3, zt, '',
                    (1, 1, 1), 0.0115, 'left'))
            self._wall_set(store, [])

    def _log_goal(self, scorer) -> None:
        try:
            name = scorer.getname()
        except Exception:
            name = 'PLAYER'
        self._goal_log.append(f"{name}  {self._minute_label()}")
        stat = self._mezo_player_stats.setdefault(
            id(scorer), {"goals": 0, "assists": 0, "touches": 0})
        stat['name'] = name
        try:
            self._wall_set(self._wall_goal_nodes, self._goal_log[-5:])
            top = sorted((v for v in self._mezo_player_stats.values()
                          if v.get('goals')),
                         key=lambda v: -v['goals'])[:3]
            self._wall_set(self._wall_top_nodes,
                           [f"{i + 1}. {v.get('name', '?')[:12]}  {v['goals']}"
                            for i, v in enumerate(top)])
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Referee (stays on the pitch; never collides with players/ball)
    # ------------------------------------------------------------------
    def _spawn_referee(self) -> None:
        if not self.referee_enabled or self.gk_mode or self._dying():
            return
        shared = SharedObjects.get()
        self._referee_respawning = False
        try:
            ref = Spaz(color=(0.03, 0.03, 0.03), highlight=(0.85, 0.85, 0.9),
                       character='Agent Johnson', source_player=None,
                       start_invincible=True, can_accept_powerups=False)
            ref.node.invincible = True
            ref.impact_scale = 0
            try:
                ref.node.is_area_of_interest = False
            except Exception:
                pass
            self._build_platform()
            ref.handlemessage(bs.StandMessage(
                (PLATFORM_POS[0], PLATFORM_POS[1] + 2.2, PLATFORM_POS[2]), 0.0))
            # IMPORTANT: only ghost against players and the ball. The old
            # version also ghosted against object_material, which the floor
            # uses too, so the referee fell through the map.
            ghost = bs.Material()
            ghost.add_actions(
                conditions=(('they_have_material', shared.player_material),
                            'or',
                            ('they_have_material', self.ball_material)),
                actions=('modify_node_collision', 'collide', False))
            ref.node.materials = tuple(ref.node.materials) + (ghost,)
            tag = bs.newnode('text', owner=ref.node, attrs={
                'text': 'Referee', 'in_world': True, 'shadow': 1.0,
                'flatness': 1.0, 'color': (1.0, 0.9, 0.2),
                'scale': 0.012, 'h_align': 'center'})
            off = bs.newnode('math', owner=ref.node,
                             attrs={'input1': (0, 1.5, 0), 'operation': 'add'})
            ref.node.connectattr('torso_position', off, 'input2')
            off.connectattr('output', tag, 'position')
            self._referee = ref
            self._referee_timer = bs.Timer(0.08, self._update_referee,
                                           repeat=True)
        except Exception as exc:
            print('Fifa17: referee error:', exc)
            self._referee = None

    def _build_platform(self) -> None:
        """Real standable platform (same trick as the 'foothold' blocks of the
        Down Into The Abyss mod): a huge-density prop without gravity."""
        shared = SharedObjects.get()
        mat = bs.Material()
        mat.add_actions(
            conditions=('they_have_material', shared.player_material),
            actions=(('modify_part_collision', 'physical', True),
                     ('modify_part_collision', 'stiffness', 0.05)))
        self._platform = bs.newnode('prop', attrs={
            'body': 'landMine', 'position': PLATFORM_POS,
            'mesh': bs.getmesh('landMine'),
            'color_texture': bs.gettexture('black'),
            'shadow_size': 0.0, 'velocity': (0, 0, 0),
            'density': 90000000000, 'sticky': False,
            'body_scale': 3.4, 'mesh_scale': 3.4,
            'is_area_of_interest': False, 'gravity_scale': 0.0,
            'reflection': 'soft', 'reflection_scale': [0.3],
            'materials': [mat, shared.object_material,
                          shared.footing_material]})

    def _spawn_decor(self) -> None:
        """Gold corner flags at the four corners of the pitch."""
        self._decor: list = []
        if self.gk_mode:
            return
        shared = SharedObjects.get()
        ghost = bs.Material()
        ghost.add_actions(
            conditions=(('they_have_material', shared.player_material),
                        'or', ('they_have_material', self.ball_material)),
            actions=('modify_node_collision', 'collide', False))
        for sx in (-1, 1):
            for sz in (-1, 1):
                try:
                    self._decor.append(Flag(
                        position=(sx * 8.45, 0.4, sz * 5.3),
                        color=(1.0, 0.85, 0.1), materials=[ghost],
                        touchable=False))
                except Exception:
                    pass

    def _update_referee(self) -> None:
        if self._dying():
            self._referee_timer = None
            return
        ref = self._referee
        if ref is None or not ref.node:
            if not self._referee_respawning:
                self._referee_respawning = True
                self._referee = None
                bs.timer(2.0, self._spawn_referee)
            return
        try:
            pos = ref.node.position
            px, py, pz = PLATFORM_POS
            # keep the platform exactly where it is
            plat = self._platform
            if plat is not None and plat.exists():
                plat.position = PLATFORM_POS
                plat.velocity = (0, 0, 0)
            # He stands still on the platform; if anything moves him, put him back.
            if (pos[1] < py - 0.3 or
                    math.hypot(pos[0] - px, pos[2] - pz) > 1.3):
                ref.handlemessage(bs.StandMessage((px, py + 2.2, pz), 0.0))
            ref.node.move_left_right = 0.0
            ref.node.move_up_down = 0.0
            ref.node.run = 0.0
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Collisions / scoring
    # ------------------------------------------------------------------
    def handle_ball_player_collide(self) -> None:
        collision = bs.getcollision()
        try:
            ball = collision.sourcenode.getdelegate(Ball, True)
            player = collision.opposingnode.getdelegate(
                PlayerSpaz, True).getplayer(Player, True)
            ball.all_players_touched[player.team.id] = player
            stat = self._mezo_player_stats.setdefault(
                id(player), {"goals": 0, "assists": 0, "touches": 0})
            stat["touches"] += 1
            self.on_touch(player, False)
        except Exception:
            return

    def handle_ball_wall_collide(self) -> None:
        bs.getcollision()
        if not self.gk_mode:
            return
        self.gk_saves_num_txt.node.text = str(
            int(self.gk_saves_num_txt.node.text) + 1)
        self.update_score_gk_mode()
        self.kill_ball()
        bs.timer(self.gmbsd, self.gk_setup)

    def _goal_celebration(self, goal_index: int) -> None:
        """Particle-only celebration (no extra lights)."""
        try:
            box = self.map.defs.boxes['goal1' if goal_index == 0 else 'goal2']
            pos = (box[0], box[1] + 0.8, box[2])
            bs.emitfx(chunk_type='spark', position=pos, count=60,
                      scale=1.8, spread=1.6)
            bs.emitfx(chunk_type='spark', position=(pos[0], pos[1] + 2.0, pos[2]),
                      count=40, scale=1.2, spread=2.4)
            bs.emitfx(chunk_type='slime', position=pos, count=8,
                      scale=1.0, spread=0.8)
            bs.camerashake(intensity=1.6)
        except Exception as exc:
            print('FIFA goal effect error:', exc)

    def handle_score(self) -> None:
        assert self.ball is not None
        assert self.score_regions is not None
        if self.ball.scored:
            return
        region = bs.getcollision().sourcenode
        index = 0
        for index, score_region in enumerate(self.score_regions):
            if region == score_region.node:
                break
        for team in self.teams:
            if team.id == index:
                scoring_team = team
                team.score += 1
                for player in scoring_team.players:
                    if player.actor:
                        player.actor.handlemessage(bs.CelebrateMessage(2.0))
                scorer = self.ball.all_players_touched.get(scoring_team.id)
                assist_name = ''
                if scorer is not None:
                    self.stats.player_scored(scorer, 100, big_message=True)
                    stat = self._mezo_player_stats.setdefault(
                        id(scorer), {"goals": 0, "assists": 0, "touches": 0})
                    stat["goals"] += 1
                    for toucher in reversed(
                            getattr(self.ball, "all_players_hitted", [])):
                        if (toucher is not scorer and
                                getattr(toucher, "team", None) is scoring_team):
                            assist_stat = self._mezo_player_stats.setdefault(
                                id(toucher),
                                {"goals": 0, "assists": 0, "touches": 0})
                            assist_stat["assists"] += 1
                            try:
                                assist_name = toucher.getname()
                            except Exception:
                                pass
                            break
                    self._log_goal(scorer)
                    sub = f"{self._minute_label()}"
                    if assist_name:
                        sub = f"Assist: {assist_name}  ·  {sub}"
                    self._broadcast_event(
                        'GOAL', scorer.getname(), sub,
                        tuple(scoring_team.color), 4.2)
                else:
                    self._broadcast_event('GOAL', _tname(scoring_team), '',
                                          tuple(scoring_team.color), 4.0)
                self._goal_celebration(index)
                try:
                    ZoomText('GOOOAL!', lifespan=2.2, position=(0, 230),
                             color=(1.0, 0.85, 0.2),
                             trailcolor=(1.0, 0.4, 0.0, 0.0),
                             scale=1.0, flash=True, trail=True).autoretain()
                except Exception:
                    pass
                if team.score >= self.score_to_win:
                    self.end_game()
                else:
                    bs.timer(2.6, lambda: self._periodic_stats(0))
        bs.getsound('foghorn').play()
        bs.getsound('cheer').play()
        self.ball.scored = True
        self._holder = None
        bs.timer(1.0, self.kill_ball)
        self.update_scoreboard()

    def follow_ball(self) -> None:
        ball = self.ball
        if ball is None or not ball.node or self.expired:
            return
        pos = ball.node.position
        try:
            self._ball_vel = tuple(ball.node.velocity)
        except Exception:
            pass
        if ball.node.gravity_scale == 0:
            if str(pos[0])[:5] != str(ball.spawn_pos[0])[:5]:
                ball.node.gravity_scale = ball.gravity
        self._trail_n += 1
        if self.ball_trail and self._trail_n % 3 == 0:
            try:
                v = self._ball_vel
                if math.hypot(v[0], v[2]) > 7.0:
                    bs.emitfx(chunk_type='spark', position=pos, count=1,
                              scale=0.35, spread=0.06)
            except Exception:
                pass
        bs.timer(0.03, self.follow_ball)

    # ------------------------------------------------------------------
    def map_highlights(self) -> None:
        if self.gk_mode:
            ui = _UI()
            self._gk_ui = ui
            ui.rrect('topCenter', 0, -50, 404, 56, 20, (0.9, 0.93, 1.0), 0.5)
            ui.rrect('topCenter', 0, -50, 400, 52, 18, _Broadcast.NAVY, 0.92)
            for x, label, col in ((-130, 'GOALS', (1, 0.3, 0.3)),
                                  (0, 'SAVES', (0.3, 1, 0.3)),
                                  (130, 'TOTAL', (0.4, 1, 1))):
                ui.text('topCenter', x, -36, label, (0.75, 0.8, 0.9), 0.45)
            n_goals = ui.text('topCenter', -130, -62, '0', (1, 0.3, 0.3), 0.9)
            n_saves = ui.text('topCenter', 0, -62, '0', (0.3, 1, 0.3), 0.9)
            n_total = ui.text('topCenter', 130, -62, '0.0%', (1, 0.0, 0.1), 0.9)
            ui.show(0.4)
            self.gk_goals_num_txt = _NodeRef(n_goals)
            self.gk_saves_num_txt = _NodeRef(n_saves)
            self.gk_total_num_txt = _NodeRef(n_total)
            Wall((0, 5, -3), (50, 36, 0.5))
            Wall((0, 5, 3), (50, 36, 0.5))
            Wall((-1, 5, 0), (0.5, 36, 20))
            dots_color = (1, 0, 1)
            y, z, x_start, x_end = 0.009, 2.45, -0.45, 8
            diameter = 0.1
            dots_len1 = int((-x_start + x_end) / diameter)
            dots_len2 = int(z / diameter)
            for i in range(0, dots_len1 + 1):
                Dot((x_start + i / (1 / diameter), y, -z), [diameter], dots_color)
                Dot((x_start + i / (1 / diameter), y, z), [diameter], dots_color)
            for i in range(0, dots_len2 + 1):
                Dot((x_start, y, z - i / (1 / diameter)), [diameter], dots_color)
                Dot((x_start, y, -z + i / (1 / diameter)), [diameter], dots_color)
        if self.limited_map:
            x, y, z, v = 8.25, 0, 7, 20
            wall_scale = (0.5, 36, 10)
            Wall((x, y, -z), wall_scale)
            Wall((x, y, z), wall_scale)
            Wall((x, y + v, z - z), wall_scale)
            Wall((-x, y, z), wall_scale)
            Wall((-x, y, -z), wall_scale)
            Wall((-x, y + v, z - z), wall_scale)

    def on_team_join(self, team: Team) -> None:
        pass

    def get_instance_description(self) -> Union[str, Sequence]:
        if self.gk_mode:
            return self.gmgd
        return self.gd

    def kill_ball(self) -> None:
        self.ball = None

    def spawn_ball(self) -> None:
        if self.expired or self.is_transitioning_out():
            return
        if self.gk_mode:
            self.ball = Ball(position=(0, 0, 0), is_area_of_interest=False)
            self.follow_ball()
            return
        bs.getsound('swip').play()
        bs.getsound('refWhistle').play()
        assert self.ball_spawn_pos is not None
        self.ball = Ball(position=self.ball_spawn_pos, is_area_of_interest=True)
        self.follow_ball()
        self._holder = None
        self._broadcast_event(
            'KICK OFF' if not self._started_once else 'PLAY ON',
            self._score_line(), '', (1.0, 0.85, 0.25), 2.4)
        self._started_once = True

    def handlemessage(self, msg: Any) -> Any:
        if isinstance(msg, bs.PlayerDiedMessage):
            super().handlemessage(msg)
            self.respawn_player(msg.getplayer(Player))
        elif isinstance(msg, BallDiedMessage):
            if self.gk_mode:
                return
            if not self.has_ended():
                bs.timer(self.bsd, self.spawn_ball)
        else:
            super().handlemessage(msg)

    def assistant_setup(self) -> None:
        if self.gk_mode:
            return
        ball = self.ball
        if not ball:
            return
        last_player = ball.all_players_hitted[0]
        pos = last_player.actor.node.position
        if not self.left_right or not self.up_down:
            self.activated = False
            return
        self.left_right = last_player.actor.node.move_left_right / 1.75
        self.up_down = last_player.actor.node.move_up_down / 1.75
        if not self.left_right or not self.up_down:
            self.activated = False
            return
        pos = (pos[0] + self.left_right, pos[1] + 0.8, pos[2] - self.up_down)
        ball.node.position = pos
        self.activated = True
        bs.timer(0.04, self.assistant_setup)

    def gk_setup(self) -> None:
        if self.ball:
            self.kill_ball()
        self.spawn_ball()
        magnitude = random.randint(self.gk_mode, self.gk_mode + 10)
        velocity_magnitude = self.gk_mode / 6
        force_z = random.uniform(-2.7, 2.7)
        self.ball.node.handlemessage(
            'impulse', 0, 0, 0, 3, 3, 3,
            magnitude, velocity_magnitude, 0, 0, 15, 3, force_z)

    def update_score_gk_mode(self) -> None:
        goals = int(self.gk_goals_num_txt.node.text)
        saves = int(self.gk_saves_num_txt.node.text)
        total = goals + saves
        percentage = saves / total
        self.gk_total_num_txt.node.text = str(percentage * 100)[:4] + '%'
        self.gk_total_num_txt.node.color = (1 - percentage, percentage, 0.2)

    def handle_score_gk_mode(self) -> None:
        self.kill_ball()
        self.gk_goals_num_txt.node.text = str(
            int(self.gk_goals_num_txt.node.text) + 1)
        self.update_score_gk_mode()
        explosion_radius = {self.gk_easy: 2, self.gk_medium: 3,
                            self.gk_hard: 4}[self.gk_mode]
        bs.newnode('explosion', attrs={
            'position': bs.getcollision().position,
            'color': (random.random(), random.random(), random.random()),
            'radius': explosion_radius
        })
        bs.timer(self.gmbsd, self.gk_setup)


# ---------------------------------------------------------------------------
# Map
# ---------------------------------------------------------------------------
class SoccerMapData:
    """Map data of the football stadium layout."""
    points: dict = {}
    boxes: dict = {}

    boxes['area_of_interest_bounds'] = (
        (0.0, 1.185751251, 0.4326226188) + (0.0, 0.0, 0.0)
        + (29.8180273, 11.57249038, 18.89134176))
    boxes['edge_box'] = (
        (-0.103873591, 0.4133341891, 0.4294651013) + (0.0, 0.0, 0.0)
        + (22.48295719, 1.290242794, 8.990252454))
    points['ffa_spawn1'] = (-0.08015551329, 0.02275111462, -4.373674593) + (
        8.895057015, 1.0, 0.444350722)
    points['ffa_spawn2'] = (-0.08015551329, 0.02275111462, 4.076288941) + (
        8.895057015, 1.0, 0.444350722)
    boxes['map_bounds'] = (
        (0.0, 1.185751251, 0.4326226188) + (0.0, 0.0, 0.0)
        + (42.09506485, 22.81173179, 29.76723155))
    points['flag1'] = (-11.21689747, 0.09527878981, -0.07659307272)
    points['flag2'] = (11.08204909, 0.04119542459, -0.07659307272)
    points['flag_default'] = (-0.1001374046, 0.04180340146, 0.1095578275)
    points['puck'] = (0, -10, 0)
    boxes['goal1'] = (8.45, 1.0, 0.0) + (0.0, 0.0, 0.0) + (0.4334079123, 1.6, 3.0)
    boxes['goal2'] = (-8.45, 1.0, 0.0) + (0.0, 0.0, 0.0) + (0.4334079123, 1.6, 3.0)
    points['powerup_spawn1'] = (5.414681236, 0.9515026107, -5.037912441)
    points['powerup_spawn2'] = (-5.555402285, 0.9515026107, -5.037912441)
    points['powerup_spawn3'] = (5.414681236, 0.9515026107, 5.148223181)
    points['powerup_spawn4'] = (-5.737266365, 0.9515026107, 5.148223181)
    points['spawn1'] = (-6.835352227, 0.02305323209, 0.0) + (1.0, 1.0, 3.0)
    points['spawn2'] = (6.857415055, 0.03938567998, 0.0) + (1.0, 1.0, 3.0)
    points['tnt1'] = (-0.05791962398, 1.080990833, -4.765886164)
    points['box1'] = (-5.08421587483, 0.9515026107, -2.7762602271)


class SoccerMap(bs.Map):

    defs = SoccerMapData()
    name = 'Soccer Stadium'

    @classmethod
    def get_play_types(cls) -> list:
        return ['melee', 'keep_away', 'hockey', 'epic_soccer']

    @classmethod
    def get_preview_texture_name(cls) -> str:
        return 'footballStadiumPreview'

    @classmethod
    def is_flat_ground(cls) -> bool:
        return True

    @classmethod
    def on_preload(cls) -> Any:
        return {
            'mesh': bs.getmesh('footballStadium'),
            'mesh3': bs.getmesh('hockeyStadiumOuter'),
            'tex3': bs.gettexture('hockeyStadium'),
            'collision_mesh3': bs.getcollisionmesh('hockeyStadiumCollide'),
            'tex': bs.gettexture('footballStadium'),
            'collision_mesh': bs.getcollisionmesh('footballStadiumCollide'),
        }

    def __init__(self) -> None:
        super().__init__()
        shared = SharedObjects.get()
        # Stadium (turf + stands) and the hockey outer mesh (goals + boards).
        self.node_fs = bs.newnode('terrain', delegate=self, attrs={
            'mesh': self.preloaddata['mesh'],
            'color_texture': self.preloaddata['tex'],
            'collision_mesh': self.preloaddata['collision_mesh'],
            'materials': [shared.footing_material]})
        self.node = bs.newnode('terrain', delegate=self, attrs={
            'mesh': self.preloaddata['mesh3'],
            'color_texture': self.preloaddata['tex3'],
            'collision_mesh': self.preloaddata['collision_mesh3'],
            'materials': [shared.footing_material]})
        # The map's own lighting (exactly as in the original map file).
        gnode = bs.getactivity().globalsnode
        gnode.tint = (1.3, 1.2, 1.0)
        gnode.ambient_color = (1.3, 1.2, 1.0)
        gnode.shadow_ortho = False
        gnode.vignette_outer = (0.57, 0.57, 0.57)
        gnode.vignette_inner = (0.9, 0.9, 0.9)
        self.is_hockey = False

        self._build_lines()

    def _build_lines(self) -> None:
        """White football markings (solid circle chains, goal line = x 8.45)."""
        L, W = 8.45, 5.3          # goal lines / touchlines
        t, sp, y = 0.14, 0.08, 0.05

        def dot(x, z, d=t, yy=y):
            bs.newnode('locator', attrs={
                'shape': 'circle', 'position': (x, yy, z), 'size': [d],
                'color': (1, 1, 1), 'opacity': 1.0, 'drawShadow': False,
                'draw_beauty': True})

        def line(x0, z0, x1, z1):
            n = max(1, int(math.hypot(x1 - x0, z1 - z0) / sp))
            for k in range(n + 1):
                f = k / n
                dot(x0 + (x1 - x0) * f, z0 + (z1 - z0) * f)

        def arc(cx, cz, r, a0, a1, keep=None):
            n = max(8, int(abs(a1 - a0) * r / sp))
            for k in range(n + 1):
                a = a0 + (a1 - a0) * k / n
                x, z = cx + r * math.cos(a), cz + r * math.sin(a)
                if keep is None or keep(x, z):
                    dot(x, z)

        # boundary, halfway line, centre circle + spot
        line(-L, -W, L, -W)
        line(-L, W, L, W)
        line(-L, -W, -L, W)
        line(L, -W, L, W)
        line(0, -W, 0, W)
        bs.newnode('locator', attrs={
            'shape': 'circleOutline', 'position': (0.0, y + 0.01, 0.0),
            'size': [3.0], 'color': (1, 1, 1), 'opacity': 1.0,
            'drawShadow': False, 'draw_beauty': True})
        dot(0, 0, 0.3, y + 0.01)
        # penalty areas, goal areas, spots and arcs
        for sgn in (-1, 1):
            front = sgn * L
            for depth, half in ((3.0, 3.8), (1.2, 2.2)):
                back = front - sgn * depth
                line(back, -half, back, half)
                line(front, -half, back, -half)
                line(front, half, back, half)
            spot = front - sgn * 2.3
            dot(spot, 0, 0.26, y + 0.01)
            edge = front - sgn * 3.0
            arc(spot, 0.0, 1.6, 0.0, 2 * math.pi,
                keep=lambda x, z, e=edge, d=sgn: (e - x) * d > 0.02)
        # corner arcs
        r = 0.55
        arc(-L, -W, r, 0.0, math.pi / 2)
        arc(L, -W, r, math.pi / 2, math.pi)
        arc(L, W, r, math.pi, 1.5 * math.pi)
        arc(-L, W, r, 1.5 * math.pi, 2 * math.pi)

    def is_point_near_edge(self, point: bs.Vec3, running: bool = False) -> bool:
        xpos = point.x
        zpos = point.z
        x_adj = xpos * 0.125
        z_adj = (zpos + 3.7) * 0.2
        if running:
            x_adj *= 1.4
            z_adj *= 1.4
        return x_adj * x_adj + z_adj * z_adj > 1.0

# ba_meta export babase.Plugin
class HWProgram(babase.Plugin):
    """Plugin entry point (no settings window, no UI patches)."""


bs._map.register_map(SoccerMap)
