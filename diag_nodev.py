"""Por que la IA no falla: botes no devueltos y motivo.

Metodologia de romtools/ritmo_puntos.py aplicada a nuestra simulacion
(6 semillas x 30000 frames): un bote "no devuelto" es el ultimo bote de
un punto (no hubo golpe antes del siguiente bote).  Para esos botes
diagnostica por que la IA no golpeo:

  - distancia receptor<->bote en el momento del bote
  - altura de la pelota
  - la pelota venia hacia el jugador?
  - swing/caido/dive ocupados
  - podia alcanzarla (puede_alcanzar)?

Tambien la distribucion de esa distancia para los botes SI devueltos, para
ver el margen con el que la IA llega siempre.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import court as C
from src.sim import player as P

GOLPES = []         # indices de golpe (contador interno)
BOTES = []          # dict(i, x, z, y, d, lado)
HITN = {"n": 0}
NOD = []            # botes no devueltos (fin de punto)
PARTIDO = {"p": None}
ENDS = []           # (motivo, x, z, estado) de cada _gana/_falla
CAUSA = []          # motivo del fin de punto por cada bote visto

orig_golp = M.Partido.golpear
orig_suelo = M.BallSim._resolver_suelo
orig_gana = M.Partido._gana
orig_falla = M.Partido._falla


def gana(self, *a, **k):
    b = self.ball.ball if self.ball else None
    ENDS.append(("gana", a[1] if len(a) > 1 and not isinstance(a[1], (int, float)) else "",
                 b.x if b else 0, b.z if b else 0,
                 getattr(b, "terrain_mode", -1) if b else -1))
    return orig_gana(self, *a, **k)


def falla(self, *a, **k):
    b = self.ball.ball if self.ball else None
    ENDS.append(("falla", a[1] if len(a) > 1 and not isinstance(a[1], (int, float)) else "",
                 b.x if b else 0, b.z if b else 0,
                 getattr(b, "terrain_mode", -1) if b else -1))
    return orig_falla(self, *a, **k)


def golpear(self, *a, **k):
    r = orig_golp(self, *a, **k)
    PARTIDO["p"] = self
    HITN["n"] += 1
    GOLPES.append(HITN["n"])
    return r


def suelo(self, b):
    n = len(self.events)
    r = orig_suelo(self, b)
    if len(self.events) > n and str(self.events[-1]).startswith("bounce"):
        p = PARTIDO["p"]
        lado = 1 if b.z > 0 else -1
        rec = next((j for j in p.jugadores if j.lado == lado), None)
        d = math.hypot(b.x - rec.x, b.z - rec.z) if rec else -1.0
        BOTES.append({"g": HITN["n"], "x": b.x, "z": b.z, "y": b.y,
                      "d": d, "lado": lado,
                      "vx": b.vx, "vz": b.vz, "bounces": b.bounces,
                      "swing": rec.swing_t if rec else 0,
                      "caido": rec.caido if rec else 0,
                      "dive": rec.dive_t if rec else 0,
                      "tmode": getattr(b, "terrain_mode", -1),
                      "estado": str(getattr(p, "estado", "")),
                      "golpe_es_saque": (p.ultimo_jugador is None),
                      "ends": len(ENDS),
                      "fuera": (abs(b.x) > C.SINGLES_HALF_W
                                or b.z < -C.BASELINE_HALF or b.z > C.BASELINE_HALF),
                      "puede": (rec.puede_alcanzar(b.x, b.z, b.y)
                                if rec else False)})
    return r


M.Partido.golpear = golpear
M.BallSim._resolver_suelo = suelo
M.Partido._gana = gana
M.Partido._falla = falla


def main():
    for sem in range(6):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        for f in range(30000):
            p.update(1 / 60)

    # no devuelto: entre este bote y el siguiente NO hubo golpe
    for k in range(len(BOTES) - 1):
        if BOTES[k + 1]["g"] == BOTES[k]["g"]:
            NOD.append(BOTES[k])
    if BOTES and True:
        pass  # el ultimo bote de la ultima semilla se ignora

    n = len(BOTES)
    print(f"botes tras golpe: {n}   no devueltos: {len(NOD)} "
          f"({100 * len(NOD) / max(1, n - 6):.1f}%)  "
          f"(ROM: 80/656 = 12,2%)")

    # --- diagnostico de los no devueltos
    print("\nNO DEVUELTOS (fin de punto):")
    print("     d    y   bounces  swing  caido  dive  puede  viene")
    for b in NOD[:40]:
        viene = (b["vz"] * b["lado"]) > -0.5 or abs(b["vx"]) + abs(b["vz"]) < 8
        print(f"  {b['d']:5.2f} {b['y']:4.2f}    {b['bounces']:2d}     "
              f"{b['swing']:.2f}  {b['caido']:.2f} {b['dive']:.2f}   "
              f"{str(b['puede']):5s}  {str(viene)}")

    def pct(xs, ps):
        s = sorted(xs)
        return {q: round(s[min(len(s) - 1, int(q / 100 * len(s)))], 2)
                for q in ps}

    dev = [b for b in BOTES[1:-1] if b not in NOD]
    print(f"\n distancia receptor en el bote:")
    print(f"  devueltos (n={len(dev)}): "
          f"{pct([b['d'] for b in dev], (10, 25, 50, 75, 90, 99))}")
    print(f"  no devueltos (n={len(NOD)}): "
          f"{pct([b['d'] for b in NOD], (10, 50, 90))}")
    print(f"  no devueltos con puede_alcanzar=False: "
          f"{sum(1 for b in NOD if not b['puede'])}/{len(NOD)}")
    print(f"  no devueltos con swing ocupado: "
          f"{sum(1 for b in NOD if b['swing'] > 0)}/{len(NOD)}")
    print(f"  no devueltos con caido/dive: "
          f"{sum(1 for b in NOD if b['caido'] > 0 or b['dive'] > 0)}/{len(NOD)}")
    print(f"  no devueltos en 2do bote (bounces>=2): "
          f"{sum(1 for b in NOD if b['bounces'] >= 2)}/{len(NOD)}")

    # CLASIFICACION del fin de punto: el bote quedo fuera de pista? el fin
    # vino de una pared/charca del terreno nuevo? (los cambios de terrain en
    # ball.py/match.py pueden inflar este contador SIN fallo de la IA)
    print("\n  CLASIFICACION del fin tras el bote no devuelto:")
    clases = {}
    for b in NOD:
        fin = ENDS[b["ends"]] if b["ends"] < len(ENDS) else None
        if fin is None:
            k = "sin fin registrado"
        elif fin[1]:
            k = f"pared/terreno ({fin[1]} tmode={fin[4]})"
        elif b["fuera"]:
            k = "bote FUERA de pista"
        else:
            k = f"dentro de pista ({fin[0]} x={fin[2]:.1f} z={fin[3]:.1f})"
        clases[k] = clases.get(k, 0) + 1
    for k, v in sorted(clases.items(), key=lambda kv: -kv[1]):
        print(f"    {v:5d}  {k}")
    print(f"  botes no devueltos con (x,z) fuera de pista: "
          f"{sum(1 for b in NOD if b['fuera'])}/{len(NOD)}")
    print(f"  terrain_mode != 0 en el bote: "
          f"{sum(1 for b in NOD if b.get('tmode'))}/{len(NOD)}")

    # Desglose de los que caen fuera: fondo (z) o ancho (x), y en que estado.
    fuera = [b for b in NOD if b["fuera"]]
    if fuera:
        fz = [b["z"] for b in fuera]
        fx = [b["x"] for b in fuera]
        prof = [abs(b["z"]) - C.BASELINE_HALF for b in fuera]
        anch = [abs(b["x"]) - C.SINGLES_HALF_W for b in fuera]
        print(f"\n  FUERA de pista (n={len(fuera)}):")
        print(f"    z: {pct(fz, (5, 50, 95))}   x: {pct(fx, (5, 50, 95))}")
        print(f"    exceso sobre fondo: {pct(prof, (5, 50, 95))} m   "
              f"exceso lateral: {pct(anch, (5, 50, 95))} m")
        print(f"    fondo (z fuera de linea): "
              f"{sum(1 for b in fuera if abs(b['z']) > C.BASELINE_HALF)}/{len(fuera)}   "
              f"lateral: "
              f"{sum(1 for b in fuera if abs(b['x']) > C.SINGLES_HALF_W)}/{len(fuera)}")
        est = {}
        for b in fuera:
            k = "SAQUE" if "SAQUE" in b["estado"] else b["estado"]
            est[k] = est.get(k, 0) + 1
        print(f"    por estado: {est}")
        print(f"    primer bote del punto (bounces<=1): "
              f"{sum(1 for b in fuera if b['bounces'] <= 1)}/{len(fuera)}")
        print(f"    muestra (x, z, y): "
              f"{[(round(b['x'],1), round(b['z'],1), round(b['y'],2)) for b in fuera[:12]]}")


if __name__ == "__main__":
    main()
