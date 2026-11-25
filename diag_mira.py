"""DONDE ACABA LA DEVOLUCION DE UN HUMANO, SEGUN LO QUE PIDE EL MANDO.

Dos modos, para comparar:

  1. VIEJO (angulo): Main.gd calculaba
         dir_base = PI si lado > 0 else 0
         steer    = mx * 0.14
         dir_tiro = dir_base - steer * lado
     y pasaba ese angulo a intentar_golpe().  El resultado depende casi
     todo de donde esta parado el jugador (medido: de x=-0,63 a x=+4,28
     con mx de -1 a +1, y con mx=+1 ya sale |u|=1,04, fuera).

  2. NUEVO (objeto): el mando pasa un PUNTO DEL CAMPO contrario
     (intentar_golpe(..., obj=(x, z))) y sim/ calcula el angulo con
     apuntar_a() en el instante del golpe, con la profundidad elegida
     (prof = |z|, el tope de golpear()).  Aqui se mide el error contra
     el objetivo pedido.

Uso:  python diag_mira.py [semillas]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import court as C
from src.sim import player as PL

STEER_MX = 0.14          # la constante vieja de Main.gd
HW = C.SINGLES_HALF_W    # 4.115 m: media pista de singles

# objetivos: (x, z) en el campo contrario para el jugador 0 (lado +1)
OBJETIVOS = [
    ("centro 7,0 m     ", 0.0, -7.0),
    ("esq. der 7,0 m   ", HW, -7.0),
    ("esq. izq 7,0 m   ", -HW, -7.0),
    ("fondo 10,5 m     ", 0.0, -10.5),
    ("corto 4,2 m      ", 0.0, -4.2),
    ("fondo der 10,5 m ", HW, -10.5),
]


def devolucion(semilla: int, idx: int = 0, obj=None,
               mx: float = 0.0) -> dict | None:
    """Juega una devolucion y devuelve el primer bote posterior."""
    p = M.Partido(n_humanos=0, dobles=False, court_key='hard',
                  sets_a_ganar=2, semilla=semilla)
    j = p.get(idx)
    b = p.ball.ball

    oportunidad = False
    for _ in range(6000):
        p.update(1 / 60)
        if (p.estado == M.Estado.RALLY
                and (b.vz * float(j.lado)) > 0.2
                and not j.sacando and not j.en_saque
                and j.swing_t <= 0 and j.caido <= 0 and j.dive_t <= 0
                and j.puede_alcanzar(b.x, b.z, b.y)
                and PL.ALT_MIN_CONTACTO <= b.y <= 1.75):
            oportunidad = True
            break
        if p.estado == M.Estado.FIN_PARTIDO:
            return None
    if not oportunidad:
        return None

    j.humano = True                      # nadie lo mueve salvo nosotros

    if obj is None:                      # camino viejo: angulo con steer
        dir_base = math.pi if j.lado > 0 else 0.0
        dir_tiro = dir_base - mx * STEER_MX * float(j.lado)
        args = (p, 'A', dir_tiro, 1.0)
    else:                                # camino nuevo: punto objetivo
        args = (p, 'A', -999.0, 1.0, obj)

    golpeado = False
    for _ in range(120):
        if j.intentar_golpe(*args):
            golpeado = True
            break
        p.update(1 / 60)
        if p.estado != M.Estado.RALLY:
            return None
    if not golpeado:
        return None

    x_g, z_g = b.x, b.z
    botes_antes = b.bounces
    for _ in range(600):
        p.update(1 / 60)
        if b.bounces > botes_antes or p.estado == M.Estado.PUNTO:
            break

    entro = (b.z * float(-j.lado) > 0.0
             and abs(b.x) <= HW and abs(b.z) <= C.BASELINE_HALF)
    r = dict(x0=x_g, z0=z_g, x=b.x, z=b.z, u=abs(b.x) / HW, entro=entro,
             prof_obj=getattr(j, '_prof_obj', None))
    if obj is not None:
        r['err_x'] = b.x - obj[0]
        r['err_z'] = abs(b.z) - abs(obj[1])
    return r


def tabla_vieja(semillas: int) -> None:
    print(f"\n--- CAMINO VIEJO: angulo con steer = mx * {STEER_MX} ---")
    print(f"  {'mx':>5} {'bote.x':>7} {'bote.z':>7} {'|u|':>5} {'entra':>6}")
    for mx in (-1.0, -0.5, 0.0, 0.5, 1.0):
        rs = [r for s in range(semillas)
              if (r := devolucion(1000 + s, mx=mx)) is not None]
        if not rs:
            print(f"  {mx:>5}  sin devoluciones")
            continue
        n = len(rs)
        print(f"  {mx:>5} {sum(r['x'] for r in rs)/n:>7.2f} "
              f"{sum(abs(r['z']) for r in rs)/n:>7.2f} "
              f"{sum(r['u'] for r in rs)/n:>5.2f} "
              f"{100*sum(r['entro'] for r in rs)/n:>5.0f}%")


def tabla_nueva(semillas: int) -> None:
    print(f"\n--- CAMINO NUEVO: obj=(x, z) en el campo contrario ---")
    print(f"  {'objetivo':<18} {'n':>3} {'err.x':>7} {'err.z':>7} "
          f"{'|u|':>5} {'entra':>6}")
    for nom, ox, oz in OBJETIVOS:
        rs = [r for s in range(semillas)
              if (r := devolucion(1000 + s, obj=(ox, oz))) is not None]
        if not rs:
            print(f"  {nom} sin devoluciones")
            continue
        n = len(rs)
        ex = [r['err_x'] for r in rs]
        ez = [r['err_z'] for r in rs]
        print(f"  {nom} {n:>3} {sum(ex)/n:>+7.2f} {sum(ez)/n:>+7.2f} "
              f"{sum(r['u'] for r in rs)/n:>5.2f} "
              f"{100*sum(r['entro'] for r in rs)/n:>5.0f}%   "
              f"(err.x min {min(ex):+.2f} max {max(ex):+.2f})")


def main() -> None:
    semillas = int(sys.argv[1]) if len(sys.argv) > 1 else 6
    print(f"hw = {HW} m   semillas = {semillas}")
    tabla_vieja(semillas)
    tabla_nueva(semillas)


if __name__ == '__main__':
    main()
