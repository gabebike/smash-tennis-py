"""Nuestros aterrizajes con la MISMA metodologia que landings_rom.py:
  - vivo = primer bote tras un golpe (saques incluidos; dobles botes excluidos)
  - u = |x| / half_width (1 = linea lateral)
  - v = |z| / BASELINE_HALF (1 = linea de fondo)

Compara percentiles e histogramas con el ROM (n=577:
|u| p50 0,45 p90 0,60 p99 0,675 max 0,82 outs 0;
 v  p50 0,625 p90 0,875 >1 solo 0,3%).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import court as C

HIT = {"flag": False, "t": 0}
VIVOS = []          # (x, z, z_golpe, t_vuelo_s)
TODO = []           # todos los botes, para referencia

orig_golp = M.Partido.golpear
orig_suelo = M.BallSim._resolver_suelo


def golpear(self, *a, **k):
    r = orig_golp(self, *a, **k)
    HIT["flag"] = True
    HIT["z"] = self.ball.ball.z
    HIT["t"] = 0.0
    return r


def suelo(self, b):
    n = len(self.events)
    r = orig_suelo(self, b)
    if len(self.events) > n and str(self.events[-1]).startswith("bounce"):
        TODO.append((b.x, b.z))
        if HIT["flag"]:
            VIVOS.append((b.x, b.z, HIT.get("z", 0.0), HIT["t"]))
        HIT["flag"] = False
    return r


M.Partido.golpear = golpear
M.BallSim._resolver_suelo = suelo


def main():
    frames = 30000
    for sem in range(6):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        for f in range(frames):
            p.update(1 / 60)
            HIT["t"] += 1 / 60
        print(f"semilla {sem}: vivos {len(VIVOS)} totales {len(TODO)}")

    hw = C.SINGLES_HALF_W
    bh = C.BASELINE_HALF
    us = sorted(abs(v[0]) / hw for v in VIVOS)
    vs = sorted(abs(v[1]) / bh for v in VIVOS)
    out_lat = sum(1 for v in VIVOS if abs(v[0]) > hw)
    out_fon = sum(1 for v in VIVOS if abs(v[1]) > bh)
    n = len(us)
    print(f"\nN vivos = {n} (todos los botes {len(TODO)})")

    def pct(xs, ps):
        return {p: round(xs[min(len(xs) - 1, int(p / 100 * len(xs)))], 3)
                for p in ps}

    print(f"|u| percentiles: {pct(us, (50, 75, 90, 95, 99, 100))}")
    print(f"v   percentiles: {pct(vs, (5, 10, 25, 50, 75, 90, 95, 100))}")
    print(f"fuera por LATERAL: {out_lat} ({100*out_lat/n:.1f}%)   "
          f"por FONDO: {out_fon} ({100*out_fon/n:.1f}%)")
    print(f"v>0,95 (cerca del fondo): {sum(1 for v in vs if v > 0.95)} "
          f"({100*sum(1 for v in vs if v > 0.95)/n:.1f}%)")

    # --- como hitdepth_rom: z_golpe, alcance, t_vuelo, v_h
    zg = sorted(abs(v[2]) for v in VIVOS)
    alc = sorted(abs(v[1] - v[2]) for v in VIVOS)
    tv = sorted(v[3] for v in VIVOS if v[3] > 0)
    vh = sorted(abs(v[1] - v[2]) / v[3] for v in VIVOS if v[3] > 0)
    print("\n--- golpe -> bote (ROM: |z_golpe| p50 8,47 | alcance p50 15,48 | "
          "t p50 0,70 | v_h p50 21,5) ---")
    print(f"|z_golpe| m: {pct(zg, (5, 25, 50, 75, 95))}")
    print(f"alcance m  : {pct(alc, (5, 25, 50, 75, 95))}")
    print(f"t_vuelo s  : {pct(tv, (5, 25, 50, 75, 95))}")
    print(f"v_h m/s    : {pct(vh, (5, 25, 50, 75, 95))}")

    import collections
    h = collections.Counter(min(10, int(u * 10)) for u in us)
    print("\nhistograma |u| (tiras de 0,1) -- ROM entre parentesis:")
    rom = {0: 53, 1: 74, 2: 29, 3: 61, 4: 164, 5: 134, 6: 57, 7: 2, 8: 1, 9: 0, 10: 0}
    for k in range(11):
        c = h.get(k, 0)
        barra = "#" * (c // 10)
        print(f"  {k/10:.1f}-{(k+1)/10:.1f}: {c:4d} {barra}   (ROM {rom.get(k,0)})")

    print("\n=== RESUMEN vs ROM ===")
    print(f"  nosotros: LATERAL {100*out_lat/n:.1f}%  FONDO {100*out_fon/n:.1f}%")
    print("  ROM:      LATERAL 0.0%   FONDO 0.3%")


if __name__ == "__main__":
    main()
