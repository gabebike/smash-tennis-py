"""Por que la amortizacion no acaba nunca en buceo (tras AMORT_BUCEO).

Instrumenta _buceo_amortizado y bucear durante 2 semillas x 30000 f y
cuenta por que rama se va sin bucear, mas el ciclo completo del pend
(arm -> resuelto).
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import player as P

C = {"buceo_amort": 0, "buceo_amort_bucea": 0, "buceo_amort_golpea": 0,
     "ret_estado": 0, "ret_ocupado": 0, "ret_lejos": 0, "ret_altura": 0,
     "arm": 0, "arm_refresh": 0, "espera_ret": 0, "limpia_window": 0,
     "limpia_hit": 0, "bucear_calls": 0, "bucear_ok": 0}
MOTIVOS = []
CICLOS = []

orig_amort = P.Player._buceo_amortizado
orig_bucear = P.Player.bucear
orig_ig = P.Player.intentar_golpe


def bucear(self, *a, **k):
    C["buceo_amort"] = C["buceo_amort"]  # noop
    C["bucear_calls"] += 1
    antes = self.dive_t
    r = orig_bucear(self, *a, **k)
    if self.dive_t > antes:
        C["bucear_ok"] += 1
    return r


def amort(self, partido):
    C["buceo_amort"] += 1
    b = partido.ball.ball
    d = math.hypot(b.x - self.x, b.z - self.z)
    motivo = None
    if partido.estado.name != 'RALLY':
        motivo = 'estado'
        C["ret_estado"] += 1
    elif self.swing_t > 0 or self.caido > 0 or self.dive_t > 0:
        motivo = 'ocupado(swing=%.2f caido=%.2f dive=%.2f)' % (
            self.swing_t, self.caido, self.dive_t)
        C["ret_ocupado"] += 1
    elif d > P.ALCANCE_BUCEO + P.RADIO_CUERPO:
        motivo = 'lejos d=%.2f' % d
        C["ret_lejos"] += 1
    elif b.y < 0.20 or b.y > 1.45:
        motivo = 'altura y=%.2f d=%.2f' % (b.y, d)
        C["ret_altura"] += 1
    if motivo and len(MOTIVOS) < 40:
        MOTIVOS.append(motivo)
    if CICLOS and not CICLOS[-1].get("resuelto"):
        CICLOS[-1]["resuelto"] = True
        CICLOS[-1]["tipo"] = "amort" + ("" if motivo is None else ":" + motivo)
    antes = self.dive_t
    r = orig_amort(self, partido)
    if self.dive_t > antes:
        C["buceo_amort_bucea"] += 1
    return r


def ig(self, partido, boton, *a, **k):
    pend_antes = self.buceo_pend
    r = orig_ig(self, partido, boton, *a, **k)
    if not pend_antes and self.buceo_pend:
        C["arm"] += 1
        CICLOS.append({"t": partido.t if hasattr(partido, "t") else -1,
                       "resuelto": False})
    elif pend_antes and self.buceo_pend and r:
        C["espera_ret"] += 1
    if pend_antes and not self.buceo_pend:
        if r:
            C["limpia_hit"] += 1
        else:
            C["limpia_window"] += 1
        if CICLOS and not CICLOS[-1]["resuelto"]:
            CICLOS[-1]["resuelto"] = True
            CICLOS[-1]["tipo"] = "hit" if r else "window"
    return r


P.Player._buceo_amortizado = amort
P.Player.bucear = bucear
P.Player.intentar_golpe = ig


def main():
    for sem in range(2):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        for f in range(30000):
            p.update(1 / 60)

    print("=== AMORTIZACION: ciclo de vida del pend ===")
    for k, v in C.items():
        print("  %-22s %d" % (k, v))
    tipos = {}
    for c in CICLOS:
        t = c.get("tipo", "EN CURSO")
        tipos[t] = tipos.get(t, 0) + 1
    print("  ciclos por tipo:", tipos)
    print("\n=== motivos de _buceo_amortizado sin bucear (primeros 40) ===")
    for m in MOTIVOS:
        print("   ", m)


if __name__ == "__main__":
    main()

