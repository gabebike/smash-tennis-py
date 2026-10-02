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

from dataclasses import dataclass


@dataclass(frozen=True)
class Character:
    idx: int
    name: str
    sex: int              # 0 = mujer (rojo), 1 = hombre (blanco)
    arm: int              # 0 = zurdo, 1 = diestro
    head: int             # 0..4  estilo de pelo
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


def _c(i, name, sex, arm, head, fb, lg, sp, po, co, sn, se, ai,
       skin, shirt, hair):
    return Character(i, name, sex, arm, head, fb, lg, sp, po, co, sn, se, ai,
                     skin, shirt, hair)


C = (
    # --- 8 mujeres (mostradas en ROJO) -----------------------------------
    _c(0,  'AMY',   0, 1, 1, 1, 1, 0.86, 0.80, 0.92, 0.86, 0.78, 0.86,
       (250, 214, 176), (222, 62, 62), (140, 78, 30)),
    _c(1,  'KIM',   0, 1, 0, 1, 1, 0.78, 0.84, 0.84, 0.80, 0.90, 0.80,
       (248, 208, 168), (48, 112, 224), (40, 36, 34)),
    _c(2,  'LISA',  0, 1, 2, 0, 0, 0.90, 0.86, 0.88, 0.84, 0.82, 0.84,
       (250, 216, 180), (38, 176, 106), (176, 132, 48)),
    _c(3,  'ERIN',  0, 1, 3, 1, 1, 0.82, 0.88, 0.80, 0.82, 0.76, 0.84,
       (246, 206, 164), (224, 168, 48), (60, 44, 36)),
    _c(4,  'DONNA', 0, 1, 1, 1, 0, 0.84, 0.78, 0.88, 0.80, 0.80, 0.88,
       (252, 220, 186), (140, 80, 208), (110, 70, 40)),
    _c(5,  'DEBBIE',0, 0, 4, 0, 0, 0.80, 0.74, 0.96, 0.86, 0.72, 0.82,
       (248, 212, 172), (230, 230, 236), (200, 190, 160)),
    _c(6,  'COLETTE',0,1, 0, 1, 1, 0.76, 0.76, 0.86, 0.78, 0.78, 0.86,
       (250, 218, 182), (34, 199, 199), (90, 56, 36)),
    _c(7,  'NANCY', 0, 1, 3, 1, 0, 0.88, 0.90, 0.78, 0.84, 0.94, 0.78,
       (246, 204, 162), (224, 100, 44), (36, 30, 30)),
    # --- 12 hombres (mostrados en BLANCO) --------------------------------
    _c(8,  'MATT',  1, 1, 0, 1, 1, 0.88, 0.86, 0.86, 0.88, 0.88, 0.90,
       (246, 212, 172), (222, 62, 62), (120, 84, 44)),
    _c(9,  'BRIAN', 1, 1, 1, 0, 0, 0.86, 0.78, 0.94, 0.86, 0.82, 0.88,
       (250, 218, 180), (48, 112, 224), (60, 44, 32)),
    _c(10, 'PHIL',  1, 1, 2, 1, 1, 0.84, 0.88, 0.84, 0.86, 0.94, 0.86,
       (248, 214, 176), (38, 176, 106), (96, 64, 36)),
    _c(11, 'JOHN',  1, 1, 0, 0, 1, 0.80, 0.98, 0.72, 0.90, 0.82, 0.80,
       (244, 206, 164), (224, 168, 48), (46, 34, 26)),
    _c(12, 'MEYER', 1, 1, 3, 1, 1, 0.88, 0.84, 0.82, 0.82, 0.86, 0.86,
       (250, 216, 180), (140, 80, 208), (152, 116, 60)),
    _c(13, 'RICH',  1, 1, 4, 0, 0, 0.82, 0.76, 0.94, 0.82, 0.80, 0.94,
       (248, 212, 172), (230, 230, 236), (40, 34, 32)),
    _c(14, 'HIRO',  1, 0, 0, 1, 1, 0.90, 0.82, 0.90, 0.94, 0.84, 0.94,
       (250, 220, 188), (34, 199, 199), (28, 26, 28)),
    _c(15, 'STEVE', 1, 1, 1, 1, 0, 0.84, 0.88, 0.86, 0.84, 0.90, 0.84,
       (246, 210, 170), (224, 100, 44), (110, 76, 40)),
    _c(16, 'ROB',   1, 1, 3, 0, 1, 0.78, 0.88, 0.76, 0.80, 0.98, 0.76,
       (244, 204, 162), (64, 64, 72), (54, 40, 30)),
    _c(17, 'MARK',  1, 1, 2, 1, 1, 0.86, 0.86, 0.84, 0.86, 0.96, 0.88,
       (250, 216, 180), (196, 196, 64), (36, 30, 28)),
    _c(18, 'CARL',  1, 1, 4, 0, 0, 0.82, 0.82, 0.86, 0.82, 0.84, 0.82,
       (248, 214, 176), (58, 132, 190), (66, 48, 34)),
    _c(19, 'TED',   1, 0, 1, 1, 1, 0.90, 0.84, 0.88, 0.84, 0.86, 0.88,
       (250, 220, 184), (128, 84, 172), (128, 96, 52)),
)

assert len(C) == 20
assert sum(1 for c in C if c.sex == 0) == 8, "deben ser 8 mujeres"
assert sum(1 for c in C if c.sex == 1) == 12, "deben ser 12 hombres"


def get(idx: int) -> Character:
    return C[idx % 20]