# ba_meta require api 9
from __future__ import annotations
import math
import random
import babase
import bauiv1 as bui
import bascenev1 as bs
from os import listdir
from bascenev1lib import maps
from typing import TYPE_CHECKING
from bascenev1lib.actor.zoomtext import ZoomText
from bascenev1lib.actor.playerspaz import PlayerSpaz
from bascenev1lib.actor.spaz import Spaz
from bascenev1lib.gameutils import SharedObjects
from bauiv1lib import party
if TYPE_CHECKING:
    from typing import Any, Sequence, Dict, Type, List, Optional, Union, Tuple

"All Rights Reserved. Tell us if you want this game in servers."
"From HWProgram, completely developed and it is ready to be published."
"Not mine, this mod was made by PABL0S. Pro-stadium visual upgrade added."

import os as _os
import struct as _struct
import zlib as _zlib

# ---------------------------------------------------------------------------
# Textures
# ---------------------------------------------------------------------------
# 1) Classic ball texture: the previous version of this plugin already wrote
#    'soccerBallClassic.png' into the user's ba_data/textures folder, so it is
#    simply re-used here. If the ball ever shows up plain white, paste the old
#    _CLASSIC_BALL_TEXTURE_B64 block + writer back in right here.
#
# 2) Mowing-stripe textures are generated procedurally (pure Python, no base64).
#    They are greyscale on purpose: the floor colour tints them, so the colour
#    picker in the settings window keeps working live.

STRIPE_BANDS = 12          # number of grass bands along the pitch
STRIPE_DARK = 214          # 255 = light band, this value = dark band


def _make_png(width: int, height: int, pixel_fn) -> bytes:
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            v = pixel_fn(x, y)
            raw += bytes((v, v, v))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (_struct.pack('>I', len(data)) + tag + data +
                _struct.pack('>I', _zlib.crc32(tag + data) & 0xffffffff))

    return (b'\x89PNG\r\n\x1a\n' +
            chunk(b'IHDR', _struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)) +
            chunk(b'IDAT', _zlib.compress(bytes(raw), 9)) +
            chunk(b'IEND', b''))


_stripe_textures_ready = False
try:
    _texture_dir = _os.path.join(
        babase.app.env.python_directory_user, 'ba_data', 'textures')
    _os.makedirs(_texture_dir, exist_ok=True)

    def _band_u(x, y):
        return 255 if int(x / 1024 * STRIPE_BANDS) % 2 == 0 else STRIPE_DARK

    def _band_v(x, y):
        return 255 if int(y / 1024 * STRIPE_BANDS) % 2 == 0 else STRIPE_DARK

    with open(_os.path.join(_texture_dir, 'soccerStripesU.png'), 'wb') as _f:
        _f.write(_make_png(1024, 8, _band_u))
    with open(_os.path.join(_texture_dir, 'soccerStripesV.png'), 'wb') as _f:
        _f.write(_make_png(8, 1024, _band_v))
    _stripe_textures_ready = True
except Exception as _texture_error:
    print('Fifa17: could not install stripe textures:', _texture_error)


def _get_classic_ball_texture():
    try:
        return bs.gettexture('soccerBallClassic')
    except Exception as _texture_error:
        print('Fifa17: classic ball texture unavailable:', _texture_error)
        return bs.gettexture('white')


try:
    textures_dir = listdir("ba_data/textures")
    meshes_dir = listdir("ba_data/meshes")
    textures = [i.split('.')[0] for i in textures_dir]
    meshes = [i.split('.')[0] for i in meshes_dir]
except Exception:
    textures = []
    meshes = []


# ---------------------------------------------------------------------------
# Customisation (editable live from the settings window)
# ---------------------------------------------------------------------------
class SoccerMapCustomization:
    """Appearance overrides for the Soccer Stadium map.

    wall_*  -> surrounding stands/enclosure
    floor_* -> the pitch (floor_color tints the mowing stripes)
    goal_*  -> goal frame / outer boards mesh
    """

    wall_color: tuple = (0.07, 0.04, 0.035)     # dark stands, like a night stadium
    wall_texture: Optional[str] = None
    floor_color: tuple = (0.10, 0.52, 0.14)
    floor_texture: Optional[str] = None          # None -> mowing stripes
    goal_color: tuple = (0.30, 0.10, 0.09)       # dark wood boards + red-ish posts
    goal_texture: Optional[str] = None

    stripes_enabled: bool = True
    # 'length' = bands change along the pitch (x axis), 'width' = along z.
    # If the stripes look rotated on your build, flip this one value.
    stripe_direction: str = 'length'

    TEXTURE_PRESETS = [
        ('Plain (solid color)', 'white'),
        ('None (engine default)', None),
        ('Hockey Stadium', 'hockeyStadium'),
        ('Football Stadium', 'footballStadium'),
        ('Bomb Sticky', 'bombStickyColor'),
        ('Bomb Color', 'bombColor'),
    ]

    COLOR_PRESETS = [
        ('White', (1.0, 1.0, 1.0)),
        ('Cream', (1.0, 0.97, 0.85)),
        ('Red', (1.0, 0.15, 0.15)),
        ('Blue', (0.2, 0.45, 1.0)),
        ('Green', (0.0, 0.7, 0.0)),
        ('Yellow', (1.0, 0.9, 0.0)),
        ('Purple', (0.6, 0.2, 0.85)),
        ('Black', (0.06, 0.06, 0.06)),
    ]


def _resolve_floor_texture():
    cfg = SoccerMapCustomization
    if cfg.floor_texture:
        name = cfg.floor_texture
    elif cfg.stripes_enabled and _stripe_textures_ready:
        name = ('soccerStripesU' if cfg.stripe_direction == 'length'
                else 'soccerStripesV')
    else:
        name = 'white'
    try:
        return bs.gettexture(name)
    except Exception:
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
        self._original_tex = activity.ball_tex
        bs.animate(self.node, 'mesh_scale',
                   {0: 0, 0.2: 0.33, 0.26: self.mesh_scale})

    def handlemessage(self, msg: Any) -> Any:
        if isinstance(msg, bs.DieMessage):
            assert self.node
            self.node.delete()
            activity = self._activity()
            if activity and not msg.immediate:
                activity.handlemessage(BallDiedMessage(self))
        elif isinstance(msg, bs.OutOfBoundsMessage):
            activity = self._activity()
            if activity.gk_mode:
                activity.handle_ball_wall_collide()
            assert self.node
            self.node.position = self.spawn_pos
        elif isinstance(msg, bs.HitMessage):
            assert self.node
            assert msg.force_direction is not None
            s_player = msg.get_source_player(Player)
            x = 1
            if s_player is not None:
                activity = self._activity()
                if activity:
                    if s_player in activity.players:
                        self.all_players_touched[s_player.team.id] = s_player
                        self.all_players_hitted.append(s_player)
                        if activity.assistant_mode:
                            if activity.activated:
                                activity.left_right = 0
                                activity.up_down = 0
                                x = 1.2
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
# Game
# ---------------------------------------------------------------------------
REFEREE_Z = -7.4                      # touchline the referee patrols
SCREEN_POS = (0.0, 5.2, -10.5)        # in-world stadium screen (x, y, z)


# ba_meta export bascenev1.GameActivity
class SoccerGame(bs.TeamGameActivity[Player, Team]):

    creator = "HWProgram"
    name = 'Soccer'
    description = "Score some goals. \nEntirely edited by HWProgram,\nCreated by PABL0S."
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
            ('Classic Black & White', 8),
        ], default=8),
        bs.BoolSetting('Epic SlowMotion', True),
        bs.BoolSetting('Map Limits (Invisible Walls)', False),
        bs.BoolSetting('Map Posters', False),
        bs.BoolSetting('Night Mode', True),
        bs.BoolSetting('Invincible Players', True),
        bs.BoolSetting('Enable Pickup', False),
        bs.BoolSetting('Icy Ground', False),
        bs.BoolSetting('Assisted Ball', False),
        bs.BoolSetting('Referee', True),
        bs.BoolSetting('Stadium Screen', True),
        bs.BoolSetting('Football Clock (0-90)', True),
        bs.BoolSetting('Ball Trail', True),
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

        self.map_posters = bool(settings['Map Posters'])
        self.limited_map = bool(settings['Map Limits (Invisible Walls)'])
        self.invincible_mode = bool(settings['Invincible Players'])
        self.enable_pickup = bool(settings['Enable Pickup'])
        self.icy_ground = bool(settings['Icy Ground'])
        self.slow_motion = bool(settings['Epic SlowMotion'])
        self.night_mode = bool(settings['Night Mode'])
        self.score_to_win = int(settings['Target Score'])
        self.time_limit = float(settings['Game Time'])
        self.referee_enabled = bool(settings['Referee'])
        self.stadium_screen = bool(settings['Stadium Screen'])
        self.football_clock = bool(settings['Football Clock (0-90)'])
        self.ball_trail = bool(settings['Ball Trail'])

        self._mezo_player_stats: Dict[int, dict] = {}
        self._match_intro_nodes: list = []
        self._screen_actors: list = []
        self._goal_log: List[str] = []
        self._referee: Optional[Spaz] = None
        self._referee_timer: Optional[bs.Timer] = None
        self._referee_respawning = False
        self._scr_t1 = self._scr_t2 = self._scr_s1 = self._scr_s2 = None
        self._scr_clock = self._scr_log = None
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
        self.ball_sound = bs.getsound('footImpact01')
        self.emojis = ["\ue043", "\ue04f", '\ue046', '\ue048']
        self.expressions = ['SUUIIII!', 'CALMA CALMA', 'BOOOM!', 'GOOOOAAL!']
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
        self._custom_time_text: Optional[bs.NodeActor] = None
        self._custom_time_update_timer = None
        self._custom_time_end_timer: Optional[bs.Timer] = None
        self._rd_hud_nodes: list = []
        self.scoreboard = None

        self.red_dot_y = 9 / 1000
        self.rainbow_animate = {0: (1, 0, 0), 0.5: (1, 1, 0), 1: (0, 1, 0),
                                1.5: (0, 1, 1), 2: (0, 0, 1),
                                2.5: (1, 0, 1), 3: (1, 0, 0)}
        self.bsd = 3.0
        self.ctt = 0.03
        self.att = self.ctt
        self.glt = 0.1
        self.gtt = self.ctt
        self.sgt = 0.2
        self.gd = "Hit The Ball Towards The Goal To Score."
        self.hdag = 'Score a Goal'
        self.hd = f"Score {self.score_to_win} Goals."
        self.gmgd = f"Save Your Goal « LEVEL : {self.gk_level} »"
        self.gmhd = f"Goal Keeper Mode « LEVEL : {self.gk_level} »"
        self.gmbsd = 0.5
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
        bs.getsound('crowdChant').play()
        self.map_highlights()
        self._setup_rd_scoreboard()
        self._show_match_intro()
        self._setup_custom_time_display()
        self._build_stadium_screen()
        self._spawn_referee()
        self.ball_spawn_pos = self.map.get_flag_position(None)

        if self.gk_mode:
            self.gk_setup()
        else:
            self.update_scoreboard()
            self.spawn_ball()

    def on_transition_in(self) -> None:
        super().on_transition_in()
        activity = bs.getactivity()
        shared = SharedObjects.get()
        gnode = activity.globalsnode
        if hasattr(self.map, 'node') and self.map.node:
            self.map.node.materials = [shared.footing_material]
        gnode.slow_motion = self.slow_motion
        gnode.tint = (0.82, 0.86, 0.96) if self.night_mode else (1.0, 1.0, 1.0)
        try:
            if self.night_mode:
                gnode.vignette_outer = (0.30, 0.32, 0.42)
                gnode.vignette_inner = (0.95, 0.95, 0.97)
        except Exception:
            pass
        activity.map.is_hockey = bool(self.icy_ground)

    def spawn_player(self, player: Player) -> None:
        spaz = self.spawn_player_spaz(player)
        if self.invincible_mode:
            spaz.impact_scale = 0
        spaz.equip_boxing_gloves()
        spaz.connect_controls_to_player(enable_pickup=bool(self.enable_pickup))
        return spaz

    # ------------------------------------------------------------------
    # Match clock helpers
    # ------------------------------------------------------------------
    def _elapsed(self) -> float:
        return max(0.0, bs.basetime() - self._custom_time_start)

    def _football_minute(self) -> float:
        if self.time_limit > 0:
            return min(90.0, self._elapsed() / self.time_limit * 90.0)
        return min(90.0, self._elapsed() / 60.0)

    # ------------------------------------------------------------------
    # HUD
    # ------------------------------------------------------------------
    def _show_match_intro(self) -> None:
        if self.gk_mode or len(self.teams) < 2:
            return
        node = bs.newnode('text', attrs={
            'v_attach': 'top', 'h_attach': 'center', 'h_align': 'center',
            'color': (0.68, 0.70, 0.74, 0.9), 'flatness': 0.5,
            'shadow': 0.8, 'scale': 0.85, 'position': (0, -198),
            'text': 'VS',
        })
        self._match_intro_nodes.append(bs.NodeActor(node))
        bs.animate(node, 'opacity', {0.0: 0.0, 0.35: 1.0, 1.45: 1.0, 2.0: 0.0})
        bs.timer(2.1, lambda: [n.node.delete() for n in self._match_intro_nodes
                               if n and n.node])

    def _show_goal_stats(self, scorer) -> None:
        stat = self._mezo_player_stats.get(
            id(scorer), {"goals": 0, "assists": 0, "touches": 0})
        try:
            name = scorer.getname()
        except Exception:
            name = 'PLAYER'
        label = (f'GOAL!  {name}\n'
                 f'GOALS  {stat["goals"]}     '
                 f'ASSISTS  {stat["assists"]}     '
                 f'TOUCHES  {stat["touches"]}')
        node = bs.newnode('text', attrs={
            'v_attach': 'top', 'h_attach': 'center', 'h_align': 'center',
            'color': (0.20, 1.0, 0.35, 1.0), 'flatness': 0.35,
            'shadow': 0.8, 'position': (0, -330), 'scale': 0.95,
            'text': label,
        })
        bs.animate(node, 'opacity', {0.0: 0.0, 0.2: 1.0, 3.0: 1.0, 3.6: 0.0})
        bs.timer(3.7, node.delete)

    def _show_goal_effect(self, goal_index: int, color=(1.0, 0.48, 0.12)) -> None:
        try:
            goal_key = 'goal1' if goal_index == 0 else 'goal2'
            box = self.map.defs.boxes[goal_key]
            gx, gy, gz = box[0], box[1], box[2]
            pos = (gx, gy + 0.8, gz)
            bs.emitfx(chunk_type='spark', position=pos, count=45,
                      scale=1.8, spread=1.5)
            bs.emitfx(chunk_type='smoke', position=pos, count=18,
                      scale=1.0, spread=0.8)
            flash = bs.newnode('light', attrs={
                'position': pos, 'color': color,
                'radius': 5.0, 'height_attenuated': False,
            })
            bs.animate(flash, 'intensity',
                       {0.0: 0.0, 0.12: 2.2, 0.35: 0.8, 0.8: 0.0})
            bs.timer(0.9, flash.delete)
            for i in range(5):
                beam = bs.newnode('light', attrs={
                    'position': (gx, gy + 7.0, gz - 2.0 + i),
                    'color': color,
                    'radius': 2.2, 'height_attenuated': False,
                })
                bs.animate(beam, 'position', {
                    0.0: (gx, gy + 7.0, gz - 2.0 + i),
                    0.55: (gx, gy + 0.6, gz - 2.0 + i)})
                bs.animate(beam, 'intensity',
                           {0.0: 0.0, 0.18: 1.8, 0.55: 0.0})
                bs.timer(0.7, beam.delete)
        except Exception as exc:
            print('FIFA goal celebration effect error:', exc)

    def _setup_rd_scoreboard(self) -> None:
        if self.gk_mode:
            return
        attrs = {
            'v_attach': 'top', 'h_attach': 'center', 'h_align': 'center',
            'color': (1.0, 1.0, 1.0, 1.0), 'flatness': 0.4,
            'shadow': 0.7, 'position': (0, -28), 'scale': 1.0, 'text': ''
        }

        def make_text(text: str, pos: tuple, color: tuple, scale: float):
            a = dict(attrs)
            a.update({'text': text, 'position': pos, 'color': color,
                      'scale': scale})
            node = bs.newnode('text', attrs=a)
            self._rd_hud_nodes.append(bs.NodeActor(node))
            return node

        self._rd_team1_text = make_text(self.teams[0].name, (-250, -28), self.teams[0].color, 0.85)
        self._rd_score1_text = make_text(str(self.teams[0].score), (-70, -28), (1, 1, 1, 1), 1.25)
        self._rd_star_text = make_text('★', (0, -28), (0.72, 0.85, 1.0, 1), 1.15)
        self._rd_score2_text = make_text(str(self.teams[1].score), (70, -28), (1, 1, 1, 1), 1.25)
        self._rd_team2_text = make_text(self.teams[1].name, (250, -28), self.teams[1].color, 0.85)

    def _setup_custom_time_display(self) -> None:
        self._custom_time_start = bs.basetime()
        if self.time_limit <= 0:
            return
        self._custom_time_text = bs.NodeActor(
            bs.newnode('text', attrs={
                'v_attach': 'top', 'h_attach': 'center', 'h_align': 'center',
                'color': (1.0, 1.0, 1.0, 1.0), 'flatness': 0.5,
                'shadow': 0.5, 'position': (0, -62), 'scale': 1.0, 'text': '',
            }))
        self._custom_time_end = self._custom_time_start + self.time_limit
        self._custom_time_update_timer = bs.BaseTimer(
            0.05, self._update_custom_time_display, repeat=True)
        self._custom_time_end_timer = bs.BaseTimer(
            self.time_limit, self._check_custom_time_end)
        self._update_custom_time_display()

    def _check_custom_time_end(self) -> None:
        remaining = max(0.0, self._custom_time_end - bs.basetime())
        if remaining <= 0.05:
            self.end_game()
        else:
            self._custom_time_end_timer = bs.BaseTimer(
                remaining, self._check_custom_time_end)

    def _clock_text(self) -> str:
        if self.football_clock:
            fm = self._football_minute()
            mm = int(fm)
            ss = int((fm - mm) * 60)
            return f'{mm:02d}:{ss:02d}'
        remaining = max(0.0, self._custom_time_end - bs.basetime())
        total_seconds = int(remaining + 0.999)
        minutes, seconds = divmod(total_seconds, 60)
        return f'{minutes:02d}:{seconds:02d}'

    def _update_custom_time_display(self) -> None:
        if self._custom_time_text is None or not self._custom_time_text.node:
            return
        text = self._clock_text()
        self._custom_time_text.node.text = text
        if self._scr_clock is not None:
            try:
                self._scr_clock.text = text
            except Exception:
                pass

    def update_scoreboard(self) -> None:
        if self.gk_mode:
            return
        try:
            self._rd_team1_text.text = self.teams[0].name
            self._rd_team1_text.color = self.teams[0].color
            self._rd_score1_text.text = str(self.teams[0].score)
            self._rd_score2_text.text = str(self.teams[1].score)
            self._rd_team2_text.text = self.teams[1].name
            self._rd_team2_text.color = self.teams[1].color
        except Exception:
            pass
        try:
            if self._scr_s1 is not None:
                self._scr_s1.text = str(self.teams[0].score)
                self._scr_s2.text = str(self.teams[1].score)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Stadium screen (in-world jumbotron + goal log)
    # ------------------------------------------------------------------
    def _build_stadium_screen(self) -> None:
        if not self.stadium_screen or self.gk_mode or len(self.teams) < 2:
            return
        sx, sy, sz = SCREEN_POS

        def mk(text, x, color, scale, y=sy, h='center'):
            n = bs.newnode('text', attrs={
                'text': text, 'in_world': True, 'position': (x, y, sz),
                'scale': scale, 'color': color, 'h_align': h,
                'v_align': 'center', 'shadow': 1.0, 'flatness': 1.0,
            })
            self._screen_actors.append(bs.NodeActor(n))
            return n

        self._scr_t1 = mk(self.teams[0].name, sx - 3.6, self.teams[0].color, 0.020)
        self._scr_s1 = mk('0', sx - 1.2, (1, 1, 1), 0.042)
        mk(':', sx, (1, 1, 1), 0.042)
        self._scr_s2 = mk('0', sx + 1.2, (1, 1, 1), 0.042)
        self._scr_t2 = mk(self.teams[1].name, sx + 3.6, self.teams[1].color, 0.020)
        self._scr_clock = mk('00:00', sx, (1.0, 0.25, 0.2), 0.022, y=sy - 1.0)
        self._scr_log = mk('', sx + 7.0, (0.92, 0.96, 1.0), 0.013,
                           y=sy + 0.2, h='left')

    def _log_goal(self, scorer) -> None:
        try:
            name = scorer.getname()
        except Exception:
            name = 'PLAYER'
        minute = max(1, int(self._football_minute()))
        self._goal_log.append(f'{name}  {minute}\'')
        lines = self._goal_log[-6:]
        if self._scr_log is not None:
            try:
                self._scr_log.text = 'GOALS\n' + '\n'.join(lines)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Referee
    # ------------------------------------------------------------------
    def _spawn_referee(self) -> None:
        if not self.referee_enabled or self.gk_mode:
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
            ref.handlemessage(bs.StandMessage((0.0, 1.0, REFEREE_Z), 0.0))
            # The referee never blocks players or the ball.
            ghost = bs.Material()
            ghost.add_actions(
                conditions=(('they_have_material', shared.player_material),
                            'or',
                            ('they_have_material', self.ball_material),
                            'or',
                            ('they_have_material', shared.object_material)),
                actions=('modify_node_collision', 'collide', False))
            ref.node.materials = tuple(ref.node.materials) + (ghost,)
            # Floating name tag.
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

    def _update_referee(self) -> None:
        ref = self._referee
        if ref is None or not ref.node:
            if not self._referee_respawning and not self.has_ended():
                self._referee_respawning = True
                self._referee = None
                bs.timer(2.0, self._spawn_referee)
            return
        try:
            bx = 0.0
            if self.ball is not None and self.ball.node:
                bx = self.ball.node.position[0]
            pos = ref.node.position
            tx = max(-6.5, min(6.5, bx * 0.8))
            dx = tx - pos[0]
            dz = REFEREE_Z - pos[2]
            ref.node.move_left_right = max(-0.5, min(0.5, dx * 0.5))
            ref.node.move_up_down = max(-0.5, min(0.5, -dz * 0.5))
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
                            break
                    self._show_goal_stats(scorer)
                    self._log_goal(scorer)
                self._show_goal_effect(index, tuple(scoring_team.color))
                try:
                    ZoomText('GOOOAL!', lifespan=2.2, position=(0, 230),
                             color=(1.0, 0.85, 0.2),
                             trailcolor=(1.0, 0.4, 0.0, 0.0),
                             scale=1.0, flash=True, trail=True).autoretain()
                except Exception:
                    pass
                if team.score >= self.score_to_win:
                    self.end_game()
        bs.getsound('foghorn').play()
        bs.getsound('cheer').play()
        self.ball.scored = True
        bs.timer(1.0, self.kill_ball)
        self.update_scoreboard()

    def backflip_player(self, player) -> None:
        pp = player.actor.node.position
        pv = player.actor.node.velocity
        pr = player.actor.node.run
        player.actor.node.handlemessage('impulse', pp[0], pp[1] - 3, pp[2], pv[0], pv[1], pv[2], 50 * pr, 10 * pr, 0, 0, pv[0], pv[1], pv[2])
        player.actor.node.handlemessage('impulse', pp[0], pp[1] - 4, pp[2], pv[0], pv[1], pv[2], 50 * pr, 20 * pr, 0, 0, pv[0], pv[1], pv[2])
        player.actor.node.handlemessage('impulse', pp[0], pp[1] - 5, pp[2], 0, 10, 0, 50, 20, 0, 0, 0, 10, 0)
        bs.emitfx(chunk_type='sweat', position=pp, count=12, scale=3.0, spread=0.6)
        bs.emitfx(chunk_type='sweat', position=pp, velocity=(pv[0] * 5, pv[1] * 2, pv[2]), count=random.randrange(12, 20), scale=2.4, spread=0.40)
        bs.emitfx(chunk_type='spark', position=pp, count=12, scale=1.0, spread=0.4)

    def follow_ball(self) -> None:
        ball = self.ball
        if ball is None or not ball.node:
            return
        pos = ball.node.position
        try:
            self.red_dot.node.position = (pos[0], self.red_dot_y, pos[2])
        except Exception:
            pass
        if ball.node.gravity_scale == 0:
            if str(pos[0])[:5] != str(ball.spawn_pos[0])[:5]:
                ball.node.gravity_scale = ball.gravity
        if self.ball_trail:
            try:
                vel = ball.node.velocity
                speed = (vel[0] ** 2 + vel[2] ** 2) ** 0.5
                if speed > 7.0:
                    bs.emitfx(chunk_type='spark', position=pos, count=1,
                              scale=0.35, spread=0.06)
            except Exception:
                pass
        bs.timer(0.03, self.follow_ball)

    # ------------------------------------------------------------------
    def map_highlights(self) -> None:
        if self.gk_mode:
            Text('Saves', 0.03, (0.35, 2, -6), (0, 1, 0), 1.5)
            Text('Goals', 0.03, (-2.2, 2, -6), (1, 0, 0), 1.5)
            Text('Total', 0.03, (3.9, 2, -6), (0.3, 1, 1), 1.5)
            self.gk_saves_num_txt = Text('0', 0.03, (1.1, 1, -6), (0, 1, 0), 1.5)
            self.gk_goals_num_txt = Text('0', 0.03, (-1.5, 1, -6), (1, 0, 0), 1.5)
            self.gk_total_num_txt = Text('0.0%', 0.03, (4, 1, -6), (1, 0, 0.1), 1.5)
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
        elif self.map_posters:
            Text(self.team1.name, 0.03, (-3.5, 2, -6), self.team1.color, 1.5)
            Text(self.team2.name, 0.03, (1.3, 2, -6), self.team2.color, 1.5)
            self.team1_score_txt = Text(str(self.team1.score), 0.035, (-1.3, 1, -6), self.team1.color, 1.5)
            self.team2_score_txt = Text(str(self.team2.score), 0.035, (0.7, 1, -6), self.team2.color, 1.5)
            Text('VS', 0.03, (-0.5, 2, -6), (1, 1, 1, 0.7), 1.5)
            Text(':', 0.03, (-0.15, 1.1, -6), (1, 1, 1, 0.7), 1.5)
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

    def create_red_dot(self) -> None:
        self.red_dot = Dot((0, self.red_dot_y, 0), [0.2])

    def kill_ball(self) -> None:
        try:
            self.red_dot.node.delete()
        except Exception:
            pass
        self.ball = None

    def spawn_ball(self) -> None:
        if self.gk_mode:
            try:
                if not self.red_dot.node:
                    self.create_red_dot()
            except Exception:
                self.create_red_dot()
            self.ball = Ball(position=(0, 0, 0), is_area_of_interest=False)
            self.follow_ball()
            return
        bs.getsound('swip').play()
        bs.getsound('refWhistle').play()
        assert self.ball_spawn_pos is not None
        self.ball = Ball(position=self.ball_spawn_pos, is_area_of_interest=True)
        self.create_red_dot()
        self.follow_ball()
        light = bs.newnode('light', attrs={
            'position': self.ball_spawn_pos,
            'height_attenuated': False,
            'color': (1, 0, 0),
        })
        bs.animate(light, 'intensity', {0.0: 0, 0.25: 1, 0.5: 0}, loop=False)
        bs.timer(1.0, light.delete)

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
        force_x = 15
        force_y = 3
        force_z = random.uniform(-2.7, 2.7)
        self.ball.node.handlemessage(
            'impulse', 0, 0, 0, 3, 3, 3,
            magnitude, velocity_magnitude, 0, 0,
            force_x, force_y, force_z)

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
        explosion_color = (random.random(), random.random(), random.random())
        explosion_radius = {self.gk_easy: 2, self.gk_medium: 3,
                            self.gk_hard: 4}[self.gk_mode]
        bs.newnode('explosion', attrs={
            'position': bs.getcollision().position,
            'color': explosion_color,
            'radius': explosion_radius
        })
        bs.timer(self.gmbsd, self.gk_setup)


# ---------------------------------------------------------------------------
# Map
# ---------------------------------------------------------------------------
class SoccerMap(maps.HockeyStadium):

    name = 'Soccer Stadium'

    @classmethod
    def get_preview_texture_name(cls) -> str:
        return 'hockeyStadiumPreview'

    @classmethod
    def is_flat_ground(cls) -> bool:
        return True

    @classmethod
    def on_preload(cls) -> Any:
        data: dict[int, Any] = {
            'meshes': (
                bs.getmesh('hockeyStadiumOuter'),
                bs.getmesh('hockeyStadiumInner'),
                bs.getmesh('hockeyStadiumStands')),
            'vr_fill_mesh': bs.getmesh('footballStadiumVRFill'),
            'collision_mesh': bs.getcollisionmesh('hockeyStadiumCollide'),
            'tex': bs.gettexture('hockeyStadium'),
            'stands_tex': bs.gettexture('footballStadium')
        }
        material = bs.Material()
        data['ice_material'] = material
        return data

    def __init__(self) -> None:
        super().__init__()
        shared = SharedObjects.get()
        gnode = bs.getactivity().globalsnode
        cfg = SoccerMapCustomization
        self.use_fixed_vr_overlay = False
        self.node.materials = [shared.footing_material]

        # Outer boards + goal frames.
        self.node.color = cfg.goal_color
        self.node.color_texture = bs.gettexture(cfg.goal_texture or 'white')
        # Stands.
        self.stands.color = cfg.wall_color
        self.stands.color_texture = bs.gettexture(cfg.wall_texture or 'white')
        # Pitch: tinted greyscale mowing stripes.
        self.floor.color = cfg.floor_color
        self.floor.color_texture = _resolve_floor_texture()
        gnode.floor_reflection = False

        self._build_pitch_lines()
        self._build_night_sky()
        self._build_floodlights()

    # ------------------------------------------------------------------
    def _build_pitch_lines(self) -> None:
        line_color = (1, 1, 1)
        line_thickness = 0.12

        def _dot(x, z, diameter):
            bs.newnode('locator', attrs={
                'shape': 'circle',
                'position': (x, 0.02, z),
                'size': [diameter],
                'color': line_color,
                'opacity': 1.0,
                'drawShadow': False,
                'draw_beauty': True,
            })

        def _line(x0, z0, x1, z1, thickness=line_thickness):
            length = ((x1 - x0) ** 2 + (z1 - z0) ** 2) ** 0.5
            spacing = thickness * 0.55
            steps = max(1, int(length / spacing))
            for i in range(steps + 1):
                t = i / steps
                _dot(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, thickness)

        def _arc(cx, cz, r, a0, a1, keep=None, thickness=line_thickness):
            steps = max(8, int(abs(a1 - a0) * r / (thickness * 0.5)))
            for i in range(steps + 1):
                a = a0 + (a1 - a0) * i / steps
                x = cx + r * math.cos(a)
                z = cz + r * math.sin(a)
                if keep is None or keep(x, z):
                    _dot(x, z, thickness)

        def _box_outline(front_x, inward_dir, depth, width):
            back_x = front_x + inward_dir * depth
            half_w = width / 2.0
            _line(front_x, -half_w, front_x, half_w)
            _line(back_x, -half_w, back_x, half_w)
            _line(front_x, -half_w, back_x, -half_w)
            _line(front_x, half_w, back_x, half_w)

        pitch_half_length = None
        for goal_key in ('goal1', 'goal2'):
            box = self.defs.boxes.get(goal_key)
            if box is None:
                continue
            front_x = box[0]
            inward = 1.0 if front_x < 0 else -1.0
            _box_outline(front_x, inward, depth=2.0, width=4.0)    # goal area
            _box_outline(front_x, inward, depth=4.0, width=7.5)    # penalty area
            # Penalty spot + penalty arc ("D") outside the box.
            spot_x = front_x + inward * 2.9
            _dot(spot_x, 0.0, 0.24)
            box_edge = front_x + inward * 4.0
            _arc(spot_x, 0.0, 1.9, 0.0, 2 * math.pi,
                 keep=lambda x, z, e=box_edge, d=inward: (x - e) * d > 0.02)
            if pitch_half_length is None or abs(front_x) > pitch_half_length:
                pitch_half_length = abs(front_x)

        # Centre circle, centre spot, halfway line.
        bs.newnode('locator', attrs={
            'shape': 'circleOutline', 'position': (0.0, 0.02, 0.0),
            'size': [2.8], 'color': line_color, 'opacity': 1.0,
            'drawShadow': False, 'draw_beauty': True})
        _dot(0.0, 0.0, 0.3)
        pitch_half_width = 8.0
        _line(0.0, -pitch_half_width, 0.0, pitch_half_width)

        if pitch_half_length is not None:
            L, W = pitch_half_length, pitch_half_width
            _line(-L, -W, L, -W, 0.14)
            _line(-L, W, L, W, 0.14)
            _line(-L, -W, -L, W, 0.14)
            _line(L, -W, L, W, 0.14)
            # Corner arcs.
            r = 0.65
            _arc(-L, -W, r, 0.0, math.pi / 2)
            _arc(L, -W, r, math.pi / 2, math.pi)
            _arc(L, W, r, math.pi, 1.5 * math.pi)
            _arc(-L, W, r, 1.5 * math.pi, 2 * math.pi)

    def _build_night_sky(self) -> None:
        """Twinkling stars in the dark void behind the stadium."""
        rnd = random.Random(7)
        for _ in range(150):
            ang = rnd.uniform(0, 2 * math.pi)
            r = rnd.uniform(26, 75)
            pos = (math.cos(ang) * r * 1.3, rnd.uniform(-3.5, -0.5),
                   math.sin(ang) * r)
            node = bs.newnode('locator', attrs={
                'shape': 'circle', 'position': pos,
                'size': [rnd.uniform(0.12, 0.4)],
                'color': rnd.choice(((1, 1, 1), (0.8, 0.9, 1.0), (1, 0.95, 0.8))),
                'opacity': 1.0, 'drawShadow': False, 'draw_beauty': True})
            t = rnd.uniform(0.7, 1.6)
            bs.animate(node, 'opacity', {
                0.0: rnd.uniform(0.3, 1.0),
                t: rnd.uniform(0.05, 0.5),
                t * 2: rnd.uniform(0.3, 1.0)}, loop=True)

    def _build_floodlights(self) -> None:
        """Four corner floodlights that add a soft stadium glow."""
        for sx in (-1, 1):
            for sz in (-1, 1):
                bs.newnode('light', attrs={
                    'position': (sx * 10.5, 6.5, sz * 8.5),
                    'color': (1.0, 0.96, 0.85),
                    'radius': 6.0,
                    'intensity': 0.55,
                    'height_attenuated': False,
                    'volume_intensity_scale': 1.6})


# ---------------------------------------------------------------------------
# Settings UI
# ---------------------------------------------------------------------------
class SoccerCustomizeWindow(bui.Window):
    """Tabbed UI: walls / floor / goals, applied live to a running match."""

    _TABS = ('walls', 'floor', 'goals')
    _TAB_PREFIX = {'walls': 'wall', 'floor': 'floor', 'goals': 'goal'}
    _TAB_ICONS = {'walls': '🧱 Walls', 'floor': '🌱 Floor', 'goals': '🥅 Goals'}
    _TAB_THEME = {
        'walls': (0.3, 0.5, 0.85),
        'floor': (0.3, 0.75, 0.35),
        'goals': (0.85, 0.3, 0.3),
    }

    def __init__(self, origin_widget: 'bui.Widget | None' = None):
        self._width = 760
        self._height = 680
        self._current_tab = 'walls'
        self._tab_buttons: Dict[str, bui.Widget] = {}
        self._content_widgets: List[bui.Widget] = []
        self._r_field = None
        self._g_field = None
        self._b_field = None
        self._tex_field = None
        self._stripe_btn = None
        self._dir_btn = None

        uiscale = bui.app.ui_v1.uiscale
        scale = (1.7 if uiscale is bui.UIScale.SMALL else
                 1.25 if uiscale is bui.UIScale.MEDIUM else 1.0)

        scale_origin = None
        if origin_widget is not None:
            transition = 'in_scale'
            scale_origin = origin_widget.get_screen_space_center()
        else:
            transition = 'in_right'

        super().__init__(root_widget=bui.containerwidget(
            size=(self._width, self._height),
            transition=transition,
            scale_origin_stack_offset=scale_origin,
            scale=scale,
        ))
        bui.containerwidget(parent=self._root_widget,
                            size=(self._width, self._height),
                            color=(0.09, 0.1, 0.13))
        bui.textwidget(
            parent=self._root_widget,
            position=(self._width * 0.5, self._height - 40),
            size=(0, 0), h_align='center', v_align='center',
            text='⚽ Soccer Stadium Customization',
            maxwidth=self._width - 80, scale=1.25, color=(0.85, 0.95, 1.0))
        self._cancel_button = bui.buttonwidget(
            parent=self._root_widget, position=(20, self._height - 60),
            size=(90, 40), scale=0.8, label='Close',
            on_activate_call=self._on_close)
        bui.containerwidget(edit=self._root_widget,
                            cancel_button=self._cancel_button)
        bui.containerwidget(
            parent=self._root_widget,
            position=(20, self._height - 68),
            size=(self._width - 40, 2), color=(0.35, 0.4, 0.5))

        tab_width = 160
        start_x = (self._width - tab_width * len(self._TABS)) * 0.5
        for i, tab in enumerate(self._TABS):
            btn = bui.buttonwidget(
                parent=self._root_widget,
                position=(start_x + i * tab_width, self._height - 105),
                size=(tab_width - 10, 40),
                label=self._TAB_ICONS[tab],
                color=self._TAB_THEME[tab] if tab == self._current_tab
                else (0.3, 0.32, 0.38),
                on_activate_call=babase.CallStrict(self._set_tab, tab))
            self._tab_buttons[tab] = btn

        self._status_text = bui.textwidget(
            parent=self._root_widget,
            position=(self._width * 0.5, 150), size=(0, 0),
            h_align='center', v_align='center', scale=0.75,
            maxwidth=self._width - 60, color=(0.7, 0.9, 1.0), text='')
        bui.textwidget(
            parent=self._root_widget,
            position=(self._width * 0.5, 30), size=(0, 0),
            h_align='center', v_align='center', scale=0.7,
            color=(0.6, 0.9, 0.6),
            text='✅ Changes apply instantly to a match already in'
                 ' progress — no need to reload the map.')
        self._build_tab_content()

    def _set_tab(self, tab: str) -> None:
        if tab == self._current_tab:
            return
        self._current_tab = tab
        for t, btn in self._tab_buttons.items():
            bui.buttonwidget(
                edit=btn,
                color=self._TAB_THEME[t] if t == tab else (0.3, 0.32, 0.38))
        self._build_tab_content()

    def _clear_content(self) -> None:
        for w in self._content_widgets:
            if w:
                w.delete()
        self._content_widgets = []

    def _build_tab_content(self) -> None:
        self._clear_content()
        tab = self._current_tab
        prefix = self._TAB_PREFIX[tab]
        cfg = SoccerMapCustomization
        cur_color = getattr(cfg, f'{prefix}_color')
        cur_tex = getattr(cfg, f'{prefix}_texture')

        col_h = 620 if tab == 'floor' else 520
        col_w = self._width - 80
        scroll = bui.scrollwidget(
            parent=self._root_widget, position=(20, 195),
            size=(self._width - 40, 360))
        self._content_widgets.append(scroll)
        col = bui.containerwidget(parent=scroll, size=(col_w, col_h),
                                  color=(0.1, 0.1, 0.15))
        y = col_h - 20

        # --- Mowing stripes controls (floor tab only) ---
        if tab == 'floor':
            self._stripe_btn = bui.buttonwidget(
                parent=col, position=(20, y - 40), size=(250, 40),
                label=self._stripe_label(),
                on_activate_call=self._toggle_stripes)
            self._dir_btn = bui.buttonwidget(
                parent=col, position=(285, y - 40), size=(250, 40),
                label=self._dir_label(),
                on_activate_call=self._toggle_direction)
            y -= 60

        bui.textwidget(parent=col, position=(20, y), size=(0, 0),
                       h_align='left', v_align='center',
                       text='🎨 Quick colors:', scale=0.8)
        y -= 30

        swatch_size = 46
        per_row = 8
        for i, (_cname, color) in enumerate(cfg.COLOR_PRESETS):
            x = 20 + (i % per_row) * (swatch_size + 8)
            bui.buttonwidget(
                parent=col, position=(x, y - swatch_size),
                size=(swatch_size, swatch_size), label='', color=color,
                on_activate_call=babase.CallStrict(self._apply_color, tab, color))
        y -= swatch_size + 30

        bui.textwidget(
            parent=col, position=(20, y), size=(0, 0),
            h_align='left', v_align='center',
            text='🖌️ Custom RGB (0-255 or 0-1, e.g. "5 2 1" or "0.2 0.8 1"):',
            scale=0.65)
        y -= 45
        for i, (label, default) in enumerate(
                (('R', cur_color[0]), ('G', cur_color[1]), ('B', cur_color[2]))):
            fx = 20 + i * 100
            bui.textwidget(parent=col, position=(fx, y + 15), size=(0, 0),
                           h_align='left', v_align='center', text=label,
                           scale=0.7)
            field = bui.textwidget(
                parent=col, position=(fx + 20, y), size=(65, 36),
                editable=True, text=f'{default:.2f}', max_chars=8,
                v_align='center')
            if i == 0:
                self._r_field = field
            elif i == 1:
                self._g_field = field
            else:
                self._b_field = field
        bui.buttonwidget(
            parent=col, position=(340, y - 3), size=(180, 42),
            label='Apply Color',
            on_activate_call=babase.CallStrict(self._apply_custom_color, tab))
        y -= 70

        bui.textwidget(
            parent=col, position=(20, y), size=(0, 0),
            h_align='left', v_align='center',
            text='🧵 Quick textures (shown as they actually look in-game):',
            scale=0.7)
        y -= 100

        tex_btn_w, tex_btn_h = 130, 80
        for i, (tname, tex) in enumerate(cfg.TEXTURE_PRESETS):
            x = 20 + i * (tex_btn_w + 10)
            btn_kwargs = dict(
                parent=col, position=(x, y), size=(tex_btn_w, tex_btn_h),
                label=tname if tex is None else '',
                on_activate_call=babase.CallStrict(self._apply_texture, tab, tex))
            if tex is not None:
                try:
                    btn_kwargs['texture'] = bs.gettexture(tex)
                except Exception:
                    btn_kwargs['label'] = tname
            bui.buttonwidget(**btn_kwargs)
            bui.textwidget(
                parent=col, position=(x + tex_btn_w * 0.5, y - 14),
                size=(0, 0), h_align='center', v_align='center',
                scale=0.55, text=tname)
        y -= 60

        bui.textwidget(
            parent=col, position=(20, y), size=(0, 0),
            h_align='left', v_align='center',
            text='⌨️ Or type any texture name from your BombSquad install:',
            scale=0.65)
        y -= 46
        self._tex_field = bui.textwidget(
            parent=col, position=(20, y), size=(320, 36), editable=True,
            text=cur_tex or '', max_chars=40, v_align='center')
        bui.buttonwidget(
            parent=col, position=(350, y - 3), size=(170, 42),
            label='Apply Texture',
            on_activate_call=babase.CallStrict(self._apply_custom_texture, tab))
        bui.buttonwidget(
            parent=col, position=(530, y - 3), size=(150, 42),
            label='Clear Texture',
            on_activate_call=babase.CallStrict(self._apply_texture, tab, None))

    # --- stripe helpers ---
    def _stripe_label(self) -> str:
        on = SoccerMapCustomization.stripes_enabled
        return f"🌿 Mowing Stripes: {'ON' if on else 'OFF'}"

    def _dir_label(self) -> str:
        d = SoccerMapCustomization.stripe_direction
        return f"↔ Stripe Direction: {d}"

    def _toggle_stripes(self) -> None:
        cfg = SoccerMapCustomization
        cfg.stripes_enabled = not cfg.stripes_enabled
        if cfg.stripes_enabled:
            cfg.floor_texture = None
        bui.buttonwidget(edit=self._stripe_btn, label=self._stripe_label())
        self._set_status('Mowing stripes ' +
                         ('enabled.' if cfg.stripes_enabled else 'disabled.'))
        self._live_apply()

    def _toggle_direction(self) -> None:
        cfg = SoccerMapCustomization
        cfg.stripe_direction = ('width' if cfg.stripe_direction == 'length'
                                else 'length')
        bui.buttonwidget(edit=self._dir_btn, label=self._dir_label())
        self._set_status(f'Stripe direction: {cfg.stripe_direction}.')
        self._live_apply()

    def _set_status(self, msg: str) -> None:
        bui.textwidget(edit=self._status_text, text=msg)

    def _apply_color(self, tab: str, color) -> None:
        setattr(SoccerMapCustomization, f'{self._TAB_PREFIX[tab]}_color', color)
        self._set_status(f'{tab.capitalize()} color updated.')
        self._live_apply()

    def _apply_custom_color(self, tab: str) -> None:
        prefix = self._TAB_PREFIX[tab]
        try:
            r = float(bui.textwidget(query=self._r_field))
            g = float(bui.textwidget(query=self._g_field))
            b = float(bui.textwidget(query=self._b_field))
        except Exception:
            self._set_status('Enter valid numbers for R, G and B.')
            return
        if r > 1.0 or g > 1.0 or b > 1.0:
            r, g, b = r / 255.0, g / 255.0, b / 255.0
        r = max(0.0, min(1.0, r))
        g = max(0.0, min(1.0, g))
        b = max(0.0, min(1.0, b))
        setattr(SoccerMapCustomization, f'{prefix}_color', (r, g, b))
        self._set_status(f'{tab.capitalize()} color set to'
                         f' ({r:.2f}, {g:.2f}, {b:.2f}).')
        self._live_apply()

    def _apply_texture(self, tab: str, tex) -> None:
        setattr(SoccerMapCustomization, f'{self._TAB_PREFIX[tab]}_texture', tex)
        self._set_status(
            f'{tab.capitalize()} texture '
            + (f"set to '{tex}'." if tex else 'cleared (stripes/color only).'))
        self._live_apply()

    def _apply_custom_texture(self, tab: str) -> None:
        prefix = self._TAB_PREFIX[tab]
        name = bui.textwidget(query=self._tex_field).strip()
        if not name:
            self._set_status('Type a texture name first.')
            return
        try:
            bs.gettexture(name)
        except Exception:
            self._set_status(f"Texture '{name}' isn't available on this install.")
            return
        setattr(SoccerMapCustomization, f'{prefix}_texture', name)
        self._set_status(f"{tab.capitalize()} texture set to '{name}'.")
        self._live_apply()

    def _live_apply(self) -> None:
        cfg = SoccerMapCustomization
        try:
            activity = bs.getactivity()
        except Exception:
            return
        m = getattr(activity, 'map', None)
        if not isinstance(m, SoccerMap):
            return
        try:
            m.node.color = cfg.goal_color
            m.node.color_texture = bs.gettexture(cfg.goal_texture or 'white')
            m.stands.color = cfg.wall_color
            m.stands.color_texture = bs.gettexture(cfg.wall_texture or 'white')
            m.floor.color = cfg.floor_color
            m.floor.color_texture = _resolve_floor_texture()
        except Exception:
            pass

    def _on_close(self) -> None:
        bui.containerwidget(edit=self._root_widget, transition='out_scale')


class SoccerPartyWindow(party.PartyWindow):
    """Adds a quick-access 'Soccer-Settings' button to the party window."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        bui.buttonwidget(
            parent=self._root_widget, size=(130, 35),
            label='Soccer-Settings', button_type='square',
            position=(-15, 120),
            on_activate_call=lambda: SoccerCustomizeWindow())


# ba_meta export babase.Plugin
class HWProgram(babase.Plugin):

    def __init__(self) -> None:
        party.PartyWindow = SoccerPartyWindow

    def has_settings_ui(self) -> bool:
        return True

    def show_settings_ui(self, source_widget: 'bui.Widget | None') -> None:
        SoccerCustomizeWindow(origin_widget=source_widget)


bs._map.register_map(SoccerMap)
