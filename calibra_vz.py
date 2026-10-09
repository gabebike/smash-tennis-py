"""
calibra_vz.py - Recalibra los vz de la tabla DESPUES de cambiar el drag.

POR QUE
=======
Los vz (14.5, 9.2, 16.5...) estaban calibrados con Cd = 0.55. Al bajar el drag
a 0.08 los golpes llegan un 30% mas lejos y 13 de 24 se van de fondo: el
rebote cae en z=-13 a -17 m, cuando la linea de fondo esta en -11.885.

El alcance de un proyectil es v^2*sin(2t)/g. Asi que para un alcance dado la
elevacion esta fijada, y la vz se deduce. En vez de calcularla a mano, este
script BUSCA, para cada uno de los 24, la vz que hace caer la pelota en el
punto Wanted, y los imprime. NO escribe ningun fichero.

El punto Wanted no es el mismo para todos: el saque tiene que caer en el cuadro
de saque (a 6.40 m de la red), el smash cerca, y los golpes de fondo al fondo.
Por eso hay un objetivo por familia.

METODO
======
Se dispara el golpe real con BallSim, con los tres extremos del rango de
fuerza del personaje, y se busca por biseccion la vz con la que el punto de
rebote cae en el objetivo. Se pide que los TRES extremos entren, y se coge el
valor que mas margen deja.

AVISO: ESTOS VALORES SALEN SIN ESCALAR
=======================================
Este script devuelve la vz que haria falta con la tabla ORIGINAL, la de
`diag_prototipo.py`. Desde la medicion del ROM, `shots.py` guarda
`ESCALA_VZ_ROM = 0,75` y `VZ_POR_GOLPE` es `tuple(v * ESCALA_VZ_ROM for v
in (...))` (ver HALLAZGOS.md 8.5). Asi que si se pega aqui un valor hay que
multiplicarlo por 0,75, o mejor: dejar `ESCALA_VZ_ROM` como esta y pegar el
valor SIN escalar dentro del `tuple(v * ESCALA_VZ_ROM for v in (...))`.

Ademas: al bajar la vz se pierde el paso por la red (la tabla cruda pasa a
58/72 con k=0,60), asi que antes de aceptar un valor hay que volver a correr
`romtools/barrido_vz.py`, que comprueba los 72/72 en cada punto.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

from src.sim import court, shots
from src.sim.ball import BallSim, BALL_R

FACTORES = [0.938, 1.0, 1.059]     # rango de fuerza real (match.golpear)
ORIGEN = {'SERVICE': (12.20, 2.85), 'SMASH': (3.00, 2.30)}
ORIGEN_NORMAL = (8.50, 1.05)


def rebote(idx, vz, factor):
    sh = shots.shot(idx)
    z0, y0 = ORIGEN.get(sh.family, ORIGEN_NORMAL)
    z0 = abs(z0)
    sim = BallSim(court.SURFACES['hard'])
    la = math.atan2(vz, max(4.0, sh.speed * factor))
    v = sh.speed * factor
    sim.launch(0.6, y0, z0, 0.0, v * math.sin(la), -v * math.cos(la),
               sh.spin)
    b = sim.ball
    for _ in range(400):
        sim.step(1 / 60)
        if b.bounces >= 1:
            return b.z
        if not b.alive:
            return None
    return None


def alto_red(idx, vz, factor):
    sh = shots.shot(idx)
    z0, y0 = ORIGEN.get(sh.family, ORIGEN_NORMAL)
    z0 = abs(z0)
    sim = BallSim(court.SURFACES['hard'])
    la = math.atan2(vz, max(4.0, sh.speed * factor))
    v = sh.speed * factor
    sim.launch(0.6, y0, z0, 0.0, v * math.sin(la), -v * math.cos(la),
               sh.spin)
    b = sim.ball
    pz, py = b.z, b.y
    for _ in range(200):
        sim.step(1 / 60)
        if (pz > 0) != (b.z > 0):
            t = pz / (pz - b.z)
            return py + (b.y - py) * t
        pz, py = b.z, b.y
        if b.bounces >= 1:
            return None
    return None


# objetivo de caída, en metros (negativo = campo contrario), por familia
OBJETIVO = {
    'SENSYU':  -9.5,      # cerca del fondo
    'KYOUTUU': -9.0,
    'VOLLEY(L)': -6.5,    # red y medio
    'L-VOLLEY': -4.5,     # corto, es un globo
    'H-VOLLEY': -9.4,     # al fondo, con margen (a -10.2 se pasaba por poco)
    'SMASH':   -7.5,      # smash: cae cerca de la red
    'SERVICE': -4.2,      # dentro del cuadro de saque (6.40 de la red)
}


def busca_vz(idx, objetivo, lo=-40.0, hi=40.0):
    """Bisección: la vz con la que el rebote cae en `objetivo`.

    vz alta = la pelota sube mas = cae mas lejos = rebote MAS negativo. O sea
    que el rebote decrece al subir vz. (La primera version tenia esto invertido
    y convergia siempre al tope de 40.)
    """
    for _ in range(50):
        mid = (lo + hi) / 2
        r = rebote(idx, mid, 1.0)
        if r is None:
            return None
        if abs(r - objetivo) < 0.05:
            return mid
        if r > objetivo:      # cae demasiado cerca: hay que subir vz
            lo = mid
        else:                 # se va demasiado lejos: hay que bajar vz
            hi = mid
    return (lo + hi) / 2


def main():
    print('=' * 74)
    print('RECALIBRANDO LA vz DE LOS 24 GOLPES')
    print('=' * 74)
    print()
    print(f'  gravedad del juego: {court.G_JUEGO} m/s^2')
    print(f'  drag: Cd en ball.py')
    print()
    print(f'  {"idx":>4} {"familia/var":<16}{"vz ahora":>10}{"vz nueva":>10}'
          f'{"obj":>7}{"los 3 dentro?":>15}')
    print()

    nuevas = {}
    for idx in range(24):
        sh = shots.shot(idx)
        obj = OBJETIVO[sh.family]
        vz = busca_vz(idx, obj)
        if vz is None:
            print(f'  {idx:>4} {sh.family + "/" + sh.variant:<16}'
                  f'{sh.vz:>10.1f}{"n/d":>10}{obj:>7.1f}{"NO BUSCABLE":>15}')
            continue
        # comprobar los tres extremos y el paso por la red
        reb, reds = [], []
        for f in FACTORES:
            r = rebote(idx, vz, f)
            a = alto_red(idx, vz, f)
            reb.append(r if r is not None else 999)
            reds.append(a if a is not None else 0.0)
        dentro = all(abs(r) <= court.BASELINE_HALF for r in reb)
        sobre = all(a > court.net_top_at(0.6) for a in reds)
        marca = 'si' if (dentro and sobre) else ('FUERA' if not dentro
                                                 else 'BAJO RED')
        nuevas[idx] = vz
        print(f'  {idx:>4} {sh.family + "/" + sh.variant:<16}'
              f'{sh.vz:>10.1f}{vz:>10.2f}{obj:>7.1f}{marca:>15}')
        print(f'       rebotes: '
              + '  '.join(f'{r:6.2f}' for r in reb)
              + f'   (fondo en {court.BASELINE_HALF})')

    print()
    print('=' * 74)
    print('LOS VALORES NUEVOS')
    print('=' * 74)
    print()
    print('  base vz por familia (la del FORE-A, y el factor por variante se')
    print('  conserva):')
    for fam in shots.FAMILIAS:
        idxs = [i for i in range(24) if shots.shot(i).family == fam]
        vals = [nuevas.get(i) for i in idxs]
        ok = all(v is not None for v in vals)
        if ok:
            print(f'    {fam:<10} {vals[0]:6.2f}   '
                  + '  '.join(f'{v:6.2f}' for v in vals))
        else:
            print(f'    {fam:<10} INCOMPLETO')
    print()
    print(f'    SMASH      {nuevas.get(20, 0):6.2f}   '
          f'{nuevas.get(21, 0):6.2f}')
    print(f'    SERVICE    {nuevas.get(22, 0):6.2f}   '
          f'{nuevas.get(23, 0):6.2f}')
    print()
    print('  Para edits.py, en FAMILIAS:')
    print()
    print("    'sensyu':  dict(speed=%.1f, vz=%.2f, spin=20.0),"
          % (shots.shot(0).speed, nuevas.get(0, 0)))
    print("    'kyoutuu': dict(speed=%.1f, vz=%.2f, spin=32.0),"
          % (shots.shot(4).speed, nuevas.get(4, 0)))
    print("    'volley':  dict(speed=%.1f, vz=%.2f, spin=26.0),"
          % (shots.shot(8).speed, nuevas.get(8, 0)))
    print("    'lvolley': dict(speed=%.1f, vz=%.2f, spin=16.0),"
          % (shots.shot(12).speed, nuevas.get(12, 0)))
    print("    'hvolley': dict(speed=%.1f, vz=%.2f, spin=40.0),"
          % (shots.shot(16).speed, nuevas.get(16, 0)))
    print()
    print('    VZ_SMASH    = %.2f' % nuevas.get(20, 0))
    print('    VZ_SMASH_B  = %.2f' % nuevas.get(21, 0))
    print('    VZ_SAQUE    = %.2f' % nuevas.get(22, 0))


if __name__ == '__main__':
    main()
