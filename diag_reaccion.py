"""Barrido de REACCION_IA_S contra la tasa de botes no devueltos del ROM.

El ROM no devuelve el 12,2% de los botes (romtools/ritmo_puntos.py, traza3:
80/656).  Aqui se mide la misma magnitud en nuestra simulacion para varios
valores del tiempo de reaccion de la IA, con la metodologia de diag_nodev.py
(6 semillas x N frames): un bote "no devuelto" es el ultimo bote de un punto.

Uso:  python diag_reaccion.py [semillas] [frames]
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import player as P

BOTES = []
HITN = {"n": 0}
PARTIDO = {"p": None}

orig_golp = M.Partido.golpear
orig_suelo = M.BallSim._resolver_suelo


def golpear(self, *a, **k):
    r = orig_golp(self, *a, **k)
    PARTIDO["p"] = self
    HITN["n"] += 1
    return r


def suelo(self, b):
    n = len(self.events)
    r = orig_suelo(self, b)
    if len(self.events) > n and str(self.events[-1]).startswith("bounce"):
        BOTES.append(HITN["n"])
    return r


M.Partido.golpear = golpear
M.BallSim._resolver_suelo = suelo


def tasa(semillas: int, frames: int) -> tuple[float, int, int]:
    BOTES.clear()
    HITN["n"] = 0
    for sem in range(semillas):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        for _ in range(frames):
            p.update(1 / 60)
    nod = sum(1 for k in range(len(BOTES) - 1)
              if BOTES[k + 1] == BOTES[k])
    n = len(BOTES)
    return 100.0 * nod / max(1, n - semillas), nod, n


def main():
    semillas = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    frames = int(sys.argv[2]) if len(sys.argv) > 2 else 30000
    vals = ([float(v) for v in sys.argv[3:]]
            or [0.25, 0.35, 0.45, 0.55, 0.65, 0.80, 1.00])
    print(f"semillas={semillas} frames={frames}   ROM: 12,2% (80/656)")
    print("  reaccion   no_dev   botes    tasa")
    for r in vals:
        P.REACCION_IA_S = r
        tasa_r, nod, n = tasa(semillas, frames)
        marca = "  <-- ROM" if 9.0 <= tasa_r <= 15.0 else ""
        print(f"   {r:4.2f} s   {nod:5d}  {n:6d}   {tasa_r:5.1f}%{marca}")


if __name__ == "__main__":
    main()
