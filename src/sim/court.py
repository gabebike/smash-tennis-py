"""
court.py - Geometria de la pista y superficies.

Medidas reales de tenis (ITA/IPU): el manual japones de Family Tennis usa
las oficiales, y el Render usa la perspectiva que se ve en las capturas del
emulador: jugador abajo, net horizontal, pista en trapecio.

Sistema de coordenadas de simulacion (metros, origen en el centro de la red):
    x  lateral   (-ancho/2 .. +ancho/2)
    z  profundidad (-largo/2 .. +largo/2), +z hacia el jugador de abajo
    y  altura de la pelota, 0 = suelo
"""

from __future__ import annotations

import math

# --- medidas oficiales ------------------------------------------------------
SERVICE_LINE = 6.40          # m desde la red hasta la linea de servicio
BASELINE_HALF = 11.885       # m desde la red hasta la linea de fondo
SINGLES_HALF_W = 4.115       # m semiancho simples
DOUBLES_HALF_W = 5.485       # m semiancho dobles
NET_HEIGHT = 0.914           # m en el centro
NET_POST_H = 1.07
ALLEY_W = 1.372             # m de calle
COURT_LEN = BASELINE_HALF * 2
COURT_W_DBL = DOUBLES_HALF_W * 2
COURT_W_SGL = SINGLES_HALF_W * 2


# --- gravedad del juego ------------------------------------------------------
#
# NO es la de la Tierra. Viene del prototipo, que funciona bien, y lo que se
# traslada es la RAZON sin dimension g*L/v^2, que es la que define como cae la
# pelota respecto a como avanza. El prototipo tiene 1.116; con la velocidad
# medida en el original (26.1 m/s con la camara corregida, romtools/pelota9.py)
# y la longitud real de la pista:
#
#     g = 1.116 * 26.1^2 / 23.77 = 32.0 m/s^2
#
# Con g = 9.81 la pelota sale casi plana y no hay elevacion que la haga entrar
# en pista sin globos. Con 32 cae deprisa, y por eso 29 grados dan 18 m, que es
# justo lo que hace el prototipo. Ver la cabecera de shots.py.
G_TIERRA = 9.81
G_JUEGO = 32.0

# rebote vertical del prototipo
RESTITUCION_PROTO = 0.60


class Surface:
    """Parametros de una superficie. Los valores son estimados a partir de lo
    que documenta el manual europeo; se ajustaran con pruebas de juego.

    restitution  coeficiente de rebote vertical
    friction     perdida de velocidad tangencial en el rebote
    drag         rozamiento del aire (multiplica la velocidad)
    spin_gain    cuanto se conserva el spin en el rebote
    speed_mul    factor global de velocidad al golpear
    """

    def __init__(self, name, restitution, friction, drag, spin_gain,
                 speed_mul, bounce_vis, bounce_height):
        self.name = name
        self.restitution = restitution
        self.friction = friction
        self.drag = drag
        self.spin_gain = spin_gain
        self.speed_mul = speed_mul
        self.bounce_vis = bounce_vis
        self.bounce_height = bounce_height


# Manual europeo, verbatim:
#  NAMCO GRASS  : "El globo rebotara de forma baja"
#  NAMCO HARD   : "pista estandar con pocas peculiaridades"
#  NAMCO CLAY   : "La velocidad al rebotar se reduce... masPronunciado
#                 cuando la pelota se golpea suavemente"
SURFACES = {
    # friction: el prototipo NO frena la velocidad horizontal en el rebote,
    # solo refleja la vertical (vz = |vz| * 0.60). El clon multiplicaba vx y
    # vz por 0.88-0.84 y eso hacia perder un 17% de la velocidad en vuelo: se
    # salia a 26.3 m/s y veinte frames despues iba a 22.0. El original no
    # pierde nada comparable.
    #
    # Se deja una diferencia pequena entre superficies porque el manual
    # europeo dice que en tierra "la velocidad al rebotar se reduce mas", y
    # test.py lo comprueba. Antes era 0.84-0.92, ahora 0.96-1.00.
    'hard': Surface('DURA', 0.60, 1.00, 0.9965, 0.72, 1.00, (36, 8), 1.00),
    'clay': Surface('TIERRA', 0.56, 0.96, 0.9972, 0.80, 0.90, (30, 6), 0.86),
    'grass': Surface('CESped', 0.54, 0.98, 0.9975, 0.78, 0.94, (34, 5), 0.90),
}

# Las 9 pistas del original. Solo 3 son "reales" (namco); las otras 6 son
# escenarios con gag (gato del santuario, alpinista de la montaña...).
COURTS = [
    dict(key='hard',  surface='hard',  backdrop='dura',   gimmick=None),
    dict(key='clay',  surface='clay',  backdrop='tierra', gimmick=None),
    dict(key='grass', surface='grass', backdrop='cesped', gimmick=None),
    dict(key='night', surface='hard',  backdrop='noche',  gimmick=None),
    dict(key='mountain', surface='hard', backdrop='montana', gimmick='alpinista'),
    dict(key='beach', surface='grass', backdrop='playa',  gimmick='oleaje'),
    dict(key='temple', surface='clay',  backdrop='templo', gimmick='gato'),
    dict(key='resort', surface='grass', backdrop='resort', gimmick='niebla'),
    dict(key='stadium', surface='clay', backdrop='estadio', gimmick=None),
]


def half_width(doubles: bool) -> float:
    return DOUBLES_HALF_W if doubles else SINGLES_HALF_W


def in_bounds(x: float, z: float, doubles: bool) -> bool:
    hw = half_width(doubles)
    return abs(x) <= hw and abs(z) <= BASELINE_HALF


def in_service_box(x: float, z: float, doubles: bool, near_side: bool) -> bool:
    """Zona de saque: lado de la red, entre la linea de servicio y la red."""
    hw = half_width(doubles)
    lado = z if near_side else -z
    return abs(x) <= hw and 0.0 <= lado <= SERVICE_LINE


def service_center(near_side: bool, doubles: bool) -> tuple[float, float]:
    """Posicion de saque del servidor: DETRAS de la linea de fondo.

    Antes estaba en la linea de servicio (SERVICE_LINE*0.92 = 5.89 m), que es
    donde CAE la pelota, no donde golpea el servidor. El tenis manda sacar
    detras de la linea de fondo, y ademas lo exige la fisica: con el saque
    medido en el original (~40 m/s) el alcance es 18.8 m, y desde 5.89 m eso
    cae 13 m mas alla de la linea de fondo, siempre fuera. Desde detras de la
    linea de fondo cae dentro del cuadro de saque, que esta a 6.40 m de la
    red.
    """
    hw = half_width(doubles)
    lado = 1.0 if near_side else -1.0
    return (hw * 0.32, lado * (BASELINE_HALF + 0.35))


def net_top_at(x: float) -> float:
    """Altura de la red en funcion de x: cae ligeramente hacia los postes."""
    hw = DOUBLES_HALF_W
    if abs(x) >= hw:
        return NET_POST_H
    t = (abs(x) / hw) ** 2
    return NET_HEIGHT + (NET_POST_H - NET_HEIGHT) * t


def depth_to_screen(z: float, near_offset: float = 5.2) -> float:
    """Proyeccion simple para el render: perspectiva falsa en el eje z."""
    d = z + near_offset
    if d <= 0.5:
        d = 0.5
    return d