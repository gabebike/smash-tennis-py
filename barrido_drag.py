"""
barrido_drag.py - QUE Cd DEJA LA VELOCIDAD EN VUELO IGUAL QUE EL ORIGINAL.

El clon tiene drag cuadratico con Cd = 0.55, el valor real de una pelota de
tenis. A 26 m/s eso son 13.4 m/s^2 de frenada y la pelota pierde un 17% de su
velocidad en 25 frames (medido: sale a 26.3 y va a 22.0).

El original no puede tener ese drag: se le midieron 72 m/s en vuelo, y con
Cd=0.55 a 72 m/s la frenada seria de 103 m/s^2, diez veces la gravedad. Ademas
el prototipo, que es el modelo que hay que copiar, no tiene drag ninguno.

Este script barre Cd y mide la velocidad en vuelo del clon con el mismo metodo
que se uso en el original (regresion de 11 frames, R2>0.97). El objetivo es
que la mediana en planta se acerque a los 26.09 m/s del original.
"""
from __future__ import annotations

import io
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, '.')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from src.sim import ball as ballmod
from src.sim.match import Partido, Estado

VENTANA = 11
R2_MIN = 0.97
OBJETIVO = 26.09

CANDIDATOS = [0.55, 0.30, 0.15, 0.08, 0.04, 0.0]


def recta(t, v):
    tm, vm = t.mean(), v.mean()
    sxx = ((t - tm) ** 2).sum()
    if sxx <= 0:
        return None
    m = ((t - tm) * (v - vm)).sum() / sxx
    pred = m * t + (vm - m * tm)
    ssr = ((v - pred) ** 2).sum()
    sst = ((v - vm) ** 2).sum()
    return m, (1.0 - ssr / sst if sst > 1e-12 else 1.0)


def medir(n_partidos=5, frames_por_partido=4200):
    vel = []
    for s in range(n_partidos):
        p = Partido(n_humanos=0, dobles=False, court_key='hard',
                    semilla=1000 + s)
        hist = []
        for frame in range(frames_por_partido):
            p.update(1 / 60)
            if p.estado == Estado.RALLY:
                b = p.ball.ball
                hist.append((frame, b.x, b.z, b.y))
            elif hist:
                if len(hist) >= 12:
                    _ventanas(hist, vel)
                hist = []
        if len(hist) >= 12:
            _ventanas(hist, vel)
    return vel


def _ventanas(hist, vel):
    ts = np.array([h[0] for h in hist], dtype=float)
    xs = np.array([h[1] for h in hist])
    zs = np.array([h[2] for h in hist])
    for i in range(len(hist) - VENTANA + 1):
        sl = slice(i, i + VENTANA)
        fx = recta(ts[sl], xs[sl])
        fz = recta(ts[sl], zs[sl])
        if fx is None or fz is None:
            continue
        if fx[1] < R2_MIN or fz[1] < R2_MIN:
            continue
        vx = fx[0] * 60.0
        vz = fz[0] * 60.0
        vel.append((vx, vz))


def main():
    print('=' * 72)
    print('BARRIDO DEL COEFICIENTE DE DRAG')
    print('=' * 72)
    print()
    print(f'  el original va a {OBJETIVO} m/s de mediana en planta, medida con')
    print('  regresion de 11 frames. Ese es el objetivo.')
    print()
    print(f'  {"Cd":>7}{"frenada a 26":>15}{"mediana":>10}{"p25":>8}'
          f'{"p75":>8}{"p90":>8}{"distancia":>11}')
    mejor = None
    for cd in CANDIDATOS:
        ballmod.CD = cd
        # el coeficiente de arrastre se recalcula dentro de BallSim en cada
        # subpaso a partir de la constante de modulo, asi que basta con fijarla
        vel = medir()
        if not vel:
            print(f'  {cd:>7.2f}   sin ventanas')
            continue
        vx = np.array([v[0] for v in vel])
        vz = np.array([v[1] for v in vel])
        vt = np.hypot(vx, vz)
        med = float(np.median(vt))
        a = 0.5 * ballmod.AIR_RHO * cd * ballmod.AREA * 26 ** 2 / ballmod.MASS
        print(f'  {cd:>7.2f}{a:>15.2f}{med:>10.2f}'
              f'{np.percentile(vt, 25):>8.2f}{np.percentile(vt, 75):>8.2f}'
              f'{np.percentile(vt, 90):>8.2f}{med - OBJETIVO:>11.2f}')
        if mejor is None or abs(med - OBJETIVO) < abs(mejor[1] - OBJETIVO):
            mejor = (cd, med)

    print()
    if mejor:
        cd, med = mejor
        print(f'  El que mas se acerca a {OBJETIVO} es Cd = {cd:.2f} '
              f'({med:.2f} m/s).')
        print()
        print(f'  Frenada con Cd=0.55, el valor real de una pelota de tenis: '
              f'{0.5 * ballmod.AIR_RHO * 0.55 * ballmod.AREA * 26 ** 2 / ballmod.MASS:.1f} m/s^2')
        print(f'  Frenada con el Cd propuesto: '
              f'{0.5 * ballmod.AIR_RHO * cd * ballmod.AREA * 26 ** 2 / ballmod.MASS:.1f} m/s^2')
        print()
        print('  Nota: el prototipo NO tiene drag. El valor que salga aqui es')
        print('  una decision, no una medida directa: con solo 20 tramos de')
        print('  vuelo en las capturas no hay muestra para medir la perdida.')
        print('  Lo que si es medida es que el original llega a 72 m/s, lo')
        print('  cual descarta el drag realista.')


if __name__ == '__main__':
    main()
