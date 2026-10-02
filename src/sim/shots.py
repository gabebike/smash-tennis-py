"""
shots.py - LA TABLA DE GOLPES REAL, extraida del ROM.

Fuente verificada: bank 01 $018DB5, 24 entradas de 32 bytes (16 glifos de
2 bytes). Tabla de punteros en $018D85 con paso $20 exacto.

  0-3   SENSYU      FORE-A / FORE-B / BACK-A / BACK-B
  4-7   KYOUTUU     FORE-A / FORE-B / BACK-A / BACK-B
  8-11  VOLLEY (L)  FORE-A / FORE-B / BACK-A / BACK-B
  12-15  L-VOLLEY    FORE-A / FORE-B / BACK-A / BACK-B
  16-19  H-VOLLEY    FORE-A / FORE-B / BACK-A / BACK-B
  20     SMASH A
  21     SMASH B
  22     SERVICE A
  23     SERVICE B

CLAVE DEL DISENO (leida del dispatcher $018D26): el tipo de golpe lo decide
el ESTADO, no el boton. El dispatcher calcula el indice con mascaras sobre
flags de jugador:
    BIT #$0030  -> 2 bits = 4 grupos
    AND #$0001  -> un bit mas dentro del grupo
Los botones del manual (A fuerte, B suave, X lob, Y = A) solo initiates el
swing; QUE golpe sale depende de la altura de la pelota, la posicion
respecto a la red y el lado de la raqueta.

Cada familia tiene 4 variantes: diestro/reverso x dos sub-tipos. Por eso el
manual dice que "el mismo jugador golpea de forma distinta en diestro o
reverso" y que "las combinaciones varian segun el jugador".

=======================================================================
LOS NUMEROS: MEDIDOS, NO INVENTADOS
=======================================================================

Los coeficientes no se pudieron extraer del ROM (no aparece la rutina de
integracion y los callbacks de memoria de Mesen2 estan rotos para SNES). Pero
si se pudo medir el COMPORTAMIENTO, que es lo que hay que imitar:

1) La camara del original se calibro por las lineas de la pista
   (romtools/camara_orig.py): camara a 38.56 m de la red, horizonte en
   y=-128.4 px de una pantalla de 256x224, y escala horizontal aparte
   (25.20 px/m en la red) porque el juego comprime ese eje a proposito.

2) Con esa calibracion, la pelota se mide en m/s de verdad. El hallazgo que
   desbloquea la deteccion es que la pelota es un blob AMARILLO de ~12 px,
   no negro: los tres rastreadores anteriores buscaban negro puro y se
   quedaban pegados a las raquetas (romtools/pelota8.py, 642 ventanas con
   R2 > 0.97 sobre ventanas deslizantes de 11 frames):

       lateral |vx|    mediana   3.04 m/s   p90   4.48   max   7.25
       profundidad |vz| mediana  25.59 m/s   p90  32.72   max  68.38
       TOTAL |v|       mediana  25.77 m/s   p10  17.82   p90  32.99
       reparto: 11% lateral, 89% profundidad

   El clon antes de estos cambios: lateral mediana 1.99, TOTAL mediana 8.72.
   Iba TRES VECES mas lento.

3) Que KYOUTUU sea un drop shot fue una lectura mia equivocada: "kyoutsu"
   significa RAPIDO en japones, y el resultado lo confirma. Con el KYOUTUU
   como golpe lento salia en el 89% de los golpes (medido con diag_golpes.py)
   porque el dispatcher lo elegia para toda bola baja, y la mediana de
   velocidad se hundia a 17.6 m/s. Como grupo de golpe rapido es un golpe
   de fondo mas, que es lo que el original muestra: una distribucion
   ESTRECHA centrada en 26 m/s donde casi todo son golpes de fondo.

4) Consecuencia sobre las elevaciones: el alcance de un proyectil es
   v^2*sin(2t)/g. A 26 m/s solo cabe en una pista de 23.77 m con unos 4
   grados, y un smash a 40 m/s CONTACTADO A 2.3 M DE ALTURA hay que pegarlo
   HACIA ABAJO unos 8 grados, porque hacia arriba lo manda 18 m y fuera de
   pista. Las elevaciones no son un capricho: son la minima que hace que
   cada golpe entre, y diag_tabla.py lo comprueba simulando los 24.

5) El saque sale DETRAS de la linea de fondo (court.service_center), como
   manda el tenis. Con el servidor en la linea de servicio un saque de 40 m/s
   se va 13 m mas alla de la linea de fondo; detras de la linea el alcance
   son 18.8 m y cae dentro del cuadro de saque, que esta a 6.40 m de la red.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

# Los 4 estados de swing que el dispatcher puede pedir
SWING_NORMAL = 0
SWING_SMASH = 1
SWING_SERVE = 2
SWING_KYOUT = 3


@dataclass(frozen=True)
class Shot:
    idx: int              # indice en la tabla del ROM (0..23)
    family: str           # SENSYU, KYOUTUU, VOLLEY(L), L-VOLLEY, H-VOLLEY,
                          # SMASH, SERVICE
    variant: str          # FORE-A, FORE-B, BACK-A, BACK-B, A, B
    forehand: bool
    # parametros de salida: la velocidad es la real en pista, deducida de las
    # medidas del original (ver cabecera)
    speed: float          # m/s horizontal
    launch_deg: float     # elevacion inicial
    spin: float           # rad/s inicial (topspin+)
    sweet: float          # 0..1, cuanto esta sobre el centro (1=centro)


# Velocidad y elevacion por familia.
# Las cinco familias de fondo se situan todas entre 21 y 27 m/s, que es lo que
# produce la distribucion estrecha que se midio (p25 22, p75 30).
FAMILIAS = {
    'sensyu':  dict(speed=26.0, launch=4.0, spin=20.0),
    'kyoutuu': dict(speed=27.0, launch=3.5, spin=32.0),
    'volley':  dict(speed=24.0, launch=4.5, spin=26.0),
    'lvolley': dict(speed=21.0, launch=7.0, spin=16.0),
    'hvolley': dict(speed=26.0, launch=3.5, spin=40.0),
}

# Punto de contacto real de cada familia: (distancia a la red, altura).
# El smash se pega a la red y el saque sale detras de la linea de fondo. El
# saque se contacta a 2.85 m, que es lo que hace falta para que a 34 m/s
# pase la red (1.22 m) y aun assim caiga dentro del cuadro de saque (17.9 m
# de alcance): contactado a 2.4 m rozaba la red por debajo con un personaje
# flojo (0.83 m).
ORIGEN = {
    'serve':   (12.20, 2.85),
    'smash':   (3.00, 2.30),
    'normal':  (8.50, 1.05),
}


def origen_de(family: str) -> tuple[float, float]:
    return ORIGEN.get(family, ORIGEN['normal'])


# Los 24, en el ORDEN EXACTO de la tabla del ROM.
def _build():
    out = []
    fams = [('SENSYU', 'sensyu'), ('KYOUTUU', 'kyoutuu'),
            ('VOLLEY(L)', 'volley'), ('L-VOLLEY', 'lvolley'),
            ('H-VOLLEY', 'hvolley')]
    # los 4 sub-tipos: (etiqueta, forehand, speed, launch, spin, sweet)
    subs = [
        ('FORE-A', True, 1.00, 1.00, 1.00, 1.00),
        ('FORE-B', False, 0.94, 1.35, 0.86, 0.92),
        ('BACK-A', True, 0.97, 1.20, 1.12, 0.96),
        ('BACK-B', False, 0.90, 1.50, 0.80, 0.88),
    ]
    i = 0
    for fam, key in fams:
        cfg = FAMILIAS[key]
        for var, fh, sp, la, sn, sw in subs:
            # Las variantes suben la elevacion multiplicando por 1.2..1.5.
            # Eso solo tiene sentido si la base es POSITIVA: con base negativa
            # (saque, smash) multiplicar las tumba mas y las manda contra la
            # red. En ese caso se invierte el escalado, de forma que FORE-B y
            # BACK-B son las MAS planas en vez de las mas inclinadas.
            base = cfg['launch']
            escala_la = la if base >= 0 else (2.0 - la)
            out.append(Shot(idx=i, family=fam, variant=var, forehand=fh,
                            speed=cfg['speed'] * sp,
                            launch_deg=base * escala_la,
                            spin=cfg['spin'] * sn,
                            sweet=sw))
            i += 1
    # SMASH A, SMASH B, SERVICE A, SERVICE B
    #
    # El saque se queda en 34 m/s, no en 40: el receptor corre a 5.1 m/s y
    # desde la linea de fondo hasta la red son 12.2 m. A 40 m/s el vuelo son
    # 0.64 s, o sea 3.1 m de recorrido del receptor para 12 m de separacion:
    # no llegaba y devolvia de volea desde 2 m de la red, donde el golpe se
    # va a la red y el punto acaba. Con 34 m/s son 0.72 s y el saque cae
    # dentro del cuadro.
    out.append(Shot(20, 'SMASH', 'A', True, 38.0, -8.0, 10.0, 1.00))
    out.append(Shot(21, 'SMASH', 'B', False, 32.0, -6.0, 6.0, 0.94))
    out.append(Shot(22, 'SERVICE', 'A', True, 34.0, -4.0, 12.0, 1.00))
    out.append(Shot(23, 'SERVICE', 'B', False, 27.0, -2.0, 4.0, 0.96))
    return tuple(out)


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

    La ESTRUCTURA (4 grupos x 4, mas SMASH/SERVICE A/B) es la del ROM; los
    umbrales concretos salen de afinar con pruebas. Se eligieron despues de
    ver que con la reparto anterior el KYOUTUU salia en el 89% de los golpes.
    """
    if en_saque:
        # SMASH A / SMASH B / SERVICE A / SERVICE B
        if boton in ('A', 'Y'):
            return 22 if not cerca_red else 20
        return 23 if not cerca_red else 21

    if cerca_red and altura_rel > 0.45:
        # sobre la cabeza y cerca de la red -> smash
        return 20 if diestro else 21

    if cerca_red:
        # grupo KYOUTUU: golpe rapido en la red
        return 4 + (0 if diestro else 1)

    if boton == 'X':
        # lob -> H-VOLLEY, que es la familia alta
        return 16 + (0 if diestro else 1)

    if boton == 'B':
        # golpe suave -> L-VOLLEY
        return 12 + (2 if diestro else 3)

    if altura_rel < -0.30:
        # bola baja -> H-VOLLEY (mas plano, para no ir a la red)
        return 16 + (2 if diestro else 3)
    if altura_rel < 0.75:
        # altura media -> VOLLEY
        return 8 + (2 if diestro else 3) if tras_red else 8 + (0 if diestro else 1)
    # bola alta -> SENSYU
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