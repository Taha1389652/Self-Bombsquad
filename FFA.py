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
    if isinstance(x, str):
        return x
    try:
        return x.evaluate()
    except Exception:
        return str(x)


def _tname(team) -> str:
    return _s(team.name)


def _get_classic_ball_texture():
    return bs.gettexture('white')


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
        self.light = bs.newnode('light', attrs={
            'position': self.spawn_pos, 'color': (1, 1, 1),
            'radius': 0.11, 'intensity': 0.35,
            'volume_intensity_scale': 0.3})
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
            if self.light:
                self.light.delete()
            activity = self.getactivity(doraise=False)
            if activity and not msg.immediate:
                activity.handlemessage(BallDiedMessage(self))
        elif isinstance(msg, bs.OutOfBoundsMessage):
            if self.node:
                self.node.position = self.spawn_pos
                self.node.velocity = (0.0, 0.0, 0.0)
        elif isinstance(msg, bs.HitMessage):
            assert self.node
            assert msg.force_direction is not None
            s_player = msg.get_source_player(Player)
            power = 1.0
            if s_player is not None:
                activity = self.getactivity(doraise=False)
                if activity and s_player in activity.players:
                    self.all_players_touched[s_player.team.id] = s_player
                    self.all_players_hitted.append(s_player)
                    activity.on_touch(s_player, True)
                    power = activity.shot_power
            self.node.handlemessage(
                'impulse',
                msg.pos[0], msg.pos[1], msg.pos[2],
                msg.velocity[0], msg.velocity[1], msg.velocity[2],
                power * msg.magnitude,
                power * msg.velocity_magnitude,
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
    'center': ('center', 'center'),
    'bottomLeft': ('left', 'bottom'),
    'bottomRight': ('right', 'bottom'),
}
_TK: dict = {}


_WeakCall = getattr(babase, 'WeakCallStrict', None) or babase.WeakCall


class _UI:

    def __init__(self) -> None:
        self.items: list = []
        self.sizes: dict = {}
        self.fx: list = []
        self.icons: set = set()
        self.main = None

    def fx_img(self, attach, x, y, w, h, color, tex='white'):
        n = bs.newnode('image', attrs={
            'texture': bs.gettexture(tex), 'absolute_scale': True,
            'attach': attach, 'position': (x, y), 'scale': (w, h),
            'color': tuple(color)[:3], 'opacity': 0.0})
        self.fx.append(n)
        return n

    def pop(self, cx, cy, d) -> None:
        """Opens from a thin line, then text and faces spring into place."""
        u = d * 2.0
        line, opened = 0.18 * u, 0.42 * u
        box = ((0.0, 0.02, 0.07), (line, 1.0, 0.07), (opened, 1.0, 1.0))
        order = 0
        for n, op, (x, y) in self.items:
            try:
                size = self.sizes[id(n)]
                t0 = line + (0.1 + 0.03 * (order % 10)) * u
                if not isinstance(size, tuple):
                    order += 1
                    off = -90 if x < cx else 90
                    bs.animate(n, 'opacity', {0.0: 0.0, t0: op})
                    bs.animate(n, 'scale', {
                        0.0: 0.0, t0: 0.0, t0 + 0.2 * u: size * 1.28,
                        t0 + 0.34 * u: size})
                    bs.animate_array(n, 'position', 2, {
                        0.0: (x + off, y), t0: (x + off, y),
                        t0 + 0.34 * u: (x, y)})
                elif id(n) in self.icons:
                    order += 1
                    big = (size[0] * 1.35, size[1] * 1.35)
                    bs.animate(n, 'opacity', {0.0: 0.0, t0: op})
                    bs.animate_array(n, 'scale', 2, {
                        0.0: (0, 0), t0: (0, 0), t0 + 0.22 * u: big,
                        t0 + 0.38 * u: size})
                    bs.animate_array(n, 'position', 2, {0.0: (x, y)})
                else:
                    bs.animate(n, 'opacity', {0.0: 0.0, 0.05 * u: op})
                    bs.animate_array(n, 'position', 2, {
                        t: (cx + (x - cx) * kx, cy + (y - cy) * ky)
                        for t, kx, ky in box})
                    bs.animate_array(n, 'scale', 2, {
                        t: (size[0] * kx, size[1] * ky) for t, kx, ky in box})
            except Exception:
                pass

    def unpop(self, cx, cy, d) -> None:
        """Text shrinks away, the box folds to a line and snaps shut."""
        box = ((0.0, 1.0, 1.0), (d * 0.3, 1.0, 1.0),
               (d * 0.65, 1.04, 0.07), (d, 0.0, 0.07))
        for n, op, (x, y) in self.items:
            try:
                size = self.sizes[id(n)]
                if not isinstance(size, tuple):
                    bs.animate(n, 'scale', {
                        0.0: size, d * 0.15: size * 1.15, d * 0.45: 0.0})
                elif id(n) in self.icons:
                    bs.animate_array(n, 'scale', 2, {
                        0.0: size, d * 0.45: (0, 0)})
                else:
                    bs.animate_array(n, 'position', 2, {
                        t: (cx + (x - cx) * kx, cy + (y - cy) * ky)
                        for t, kx, ky in box})
                    bs.animate_array(n, 'scale', 2, {
                        t: (size[0] * kx, size[1] * ky) for t, kx, ky in box})
                    bs.animate(n, 'opacity', {
                        0.0: op, d * 0.85: op, d: 0.0})
            except Exception:
                pass
        for n in self.fx:
            try:
                n.delete()
            except Exception:
                pass
        self.fx = []

    def img(self, attach, x, y, w, h, color, tex='white', opacity=1.0):
        n = bs.newnode('image', attrs={
            'texture': bs.gettexture(tex), 'absolute_scale': True,
            'attach': attach, 'position': (x, y), 'scale': (w, h),
            'color': tuple(color)[:3], 'opacity': 0.0})
        self.items.append((n, opacity, (x, y)))
        self.sizes[id(n)] = (w, h)
        return n

    def icon(self, attach, x, y, size, icon, opacity=1.0):
        n = bs.newnode('image', attrs={
            'texture': icon['texture'], 'tint_texture': icon['tint_texture'],
            'tint_color': icon['tint_color'], 'tint2_color': icon['tint2_color'],
            'mask_texture': bs.gettexture('characterIconMask'),
            'absolute_scale': True, 'attach': attach, 'position': (x, y),
            'scale': (size, size), 'opacity': 0.0})
        self.items.append((n, opacity, (x, y)))
        self.sizes[id(n)] = (size, size)
        self.icons.add(id(n))
        return n

    def rrect(self, attach, x, y, w, h, r, color, opacity=1.0) -> None:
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
        self.sizes[id(n)] = scale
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
        if self.main is not None:
            self.unpop(self.main[1], self.main[2], dur)
        else:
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
        for n in [i[0] for i in self.items] + self.fx:
            try:
                n.delete()
            except Exception:
                pass
        self.items = []
        self.fx = []


class _Broadcast:

    NAVY = (0.03, 0.04, 0.10)

    MAX_SECS = 5.0
    GAP_SECS = 3.0
    FADE_SECS = 0.5
    SLOT_Y = 70

    def __init__(self, act: 'SoccerGame') -> None:
        self.act = act
        self.panel: Optional[_UI] = None
        self._cur_prio = 0
        self._cur_start = 0.0
        self._cur: Optional[_UI] = None
        self._pending: Optional[tuple] = None
        self._free_at = 0.0
        self.clock = self.score = self.half = None
        self._later: list = []
        self._poll_timer = None
        self._time_bar = None
        self._poss: list = []
        self._poss_text: list = []
        self._cards: list = []
        self._card_gen = 0

    def build_panel(self) -> None:
        a = self.act
        t1, t2 = a.teams[0], a.teams[1]
        c1, c2 = tuple(t1.color)[:3], tuple(t2.color)[:3]
        d1 = tuple(c * 0.55 for c in c1)
        d2 = tuple(c * 0.55 for c in c2)
        gold = self.GOLD
        cx = 360
        ui = _UI()
        self.panel = ui

        ui.rrect('topLeft', cx, -54, 428, 58, 23, (0.0, 0.0, 0.0), 0.22)
        ui.rrect('topLeft', cx, -54, 414, 46, 17, gold, 0.95)
        ui.rrect('topLeft', cx, -54, 408, 40, 14, self.NAVY)
        ui.rrect('topLeft', cx - 124, -54, 150, 34, 11, d1)
        ui.rrect('topLeft', cx + 124, -54, 150, 34, 11, d2)
        ui.img('topLeft', cx - 124, -41, 132, 2, (1, 1, 1), 'white', 0.3)
        ui.img('topLeft', cx + 124, -41, 132, 2, (1, 1, 1), 'white', 0.3)
        ui.rrect('topLeft', cx - 196, -54, 7, 26, 3, c1)
        ui.rrect('topLeft', cx + 196, -54, 7, 26, 3, c2)
        ui.text('topLeft', cx - 122, -54, _tname(t1), (1, 1, 1), 0.78,
                maxwidth=118, shadow=1.0)
        ui.text('topLeft', cx + 122, -54, _tname(t2), (1, 1, 1), 0.78,
                maxwidth=118, shadow=1.0)
        ui.rrect('topLeft', cx, -54, 100, 38, 13, gold)
        ui.rrect('topLeft', cx, -54, 94, 32, 11, (1, 1, 1))
        self.score = ui.text('topLeft', cx, -54, '0 : 0', (0.03, 0.03, 0.1),
                             1.05)

        ui.rrect('topLeft', cx, -21, 104, 26, 10, gold, 0.95)
        ui.rrect('topLeft', cx, -21, 100, 22, 8, (0.07, 0.12, 0.40))
        self.clock = ui.text('topLeft', cx, -20, '00:00', (1, 1, 1), 0.64)
        self._time_bar = ui.fx_img('topLeft', cx - 42, -29, 0, 2, gold)
        self._time_bar.opacity = 1.0

        ui.rrect('topLeft', cx, -88, 96, 22, 11, (0.85, 0.1, 0.12))
        dot = ui.img('topLeft', cx - 32, -88, 7, 7, (1, 1, 1), 'circle')
        ui.text('topLeft', cx + 4, -88, 'RANKED', (1, 1, 1), 0.45)

        ui.rrect('topLeft', cx, -108, 250, 12, 6, self.NAVY, 0.9)
        self._poss = []
        for color in (c1, c2):
            bar = ui.fx_img('topLeft', cx, -108, 120, 5, color)
            bar.opacity = 1.0
            self._poss.append(bar)
        ui.text('topLeft', cx - 143, -108, '0%', (1, 1, 1), 0.42)
        self._poss_text = [ui.items[-1][0]]
        ui.text('topLeft', cx + 143, -108, '0%', (1, 1, 1), 0.42)
        self._poss_text.append(ui.items[-1][0])
        self.set_possession(None)

        def _blink() -> None:
            bs.animate(dot, 'opacity', {
                0.0: 1.0, self._sim(0.6): 0.15, self._sim(1.2): 1.0},
                loop=True)
        self.later(1.4, _blink)
        self.later(3.0, self._idle_shine)
        ui.pop(cx, -60, self._sim(0.8))

    def set_time(self, part: float) -> None:
        try:
            if self._time_bar is not None:
                width = 84.0 * max(0.0, min(1.0, part))
                self._time_bar.scale = (width, 2)
                self._time_bar.position = (360 - 42 + width / 2, -29)
        except Exception:
            pass

    def set_possession(self, share: Optional[float]) -> None:
        try:
            if share is None:
                first, second, left, right = 0, 0, 0.0, 0.0
            else:
                share = max(0.0, min(1.0, share))
                first = int(round(100.0 * share))
                second = 100 - first
                left = 240.0 * share
                right = 240.0 - left
            self._poss[0].scale = (left, 5)
            self._poss[0].position = (240 + left / 2, -108)
            self._poss[1].scale = (right, 5)
            self._poss[1].position = (480 - right / 2, -108)
            self._poss_text[0].text = f'{first}%'
            self._poss_text[1].text = f'{second}%'
        except Exception:
            pass

    def set_clock(self, text: str) -> None:
        try:
            if self.clock is not None:
                self.clock.text = text
        except Exception:
            pass

    def set_score(self, a: int, b: int) -> None:
        try:
            if self.score is not None and self.score.text != f'{a} : {b}':
                self.score.text = f'{a} : {b}'
                if a + b:
                    self._score_fx()
        except Exception:
            pass

    def _score_fx(self) -> None:
        t = self._sim(0.16)
        bs.animate(self.score, 'scale', {
            0.0: 1.0, t: 1.9, t * 2: 0.85, t * 3: 1.2, t * 4: 1.0})
        bs.animate_array(self.score, 'color', 3, {
            0.0: (0.9, 0.5, 0.0), t * 6: (0.03, 0.03, 0.1)})
        ui = _UI()
        self._burst(ui, 'topLeft', 360, -54, 130, 45,
                    (self.GOLD, (1, 1, 1)), 18, 1.0)
        self.later(1.6, ui.delete)

    def _idle_shine(self) -> None:
        if self.act._dying():
            return
        ui = _UI()
        self._shine(ui, 'topLeft', 360, -54, 404, 38, 0.0)
        self.later(1.0, ui.delete)
        self.later(7.0, self._idle_shine)

    def set_half(self, a: int, b: int) -> None:
        if self.panel is None or self.half is not None:
            return
        try:
            gold = (1.0, 0.78, 0.22)
            x, y = 360 + 138, -88
            ui = _UI()
            ui.rrect('topLeft', x, y, 172, 24, 12, gold)
            ui.rrect('topLeft', x, y, 168, 20, 10, self.NAVY)
            ui.rrect('topLeft', x - 38, y, 88, 18, 9, gold)
            ui.text('topLeft', x - 38, y, '2ND HALF', self.NAVY, 0.46,
                    maxwidth=80, shadow=0.0)
            self.half = ui.text('topLeft', x + 45, y, f'HT  {a} - {b}',
                                (1, 1, 1), 0.48, maxwidth=72)
            ui.pop(x, y, self._sim(0.7))
            self._burst(ui, 'topLeft', x, y, 100, 30,
                        (gold, (1, 1, 1)), 16)
            self._shine(ui, 'topLeft', x, y, 172, 24, 0.7)
            self.panel.items += ui.items
            self.panel.fx += ui.fx
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Goal cards: shown CARD_DELAY seconds AFTER the GOAL banner is gone.
    # Every player of the scoring team gets a card (original gold design,
    # scaled down). Only the scorer's card is gold; teammates use the same
    # design in their team color.
    # ------------------------------------------------------------------
    CARD_SECS = 4.0       # how long each card stays
    CARD_PAUSE = 0.3      # pause between one card leaving and the next
    CARD_DELAY = 2.0
    CARD_SCALE = 0.7
    CARD_W, CARD_H, CARD_Y = 320.0, 128.0, 64
    CARD_MAX = 5
    GOAL_SECS = 4.5

    def show_goal_cards(self, scorer, team=None) -> None:
        if team is None and scorer is not None:
            team = scorer.team
        if team is None:
            return
        players = [p for p in team.players if p.exists()]
        if not players:
            return
        players.sort(key=lambda p: (p is not scorer,
                                    -self.act._points(self.act._pstat(p))))
        players = players[:self.CARD_MAX]
        self._clear_cards()
        self._card_gen += 1
        gen = self._card_gen
        side = team.id
        banner = min(self.GOAL_SECS, self.MAX_SECS - self.FADE_SECS)
        start = banner + self.FADE_SECS + self.CARD_DELAY
        queues = [[(p, p is scorer, side) for p in players]]
        for other in self.act.teams:
            if other is team:
                continue
            rivals = [p for p in other.players if p.exists()]
            rivals.sort(key=lambda p: -self.act._points(self.act._pstat(p)))
            queues.append([(p, False, other.id)
                           for p in rivals[:self.CARD_MAX]])
        # Both teams run at the same time, each on its own side of the
        # screen; inside a team the cards come one after another.
        for queue in queues:
            self.later(start, lambda q=queue: self._next_card(q, gen))

    def _next_card(self, queue: list, gen: int) -> None:
        """Show the next player's card; called when the previous left."""
        if gen != self._card_gen or self.act.expired or self.act._dying():
            return
        while queue:
            player, scored, side = queue.pop(0)
            if player.exists():
                self._card_in(side, player, scored, gen, queue)
                return

    def _clear_cards(self) -> None:
        for ui in self._cards:
            try:
                ui.delete()
            except Exception:
                pass
        self._cards = []

    def _card_out(self, ui: _UI) -> None:
        if ui not in self._cards:
            return
        self._cards.remove(ui)
        ui.unpop(ui.main[1], ui.main[2], self._sim(0.45))
        self.later(0.5, ui.delete)

    def _card_in(self, side: int, player, scored: bool, gen: int,
                 queue: list) -> None:
        if (gen != self._card_gen or self.act.expired or self.act._dying()
                or not player.exists()):
            return
        try:
            st = self.act._pstat(player)
            name = player.getname()
            icon = self.act._icon_of(player)
        except Exception:
            babase.print_exception()
            return
        color = tuple(self.act.teams[side].color)[:3]
        if scored:
            gold, bright = (1.0, 0.72, 0.08), (1.0, 0.93, 0.55)
            dark = (0.14, 0.09, 0.01)
        else:
            gold = color
            bright = tuple(min(1.0, c * 0.5 + 0.5) for c in color)
            dark = tuple(c * 0.15 + 0.02 for c in color)

        k = self.CARD_SCALE
        at = 'bottomLeft' if side == 0 else 'bottomRight'
        m = 1 if side == 0 else -1
        w, h = self.CARD_W * k, self.CARD_H * k
        y = self.CARD_Y
        cx = m * (w / 2 + 16)
        left = cx - w / 2
        ui = _UI()
        self._cards.append(ui)
        ui.main = (at, cx, y, w, h, gold)

        ui.rrect(at, cx, y, w + 22 * k, h + 22 * k, 27 * k, gold, 0.1)
        ui.rrect(at, cx, y, w + 13 * k, h + 13 * k, 23 * k, gold, 0.18)
        ui.rrect(at, cx, y, w + 6 * k, h + 6 * k, 20 * k, gold)
        ui.rrect(at, cx, y, w + 1 * k, h + 1 * k, 17 * k, bright)
        ui.rrect(at, cx, y, w - 4 * k, h - 4 * k, 15 * k, dark)
        for dx, width, alpha in ((-40, 34, 0.09), (6, 12, 0.14),
                                 (92, 46, 0.07)):
            streak = ui.img(at, cx + dx * k, y, width * k, h - 16 * k, gold,
                            'white', alpha)
            streak.rotate = -28.0
        for yy, width in ((y + h / 2 + 1, w * 0.45), (y - h / 2 - 1, w * 0.6)):
            ui.img(at, cx, yy, width, 2.5 * k, (1, 1, 0.85), 'white', 0.95)

        fx = left + 48 * k
        ui.img(at, fx, y + 4 * k, 92 * k, 92 * k, gold, 'circle', 0.25)
        ui.img(at, fx, y + 4 * k, 80 * k, 80 * k, bright, 'circle')
        ui.img(at, fx, y + 4 * k, 74 * k, 74 * k,
               tuple(c * 0.6 for c in color), 'circle')
        if icon is not None:
            ui.icon(at, fx, y + 4 * k, 68 * k, icon)

        tx = left + 206 * k
        ui.text(at, tx, y + 34 * k, name, (1, 1, 1), 1.05 * k,
                maxwidth=200 * k, shadow=1.0)
        ui.img(at, tx, y + 14 * k, 206 * k, 7 * k, gold, 'white', 0.25)
        ui.img(at, tx, y + 14 * k, 204 * k, 2.5 * k, bright, 'white')
        for i, (label, key) in enumerate(
                (('GOALS', 'goals'), ('SHOTS', 'shots'), ('SAVES', 'saves'))):
            sx = tx + (i - 1) * 68 * k
            ui.text(at, sx, y - 12 * k, str(st[key]), gold, 1.4 * k,
                    shadow=1.0)
            ui.text(at, sx, y - 45 * k, label, (0.82, 0.8, 0.74), 0.45 * k,
                    maxwidth=62 * k)

        if scored:
            rx, ry = cx + m * (w / 2 - 52 * k), y + h / 2 + 2 * k
            turn = -20.0 * m
            for dw, dh, col, alpha in ((12, 36, gold, 0.25), (0, 28, gold, 1.0),
                                       (-4, 23, dark, 1.0)):
                strip = ui.img(at, rx, ry, (168 + dw) * k, dh * k, col,
                               'white', alpha)
                strip.rotate = turn
            label = ui.text(at, rx, ry, 'Scored a Goal !!!', bright, 0.68 * k,
                            maxwidth=156 * k, shadow=1.0)
            label.rotate = turn

        ui.pop(cx, y, self._sim(0.55))
        self._shine(ui, at, cx, y, w, h, 0.8)
        self._shine(ui, at, cx, y, w, h, 2.6)
        if scored:
            self._burst(ui, at, cx, y, w * 0.55, h * 0.8,
                        (gold, bright, (1, 1, 1)), 22, 1.1)

        def _leave() -> None:
            self._card_out(ui)
            self.later(0.5 + self.CARD_PAUSE,
                       lambda: self._next_card(queue, gen))
        self.later(self.CARD_SECS, _leave)

    GOLD = (1.0, 0.82, 0.3)

    def show_full_time(self, header: str, winner) -> None:
        """Big end-of-match screen; winner is a team, or None for a draw."""
        self._cut()
        self._pending = None
        t1, t2 = self.act.teams[0], self.act.teams[1]
        c1, c2 = tuple(t1.color)[:3], tuple(t2.color)[:3]
        gold = self.GOLD
        color = gold if winner is None else tuple(winner.color)[:3]
        light = tuple(min(1.0, c * 0.6 + 0.45) for c in color)
        try:
            cup = babase.charstr(babase.SpecialChar.TROPHY4)
        except Exception:
            cup = ''
        at, w, h, y = 'center', 620.0, 230.0, 20.0
        ui = _UI()
        self._cur = ui
        self._cur_prio = 9
        self._cur_start = babase.apptime()
        ui.main = (at, 0, y, w, h, color)
        for i in range(3):
            self._ring(ui, at, 0, y, w, h, color, 0.3 * i)
        ui.rrect(at, 0, y, w + 26, h + 26, 42, color, 0.14)
        ui.rrect(at, 0, y, w + 8, h + 8, 34, gold)
        ui.rrect(at, 0, y, w, h, 30, self.NAVY)
        ui.rrect(at, 0, y + 80, 250, 34, 17, (0.85, 0.1, 0.12))
        ui.text(at, 0, y + 80, header, (1, 1, 1), 0.95, maxwidth=230)
        if winner is None:
            title = "IT'S A DRAW!"
            sub = 'Nobody wins this one'
        else:
            title = f'{_tname(winner).upper()} WINS!'
            sub = 'Champions of the match'
            for x in (-245, 245):
                ui.text(at, x, y + 28, cup, (1, 1, 1), 1.7)
        head = ui.text(at, 0, y + 28, title, light, 1.7, maxwidth=420,
                       shadow=1.0)
        ui.text(at, 0, y - 12, sub, (0.75, 0.82, 0.95), 0.65)
        ui.rrect(at, -185, y - 68, 190, 46, 14, tuple(c * 0.55 for c in c1))
        ui.rrect(at, 185, y - 68, 190, 46, 14, tuple(c * 0.55 for c in c2))
        ui.rrect(at, 0, y - 68, 150, 56, 18, (1, 1, 1))
        ui.text(at, -185, y - 68, _tname(t1), (1, 1, 1), 1.0, maxwidth=170)
        ui.text(at, 185, y - 68, _tname(t2), (1, 1, 1), 1.0, maxwidth=170)
        ui.text(at, 0, y - 68, f'{t1.score} : {t2.score}', (0.03, 0.03, 0.1),
                1.5, shadow=0.0)
        ui.pop(0, y, self._sim(0.65))
        flash = ui.fx_img(at, 0, y, w, h, (1, 1, 1))
        bs.animate(flash, 'opacity', {
            0.0: 0.0, self._sim(0.5): 0.0, self._sim(0.6): 0.7,
            self._sim(1.1): 0.0})
        t = self._sim(0.3)
        bs.animate_array(head, 'color', 3, {
            0.0: light, t: (1, 1, 1), t * 2: gold, t * 3: light}, loop=True)
        for start in (0.9, 2.2, 3.5):
            self._shine(ui, at, 0, y, w, h, start)
        sparks = (gold, (1, 1, 1), c1 if winner is None else color,
                  c2 if winner is None else light)
        for i, delay in enumerate((0.55, 1.1, 1.7, 2.4, 3.1, 3.8)):
            side = -1 if i % 2 else 1
            self.later(delay, lambda s=side: self._cur is ui and self._burst(
                ui, at, s * random.uniform(120, 330),
                y + random.uniform(40, 150), 130, 110, sparks, 20, 1.2))
        self.later(4.6, lambda: self._finish(ui))


    def _shine(self, ui: _UI, at, cx, y, w, h, start: float) -> None:
        t0, t1 = self._sim(start), self._sim(start + 0.6)
        left, right = cx - w / 2 + h / 3, cx + w / 2 - h / 3
        for dx, width, peak in ((0, 8, 0.3), (-11, 16, 0.12), (11, 3, 0.2)):
            n = ui.fx_img(at, left, y, width, h * 0.8, (1, 1, 1))
            bs.animate_array(n, 'position', 2, {
                t0: (left + dx, y), t1: (right + dx, y)})
            bs.animate(n, 'opacity', {
                0.0: 0.0, t0: 0.0, (t0 + t1) / 2: peak, t1: 0.0})

    def _burst(self, ui: _UI, at, x, y, rx, ry, colors, count: int,
               life: float = 0.9) -> None:
        for i in range(count):
            ang = 2 * math.pi * (i + random.random()) / count
            far = random.uniform(0.75, 1.25)
            ex, ey = math.cos(ang) * rx * far, math.sin(ang) * ry * far
            size = random.uniform(4.0, 9.0)
            n = ui.fx_img(at, x, y, size, size, colors[i % len(colors)],
                          'circle')
            d = self._sim(life * random.uniform(0.7, 1.2))
            bs.animate_array(n, 'position', 2, {
                0.0: (x, y), d * 0.55: (x + ex, y + ey),
                d: (x + ex * 1.15, y + ey - 28)})
            bs.animate(n, 'opacity', {0.0: 1.0, d * 0.6: 0.9, d: 0.0})

    def _ring(self, ui: _UI, at, x, y, w, h, color, start: float) -> None:
        t0, t1 = self._sim(start), self._sim(start + 0.6)
        n = ui.fx_img(at, x, y, w, h, color, 'circle')
        bs.animate_array(n, 'scale', 2, {
            t0: (w * 0.3, h * 0.3), t1: (w * 1.5, h * 2.2)})
        bs.animate(n, 'opacity', {
            0.0: 0.0, t0: 0.0, t0 + self._sim(0.05): 0.3, t1: 0.0})

    def _enter(self, ui: _UI, dur: float) -> None:
        if ui.main is None:
            self._show(ui, 0.25, -14)
            return
        at, x, y, w, h, color = ui.main
        ui.pop(x, y, self._sim(0.5))
        flash = ui.fx_img(at, x, y, w + 12, h + 6, (1, 1, 1))
        bs.animate(flash, 'opacity', {
            0.0: 0.0, self._sim(0.38): 0.0, self._sim(0.46): 0.55,
            self._sim(0.8): 0.0})
        self._burst(ui, at, x, y, w * 0.56, h * 0.95,
                    (color, self.GOLD, (1, 1, 1)), 14)
        self._shine(ui, at, x, y, w, h, 0.45)
        if dur > 2.0:
            self._shine(ui, at, x, y, w, h, dur - 0.9)
        lw, ly = w - h, y - h / 2 - 7
        line = ui.fx_img(at, x, ly, lw, 2.5, color)
        t0, t1 = self._sim(0.45), self._sim(dur)
        bs.animate_array(line, 'scale', 2, {t0: (lw, 2.5), t1: (0, 2.5)})
        bs.animate(line, 'opacity', {0.0: 0.0, t0: 0.9, t1: 0.9})

    def _count_up(self, ui: _UI, node, value: int, suffix: str) -> None:
        def _set(v: int) -> None:
            if self._cur is ui:
                node.text = f'{v}{suffix}'
        for i in range(1, 9):
            self.later(0.3 + i * 0.07,
                       lambda v=int(round(value * i / 8)): _set(v))

    def _cut(self) -> None:
        if self._cur is not None:
            self._cur.delete()
            self._cur = None

    def _post(self, prio: int, ttl: float, dur: float, draw,
              live: bool = False) -> None:
        now = babase.apptime()
        if live:
            if self._cur is not None:
                if self._cur_prio >= 5:
                    return
                if (self._cur_prio in (2, 3) and prio < self._cur_prio and
                        now - self._cur_start < 1.5):
                    return
                self._cut()
            self._start(dur, draw, prio)
            return
        old = self._pending
        if old is None or old[1] < now or prio >= old[0]:
            self._pending = (prio, now + ttl, dur, draw)
        self._pump()

    def _pump(self) -> None:
        now = babase.apptime()
        if (self._cur is not None or self._pending is None
                or now < self._free_at):
            return
        prio, expires, dur, draw = self._pending
        self._pending = None
        if now <= expires:
            self._start(dur, draw, prio)

    def _start(self, dur: float, draw, prio: int) -> None:
        ui = draw()
        self._cur = ui
        self._cur_prio = prio
        self._cur_start = babase.apptime()
        dur = min(dur, self.MAX_SECS - self.FADE_SECS)
        self._enter(ui, dur)
        self.later(dur,
                   lambda: self._finish(ui))

    def _finish(self, ui: _UI) -> None:
        if self._cur is not ui:
            return
        self._cur = None
        self._hide(ui, self.FADE_SECS)
        wait = self.FADE_SECS + self.GAP_SECS
        self._free_at = babase.apptime() + wait
        self.later(wait + 0.05, self._pump)

    def show_stats(self, kind: str, a: float, b: float, dur: float = 5.0,
                   percent: bool = False) -> None:
        if len(self.act.teams) < 2:
            return
        self._post(1, 15.0, dur,
                   lambda: self._draw_stats(kind, a, b, percent))

    def _draw_stats(self, kind: str, a: float, b: float,
                    percent: bool) -> _UI:
        act = self.act
        t1, t2 = act.teams[0], act.teams[1]
        ui = _UI()
        red = (0.9, 0.12, 0.12)
        y = 66
        ui.main = ('bottomCenter', 0, y, 600.0, 48.0, self.GOLD)
        ui.rrect('bottomCenter', 0, y, 618, 66, 33, red, 0.14)
        ui.rrect('bottomCenter', 0, y + 33, 150, 26, 10, red, 0.9)
        ui.rrect('bottomCenter', 0, y + 33, 146, 22, 8, self.NAVY, 1.0)
        ui.text('bottomCenter', 0, y + 33, kind, (1, 1, 1), 0.55)
        ui.rrect('bottomCenter', 0, y, 604, 48, 24, red, 0.9)
        ui.rrect('bottomCenter', 0, y, 600, 44, 22, self.NAVY, 1.0)
        ui.rrect('bottomCenter', -272, y + 3, 6, 26, 3, tuple(t1.color))
        ui.rrect('bottomCenter', 272, y + 3, 6, 26, 3, tuple(t2.color))
        ui.text('bottomCenter', -246, y + 3, _tname(t1), (1, 1, 1), 0.85,
                align='left', maxwidth=120)
        ui.text('bottomCenter', 246, y + 3, _tname(t2), (1, 1, 1), 0.85,
                align='right', maxwidth=120)
        suffix = '%' if percent else ''
        na = ui.text('bottomCenter', -118, y + 8, '0' + suffix, (1, 1, 1), 0.95)
        nb = ui.text('bottomCenter', 118, y + 8, '0' + suffix, (1, 1, 1), 0.95)
        self._count_up(ui, na, int(round(a)), suffix)
        self._count_up(ui, nb, int(round(b)), suffix)
        total = max(1e-6, a + b)
        share = 0.5 if (a + b) <= 0 else a / total
        bw, bh, by = 190.0, 8.0, y - 11
        ui.rrect('bottomCenter', 0, by, bw, bh, 4, (0.22, 0.24, 0.3))
        wl = max(0.0, min(bw, bw * share))
        t1_ = t1
        t0, t1 = self._sim(0.45), self._sim(1.1)
        for edge, width, sign, team in ((-bw / 2, wl, 1, t1_),
                                        (bw / 2, bw - wl, -1, t2)):
            if width < 1:
                continue
            bar = ui.fx_img('bottomCenter', edge, by, 0, bh,
                            tuple(team.color))
            bs.animate_array(bar, 'scale', 2, {t0: (0, bh), t1: (width, bh)})
            bs.animate_array(bar, 'position', 2, {
                t0: (edge, by), t1: (edge + sign * width / 2, by)})
            bs.animate(bar, 'opacity', {0.0: 0.0, t0: 1.0})
        return ui


    def _sim(self, t: float) -> float:
        try:
            return t * (0.3 if self.act.globalsnode.slow_motion else 1.0)
        except Exception:
            return t

    def later(self, delay: float, fn) -> None:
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
        self._pending = self._cur = None

    def show_event(self, kind: str, title: str, sub: str = '',
                   color=(1, 1, 1), dur: float = 2.8, icon=None) -> None:
        prio = {'HALF TIME': 4, 'FULL TIME': 4, 'SAVE': 3, 'SHOT': 2,
                'KICK OFF': 2, 'PLAY ON': 2}.get(kind, 1)
        ttl = 30.0 if prio == 4 else (3.0 if kind == 'PLAY ON' else 7.0)
        self._post(prio, ttl, dur, lambda: self._draw_event(
            kind, title, sub, color, icon),
            live=kind in ('SHOT', 'SAVE', 'PASS', 'STEAL'))

    def _draw_event(self, kind: str, title: str, sub: str, color,
                    icon) -> _UI:
        k = 0.8 if kind == 'SHOT' else 1.0
        ui = _UI()
        title = _s(title)
        has_i = icon is not None
        w = k * min(700.0, max(300.0, 160 + 10.5 * len(title)
                               + (56 if has_i else 0)))
        h = k * (60.0 if sub else 48.0)
        y = self.SLOT_Y
        at = 'bottomCenter'
        ui.main = (at, 0, y, w, h, tuple(color)[:3])
        ui.rrect(at, 0, y, w + 18, h + 18, (h + 18) / 2, color, 0.1)
        ui.rrect(at, 0, y, w + 10, h + 10, (h + 10) / 2, color, 0.18)
        ui.rrect(at, 0, y, w + 4, h + 4, (h + 4) / 2, color, 0.95)
        ui.rrect(at, 0, y, w, h, h / 2, self.NAVY, 1.0)
        left = -w / 2 + h / 2 - 2
        if has_i:
            s = h - 12 * k
            ui.rrect(at, left + s / 2, y, s + 4, s + 4, 10, color)
            ui.rrect(at, left + s / 2, y, s + 1, s + 1, 9,
                     (0.05, 0.05, 0.07))
            ui.icon(at, left + s / 2, y, s - 3, icon)
            left += s + 12 * k
        tagw = k * max(70.0, 22 + 8.2 * len(kind))
        tx = left + tagw / 2
        ui.rrect(at, tx, y, tagw, 24 * k, 12 * k, color)
        ui.text(at, tx, y, kind, (1, 1, 1), 0.52 * k, shadow=0.8)
        left = tx + tagw / 2 + 10 * k
        right = w / 2 - h / 2 + 4
        mid = (left + right) / 2
        if sub:
            ui.text(at, mid, y + 10 * k, title, (1, 1, 1), 0.82 * k,
                    maxwidth=right - left)
            ui.text(at, mid, y - 13 * k, sub, (0.78, 0.83, 0.93), 0.46 * k,
                    maxwidth=right - left)
        else:
            ui.text(at, mid, y, title, (1, 1, 1), 0.82 * k,
                    maxwidth=right - left)
        return ui

    def show_goal(self, name, sub, line, color, icon=None,
                  dur: float = 4.5) -> None:
        self._cut()
        if self._pending is not None and self._pending[0] < 4:
            self._pending = None
        self._start(dur, lambda: self._draw_goal(name, sub, line, color, icon), 5)

    def _draw_goal(self, name, sub, line, color, icon) -> _UI:
        ui = _UI()
        w, h, y = 440.0, 92.0, self.SLOT_Y + 30
        at = 'bottomCenter'
        ui.main = (at, 0, y, w, h, tuple(color)[:3])
        self._ring(ui, at, 0, y, w, h, color, 0.0)
        self._ring(ui, at, 0, y, w, h, self.GOLD, 0.25)
        self._ring(ui, at, 0, y, w, h, (1, 1, 1), 0.5)
        ui.rrect(at, 0, y, w + 24, h + 24, 34, color, 0.12)
        ui.rrect(at, 0, y, w + 14, h + 14, 30, self.GOLD, 0.22)
        ui.rrect('bottomCenter', 0, y, w + 5, h + 5, 26, color, 0.95)
        ui.rrect('bottomCenter', 0, y, w, h, 23.5, self.NAVY, 1.0)
        tx = 0
        if icon is not None:
            ui.rrect('bottomCenter', -w / 2 + 54, y, 66, 66, 12, color)
            ui.rrect('bottomCenter', -w / 2 + 54, y, 62, 62, 10, (0.05, 0.05, 0.07))
            ui.icon('bottomCenter', -w / 2 + 54, y, 58, icon)
            tx = 46
        tw = w - (150 if icon is not None else 50)
        title = ui.text(at, tx, y + 27, 'GOAL!', self.GOLD, 1.25, shadow=1.0)
        t = self._sim(0.18)
        bs.animate_array(title, 'color', 3, {
            0.0: self.GOLD, t: (1, 1, 1), t * 2: (1.0, 0.45, 0.15),
            t * 3: self.GOLD}, loop=True)
        for delay in (0.1, 0.7, 1.4):
            self.later(delay, lambda: self._cur is ui and self._burst(
                ui, at, random.uniform(-150, 150), y + h / 2, 130, 90,
                (color, self.GOLD, (1, 1, 1)), 18, 1.1))
        ui.text('bottomCenter', tx, y + 4, name, (1, 1, 1), 0.74, maxwidth=tw)
        ui.img('bottomCenter', tx, y - 9, min(tw, 100), 2, color, 'white', 0.9)
        ui.text('bottomCenter', tx, y - 21, sub, (0.8, 0.85, 0.95), 0.42, maxwidth=tw)
        ui.text('bottomCenter', tx, y - 36, line, (1, 1, 1), 0.44, maxwidth=tw)
        return ui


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
        bs.BoolSetting('Football Clock (0-90)', True),
        bs.BoolSetting('Ball Trail', True),
        bs.FloatChoiceSetting('Shot Power', choices=[
            ('Normal', 1.0),
            ('Strong', 1.25),
            ('Very Strong', 1.5)
        ], default=1.25),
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
        self.slow_motion = bool(settings['Epic SlowMotion'])
        self.score_to_win = int(settings['Target Score'])
        self.time_limit = float(settings['Game Time'])
        self.football_clock = bool(settings['Football Clock (0-90)'])
        self.ball_trail = bool(settings['Ball Trail'])
        self.broadcast_events = bool(settings['Broadcast Events'])
        self.shot_power = float(settings.get('Shot Power', 1.25))
        self._poss_at = 0.0
        self._tv: dict = {}
        self._finishing = False
        self._tv_timer = None
        self._decor: list = []
        self.gong_sound = bs.getsound('gong')

        self._ui: Optional[_Broadcast] = None
        self._pstats: Dict[int, dict] = {}
        self._tstat = {i: {'touches': 0, 'shots': 0, 'ot': 0, 'xg': 0.0,
                           'saves': 0, 'time': 0.0} for i in (0, 1)}
        self._goal_events: List[Tuple[int, str, int]] = []
        self._goal_x: Dict[int, float] = {}
        self._holder: Optional[Player] = None
        self._ball_vel = (0.0, 0.0, 0.0)
        self._last_shot: Tuple[int, float] = (-1, -99.0)
        self._t_poss = self._t_save = -99.0
        self._shot_struck = -99.0
        self._told: Optional[Player] = None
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
        self._goal_x = {0: float(self.map.defs.boxes['goal1'][0]),
                        1: float(self.map.defs.boxes['goal2'][0])}
        self.map_highlights()
        self._decorate()
        self._build_tv()
        if len(self.teams) >= 2:
            self._ui = _Broadcast(self)
            self._ui.build_panel()
        self.update_scoreboard()
        self._start_play()

    def _start_play(self) -> None:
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
        self._setup_hits(spaz, player)
        spaz.bomb_count = 0
        spaz.connect_controls_to_player(enable_pickup=True, enable_bomb=False)
        return spaz

    def _setup_hits(self, spaz: PlayerSpaz, player: Player) -> None:
        original = spaz.handlemessage
        team = player.team

        def _handle(msg: Any) -> Any:
            if isinstance(msg, bs.HitMessage):
                source = msg.get_source_player(Player)
                if (source is not None and source.exists()
                        and source is not player and source.team is team):
                    return None
            return original(msg)

        spaz.handlemessage = _handle

    END_SCREEN_SECS = 5.2

    def end_game(self) -> None:
        if self.has_ended() or self._finishing:
            return
        if self._ui is None or len(self.teams) < 2:
            self._deliver_results()
            return
        self._finishing = True
        self._playing = False
        self._clock_timer = None
        self._stats_timer = None
        by_score = max(t.score for t in self.teams) >= self.score_to_win
        delay = 2.8 if by_score else 0.0
        self._ui.later(delay, lambda: self._full_time(by_score))
        self._ui.later(delay + self.END_SCREEN_SECS, self._deliver_results)

    def _full_time(self, by_score: bool) -> None:
        if self.has_ended() or self._ui is None:
            return
        first, second = self.teams[0], self.teams[1]
        winner = None
        if first.score != second.score:
            winner = first if first.score > second.score else second
        try:
            self.whistle_sound.play()
            if winner is None:
                self.gong_sound.play()
            else:
                self.cheer_sound.play()
                self.chant_sound.play()
            self._ui.set_clock('FT')
            self._ui.show_full_time(
                'FULL TIME' if by_score else "TIME'S UP!", winner)
        except Exception:
            babase.print_exception()

    def _deliver_results(self) -> None:
        if self.has_ended():
            return
        results = bs.GameResults()
        for team in self.teams:
            results.set_team_score(team, team.score)
        self.end(results=results)

    def _dying(self) -> bool:
        try:
            return bool(self.expired or self._finishing or self.has_ended() or
                        self.is_transitioning_out())
        except Exception:
            return True

    def _cancel_timers(self) -> None:
        self._clock_timer = None
        self._stats_timer = None
        self._tv_timer = None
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
        if (self.time_limit > 0 and not self._dying() and
                bs.basetime() >= self._custom_time_end):
            self.end_game()
            return
        if self._ui is not None:
            self._ui.set_clock(self._clock_text())
            self._ui.set_time(self._football_minute() / 90.0)
            self._ui.set_possession(self._possession())
        if (not self._half_done and self._ui is not None and
                self._football_minute() >= 45.0 and not self._dying()):
            self._half_done = True
            self.gong_sound.play()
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
                  'xg': 0.0, 'player': player}
            self._pstats[id(player)] = st
        return st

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

            if self._is_save(tid, now):
                self._t_save = now
                shooter = self._holder
                if (shooter is not None and shooter.exists()
                        and shooter.team is not team
                        and not (self._last_shot[0] == 1 - tid
                                 and now - self._last_shot[1] < 2.5)):
                    self._record_shot(shooter, self.ball.node.position, True)
                self._tstat[tid]['saves'] += 1
                self._pstat(player)['saves'] += 1
                self._broadcast_event(
                    'SAVE', name, f'Great save · {self._minute_label()}',
                    col, 2.6, icon)

            prev = self._told if self._holder is not None else None
            self._holder = self._told = player
            if (prev is not None and prev is not player and prev.exists()
                    and now - self._t_poss > 2.2
                    and now - self._t_save > 1.0):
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
                for delay in (0.08, 0.2):
                    bs.timer(delay, lambda p=player, t=now:
                             self._eval_shot(p, t))
        except Exception:
            pass

    def _is_save(self, tid: int, now: float) -> bool:
        """The ball was flying into this team's goal when it was touched."""
        own = self._goal_x.get(1 - tid)
        ball = self.ball
        if (own is None or ball is None or not ball.node or ball.scored
                or now - self._t_save < 1.5):
            return False
        opponent_ball = (
            (self._holder is not None and self._holder.exists()
             and self._holder.team.id != tid)
            or (self._last_shot[0] == 1 - tid
                and now - self._last_shot[1] < 3.5))
        vx, vz = self._ball_vel[0], self._ball_vel[2]
        if (not opponent_ball or math.hypot(vx, vz) < 5.0
                or vx * (1 if own > 0 else -1) < 3.5):
            return False
        pos = ball.node.position
        eta = (own - pos[0]) / vx
        return 0.0 < eta < 1.8 and abs(pos[2] + vz * eta) < 2.3

    def _eval_shot(self, player: Player, struck: float) -> None:
        ball = self.ball
        if ball is None or not ball.node or self._dying():
            return
        try:
            if self._shot_struck == struck:
                return
            v = ball.node.velocity
            bp = ball.node.position
            gx = self._goal_x.get(player.team.id)
            if gx is None:
                return
            toward = v[0] * (1 if gx > 0 else -1)
            if math.hypot(v[0], v[2]) > 6.5 and toward > 4.0:
                t = (gx - bp[0]) / v[0]
                miss = abs(bp[2] + v[2] * t)
                if t > 0 and miss < 3.5:
                    self._shot_struck = struck
                    self._record_shot(player, bp, miss < 1.8)
                    self._broadcast_event(
                        'SHOT', player.getname(), self._minute_label(),
                        tuple(player.team.color), 2.0, self._icon_of(player))
        except Exception:
            babase.print_exception()

    def _record_shot(self, player: Player, pos, on_target: bool) -> None:
        tid = player.team.id
        gx = self._goal_x.get(tid, 0.0)
        st = self._pstat(player)
        st['shots'] += 1
        self._tstat[tid]['shots'] += 1
        if on_target:
            st['on_target'] += 1
            self._tstat[tid]['ot'] += 1
        d = math.hypot(pos[0] - gx, pos[2])
        xg = max(0.02, min(0.8, 0.05 + 0.55 * math.exp(-d / 4.5)))
        st['xg'] += xg
        self._tstat[tid]['xg'] += xg
        self._last_shot = (tid, bs.basetime())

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
            share = self._possession()
            if share is None:
                return
            first = int(round(100.0 * share))
            self._ui.show_stats('POSSESSION', first, 100 - first,
                                percent=True)
        else:
            self._ui.show_stats('SAVES', t0['saves'], t1['saves'])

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
        try:
            box = self.map.defs.boxes['goal1' if goal_index == 0 else 'goal2']
            pos = (box[0], box[1] + 0.8, box[2])
            bs.emitfx(chunk_type='spark', position=pos, count=60,
                      scale=1.8, spread=1.6)
            bs.emitfx(chunk_type='spark', position=(pos[0], pos[1] + 2.0, pos[2]),
                      count=40, scale=1.2, spread=2.4)
            bs.camerashake(intensity=1.6)
            scoring = 0 if goal_index == 0 else 1
            color = tuple(self.teams[scoring].color)[:3]
            for i, dz in enumerate((-1.6, 0.0, 1.6)):
                light = bs.newnode('light', attrs={
                    'position': (pos[0], 1.5, dz), 'color': color,
                    'radius': 0.35, 'intensity': 0.0})
                t = 0.1 * i
                bs.animate(light, 'intensity', {
                    0.0: 0.0, t + 0.1: 1.6, t + 0.35: 0.3, t + 0.6: 1.6,
                    t + 0.85: 0.3, t + 1.1: 1.6, t + 1.7: 0.0})
                bs.timer(2.2, light.delete)
            for delay in (0.15, 0.4, 0.65, 0.9):
                bs.timer(delay, lambda: bs.emitfx(
                    chunk_type='spark',
                    position=(pos[0] * random.uniform(0.6, 1.0), 2.5,
                              random.uniform(-3.0, 3.0)),
                    count=35, scale=1.4, spread=1.4))
            tint = tuple(0.7 * base + 0.6 * c
                         for base, c in zip((1.3, 1.2, 1.0), color))
            gnode = self.globalsnode
            bs.animate_array(gnode, 'tint', 3, {
                0.0: (1.3, 1.2, 1.0), 0.15: tint, 0.9: (1.3, 1.2, 1.0)})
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
            if scorer is not None and not scorer.exists():
                scorer = None
            assist = None
            if scorer is not None:
                self.stats.player_scored(scorer, 100, big_message=True)
                self._pstat(scorer)['goals'] += 1
                for toucher in reversed(self.ball.all_players_hitted):
                    if (toucher.exists() and toucher is not scorer
                            and toucher.team is team):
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
            if self._ui is not None:
                try:
                    self._ui.show_goal_cards(scorer, team)
                except Exception:
                    babase.print_exception()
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

    def _decorate(self) -> None:
        if len(self.teams) < 2:
            return

        def _light(pos, color, radius, intensity):
            node = bs.newnode('light', attrs={
                'position': pos, 'color': tuple(color)[:3],
                'radius': radius, 'intensity': intensity,
                'height_attenuated': False,
                'volume_intensity_scale': 0.15})
            self._decor.append(node)
            return node

        for x in (-8.45, 8.45):
            for z in (-5.3, 5.3):
                _light((x, 1.4, z), (1.0, 0.95, 0.8), 0.14, 0.45)

    TV_X, TV_Y, TV_Z = 0.0, 3.2, -5.8
    TV_W, TV_H = 5.8, 3.3
    TV_ROWS = 5
    TV_GOLD = (1.6, 1.15, 0.25)
    TV_MEDALS = ((1.5, 1.1, 0.25), (0.95, 1.05, 1.25), (1.25, 0.7, 0.35))

    def _tv_text(self, dx, dy, value, color, scale, align='center',
                 width=None):
        attrs = {
            'text': value, 'in_world': True,
            'position': (self.TV_X + dx, self.TV_Y + dy, self.TV_Z),
            'color': color, 'scale': scale, 'h_align': align,
            'v_align': 'center', 'shadow': 1.0, 'flatness': 0.4}
        if width:
            attrs['maxwidth'] = width / scale
        node = bs.newnode('text', attrs=attrs)
        self._decor.append(node)
        return node

    @staticmethod
    def _tv_char(name: str) -> str:
        try:
            return babase.charstr(getattr(babase.SpecialChar, name))
        except Exception:
            return ''

    def _tv_bob(self, node, dx, dy, lift, period, offset=0.0) -> None:
        x, y, z = self.TV_X + dx, self.TV_Y + dy, self.TV_Z
        bs.animate_array(node, 'position', 3, {
            0.0: (x, y, z), period / 2: (x, y + lift, z), period: (x, y, z)},
            loop=True, offset=offset)

    def _tv_marquee(self) -> None:
        hw, hh = self.TV_W / 2, self.TV_H / 2
        nx, ny = 26, 14
        points = [(-hw + 2 * hw * i / nx, hh) for i in range(nx)]
        points += [(hw, hh - 2 * hh * i / ny) for i in range(ny)]
        points += [(hw - 2 * hw * i / nx, -hh) for i in range(nx)]
        points += [(-hw, -hh + 2 * hh * i / ny) for i in range(ny)]
        for i, (dx, dy) in enumerate(points):
            dot = self._tv_text(dx, dy, '·', self.TV_GOLD, 0.022)
            bs.animate_array(dot, 'color', 3, {
                0.0: (2.0, 1.9, 1.2), 0.15: self.TV_GOLD,
                0.3: (0.55, 0.32, 0.05), 0.6: (2.0, 1.9, 1.2)},
                loop=True, offset=0.1 * (i % 6))

    def _tv_divider(self, dy: float) -> None:
        count = 41
        for i in range(count):
            part = i / (count - 1)
            fade = 1.0 - abs(part - 0.5) * 1.7
            dot = self._tv_text((part - 0.5) * (self.TV_W - 0.6), dy,
                                '·', self.TV_GOLD, 0.011)
            dot.opacity = max(0.15, fade)

    def _build_tv(self) -> None:
        w, h = self.TV_W, self.TV_H
        gold = self.TV_GOLD
        self._tv_marquee()

        title = 'BEST PLAYER'
        step = 0.3
        for i, letter in enumerate(title):
            if letter == ' ':
                continue
            dx = (i - (len(title) - 1) / 2) * step
            node = self._tv_text(dx, h / 2 - 0.34, letter, gold, 0.016)
            bs.animate_array(node, 'color', 3, {
                0.0: gold, 0.2: (2.0, 2.0, 1.6), 0.4: gold, 2.2: gold},
                loop=True, offset=0.09 * i)
            self._tv_bob(node, dx, h / 2 - 0.34, 0.05, 1.6, 0.09 * i)

        trophy = self._tv_char('TROPHY4') or self._tv_char('CROWN')
        for side in (-1, 1):
            dx = side * (w / 2 - 0.55)
            node = self._tv_text(dx, h / 2 - 0.4, trophy, (1, 1, 1), 0.017)
            self._tv_bob(node, dx, h / 2 - 0.4, 0.12, 1.4, 0.35 * (side + 1))

        crown = self._tv_text(0.0, h / 2 - 0.68, self._tv_char('CROWN'),
                              (1, 1, 1), 0.012)
        self._tv_bob(crown, 0.0, h / 2 - 0.68, 0.07, 1.0)
        name = self._tv_text(0.0, h / 2 - 0.98, '', (1, 1, 1), 0.0145,
                             width=w - 1.2)
        bs.animate(name, 'scale', {0.0: 0.0145, 0.8: 0.016, 1.6: 0.0145},
                   loop=True)
        self._tv = {
            'crown': crown, 'name': name, 'leader': None, 'order': [],
            'info': self._tv_text(0.0, h / 2 - 1.31, '', (0.65, 1.1, 1.6),
                                  0.0078, width=w - 0.8),
            'rows': []}

        self._tv_divider(h / 2 - 1.52)
        top = h / 2 - 1.73
        head = (0.75, 0.85, 1.3)
        self._tv_text(-w / 2 + 0.45, top, 'TOP PLAYERS', head, 0.0066,
                      'left')
        columns = (('G', 0.75), ('A', 1.15), ('SH', 1.6), ('SV', 2.08),
                   ('PTS', 2.55))
        for label, dx in columns:
            self._tv_text(dx, top, label, head, 0.0066)
        for i in range(self.TV_ROWS):
            dy = top - 0.28 - i * 0.26
            rank = self._tv_text(-w / 2 + 0.38, dy, '', (1, 1, 1), 0.009)
            bar = self._tv_text(-w / 2 + 0.66, dy, '', (1, 1, 1), 0.009)
            cells = [self._tv_text(-w / 2 + 0.84, dy, '', (1, 1, 1), 0.0088,
                                   'left', width=2.3)]
            for _label, dx in columns:
                cells.append(self._tv_text(dx, dy, '', (1, 1, 1), 0.0088))
            self._tv['rows'].append((rank, bar, cells))

        self._decor.append(bs.newnode('light', attrs={
            'position': (self.TV_X, self.TV_Y - 1.0, self.TV_Z + 0.8),
            'color': (1.0, 0.75, 0.3), 'radius': 0.2, 'intensity': 0.3,
            'volume_intensity_scale': 0.2}))

        self._update_tv()
        self._tv_timer = bs.Timer(0.3, self._update_tv, repeat=True)

    @staticmethod
    def _points(st: dict) -> int:
        return (st['goals'] * 5 + st['assists'] * 3 + st['saves'] * 2
                + st['on_target'] + st['shots'])

    def _tv_celebrate(self) -> None:
        name = self._tv['name']
        bs.animate_array(name, 'color', 3, {
            0.0: (3.0, 3.0, 2.0), 0.25: self.TV_GOLD, 0.5: (3.0, 3.0, 2.0),
            0.9: (1.0, 1.0, 1.0)})
        for dx in (-1.6, 0.0, 1.6):
            bs.emitfx(chunk_type='spark', count=22, scale=0.8, spread=0.7,
                      position=(self.TV_X + dx, self.TV_Y + 0.7, self.TV_Z))

    @staticmethod
    def _still_here(st: dict) -> bool:
        """False once the player has left the game / server."""
        try:
            player = st.get('player')
            return player is not None and bool(player.exists())
        except Exception:
            return False

    def _update_tv(self) -> None:
        if not self._tv or self.expired:
            return
        try:
            for player in self.players:
                try:
                    if player.exists():
                        self._pstat(player)
                except Exception:
                    babase.print_exception()
            for key in [k for k, v in self._pstats.items()
                        if not self._still_here(v)]:
                del self._pstats[key]
            ranked = sorted(
                self._pstats.items(),
                key=lambda kv: (self._points(kv[1]), kv[1]['goals'],
                                kv[1]['touches']),
                reverse=True)
            leader = None
            if ranked and self._points(ranked[0][1]):
                leader, best = ranked[0]
                self._tv['name'].text = best['name']
                self._tv['info'].text = (
                    f"{best['goals']} GOALS   |   {best['assists']} ASSISTS"
                    f"   |   {best['shots']} SHOTS"
                    f"   |   {best['saves']} SAVES")
            else:
                self._tv['name'].text = 'WHO WILL IT BE?'
                self._tv['info'].text = 'Score, assist or save to take the crown'
            if leader is not None and leader != self._tv['leader']:
                self._tv_celebrate()
            self._tv['leader'] = leader

            order = [key for key, _st in ranked[:self.TV_ROWS]]
            for i, (rank, bar, cells) in enumerate(self._tv['rows']):
                if i >= len(ranked):
                    for node in (rank, bar, *cells):
                        node.text = ''
                    continue
                key, st = ranked[i]
                medal = (self.TV_MEDALS[i] if i < len(self.TV_MEDALS)
                         else (0.7, 0.75, 0.85))
                rank.text = str(i + 1)
                rank.color = medal
                bar.text = '|'
                bar.color = tuple(
                    c * 1.6 for c in tuple(self.teams[st['tid']].color)[:3])
                values = (st['name'], st['goals'], st['assists'], st['shots'],
                          st['saves'], self._points(st))
                for node, value in zip(cells, values):
                    node.text = str(value)
                    node.color = (1.0, 1.0, 1.0)
                cells[-1].color = medal
                old = self._tv['order']
                if old and (i >= len(old) or old[i] != key):
                    for node in cells:
                        bs.animate(node, 'opacity',
                                   {0.0: 0.0, 0.35: 1.0})
            self._tv['order'] = order
        except Exception:
            if not self._tv.get('failed'):
                self._tv['failed'] = True
                babase.print_exception()

    def _ball_fx(self, ball: Ball, pos) -> None:
        try:
            v = self._ball_vel
            speed = math.hypot(v[0], v[2])
            color = (1.0, 1.0, 1.0)
            if self._holder is not None and self._holder.exists():
                color = tuple(self._holder.team.color)[:3]
            if ball.light:
                ball.light.position = pos
                ball.light.color = color
                ball.light.intensity = 0.3 + min(0.9, speed / 14.0)
        except Exception:
            pass

    def _carrier(self, ball: Ball) -> Optional[Player]:
        """The player holding the ball in their hands, if any."""
        for player in self.players:
            try:
                if player.is_alive() and player.actor.node.hold_node == ball.node:
                    return player
            except Exception:
                pass
        return None

    def _track_possession(self, ball: Ball) -> None:
        """Add the time since the last tick to the team that has the ball:
        whoever holds it, otherwise whoever touched it last."""
        now = bs.time()
        passed = min(0.2, max(0.0, now - self._poss_at))
        self._poss_at = now
        if ball.scored or not self._playing or self._dying():
            return
        carrier = self._carrier(ball)
        if carrier is not None:
            self._holder = carrier
        player = self._holder
        if player is not None and player.exists():
            self._tstat[player.team.id]['time'] += passed

    def _possession(self) -> Optional[float]:
        """Share of team 0 (0..1), or None before anyone has had the ball."""
        first, second = self._tstat[0]['time'], self._tstat[1]['time']
        if first + second <= 0.0:
            return None
        return first / (first + second)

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
        self._ball_fx(ball, pos)
        self._track_possession(ball)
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


class SoccerMapData:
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
        self.node_fs = bs.newnode('terrain', delegate=self, attrs={
            'mesh': self.preloaddata['mesh'],
            'color_texture': self.preloaddata['tex'],
            'collision_mesh': self.preloaddata['collision_mesh'],
            'materials': [shared.footing_material]})
        self.node_fs.color = (0.9, 1.12, 0.9)
        self.node = bs.newnode('terrain', delegate=self, attrs={
            'mesh': self.preloaddata['mesh3'],
            'color_texture': self.preloaddata['tex3'],
            'collision_mesh': self.preloaddata['collision_mesh3'],
            'materials': [shared.footing_material]})
        gnode = bs.getactivity().globalsnode
        gnode.tint = (1.3, 1.2, 1.0)
        gnode.ambient_color = (1.3, 1.2, 1.0)
        gnode.shadow_ortho = False
        gnode.vignette_outer = (0.57, 0.57, 0.57)
        gnode.vignette_inner = (0.9, 0.9, 0.9)
        self.is_hockey = False

        self._build_lines()

    def _build_lines(self) -> None:
        L, W = 7.95, 5.3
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
        for sgn in (-1, 1):
            front = sgn * L
            for depth, half in ((3.0, 4.0), (1.2, 1.8)):
                back = front - sgn * depth
                line(back, -half, back, half)
                line(front, -half, back, -half)
                line(front, half, back, half)
            spot = front - sgn * 2.3
            dot(spot, 0, 0.26, y + 0.01)
            edge = front - sgn * 3.0
            arc(spot, 0.0, 1.6, 0.0, 2 * math.pi,
                keep=lambda x, z, e=edge, d=sgn: (e - x) * d > 0.02)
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
    pass


bs._map.register_map(SoccerMap)
