"""De donde sale la forma del histograma |u| (bimodal vs unimodal del ROM).

Para cada bote vivo registra:
  - el objetivo que pidio _apuntar() (objetivo_x, prof)
  - el alcance real y la profundidad de bote
  - si la profundidad de bote cas con d_red + prof (tope aplicado) o sale
    mas alla (el guard de golpear() rechazo el recorte)
  - error lateral: bote.x vs objetivo_x

Con eso se ve si el pico de |u| < 0,3 son tiros recortados que llegan
cortados en X (el angulo se calculo contra un vuelo que no ocurrio) y si
el pico de |u| > 0,6 son tiros sin recorte que pasan de largo.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import player as P
from src.sim import court as C

ULTIMO = {}          # idx -> (objetivo_x, prof, r_nom)
HIT = {"flag": False, "t": 0.0, "z": 0.0, "x": 0.0, "dred": 0.0, "idx": -1}
FILAS = []           # (u, v, err_x, prof_esp, exceso_z, idx)

orig_apuntar = P.Player._apuntar
orig_golp = M.Partido.golpear
orig_suelo = M.BallSim._resolver_suelo


def _apuntar(self, partido, b):
    r = orig_apuntar(self, partido, b)
    ULTIMO[self.idx] = (getattr(self, "_objx", None),
                        getattr(self, "_prof_obj", None), r)
    return r


def golpear(self, jugador, boton, direccion, potencia_extra=1.0):
    # el objetivo lateral lo calculamos aqui a partir de la direccion que
    # salio de _apuntar (dx = tan(ang)*r_nom + x, con r_nom conocido)
    r = orig_golp(self, jugador, boton, direccion, potencia_extra)
    HIT["flag"] = True
    HIT["t"] = 0.0
    HIT["z"] = self.ball.ball.z
    HIT["x"] = self.ball.ball.x
    HIT["dred"] = abs(self.ball.ball.z)
    HIT["idx"] = jugador.idx
    HIT["dir"] = direccion
    HIT["sacando"] = jugador.sacando or jugador.en_saque
    HIT["prof"] = getattr(jugador, "_prof_obj", None)
    return r


def suelo(self, b):
    n = len(self.events)
    r = orig_suelo(self, b)
    if len(self.events) > n and str(self.events[-1]).startswith("bounce"):
        if HIT["flag"] and not HIT["sacando"]:
            # objetivo lateral: reconstruimos dx desde la direccion
            # (la misma formula de _apuntar) si tenemos prof
            prof = HIT["prof"]
            dred = HIT["dred"]
            if prof is not None:
                r_nom = max(8.0, dred + prof)
                # direccion = atan2(dx, -r_nom*lado) -> dx =
                # tan(dir)*(-r_nom*lado); el lado lo sabemos por el signo
                # de z del golpe
                lado = 1.0 if HIT["z"] > 0 else -1.0
                import math
                dx = math.tan(HIT["dir"]) * (-r_nom * lado)
                obj_x = HIT["x"] + dx
                prof_esp = dred + prof
                exceso = abs(b.z) - prof_esp
                FILAS.append((abs(b.x), abs(b.z) / C.BASELINE_HALF,
                              b.x - obj_x, prof_esp, exceso, HIT["idx"]))
        HIT["flag"] = False
    return r


P.Player._apuntar = _apuntar
M.Partido.golpear = golpear
M.BallSim._resolver_suelo = suelo


def main():
    for sem in range(6):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        for f in range(30000):
            p.update(1 / 60)
            HIT["t"] += 1 / 60

    n = len(FILAS)
    print(f"botes vivos sin saque: {n}")
    if not n:
        return
    # reparto por si el tope llego (exceso <= 0) o no
    tope = [f for f in FILAS if f[4] <= 0.05]
    sin = [f for f in FILAS if f[4] > 0.05]
    print(f"  tope aplicado (bote en d_red+prof): {len(tope)} "
          f"({100*len(tope)/n:.1f}%)")
    print(f"  sin tope (paso de prof):            {len(sin)} "
          f"({100*len(sin)/n:.1f}%)")

    def pct(vals, q):
        s = sorted(vals)
        return s[min(len(s) - 1, int(q * len(s)))]

    for nombre, grupo in (("TOPE", tope), ("SIN TOPE", sin)):
        if not grupo:
            continue
        us = [f[0] for f in grupo]
        errs = [f[2] for f in grupo]
        print(f"\n{nombre} n={len(grupo)}")
        print(f"  |u|   p50 {pct(us, .5):.3f}  p90 {pct(us, .9):.3f}  "
              f"max {max(us):.3f}")
        print(f"  err lateral (bote-obj)  p50 {pct(errs, .5):+.3f}  "
              f"p10 {pct(errs, .1):+.3f}  p90 {pct(errs, .9):+.3f}")
        # histograma |u| del grupo
        h = [0] * 10
        for u in us:
            h[min(9, int(u * 10))] += 1
        print("  hist |u|:", " ".join(f"{c:4d}" for c in h))


if __name__ == "__main__":
    main()
