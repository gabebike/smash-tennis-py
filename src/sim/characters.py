"""
characters.py - Los 20 jugadores.

Del manual europeo: "Selecciona el jugador que quieras entre 20 jugadores
diferentes. Los jugadores masculinos se muestran en blanco y los femeninos
en rojo."

Del PLAYER DATA EDITOR v0.96 del ROM (bank 02 $028D52), los campos reales:
    NAME, No., SEX, ARM, HEAD, SWING, COLOR, FORE-BACK, LARGE-SMALL
Valores encontrados en $028614: FEMALE, MALE, RIGHT, LEFT, LARGE, SMALL

CORRECCION IMPORTANTE: el clon previo inventaba "5 tipos de swing"
(RAPIDO/POTENCIA/TECNICO/DEFENSIVO/AGRESIVO). El ROM no los tiene. Los ejes
reales son SEX, ARM (diestro/zurdo), HEAD, y el agarre FORE-BACK +
LARGE/SMALL (una o dos manos, y tamaño del golpe).

12 hombres + 8 mujeres. Los nombres exactos solo estan en la pantalla de
seleccion (fuente de tiles, no texto); se usan nombres provisionales.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
import json
import os

TIPO_OFF = "OFF"
TIPO_DEF = "DEF"
TIPO_BAL = "BAL"
TIPOS_ORDEN = ["OFF", "DEF", "BAL"]
HEAD_NOMBRES = ["CORTO", "RABO", "MELENA", "GORRO", "CALVO", "AFRO", "CRESTA"]
HEAD_MAX = 6

COLORES_SHIRT = [
    [198, 0, 0], [255, 255, 255], [49, 82, 198], [214, 189, 0],
    [247, 32, 165], [57, 57, 57], [99, 173, 247], [148, 82, 214],
    [148, 148, 0], [32, 165, 148], [239, 115, 24], [49, 173, 66],
]
COLORES_HAIR = [
    [66, 123, 189], [148, 107, 41], [239, 214, 90], [49, 49, 49],
    [206, 74, 0], [189, 189, 206], [198, 115, 132], [82, 189, 140],
    [140, 82, 82], [255, 247, 173], [28, 26, 30], [57, 165, 214],
]
COLORES_SKIN = [
    [255, 224, 196], [255, 214, 173], [239, 189, 132], [239, 173, 99],
    [222, 156, 74], [206, 136, 62], [181, 115, 49], [148, 88, 44],
    [110, 62, 30], [68, 36, 18],
]
COLORES_SHORTS = [
    [255, 255, 255], [33, 57, 132], [165, 82, 231], [90, 189, 198],
    [49, 49, 57], [198, 24, 24], [214, 181, 33], [49, 132, 66],
]
COLORES_ACC = [
    [222, 41, 33], [255, 255, 255], [41, 107, 231], [247, 206, 33],
    [33, 189, 107], [247, 115, 24], [239, 66, 173], [66, 222, 214],
    [148, 74, 214], [41, 41, 49],
]


@dataclass(frozen=True)
class Character:
    idx: int
    name: str
    sex: int              # 0 = mujer (rojo), 1 = hombre (blanco)
    arm: int              # 0 = zurdo, 1 = diestro
    head: int             # 0..6  estilo de pelo
    foreback: int         # 0 = una mano, 1 = dos manos
    large: int            # 0 = golpe pequeño, 1 = golpe grande
    speed: float          # 0..1
    power: float
    control: float
    spin: float
    serve: float
    ai: float
    skin: tuple
    shirt: tuple
    hair: tuple
    shorts: tuple = ()
    tipo: str = ""
    glasses: int = 0
    headband: int = 0
    wristband: int = 0
    socks: int = 1
    acc_color: tuple = ()


def _c(i, name, sex, arm, head, fb, lg, sp, po, co, sn, se, ai,
       skin, shirt, hair):
    return Character(i, name, sex, arm, head, fb, lg, sp, po, co, sn, se, ai,
                     skin, shirt, hair, acc_color=shirt)


PALETAS_ROM = {
    0: {
        'shirt': [(198, 0, 0), (165, 0, 0), (132, 0, 0)],
        'hair': [(66, 123, 189), (24, 90, 140), (24, 57, 115)],
        'skin': [(239, 173, 99), (206, 140, 66), (181, 115, 41), (148, 90, 24)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    1: {
        'shirt': [(206, 206, 206), (123, 123, 140), (49, 49, 74)],
        'hair': [(173, 132, 57), (132, 99, 24), (90, 66, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (165, 99, 24), (123, 57, 0)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    2: {
        'shirt': [(148, 148, 0), (99, 99, 0), (49, 49, 0)],
        'hair': [(173, 132, 57), (132, 99, 24), (90, 66, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (165, 99, 24), (123, 57, 0)],
        'shorts': [(181, 90, 255), (140, 57, 206), (90, 24, 148), (49, 0, 99)],
    },
    3: {
        'shirt': [(181, 173, 0), (115, 115, 0), (49, 49, 0)],
        'hair': [(247, 222, 165), (173, 132, 57), (123, 90, 0)],
        'skin': [(239, 198, 140), (206, 165, 99), (181, 132, 74), (123, 82, 33)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    4: {
        'shirt': [(255, 255, 255), (214, 214, 214), (165, 165, 165)],
        'hair': [(173, 173, 0), (148, 148, 0), (115, 115, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (181, 115, 41), (148, 90, 24)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    5: {
        'shirt': [(57, 57, 57), (24, 24, 24), (0, 0, 0)],
        'hair': [(82, 82, 82), (41, 41, 41), (0, 0, 0)],
        'skin': [(239, 173, 49), (206, 132, 33), (165, 90, 16), (123, 57, 0)],
        'shorts': [(123, 214, 214), (90, 173, 173), (66, 123, 123), (33, 90, 90)],
    },
    6: {
        'shirt': [(165, 165, 165), (123, 123, 123), (90, 90, 90)],
        'hair': [(148, 107, 0), (115, 74, 0), (82, 41, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (165, 99, 24), (123, 57, 0)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    7: {
        'shirt': [(148, 189, 255), (123, 165, 239), (99, 132, 214)],
        'hair': [(132, 90, 90), (99, 66, 66), (41, 24, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (181, 115, 41), (148, 90, 24)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    8: {
        'shirt': [(239, 0, 0), (189, 0, 0), (132, 0, 0)],
        'hair': [(140, 82, 82), (90, 66, 66), (41, 24, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (181, 115, 41), (148, 90, 24)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    9: {
        'shirt': [(140, 140, 165), (99, 99, 123), (66, 66, 90)],
        'hair': [(148, 107, 0), (115, 74, 0), (82, 41, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (165, 99, 24), (123, 57, 0)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    10: {
        'shirt': [(156, 99, 214), (107, 49, 165), (57, 0, 115)],
        'hair': [(107, 107, 107), (24, 24, 49), (0, 0, 24)],
        'skin': [(206, 140, 66), (173, 107, 41), (132, 74, 16), (99, 49, 0)],
        'shorts': [(214, 148, 214), (181, 115, 181), (148, 90, 148), (115, 66, 115)],
    },
    11: {
        'shirt': [(123, 123, 189), (90, 90, 140), (74, 74, 99)],
        'hair': [(239, 239, 0), (181, 181, 0), (132, 132, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (181, 115, 41), (148, 90, 24)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    12: {
        'shirt': [(255, 255, 255), (214, 214, 214), (165, 165, 165)],
        'hair': [(255, 255, 189), (214, 198, 132), (165, 132, 74)],
        'skin': [(255, 214, 173), (231, 148, 99), (173, 107, 66), (123, 66, 33)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    13: {
        'shirt': [(82, 82, 198), (66, 66, 165), (49, 49, 123)],
        'hair': [(247, 222, 165), (173, 132, 57), (123, 90, 0)],
        'skin': [(239, 198, 140), (206, 165, 99), (181, 132, 74), (123, 82, 33)],
        'shorts': [(0, 165, 214), (0, 115, 173), (0, 66, 132), (0, 24, 90)],
    },
    14: {
        'shirt': [(255, 173, 231), (255, 16, 255), (247, 0, 165)],
        'hair': [(255, 255, 189), (206, 198, 0), (181, 123, 0)],
        'skin': [(255, 206, 165), (214, 156, 123), (173, 115, 74), (140, 82, 41)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    15: {
        'shirt': [(140, 148, 206), (90, 99, 165), (82, 49, 107)],
        'hair': [(181, 165, 123), (132, 99, 41), (99, 74, 0)],
        'skin': [(239, 198, 140), (206, 165, 99), (181, 132, 74), (123, 82, 33)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    16: {
        'shirt': [(206, 255, 255), (165, 222, 222), (123, 181, 181)],
        'hair': [(198, 156, 156), (189, 115, 115), (165, 66, 66)],
        'skin': [(239, 173, 99), (206, 140, 82), (173, 107, 66), (123, 66, 33)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    17: {
        'shirt': [(140, 148, 206), (90, 99, 165), (82, 49, 107)],
        'hair': [(206, 74, 0), (140, 33, 0), (82, 24, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (165, 99, 24), (123, 57, 0)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    18: {
        'shirt': [(255, 255, 255), (214, 214, 214), (165, 165, 165)],
        'hair': [(173, 173, 0), (148, 148, 0), (115, 115, 0)],
        'skin': [(239, 173, 99), (206, 140, 66), (181, 115, 41), (148, 90, 24)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
    19: {
        'shirt': [(206, 255, 255), (165, 222, 222), (123, 181, 181)],
        'hair': [(115, 222, 173), (66, 148, 115), (24, 82, 66)],
        'skin': [(239, 173, 99), (206, 140, 82), (173, 107, 66), (123, 66, 33)],
        'shorts': [(255, 255, 255), (214, 214, 214), (165, 165, 165), (115, 115, 115)],
    },
}


C = (
        _c(0, "MIKE", 1, 1, 0, 1, 1, 0.95, 0.98, 0.84, 0.88, 0.92, 0.92,
          (239, 173, 99), (198, 0, 0), (66, 123, 189)),
        _c(1, "DAN", 1, 1, 1, 0, 0, 0.86, 0.86, 0.90, 0.84, 0.83, 0.88,
          (239, 173, 99), (206, 206, 206), (173, 132, 57)),
        _c(2, "JOHN", 1, 1, 2, 1, 1, 0.92, 0.92, 0.80, 0.86, 0.88, 0.88,
          (239, 173, 99), (148, 148, 0), (173, 132, 57)),
        _c(3, "DARREN", 1, 1, 3, 0, 1, 0.86, 0.86, 0.76, 0.82, 0.96, 0.84,
          (239, 198, 140), (181, 173, 0), (247, 222, 165)),
        _c(4, "MATT", 1, 1, 4, 1, 1, 0.86, 0.89, 0.84, 0.92, 0.80, 0.86,
          (239, 173, 99), (255, 255, 255), (173, 173, 0)),
        _c(5, "MARK", 1, 1, 0, 0, 0, 0.86, 0.85, 0.90, 0.82, 0.88, 0.92,
          (239, 173, 49), (57, 57, 57), (82, 82, 82)),
        _c(6, "PETER", 1, 1, 2, 1, 1, 0.84, 0.87, 0.88, 0.86, 0.84, 0.92,
          (239, 173, 99), (165, 165, 165), (148, 107, 0)),
        _c(7, "PAUL", 1, 1, 1, 1, 0, 0.90, 0.87, 0.78, 0.86, 0.98, 0.86,
          (239, 173, 99), (148, 189, 255), (132, 90, 90)),
        _c(8, "IAN", 1, 1, 3, 0, 1, 0.84, 0.81, 0.90, 0.84, 0.77, 0.82,
          (239, 173, 99), (239, 0, 0), (140, 82, 82)),
        _c(9, "TONY", 1, 1, 0, 1, 1, 0.82, 0.84, 0.84, 0.84, 0.86, 0.86,
          (239, 173, 99), (140, 140, 165), (148, 107, 0)),
        _c(10, "BRIAN", 1, 0, 4, 0, 0, 0.82, 0.78, 0.92, 0.86, 0.82, 0.84,
          (206, 140, 66), (156, 99, 214), (107, 107, 107)),
        _c(11, "STEVE", 1, 0, 1, 1, 1, 0.76, 0.89, 0.82, 0.96, 0.80, 0.90,
          (239, 173, 99), (123, 123, 189), (239, 239, 0)),
        _c(12, "HELEN", 0, 1, 1, 1, 1, 0.84, 0.88, 0.82, 0.90, 0.88, 0.88,
          (255, 214, 173), (255, 255, 255), (255, 255, 189)),
        _c(13, "SUSAN", 0, 1, 0, 0, 1, 0.84, 0.85, 0.80, 0.88, 0.86, 0.84,
          (239, 198, 140), (82, 82, 198), (247, 222, 165)),
        _c(14, "JULIE", 0, 0, 2, 0, 0, 0.82, 0.78, 0.92, 0.88, 0.80, 0.84,
          (255, 206, 165), (255, 173, 231), (255, 255, 189)),
        _c(15, "ROSE", 0, 1, 3, 1, 1, 0.84, 0.80, 0.90, 0.80, 0.80, 0.84,
          (239, 198, 140), (140, 148, 206), (181, 165, 123)),
        _c(16, "CAROL", 0, 1, 1, 1, 0, 0.86, 0.85, 0.84, 0.86, 0.78, 0.86,
          (239, 173, 99), (206, 255, 255), (198, 156, 156)),
        _c(17, "MARINA", 0, 1, 4, 0, 0, 0.84, 0.81, 0.86, 0.88, 0.82, 0.86,
          (239, 173, 99), (140, 148, 206), (206, 74, 0)),
        _c(18, "KIRSTY", 0, 1, 0, 1, 1, 0.78, 0.78, 0.94, 0.80, 0.76, 0.84,
          (239, 173, 99), (255, 255, 255), (173, 173, 0)),
        _c(19, "NINA", 0, 0, 2, 0, 0, 0.76, 0.74, 0.92, 0.82, 0.74, 0.80,
          (239, 173, 99), (206, 255, 255), (115, 222, 173)),
)

assert len(C) == 20
assert sum(1 for c in C if c.sex == 0) == 8, "deben ser 8 mujeres"
assert sum(1 for c in C if c.sex == 1) == 12, "deben ser 12 hombres"


class _CustomStore:
    loaded = False
    ruta = ""
    overrides: dict[int, Character] = {}
    creados: list[Character] = []
    ultimo_custom_idx: int = -1
    poses_cache: list | None = None


def _ruta_actual() -> str:
    if _CustomStore.ruta:
        return _CustomStore.ruta
    return os.path.join(os.path.expanduser("~"), ".smash_tennis", "personajes_custom.json")


def establecer_ruta_custom(ruta: str):
    _CustomStore.ruta = ruta
    _CustomStore.loaded = False
    _CustomStore.overrides = {}
    _CustomStore.creados = []
    _CustomStore.ultimo_custom_idx = -1


def tipo_por_stats(ch) -> str:
    pw = float(ch.get('power', 0.85) if isinstance(ch, dict) else getattr(ch, 'power', 0.85))
    sv = float(ch.get('serve', 0.85) if isinstance(ch, dict) else getattr(ch, 'serve', 0.85))
    sp = float(ch.get('speed', 0.85) if isinstance(ch, dict) else getattr(ch, 'speed', 0.85))
    co = float(ch.get('control', 0.85) if isinstance(ch, dict) else getattr(ch, 'control', 0.85))
    diff = (pw + sv) * 0.5 - (sp + co) * 0.5
    if diff >= 0.035:
        return TIPO_OFF
    if diff < -0.045:
        return TIPO_DEF
    return TIPO_BAL


def tipo_de(ch) -> str:
    t = str(ch.get('tipo', '') if isinstance(ch, dict) else getattr(ch, 'tipo', ''))
    if t in TIPOS_ORDEN:
        return t
    return tipo_por_stats(ch)


def _rgb_tuple(v, default=(255, 255, 255)) -> tuple:
    if isinstance(v, (list, tuple)) and len(v) >= 3:
        return (max(0, min(255, int(v[0]))), max(0, min(255, int(v[1]))), max(0, min(255, int(v[2]))))
    return default


def _get_rom_char(idx: int) -> Character:
    base = C[idx % 20]
    pal = PALETAS_ROM.get(base.idx, PALETAS_ROM[0])
    return replace(
        base,
        shorts=pal['shorts'][0],
        tipo=tipo_por_stats(base),
        glasses=0,
        headband=0,
        wristband=0,
        socks=1,
        acc_color=pal['shirt'][0],
    )


def _dict_a_char(raw: dict, base_ref: Character) -> Character:
    idx = int(raw.get('idx', base_ref.idx))
    name = str(raw.get('name', base_ref.name)).upper()[:8].strip() or "PLAYER"
    sex = max(0, min(1, int(raw.get('sex', base_ref.sex))))
    arm = max(0, min(1, int(raw.get('arm', base_ref.arm))))
    head = max(0, min(HEAD_MAX, int(raw.get('head', base_ref.head))))
    fb = max(0, min(1, int(raw.get('foreback', base_ref.foreback))))
    lg = max(0, min(1, int(raw.get('large', base_ref.large))))
    sp = max(0.60, min(0.99, float(raw.get('speed', base_ref.speed))))
    po = max(0.60, min(0.99, float(raw.get('power', base_ref.power))))
    co = max(0.60, min(0.99, float(raw.get('control', base_ref.control))))
    sn = max(0.60, min(0.99, float(raw.get('spin', base_ref.spin))))
    sv = max(0.60, min(0.99, float(raw.get('serve', base_ref.serve))))
    ai = max(0.60, min(0.99, float(raw.get('ai', base_ref.ai))))
    skin = _rgb_tuple(raw.get('skin', base_ref.skin), base_ref.skin)
    shirt = _rgb_tuple(raw.get('shirt', base_ref.shirt), base_ref.shirt)
    hair = _rgb_tuple(raw.get('hair', base_ref.hair), base_ref.hair)
    shorts = _rgb_tuple(raw.get('shorts', base_ref.shorts), base_ref.shorts or (255, 255, 255)) if (raw.get('shorts') or base_ref.shorts) else ()
    glasses = max(0, min(1, int(raw.get('glasses', getattr(base_ref, 'glasses', 0)))))
    headband = max(0, min(1, int(raw.get('headband', getattr(base_ref, 'headband', 0)))))
    wristband = max(0, min(1, int(raw.get('wristband', getattr(base_ref, 'wristband', 0)))))
    socks = max(0, min(1, int(raw.get('socks', getattr(base_ref, 'socks', 1)))))
    base_acc = getattr(base_ref, 'acc_color', ()) or shirt
    acc_color = _rgb_tuple(raw.get('acc_color', base_acc), base_acc or (222, 41, 33))
    tmp = Character(idx, name, sex, arm, head, fb, lg, sp, po, co, sn, sv, ai,
                    skin, shirt, hair, shorts, str(raw.get('tipo', '')),
                    glasses, headband, wristband, socks, acc_color)
    t_fin = tipo_de(tmp)
    return replace(tmp, tipo=t_fin)


def _char_a_dict(ch) -> dict:
    if isinstance(ch, dict):
        d = dict(ch)
        d['name'] = str(d.get('name', 'PLAYER')).upper()[:8]
        d['tipo'] = tipo_de(d)
        for k in ('skin', 'shirt', 'hair', 'shorts'):
            d[k] = list(_rgb_tuple(d.get(k, (255, 255, 255))))
        d['glasses'] = max(0, min(1, int(d.get('glasses', 0))))
        d['headband'] = max(0, min(1, int(d.get('headband', 0))))
        d['wristband'] = max(0, min(1, int(d.get('wristband', 0))))
        d['socks'] = max(0, min(1, int(d.get('socks', 1))))
        d['acc_color'] = list(_rgb_tuple(d.get('acc_color', d['shirt']), tuple(d['shirt'])))
        return d
    acc = getattr(ch, 'acc_color', ()) or ch.shirt
    return {
        'idx': int(ch.idx),
        'name': str(ch.name).upper()[:8],
        'sex': int(ch.sex),
        'arm': int(ch.arm),
        'head': max(0, min(HEAD_MAX, int(ch.head))),
        'foreback': int(ch.foreback),
        'large': int(ch.large),
        'speed': float(ch.speed),
        'power': float(ch.power),
        'control': float(ch.control),
        'spin': float(ch.spin),
        'serve': float(ch.serve),
        'ai': float(ch.ai),
        'tipo': tipo_de(ch),
        'skin': list(ch.skin),
        'shirt': list(ch.shirt),
        'hair': list(ch.hair),
        'shorts': list(getattr(ch, 'shorts', (255, 255, 255))),
        'glasses': max(0, min(1, int(getattr(ch, 'glasses', 0)))),
        'headband': max(0, min(1, int(getattr(ch, 'headband', 0)))),
        'wristband': max(0, min(1, int(getattr(ch, 'wristband', 0)))),
        'socks': max(0, min(1, int(getattr(ch, 'socks', 1)))),
        'acc_color': list(_rgb_tuple(acc, (222, 41, 33))),
    }


def cargar_custom(forzar: bool = False):
    if _CustomStore.loaded and not forzar:
        return
    _CustomStore.loaded = True
    _CustomStore.overrides = {}
    _CustomStore.creados = []
    ruta = _ruta_actual()
    if not os.path.exists(ruta):
        return
    try:
        with open(ruta, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except Exception:
        return
    if not isinstance(data, dict):
        return
    for k, v in (data.get('overrides') or {}).items():
        try:
            idx = int(k)
        except Exception:
            continue
        if 0 <= idx < 20 and isinstance(v, dict):
            vv = dict(v)
            vv['idx'] = idx
            _CustomStore.overrides[idx] = _dict_a_char(vv, _get_rom_char(idx))
    for item in (data.get('creados') or []):
        if isinstance(item, dict):
            idx = int(item.get('idx', 20))
            if idx < 20:
                continue
            _CustomStore.creados.append(_dict_a_char(item, _get_rom_char(idx % 20)))


def guardar_custom() -> bool:
    ruta = _ruta_actual()
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        payload = {
            'overrides': {str(k): _char_a_dict(v) for k, v in _CustomStore.overrides.items()},
            'creados': [_char_a_dict(v) for v in _CustomStore.creados],
        }
        with open(ruta, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2)
        return True
    except Exception:
        return False


def lista_activa() -> list[Character]:
    cargar_custom()
    out = []
    for i in range(20):
        out.append(_CustomStore.overrides[i] if i in _CustomStore.overrides else _get_rom_char(i))
    extras = sorted(_CustomStore.creados, key=lambda c: c.idx)
    out.extend(extras)
    return out


def cantidad() -> int:
    return len(lista_activa())


def grupos_por_tipo() -> dict[str, list[Character]]:
    g = {TIPO_OFF: [], TIPO_DEF: [], TIPO_BAL: []}
    for ch in lista_activa():
        g[tipo_de(ch)].append(ch)
    return g


def es_custom(idx: int) -> bool:
    cargar_custom()
    return idx >= 20 or idx in _CustomStore.overrides


def _siguiente_idx_libre() -> int:
    mx = 19
    for c in _CustomStore.creados:
        mx = max(mx, c.idx)
    return mx + 1


def ultimo_custom_idx() -> int:
    return int(_CustomStore.ultimo_custom_idx)


def guardar_personaje(data: dict) -> int:
    cargar_custom()
    idx = int(data.get('idx', 0))
    if 0 <= idx < 20:
        ch = _dict_a_char(data, _get_rom_char(idx))
        _CustomStore.overrides[idx] = replace(ch, idx=idx)
    else:
        if idx < 20:
            idx = _siguiente_idx_libre()
        d2 = dict(data)
        d2['idx'] = idx
        ch = _dict_a_char(d2, _get_rom_char(idx % 20))
        replaced = False
        for i, cur in enumerate(_CustomStore.creados):
            if cur.idx == idx:
                _CustomStore.creados[i] = ch
                replaced = True
                break
        if not replaced:
            _CustomStore.creados.append(ch)
    _CustomStore.ultimo_custom_idx = idx
    guardar_custom()
    return idx


def crear_personaje(base_data: dict | None = None) -> int:
    cargar_custom()
    idx = _siguiente_idx_libre()
    base = dict(base_data) if base_data else _char_a_dict(_get_rom_char(0))
    old_idx = int(base.get('idx', 0))
    base['idx'] = idx
    if 'name' not in base or str(base['name']) == get(old_idx).name:
        base['name'] = f"CUST {idx - 19}"
    return guardar_personaje(base)


def reset_o_eliminar(idx: int):
    cargar_custom()
    if idx < 20:
        _CustomStore.overrides.pop(idx, None)
    else:
        _CustomStore.creados = [c for c in _CustomStore.creados if c.idx != idx]
    if _CustomStore.ultimo_custom_idx == idx:
        _CustomStore.ultimo_custom_idx = -1
    guardar_custom()


def _sombrear(c: tuple, factores: list[float]) -> list[tuple]:
    return [
        (max(0, min(255, int(round(c[0] * f)))),
         max(0, min(255, int(round(c[1] * f)))),
         max(0, min(255, int(round(c[2] * f)))))
        for f in factores
    ]


def _col_igual(a, b) -> bool:
    ra = _rgb_tuple(a)
    rb = _rgb_tuple(b)
    return abs(ra[0] - rb[0]) <= 2 and abs(ra[1] - rb[1]) <= 2 and abs(ra[2] - rb[2]) <= 2


def paleta_de(ch) -> dict:
    idx = int(ch.get('idx', 0) if isinstance(ch, dict) else getattr(ch, 'idx', 0))
    sh = ch.get('shirt', (198, 0, 0)) if isinstance(ch, dict) else ch.shirt
    ha = ch.get('hair', (148, 107, 41)) if isinstance(ch, dict) else ch.hair
    sk = ch.get('skin', (239, 173, 99)) if isinstance(ch, dict) else ch.skin
    sr = ch.get('shorts', None) if isinstance(ch, dict) else getattr(ch, 'shorts', None)
    if 0 <= idx < 20 and idx in PALETAS_ROM:
        pr = PALETAS_ROM[idx]
        if (_col_igual(sh, pr['shirt'][0]) and _col_igual(ha, pr['hair'][0])
                and _col_igual(sk, pr['skin'][0])
                and (not sr or _col_igual(sr, pr['shorts'][0]))):
            return pr
    sh_t = _rgb_tuple(sh, (198, 0, 0))
    ha_t = _rgb_tuple(ha, (148, 107, 41))
    sk_t = _rgb_tuple(sk, (239, 173, 99))
    sr_t = _rgb_tuple(sr if sr else PALETAS_ROM.get(idx % 20, PALETAS_ROM[0])['shorts'][0], (255, 255, 255))
    return {
        'shirt': _sombrear(sh_t, [1.0, 0.80, 0.58]),
        'hair': _sombrear(ha_t, [1.0, 0.72, 0.48]),
        'skin': _sombrear(sk_t, [1.0, 0.84, 0.68, 0.50]),
        'shorts': _sombrear(sr_t, [1.0, 0.84, 0.65, 0.45]),
    }


def _ch_attr(ch, name: str, default):
    return ch.get(name, default) if isinstance(ch, dict) else getattr(ch, name, default)


def paleta_clave(ch) -> str:
    pal = paleta_de(ch)
    idx = int(_ch_attr(ch, 'idx', 0))
    partes = [f"{pal[k][0][0]:02x}{pal[k][0][1]:02x}{pal[k][0][2]:02x}" for k in ('shirt', 'hair', 'skin', 'shorts')]
    acc = _rgb_tuple(_ch_attr(ch, 'acc_color', ()) or _ch_attr(ch, 'shirt', (222, 41, 33)), (222, 41, 33))
    return (
        f"{idx}_{'_'.join(partes)}_{acc[0]:02x}{acc[1]:02x}{acc[2]:02x}"
        f"_h{max(0, min(HEAD_MAX, int(_ch_attr(ch, 'head', 0))))}"
        f"_g{max(0, min(1, int(_ch_attr(ch, 'glasses', 0))))}"
        f"_b{max(0, min(1, int(_ch_attr(ch, 'headband', 0))))}"
        f"_w{max(0, min(1, int(_ch_attr(ch, 'wristband', 0))))}"
        f"_s{max(0, min(1, int(_ch_attr(ch, 'socks', 1))))}"
    )


def es_apariencia_rom_base(ch) -> bool:
    idx = int(_ch_attr(ch, 'idx', 0))
    if not (0 <= idx < 20):
        return False
    rom = _get_rom_char(idx)
    if int(_ch_attr(ch, 'head', rom.head)) != int(rom.head):
        return False
    if (int(_ch_attr(ch, 'glasses', 0)) != 0 or int(_ch_attr(ch, 'headband', 0)) != 0
            or int(_ch_attr(ch, 'wristband', 0)) != 0 or int(_ch_attr(ch, 'socks', 1)) != 1):
        return False
    if idx in _CustomStore.overrides:
        return False
    pr = PALETAS_ROM.get(idx, PALETAS_ROM[0])
    sh = _ch_attr(ch, 'shirt', pr['shirt'][0])
    ha = _ch_attr(ch, 'hair', pr['hair'][0])
    sk = _ch_attr(ch, 'skin', pr['skin'][0])
    sr = _ch_attr(ch, 'shorts', None)
    return (_col_igual(sh, pr['shirt'][0]) and _col_igual(ha, pr['hair'][0])
            and _col_igual(sk, pr['skin'][0]) and (not sr or _col_igual(sr, pr['shorts'][0])))


_HAIR_TAG_SET = {
    (66, 123, 189), (24, 90, 140), (24, 57, 115), (41, 41, 99),
    (189, 173, 0), (173, 132, 57), (165, 99, 24), (132, 99, 24),
    (123, 57, 0), (90, 66, 0), (90, 49, 0), (16, 16, 66),
    (165, 132, 107), (107, 66, 0),
}
_SKIN_TAG_SET = {(239, 173, 99), (206, 140, 66), (181, 115, 41), (148, 90, 24)}
_SHIRT_TAG_SET = {(198, 0, 0), (165, 0, 0), (132, 0, 0), (0, 66, 181), (0, 33, 115), (0, 0, 49)}
_BAND_TAG_SET = {(206, 41, 16), (165, 41, 16)}
_SHORTS_TAG_SET = {
    (255, 255, 255), (231, 231, 231), (214, 214, 214), (165, 165, 165), (115, 115, 115),
    (181, 90, 255), (140, 57, 206), (90, 24, 148), (49, 0, 99),
}
_WHITE_SOCK_SET = {(255, 255, 255), (231, 231, 231), (214, 214, 214), (165, 165, 165)}


def _cargar_poses_anim() -> list[tuple[int, int, int, int, str]]:
    if _CustomStore.poses_cache is not None:
        return _CustomStore.poses_cache
    out = []
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    cands = [
        os.path.join(raiz, 'assets', 'anim', 'anim_acciones.json'),
        os.path.join(os.path.dirname(raiz), 'smash-tennis-godot', 'assets', 'anim', 'anim_acciones.json'),
    ]
    for ruta in cands:
        if os.path.exists(ruta):
            try:
                with open(ruta, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                for p in (data.get('poses') or {}).values():
                    if isinstance(p, dict) and 'rect' in p and len(p['rect']) >= 4:
                        rc = p['rect']
                        out.append((int(rc[0]), int(rc[1]), int(rc[2]), int(rc[3]), str(p.get('lado', 'lejos'))))
                break
            except Exception:
                pass
    _CustomStore.poses_cache = out
    return out


def _aplicar_rasgos_region_buf(src_arr, out_arr, rx: int, ry: int, rw: int, rh: int,
                               lado: str, ch, pal: dict):
    img_h, img_w = src_arr.shape[:2]
    if rw <= 0 or rh <= 0 or rx < 0 or ry < 0 or rx + rw > img_w or ry + rh > img_h:
        return
    tag = [[0] * rw for _ in range(rh)]
    shirt_ys = []
    shirt_xs = []
    for py in range(rh):
        gy = ry + py
        for px in range(rw):
            gx = rx + px
            a = int(src_arr[gy, gx, 3])
            if a == 0:
                continue
            rgb = (int(src_arr[gy, gx, 0]), int(src_arr[gy, gx, 1]), int(src_arr[gy, gx, 2]))
            if rgb in _HAIR_TAG_SET:
                tg = 1
            elif rgb in _SKIN_TAG_SET:
                tg = 2
            elif rgb in _SHIRT_TAG_SET:
                tg = 3
                shirt_ys.append(py)
                shirt_xs.append(px)
            elif rgb in _BAND_TAG_SET:
                tg = 4
            elif rgb in _SHORTS_TAG_SET:
                tg = 5
            elif rgb == (0, 0, 0):
                tg = 6
            else:
                tg = 7
            tag[py][px] = tg

    shirt_ymin = min(shirt_ys) if shirt_ys else (rh // 2)
    cx_ref = sorted(shirt_xs)[len(shirt_xs) // 2] if shirt_xs else (rw // 2)

    head_pts = []
    for py in range(min(rh, shirt_ymin + 3)):
        for px in range(rw):
            if tag[py][px] in (1, 4):
                head_pts.append((py, px))
    if head_pts:
        filt = [(py, px) for (py, px) in head_pts if abs(px - cx_ref) <= 8]
        use = filt if filt else head_pts
        hy0 = min(p[0] for p in use)
        hy1 = max(p[0] for p in use)
        hx0 = min(p[1] for p in use)
        hx1 = max(p[1] for p in use)
    else:
        hy0, hy1, hx0, hx1 = 0, min(10, rh - 1), max(0, rw // 2 - 5), min(rw - 1, rw // 2 + 5)
    hcx = (hx0 + hx1) // 2

    h0, h1, h2 = pal['hair'][0], pal['hair'][1], pal['hair'][2]
    k0, k1, k2 = pal['skin'][0], pal['skin'][1], pal['skin'][2]
    acc_t = _rgb_tuple(_ch_attr(ch, 'acc_color', ()) or pal['shirt'][0], (222, 41, 33))
    a0, a1 = _sombrear(acc_t, [1.0, 0.72])

    hs = max(0, min(HEAD_MAX, int(_ch_attr(ch, 'head', 0))))
    use_glasses = max(0, min(1, int(_ch_attr(ch, 'glasses', 0)))) == 1
    use_headband = max(0, min(1, int(_ch_attr(ch, 'headband', 0)))) == 1
    use_wristband = max(0, min(1, int(_ch_attr(ch, 'wristband', 0)))) == 1
    use_socks = max(0, min(1, int(_ch_attr(ch, 'socks', 1)))) == 1

    def set_px(px_x: int, px_y: int, col):
        if 0 <= px_x < rw and 0 <= px_y < rh:
            out_arr[ry + px_y, rx + px_x, 0] = col[0]
            out_arr[ry + px_y, rx + px_x, 1] = col[1]
            out_arr[ry + px_y, rx + px_x, 2] = col[2]
            out_arr[ry + px_y, rx + px_x, 3] = 255

    if hs == 4:
        for py in range(max(0, hy0), min(rh, hy1 + 1)):
            for px in range(max(0, hx0), min(rw, hx1 + 1)):
                if tag[py][px] in (1, 4):
                    if py == hy0 and abs(px - hcx) >= 3:
                        out_arr[ry + py, rx + px, 3] = 0
                    elif py <= hy0 + 2:
                        set_px(px, py, k0)
                    elif py <= hy0 + 5:
                        set_px(px, py, k1)
                    else:
                        set_px(px, py, k2)
    elif hs == 1:
        for dy, dxx, col in [(0, 0, a0), (-1, 1, h1), (0, 1, h0), (1, 1, h0), (1, 2, h1), (2, 2, h2), (3, 2, h2)]:
            r_y = max(0, min(rh - 1, hy0 + 3 + dy))
            max_hx = -1
            for px in range(hx0, hx1 + 1):
                if tag[r_y][px] in (1, 4):
                    max_hx = px
            r_x = (max_hx + dxx) if max_hx >= 0 else (hx1 + dxx)
            set_px(min(rw - 1, r_x), r_y, col)
    elif hs == 2:
        drop_y0 = max(hy0 + 5, shirt_ymin - 1)
        for dy in range(5):
            py = drop_y0 + dy
            if py >= rh:
                break
            pad = 1 if dy >= 3 else 0
            m_col = h1 if dy < 3 else h2
            if lado == "cerca":
                for px in range(max(0, hx0 + pad), min(rw, hx1 + 1 - pad)):
                    if tag[py][px] in (0, 1, 3):
                        set_px(px, py, m_col)
            else:
                for px in (max(0, hx0), min(rw - 1, hx1)):
                    if tag[py][px] in (0, 3):
                        set_px(px, py, m_col)
    elif hs == 3:
        cap_y1 = min(rh - 1, hy0 + 4)
        for py in range(hy0, cap_y1 + 1):
            for px in range(max(0, hx0), min(rw, hx1 + 1)):
                if int(out_arr[ry + py, rx + px, 3]) > 0 and tag[py][px] in (1, 2, 4):
                    set_px(px, py, a0 if py <= hy0 + 2 else a1)
        ex = hx1
        for px in range(hx1, hx0 - 1, -1):
            if tag[cap_y1][px] in (1, 2, 4):
                ex = px
                break
        for bx in range(max(0, ex - 3), min(rw, ex + 3)):
            set_px(bx, cap_y1, a1)
    elif hs == 5:
        for py in range(max(0, hy0 - 1), min(rh, hy0 + 7)):
            for px in range(max(0, hcx - 6), min(rw, hcx + 7)):
                dx_n = abs(px - hcx) / 6.2
                dy_n = abs(py - (hy0 + 2)) / 4.2
                if dx_n * dx_n + dy_n * dy_n <= 1.0 and (int(out_arr[ry + py, rx + px, 3]) == 0 or tag[py][px] == 1):
                    set_px(px, py, h0 if dy_n < 0.55 else (h1 if dx_n < 0.8 else h2))
    elif hs == 6:
        for py in range(hy0, min(rh, hy1 + 1)):
            for px in range(hx0, hx1 + 1):
                if abs(px - hcx) <= 1 and py <= hy0 + 6:
                    if tag[py][px] in (0, 1, 2, 4):
                        set_px(px, py, h0 if py <= hy0 + 2 else h1)
                elif tag[py][px] == 1 and abs(px - hcx) >= 2:
                    set_px(px, py, k1 if py >= hy0 + 3 else k2)

    band_pts = [(py, px) for py in range(rh) for px in range(rw) if tag[py][px] == 4]
    band_top = band_pts[0][0] if band_pts else -1
    band_next_has = any(by == band_top + 1 for by, _ in band_pts) if band_top >= 0 else False

    for by, bx in band_pts:
        r0 = int(src_arr[ry + by, rx + bx, 0])
        is_eye_row = (lado == "lejos" and band_top >= 0 and by > band_top)
        if is_eye_row:
            if use_glasses:
                set_px(bx, by, (18, 20, 32) if r0 == 165 else (70, 195, 240))
            else:
                set_px(bx, by, (28, 22, 20) if r0 == 206 else k2)
        else:
            if use_headband:
                set_px(bx, by, a0 if r0 == 206 else a1)
            elif hs == 4:
                set_px(bx, by, k1)
            elif hs != 3 or by > hy0 + 4:
                set_px(bx, by, h1)

    if lado == "lejos" and use_glasses:
        ey = (band_top + 1) if (band_top >= 0 and band_next_has) else min(shirt_ymin - 2, hy0 + 7)
        if 0 <= ey < rh:
            for gx in range(max(0, hcx - 3), min(rw, hcx + 4)):
                if gx == hcx:
                    set_px(gx, ey, (24, 24, 34))
                elif abs(gx - hcx) == 2:
                    set_px(gx, ey, (70, 195, 240))
                else:
                    set_px(gx, ey, (18, 20, 32))
    elif lado == "cerca" and use_glasses:
        ey_c = min(rh - 1, hy0 + 4)
        for gx in (max(0, hx0 - 1), min(rw - 1, hx1 + 1)):
            if int(out_arr[ry + ey_c, rx + gx, 3]) == 0:
                set_px(gx, ey_c, (24, 24, 34))

    if lado == "cerca" and use_headband:
        hby = min(rh - 1, hy0 + 5)
        for px in range(max(0, hx0), min(rw, hx1 + 1)):
            if int(out_arr[ry + hby, rx + px, 3]) > 0 and tag[hby][px] in (1, 2):
                set_px(px, hby, a0 if (px % 2 == 0) else a1)

    if use_wristband:
        arm_y0 = min(rh - 4, shirt_ymin + 3)
        arm_y1 = min(rh - 4, shirt_ymin + 9)
        for side_dir in (-1, 1):
            y_target = -1
            xs_target = []
            for py in range(arm_y0, arm_y1):
                for px in range(rw):
                    side_ok = (px <= cx_ref - 3) if side_dir < 0 else (px >= cx_ref + 3)
                    if side_ok and tag[py][px] == 2:
                        if y_target < 0:
                            y_target = py
                        if py == y_target and len(xs_target) < 2:
                            xs_target.append(px)
            if y_target >= 0:
                for wx in xs_target:
                    set_px(wx, y_target, a0)

    shoe_y_min = max(0, rh - 5)
    for px in range(rw):
        sy_top = -1
        for py in range(shoe_y_min, rh):
            rgb_s = (int(src_arr[ry + py, rx + px, 0]), int(src_arr[ry + py, rx + px, 1]), int(src_arr[ry + py, rx + px, 2]))
            if tag[py][px] == 6 or (py >= rh - 3 and rgb_s == (115, 115, 115)):
                sy_top = py
                break
        if sy_top < 0:
            continue
        for dy in (1, 2, 3):
            ay = sy_top - dy
            if ay < 0:
                break
            tg_a = tag[ay][px]
            if tg_a in (2, 5):
                if use_socks:
                    if dy <= 2:
                        set_px(px, ay, (242, 242, 242))
                    elif tg_a == 2:
                        set_px(px, ay, a0)
                elif dy <= 2:
                    rgb_a = (int(src_arr[ry + ay, rx + px, 0]), int(src_arr[ry + ay, rx + px, 1]), int(src_arr[ry + ay, rx + px, 2]))
                    if tg_a == 2 or rgb_a in _WHITE_SOCK_SET:
                        set_px(px, ay, k1 if dy == 1 else k0)


def aplicar_rasgos_superficie(src_surf, ch, lado: str | None = None, forzar_rasgos: bool = False):
    import pygame
    import numpy as np
    pal = paleta_de(ch)
    s0, s1, s2 = pal['shirt'][0], pal['shirt'][1], pal['shirt'][2]
    h0, h1, h2 = pal['hair'][0], pal['hair'][1], pal['hair'][2]
    k0, k1, k2, k3 = pal['skin'][0], pal['skin'][1], pal['skin'][2], pal['skin'][3]
    sh0, sh1, sh2, sh3 = pal['shorts'][0], pal['shorts'][1], pal['shorts'][2], pal['shorts'][3]
    mapa = {
        (198, 0, 0): s0, (165, 0, 0): s1, (132, 0, 0): s2,
        (206, 41, 16): s0, (165, 41, 16): s1,
        (0, 66, 181): s0, (0, 33, 115): s1, (0, 0, 49): s2,
        (66, 123, 189): h0, (24, 90, 140): h1, (24, 57, 115): h2, (16, 16, 66): h2,
        (189, 173, 0): h0, (165, 132, 107): h1, (107, 66, 0): h2,
        (173, 132, 57): h0, (165, 99, 24): h1, (132, 99, 24): h1,
        (123, 57, 0): h2, (90, 66, 0): h2, (90, 49, 0): h2,
        (239, 173, 99): k0, (206, 140, 66): k1, (181, 115, 41): k2, (148, 90, 24): k3,
        (41, 41, 99): sh1,
        (181, 90, 255): sh0, (140, 57, 206): sh1, (90, 24, 148): sh2, (49, 0, 99): sh3,
    }
    if sh0 != (255, 255, 255):
        mapa[(255, 255, 255)] = sh0
        mapa[(231, 231, 231)] = sh0
        mapa[(214, 214, 214)] = sh1
        mapa[(165, 165, 165)] = sh2
        mapa[(115, 115, 115)] = sh3

    w, h = src_surf.get_size()
    raw_bytes = pygame.image.tobytes(src_surf, "RGBA")
    src_arr = np.frombuffer(raw_bytes, dtype=np.uint8).reshape((h, w, 4)).copy()
    out_arr = src_arr.copy()
    alpha_mask = out_arr[:, :, 3] > 0
    rgb_view = out_arr[:, :, :3]
    for src_c, dst_c in mapa.items():
        if src_c == dst_c:
            continue
        m = alpha_mask & (rgb_view[:, :, 0] == src_c[0]) & (rgb_view[:, :, 1] == src_c[1]) & (rgb_view[:, :, 2] == src_c[2])
        if np.any(m):
            out_arr[m, 0] = dst_c[0]
            out_arr[m, 1] = dst_c[1]
            out_arr[m, 2] = dst_c[2]

    if forzar_rasgos or not es_apariencia_rom_base(ch):
        if lado is not None:
            _aplicar_rasgos_region_buf(src_arr, out_arr, 0, 0, w, h, lado, ch, pal)
        else:
            for rx, ry, rw, rh, l_p in _cargar_poses_anim():
                _aplicar_rasgos_region_buf(src_arr, out_arr, rx, ry, rw, rh, l_p, ch, pal)

    surf = pygame.image.frombuffer(out_arr.tobytes(), (w, h), "RGBA")
    return surf.convert_alpha() if pygame.display.get_surface() is not None else surf


def get(idx: int) -> Character:
    act = lista_activa()
    for c in act:
        if c.idx == idx:
            return c
    return act[idx % len(act)]