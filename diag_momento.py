"""
diag_momento.py - El instante exacto en que se pierde el punto.

510 de 516 puntos tienen 1 solo golpe (el saque). Cuando el punto acaba por
doble rebote: donde estaba la pelota, donde el receptor, y cuanta distancia
tenia que cubrir. Eso dice si el problema es de velocidad, de alcance o de
que la pelota se va donde no llega.
"""
from __future__ import annotations

import math
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import player as P


def main():
    dt = 1 / 60
    casos = []
    golpes = [0]

    orig_golpear = M.Partido.golpear
    orig_al_rebotar = M.Partido._al_rebotar

    def golpear_instr(self, jugador, boton, direccion, **kw):
        r = orig_golpear(self, jugador, boton, direccion, **kw)
        if r is not None:
            golpes[0] += 1
        return r

    def al_rebotar_instr(self):
        b = self.ball.ball
        if self.estado != M.Estado.RALLY:
            return
        c = self.ref.arbitrar(b.x, b.z, self.dobles, b.speed(), b.crossed_net)
        if (c is None and b.bounces >= 2) or c is not None:
            if golpes[0] <= 1:
                # el receptor es el que NO ha golpeado: el ultimo que
                # golpeo perdio, el otro fallo al devolver
                perdedor = 1 - (self.ultimo_jugador or 0)
                pj = self.jugadores[perdedor]
                d = math.hypot(b.x - pj.x, b.z - pj.z)
                casos.append({
                    'golpes': golpes[0],
                    'bx': b.x, 'bz': b.z, 'by': b.y,
                    'px': pj.x, 'pz': pj.z,
                    'd': d,
                    'spd': b.speed(),
                    'x_out': abs(b.x) > M.court.half_width(self.dobles) + 1.2,
                    'z_out': abs(b.z) > M.court.BASELINE_HALF + 1.0,
                })
            golpes[0] = 0
        return orig_al_rebotar(self)

    M.Partido.golpear = golpear_instr
    M.Partido._al_rebotar = al_rebotar_instr

    for sem in range(4):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        for f in range(60 * 60 * 5):
            p.update(dt)
            if len(casos) > 400:
                break
        if len(casos) > 400:
            break

    M.Partido.golpear = orig_golpear
    M.Partido._al_rebotar = orig_al_rebotar

    print(f'casos de punto perdido con <=1 golpe: {len(casos)}')
    if not casos:
        return
    ds = sorted(c['d'] for c in casos)
    print(f'  distancia receptor-pelota: min {ds[0]:.2f}  '
          f'mediana {ds[len(ds)//2]:.2f}  max {ds[-1]:.2f}')
    print(f'  a menos de 2.2 m: {100*sum(1 for d in ds if d < 2.2)/len(ds):.0f}%')
    print()
    fuera_x = sum(1 for c in casos if c['x_out'])
    fuera_z = sum(1 for c in casos if c['z_out'])
    print(f'  la pelota salio por el lateral: {fuera_x} '
          f'({100*fuera_x/len(casos):.0f}%)')
    print(f'  la pelota salio por el fondo:   {fuera_z} '
          f'({100*fuera_z/len(casos):.0f}%)')
    print()
    print('=== donde cae la pelota (10 primeros) ===')
    print('   bx     bz    |   px     pz    |  dist')
    for c in casos[:10]:
        print(f'{c["bx"]:6.2f} {c["bz"]:6.2f}  | {c["px"]:6.2f} {c["pz"]:6.2f} '
              f'| {c["d"]:5.2f}')
    print()
    print('=== histograma de donde cae la pelota (bz) ===')
    h = Counter(int(c['bz'] + 6) for c in casos)
    for k in sorted(h):
        print(f'  z {k - 6:4d}..{k - 5:<4d} {"#"*max(1, int(50*h[k]/max(h.values())))} {h[k]}')
    print()
    print('=== histograma de la distancia receptor-pelota ===')
    h = Counter(int(c['d']) for c in casos)
    for k in sorted(h):
        print(f'  {k:2d} m {"#"*max(1, int(50*h[k]/max(h.values())))} {h[k]}')


if __name__ == '__main__':
    main()
