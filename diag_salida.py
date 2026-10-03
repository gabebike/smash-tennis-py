"""
diag_salida.py - POR QUE LA VELOCIDAD MEDIDA ES MENOR QUE LA DE LA TABLA.

La tabla de golpes dice 21-30 m/s, pero diag_vel.py mide 19.0 m/s de mediana
en vuelo. Entre una y otra hay: el multiplicador de fuerza del personaje, el
`potencia_extra` que pasa el que llama, el recorte por velocidad de entrada, el
recorte por alcance, y la rampa de rally.

Este script mide CADA escalon por separado, en golpes de verdad, y ensea en
cuanto se va cada uno. Sin esto se corrige a ciegas.
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from src.sim import court, shots
from src.sim.match import Partido, Estado

N_PARTIDOS = 8
FAMILIAS = ('SENSYU', 'KYOUTUU', 'VOLLEY(L)', 'L-VOLLEY', 'H-VOLLEY',
            'SMASH', 'SERVICE')


def main():
    from src.sim.match import Partido as P
    original = P.golpear
    registros = []

    def hooked(self, jugador, boton, direccion, potencia_extra=1.0):
        idx = original(self, jugador, boton, direccion, potencia_extra)
        b = self.ball.ball
        sh = shots.shot(idx)
        registros.append(dict(
            idx=idx, tabla=sh.speed,
            real=math.sqrt(b.vx ** 2 + b.vz ** 2 + b.vy ** 2),
            vh=math.hypot(b.vx, b.vz), vy=b.vy, vz_tabla=sh.vz,
            pot=potencia_extra, poder=jugador.ch.power,
            rally=getattr(self, 'rally', 1.0),
            d_red=abs(b.z)))
        return idx

    P.golpear = hooked
    try:
        for s in range(N_PARTIDOS):
            p = Partido(n_humanos=0, dobles=False, court_key='hard',
                        semilla=1000 + s)
            for _ in range(5400):
                p.update(1 / 60)
                if p.ganador is not None:
                    break
    finally:
        P.golpear = original

    print('=' * 72)
    print(f'1. TABLA FRENTE A REAL  ({len(registros)} golpes)')
    print('=' * 72)
    print()
    print(f'  {"familia":<12}{"n":>5}{"tabla":>8}{"real":>8}{"corte":>8}'
          f'{"elev":>8}{"vz real":>9}')
    por_fam = defaultdict(list)
    for r in registros:
        por_fam[shots.shot(r['idx']).family].append(r)
    for fam in FAMILIAS:
        g = por_fam.get(fam)
        if not g:
            continue
        n = len(g)
        tabla = sum(x['tabla'] for x in g) / n
        real = sum(x['real'] for x in g) / n
        vh = sum(x['vh'] for x in g) / n
        vy = sum(x['vy'] for x in g) / n
        elev = math.degrees(math.atan2(vy, max(1.0, vh)))
        print(f'  {fam:<12}{n:>5}{tabla:>8.1f}{real:>8.1f}'
              f'{100 * (real / tabla - 1):>7.0f}%{elev:>7.1f}d{vy:>9.1f}')

    print()
    print('=' * 72)
    print('2. CADA ESCALON, POR SEPARADO')
    print('=' * 72)
    print()
    filas = [
        ('fuerza = 1 + 0.45*(power - 0.85)',
         f'{100 * (1 + 0.45 * (0.72 - 0.85) - 1):+.0f}% (power 0.72) a '
         f'{100 * (1 + 0.45 * (0.98 - 0.85) - 1):+.0f}% (power 0.98)'),
        ('superficie speed_mul (dura)',
         f'{100 * (court.SURFACES["hard"].speed_mul - 1):+.0f}%'),
        ('recorte si venia a mas de 34 m/s', '-18%'),
        ('rampa de rally', 'x1.00 al abrir el punto, hasta x1.30'),
    ]
    for a, b in filas:
        print(f'  {a:<46}{b}')

    pots = defaultdict(int)
    for r in registros:
        pots[round(r['pot'], 3)] += 1
    print()
    print('  potencia_extra que pasa el que llama:')
    for v, n in sorted(pots.items(), key=lambda kv: -kv[1])[:14]:
        print(f'    {v:.3f}  x{n}')

    print()
    print('  fuerza del personaje (power):')
    pw = defaultdict(int)
    for r in registros:
        pw[round(r['poder'], 3)] += 1
    print('    ' + ', '.join(f'{v:.2f} x{n}' for v, n in sorted(pw.items())))

    print()
    print('  rampa de rally en el momento del golpe:')
    ra = sorted(r['rally'] for r in registros)
    print(f'    mediana {ra[len(ra) // 2]:.3f}  min {ra[0]:.3f}  '
          f'max {ra[-1]:.3f}')

    print()
    print('=' * 72)
    print('3. EL RECORTE QUE FALTA POR MEDIR: EL DE ALCANCE')
    print('=' * 72)
    print()
    print('  Si el golpe se va mas lejos que el sitio libre, se multiplica la')
    print('  velocidad por sqrt(espacio/alcance). Con g=32 los golpes de fondo')
    print('  recorren ~19 m y desde 8.5 m de la red solo hay 19.7 m: van JUSTO.')
    print('  Ese recorte es el que falta por cuantificar.')
    print()
    fondo = [r for r in registros
             if shots.shot(r['idx']).family in ('SENSYU', 'KYOUTUU',
                                                'H-VOLLEY')]
    if fondo:
        print(f'  {"d_red":>7}{"n":>5}{"tabla":>8}{"real":>8}{"corte":>8}')
        grupos = defaultdict(list)
        for r in fondo:
            grupos[min(6, int(r['d_red'] // 2)) * 2].append(r)
        for k in sorted(grupos):
            g = grupos[k]
            n = len(g)
            tb = sum(x['tabla'] for x in g) / n
            re = sum(x['real'] for x in g) / n
            print(f'  {k:>6}m{n:>5}{tb:>8.1f}{re:>8.1f}'
                  f'{100 * (re / tb - 1):>7.0f}%')
        vt = sorted(r['tabla'] for r in fondo)
        vr = sorted(r['real'] for r in fondo)
        n = len(fondo)
        print()
        print(f'  TODOS los golpes de fondo: tabla {vt[n // 2]:.1f}, '
              f'real {vr[n // 2]:.1f} m/s')
        print(f'  proporcion real/tabla: {vr[n // 2] / vt[n // 2]:.3f}')
    print()
    print('  El original medido va a 26.1 m/s de mediana en vuelo.')

    print()
    print('=' * 72)
    print('4. LA VELOCIDAD SE PIERDE EN VUELO: MEDIDA FRAME A FRAME')
    print('=' * 72)
    print()
    print('  Golpe de fondo a 28.8 m/s de salida, y sin embargo diag_vel mide')
    print('  19.0 en vuelo. Se mide la velocidad 1, 2, 5, 10, 15, 20 y 25')
    print('  frames despues de cada golpe, para ver donde se va.')
    print()
    print(f'  {"f tras golpe":<14}{"mediana":>10}{"p25":>8}{"p75":>8}')
    from src.sim.match import Partido as P2
    orig2 = P2.golpear
    muestras = defaultdict(list)

    def hooked2(self, jugador, boton, direccion, potencia_extra=1.0):
        idx = orig2(self, jugador, boton, direccion, potencia_extra)
        b = self.ball.ball
        muestras[0].append(math.hypot(b.vx, b.vz))
        for k in range(1, 30):
            self.update(1 / 60)
            muestras[k].append(math.hypot(b.vx, b.vz))
        return idx

    P2.golpear = hooked2
    try:
        for s in range(4):
            p = Partido(n_humanos=0, dobles=False, court_key='hard',
                        semilla=3000 + s)
            for _ in range(3600):
                p.update(1 / 60)
                if p.ganador is not None:
                    break
    finally:
        P2.golpear = orig2

    for k in (0, 1, 2, 5, 10, 15, 20, 25):
        if k not in muestras or not muestras[k]:
            continue
        a = sorted(muestras[k])
        n = len(a)
        etiqueta = f'{k} frames' if k else '0 (golpe)'
        print(f'  {etiqueta:<14}{a[n // 2]:>10.2f}'
              f'{a[n // 4]:>8.2f}{a[3 * n // 4]:>8.2f}')
    print()
    print('  OJO al comparar: los 26.1 del original son la mediana de la')
    print('  velocidad EN VUELO, medida con regresion de 11 frames, no la del')
    print('  instante del golpe. Son dos estadisticas distintas.')


if __name__ == '__main__':
    main()
