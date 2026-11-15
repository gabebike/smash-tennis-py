"""sonda_piques.py - Clasifica cada rebote de un partido CPU vs CPU.

ESPEJO de smash-tennis-godot/tools/sonda_piques.gd.  Sirve para comprobar que
el corte de la pelota al acabar el punto (PUNTO) se comporta igual en las dos
implementaciones.

Antes del arreglo del 15 nov: 1306 rebotes, 1048 (80 %) ya con el punto
terminado, 588 fuera de la pista y rafagas de un pique por frame; la pelota se
iba botando a 44 m del fondo.  El original corta la traza del OAM al acabar el
punto y nunca pasa de 3,0 m tras el fondo (traza_pelota/traza.txt).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import court as C
from src.sim import match as M

MAX_FRAMES = 30000


def main() -> int:
    p = M.Partido(0, False, 'hard', 2, [0, 8, 1, 9], 1234)
    b = p.ball.ball

    n = micro = rafaga = en_toss = en_punto = fuera = sin_hueco = 0
    fr_ultimo = -999
    bounces_prev = b.bounces

    for fr in range(MAX_FRAMES):
        vy_in = b.vy
        x_in, z_in, y_in = b.x, b.z, b.y
        est_in = p.estado
        p.update(1.0 / 60.0)

        if b.bounces > bounces_prev:
            n += 1
            dt_bote = fr - fr_ultimo
            if abs(vy_in) < 1.0:
                micro += 1
            if dt_bote <= 3:
                rafaga += 1
            if est_in == M.Estado.TOSS:
                en_toss += 1
            if est_in == M.Estado.PUNTO:
                en_punto += 1
            if abs(x_in) > C.COURT_W_DBL:
                fuera += 1
            if b.vy < 0.1 and b.alive:
                sin_hueco += 1
            fr_ultimo = fr
        bounces_prev = b.bounces

    print(f'=== PIQUES (Python): {MAX_FRAMES} frames ===')
    print(f'  rebotes totales          : {n}')
    print(f'  micro (|vy_in| < 1 m/s)  : {micro}')
    print(f'  rafaga (<= 3 frames)     : {rafaga}')
    print(f'  en TOSS                  : {en_toss}')
    print(f'  ya en PUNTO              : {en_punto}')
    print(f'  fuera de pista           : {fuera}')
    print(f'  sin hueco (vy_out < 0,1) : {sin_hueco}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
