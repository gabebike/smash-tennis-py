"""
shots.py - LA TABLA DE GOLPES REAL, extraida del ROM.

Fuente verificada: bank 01 $018DB5, 24 entradas de 32 bytes (16 glifos de
2 bytes). Tabla de punteros en $018D85 con paso $20 exacto.

  0-3   SENSYU      FORE-A / FORE-B / BACK-A / BACK-B   (saque)
  4-7   KYOUTUU     FORE-A / FORE-B / BACK-A / BACK-B   (drop shot)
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
    # parametros de salida (v0.0.1: afinados, no medidos del ROM)
    speed: float          # m/s horizontal
    launch_deg: float     # elevacion inicial
    spin: float           # rad/s inicial (topspin+)
    sweet: float          # 0..1, cuanto esta sobre el centro (1=centro)


# Los 24, en el ORDEN EXACTO de la tabla del ROM.
def _build():
    out = []
    fams = [('SENSYU', 'serve'), ('KYOUTUU', 'kyout'),
            ('VOLLEY(L)', 'volley'), ('L-VOLLEY', 'lvolley'),
            ('H-VOLLEY', 'hvolley')]
    # los 4 sub-tipos: (etiqueta, forehand, speed, launch, spin, sweet)
    subs = [
        ('FORE-A', True, 1.00, 1.00, 1.00, 1.00),
        ('FORE-B', False, 0.92, 1.06, 0.86, 0.92),
        ('BACK-A', True, 0.96, 1.10, 1.12, 0.96),
        ('BACK-B', False, 0.88, 1.14, 0.80, 0.88),
    ]
    i = 0
    for fam, key in fams:
        for var, fh, sp, la, sn, sw in subs:
            # velocidad base por familia
            base = {'serve': 19.0, 'kyout': 9.0, 'volley': 17.0,
                    'lvolley': 15.0, 'hvolley': 18.5}[key]
            out.append(Shot(idx=i, family=fam, variant=var, forehand=fh,
                            speed=base * sp,
                            launch_deg={'serve': 4.0, 'kyout': -2.0,
                                        'volley': 9.0, 'lvolley': 7.0,
                                        'hvolley': 11.0}[key] * la,
                            spin={'serve': 18.0, 'kyout': -34.0, 'volley': 26.0,
                                  'lvolley': 16.0, 'hvolley': 40.0}[key] * sn,
                            sweet=sw))
            i += 1
    # SMASH A, SMASH B, SERVICE A, SERVICE B
    out.append(Shot(20, 'SMASH', 'A', True, 34.0, -6.0, 10.0, 1.00))
    out.append(Shot(21, 'SMASH', 'B', False, 30.0, -4.0, 6.0, 0.94))
    out.append(Shot(22, 'SERVICE', 'A', True, 24.0, 3.0, 12.0, 1.00))
    out.append(Shot(23, 'SERVICE', 'B', False, 18.0, 2.0, 4.0, 0.96))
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

    Los umbrales concretos salen de afinar con pruebas; la ESTRUCTURA
    (4 familias x 4, mas SMASH/SERVICE A/B) es la del ROM.
    """
    if en_saque:
        # SMASH A / SMASH B / SERVICE A / SERVICE B
        if boton in ('A', 'Y'):
            return 22 if not cerca_red else 20
        return 23 if not cerca_red else 21

    if cerca_red and altura_rel > 0.45:
        # sobre la cabeza y cerca de la red -> smash
        return 20 if diestro else 21

    if boton == 'X':
        # el boton de lob solo entra en el grupo "kyout" si estas cerca
        return 4 if diestro else 5

    if boton in ('B',):
        # golpe suave: kyout (drop) o l-volley segun altura
        if altura_rel > 0.35:
            return 4 + (0 if diestro else 1)
        return 12 + (2 if diestro else 3)

    # boton A / Y: golpe fuerte
    if altura_rel < -0.30:
        # bola baja -> volley alto
        return 16 + (2 if diestro else 3)
    if tras_red:
        return 8 + (2 if diestro else 3)
    return 8 + (0 if diestro else 1)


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