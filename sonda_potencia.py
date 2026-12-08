"""Sonda de la modulacion de potencia por direccion (humano).

Compara la velocidad de salida del mismo golpe con la cruceta neutral,
adelante y atras.  Debe dar 1,00 / 0,75 / 1,125 (o 1,25 en idx 8..19).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim.match import Partido          # noqa: E402


def main():
    print("== idx de fondo (8..11): atras debe dar 1,25")
    for nombre, signo in (('neutral', 0), ('adelante', -1), ('atras', 1)):
        p = Partido(n_humanos=1, dobles=False, court_key='hard',
                    chars=[0, 8, 1, 9])
        j = p.jugadores[0]
        j.humano = True
        j.sacando = False
        j.en_saque = False
        # fondo, lejos de la red: idx 8/9 (altura_rel 0, sin tras_red)
        j.z = 10.0 * float(j.lado)
        j.entrada_mz = signo * float(j.lado)
        b = p.ball.ball
        b.x = j.x
        b.z = j.z - 1.0 * float(j.lado)
        b.y = 1.0
        b.vx = 0.0
        b.vy = 0.0
        b.vz = 0.0
        idx = p.golpear(j, 'A', math.atan2(b.x - j.x, b.z - j.z))
        sp = math.hypot(b.vx, b.vz)
        print(f"  {nombre:8s} mz={j.entrada_mz:+.0f} idx={idx:2d} "
              f"vh={sp:7.3f} vz={b.vz:7.3f}")

    print()
    print("== idx de red (4..7): atras debe dar 1,125")
    for nombre, signo in (('neutral', 0), ('adelante', -1), ('atras', 1)):
        p = Partido(n_humanos=1, dobles=False, court_key='hard',
                    chars=[0, 8, 1, 9])
        j = p.jugadores[0]
        j.humano = True
        j.sacando = False
        j.en_saque = False
        j.z = 2.0 * float(j.lado)
        j.entrada_mz = signo * float(j.lado)
        b = p.ball.ball
        b.x = j.x
        b.z = j.z - 1.0 * float(j.lado)
        b.y = 1.0
        b.vx = 0.0
        b.vy = 0.0
        b.vz = 0.0
        idx = p.golpear(j, 'A', math.atan2(b.x - j.x, b.z - j.z))
        sp = math.hypot(b.vx, b.vz)
        print(f"  {nombre:8s} mz={j.entrada_mz:+.0f} idx={idx:2d} "
              f"vh={sp:7.3f} vz={b.vz:7.3f}")


if __name__ == '__main__':
    main()
