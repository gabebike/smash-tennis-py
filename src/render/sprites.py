
from __future__ import annotations

import json
import math
import os

import pygame

from ..sim import court, characters

# Tabla literal de la skater de Resort extraida del ROM ($81:D26F..$81:D56B):
# poses 0..17 en assets/sprites/gimmick_skater.png (18 celdas 64x40, ancla 8,34).
SKATER_SEQ_SKATE = [0, 1, 2, 1]
SKATER_SEQ_WOBBLE = [3, 4, 5, 4]
SKATER_SEQ_FALL = [9, 10, 11, 12, 13, 13, 14, 14, 15, 15, 16, 16, 17, 17, 17, 17]
SKATER_SEQ_DASH = [6, 7, 8, 7]
SKATER_CELL_W = 64
SKATER_CELL_H = 40
SKATER_ANCHOR_X = 8
SKATER_ANCHOR_Y = 34
SKATER_GROUND_Y = 15

# Tablas literales ROM de olas, animaciones y gimmicks ($82:EC21 / $99:9396 / $81:xxxx)
BEACH_WAVE_STEPS = [
    0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9,
    10, 10, 11, 11, 12, 12, 13, 13, 14, 14, 15, 15, 16, 16, 17, 17, 18, 18, 19, 19,
    20, 20, 21, 21, 22, 22, 23, 24, 23, 24, 23, 24, 23, 24, 23, 24, 23, 24, 23, 24,
    25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 0, 0, 0, 0, 1, 1, 2,
    2, 3, 3, 4, 4, 5, 5, 4, 4, 3, 3, 2, 2, 1, 1,
]
BEACH_WAVE_PALS = [
    [[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,0],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,0],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,0],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,0],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[49,49,33],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[99,99,66],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[148,140,107],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[198,189,140],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[247,239,173],[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
    [[255,255,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255],[0,0,255]],
]
CAT_HOP_Y = [82, 84, 86, 88, 90, 92, 94, 96, 98, 100, 102, 104, 106, 108, 110, 112, 114, 116, 118, 120, 122, 124, 128, 128, 128, 128, 128, 128]
CAT_HOP_POSE = [0, 0, 1, 1, 2, 2, 3, 3, 5, 4, 6, 4, 5, 4, 4, 3, 3, 2, 2, 1, 1, 0, 7, 7, 7, 7, 7, 7]
COCO_X = [48,48,48,48,48,48,48,48, 48,48,48,48,48,48,48,49, 50,51,52,53,54,55,56,57, 58,59,60,61,62,63,64,65, 66,67,68,69,70,71,72,73, 73,74,74,75,75,76,76,77, 77,78,78,79,79,80,80,81, 81,82,82,83,83,84,84,85]
COCO_Y = [316,318,320,322,324,326,328,330, 332,334,336,338,340,340,340,338, 336,334,333,332,332,332,333,333, 334,335,336,338,340,342,344,347, 350,353,356,360,364,368,372,371, 370,369,369,368,368,369,369,370, 370,371,371,372,372,372,372,372, 372,372,372,372,372,372,372,372]
COCO_POSE = [7,7,7,7,7,7,7,7, 7,7,7,7,8,8,8,6, 6,7,7,6,6,7,7,6, 6,7,7,6,6,7,7,6, 6,7,7,6,6,7,7,6, 6,7,7,6,6,7,7,6, 6,7,7,6,6,7,7,6, 6,7,7,6,6,7,7,6]
CLIMBER_SEQ_CLIMB = [0, 0, 0, 1, 0, 0, 0, 2]
CLIMBER_SEQ_FLAG = [3, 4, 5, 5, 6, 6]
CLIMBER_SEQ_WAIT = [7, 8]

_JUEZ_CACHE = {}
_PISTA_CACHE = {}
_BG2_CACHE = {}
_AGUA_IDX_SURF = None
_AGUA_PAL_CUR = -1
_LODO_SCRATCH = None
_OLA_FRAMES = {}
_ola_tick = 0
_GIMMICK_CACHE = {}
_gimmick_tick = 0
_skater_state = 0
_skater_timer = 60
_skater_looped = False
_skater_x = -24.0
_skater_pose = 0
_crow_state = 0
_crow_side = 0
_crow_x = 36.0
_crow_y = 284.0
_crow_vx = 0.0
_crow_vy = 0.0
_crow_anim = 0
_crow_anim_t = 5
_cat_state = 0
_cat_x = 132.0
_cat_y = 80.0
_cat_vx = 0.0
_cat_timer = 0
_coco_state = 2
_coco_t = 600
_coco_seq = 0
_crab_x = 512.0
_crab_y = 136.0
_crab_dir = -1
_topbirds_state = 0
_topbirds_x = 144.0
_topbirds_y = 64.0
_topbirds_timer = 0
_hedge_state = 0
_hedge_x = 240.0
_hedge_y = 432.0
_hedge_timer = 0
_climber_state = 2
_climber_x = 256.0
_climber_y_fp = 528 * 256
_climber_t = 0
_climber_vy_fp = 0
_climber_spd = 0
_climber_flag_x = 256.0
_climber_flag_y = 396.0
_EFECTOS_CACHE = {}
_efectos_activos = []
_ultimos_golpes_totales = 0

def _cargar_sprite_efecto(nombre: str, color_override=None):
    key = (nombre, color_override)
    if key not in _EFECTOS_CACHE:
        base = None
        if (nombre, None) in _EFECTOS_CACHE:
            base = _EFECTOS_CACHE[(nombre, None)]
        else:
            ruta = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'sprites', nombre)
            if os.path.exists(ruta):
                try:
                    base = pygame.image.load(ruta).convert_alpha()
                except Exception:
                    base = None
            _EFECTOS_CACHE[(nombre, None)] = base
        if base is not None and color_override is not None:
            recol = base.copy()
            px = pygame.PixelArray(recol)
            px.replace(PELOTA_COLOR, color_override)
            del px
            _EFECTOS_CACHE[key] = recol
        else:
            _EFECTOS_CACHE[key] = base
    return _EFECTOS_CACHE[key]

def actualizar_efectos(partido):
    global _ultimos_golpes_totales, _efectos_activos
    if not partido:
        return
    gt = getattr(partido, 'golpes_totales', 0)
    if gt > _ultimos_golpes_totales:
        _ultimos_golpes_totales = gt
        ball = getattr(partido, 'ball', None)
        if ball is not None:
            es_sweet = False
            ug = getattr(partido, 'ultimo_golpe', None)
            if ug:
                sp = float(ug.get('speed', 25.0) if isinstance(ug, dict) else getattr(ug, 'speed', 25.0))
                if sp >= 28.0:
                    es_sweet = True
            _efectos_activos.append({
                'tipo': 'chispa' if es_sweet else 'impacto',
                'x': ball.x, 'y': ball.y, 'z': ball.z,
                'f': 0, 'max_f': 4
            })
    jugs = getattr(partido, 'jugadores', [])
    for j in jugs:
        dive_t = getattr(j, 'dive_t', 0.0)
        if dive_t > 0.0 and dive_t >= (0.55 - 0.05):
            _efectos_activos.append({
                'tipo': 'sudor',
                'x': j.x, 'y': 1.4, 'z': j.z,
                'f': 0, 'max_f': 12
            })
    i = 0
    while i < len(_efectos_activos):
        _efectos_activos[i]['f'] += 1
        if _efectos_activos[i]['f'] >= _efectos_activos[i]['max_f']:
            _efectos_activos.pop(i)
        else:
            i += 1

def dibujar_efectos(screen: pygame.Surface, cam):
    global _efectos_activos
    for ef in _efectos_activos:
        nom = None
        if ef['tipo'] == 'chispa':
            nom = 'efecto_chispa.png'
        elif ef['tipo'] == 'impacto':
            nom = 'efecto_impacto.png'
        elif ef['tipo'] == 'sudor':
            nom = 'efecto_sudor_brote.png' if ef['f'] < 6 else 'efecto_sudor_salpica.png'
        if not nom:
            continue
        tex = _cargar_sprite_efecto(nom)
        if tex is not None:
            pr = cam.proyectar(ef['x'], ef['z'])
            px_m = cam.px_m_vertical(ef['z']) if callable(getattr(cam, 'px_m_vertical', None)) else 25.0
            oy = int(pr[1] - ef['y'] * px_m) - 4
            ox = int(pr[0]) - 4
            screen.blit(tex, (ox, oy))


def dibujar_efecto_terreno(screen: pygame.Surface, cam, nombre: str, frame_idx: int,
                           sx: float, sy: float, oy_px: float = 0.0, color_override=None):
    tex = _cargar_sprite_efecto(nombre, color_override)
    if tex is None:
        return
    tile = tex.subsurface(pygame.Rect(int(frame_idx) * 8, 0, 8, 8))
    scale = max(1.0, float(cam.w) / 256.0)
    w_dst = max(4, int(round(8.0 * scale)))
    h_dst = max(4, int(round(8.0 * scale)))
    if w_dst != 8 or h_dst != 8:
        tile = pygame.transform.scale(tile, (w_dst, h_dst))
    ox = int(round(sx)) - w_dst // 2
    oy = int(round(sy + oy_px * scale)) - h_dst // 2
    screen.blit(tile, (ox, oy))

def _cargar_sprite_juez(nombre: str):
    if nombre not in _JUEZ_CACHE:
        ruta = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'sprites', nombre)
        if os.path.exists(ruta):
            try:
                _JUEZ_CACHE[nombre] = pygame.image.load(ruta).convert_alpha()
            except Exception:
                _JUEZ_CACHE[nombre] = None
        else:
            _JUEZ_CACHE[nombre] = None
    return _JUEZ_CACHE[nombre]

def _cargar_fondo_bg2(nombre: str, alpha: bool = True):
    if nombre not in _BG2_CACHE:
        ruta = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'fondos', nombre)
        if os.path.exists(ruta):
            try:
                img = pygame.image.load(ruta)
                _BG2_CACHE[nombre] = img.convert_alpha() if alpha else img.convert()
            except Exception:
                _BG2_CACHE[nombre] = None
        else:
            _BG2_CACHE[nombre] = None
    return _BG2_CACHE[nombre]


def _blit_256(screen: pygame.Surface, surf: pygame.Surface, x256: float, y256: float):
    sw, sh = screen.get_width(), screen.get_height()
    if sw == 256 and sh == 224:
        screen.blit(surf, (int(round(x256)), int(round(y256))))
    else:
        sx = sw / 256.0
        sy = sh / 224.0
        scaled = pygame.transform.scale(
            surf, (max(1, int(round(surf.get_width() * sx))), max(1, int(round(surf.get_height() * sy))))
        )
        screen.blit(scaled, (int(round(x256 * sx)), int(round(y256 * sy))))


def _wrap_blit_256(screen: pygame.Surface, tex: pygame.Surface, aa: int, ae: int, blend_flags: int = 0, fade: float = 1.0):
    global _LODO_SCRATCH
    if tex is None:
        return
    if _LODO_SCRATCH is None:
        _LODO_SCRATCH = pygame.Surface((256, 224), pygame.SRCALPHA)
    _LODO_SCRATCH.fill((0, 0, 0, 0))
    ox = -(aa % 512)
    oy = -((ae + 1) % 512)
    for dx in (ox, ox + 512):
        for dy in (oy, oy + 512):
            if dx + 512 > 0 and dx < 256 and dy + 512 > 0 and dy < 224:
                _LODO_SCRATCH.blit(tex, (dx, dy))
    src = _LODO_SCRATCH
    if fade < 0.999:
        src = _LODO_SCRATCH.copy()
        sc = max(0, min(255, int(round(fade * 255))))
        src.fill((sc, sc, sc, 255), special_flags=pygame.BLEND_RGBA_MULT)
    sw, sh = screen.get_width(), screen.get_height()
    if sw != 256 or sh != 224:
        src = pygame.transform.scale(src, (sw, sh))
    if blend_flags:
        screen.blit(src, (0, 0), special_flags=blend_flags)
    else:
        screen.blit(src, (0, 0))


def _dibujar_oleaje(screen, cam):
    global _ola_tick, _AGUA_IDX_SURF, _AGUA_PAL_CUR
    _ola_tick += 1
    step = (_gimmick_tick >> 2) % len(BEACH_WAVE_STEPS)
    pal_id = BEACH_WAVE_STEPS[step]
    if _AGUA_IDX_SURF is None:
        p_idx = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'fondos', 'playa_agua_idx.png')
        p_bg1 = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'fondos', 'pista_512_playa.png')
        if os.path.exists(p_idx) and os.path.exists(p_bg1):
            try:
                import numpy as np
                raw_img = pygame.image.load(p_idx).convert_alpha()
                bg1_img = pygame.image.load(p_bg1).convert()
                idx_rgb = pygame.surfarray.array3d(raw_img).swapaxes(0, 1)[:144, :512, 0]
                idx_a = pygame.surfarray.array_alpha(raw_img).swapaxes(0, 1)[:144, :512]
                bg1_rgb = pygame.surfarray.array3d(bg1_img).swapaxes(0, 1)[:144, :512].astype(np.int32)
                idx_map = np.where(idx_a > 128, np.clip((idx_rgb.astype(np.int32) + 8) // 17, 1, 15), 0)
                _AGUA_IDX_SURF = (idx_map, bg1_rgb >> 3)
            except Exception:
                _AGUA_IDX_SURF = None
    if _AGUA_IDX_SURF is not None:
        if pal_id not in _OLA_FRAMES:
            import numpy as np
            idx_map, bg1_5 = _AGUA_IDX_SURF
            pal_arr = np.array([(0, 0, 0)] + list(BEACH_WAVE_PALS[pal_id]), dtype=np.int32)
            pal_5 = pal_arr[idx_map] >> 3
            avg5 = (bg1_5 + pal_5) >> 1
            out8 = ((avg5 << 3) | (avg5 >> 2)).astype(np.uint8)
            surf = pygame.Surface((512, 144), pygame.SRCALPHA)
            pxa = pygame.surfarray.pixels3d(surf)
            aa = pygame.surfarray.pixels_alpha(surf)
            pxa[:] = out8.swapaxes(0, 1)
            aa[:] = np.where(idx_map.T > 0, 255, 0).astype(np.uint8)
            del pxa, aa
            _OLA_FRAMES[pal_id] = surf
        pan = cam.pan_px() if callable(getattr(cam, 'pan_px', None)) else getattr(cam, 'pan_px', (0, 0))
        ps = float(getattr(cam, 'pan_scale', 1.0)) or 1.0
        gx, gy = pan[0] / ps, pan[1] / ps
        _blit_256(screen, _OLA_FRAMES[pal_id], -128.0 + gx, -129.0 + gy)


def _cargar_sprite_gimmick(nombre: str):
    if nombre not in _GIMMICK_CACHE:
        ruta = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'sprites', nombre)
        if os.path.exists(ruta):
            try:
                _GIMMICK_CACHE[nombre] = pygame.image.load(ruta).convert_alpha()
            except Exception:
                _GIMMICK_CACHE[nombre] = None
        else:
            _GIMMICK_CACHE[nombre] = None
    return _GIMMICK_CACHE[nombre]


def _skater_spawn():
    global _skater_state, _skater_x, _skater_timer, _skater_looped, _skater_pose
    _skater_state = 2
    _skater_x = -24.0
    _skater_timer = 96
    _skater_looped = False
    _skater_pose = SKATER_SEQ_SKATE[0]


def _draw_gimmick_frame(screen: pygame.Surface, cam, tex: pygame.Surface, pose: int, cw: int, ch: int,
                        wx: float, wy: float, ax: int, ay: int, gx: float, gy: float, flip_h: bool = False):
    if tex is None:
        return
    frame = tex.subsurface(pygame.Rect(pose * cw, 0, cw, ch))
    if flip_h:
        frame = pygame.transform.flip(frame, True, False)
        dx = (wx - 128.0 + gx) + ax - cw
    else:
        dx = (wx - 128.0 + gx) - ax
    dy = (wy - 129.0 + gy) - ay
    _blit_256(screen, frame, dx, dy)


def _dibujar_gimmicks(screen, cam, backdrop: str, bola_pos, es_deuce: bool = False):
    global _gimmick_tick, _skater_state, _skater_timer, _skater_looped, _skater_x, _skater_pose
    global _crow_state, _crow_side, _crow_x, _crow_y, _crow_vx, _crow_vy, _crow_anim, _crow_anim_t
    global _cat_state, _cat_x, _cat_y, _cat_vx, _cat_timer
    global _coco_state, _coco_t, _coco_seq, _crab_x, _crab_y, _crab_dir
    global _topbirds_state, _topbirds_x, _topbirds_y, _topbirds_timer
    global _hedge_state, _hedge_x, _hedge_y, _hedge_timer
    global _climber_state, _climber_x, _climber_y_fp, _climber_t, _climber_vy_fp, _climber_spd, _climber_flag_x, _climber_flag_y

    _gimmick_tick += 1
    pan = cam.pan_px() if callable(getattr(cam, 'pan_px', None)) else getattr(cam, 'pan_px', (0, 0))
    ps = float(getattr(cam, 'pan_scale', 1.0)) or 1.0
    gx, gy = pan[0] / ps, pan[1] / ps

    active = False
    ball_wx = ball_wy = ball_scr_wy = -999.0
    ball_spd = 0
    bx = by = bz = 0.0
    if bola_pos is not None:
        if hasattr(bola_pos, 'x'):
            bx, by, bz = bola_pos.x, bola_pos.y, bola_pos.z
            active = bool(getattr(bola_pos, 'in_play', True))
            ball_spd = int(round((abs(getattr(bola_pos, 'vx', 0.0)) + abs(getattr(bola_pos, 'vz', 0.0))) * 16.0))
        else:
            bx, by, bz = bola_pos[0], bola_pos[1], bola_pos[2]
            active = True
        sx_p, sy_p, _ = cam.proyectar(bx, bz)
        sx_py, sy_py, _ = cam.proyectar_y(bx, bz, by)
        ball_wx = (sx_p - pan[0]) / ps + 128.0
        ball_wy = (sy_p - pan[1]) / ps + 129.0
        ball_scr_wy = (sy_py - pan[1]) / ps + 129.0

    if backdrop == 'resort':
        tex_skater = _cargar_sprite_gimmick('gimmick_skater.png')
        if tex_skater is not None:
            if _skater_state == 0:
                if es_deuce:
                    _skater_spawn()
                else:
                    _skater_timer -= 1
                    if _skater_timer <= 0:
                        _skater_spawn()
            if _skater_state in (2, 4) and bola_pos is not None:
                if bz < -12.0 and by < 2.5:
                    b_proj = cam.proyectar(bx, bz)
                    sk_scr_x = (_skater_x + gx + SKATER_ANCHOR_X) * ps
                    if abs(b_proj[0] - sk_scr_x) < 24.0 * ps:
                        _skater_state = 6
                        _skater_timer = 0
            if _skater_state == 2:
                _skater_x += 1.0
                _skater_timer -= 1
                if _skater_timer <= 0:
                    _skater_state = 4
                    _skater_timer = 32 if _skater_looped else 48
                    _skater_pose = SKATER_SEQ_WOBBLE[(_skater_timer >> 3) & 3]
                else:
                    _skater_pose = SKATER_SEQ_SKATE[(_skater_timer >> 3) & 3]
            elif _skater_state == 4:
                _skater_x += 1.0
                _skater_timer -= 1
                if _skater_timer <= 0:
                    if not _skater_looped and (_gimmick_tick & 3) != 0 and _skater_x < 150.0:
                        _skater_looped = True
                        _skater_state = 2
                        _skater_timer = 32
                        _skater_pose = SKATER_SEQ_SKATE[(_skater_timer >> 3) & 3]
                    else:
                        _skater_state = 6
                        _skater_timer = 0
                        _skater_pose = SKATER_SEQ_FALL[0]
                else:
                    _skater_pose = SKATER_SEQ_WOBBLE[(_skater_timer >> 3) & 3]
            elif _skater_state == 6:
                _skater_pose = SKATER_SEQ_FALL[min(15, _skater_timer >> 3)]
                _skater_timer += 1
                if _skater_timer >= 128:
                    _skater_state = 8
                    _skater_timer = 0
                    _skater_pose = SKATER_SEQ_DASH[0]
            elif _skater_state == 8:
                _skater_pose = SKATER_SEQ_DASH[(_skater_timer >> 1) & 3]
                _skater_x -= 3.0
                _skater_timer += 1
                if _skater_x < -64.0:
                    _skater_state = 0
                    _skater_timer = 420
            if _skater_state != 0:
                frame_surf = tex_skater.subsurface(pygame.Rect(_skater_pose * SKATER_CELL_W, 0, SKATER_CELL_W, SKATER_CELL_H))
                _blit_256(screen, frame_surf, (_skater_x + gx) - SKATER_ANCHOR_X, (SKATER_GROUND_Y + gy) - SKATER_ANCHOR_Y)

    elif backdrop == 'templo':
        if _crow_state == 0:
            _crow_x = 36.0 if _crow_side == 0 else 464.0
            _crow_y = 284.0
            _crow_state = 2
        elif _crow_state == 2:
            thresh = 32.0 if _crow_side == 0 else 416.0
            hit_crow = active and 272.0 <= ball_wy < 351.0 and thresh <= ball_wx < thresh + 64.0
            if hit_crow or (_gimmick_tick & 0x3FFF) == 0x3000:
                _crow_vx = 2.0 if (not hit_crow or ball_wx < 256.0) else -2.0
                _crow_vy = (-2.0, -1.5, -1.0, -0.5)[(_gimmick_tick >> 2) & 3]
                _crow_anim_t = 5
                _crow_anim = 0
                _crow_state = 4
        elif _crow_state == 4:
            _crow_x += _crow_vx
            _crow_y += _crow_vy
            _crow_anim_t -= 1
            if _crow_anim_t <= 0:
                _crow_anim_t = 5
                _crow_anim = (_crow_anim + 1) % 3
            if _crow_x < 0.0 or _crow_x >= 512.0:
                _crow_side = 1 - _crow_side
                _crow_state = 0
        tex_crow = _cargar_sprite_gimmick('gimmick_shrine_crow.png')
        if tex_crow is not None:
            cp = 0 if _crow_state != 4 else (1, 2, 3)[_crow_anim]
            cf = (_crow_side == 1) if _crow_state != 4 else (_crow_vx < 0.0)
            _draw_gimmick_frame(screen, cam, tex_crow, cp, 32, 32, _crow_x, _crow_y, 0, 24, gx, gy, cf)

        if _cat_state == 0:
            if active and 80.0 <= ball_wy < 88.0 and 136.0 <= ball_wx < 376.0:
                if ball_wx >= 352.0: _cat_x = 356.0
                elif ball_wx >= 320.0: _cat_x = 324.0
                elif ball_wx >= 288.0: _cat_x = 292.0
                elif ball_wx >= 192.0: _cat_x = 196.0
                elif ball_wx >= 160.0: _cat_x = 164.0
                else: _cat_x = 132.0
                _cat_y = 80.0
                _cat_timer = 0
                _cat_state = 2
        elif _cat_state == 2:
            _cat_timer += 1
            if _cat_timer >= 32:
                _cat_timer = 0
                _cat_state = 4
        elif _cat_state == 4:
            if _cat_timer < len(CAT_HOP_Y):
                _cat_y = float(CAT_HOP_Y[_cat_timer])
            _cat_timer += 1
            if _cat_timer >= 28:
                _cat_vx = 2.0 if _cat_x < 256.0 else -2.0
                _cat_timer = abs(256 - int(_cat_x)) >> 1
                _cat_state = 6
        elif _cat_state == 6:
            _cat_timer -= 1
            _cat_x += _cat_vx
            if _cat_timer <= 0:
                _cat_state = 8
        elif _cat_state == 8:
            if active and ball_wy < 160.0:
                _cat_vx = 2.0 if ball_wx < 256.0 else -2.0
                _cat_state = 10
        elif _cat_state == 10:
            _cat_x += _cat_vx
            if _cat_x < 0.0 or _cat_x >= 528.0:
                _cat_state = 0
        tex_cat = _cargar_sprite_gimmick('gimmick_shrine_cat.png')
        if tex_cat is not None and _cat_state != 0:
            cap = -1; caf = False
            if _cat_state == 2 and _cat_timer < 8:
                cap = 0
            elif _cat_state == 4:
                cap = CAT_HOP_POSE[min(_cat_timer, len(CAT_HOP_POSE) - 1)]
            elif _cat_state in (6, 10):
                cap = 10 if (int(_cat_x) & 16) == 0 else 11
                caf = _cat_vx > 0.0
            elif _cat_state == 8:
                cap = 8 if (_gimmick_tick & 16) != 0 else 9
            if cap >= 0:
                _draw_gimmick_frame(screen, cam, tex_cat, cap, 24, 29, _cat_x, _cat_y, 8, 18, gx, gy, caf)

    elif backdrop == 'playa':
        if active and _crab_x <= ball_wx < _crab_x + 16.0 and _crab_y <= ball_wy < _crab_y + 16.0:
            _crab_y = max(128.0, _crab_y - 4.0)
        if (_gimmick_tick & 7) == 0:
            _crab_x += float(_crab_dir)
            if _crab_dir < 0 and _crab_x <= -16.0:
                _crab_y = min(152.0, _crab_y + 2.0)
                _crab_dir = 1
            elif _crab_dir > 0 and _crab_x >= 512.0:
                _crab_y = min(152.0, _crab_y + 2.0)
                _crab_dir = -1
        tex_crab = _cargar_sprite_gimmick('gimmick_crab.png')
        if tex_crab is not None:
            fc = (_gimmick_tick >> 4) & 1
            if active and _crab_x <= ball_wx < _crab_x + 16.0:
                fc += 2
            _draw_gimmick_frame(screen, cam, tex_crab, fc, 16, 16, _crab_x, _crab_y, 0, 16, gx, gy, False)

        if _coco_state in (2, 4):
            _coco_t -= 1
            if _coco_t <= 0:
                if _coco_state == 2:
                    _coco_state, _coco_t = 4, 96
                else:
                    _coco_state, _coco_t = 2, 600
            if active and 368.0 <= ball_wy < 384.0 and 16.0 <= ball_wx < 40.0:
                _coco_state, _coco_seq, _coco_t = 8, 0, 0
        elif _coco_state == 8:
            _coco_seq += 1
            if _coco_seq >= 12:
                _coco_state, _coco_t = 10, 0
        elif _coco_state == 10:
            if _coco_t < 31:
                _coco_t += 1
            _coco_seq += 1
            if _coco_seq >= 600:
                _coco_state, _coco_t = 12, 63
        elif _coco_state == 12:
            _coco_t -= 1
            if _coco_t <= 0:
                _coco_state, _coco_t = 2, 600
        tex_coco = _cargar_sprite_gimmick('gimmick_beach_coconut.png')
        if tex_coco is not None:
            mp = 0
            if _coco_state == 4:
                mp = 1 if (_coco_t & 16) != 0 else 0
            elif _coco_state == 8:
                mp = 2
            elif _coco_state == 10:
                mp = (2, 3, 4, 5)[min(3, (_coco_t & 0x18) >> 3)]
            elif _coco_state == 12:
                mp = (2, 3, 4, 5)[min(3, (_coco_t & 0x30) >> 4)]
            _draw_gimmick_frame(screen, cam, tex_coco, mp, 32, 48, 44.0, 384.0, 0, 32, gx, gy, False)
            if _coco_state in (8, 10):
                ci = max(0, min(63, _coco_seq))
                _draw_gimmick_frame(screen, cam, tex_coco, COCO_POSE[ci], 32, 48,
                                    float(COCO_X[ci]), float(COCO_Y[ci]), 0, 32, gx, gy, False)

    elif backdrop == 'estadio':
        if _topbirds_state == 0:
            _topbirds_x = 128.0 + float(_gimmick_tick & 63)
            _topbirds_y = 64.0
            _topbirds_state = 2
        elif _topbirds_state == 2:
            if active and ball_wy < 112.0 and 128.0 <= ball_wx < 256.0:
                _topbirds_timer = 8
                _topbirds_state = 4
        elif _topbirds_state == 4:
            _topbirds_timer -= 1
            if _topbirds_timer <= 0:
                _topbirds_state = 6
        elif _topbirds_state == 6:
            if (_gimmick_tick & 3) == 0:
                _topbirds_y -= 1.0
            _topbirds_x += 2.0
            if _topbirds_x >= 512.0:
                _topbirds_state = 0
        tex_birds = _cargar_sprite_gimmick('gimmick_birds.png')
        if tex_birds is not None:
            bp = 0 if _topbirds_state == 2 else (1 if _topbirds_state == 4 else (2 if (_gimmick_tick & 8) == 0 else 3))
            _draw_gimmick_frame(screen, cam, tex_birds, bp, 112, 24, _topbirds_x, _topbirds_y, 0, 24, gx, gy, False)

        if _hedge_state == 0:
            _hedge_x, _hedge_y, _hedge_state = 240.0, 432.0, 2
        elif _hedge_state == 2:
            _hedge_timer += 1
            if (_gimmick_tick & 0x1FFF) == 0x1800 or (active and ball_wy >= 412.0):
                _hedge_state = 4
        elif _hedge_state == 4:
            _hedge_y -= 2.0 if (_gimmick_tick & 1) == 0 else 1.0
            _hedge_x -= 2.0
            if _hedge_x < -256.0:
                _hedge_state = 0
        tex_hb = _cargar_sprite_gimmick('gimmick_lodge_hedge_birds.png')
        if tex_hb is not None:
            hp = 0 if _hedge_state != 4 else (1 + ((_gimmick_tick >> 2) & 3))
            _draw_gimmick_frame(screen, cam, tex_hb, hp, 280, 48, _hedge_x, _hedge_y, 0, 30, gx, gy, False)

    elif backdrop == 'montana':
        if _climber_state == 2:
            _climber_y_fp -= 4
            cy = _climber_y_fp >> 8
            if cy <= 396:
                _climber_y_fp = 396 * 256
                _climber_state, _climber_t = 8, 0
            elif active and _climber_x <= ball_wx < _climber_x + 16.0 and ball_scr_wy >= float(cy):
                _climber_state, _climber_t = 6, 64
            else:
                _climber_t += 1
        elif _climber_state == 6:
            _climber_y_fp += 64
            _climber_t -= 1
            if _climber_t <= 0:
                _climber_state = 2
        elif _climber_state == 8:
            _climber_t += 1
            if _climber_t >= 160:
                _climber_state, _climber_t = 10, 0
        elif _climber_state == 10:
            cy10 = float(_climber_y_fp >> 8)
            if active and _climber_x <= ball_wx < _climber_x + 16.0 and 0.0 <= (cy10 - ball_wy) < 8.0:
                _climber_spd = ball_spd
                _climber_t = 0
                _climber_state = 12
            else:
                _climber_t += 1
        elif _climber_state == 12:
            _climber_t += 1
            if _climber_t == 16 and _climber_spd >= 384:
                _climber_flag_x = _climber_x
                _climber_flag_y = float(_climber_y_fp >> 8)
                _climber_vy_fp = 64
                _climber_state = 14
            elif _climber_t >= 128:
                _climber_state = 10
        elif _climber_state == 14:
            _climber_vy_fp += 8
            _climber_y_fp += _climber_vy_fp
            if (_gimmick_tick & 3) == 0:
                _climber_flag_x -= 1.0
            _climber_flag_y += 1.0
            if _climber_flag_y >= 544.0:
                _climber_y_fp = 528 * 256
                _climber_t = 0
                _climber_state = 2
        tex_cl = _cargar_sprite_gimmick('gimmick_climber.png')
        if tex_cl is not None:
            clp = 0
            if _climber_state == 2:
                clp = CLIMBER_SEQ_CLIMB[(_climber_t >> 3) & 7]
            elif _climber_state == 8:
                clp = CLIMBER_SEQ_FLAG[min(5, _climber_t >> 5)]
            elif _climber_state == 10:
                clp = CLIMBER_SEQ_WAIT[(_climber_t >> 2) & 1]
            elif _climber_state == 12:
                clp = 9
            elif _climber_state == 14:
                clp = 10
            _draw_gimmick_frame(screen, cam, tex_cl, clp, 32, 48, _climber_x, float(_climber_y_fp >> 8), 8, 32, gx, gy, False)
            if _climber_state == 14:
                _draw_gimmick_frame(screen, cam, tex_cl, 11, 32, 48, _climber_flag_x, _climber_flag_y, 8, 32, gx, gy, False)

"""
sprites.py - Generacion de sprites y fondo.

v0.0.1: assets generados por codigo (no se distribuyen assets del original).
Se generan en un Surface de pygame la primera vez. La silueta del jugador
reproduce lo que se ve en las capturas del emulador: pelo, cabeza, torso
con polo, shorts, Piernas, y una raqueta que se mueve con el swing.
"""

FUENTE = os.path.join(os.path.dirname(__file__), '..', 'assets')


def _d(c):
    """Normaliza una paleta a tuplas de tuplas.

    Antes hacia tuple(int(c)), que al encontrar un elemento que ya era tupla
    reventaba con TypeError al dibujar los jugadores: skin/shirt/hair son
    tuplas de colores, no de numeros.
    """
    if isinstance(c, (tuple, list)):
        return tuple(_d(x) for x in c)
    return c


def fondo(surface: Surface, court_key: str, w: int, h: int) -> Surface:
    """Pista en perspectiva. El net se dibuja sobre el fondo."""
    defs = next((c for c in court.COURTS if c['key'] == court_key),
                court.COURTS[0])
    base = {
        'dura':   ((58, 108, 160), (72, 132, 196)),
        'tierra': ((176, 108, 62), (196, 124, 72)),
        'cesped': ((64, 130, 62), (78, 150, 72)),
        'noche':  ((24, 32, 64), (32, 44, 82)),
        'montana':((150, 140, 130), (170, 160, 148)),
        'playa':  ((212, 190, 140), (226, 206, 156)),
        'templo': ((150, 118, 96), (168, 134, 110)),
        'resort': ((96, 160, 156), (112, 178, 172)),
        'estadio':((80, 96, 120), (94, 112, 138)),
    }[defs['backdrop']]
    surf = pygame.Surface((w, h))
    surf.fill(base[0])
    surf.fill(base[1], (0, 0, w, h // 2))
    return surf


# --- LA PALETA DE LAS PISTAS, MEDIDA EN EL ORIGINAL -------------------------
#
# Antes esta tabla estaba dentro de dibujar_pista, y con dos errores que solo se
# ven al superponer las imagenes (romtools/paletas.py y romtools/colores.py):
#
# 1. 'dura' TENIA DENTRO Y FUERA INTERCAMBIADOS. Medido en los frames de la
#    carpeta captura (pista verde):
#        dentro (90, 132, 115)      fuera (173, 140, 115)  <- el de fuera es
#        MARRON, no verde                                          marron
#    y la tabla tenia dentro (107,156,132) y fuera (90,132,115): el color de
#    fuera era el de dentro. La pista quedaba verde donde deberia ser marron.
#
# 2. LA PISTA DURA DEL ORIGINAL ES AZUL, no verde. El frame con el que se esta
#    comparando (m7probe/t00400.png) mide:
#        dentro (57, 90, 132)       fuera (49, 82, 123)
#        linea (148, 148, 165)
#    y la linea NO es blanca, es un gris azulado claro. Con la linea en blanco la
#    comparacion pixel a pixel daba 0% aunque la geometria estuviese bien.
#
#    Esa pista azul es la clave 'night' del clon (backdrop 'noche').
#
# LO QUE SIGUE SIN MEDIR
# =====================
# Solo dos de las ocho pistas estan medidas: la verde (dura) y la azul (noche).
# Las otras seis tienen los colores que habia puesto antes, sin comprobar. No
# se han medido porque no hay capturas de ellas, no porque sean menos
# importantes.
# LOS DOS TONOS DE LA PISTA
# =========================
# La pista NO es de un solo color. Medido en el frame m7probe/t00400.png,
# separando la mitad de lejos de la de cerca (romtools/paletas.py):
#
#                pista                      linea
#     lejos    (49, 82, 123)          (148, 148, 165)
#     cerca    (57, 90, 132)          (181, 181, 198)
#
# El corte esta en la red: la franja y=103..118 es la red y a partir de y=119 el
# cesped ya es el tono claro. O sea que el original pinta la mitad lejana mas
# oscura que la cercana, y las lineas tambien cambian de tono.
#
# El clon pintaba todo con un unico color, y por eso la comparacion pixel a
# pixel daba 0% aunque la geometria estuviese bien.
#
# 'lejos' es el mismo tono que el cesped de alrededor: (49,82,123) es el 66% de
# lo que hay fuera de la pista.
COLORES_DE = {
    'dura':   dict(dentro=(74, 115, 115), lejos=(74, 107, 107),
                   out=(74, 107, 107), abajo=None,
                   linea=(181, 189, 181), linea_lejos=(148, 173, 148)),
    'tierra': dict(dentro=(132, 99, 74), lejos=(123, 90, 66),
                   out=(123, 90, 66), abajo=None,
                   linea=(181, 165, 148), linea_lejos=(181, 165, 148)),
    'cesped': dict(dentro=(82, 99, 41), lejos=(74, 90, 33),
                   out=(74, 90, 33), abajo=None,
                   linea=(181, 189, 181), linea_lejos=(148, 173, 148)),
    'noche':  dict(dentro=(57, 90, 132), lejos=(49, 82, 123),
                   out=(49, 82, 123), abajo=None,
                   linea=(181, 181, 198), linea_lejos=(148, 148, 165),
                   tramado_lejos=(66, 82, 99),
                   tramado_cerca=(74, 90, 107)),
    'montana': dict(dentro=(173, 148, 140), lejos=(173, 148, 140),
                    out=(173, 148, 140), abajo=None,
                    linea=(255, 255, 255), linea_lejos=(255, 255, 255)),
    'playa':  dict(dentro=(239, 231, 165), lejos=(239, 231, 165),
                   out=(239, 231, 165), abajo=None,
                   linea=(156, 140, 99), linea_lejos=(156, 140, 99)),
    'templo': dict(dentro=(123, 57, 41), lejos=(140, 57, 24),
                   out=(90, 57, 24), abajo=(90, 57, 24),
                   linea=(198, 198, 206), linea_lejos=(198, 198, 206)),
    'resort': dict(dentro=(107, 90, 156), lejos=(107, 115, 214),
                   out=(214, 198, 189), abajo=(165, 107, 66),
                   linea=(255, 255, 255), linea_lejos=(255, 255, 255),
                   media=(107, 99, 189)),
    'estadio': dict(dentro=(90, 132, 115), lejos=(107, 156, 132),
                    out=(173, 140, 115), abajo=(231, 165, 132),
                    linea=(255, 255, 255), linea_lejos=(255, 255, 255)),
}


_TRAMADO_SURF = None
_NOCHE_SCRATCH = None
_NOCHE_CAM = None
_POSTE_IZQ_NOCHE = (25, 26, 25, 24, 25, 24, 25, 24, 25, 24, 25, 24, 25, 24)
_POSTE_DER_NOCHE = (228, 227, 228, 229, 228, 229, 228, 229, 228, 229, 228, 229, 228, 229)


def _cargar_tramado_surf():
    global _TRAMADO_SURF
    if _TRAMADO_SURF is not None:
        return _TRAMADO_SURF
    ruta = os.path.join(os.path.dirname(__file__), '..', '..', 'tramado.bin')
    if not os.path.exists(ruta):
        return None
    with open(ruta, 'rb') as f:
        data = f.read()
    if len(data) != 458 * 303:
        return None
    surf = pygame.Surface((458, 303), pygame.SRCALPHA)
    lejos = (66, 82, 99, 255)
    cerca = (74, 90, 107, 255)
    pxa = pygame.surfarray.pixels3d(surf)
    aa = pygame.surfarray.pixels_alpha(surf)
    import numpy as np
    arr = np.frombuffer(data, dtype=np.uint8).reshape((303, 458))
    mask = arr != 0
    for y_idx in range(303):
        row_m = mask[y_idx]
        if not row_m.any():
            continue
        col = lejos[:3] if y_idx < 119 else cerca[:3]
        pxa[row_m, y_idx] = col
        aa[row_m, y_idx] = 255
    del pxa, aa
    _TRAMADO_SURF = surf
    return _TRAMADO_SURF


def _dibujar_red_noche_256(surf: pygame.Surface, px: int, py: int, y_red: int):
    x0 = 9 + px
    x1 = 244 + px
    centro = 128 + px
    oscuro = (74, 82, 49)
    claro = (140, 148, 255)
    teal = (41, 74, 82)
    cable = (165, 165, 165)
    borde = (123, 123, 115)
    ocre = (148, 148, 140)
    caqui = (123, 115, 99)

    for j in range(14):
        fila = y_red - 13 + j
        if fila < 0 or fila >= 224:
            continue
        for x in range(max(0, x0), min(256, x1 + 1)):
            par = (((x - px) + (fila - py)) & 1) == 0
            claro_aca = par if x >= centro else (not par)
            surf.set_at((x, fila), claro if claro_aca else oscuro)

    if 0 <= y_red + 1 < 224 and x1 >= x0:
        pygame.draw.rect(surf, teal, (x0, y_red + 1, x1 - x0 + 1, 1))
    if 0 <= y_red - 14 < 224 and x1 >= x0:
        pygame.draw.rect(surf, cable, (x0, y_red - 14, x1 - x0 + 1, 1))

    c = (x0 + x1) // 2
    for j in range(16):
        fila = y_red - 14 + j
        if fila < 0 or fila >= 224:
            continue
        if j == 0:
            pts = ((x0 - 2, ocre), (x0 - 1, caqui), (x1 + 1, caqui), (x1 + 2, ocre))
        elif j == 15:
            pts = ((x0 - 2, ocre), (x0 - 1, ocre), (x1 + 1, ocre), (x1 + 2, ocre))
        else:
            pts = ((x0 - 2, borde), (x0 - 1, ocre), (x1 + 1, ocre), (x1 + 2, borde))
        for xx, col in pts:
            if 0 <= xx < 256:
                surf.set_at((xx, fila), col)

    for j in range(15):
        fila = y_red - 13 + j
        if fila < 0 or fila >= 224:
            continue
        punta = (j == 0 or j == 14)
        col_b = caqui if punta else cable
        for xx, col in ((x0 + 22, col_b), (x0 + 23, caqui), (x1 - 23, caqui), (x1 - 22, col_b),
                        (c, col_b), (c + 1, col_b)):
            if 0 <= xx < 256:
                surf.set_at((xx, fila), col)

    for dx in (x0 + 24, x0 + 25, c - 2, c - 1, c + 2, c + 3, x1 - 25, x1 - 24):
        if 0 <= dx < 256:
            if 0 <= y_red < 224:
                surf.set_at((dx, y_red), teal)
            if 0 <= y_red + 1 < 224:
                surf.set_at((dx, y_red + 1), claro)

    for j in range(14):
        fila = y_red - 13 + j
        if fila < 0 or fila >= 224:
            continue
        xi = x0 + (_POSTE_IZQ_NOCHE[j] - 9)
        xd = x1 - (244 - _POSTE_DER_NOCHE[j])
        if 0 <= xi < 256:
            surf.set_at((xi, fila), caqui)
        if 0 <= xd < 256:
            surf.set_at((xd, fila), caqui)


def _dibujar_pista_noche(screen: Surface, cam):
    """Render procedural 256x224 de la pista noche, espejo exacto de court_view.gd."""
    global _NOCHE_SCRATCH, _NOCHE_CAM
    from .camera import Camera
    if _NOCHE_SCRATCH is None:
        _NOCHE_SCRATCH = pygame.Surface((256, 224))
    if _NOCHE_CAM is None:
        _NOCHE_CAM = Camera(256, 224)

    pan = cam.pan_px() if callable(getattr(cam, 'pan_px', None)) else getattr(cam, 'pan_px', (0, 0))
    ps = float(getattr(cam, 'pan_scale', 1.0)) or 1.0
    px = int(round(pan[0] / ps))
    py = int(round(pan[1] / ps))
    _NOCHE_CAM.set_pan_escena(px, py)

    s = _NOCHE_SCRATCH
    corte = 119 + py
    if corte > 0:
        s.fill((49, 82, 123), (0, 0, 256, min(224, corte)))
    if corte < 224:
        y0_c = max(0, corte)
        s.fill((57, 90, 132), (0, y0_c, 256, 224 - y0_c))

    tram = _cargar_tramado_surf()
    if tram is not None:
        s.blit(tram, (-75 + px, py))

    fondo_n = _cargar_fondo_bg2('fondo_noche.png', True)
    if fondo_n is not None:
        for ox in (px - 256, px, px + 256):
            s.blit(fondo_n, (ox, py))

    banda_alta_n = _cargar_fondo_bg2('banda_alta_noche.png', True)
    if banda_alta_n is not None:
        s.blit(banda_alta_n, (px - 128, py - 42))

    muro_n = _cargar_fondo_bg2('muro_noche.png', True)
    if muro_n is not None:
        mw = muro_n.get_width()
        my = 206 + py
        for ox in (px - mw, px, px + mw):
            s.blit(muro_n, (ox, my))

    cuna_n = _cargar_fondo_bg2('cuna_noche.png', True)
    if cuna_n is not None:
        s.blit(cuna_n, (288 + px, 48 + py))

    cuna_alta_n = _cargar_fondo_bg2('cuna_alta_noche.png', True)
    if cuna_alta_n is not None:
        s.blit(cuna_alta_n, (256 + px, py))

    col_lejos = (148, 148, 165)
    col_cerca = (181, 181, 198)
    ajuste = {-court.BASELINE_HALF: 1, -court.SERVICE_LINE: 1, court.SERVICE_LINE: 1}

    def _fila_n(z_val: float) -> int:
        return int(round(_NOCHE_CAM.y_de_z(z_val) - py)) + py + ajuste.get(z_val, 0)

    def _grosor_n(y_val: int) -> int:
        return 1 if (y_val - py) < 110 else 2

    # Laterales singles + bordes diagonales del plano BG1
    y0_lat = _fila_n(-court.BASELINE_HALF)
    y1_lat = _fila_n(court.BASELINE_HALF)
    hw_s = court.SINGLES_HALF_W
    cx_pista = _NOCHE_CAM.cx
    for y in range(y0_lat, y1_lat + 1):
        e = _NOCHE_CAM.escala_x(_NOCHE_CAM.z_de_y(float(y)))
        col = col_lejos if y < corte else col_cerca
        xl = int(round(cx_pista - e * hw_s)) + px
        xr = int(round(cx_pista + e * hw_s)) + px
        if 0 <= y < 224:
            pygame.draw.rect(s, col, (xl, y, 2, 1))
            pygame.draw.rect(s, col, (xr - 1, y, 2, 1))
        ym = y - py
        if 48 <= ym <= 81 and 0 <= y < 224:
            lx, ln, rx, rn = -1, 0, -1, 0
            if ym <= 50:
                lx, ln, rx, rn = 2, 2, 250, 2
            elif ym <= 56:
                lx, ln, rx, rn = 1, 2, 251, 2
            elif ym <= 62:
                lx, ln, rx, rn = 0, 2, 252, 2
            elif ym <= 68:
                lx, ln, rx, rn = 0, 1, 253, 2
            elif ym <= 69:
                lx, ln, rx, rn = 0, 1, 253, 1
            elif ym <= 71:
                rx, rn = 253, 1
            elif ym == 72:
                rx, rn = 254, 1
            elif ym <= 75:
                rx, rn = 254, 2
            else:
                rx, rn = 255, 1
            if ln > 0:
                pygame.draw.rect(s, col, (lx + px, y, ln, 1))
            elif px > 0 and rx > 0:
                lx_mundo = 252 - rx
                if lx_mundo + px + rn > 0 and lx_mundo + px < 256:
                    pygame.draw.rect(s, col, (lx_mundo + px, y, rn, 1))
            if rn > 0:
                pygame.draw.rect(s, col, (rx + px, y, rn, 1))

    # Horizontales (servicio + baselines ancho completo de noche)
    for zs in (-court.SERVICE_LINE, court.SERVICE_LINE):
        e = _NOCHE_CAM.escala_x(zs)
        x0_h = int(round(min(cx_pista + e * hw_s, cx_pista - e * hw_s))) + px
        x1_h = int(round(max(cx_pista + e * hw_s, cx_pista - e * hw_s))) + px
        yh = _fila_n(zs)
        col = col_lejos if yh < corte else col_cerca
        pygame.draw.rect(s, col, (x0_h, yh, x1_h - x0_h + 1, _grosor_n(yh)))

    y_far_f = _fila_n(-court.BASELINE_HALF)
    pygame.draw.rect(s, col_lejos, (2 + px, y_far_f, 250, 1))
    yn = _fila_n(court.BASELINE_HALF)
    ini_n = max(0, -23 + px)
    fin_n = min(256, max(0, 277 + px))
    if fin_n > ini_n:
        pygame.draw.rect(s, col_cerca, (ini_n, yn, fin_n - ini_n, _grosor_n(yn)))

    # Central
    cx2 = int(round(cx_pista)) - 1 + px
    for y in range(y0_lat, y1_lat + 1):
        ym = y - py
        if ym <= 49 or (79 <= ym <= 102) or (119 <= ym <= 164) or ym >= 202:
            if 0 <= y < 224:
                pygame.draw.rect(s, col_lejos if y < corte else col_cerca, (cx2, y, 2, 1))

    # Red y jueces
    _dibujar_red_noche_256(s, px, py, _NOCHE_CAM.y_red())
    ji = _cargar_sprite_juez('juez_izq_noche.png')
    if ji is not None:
        s.blit(ji, (-73 + px, py))
    jd = _cargar_sprite_juez('juez_noche.png')
    if jd is not None:
        s.blit(jd, (251 + px, 47 + py))

    sw, sh = screen.get_width(), screen.get_height()
    if sw == 256 and sh == 224:
        screen.blit(s, (0, 0))
    else:
        screen.blit(pygame.transform.scale(s, (sw, sh)), (0, 0))


_NET_FG_CACHE = {}
_RED_OSC_CABLE = {
    'dura': ((74, 82, 49), (165, 165, 165)),
    'tierra': ((74, 82, 49), (165, 165, 165)),
    'cesped': ((74, 82, 49), (165, 165, 165)),
    'noche': ((74, 82, 49), (165, 165, 165)),
    'resort': ((0, 115, 0), (239, 239, 239)),
    'estadio': ((0, 156, 41), (255, 255, 255)),
    'templo': ((0, 57, 0), (239, 239, 239)),
    'playa': ((0, 57, 0), (239, 239, 239)),
    'montana': ((0, 123, 33), (255, 255, 255)),
}


def _obtener_net_fg(backdrop: str):
    if backdrop in _NET_FG_CACHE:
        return _NET_FG_CACHE[backdrop]
    ruta = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'fondos', f'pista_512_{backdrop}.png')
    if not os.path.exists(ruta):
        _NET_FG_CACHE[backdrop] = None
        return None
    p_surf = pygame.image.load(ruta).convert_alpha()
    sub = p_surf.subsurface(pygame.Rect(135, 232, 240, 16)).copy()
    osc, cab = _RED_OSC_CABLE.get(backdrop, ((74, 82, 49), (165, 165, 165)))
    fg = pygame.Surface((240, 16), pygame.SRCALPHA)
    for yy in range(16):
        for xx in range(240):
            c = sub.get_at((xx, yy))
            keep = False
            if yy == 0 or yy == 15 or xx <= 4 or xx >= 235:
                keep = True
            elif (21 <= xx <= 27) or (212 <= xx <= 218) or (117 <= xx <= 122):
                keep = True
            else:
                d_osc = abs(c[0] - osc[0]) + abs(c[1] - osc[1]) + abs(c[2] - osc[2])
                d_cab = abs(c[0] - cab[0]) + abs(c[1] - cab[1]) + abs(c[2] - cab[2])
                if d_osc <= 54 or d_cab <= 36:
                    keep = True
            if keep:
                fg.set_at((xx, yy), (c[0], c[1], c[2], 255))
    _NET_FG_CACHE[backdrop] = fg
    return fg


def _hay_cerca_detras_red(partido) -> bool:
    if not partido:
        return False
    for j in getattr(partido, 'jugadores', []):
        if -5.5 < j.z < 0.0:
            return True
    b_wrap = getattr(partido, 'ball', None)
    b = getattr(b_wrap, 'ball', b_wrap)
    if b is not None and getattr(b, 'in_play', False) and -4.0 < b.z < 0.0 and b.y <= 1.5:
        return True
    return False


def dibujar_red_z0(screen: pygame.Surface, cam, partido):
    if not _hay_cerca_detras_red(partido):
        return
    backdrop = partido.court_def['backdrop']
    pan = cam.pan_px() if callable(getattr(cam, 'pan_px', None)) else getattr(cam, 'pan_px', (0, 0))
    ps = float(getattr(cam, 'pan_scale', 1.0)) or 1.0
    gx, gy = int(round(pan[0] / ps)), int(round(pan[1] / ps))
    y_red_ref = int(round(cam.y_red() / ps)) if ps != 1.0 else int(cam.y_red())
    if backdrop == 'noche':
        s = pygame.Surface((256, 20), pygame.SRCALPHA)
        x0 = 9 + gx
        x1 = 244 + gx
        centro = 128 + gx
        osc = (74, 82, 49, 255)
        cab = (165, 165, 165, 255)
        teal = (41, 74, 82, 255)
        caqui = (123, 115, 99, 255)
        borde = (123, 123, 115, 255)
        ocre = (148, 148, 140, 255)
        for j in range(14):
            fila = 1 + j
            for x in range(max(0, x0), min(256, x1 + 1)):
                par = (((x - gx) + (y_red_ref - 13 + j - gy)) & 1) == 0
                claro_aca = par if x >= centro else (not par)
                if not claro_aca:
                    s.set_at((x, fila), osc)
        if x1 >= x0:
            pygame.draw.rect(s, cab, (x0, 0, x1 - x0 + 1, 1))
            pygame.draw.rect(s, teal, (x0, 15, x1 - x0 + 1, 1))
        c = (x0 + x1) // 2
        for j in range(16):
            cols = ((x0 - 2, ocre), (x0 - 1, caqui), (x1 + 1, caqui), (x1 + 2, ocre)) if j == 0 else (
                ((x0 - 2, ocre), (x0 - 1, ocre), (x1 + 1, ocre), (x1 + 2, ocre)) if j == 15 else (
                (x0 - 2, borde), (x0 - 1, ocre), (x1 + 1, ocre), (x1 + 2, borde)))
            for xx, col in cols:
                if 0 <= xx < 256:
                    s.set_at((xx, j), col)
        for j in range(15):
            col_b = caqui if (j == 0 or j == 14) else cab
            for xx, col in ((x0 + 22, col_b), (x0 + 23, caqui), (x1 - 23, caqui), (x1 - 22, col_b), (c, col_b), (c + 1, col_b)):
                if 0 <= xx < 256:
                    s.set_at((xx, 1 + j), col)
        _blit_256(screen, s, 0.0, float(y_red_ref - 14))
    else:
        fg = _obtener_net_fg(backdrop)
        if fg is not None:
            _blit_256(screen, fg, 7.0 + gx, float(y_red_ref - 14))


def dibujar_pista(screen: Surface, cam, court_key: str, surface_name: str,
                  bola_pos, con_banda: bool, es_deuce: bool = False):
    """Pista en trapecio, proyectada con la camara del original.

    Todo pasa por cam.proyectar(), que es la misma proyeccion que usa la
    pelota. La version anterior interpolaba el trapecio a mano con "interp(t)",
    y por eso las lineas de saque salian en "V": en vez de proyectar cada
    punto con la MISMA proyeccion, se interpolaba en lineal entre el ancho de
    arriba y el de abajo, que no es una perspectiva.

    EL ORDEN DE DIBUJO ES LO QUE DEFINE SI LOS LIMITES SE VEN
    ===========================================================
    Antes: relleno de dobles -> contorno blanco de dobles -> relleno de
    simples -> franjas de color. Las franjas se pintaban ENCIMA del contorno
    y lo tapaban, y el relleno de simples se comia su mitad interior. Las
    lineas desaparecian justo donde hacen falta, en los bordes.

    Ahora: relleno -> franjas -> simples -> y encima TODAS las lineas. El
    trazo se dibuja el ultimo y no hay nada que lo tape.

    EL GROSOR NO ES FIJO
    ====================
    Medido en el emulador a 256x224, las lineas de la pista son de 2 px
    (romtools/pista_exacta.py: "3-4(2) 31-32(2) 223-224(2)"). A 800x600 eso
    son 5 px. Con 2 px fijos las lineas se perdian al agrandar la ventana.

    Los colores no son inventados: salen del histograma de las capturas del
    emulador (romtools/colorpelota.py). El clon pintaba la pista azul antes,
    que no se parecia en nada.
    """
    surf = next((c for c in court.COURTS if c['key'] == court_key or c['backdrop'] == court_key),
                court.COURTS[0])
    backdrop = surf['backdrop']
    COLORES = COLORES_DE[backdrop]

    if backdrop == 'noche':
        _dibujar_pista_noche(screen, cam)
        return

    ruta_512 = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'fondos', f'pista_512_{backdrop}.png')
    if os.path.exists(ruta_512):
        key_512 = backdrop + '_512'
        if key_512 not in _PISTA_CACHE:
            try:
                _PISTA_CACHE[key_512] = pygame.image.load(ruta_512).convert_alpha()
            except Exception:
                _PISTA_CACHE[key_512] = None
        pista_512 = _PISTA_CACHE.get(key_512)
        if pista_512 is not None:
            pan = cam.pan_px() if callable(getattr(cam, 'pan_px', None)) else getattr(cam, 'pan_px', (0, 0))
            ps = float(getattr(cam, 'pan_scale', 1.0)) or 1.0
            gx, gy = pan[0] / ps, pan[1] / ps
            a2 = max(0, min(256, int(round(128.0 - gx))))
            a6 = max(0, min(287, int(round(128.0 - gy))))
            if backdrop == 'montana':
                _wrap_blit_256(screen, _cargar_fondo_bg2('montana_bg2_512.png', False),
                               a2 + ((a2 - 128) >> 3), a6 + (a6 >> 3))
            _blit_256(screen, pista_512, -128.0 + gx, -129.0 + gy)

            try:
                juez_izq = _cargar_sprite_juez(f'juez_izq_{backdrop}.png')
                if juez_izq is None:
                    juez_izq = _cargar_sprite_juez('juez_izq_noche.png')
                if juez_izq:
                    _blit_256(screen, juez_izq, -69.0 + gx, 1.0 + gy)

                juez = _cargar_sprite_juez(f'juez_{backdrop}.png')
                if juez is None:
                    juez = _cargar_sprite_juez('juez_noche.png')
                if juez:
                    _blit_256(screen, juez, 252.0 + gx, 47.0 + gy)
            except Exception:
                pass

            if (backdrop == 'playa' or surf.get('gimmick') == 'oleaje'):
                _dibujar_oleaje(screen, cam)
                palms = _cargar_fondo_bg2('playa_palms_512.png', True)
                if palms is not None:
                    _blit_256(screen, palms, -128.0 + gx, -129.0 + gy)
            elif backdrop == 'estadio':
                cyc = _gimmick_tick % 864
                if cyc < 384:
                    nubes = _cargar_fondo_bg2('estadio_nubes_512.png', True)
                    fade_c = 1.0 if cyc < 256 else (float(320 - cyc) / 64.0 if cyc < 320 else 0.0)
                    if nubes is not None and fade_c > 0.0:
                        _wrap_blit_256(screen, nubes, (a2 + (_gimmick_tick >> 1)) & 511, a6,
                                       pygame.BLEND_RGB_ADD, fade_c)
                else:
                    sc = cyc - 384
                    if sc >= 416:
                        nubes = _cargar_fondo_bg2('estadio_nubes_512.png', True)
                        _wrap_blit_256(screen, nubes, (a2 + (_gimmick_tick >> 1)) & 511, a6,
                                       pygame.BLEND_RGB_ADD, float(sc - 416) / 64.0)
                    else:
                        fade_s = float(sc) / 64.0 if sc < 64 else (1.0 if sc < 320 else (float(384 - sc) / 64.0 if sc < 384 else 0.0))
                        sombra = _cargar_fondo_bg2('estadio_sombra_512.png', True)
                        if sombra is not None and fade_s > 0.0:
                            _wrap_blit_256(screen, sombra, a2, a6, pygame.BLEND_RGB_SUB, fade_s)
            elif backdrop == 'templo':
                torii = _cargar_fondo_bg2('templo_torii_512.png', True)
                if torii is not None:
                    aa_t = a2 + ((a2 - 128) >> 1)
                    ae_t = 0 if a6 < 192 else 144 + (a6 - 192) + ((a6 - 192) >> 1)
                    _blit_256(screen, torii, -float(aa_t), -float(ae_t) - 1.0)
            elif backdrop == 'resort':
                terr = _cargar_fondo_bg2('resort_terrace_512.png', True)
                if terr is not None:
                    aa_r, ae_r = a2, a6
                    if a6 >= 128:
                        aa_r = a2 + (a2 >> 2) - 32
                        ae_r = 127 if a6 < 160 else 127 + (a6 - 160) + ((a6 - 160) >> 2)
                    _blit_256(screen, terr, -float(aa_r), -float(ae_r) - 1.0)
            _dibujar_gimmicks(screen, cam, backdrop, bola_pos, es_deuce)

            return
    col_in = COLORES['dentro']
    col_lejos = COLORES['lejos']
    col_out = COLORES['out']
    blanco = COLORES['linea']
    blanco_lejos = COLORES['linea_lejos']
    BH = court.BASELINE_HALF
    hw = court.DOUBLES_HALF_W
    sg = court.SINGLES_HALF_W
    SL = court.SERVICE_LINE

    def P(x, z):
        sx, sy, _e = cam.proyectar(x, z)
        return (int(sx), int(sy))

    # ---------- 0. EL EXTERIOR DE LA PISTA
    #
    # MEDIDO en el emulador, porque la camara panea y al hacerlo se ve lo que
    # hay fuera del recuadro (frame f2760: la pista sube a y=26 y debajo del
    # fondo aparece una franja marron). Por eso hay que pintar las dos bandas:
    #
    #     por encima del fondo lejano   azul casi negro
    #     por debajo del fondo cercano   marron (165,99,66)
    #
    # En el frame centrado tambien se ven, solo que menos. Antes el clon
    # llenaba la pantalla de un color plano y no los tenia.
    ARRIBA = col_out
    ABAJO = COLORES.get('abajo')
    # ABAJO puede ser None: en la pista azul el cesped de cerca LLEGA HASTA EL
    # BORDE INFERIOR de la pantalla. Medido en t00400.png, de y=208 a y=223 la
    # fila es (57,90,132), que es el tono de la pista, no el de fuera. O sea
    # que en esa pista no se ve franja de fuera abajo. En la verde si se ve, y
    # es (173,140,115). Antes se pintaba siempre una franja y por eso el clon
    # metia 19 filas del color equivocado abajo del todo.
    y_far = cam.y_de_z(-BH)
    y_near = cam.y_de_z(BH)
    if y_far > 0:
        pygame.draw.rect(screen, ARRIBA, (0, 0, cam.w, y_far))
    if y_near < cam.h and ABAJO is not None:
        pygame.draw.rect(screen, ABAJO, (0, max(0, y_near), cam.w,
                                         cam.h - max(0, y_near)))
    elif y_near < cam.h:
        pygame.draw.rect(screen, col_in, (0, max(0, y_near), cam.w,
                                          cam.h - max(0, y_near)))

    # grosor de linea proporcional a la ventana (2 px en el original)
    ref = max(1.0, (cam.y_near - cam.y_far) / 158.0)
    lw = max(1, round(2.0 * ref))
    lw_fuerte = max(1, round(3.0 * ref))

    # ---------- 1. relleno de la pista, EN DOS TONOS
    #
    # La mitad lejana va con col_lejos y la cercana con col_in, y el corte esta
    # en la red (z=0), que es donde el original cambia de tono. Antes se
    # rellenaba todo con col_out, que es el color del cesped de ALREDEDOR, y
    # por eso la pista entera salia del color equivocado.
    pygame.draw.polygon(screen, col_lejos,
                        [P(-hw, -BH), P(hw, -BH), P(hw, BH), P(-hw, BH)])
    pygame.draw.polygon(screen, col_in,
                        [P(-hw, 0.0), P(hw, 0.0), P(hw, BH), P(-hw, BH)])

    # ---------- 2. NO hay franjas de cesped segado
    #
    # ANTES LAS HABIA, y eran un error de 15.523 px, el 27% de la imagen. El
    # clon pintaba ocho franjas alternas con un color mezcla de los dos tonos
    # (50,83,124), que no aparece NI UNA VEZ en el original.
    #
    # Barriendo filas del original de lado a lado, la pista es de un color solo:
    #
    #   y=140   57,90,132  57,90,132  57,90,132  74,90,107  57,90,132 ...
    #   y=170   57,90,132  57,90,132  57,90,132  57,90,132  57,90,132 ...
    #   y=190   57,90,132  57,90,132  57,90,132  57,90,132  57,90,132 ...
    #
    # Lo unico que se intercala es (74,90,107) en la mitad cercana y (66,82,99)
    # en la lejana, sueltos y en un patron disperso: es el TRAMADO del juego, no
    # un rayado de la cortadora. Esos dos colores son el 6% de la pista.

    # ---------- 3. la zona de simples NO tiene tono propio
    #
    # Antes se rellenaba con col_in, y el comentario decia que en el original la
    # zona de simples se distingue por el tono del cesped. ES FALSO, y se vio al
    # superponer: barriendo una fila de lado a lado, del x=14 al x=243, la pista
    # es (57,90,132) en todo el ancho, con unos puntos sueltos (74,90,107) que
    # son el tramado del juego. No hay ninguna diferencia entre las calles de
    # dobles y las de simples.
    #
    #   y=140   57,90,132  57,90,132  57,90,132  74,90,107  57,90,132 ...
    #   y=170   57,90,132  57,90,132  57,90,132  57,90,132  57,90,132 ...
    #   y=190   57,90,132  57,90,132  57,90,132  57,90,132  57,90,132 ...
    #
    # El limite de simples lo dibujan las LINEAS, no un cambio de color.

    # ---------- 4. TODAS las lineas, encima de todo, EN DOS TONOS
    #
    # El original dibuja la mitad lejana con un tono de linea y la cercana con
    # otro. Medido (romtools/paletas.py):
    #
    #     lejos   (148, 148, 165)
    #     cerca   (181, 181, 198)
    #
    # Antes se pintaba todo con el tono de cerca, y por eso en la mitad de arriba
    # el clon se veia con lineas mas claras de lo que son.
    #
    # El contorno del trapecio se dibuja en dos trozos, por el lateral de
    # simples (que va de x=31..223 en y=52 a x=16..239 en y=204 en el emulador).
    def linea_2colores(p0, p1):
        """Pinta un segmento con el color de la mitad en la que cae."""
        y0, y1 = p0[1], p1[1]
        y_red = cam.y_de_z(0.0)
        if (y0 < y_red) == (y1 < y_red):
            pygame.draw.line(screen, blanco_lejos if y0 < y_red else blanco,
                             p0, p1, lw)
            return
        # el segmento cruza la red: se parte en el punto de corte
        t = (y_red - y0) / max(1e-6, (y1 - y0))
        corte = (int(p0[0] + (p1[0] - p0[0]) * t), y_red)
        pygame.draw.line(screen, blanco_lejos, p0, corte, lw)
        pygame.draw.line(screen, blanco, corte, p1, lw)

    for s in (-1, 1):
        linea_2colores(P(s * hw, -BH), P(s * hw, BH))
    pygame.draw.line(screen, blanco_lejos, P(-hw, -BH), P(hw, -BH), lw)
    pygame.draw.line(screen, blanco, P(-hw, BH), P(hw, BH), lw)

    # Laterales de simples: la linea interior, que en el original si se ve
    for s in (-1, 1):
        linea_2colores(P(s * sg, -BH), P(s * sg, BH))

    # Linea central de saque: de la red a la linea de servicio, a cada lado
    for s in (-1, 1):
        pygame.draw.line(screen, blanco, P(0.0, 0.0), P(0.0, s * SL), lw)

    # Lineas de servicio: cruzan la pista entera, de lateral a lateral
    for s in (-1, 1):
        pygame.draw.line(screen, blanco, P(-hw, s * SL), P(hw, s * SL), lw)

    # Marcas de saque: 0.10 m, perpendiculares a la linea de servicio, en el
    # centro. En tenis real son 10 cm; antes el clon hacia 20.
    for s in (-1, 1):
        pygame.draw.line(screen, blanco,
                         P(0.0, s * SL - 0.05), P(0.0, s * SL + 0.05),
                         lw_fuerte)

    # Las marcas de fondo (en el centro de la linea de fondo) NO se dibujan:
    # en la vista de atras del original quedan ocultas por los jugadores.

    # Jueces de linea y de silla (espejo exacto de Godot court_view)
    try:
        pan = cam.pan_px() if callable(getattr(cam, 'pan_px', None)) else getattr(cam, 'pan_px', (0, 0))
        px, py = int(pan[0]), int(pan[1])
        juez_izq = _cargar_sprite_juez(f'juez_izq_{backdrop}.png')
        if juez_izq is None:
            juez_izq = _cargar_sprite_juez('juez_izq_noche.png')
        if juez_izq:
            screen.blit(juez_izq, (-73 + px, py))

        juez = _cargar_sprite_juez(f'juez_{backdrop}.png')
        if juez is None:
            juez = _cargar_sprite_juez('juez_noche.png')
        if juez:
            screen.blit(juez, (251 + px, 47 + py))
    except Exception:
        pass


def dibujar_red(screen: Surface, cx: int, y: int, w: int, altura_px: float):
    """La red, MEDIDA, no dibujada a ojo.

    ANTES ERA INVENTADA. Se hacia una tela semitransparente gris-azulada con una
    trama, mas una cinta blanca arriba. Al superponer el clon con el frame real
    se ve que no se parece en nada: la red del original es una alternancia de
    DOS COLORES, una fila cada uno, y solo hay 14 filas.

    MEDIDO en m7probe/t00400.png, en la columna 80 de y=103 a y=119:

        y=103   (165,165,165)   el cable
        y=104   ( 74, 82, 49)   \
        y=105   (140,148,255)    |  alternando, UNA FILA cada uno
        y=106   ( 74, 82, 49)    |
        ...                     /
        y=117   (140,148,255)
        y=118   ( 41, 74, 82)   el cierre
        y=119   ( 57, 90,132)   ya es cesped

    Los dos colores de la malla se reparten al 50/50 (42.98% y 42.84%), que es
    lo que hace una alternancia de 14 filas.

    Y el ancho: el original la dibuja entre los POSTES, que estan en x=8 y
    x=245, es decir 237 px, mas ancho que la pista (que ahi mide 202). Antes se
    dibujaba al ancho de la pista. Por eso el poste va aparte, de 3 px, como en
    el original.
    """
    # 14 filas de malla en 256x224. La altura real depende del eje vertical,
    # pero la malla SIEMPRE alterna fila a fila.
    filas = max(6, int(altura_px))
    x0 = cx - w // 2
    A = (74, 82, 49)
    B = (140, 148, 255)
    for j in range(filas):
        pygame.draw.rect(screen, A if j % 2 == 0 else B,
                         (x0, y - filas + j, w, 1))
    # el cable, una fila encima de la malla
    pygame.draw.rect(screen, (165, 165, 165), (x0, y - filas - 1, w, 1))
    # los postes, fuera de la pista
    for s in (-1, 1):
        pygame.draw.rect(screen, (74, 82, 49),
                         (cx + s * w // 2 - 3, y - filas - 1, 3, filas + 1))


def sprite_jugador(ch, alto_px: float) -> Surface:
    """Silueta del jugador, de alto EXACTO el pedido, con los pies abajo.

    Se pide la altura en PIXELES y no un entero de escala. Antes era
    `esc = int(round(alto/20))` con un sprite de 20*esc px: eso cuantizaba el
    tamano a saltos del 33%, y al moverse el jugador le cambiaba el cuerpo de
    golpe.

    EL LIENZO ES EL CUERPO, NADA MAS
    =================================
    Una version anterior metia la sombra dentro del lienzo y dejaba 4 unidades
    de margen por debajo de los pies. Medido: para el jugador lejano el sprite
    media 170 px y el cuerpo 112, o sea que los pies quedaban 57 px por encima
    del suelo y el jugador flotaba.

    Aqui el lienzo mide justo 20*K de alto, con los pies en la ultima fila, y
    la sombra del suelo la dibuja main.py en la fila del suelo (que es donde
    tiene que estar: en el suelo, no pegada al cuerpo).

    Reparto vertical, en unidades desde los pies (y=0) hacia arriba, y=-20 es
    la cabeza:
        piernas -6.0..-1.0   pantaloncillo -8.5..-5.0
        torso  -14.5..-7.5   cabeza -20.0..-13.5
    Medido en la captura del emulador (romtools/sprites.py): el sprite es
    achaparrado, relacion alto/ancho de 1.7-1.9, con cabeza grande.
    """
    alto_px = max(8.0, float(alto_px))
    K = max(1, int(round(alto_px / 20.0)))       # supersample entero
    h0 = 20 * K                                  # alto del cuerpo
    w = 11 * K + 2 * K                           # margen lateral para el pelo
    s = pygame.Surface((w, h0), pygame.SRCALPHA)
    cx = w // 2
    pie = h0                                     # los pies, en la ultima fila

    skin = _d(ch.skin)
    shirt = _d(ch.shirt)
    hair = _d(ch.hair)

    def bloque(color, x0, x1, y0, y1):
        """x0..x1 desde el centro, y0..y1 desde los pies (hacia arriba).

        Todo tiene que caber entre y=0 y y=-20. Si algo se sale, se recorta y
        smoothscale aplasta lo que queda.
        """
        pygame.draw.rect(
            s, color,
            (int(cx + x0 * K), int(pie + y0 * K),
             max(1, int(round((x1 - x0) * K))),
             max(1, int(round((y1 - y0) * K)))))

    # --- piernas: se ven, el pantaloncillo es corto
    bloque(skin, -2.2, -0.5, -6.0, -1.0)
    bloque(skin, 0.5, 2.2, -6.0, -1.0)
    # zapatillas
    bloque((58, 48, 42), -2.4, -0.5, -1.0, 0.0)
    bloque((58, 48, 42), 0.5, 2.4, -1.0, 0.0)

    # --- pantaloncillo blanco
    bloque((244, 244, 248), -3.0, 3.0, -8.5, -5.0)

    # --- torso con polo
    bloque(shirt, -3.2, 3.2, -14.5, -7.5)

    # --- cabeza
    bloque(skin, -2.3, 2.3, -20.0, -13.5)

    # --- pelo segun HEAD: corto, melena, rabo, gorro, calvo
    hj = [0, 2, 1, 3, 4][ch.head % 5]
    if hj == 0:        # corto
        bloque(hair, -2.5, 2.5, -20.0, -18.0)
    elif hj == 2:      # melena
        bloque(hair, -2.9, 2.9, -20.0, -14.5)
    elif hj == 1:      # rabo
        bloque(hair, -2.5, 2.5, -20.0, -18.0)
        bloque(hair, 2.1, 3.8, -18.5, -15.0)
    elif hj == 3:      # gorro
        bloque(shirt, -2.6, 2.6, -20.0, -17.5)
    elif hj == 4:      # calvo
        bloque(skin, -2.4, 2.4, -19.8, -18.4)

    # Se escala SIEMPRE, incluso con K == 1. Con K=1 el lienzo mide 20 px y lo
    # pedido puede ser 18: sin el smoothscale la altura no era la pedida y los
    # pies no apoyaban donde tocaba.
    return pygame.transform.smoothscale(
        s, (max(1, int(round(w * alto_px / h0))), max(1, int(round(alto_px)))))


def sombra_jugador(alto_px: float, ancho_px: float) -> Surface:
    """Sombra en el suelo, aparte del cuerpo.

    Va pegada a la fila del suelo (sy), no al cuerpo: una sombra esta en el
    suelo aunque el jugador este en el aire.

    PITfall: pygame.draw NO mezcla sobre SRCALPHA, sustituye el pixel entero.
    Con alpha alto sale una mancha solida, no una sombra: por eso va bajo.
    """
    a = max(6.0, float(ancho_px))
    w = int(round(a))
    h = max(3, int(round(w * 0.34)))
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (0, 0, 0, 55), pygame.Rect(0, 0, w, h))
    return s


def sprite_raqueta(fase: float = 0.0) -> Surface:
    """Raqueta: arco que gira con el swing."""
    r = 9
    s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
    cx = cy = r + 2
    ang = math.radians(-40 + fase * 140)
    ex = cx + math.cos(ang) * r
    ey = cy - math.sin(ang) * r
    pygame.draw.line(s, (60, 40, 28), (cx, cy), (int(ex), int(ey)), 2)
    pygame.draw.ellipse(s, (226, 226, 230),
                        pygame.Rect(int(ex) - 3, int(ey) - 4, 6, 8))
    return s


PELOTA_COLOR = (189, 173, 0)
PELOTA_COLOR_ROJA = (148, 0, 41)
BALON_FILAS_BAJA = (2, 4, 4, 2)
BALON_FILAS_MEDIA = (3, 5, 5, 5, 3)
BALON_FILAS_ALTA = (3, 5, 7, 7, 7, 5, 3)


def color_pelota_de(backdrop: str) -> tuple[int, int, int]:
    """Color ROM por pista: roja en playa y montana para contrastar; amarilla en el resto."""
    if backdrop in ('playa', 'montana'):
        return PELOTA_COLOR_ROJA
    return PELOTA_COLOR


def sprite_pelota(esc: int = 1, color: tuple[int, int, int] = PELOTA_COLOR) -> Surface:
    """Pelota con el color MEDIDO del original (ROM CGRAM (189,173,0) / (148,0,41))."""
    r = max(1, 2 * esc)
    s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
    pygame.draw.circle(s, color, (r + 1, r + 1), r)
    return s


def dibujar_sprite_balon(screen: pygame.Surface, cam, cx: float, cy: float,
                         filas: tuple[int, ...], col: tuple[int, int, int]) -> None:
    """Dibuja el sprite ROM de la pelota (4x4 / 5x5 / 7x7) escalado a la ventana."""
    sx = float(cam.w) / 256.0
    sy = float(cam.h) / 224.0
    n_filas = len(filas)
    y_inicio = -(n_filas // 2)
    cx_w = round(float(cx))
    cy_w = round(float(cy))
    for dy, ancho in enumerate(filas):
        x0 = cx_w + int(round((-(ancho // 2)) * sx))
        x1 = cx_w + int(round((-(ancho // 2) + ancho) * sx))
        y0 = cy_w + int(round((y_inicio + dy) * sy))
        y1 = cy_w + int(round((y_inicio + dy + 1) * sy))
        pygame.draw.rect(screen, col, pygame.Rect(x0, y0, max(1, x1 - x0), max(1, y1 - y0)))


def dibujar_radar_balon(screen: pygame.Surface, cam, cx: float, col: tuple[int, int, int]) -> None:
    """Indicador OAM de pelota alta fuera de pantalla (espejo de court_view.gd)."""
    sx = float(cam.w) / 256.0
    sy = float(cam.h) / 224.0
    negro = (0, 0, 0)
    cx_w = round(float(cx))
    for rx, ry, rw, c in (
        (-3, 3, 7, negro),
        (-2, 4, 5, col),
        (-1, 5, 3, col),
        (0, 6, 1, col),
        (0, 7, 1, negro),
    ):
        x0 = cx_w + int(round(rx * sx))
        x1 = cx_w + int(round((rx + rw) * sx))
        y0 = int(round(ry * sy))
        y1 = int(round((ry + 1) * sy))
        pygame.draw.rect(screen, c, pygame.Rect(x0, y0, max(1, x1 - x0), max(1, y1 - y0)))


# ============================================================================
# ANIMACIONES DEL ROM (anim_acciones.json + anim_atlas.png)
# Espejo simétrico y determinista de smash-tennis-godot/src/render/court_view.gd
# ============================================================================

PXM_REF = {"cerca": 18.5093, "lejos": 14.7841}
SAQUE_MARCA = 60
SAQUE_PREP = 10
SAQUE_CONTACTO = 93
SAQUE_FIN = 160
SAQUE_RITMO = 33.0 / 24.0
FLIP_CX = {"cerca": -3.0, "lejos": -2.0}
SWING_DUR = 0.55
DIVE_DUR = 0.55
# 0,70 s = los 42 frames medidos del ROM para levantarse tras el buceo
# ($01:A747, HALLAZGOS 30.1).  Tiene que ser el MISMO que player.py::caido.
CAIDO_DUR = 0.70
UMBRAL_PASOS = 0.8

_anim_atlas = None
_anim_rects = {}
_anim_k = {"cerca": 7.0, "lejos": 5.5}
_anim_clips = {"cerca": {}, "lejos": {}}
_anim_est = {}
_atlases_personajes = {}


def _dur_clip(c: dict) -> int:
    return sum(int(fr[1]) for fr in c.get("fotogramas", []))


def _plano_clip(fotogramas: list) -> list:
    out = []
    for fr in fotogramas:
        h = fr[0]
        count = int(fr[1])
        dx = float(fr[2])
        for _ in range(count):
            out.append([h, dx])
    return out


def _cargar_animaciones():
    global _anim_atlas, _anim_rects, _anim_k, _anim_clips
    if _anim_atlas is not None:
        return
    ruta_anim = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'anim', 'anim_acciones.json')
    ruta_atlas = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'anim', 'anim_atlas.png')
    if not os.path.exists(ruta_anim) or not os.path.exists(ruta_atlas):
        return
    try:
        with open(ruta_anim, 'r', encoding='utf-8') as f:
            doc = json.load(f)
        _anim_atlas = pygame.image.load(ruta_atlas).convert_alpha()
        for h, info in doc.get("poses", {}).items():
            r = info.get("rect")
            if r:
                _anim_rects[h] = pygame.Rect(int(r[0]), int(r[1]), int(r[2]), int(r[3]))
        k = doc.get("anclaje_k")
        if k:
            _anim_k["cerca"] = float(k.get("cerca", 7.0))
            _anim_k["lejos"] = float(k.get("lejos", 5.5))
        for lado in ["cerca", "lejos"]:
            _anim_clips[lado] = {}
            cl = doc.get("lados", {}).get(lado, {}).get("clips", {})
            for acc, lst in cl.items():
                if not isinstance(lst, list) or not lst:
                    continue
                sorted_lst = sorted(lst, key=_dur_clip)
                c = sorted_lst[len(sorted_lst) // 2]
                _anim_clips[lado][acc] = {
                    "frames": _plano_clip(c.get("fotogramas", [])),
                    "marca": int(c.get("marca", 0))
                }
            for acc in ["espera", "pasos", "saque_pica"]:
                if acc in cl and isinstance(cl[acc], dict) and "fotogramas" in cl[acc]:
                    _anim_clips[lado][acc] = {
                        "frames": _plano_clip(cl[acc]["fotogramas"]),
                        "marca": 0
                    }
    except Exception as e:
        print(f"Error cargando animaciones: {e}")


def actualizar_animaciones(dt: float = 1.0 / 60.0):
    global _anim_est
    for idx in _anim_est:
        _anim_est[idx]["t"] += dt


def _reloj(j, acc: str) -> float:
    global _anim_est
    idx = getattr(j, "idx", 0)
    r = _anim_est.get(idx)
    if r is None or r.get("acc") != acc:
        _anim_est[idx] = {"acc": acc, "t": 0.0}
        return 0.0
    return float(r.get("t", 0.0))


def _ultimo_smash(partido) -> bool:
    if not partido:
        return False
    sh = getattr(partido, "ultimo_golpe", None)
    if isinstance(sh, dict):
        return sh.get("family", "") == "SMASH"
    return getattr(sh, "family", "") == "SMASH"


def _jugador_flip(j, partido) -> bool:
    if getattr(j, "golpe_t", 0.0) > 0.0:
        return bool(getattr(j, "golpe_flip", False))
    if getattr(j, "caido", 0.0) > 0.0 or getattr(j, "dive_t", 0.0) > 0.0:
        return bool(getattr(j, "dive_flip", False))
    if getattr(j, "swing_t", 0.0) > 0.0:
        return bool(getattr(j, "swing_flip", False))
    arm = int(getattr(j.ch, "arm", 1) if not isinstance(j.ch, dict) else j.ch.get("arm", 1))
    if getattr(j, "sacando", False) or getattr(j, "en_saque", False):
        return arm == 0
    vel = j.vel_actual() if callable(getattr(j, "vel_actual", None)) else math.hypot(getattr(j, "vx", 0.0), getattr(j, "vz", 0.0))
    if vel > UMBRAL_PASOS:
        return (j.vx * float(j.lado)) < -0.2
    return arm == 0


def _frame_animacion(j, lado: str, partido) -> list:
    clips = _anim_clips.get(lado, {})
    if not clips:
        return []
    acc = ""
    k = 0
    idx = getattr(j, "idx", 0)
    rr = _anim_est.get(idx)
    caido = getattr(j, "caido", 0.0)
    dive_t = getattr(j, "dive_t", 0.0)
    sacando = getattr(j, "sacando", False)
    en_saque = getattr(j, "en_saque", False)
    swing_t = getattr(j, "swing_t", 0.0)
    swing_el = float(getattr(j, "swing_el", 0.0))
    swing_tipo = getattr(j, "swing_tipo", "")
    vel = j.vel_actual() if callable(getattr(j, "vel_actual", None)) else math.hypot(getattr(j, "vx", 0.0), getattr(j, "vz", 0.0))
    golpe_t = float(getattr(j, "golpe_t", 0.0))
    golpe_tipo = getattr(j, "golpe_tipo", "")

    if golpe_t > 0.0 and f"golpe_{golpe_tipo}" in clips:
        if rr is not None:
            rr["fase"] = ""
        acc = f"golpe_{golpe_tipo}"
        el_g = max(0.0, float(getattr(j, "golpe_dur", 0.0)) - golpe_t)
        k = max(0, int(math.floor(el_g * 60.0 + 0.001)))
    elif caido > 0.0 or dive_t > 0.0:
        acc = "buceo"
        t = (DIVE_DUR - dive_t) if dive_t > 0.0 else DIVE_DUR + (CAIDO_DUR - caido)
        k = int(t * 60.0)
    elif getattr(j, "saque_fallo_t", 0.0) > 0.0 and "saque_fallo" in clips:
        if rr is not None:
            rr["fase"] = ""
        acc = "saque_fallo"
        el_f = max(0.0, float(getattr(j, "saque_fallo_dur", 0.0)) - float(getattr(j, "saque_fallo_t", 0.0)))
        k = max(0, int(math.floor(el_f * 60.0 + 0.001)))
    elif swing_t > 0.0 and swing_tipo == "saque":
        if rr is not None:
            rr["fase"] = ""
        if "saque_golpe" in clips:
            acc = "saque_golpe"
            k = max(0, int(math.floor(swing_el * 60.0 + 0.001)))
        else:
            acc = "saque"
            k = SAQUE_CONTACTO + max(0, int(math.floor(swing_el * 60.0 + 0.001)))
    elif sacando and getattr(j, "swing_en_toss", False):
        if rr is not None:
            rr["fase"] = ""
        vel_j = j.vel_actual() if callable(getattr(j, "vel_actual", None)) else math.hypot(getattr(j, "vx", 0.0), getattr(j, "vz", 0.0))
        if vel_j > UMBRAL_PASOS and "pasos" in clips:
            acc = "pasos"
        elif "espera" in clips:
            acc = "espera"
        sw_dur = float(getattr(j, "swing_dur", 0.55))
        k = max(0, int(math.floor(max(0.0, swing_el - sw_dur) * 60.0 + 0.001)))
    elif sacando:
        if "saque_toss" in clips:
            acc = "saque_toss"
            k = int(math.floor(_reloj(j, "saque_toss") * 60.0))
        else:
            if rr is None or rr.get("fase") != "viento":
                rr = {"acc": "saque", "t": 0.0, "fase": "viento"}
                _anim_est[idx] = rr
            acc = "saque"
            t_val = float(rr.get("t", 0.0))
            k = max(0, min(SAQUE_CONTACTO - 1, int(SAQUE_MARCA + int(t_val * 60.0 * SAQUE_RITMO))))
    elif en_saque and getattr(j, "pica_t", 0.0) > 0.0:
        if rr is not None:
            rr["fase"] = ""
        acc = "saque_pica"
        k = max(0, int(math.floor((getattr(j, "pica_dur", 0.0) - getattr(j, "pica_t", 0.0)) * 60.0)))
    elif en_saque and getattr(j, "saque_recoge_t", 0.0) > 0.0 and "saque_recoge" in clips:
        if rr is not None:
            rr["fase"] = ""
        acc = "saque_recoge"
        k = max(0, int(math.floor((0.20 - float(getattr(j, "saque_recoge_t", 0.0))) * 60.0 + 0.001)))
    elif en_saque and vel <= UMBRAL_PASOS:
        if rr is not None:
            rr["fase"] = ""
        if "saque_espera" in clips:
            acc = "saque_espera"
            k = 0
        else:
            acc = "saque"
            k = SAQUE_PREP
    elif swing_t > 0.0:
        if rr is not None:
            rr["fase"] = ""
        if swing_tipo and swing_tipo in clips:
            acc = swing_tipo
        elif getattr(j, "ultimo_fue_alcance", False) and "alcance" in clips:
            acc = "alcance"
        elif _ultimo_smash(partido) and "smash" in clips:
            acc = "smash"
        else:
            acc = "derecha"
        if acc not in clips:
            acc = "derecha"
        k = max(0, int(math.floor(swing_el * 60.0 + 0.001)))
    elif vel > UMBRAL_PASOS:
        acc = "pasos"
        k = int(_reloj(j, "pasos") * 60.0)
    elif rr is not None and rr.get("fase") == "remate":
        rr["fase"] = "recup"
        rr["t_fin"] = float(rr.get("t", 0.0))
        rr["k_fin"] = SAQUE_CONTACTO + max(0, int(round(swing_el * 60.0)))
        acc = "saque"
        k = int(rr["k_fin"])
    elif rr is not None and rr.get("fase") == "recup":
        acc = "saque"
        k0 = int(rr.get("k_fin", SAQUE_CONTACTO + int(SWING_DUR * 60.0)))
        k = k0 + int((float(rr.get("t", 0.0)) - float(rr.get("t_fin", 0.0))) * 60.0)
        if k > SAQUE_FIN:
            acc = "espera"
            k = int(_reloj(j, "espera") * 60.0)
    else:
        acc = "espera"
        k = int(_reloj(j, "espera") * 60.0)

    if acc not in clips:
        return []
    fr_list = clips[acc]["frames"]
    if not fr_list:
        return []
    if acc in ["pasos", "espera", "saque_pica"]:
        k = k % len(fr_list)
    else:
        k = max(0, min(k, len(fr_list) - 1))
    return fr_list[k]


def _paletizar_atlas(src_surf: pygame.Surface, ch) -> pygame.Surface:
    idx = getattr(ch, "idx", 0) if not isinstance(ch, dict) else ch.get("idx", 0)
    pal = characters.PALETAS_ROM.get(idx, characters.PALETAS_ROM[0])
    p_shirt = pal["shirt"]
    p_hair = pal["hair"]
    p_skin = pal["skin"]
    p_shorts = pal["shorts"]

    s0, s1, s2 = p_shirt[0], p_shirt[1], p_shirt[2]
    h0, h1, h2 = p_hair[0], p_hair[1], p_hair[2]
    k0, k1, k2, k3 = p_skin[0], p_skin[1], p_skin[2], p_skin[3]
    sh0, sh1, sh2, sh3 = p_shorts[0], p_shorts[1], p_shorts[2], p_shorts[3]

    swapped = src_surf.copy()
    px = pygame.PixelArray(swapped)

    # Camiseta cerca (base rojo)
    px.replace((198, 0, 0), s0)
    px.replace((165, 0, 0), s1)
    px.replace((132, 0, 0), s2)

    # Camiseta lejos (anim_atlas: 206,41,16 y 165,41,16)
    px.replace((206, 41, 16), s0)
    px.replace((165, 41, 16), s1)

    # Pelo cerca (base azul)
    px.replace((66, 123, 189), h0)
    px.replace((24, 90, 140), h1)
    px.replace((24, 57, 115), h2)
    px.replace((16, 16, 66), h2)

    # Pelo lejos (anim_atlas: 189,173,0 / 165,132,107 / 107,66,0)
    px.replace((189, 173, 0), h0)
    px.replace((165, 132, 107), h1)
    px.replace((107, 66, 0), h2)

    # Tono de piel (4 tonos de la ROM SNES)
    px.replace((239, 173, 99), k0)
    px.replace((206, 140, 66), k1)
    px.replace((181, 115, 41), k2)
    px.replace((148, 90, 24), k3)

    # Pantaloncillo / falda lejos (anim_atlas: 41,41,99)
    px.replace((41, 41, 99), sh1)

    if sh0 != (255, 255, 255):
        px.replace((255, 255, 255), sh0)
        px.replace((231, 231, 231), sh0)
        px.replace((214, 214, 214), sh1)
        px.replace((165, 165, 165), sh2)
        px.replace((115, 115, 115), sh3)

    del px
    return swapped


def _obtener_atlas_personaje(ch):
    global _atlases_personajes, _anim_atlas
    if _anim_atlas is None:
        return None
    idx = getattr(ch, "idx", 0) if not isinstance(ch, dict) else ch.get("idx", 0)
    if idx in _atlases_personajes:
        return _atlases_personajes[idx]
    if idx == 0:
        _atlases_personajes[0] = _anim_atlas
        return _anim_atlas
    swapped = _paletizar_atlas(_anim_atlas, ch)
    _atlases_personajes[idx] = swapped
    return swapped


def dibujar_jugador(screen: pygame.Surface, cam, j, partido=None):
    _cargar_animaciones()
    lado = "cerca" if getattr(j, "lado", 1) > 0 else "lejos"
    fr = []
    if _anim_atlas is not None and _anim_clips.get(lado):
        fr = _frame_animacion(j, lado, partido)
    if fr and fr[0] in _anim_rects:
        pose_hash = fr[0]
        dx_val = float(fr[1])
        rect = _anim_rects[pose_hash]
        esc = cam.px_m_vertical(j.z) / float(PXM_REF[lado])
        pr = cam.proyectar(j.x, j.z)
        w = max(1, int(round(rect.w * esc)))
        h = max(1, int(round(rect.h * esc)))
        flip = _jugador_flip(j, partido)
        ox = int(round(pr[0] + esc * (2.0 * FLIP_CX[lado] - (dx_val - _anim_k[lado])) - w)) \
            if flip else int(round(pr[0] + esc * (dx_val - _anim_k[lado])))
        oy = int(round(pr[1])) - h - int(round(float(getattr(j, "y", 0.0)) * cam.px_m_vertical(j.z)))

        atlas = _obtener_atlas_personaje(getattr(j, "ch", None))
        if atlas is None:
            atlas = _anim_atlas
        sub = atlas.subsurface(rect)
        if sub.get_width() != w or sub.get_height() != h:
            sub = pygame.transform.scale(sub, (w, h))
        if flip:
            sub = pygame.transform.flip(sub, True, False)
        screen.blit(sub, (ox, oy))
        return

    # Fallback to static sprite
    alto = 2.40 * cam.px_m_vertical(j.z)
    sp = sprite_jugador(j.ch, alto)
    pr = cam.proyectar(j.x, j.z)
    screen.blit(sp, (int(pr[0]) - sp.get_width() // 2, int(pr[1]) - sp.get_height()))

