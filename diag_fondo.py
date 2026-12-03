"""Diagnostico de los botes por FONDO y por LATERAL de landings_nosotros.

Imprime, para cada bote vivo fuera de pista: frame del golpe, familia del
golpe (si se puede), z_golpe, z_bote, alcance, t_vuelo y si el tope de
golpear() estaba por debajo (habria que haber recortado) o por encima
(el cap no llegaba: saque o pelota cruzada).

Sirve para decidir si los outs nuevos son el 0,3% del ROM (valido) o un
regreso del bug de "se va 20 m de fondo" (no valido).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import court as C

HIT = {"flag": False, "z": 0.0, "t": 0.0, "fam": "?"}
FUERA = []          # (z_golpe, z_bote, t_vuelo, familia)
VIVOS = 0

orig_golp = M.Partido.golpear
orig_suelo = M.BallSim._resolver_suelo


def golpear(self, jugador, boton, direccion, potencia_extra=1.0):
    r = orig_golp(self, jugador, boton, direccion, potencia_extra)
    HIT["flag"] = True
    HIT["z"] = self.ball.ball.z
    HIT["t"] = 0.0
    HIT["fam"] = self.ultimo_golpe.family if self.ultimo_golpe else "?"
    HIT["sacando"] = jugador.sacando
    HIT["_prof"] = getattr(jugador, "_prof_obj", None)
    return r


def suelo(self, b):
    n = len(self.events)
    r = orig_suelo(self, b)
    if len(self.events) > n and str(self.events[-1]).startswith("bounce"):
        if HIT["flag"]:
            global VIVOS
            VIVOS += 1
            if abs(b.x) > C.SINGLES_HALF_W or abs(b.z) > C.BASELINE_HALF:
                FUERA.append((HIT["z"], b.z, HIT["t"], HIT["fam"],
                              HIT.get("sacando", False), HIT.get("_prof"),
                              b.x))
        HIT["flag"] = False
    return r


M.Partido.golpear = golpear
M.BallSim._resolver_suelo = suelo


def main():
    for sem in range(6):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        for f in range(30000):
            p.update(1 / 60)
            HIT["t"] += 1 / 60

    print(f"vivos: {VIVOS}   fuera: {len(FUERA)} "
          f"({100 * len(FUERA) / max(1, VIVOS):.2f}%)")
    print("\n  z_golpe  z_bote  t_vuelo  alcance  familia        saque  prof")
    for zg, zb, t, fam, saca, prof, x in sorted(FUERA, key=lambda r: -abs(r[1])):
        print(f"  {zg:7.2f} {zb:7.2f}  {t:6.3f}  {abs(zb - zg):7.2f}  "
              f"{fam:12s}  {str(saca):5s}  {prof if prof is not None else '-'}")
    print(f"\n  (x de los botes fuera: "
          f"{', '.join(f'{x:.2f}' for *_o, x in sorted(FUERA, key=lambda r: -abs(r[1])))})")


if __name__ == "__main__":
    main()
