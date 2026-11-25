"""DIAGNOSTICO: por que diag_mira.py ve err.z tan grande en unos casos."""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

import diag_mira as D
from src.sim import match as M
from src.sim import player as PL
import math


def detallado(obj, semillas=8):
    for s in range(semillas):
        p = M.Partido(n_humanos=0, dobles=False, court_key='hard',
                      sets_a_ganar=2, semilla=1000 + s)
        j = p.get(0)
        b = p.ball.ball
        ok = False
        for _ in range(6000):
            p.update(1 / 60)
            if (p.estado == M.Estado.RALLY
                    and (b.vz * float(j.lado)) > 0.2
                    and not j.sacando and not j.en_saque
                    and j.swing_t <= 0 and j.caido <= 0 and j.dive_t <= 0
                    and j.puede_alcanzar(b.x, b.z, b.y)
                    and PL.ALT_MIN_CONTACTO <= b.y <= 1.75):
                ok = True
                break
        if not ok:
            print(f'  sem {s}: sin oportunidad')
            continue
        j.humano = True
        golpe = False
        for _ in range(120):
            if j.intentar_golpe(p, 'A', -999.0, 1.0, obj):
                golpe = True
                break
            p.update(1 / 60)
            if p.estado != M.Estado.RALLY:
                break
        if not golpe:
            print(f'  sem {s}: no golpeo (estado {p.estado})')
            continue
        x0, z0, alc = b.x, b.z, j._alcance_obj
        n0 = b.bounces
        salto = None
        for _ in range(600):
            p.update(1 / 60)
            if b.bounces > n0:
                salto = 'bote'
                break
            if p.estado == M.Estado.PUNTO:
                salto = 'punto'
                break
        viaje = math.hypot(b.x - x0, b.z - z0)
        lado_bote = 'propio' if b.z * float(j.lado) > 0 else 'contrario'
        print(f'  sem {s}: ({x0:+.2f},{z0:+.2f}) alc_obj={alc:.2f} '
              f'-> bote ({b.x:+.2f},{b.z:+.2f}) viaje={viaje:.2f} '
              f'errz={abs(b.z)-abs(obj[1]):+.2f} {salto} lado={lado_bote} '
              f'estado={p.estado}')


print('OBJ (0,-7):')
detallado((0.0, -7.0))
print('OBJ (4.115,-7):')
detallado((4.115, -7.0))
