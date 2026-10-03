"""
diag_vel.py - Velocidades de la pelota en el CLON, medidas igual que el original.

El original se midio con romtools/pelota9.py: regresiones lineales sobre
ventanas deslizantes de 11 frames con R2 > 0.97, en coordenadas de mundo.
Aqui se hace exactamente lo mismo sobre la simulacion, para que las dos
tablas sean comparables.

REFERENCIA DEL ORIGINAL - CAMARA CORREGIDA (662 ventanas)
=========================================================
La referencia que estaba antes (3.04 / 25.59 / 25.77) venia de una camara
calibrada con y_h=-128.4, C=9000, u_red=38.56. Esa camara se demostro
equivocada al ajustarla a las CINCO lineas de la pista; la buena es
y(z) = -611.45 + 81431/(111.23 - z), con 0.43 px de error (romtools/camara2.py).
Remedida con la buena (romtools/pelota9.py, 662 ventanas):

    lateral |vx|   mediana   4.05 m/s   p90   6.04
    profundidad    mediana  25.75 m/s   p90  30.19
    TOTAL          mediana  26.09 m/s   p10  14.82   p90  30.68
    reparto: 12% lateral, 88% profundidad

La profundidad casi no se movio (25.59 -> 25.75). Lo que cambio es la lateral.
"""
from __future__ import annotations

import math
import sys

import numpy as np

sys.path.insert(0, '.')
from src.sim.match import Partido, Estado
from src.sim import court

VENTANA = 11
R2_MIN = 0.97

ORIGINAL = dict(
    # con la camara corregida (romtools/pelota9.py, 662 ventanas)
    vx_med=4.05, vx_p90=6.04, vx_max=13.0,
    vz_med=25.75, vz_p90=30.19, vz_max=72.0,
    v_med=26.09, v_p10=14.82, v_p90=30.68, v_max=72.0,
    lat_pct=12,
)


def recta(t, v):
    n = len(t)
    tm, vm = t.mean(), v.mean()
    sxx = ((t - tm) ** 2).sum()
    if sxx <= 0:
        return None
    m = ((t - tm) * (v - vm)).sum() / sxx
    b = vm - m * tm
    ss_res = ((v - (m * t + b)) ** 2).sum()
    ss_tot = ((v - vm) ** 2).sum()
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 1e-12 else 1.0
    return m, b, r2


def medir(n_partidos=6, frames_por_partido=5400, verbose=False):
    # El contador de golpes tiene que enganchar golpear(): contar cambios de
    # p.ultimo_golpe no vale porque con el KYOUTUU al frente dos golpes
    # seguidos usan el MISMO indice de la tabla y no se ven como cambio.
    from src.sim.match import Partido as _P
    original = _P.golpear
    registro = {'n': 0}

    def hooked(self, *a, **k):
        registro['n'] += 1
        return original(self, *a, **k)

    _P.golpear = hooked
    vel = []
    rallies = []
    try:
        for s in range(n_partidos):
            p = Partido(n_humanos=0, dobles=False, court_key='hard',
                        semilla=1000 + s)
            hist = []
            frame = 0
            n_golpes = 0
            while frame < frames_por_partido and p.ganador is None:
                antes = registro['n']
                p.update(1 / 60)
                b = p.ball.ball
                if p.estado == Estado.RALLY:
                    if registro['n'] > antes:
                        n_golpes += registro['n'] - antes
                    hist.append((frame, b.x, b.z, b.y))
                elif hist:
                    if len(hist) >= 12:
                        rallies.append(max(1, n_golpes))
                        _ventanas(hist, vel)
                    hist = []
                    n_golpes = 0
                frame += 1
            if len(hist) >= 12:
                rallies.append(max(1, n_golpes))
                _ventanas(hist, vel)
    finally:
        _P.golpear = original
    return vel, rallies


def _ventanas(hist, vel):
    t = np.array([h[0] for h in hist], dtype=float)
    x = np.array([h[1] for h in hist])
    z = np.array([h[2] for h in hist])
    for i in range(len(t) - VENTANA + 1):
        sl = slice(i, i + VENTANA)
        fx = recta(t[sl], x[sl])
        fz = recta(t[sl], z[sl])
        if fx is None or fz is None:
            continue
        if fx[2] < R2_MIN or fz[2] < R2_MIN:
            continue
        vel.append((fx[0] * 60, fz[0] * 60, z[sl].mean(), t[sl].mean()))


def main():
    print('Midiendo el clon (CPU contra CPU, sin render)...')
    vel, rallies = medir()
    if not vel:
        print('sin ventanas fiables')
        return
    vx = np.array([v[0] for v in vel])
    vz = np.array([v[1] for v in vel])
    vt = np.hypot(vx, vz)
    tot = np.abs(vx) + np.abs(vz) + 1e-9

    def st(nom, a, orig):
        print(f'  {nom:14s} mediana {np.median(a):6.2f} '
              f'(original {orig:6.2f})   '
              f'p90 {np.percentile(a, 90):6.2f} '
              f'(original {ORIGINAL.get("x", "")})', end='')
        return

    print()
    print('=== CLON ===')
    print(f'  ventanas fiables: {len(vel)}')
    print(f'  lateral |vx|    mediana {np.median(np.abs(vx)):6.2f}  '
          f'(orig {ORIGINAL["vx_med"]:.2f})  '
          f'p90 {np.percentile(np.abs(vx), 90):6.2f}  '
          f'(orig {ORIGINAL["vx_p90"]:.2f})  '
          f'max {np.abs(vx).max():6.2f}  (orig {ORIGINAL["vx_max"]:.2f})')
    print(f'  profundidad |vz| mediana {np.median(np.abs(vz)):6.2f}  '
          f'(orig {ORIGINAL["vz_med"]:.2f})  '
          f'p90 {np.percentile(np.abs(vz), 90):6.2f}  '
          f'(orig {ORIGINAL["vz_p90"]:.2f})  '
          f'max {np.abs(vz).max():6.2f}  (orig {ORIGINAL["vz_max"]:.2f})')
    print(f'  TOTAL |v|       mediana {np.median(vt):6.2f}  '
          f'(orig {ORIGINAL["v_med"]:.2f})  '
          f'p10 {np.percentile(vt, 10):6.2f}  '
          f'(orig {ORIGINAL["v_p10"]:.2f})  '
          f'p90 {np.percentile(vt, 90):6.2f}  '
          f'(orig {ORIGINAL["v_p90"]:.2f})  '
          f'max {vt.max():6.2f}  (orig {ORIGINAL["v_max"]:.2f})')
    print(f'  reparto: {100 * np.median(np.abs(vx) / tot):.0f}% lateral, '
          f'{100 * np.median(np.abs(vz) / tot):.0f}% profundidad  '
          f'(orig {ORIGINAL["lat_pct"]}% lateral)')

    print()
    print('=== histograma velocidad total (m/s) ===')
    print('  rango      clon                     original')
    for lo in range(0, 72, 6):
        c = int(((vt >= lo) & (vt < lo + 6)).sum())
        if c:
            print(f'  {lo:3d}-{lo + 6:3d}  {"#" * min(30, c // 6):<30s} {c:5d}')

    if rallies:
        r = np.array(rallies)
        print()
        print(f'=== rallies: {len(r)} puntos  golpes por punto  '
              f'mediana {np.median(r):.1f}  media {r.mean():.1f}  '
              f'p90 {np.percentile(r, 90):.0f}  max {r.max()}')


if __name__ == '__main__':
    main()