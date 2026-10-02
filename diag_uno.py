"""
diag_uno.py - Traza de UN punto, frame a frame.

diag_ia.py decia: 837 puntos, todos "llamada: punto", todos al equipo 0, y
512 y 1379 golpes acumulados en 2 puntos. O sea que el punto no termina nunca
y el arbitro llama algo en bucle. Hay que ver que pasa.

Imprime los 400 primeros frames de un partido: estado, posicion de la pelota,
jugadores y todos los golpes.
"""
from __future__ import annotations

import sys

sys.path.insert(0, '.')
from src.sim.match import Partido, Estado
from src.sim import shots


def main(n_frames=420, semilla=1000):
    p = Partido(n_humanos=0, dobles=False, court_key='hard', semilla=semilla)
    golpes = []
    orig = Partido.golpear

    def hooked(self, jug, boton, direccion, potencia_extra=1.0):
        idx = orig(self, jug, boton, direccion, potencia_extra)
        b = self.ball.ball
        golpes.append((self.t, jug.idx, boton, shots.shot(idx).family,
                      shots.shot(idx).variant, round(b.x, 2), round(b.y, 2),
                      round(b.z, 2), round(b.speed(), 1), b.bounces,
                      b.crossed_net))
        return idx

    Partido.golpear = hooked
    try:
        for f in range(n_frames):
            p.update(1 / 60)
            if f % 6 == 0 or golpes and golpes[-1][0] > p.t - 1 / 60:
                b = p.ball.ball
                js = ' | '.join(
                    f'{j.idx}:({j.x:5.1f},{j.z:5.1f}){"H" if j.caido else ""}'
                    for j in p.jugadores)
                ult = golpes[-1] if golpes else None
                ulttxt = ''
                if ult and abs(ult[0] - p.t) < 0.02:
                    ulttxt = f'  <== GOLPE {ult[2]} {ult[3]}/{ult[4]}'
                print(f'{f:4d} {p.estado.value:12s} '
                      f'pel({b.x:6.2f},{b.y:5.2f},{b.z:6.2f}) '
                      f'v={b.speed():5.1f} reb={b.bounces} '
                      f'red={int(b.crossed_net)} vivo={int(b.alive)} '
                      f'saque={p.serve_index} | {js}'
                      f'  {p.ref.call or ""}{ulttxt}')
    finally:
        Partido.golpear = orig
    print()
    print(f'golpes en {n_frames} frames: {len(golpes)}')
    for g in golpes[:40]:
        print(f'   t={g[0]:6.2f} jug{g[1]} {g[2]} {g[3]}/{g[4]} '
              f'-> ({g[5]:6.2f},{g[6]:5.2f},{g[7]:6.2f}) v={g[8]:5.1f} '
              f'reb={g[9]} red={int(g[10])}')
    print()
    print(f'marcador: {p.marcador()}   log: {p.log[:20]}')


if __name__ == '__main__':
    main()