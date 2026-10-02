"""
diag_fallo.py - Trazar un punto en el que el receptor NO devuelve.

453 de 462 puntos tienen 1 solo golpe: el saque. Hay que ver, frame a frame,
que ocurre desde que la pelota sale del saque hasta que rebota por segunda
vez, para ver por que el receptor no llega.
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
    p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999, semilla=1000)

    rally_f = None
    golpes = 0
    orig = M.Partido.golpear

    def golpear_instr(self, jugador, boton, direccion, **kw):
        nonlocal golpes
        r = orig(self, jugador, boton, direccion, **kw)
        if r is not None:
            golpes += 1
        return r

    M.Partido.golpear = golpear_instr

    print('traza de los 3 primeros puntos que duren menos de 100 frames de rally')
    vistos = 0
    for f in range(60 * 900):
        p.update(dt)
        b = p.ball.ball

        if p.estado == M.Estado.RALLY:
            if rally_f is None:
                rally_f = f
                golpes = 0
            else:
                rec = [j for j in p.jugadores
                       if j.lado * (1 if b.z > 0 else -1) > 0] if b.z != 0 else []
                print(f'f{f - rally_f:3d} b({b.x:6.2f},{b.y:5.2f},{b.z:6.2f}) '
                      f'v({b.vx:6.1f},{b.vy:5.1f},{b.vz:6.1f}) reb={b.bounces} '
                      f'golpes={golpes}  ' + '  '.join(
                          f'p{j.idx}({j.x:5.2f},{j.z:5.2f})'
                          f'd={((b.x-j.x)**2+(b.z-j.z)**2)**0.5:4.1f}'
                          f'{"*" if ((b.x-j.x)**2+(b.z-j.z)**2)**0.5 < 2.2 else " "}'
                          for j in p.jugadores))
        elif rally_f is not None:
            dur = f - rally_f
            print(f'--- rally de {dur} frames con {golpes} golpes -> '
                  f'{p.estado} ---')
            vistos += 1
            rally_f = None
            if vistos >= 3:
                break


if __name__ == '__main__':
    main()
