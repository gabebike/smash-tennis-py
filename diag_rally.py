"""
diag_rally.py - Seguir UN rally frame a frame y ver donde se pierde.

Antes de seguir optimizando a ciegas: 732 golpes para 684 puntos son ~1,07
golpes por punto, o sea practicamente solo el saque. Hay que ver, frame a
frame, que hace el receptor cuando la pelota viene hacia el.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import player as P


def main():
    dt = 1 / 60
    p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=99, semilla=1234)

    en_rally = False
    n_rally = 0
    for f in range(60 * 240):
        p.update(dt)
        if p.estado == M.Estado.RALLY and not en_rally:
            en_rally = True
            n_rally += 1
            print(f'=== RALLY {n_rally} empieza en el frame {f} ===')
        if p.estado != M.Estado.RALLY and en_rally:
            en_rally = False
            if n_rally >= 3:
                break

    # ahora trazar el ultimo rally frame a frame
    p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=99, semilla=1234)
    empieza = None
    for f in range(60 * 240):
        p.update(dt)
        if p.estado == M.Estado.RALLY:
            if empieza is None:
                empieza = f
                continue
            b = p.ball.ball
            print(f'f{f - empieza:3d}  b({b.x:6.2f},{b.y:5.2f},{b.z:6.2f}) '
                  f'v({b.vx:6.1f},{b.vy:5.1f},{b.vz:6.1f}) '
                  f'spd={b.speed():5.1f} reb={b.bounces} '
                  f'net={int(b.crossed_net)} '
                  + '  '.join(
                      f'p{j.idx}({j.x:5.2f},{j.z:6.2f})'
                      f'd={((b.x-j.x)**2+(b.z-j.z)**2)**0.5:4.1f}'
                      f'{"*" if ((b.x-j.x)**2+(b.z-j.z)**2)**0.5 < 1.4 else " "}'
                      for j in p.jugadores)
                  + f'  ult={p.ultimo_jugador}')
            if f - empieza > 150:
                break
        elif empieza is not None:
            break


if __name__ == '__main__':
    main()
