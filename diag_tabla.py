"""
diag_tabla.py - Cada uno de los 24 golpes: donde cruza la red y donde cae.

La velocidad del original (mediana 25.8 m/s, cola a 68) impone una
restriccion dura: el alcance de un proyectil es v^2·sin(2θ)/g, asi que a
26 m/s solo cabe en una pista de 23.77 m con elevaciones de unos 5 grados, y
un smash de 58 m/s necesita θ <= 1.5 grados o se va de pista.

Este script simula los 24 golpes con la fisica real de ball.py y dice donde
caen. Es el que hay que reejecutar cada vez que se toca shots.py.
"""
from __future__ import annotations

import math
import sys

sys.path.insert(0, '.')
from src.sim import court, shots
from src.sim.ball import BallSim, BALL_R

from src.sim import court, shots
from src.sim.ball import BallSim, BALL_R

# Punto de contacto de cada familia, tomados de shots.ORIGEN: el smash se
# pega a la red y el saque sale de la linea de servicio. Simularlos todos
# desde el mismo sitio hacia que los rapidos fallaran la red.
ORIGEN = {'SENSYU': (12.20, 2.85), 'SERVICE': (12.20, 2.85),
          'SMASH': (3.00, 2.30)}
ORIGEN_NORMAL = (8.50, 1.05)


def vuelo(idx, ang=0.13, frames=220, factor=1.0):
    """Simula un golpe. Devuelve (Shot, cruce_red, primer_rebote).

    factor  escala la velocidad. Se usa para comprobar el rango real de
            fuerza del personaje: ch.power va de 0.72 a 0.98 y en
            match.golpear() se centra en 1.0 con un factor de
            1.0+0.95*(power-0.85), o sea entre 0.877 y 1.124. Un golpe que
            solo funciona con el valor nominal es un golpe que falla la
            mitad de las veces: el saque a 34 m/s con -4 grados pasaba a
            1.03 m de la red a 40 m/s, pero a la velocidad real de un
            personaje flojo (30.8 m/s) caia a 0.76 m y rozaba la cinta.

    cruce_red = (frame, x, y) en el instante de atravesar el plano z=0
    primer_rebote = (frame, x, z, y) del primer contacto con el suelo
    """
    sh = shots.shot(idx)
    z0, y0 = ORIGEN.get(sh.family, ORIGEN_NORMAL)
    z0 = abs(z0)
    sim = BallSim(court.SURFACES['hard'])
    la = math.radians(sh.launch_deg)
    v = sh.speed * factor
    vx = math.sin(ang) * v * math.cos(la)
    vz = -math.cos(ang) * v * math.cos(la)
    vy = v * math.sin(la)
    sim.launch(0.6, y0, z0, vx, vy, vz, sh.spin)
    b = sim.ball
    cruce = None
    rebote = None
    for f in range(frames):
        pz, py, px = b.z, b.y, b.x
        sim.step(1 / 60)
        # cruce de la red: se interpola dentro del subpaso
        if cruce is None and (pz > 0) != (b.z > 0) and pz != b.z:
            t = pz / (pz - b.z)
            cruce = (f, px + (b.x - px) * t, py + (b.y - py) * t)
        if rebote is None and b.bounces >= 1:
            rebote = (f, b.x, b.z, b.y)
            break
        if not b.alive:
            break
    return sh, cruce, rebote


# rango de fuerza real de los personajes (match.golpear)
FACTORES = [0.938, 1.0, 1.059]


def main():
    print('=== los 24 golpes, desde su punto de contacto real ===')
    print('    Se prueban los 3 valores del rango de fuerza del personaje.')
    print('    "sale" = el golpe entra en pista en los tres casos.')
    print()
    print('  idx familia/var         v(m/s)  elev |   red: y (flojo/base/fuerte)'
          '   |  rebote z (flojo/base/fuerte)')
    fuera = 0
    bajos = 0
    saltos = 0
    for idx in range(24):
        res = [vuelo(idx, factor=f) for f in FACTORES]
        sh = res[0][0]
        ys = []
        zs = []
        for (sh2, cr, rb) in res:
            ys.append(cr[2] if cr else None)
            zs.append(rb[2] if rb else None)
        nota = ''
        if any(y is None for y in ys):
            nota = '  <-- NO CRUZA'
            saltos += 1
        elif any(y < court.net_top_at(0.6) for y in ys):
            nota = '  <-- BAJO LA RED'
            bajos += 1
        elif any(z is not None and not court.in_bounds(0.6, z, False)
                 for z in zs):
            nota = '  <-- FUERA'
            fuera += 1
        ytxt = ' '.join(f'{y:5.2f}' if y is not None else '  -  ' for y in ys)
        ztxt = ' '.join(f'{z:6.2f}' if z is not None else '   -  ' for z in zs)
        print(f'  {idx:3d} {sh.family:9s}{sh.variant:7s} '
              f'{sh.speed:7.1f} {sh.launch_deg:6.1f} | {ytxt} | {ztxt}{nota}')

    print()
    print(f'  no cruzan la red: {saltos} de 24')
    print(f'  pasan por debajo de la red: {bajos} de 24')
    print(f'  caen fuera de pista: {fuera} de 24')

    # resumen
    print()
    print('=== velocidad de salida por familia ===')
    for fam in ['SENSYU', 'KYOUTUU', 'VOLLEY(L)', 'L-VOLLEY', 'H-VOLLEY',
                'SMASH', 'SERVICE']:
        vs = [s.speed for s in shots.SHOTS if s.family == fam]
        print(f'  {fam:10s} ' + '  '.join(f'{v:5.1f}' for v in vs))


if __name__ == '__main__':
    main()