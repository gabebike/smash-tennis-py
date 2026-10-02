"""
diag_rebotes.py - Donde caen realmente las pelotas.

El arbitro sigue sin llamar nada. O los rebotes caen siempre dentro, o
arbitrar() no los ve. Esto mide los rebotes contra las lineas.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import court as C


def main():
    dt = 1 / 60
    dentro = fuera = 0
    cajas = Counter()
    llamado = Counter()

    orig_suelo = M.BallSim._resolver_suelo
    orig_arb = M.referee.Referee.arbitrar

    def suelo(self, b):
        nonlocal dentro, fuera
        n = len(self.events)
        r = orig_suelo(self, b)
        if len(self.events) > n and self.events[-1].startswith('bounce'):
            if abs(b.x) <= C.SINGLES_HALF_W and abs(b.z) <= C.BASELINE_HALF:
                dentro += 1
            else:
                fuera += 1
                if abs(b.x) > C.SINGLES_HALF_W:
                    cajas['fuera lateral'] += 1
                if abs(b.z) > C.BASELINE_HALF:
                    cajas['fuera fondo'] += 1
        return r

    def arbitrar(self, rx, rz, dob, vel, cruz):
        c = orig_arb(self, rx, rz, dob, vel, cruz)
        if c is not None:
            llamado[c.value] += 1
        elif cruz:
            llamado['(dentro, cruzando)'] += 1
        else:
            llamado['(dentro, sin cruzar)'] += 1
        return c

    M.BallSim._resolver_suelo = suelo
    M.referee.Referee.arbitrar = arbitrar

    for sem in range(6):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        for f in range(60 * 60 * 4):
            p.update(dt)

    M.BallSim._resolver_suelo = orig_suelo
    M.referee.Referee.arbitrar = orig_arb

    print(f'rebotes dentro de la pista: {dentro}')
    print(f'rebotes FUERA de la pista : {fuera} '
          f'({100 * fuera / max(1, dentro + fuera):.1f}%)')
    print(f'  por lateral: {cajas["fuera lateral"]}')
    print(f'  por fondo  : {cajas["fuera fondo"]}')
    print()
    print('=== que responde arbitrar() ===')
    for k, v in llamado.most_common():
        print(f'  {v:6d}  {k}')


if __name__ == '__main__':
    main()
