# ba_meta require api 9
from __future__ import annotations
import math
import random
import babase
import bauiv1 as bui
import bascenev1 as bs
from bascenev1lib import maps
from typing import TYPE_CHECKING
from bascenev1lib.actor.playerspaz import PlayerSpaz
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
            if self.node:
                self.node.position = self.spawn_pos
        elif isinstance(msg, bs.HitMessage):
            assert self.node
            assert msg.force_direction is not None
            s_player = msg.get_source_player(Player)
            if s_player is not None:
                activity = self.getactivity(doraise=False)
                if activity and s_player in activity.players:
                    self.all_players_touched[s_player.team.id] = s_player
                    self.all_players_hitted.append(s_player)
                    activity.on_touch(s_player, True)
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


class Player(bs.Player['Team']):
    pass


class Team(bs.Team[Player]):
    def __init__(self) -> None:
        self.score = 0


_ATT = {
    'topLeft': ('left', 'top'),
    'topCenter': ('center', 'top'),
    'bottomCenter': ('center', 'bottom'),
    'topRight': ('right', 'top'),
}
_TK: dict = {}   # (TimeType is not available in this API build)


_WeakCall = getattr(babase, 'WeakCallStrict', None) or babase.WeakCall


def _apply_icon(node, icon) -> None:
    node.texture = icon['texture']
    node.tint_texture = icon['tint_texture']
    node.tint_color = icon['tint_color']
    node.tint2_color = icon['tint2_color']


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

    def icon(self, attach, x, y, size, icon, opacity=1.0):
        """Character icon (the same node the Elimination game uses)."""
        n = bs.newnode('image', attrs={
            'texture': icon['texture'], 'tint_texture': icon['tint_texture'],
            'tint_color': icon['tint_color'], 'tint2_color': icon['tint2_color'],
            'mask_texture': bs.gettexture('characterIconMask'),
            'absolute_scale': True, 'attach': attach, 'position': (x, y),
            'scale': (size, size), 'opacity': 0.0})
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

    def hide(self, dur: float = 0.3, defer=None) -> None:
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
        if defer is not None:
            defer(_kill)
        else:
            bs.timer(dur + 0.05, _kill)

    def delete(self) -> None:
        for n, _o, _p in self.items:
            try:
                n.delete()
            except Exception:
                pass
        self.items = []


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
        self.clock = self.score = self.half = None
        self._later: list = []
        self._poll_timer = None
        self._chip_token = 0
        self._chip_icon = self._chip_dot = self._chip_name = None
        self._goal_until = -99.0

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
    # --- "who has the ball" chip ---
    # --- console-style mini map (bottom centre) ---

    # --- bottom stats card ("SHOTS 8 ▬▬▬ 14") ---
    def show_stats(self, kind: str, a: float, b: float, dur: float = 5.0,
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
        y = 66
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
        self._show(ui, 0.3, -14)

        def _end():
            if self.stats is ui:
                self._hide(ui, 0.4)
                self.stats = None
        self.later(min(dur, 5.0), _end)

    # ------------------------------------------------------------------
    # Goal card: "GOAL!" + scorer + assist + minute + score, all in ONE card
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Real-time helpers: UI timing must not stretch with Epic SlowMotion
    # ------------------------------------------------------------------
    def _sim(self, t: float) -> float:
        """Convert real seconds to sim seconds (for bs.animate durations)."""
        try:
            return t * (0.3 if self.act.globalsnode.slow_motion else 1.0)
        except Exception:
            return t

    def later(self, delay: float, fn) -> None:
        """Run fn after `delay` REAL seconds, inside the activity context."""
        self._later.append((babase.apptime() + delay, fn))
        if self._poll_timer is None:
            self._poll_timer = babase.AppTimer(
                0.05, _WeakCall(self._poll), repeat=True)

    def _poll(self) -> None:
        if not self._later:
            return
        now = babase.apptime()
        due = [e for e in self._later if e[0] <= now]
        if not due:
            return
        self._later = [e for e in self._later if e[0] > now]
        try:
            with self.act.context:
                for _d, fn in due:
                    try:
                        fn()
                    except Exception:
                        pass
        except Exception:
            pass

    def _show(self, ui: _UI, dur: float = 0.25, slide: float = 0.0) -> None:
        ui.show(self._sim(dur), slide)

    def _hide(self, ui: _UI, dur: float = 0.35) -> None:
        ui.hide(self._sim(dur), lambda f: self.later(dur + 0.15, f))

    def cancel_timers(self) -> None:
        self._poll_timer = None
        self._later = []
        self._t_event = self._t_chip = self._t_stats = None

    # ------------------------------------------------------------------
    # Event banner (SHOT / SAVE / PASS / STEAL ...) with the player's face
    # ------------------------------------------------------------------
    def show_event(self, kind: str, title: str, sub: str = '',
                   color=(1, 1, 1), dur: float = 2.8, icon=None) -> None:
        if (babase.apptime() < self._goal_until and
                kind not in ('HALF TIME', 'FULL TIME')):
            return
        if self.event is not None:
            self.event.delete()
        dur = min(dur, 5.0)
        ui = _UI()
        self.event = ui
        title = _s(title)
        has_i = icon is not None
        w = min(700.0, max(300.0, 160 + 10.5 * len(title) + (56 if has_i else 0)))
        h = 60.0 if sub else 48.0
        y = -108
        ui.rrect('topCenter', 0, y, w + 4, h + 4, (h + 4) / 2, color, 0.95)
        ui.rrect('topCenter', 0, y, w, h, h / 2, self.NAVY, 0.95)
        left = -w / 2 + h / 2 - 2
        if has_i:
            s = h - 12
            ui.rrect('topCenter', left + s / 2, y, s + 4, s + 4, 10, color)
            ui.rrect('topCenter', left + s / 2, y, s + 1, s + 1, 9,
                     (0.05, 0.05, 0.07))
            ui.icon('topCenter', left + s / 2, y, s - 3, icon)
            left += s + 12
        tagw = max(70.0, 22 + 8.2 * len(kind))
        tx = left + tagw / 2
        ui.rrect('topCenter', tx, y, tagw, 24, 12, color)
        ui.text('topCenter', tx, y, kind, (1, 1, 1), 0.52, shadow=0.8)
        left = tx + tagw / 2 + 10
        right = w / 2 - h / 2 + 4
        mid = (left + right) / 2
        if sub:
            ui.text('topCenter', mid, y + 10, title, (1, 1, 1), 0.82,
                    maxwidth=right - left)
            ui.text('topCenter', mid, y - 13, sub, (0.78, 0.83, 0.93), 0.46,
                    maxwidth=right - left)
        else:
            ui.text('topCenter', mid, y, title, (1, 1, 1), 0.82,
                    maxwidth=right - left)
        self._show(ui, 0.25, 14)

        def _end():
            if self.event is ui:
                self._hide(ui, 0.35)
                self.event = None
        self.later(dur, _end)

    # --- "who has the ball" chip with the player's face ---
    def show_chip(self, name: str, color, icon=None) -> None:
        ui = self.chip
        if ui is None:
            ui = _UI()
            self.chip = ui
            w, y = 280.0, -28
            ui.rrect('topCenter', 0, y, w + 3, 31, 15.5, (0.9, 0.93, 1.0), 0.5)
            ui.rrect('topCenter', 0, y, w, 28, 14, self.NAVY, 0.93)
            self._chip_icon = self._chip_dot = None
            if icon is not None:
                ui.rrect('topCenter', -w / 2 + 20, y, 26, 26, 7, tuple(color))
                self._chip_icon = ui.icon('topCenter', -w / 2 + 20, y, 22, icon)
            else:
                self._chip_dot = ui.img('topCenter', -w / 2 + 20, y, 16, 16,
                                        color, 'circle')
            ui.text('topCenter', -w / 2 + 42, y, 'BALL', (0.65, 0.72, 0.9),
                    0.42, align='left')
            self._chip_name = ui.text('topCenter', -w / 2 + 80, y, name,
                                      (1, 1, 1), 0.64, align='left',
                                      maxwidth=w - 94)
            self._show(ui, 0.15)
        else:
            try:
                self._chip_name.text = str(name)
                if self._chip_dot is not None:
                    self._chip_dot.color = tuple(color)[:3]
                if self._chip_icon is not None and icon is not None:
                    _apply_icon(self._chip_icon, icon)
            except Exception:
                pass
        self._chip_token += 1
        token = self._chip_token

        def _end():
            if self.chip is ui and token == self._chip_token:
                self._hide(ui, 0.4)
                self.chip = None
        self.later(4.0, _end)

    # ------------------------------------------------------------------
    # Goal card: "GOAL!" + scorer + assist + minute + score in ONE card
    # (small and low so it never overlaps the scoreboard / other banners)
    # ------------------------------------------------------------------
    def show_goal(self, name, sub, line, color, icon=None,
                  dur: float = 4.5) -> None:
        if self.event is not None:
            self.event.delete()
        dur = min(dur, 5.0)
        ui = _UI()
        self.event = ui
        self._goal_until = babase.apptime() + dur
        w, h, y = 440.0, 92.0, -205
        ui.rrect('topCenter', 0, y, w + 5, h + 5, 26, color, 0.95)
        ui.rrect('topCenter', 0, y, w, h, 23.5, self.NAVY, 0.97)
        tx = 0
        if icon is not None:
            ui.rrect('topCenter', -w / 2 + 54, y, 66, 66, 12, color)
            ui.rrect('topCenter', -w / 2 + 54, y, 62, 62, 10, (0.05, 0.05, 0.07))
            ui.icon('topCenter', -w / 2 + 54, y, 58, icon)
            tx = 46
        tw = w - (150 if icon is not None else 50)
        ui.text('topCenter', tx, y + 28, 'GOAL!', (1.0, 0.85, 0.25), 1.05)
        ui.text('topCenter', tx, y + 4, name, (1, 1, 1), 0.74, maxwidth=tw)
        ui.img('topCenter', tx, y - 9, min(tw, 100), 2, color, 'white', 0.9)
        ui.text('topCenter', tx, y - 21, sub, (0.8, 0.85, 0.95), 0.42, maxwidth=tw)
        ui.text('topCenter', tx, y - 36, line, (1, 1, 1), 0.44, maxwidth=tw)
        self._show(ui, 0.25, 14)

        def _end():
            if self.event is ui:
                self._hide(ui, 0.4)
                self.event = None
        self.later(dur, _end)




# ba_meta export bascenev1.GameActivity
class SoccerGame(bs.TeamGameActivity[Player, Team]):

    name = 'Soccer'
    description = "Hit the ball towards the goal to score."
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

        self.limited_map = bool(settings['Map Limits (Invisible Walls)'])
        self.invincible_mode = bool(settings['Invincible Players'])
        self.slow_motion = bool(settings['Epic SlowMotion'])
        self.score_to_win = int(settings['Target Score'])
        self.time_limit = float(settings['Game Time'])
        self.football_clock = bool(settings['Football Clock (0-90)'])
        self.ball_trail = bool(settings['Ball Trail'])
        self.broadcast_events = bool(settings['Broadcast Events'])

        # match / broadcast state
        self._ui: Optional[_Broadcast] = None
        self._pstats: Dict[int, dict] = {}
        self._tstat = {i: {'touches': 0, 'shots': 0, 'ot': 0, 'xg': 0.0,
                           'saves': 0} for i in (0, 1)}
        self._goal_events: List[Tuple[int, str, int]] = []
        self._goal_x: Dict[int, float] = {}
        self._holder: Optional[Player] = None
        self._ball_vel = (0.0, 0.0, 0.0)
        self._last_shot: Tuple[int, float] = (-1, -99.0)
        self._t_poss = self._t_shot = self._t_save = -99.0
        self._last_touch = -99.0
        self._last_punch = -99.0
        self._trail_n = 0
        self._stats_idx = 0
        self._half_done = False
        self._started_once = False
        self._playing = False
        self._clock_timer = None
        self._stats_timer = None
        self._custom_time_start = 0.0
        self._custom_time_end = 0.0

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
        self.ball_sound = bui.getsound('footImpact01')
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
                     ('call', 'at_connect', self.handle_score)))
        self.wall_material = bs.Material()
        self.wall_material.add_actions(
            conditions=('they_have_material', self.ball_material),
            actions=(('modify_part_collision', 'collide', True),))

        self.score_regions: Optional[List[bs.NodeActor]] = []
        self.ball_spawn_pos: Optional[Sequence[float]] = None
        self.ball: Optional[Ball] = None
        self.scoreboard = None
        self.bsd = 3.0
        self.gd = "Hit The Ball Towards The Goal To Score."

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
        self.map_highlights()
        if len(self.teams) >= 2:
            self._ui = _Broadcast(self)
            self._ui.build_panel()
        self.update_scoreboard()
        self._start_play()

    def _start_play(self) -> None:
        """Start the clock and the ball."""
        if self._dying():
            return
        self._playing = True
        self.chant_sound.play()
        self.ball_spawn_pos = self.map.get_flag_position(None)
        self._setup_clock()
        self.spawn_ball()
        self._stats_timer = bs.Timer(50.0, self._periodic_stats, repeat=True)

    def on_transition_in(self) -> None:
        super().on_transition_in()
        shared = SharedObjects.get()
        if hasattr(self.map, 'node') and self.map.node:
            self.map.node.materials = [shared.footing_material]
        bs.getactivity().globalsnode.slow_motion = self.slow_motion

    def spawn_player(self, player: Player) -> None:
        spaz = self.spawn_player_spaz(player)
        if self.invincible_mode:
            spaz.impact_scale = 0
        spaz.equip_boxing_gloves()
        spaz.bomb_count = 0
        spaz.connect_controls_to_player(enable_pickup=True, enable_bomb=False)
        return spaz

    # ------------------------------------------------------------------
    # End of match
    # ------------------------------------------------------------------
    def end_game(self) -> None:
        if self.has_ended():
            return
        results = bs.GameResults()
        for team in self.teams:
            results.set_team_score(team, team.score)
        self.end(results=results)

    def _dying(self) -> bool:
        """True once the activity is ending / leaving / expired, so that no
        timer callback touches dead scene objects."""
        try:
            return bool(self.expired or self.has_ended() or
                        self.is_transitioning_out())
        except Exception:
            return True

    def _cancel_timers(self) -> None:
        self._clock_timer = None
        self._stats_timer = None
        if self._ui is not None:
            self._ui.cancel_timers()

    def on_transition_out(self) -> None:
        self._cancel_timers()
        try:
            super().on_transition_out()
        except Exception:
            pass

    def on_expire(self) -> None:
        self._cancel_timers()
        self._ui = None
        try:
            super().on_expire()
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Match clock
    # ------------------------------------------------------------------
    def _football_minute(self) -> float:
        if not self._playing:
            return 0.0
        elapsed = max(0.0, bs.basetime() - self._custom_time_start)
        if self.time_limit > 0:
            return min(90.0, elapsed / self.time_limit * 90.0)
        return min(90.0, elapsed / 60.0)

    def _minute_label(self) -> str:
        return f"{max(1, int(self._football_minute()))}'"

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
        if self._ui is not None:
            self._ui.set_clock(self._clock_text())
        if (not self._half_done and self._ui is not None and
                self._football_minute() >= 45.0 and not self._dying()):
            self._half_done = True
            a, b = self.teams[0].score, self.teams[1].score
            self._ui.set_half(a, b)
            self._broadcast_event('HALF TIME', self._score_line(), '',
                                  (0.35, 0.65, 1.0), 4.0)
            self.whistle_sound.play()
            bs.timer(2.0, lambda: self._periodic_stats(0))

    def update_scoreboard(self) -> None:
        if len(self.teams) < 2:
            return
        if self._ui is not None:
            self._ui.set_score(self.teams[0].score, self.teams[1].score)

    # ------------------------------------------------------------------
    # Per-player / per-team statistics
    # ------------------------------------------------------------------
    def _icon_of(self, player):
        try:
            return player.get_icon()
        except Exception:
            return None

    def _pstat(self, player: Player) -> dict:
        st = self._pstats.get(id(player))
        if st is None:
            try:
                name = player.getname()
            except Exception:
                name = '?'
            st = {'name': name, 'tid': player.team.id,
                  'icon': self._icon_of(player), 'goals': 0, 'assists': 0,
                  'touches': 0, 'shots': 0, 'on_target': 0, 'saves': 0,
                  'xg': 0.0}
            self._pstats[id(player)] = st
        return st

    # ------------------------------------------------------------------
    # Broadcast events (touch / pass / steal / shot / save / goal)
    # ------------------------------------------------------------------
    def _broadcast_event(self, kind, title, sub='', color=(1, 1, 1),
                         dur=2.8, icon=None) -> None:
        if (self._ui is not None and self.broadcast_events and
                not self._dying()):
            try:
                self._ui.show_event(kind, title, sub, color, dur, icon)
            except Exception:
                pass

    def on_touch(self, player: Player, punch: bool) -> None:
        if self._ui is None or self._dying() or not self._playing:
            return
        try:
            now = bs.basetime()
            # Body contacts fire every frame while touching the ball; only
            # do the (heavier) broadcast logic when it actually matters.
            if (not punch and player is self._holder and
                    now - self._last_touch < 0.6):
                return
            if punch and now - self._last_punch < 0.12:
                return
            self._last_touch = now
            if punch:
                self._last_punch = now
            team = player.team
            tid = team.id
            name = player.getname()
            col = tuple(team.color)
            icon = self._icon_of(player)
            self._pstat(player)['touches'] += 1
            self._tstat[tid]['touches'] += 1

            # SAVE: defender stops a fast ball heading to his own goal.
            own = self._goal_x.get(1 - tid)
            v = self._ball_vel
            sp = math.hypot(v[0], v[2])
            if (own is not None and now - self._t_save > 1.5 and sp > 7.0 and
                    self._last_shot[0] == 1 - tid and
                    now - self._last_shot[1] < 3.5 and
                    v[0] * (1 if own > 0 else -1) > 5.0):
                self._t_save = now
                self._tstat[tid]['saves'] += 1
                self._pstat(player)['saves'] += 1
                self._broadcast_event(
                    'SAVE', name, f'Great save · {self._minute_label()}',
                    col, 2.6, icon)

            prev = self._holder
            self._holder = player
            if prev is not player or self._ui.chip is None:
                self._ui.show_chip(name, col, icon)
            if (prev is not None and prev is not player and
                    now - self._t_poss > 2.2 and now - self._t_save > 1.0):
                try:
                    pname = prev.getname()
                    if prev.team is team:
                        self._broadcast_event(
                            'PASS', f'{pname}  to  {name}', '', col, 1.8, icon)
                    else:
                        self._broadcast_event(
                            'STEAL', f'{name}  wins the ball',
                            f'from {pname}', col, 1.8, icon)
                    self._t_poss = now
                except Exception:
                    pass
            if punch:
                bs.timer(0.08, lambda p=player: self._eval_shot(p))
        except Exception:
            pass

    def _eval_shot(self, player: Player) -> None:
        ball = self.ball
        if ball is None or not ball.node or self._dying():
            return
        try:
            now = bs.basetime()
            v = ball.node.velocity
            bp = ball.node.position
            sp = math.hypot(v[0], v[2])
            tid = player.team.id
            gx = self._goal_x.get(tid)
            if gx is None:
                return
            toward = v[0] * (1 if gx > 0 else -1)
            if sp > 9.0 and toward > 5.0:
                st = self._pstat(player)
                st['shots'] += 1
                self._tstat[tid]['shots'] += 1
                # on target? project the path to the goal line
                if abs(v[0]) > 0.1:
                    t = (gx - bp[0]) / v[0]
                    if t > 0 and abs(bp[2] + v[2] * t) < 1.8:
                        st['on_target'] += 1
                        self._tstat[tid]['ot'] += 1
                # expected goals from the distance to the goal
                d = math.hypot(bp[0] - gx, bp[2])
                xg = max(0.02, min(0.8, 0.05 + 0.55 * math.exp(-d / 4.5)))
                st['xg'] += xg
                self._tstat[tid]['xg'] += xg
                self._last_shot = (tid, now)
                if now - self._t_shot > 2.5:
                    self._t_shot = now
                    self._broadcast_event(
                        'SHOT', player.getname(), self._minute_label(),
                        tuple(player.team.color), 2.0,
                        self._icon_of(player))
        except Exception:
            pass

    def _periodic_stats(self, idx: Optional[int] = None) -> None:
        if self._ui is None or self._dying() or not self.broadcast_events:
            return
        if idx is None:
            idx = self._stats_idx
            self._stats_idx = (self._stats_idx + 1) % 3
        t0, t1 = self._tstat[0], self._tstat[1]
        if idx == 0:
            self._ui.show_stats('SHOTS', t0['shots'], t1['shots'])
        elif idx == 1:
            tot = max(1, t0['touches'] + t1['touches'])
            self._ui.show_stats('POSSESSION', 100.0 * t0['touches'] / tot,
                                100.0 * t1['touches'] / tot, percent=True)
        else:
            self._ui.show_stats('SAVES', t0['saves'], t1['saves'])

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
            self.on_touch(player, False)
        except Exception:
            return

    def _goal_celebration(self, goal_index: int) -> None:
        """Particle-only celebration (no extra lights)."""
        try:
            box = self.map.defs.boxes['goal1' if goal_index == 0 else 'goal2']
            pos = (box[0], box[1] + 0.8, box[2])
            bs.emitfx(chunk_type='spark', position=pos, count=60,
                      scale=1.8, spread=1.6)
            bs.emitfx(chunk_type='spark', position=(pos[0], pos[1] + 2.0, pos[2]),
                      count=40, scale=1.2, spread=2.4)
            bs.camerashake(intensity=1.6)
        except Exception as exc:
            print('FIFA goal effect error:', exc)

    def handle_score(self) -> None:
        assert self.ball is not None
        assert self.score_regions is not None
        if self.ball.scored or self._dying():
            return
        region = bs.getcollision().sourcenode
        index = 0
        for index, score_region in enumerate(self.score_regions):
            if region == score_region.node:
                break
        for team in self.teams:
            if team.id != index:
                continue
            team.score += 1
            for player in team.players:
                if player.actor:
                    player.actor.handlemessage(bs.CelebrateMessage(2.0))
            scorer = self.ball.all_players_touched.get(team.id)
            assist = None
            if scorer is not None:
                self.stats.player_scored(scorer, 100, big_message=True)
                self._pstat(scorer)['goals'] += 1
                for toucher in reversed(self.ball.all_players_hitted):
                    if toucher is not scorer and toucher.team is team:
                        assist = toucher
                        self._pstat(toucher)['assists'] += 1
                        break
                minute = max(1, int(self._football_minute()))
                self._goal_events.append(
                    (team.id, scorer.getname(), minute))
            if self._ui is not None and self.broadcast_events:
                try:
                    sname = scorer.getname() if scorer is not None else _tname(team)
                    sub = self._minute_label()
                    if assist is not None:
                        sub = f"Assist: {assist.getname()}  ·  {sub}"
                    self._ui.show_goal(
                        sname, sub, self._score_line(), tuple(team.color),
                        self._icon_of(scorer) if scorer is not None else None)
                except Exception:
                    pass
            self._goal_celebration(index)
            if team.score >= self.score_to_win:
                self.end_game()
            else:
                bs.timer(2.8, lambda: self._periodic_stats(0))
        self.foghorn_sound.play()
        self.cheer_sound.play()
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
        if self.limited_map:
            x, y, z, v = 8.25, 0, 7, 20
            wall_scale = (0.5, 36, 10)
            Wall((x, y, -z), wall_scale)
            Wall((x, y, z), wall_scale)
            Wall((x, y + v, 0), wall_scale)
            Wall((-x, y, z), wall_scale)
            Wall((-x, y, -z), wall_scale)
            Wall((-x, y + v, 0), wall_scale)

    def on_team_join(self, team: Team) -> None:
        pass

    def get_instance_description(self) -> Union[str, Sequence]:
        return self.gd

    def kill_ball(self) -> None:
        self.ball = None

    def spawn_ball(self) -> None:
        if self.expired or self.is_transitioning_out() or self.has_ended():
            return
        self.swipsound.play()
        self.whistle_sound.play()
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
            if not self._dying():
                bs.timer(self.bsd, self.spawn_ball)
        else:
            super().handlemessage(msg)



GRASS_TINT = (0.55, 1.6, 0.55)      # multiplies the stadium texture -> greener grass
SCENE_TINT = (1.15, 1.25, 1.1)     # a little less yellow than the original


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
        self.node_fs.color = GRASS_TINT
        self.node = bs.newnode('terrain', delegate=self, attrs={
            'mesh': self.preloaddata['mesh3'],
            'color_texture': self.preloaddata['tex3'],
            'collision_mesh': self.preloaddata['collision_mesh3'],
            'materials': [shared.footing_material]})
        # The map's own lighting (exactly as in the original map file).
        gnode = bs.getactivity().globalsnode
        gnode.tint = SCENE_TINT
        gnode.ambient_color = SCENE_TINT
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
