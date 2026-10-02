"""
diag_escapa.py - Trazar el rally en el que la pelota se sale de la pista.

El punto se acaba con la pelota en x = -12,17 m con una pista de 8,23 m de
ancho, y ese valor se repite: no es azar. Este script busca el momento en que
|x| pasa de 6 y vuelca el rally entero para ver que golpe la mando alla.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M


def main():
    dt = 1 / 60
    p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999, semilla=1000)

    rally_f = None
    buf = []

    for f in range(60 * 900):
        b = p.ball.ball
        if p.estado == M.Estado.RALLY:
            if rally_f is None:
                rally_f = f
                buf = []
            buf.append((f - rally_f, b.x, b.y, b.z, b.vx, b.vy, b.vz,
                        b.bounces, p.ultimo_jugador,
                        [(j.x, j.z) for j in p.jugadores],
                        [j.dir_actual for j in p.jugadores],
                        p.ultimo_golpe.nombre if p.ultimo_golpe else '-'))
            if abs(b.x) > 6.0 and len(buf) > 3:
                print('=== el rally en el que la pelota se va de lado ===')
                print(' n |     x     y     z  |    vx    vy    vz | reb | ult |'
                      '  jugadores x,z          direcciones      golpe')
                for r in buf:
                    jug = '  '.join(f'({jx:5.2f},{jz:5.2f})' for jx, jz in r[9])
                    dirs = '  '.join(f'{math.degrees(d):6.0f}'
                                     for d in r[10])
                    print(f'{r[0]:3d} | {r[1]:6.2f} {r[2]:5.2f} {r[3]:6.2f} |'
                          f'{r[4]:6.1f} {r[5]:5.1f} {r[6]:6.1f} |'
                          f'{r[7]:3d} | {str(r[8]):3s} | {jug}  {dirs}'
                          f'  {r[11]}')
                return
        else:
            rally_f = None

    print('no se ha escapado en el tiempo dado')


if __name__ == '__main__':
    main()
