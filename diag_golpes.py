"""
diag_golpes.py - Que velocidad y que direccion sale de CADA golpe.

La medicion por ventanas (diag_vel.py) mezcla el vuelo con la pelota rodando
por el suelo, que va a menos de 1 m/s. Aqui se mide en el instante del
contacto, que es lo que define la tabla de golpes.

Referencia del original (romtools/pelota8.py, 642 ventanas con R2>0.97):
    profundidad |vz|  mediana 25.59   p90 32.72   max 68.38  m/s
    lateral    |vx|   mediana  3.04   p90  4.48   max  7.25  m/s
    TOTAL            mediana 25.77   p10 17.82   p90 32.99  max 68.41
    reparto: 11% lateral, 89% profundidad
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict

sys.path.insert(0, '.')
from src.sim.match import Partido, Estado
from src.sim import shots


def medir_con_hook(n_partidos=6, frames=5400):
    """Envuelve gol pear para capturar la velocidad en el instante del golpe."""
    from src.sim import match as M
    registro = []
    original = M.Partido.golpear

    def hooked(self, jugador, boton, direccion, potencia_extra=1.0):
        idx = original(self, jugador, boton, direccion, potencia_extra)
        b = self.ball.ball
        sh = shots.shot(idx)
        registro.append((sh.family, sh.variant, b.vx, b.vy, b.vz,
                         math.hypot(b.vx, b.vy, b.vz), sh.speed,
                         math.degrees(direccion)))
        return idx

    M.Partido.golpear = hooked
    try:
        for s in range(n_partidos):
            p = Partido(n_humanos=0, dobles=False, court_key='hard',
                        semilla=2000 + s)
            n = 0
            while n < frames and p.ganador is None:
                p.update(1 / 60)
                n += 1
    finally:
        M.Partido.golpear = original
    return registro


def main():
    print('Midiendo cada golpe (CPU contra CPU)...')
    r = medir_con_hook()
    print(f'golpes: {len(r)}')
    if not r:
        return

    vx = [abs(a[2]) for a in r]
    vz = [abs(a[4]) for a in r]
    vt = [a[5] for a in r]
    tot = [abs(a[2]) + abs(a[4]) + 1e-9 for a in r]

    def q(nom, a, orig):
        a2 = sorted(a)
        n = len(a2)

        def pc(p):
            return a2[min(n - 1, int(p * n))]
        print(f'  {nom:24s} mediana {pc(0.5):6.2f}  (orig {orig[0]:6.2f})   '
              f'p10 {pc(0.10):6.2f}  p90 {pc(0.90):6.2f}  (orig {orig[1]:6.2f})'
              f'   max {a2[-1]:6.2f}  (orig {orig[2]:6.2f})')
        return pc(0.5)

    print()
    print('=== velocidad en el instante del golpe ===')
    q('lateral |vx| m/s', vx, (3.04, 4.48, 7.25))
    q('profundidad |vz| m/s', vz, (25.59, 32.72, 68.38))
    q('TOTAL |v| m/s', vt, (25.77, 32.99, 68.41))
    print(f'  reparto: {100 * sorted(abs(a[2]) / t for a, t in zip(r, tot))[len(tot) // 2]:.0f}%'
          f' lateral (orig 11%)')

    print()
    print('=== por familia de golpe: velocidad de tabla y velocidad real ===')
    porfam = defaultdict(list)
    for a in r:
        porfam[a[0]].append(a)
    print(f'  {"familia":10s} {"n":>5s}  {"tabla":>7s} {"real med":>9s}  '
          f'{"|vz| med":>9s} {"angulo med":>10s}')
    for fam, lst in sorted(porfam.items(), key=lambda kv: -len(kv[1])):
        v = [a[5] for a in lst]
        zz = [abs(a[4]) for a in lst]
        ang = [a[7] for a in lst]
        tab = lst[0][6]
        n = len(lst)
        print(f'  {fam:10s} {n:5d}  {tab:7.1f} {sum(v) / n:9.1f}  '
              f'{sum(zz) / n:9.1f}  {sum(abs(a) for a in ang) / n:9.1f}')

    print()
    print('=== angulo de salida (grados respecto al eje de la pista) ===')
    ang = sorted(abs(((a[7] + 90) % 180) - 90) for a in r)
    n = len(ang)
    print(f'  mediana {ang[n // 2]:5.1f}   p90 {ang[int(0.9 * n)]:5.1f}   '
          f'max {ang[-1]:5.1f}')
    print('  (0 = recta al campo contrario, 90 = puro lateral)')
    print('  histograma:')
    for lo in range(0, 91, 10):
        c = sum(1 for a in ang if lo <= a < lo + 10)
        print(f'    {lo:3d}-{lo + 10:3d}  {"#" * min(40, c // 2):<40s} {c}')


if __name__ == '__main__':
    main()