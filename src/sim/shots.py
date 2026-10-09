"""
shots.py - LA TABLA DE GOLPES, CON LA FISICA DEL PROTOTIPO.

QUE SE CAMBIO Y POR QUE
=======================
La tabla anterior llevaba `launch_deg`, una elevacion en grados: 3.5 a 7 para
los golpes de fondo y negativos para smash y saque. Medido: con g=9.81 y 4
grados, la pelota sale a 26 m/s y sube 0.17 m. CASI PLANA. Eso no se parece
nada al prototipo, cuya pelota sube 3.66 m.

El prototipo NO usa un angulo: usa una velocidad vertical ABSOLUTA,
constante para todos los golpes del mismo tipo (diag_prototipo.py):

    primer golpe (sin rebote)   vz = 3.5 px/frame
    golpes de fondo             vz = 5.5 px/frame

Y su gravedad es de 0.25 px/frame^2. Mapeando la profundidad de su pista
(540 px = 23.77 m, o sea 22.72 px/m) salen las cifras de m/s, que son las que
van aqui.

LA GRAVEDAD: POR QUE 31.7 Y NO 9.81
===================================
La gravedad del prototipo, mapeada, da 39.6 m/s^2: cuatro veces la terrestre.
Pero a 39.6 la pelota solo alcanza v^2/g = 676/39.6 = 17 m, y el prototipo
golpea a 29-40 m/s, no a 26.

Lo que se traslada no es la gravedad en absoluto sino su PAPEL, que es la
razon sin dimension g*L/v^2. El prototipo tiene 1.116 a su velocidad tipica.
Con la velocidad que se ha MEDIDO en el original (26.1 m/s, con la camara
corregida) y la longitud real de la pista:

    g = 1.116 * v^2 / L = 1.116 * 26.1^2 / 23.77 = 32.0 m/s^2

Eso es lo que se pone. Es 3.26 veces la gravedad terrestre, y es lo que hace
que a 26 m/s y 29 grados la pelota recorra 18 m y llegue a la pista: sin
ello, cualquier elevacion que sirva para pasar la red se va de largo.

COMPROBACION
============
diag_tabla.py simula los 24 golpes en los tres extremos del rango de fuerza y
comprueba que pasan la red y caen dentro. diag_vel.py mide la distribucion de
velocidad y la compara con la del original.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..sim.court import NET_HEIGHT

# Los 4 estados de swing que el dispatcher puede pedir
SWING_NORMAL = 0
SWING_SMASH = 1
SWING_SERVE = 2
SWING_KYOUT = 3

# --- la gravedad del juego, del prototipo -----------------------------------
# g*L/v^2 = 1.116 (medido en el prototipo) con L=23.77 y v=26.1 m/s medidos en
# el original con la camara corregida.
G_RATIO_PROTO = 1.116
G_JUEGO = G_RATIO_PROTO * 26.1 ** 2 / 23.77      # ~32.0 m/s^2


@dataclass(frozen=True)
class Shot:
    idx: int              # indice en la tabla del ROM (0..23)
    family: str           # SENSYU, KYOUTUU, VOLLEY(L), L-VOLLEY, H-VOLLEY,
                          # SMASH, SERVICE
    variant: str          # FORE-A, FORE-B, BACK-A, BACK-B, A, B
    forehand: bool
    speed: float          # m/s horizontal, velocidad real en pista
    vz: float             # m/s VERTICAL de salida, no angulo (ver cabecera)
    spin: float           # rad/s inicial (topspin+)
    sweet: float          # 0..1, cuanto esta sobre el centro (1=centro)

    @property
    def launch_deg(self) -> float:
        """Elevacion equivalente, por si somewhere se necesita en grados."""
        vh = max(1.0, self.speed)
        return math.degrees(math.atan2(self.vz, vh))


# LA FISICA DEL PROTOTIPO, PASADA A m/s
# =====================================
# El prototipo fija vz en px/frame. Con 22.72 px/m y 60 fps:
#     vz = px_por_frame * 60 / 22.72
#   primer golpe  3.5 px/frame ->  9.2 m/s
#   fondo         5.5 px/frame -> 14.5 m/s
#
# Las velocidades HORIZONTALES si se miden del original: mediana 26.1 m/s con
# la camara corregida, p25 21.5 y p75 28.6. Por eso las familias de fondo van
# de 21 a 29 y no todas iguales.
FAMILIAS = {
    # velocidad horizontal (m/s) y spin. La vz NO esta aqui: va una a una en
    # VZ_POR_GOLPE, porque hay que resolverla por golpe (ver el comentario de
    # esa tabla).
    #
    # Las velocidades horizontales son las del ORIGINAL, medidas con la camara
    # corregida (romtools/pelota9.py): mediana en planta 26.1 m/s. Estaban un
    # 11% bajas porque el rebote frenaba la horizontal y porque la tabla se
    # afinó cuando la gravedad era la de la Tierra.
    'sensyu':  dict(speed=30.0, spin=20.0),
    'kyoutuu': dict(speed=29.5, spin=32.0),
    'volley':  dict(speed=26.5, spin=26.0),
    'lvolley': dict(speed=23.0, spin=16.0),
    'hvolley': dict(speed=28.5, spin=40.0),
}

# Punto de contacto de cada familia: (distancia a la red, altura).
ORIGEN = {
    'serve':   (12.20, 2.85),
    'smash':   (3.00, 2.30),
    'normal':  (8.50, 1.05),
}


def origen_de(family: str) -> tuple[float, float]:
    return ORIGEN.get(family, ORIGEN['normal'])


# --- smash y saque ----------------------------------------------------------
#
# SMASH: contactado a 2.30 m, a 3.0 m de la red, y tiene que caer dentro de
# pista, o sea a 8.885 m del contacto como mucho. Con la vz del prototipo el
# smash se va de largo, asi que va hacia ABAJO. El valor es el maximo hacia
# abajo que aun deja pasar la red (1.22 m a 3.0 m de distancia) con margen;
# el ajuste fino lo hace el bucle de elevacion de match.py.
#
# SAQUE: el prototipo lanza el saque hacia ARRIBA con vz = 3.5 px/frame
# (9.2 m/s) y salestraight, y cae en 16.9 m, que con el servidor detras de la
# linea de fondo es justo dentro del cuadro de saque. Ese vz se conserva.
VEL_SAQUE = 33.0
VEL_SAQUE_B = 28.5
VZ_SAQUE = 9.2
VEL_SMASH = 37.0
VEL_SMASH_B = 31.5
# El smash va hacia ABAJO, pero poco: a 34 m/s desde 3.0 m de la red y 2.30 m
# de alto, con vz=-16 la pelota llegaba a la red a 0.68 m, o sea POR DEBAJO de
# la cinta de 0.914. Con -5 llega a 1.82 m y cae a 9.3 m del contacto, que son
# 6.3 m pastra la red: dentro y con profundidad de smash.
VZ_SMASH = -5.0
VZ_SMASH_B = -3.5


def _build():
    out = []
    fams = [('SENSYU', 'sensyu'), ('KYOUTUU', 'kyoutuu'),
            ('VOLLEY(L)', 'volley'), ('L-VOLLEY', 'lvolley'),
            ('H-VOLLEY', 'hvolley')]
    # los 4 sub-tipos: (etiqueta, forehand, factor de velocidad, sweet)
    subs = [
        ('FORE-A', True, 1.00, 1.00),
        ('FORE-B', False, 0.94, 0.92),
        ('BACK-A', True, 0.97, 0.96),
        ('BACK-B', False, 0.90, 0.88),
    ]
    i = 0
    for fam, key in fams:
        cfg = FAMILIAS[key]
        for j, (var, fh, sp, sw) in enumerate(subs):
            out.append(Shot(idx=i, family=fam, variant=var, forehand=fh,
                            speed=cfg['speed'] * sp,
                            vz=VZ_POR_GOLPE[i],
                            spin=cfg['spin'] * _SPIN_VAR[j],
                            sweet=sw))
            i += 1
    # SMASH A, SMASH B, SERVICE A, SERVICE B
    out.append(Shot(20, 'SMASH', 'A', True, VEL_SMASH, VZ_POR_GOLPE[20],
                    10.0, 1.00))
    out.append(Shot(21, 'SMASH', 'B', False, VEL_SMASH_B, VZ_POR_GOLPE[21],
                    6.0, 0.94))
    out.append(Shot(22, 'SERVICE', 'A', True, VEL_SAQUE, VZ_POR_GOLPE[22],
                    12.0, 1.00))
    out.append(Shot(23, 'SERVICE', 'B', False, VEL_SAQUE_B, VZ_POR_GOLPE[23],
                    4.0, 0.96))
    return tuple(out)


# La vz de CADA golpe, resuelta una a una con calibra_vz.py.
#
# Antes se multiplicaba la vz de la familia por un factor por variante
# (1.00, 0.88, 1.12, 0.88). Eso ya no vale: al bajar el drag de Cd 0.55 a 0.08
# los golpes llegan un 30% mas lejos, y ademas la vz necesaria depende de la
# velocidad, que cambia por variante. La solucion por variante no sale de un
# factor limpio (medido: 8.62, 9.81, 9.06, 11.01 para SENSYU), asi que cada
# golpe lleva la suya, ya resuelta.
#
# El objetivo de caida de cada familia (calibra_vz.py):
#   SENSYU -9.5, KYOUTUU -9.0, VOLLEY -6.5, L-VOLLEY -4.5, H-VOLLEY -10.2,
#   SMASH -7.5, SERVICE -4.2 (dentro del cuadro de saque, que esta a 6.40)
#
# ------------------------------------------------------------------
# LA ESCALA DEL ROM: 0,75
# ------------------------------------------------------------------
# Esos objetivos NO se sacaron del ROM: se sacaron del prototipo HTML de
# 400x600 de este proyecto (`diag_prototipo.py`), que es lo que dice la
# cabecera de este mismo fichero.  El ROM se puede medir, y dice otra cosa.
# Medido sobre los 2400 frames de m7probe con el MISMO filtro en los dos lados
# (en pantalla, h >= 3,5 px que es el suelo del detector de sombra, y la sombra
# DENTRO de la pista, para excluir la zona de saque donde en el original la
# tapa el propio servidor):
#
#     ORIGINAL   635 frames   mediana 21 px   max 39 px = 2,38 m
#                frames con h >= 40 px:  0
#     REPLICA    1098 frames  mediana 34 px   max 66 px = 4,02 m
#                frames con h >= 40 px:  390
#
# El original NUNCA pasa de 2,38 m en 2400 frames.  La ventana de busqueda de la
# sombra es `y_bot + 100` filas (6,1 m), asi que el techo NO es un artefacto.
#
# Barrido de k sobre `VZ_POR_GOLPE` (romtools/barrido_vz.py):
#
#       k    tabla   mediana  max  h>=40  puntos
#     0,60   58/72      22     52    104     8
#     0,70   69/72      25     52    119     7
#     0,75   72/72      25     52     95     7      <- aqui
#     0,85   72/72      31     79    365     4
#     1,00   72/72      34     66    390     6
#
# 0,75 es el valor mas bajo que conserva los 72/72 de diag_tabla (los 24 golpes
# pasando la red y cayendo en pista con los tres extremos de fuerza); mas abajo
# la tabla se rompe.  O sea que el valor esta en el borde de lo que la tabla
# aguanta, no es una eleccion comoda.
#
# Lo que SIGUE sin cuadrar: los 95 frames que aun quedan a h >= 40 px son TODOS
# el saque, que se contacta a 2,85 m (`ORIGEN['serve']` y el lanzamiento de
# match.py).  Eso se puede bajar a ~2,0 m, pero obliga a recalibrar
# VZ_SAQUE/VZ_SAQUE_B a la vez porque desde mas bajo la pelota ya no pasa la
# red con el angulo crudo de la tabla.  Pendiente y documentado, no tocado.
ESCALA_VZ_ROM = 0.75
VZ_POR_GOLPE = tuple(v * ESCALA_VZ_ROM for v in (
    8.62, 9.81, 9.06, 11.01,      # SENSYU
    8.12, 9.63, 8.73, 10.62,      # KYOUTUU
    7.94, 9.16, 8.28, 10.41,      # VOLLEY(L)
    8.44, 9.96, 9.03, 11.83,      # L-VOLLEY
    9.01, 10.66, 9.67, 12.19,     # H-VOLLEY
    -3.64, -1.56,                 # SMASH A, B
    2.13, 4.49,                   # SERVICE A, B
))

_SPIN_VAR = (1.00, 0.86, 1.12, 0.80)


SHOTS = _build()
assert len(SHOTS) == 24


def shot(idx: int) -> Shot:
    return SHOTS[idx % 24]


# ----------------------------------------------------------------------
# Seleccion del golpe: imita el dispatcher $018D26
# ----------------------------------------------------------------------
def elegir_indice(altura_rel: float, tras_red: bool, diestro: bool,
                  boton: str, en_saque: bool, cerca_red: bool) -> int:
    """Devuelve el indice 0..23 de la tabla del ROM.

    altura_rel   altura de la pelota relativa a la del jugador (m)
    tras_red     el jugador esta en el lado contrario a donde va la pelota
    diestro      True si el golpe es de diestro
    boton        'A' | 'B' | 'X' | 'Y'
    en_saque     estamos en la secuencia de saque
    cerca_red    el jugador esta cerca de la red
    """
    if en_saque:
        if boton in ('A', 'Y'):
            return 22 if not cerca_red else 20
        return 23 if not cerca_red else 21

    if cerca_red and altura_rel > 0.45:
        return 20 if diestro else 21

    if cerca_red:
        return 4 + (0 if diestro else 1)

    if boton == 'X':
        return 16 + (0 if diestro else 1)

    if boton == 'B':
        return 12 + (2 if diestro else 3)

    if altura_rel < -0.30:
        return 16 + (2 if diestro else 3)
    if altura_rel < 0.75:
        return 8 + (2 if diestro else 3) if tras_red else 8 + (0 if diestro else 1)
    return 0 + (2 if diestro else 3) if tras_red else 0 + (0 if diestro else 1)


# ----------------------------------------------------------------------
# Direccion: la cruceta en el instante del contacto (manual: "abajo y
# derecha = esquina 9"). 0 = hacia delante, 1..8 alrededor.
# ----------------------------------------------------------------------
DIRECCIONES = {
    'arriba':    0.0,
    'arriba_der': 0.55,
    'der':      1.05,
    'abajo_der': 1.62,
    'abajo':    math.pi,
    'abajo_izq': 3.72,
    'izq':      5.24,
    'arriba_izq': 5.83,
}
