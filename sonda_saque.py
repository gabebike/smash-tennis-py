"""Sonda del saque: seleccion ROM ($8CEB) y aterrizaje del clon.

Dos partes:

1. SELECCION ROM.  Reproduce $01:8CEB con la altura $10, la profundidad
   $102F y el boton $108E (0=A, 1=B, 2=X, 3=Y) y $1094&0x30 (L/R), y
   $01:B19D con la tabla $B207.  Se compara con los valores leidos del
   desensamblado; si algo no cuadra, falla.

2. ATERRIZAJE DEL CLON.  Lanza el toss humano y golpea a varias alturas
   con A/B/X/Y.  Imprime donde bota por primera vez y si cae dentro del
   cuadro de saque.  Sirve para ver el efecto de la altura sobre la
   longitud antes y despues de tocar el modelo.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import court, shots               # noqa: E402
from src.sim.match import Partido              # noqa: E402


# ----------------------------------------------------------------------
# 1) SELECCION ROM
# ----------------------------------------------------------------------
def comprobar_seleccion() -> int:
    fallos = 0

    def chk(nombre, got, exp):
        nonlocal fallos
        ok = got == exp
        if not ok:
            fallos += 1
        print(f"  {'OK ' if ok else 'MAL'} {nombre:44s} got={got:3d} exp={exp:3d}")

    print("== $8CEB: altura >= 0x23 (contacto alto) ==")
    chk("A sin L/R", shots.registro_saque(0x23, 0x0154, 0, False), 0x3C)
    chk("B sin L/R", shots.registro_saque(0x23, 0x0154, 1, False), 0x3E)
    chk("X sin L/R", shots.registro_saque(0x23, 0x0154, 2, False), 0x3C)
    chk("Y sin L/R", shots.registro_saque(0x23, 0x0154, 3, False), 0x3E)
    chk("A con L/R", shots.registro_saque(0x23, 0x0154, 0, True), 0x40)
    chk("B con L/R", shots.registro_saque(0x23, 0x0154, 1, True), 0x42)

    print("== $8CEB: altura < 0x23, zonas por $102F ==")
    # fuera de [D0,128) -> zona 0
    chk("A prof=0xCF zona 0", shots.registro_saque(0x10, 0x00CF, 0, False), 0x00)
    chk("B prof=0x128 zona 0", shots.registro_saque(0x10, 0x0128, 1, False), 0x02)
    # borde [D0,D8) -> zona 4
    chk("A prof=0xD0 zona 4", shots.registro_saque(0x10, 0x00D0, 0, False), 0x08)
    chk("B prof=0xD7 zona 4", shots.registro_saque(0x10, 0x00D7, 1, False), 0x0A)
    chk("X prof=0x11C zona 4", shots.registro_saque(0x10, 0x011C, 2, False), 0x0C)
    # centro [D8,11C): altura < 0E -> zona C
    chk("A prof=0xD8 alt=0D zona C", shots.registro_saque(0x0D, 0x00D8, 0, False), 0x18)
    chk("B prof=0xD8 alt=0D zona C", shots.registro_saque(0x0D, 0x00D8, 1, False), 0x1A)
    # centro con altura >= 0E -> zona 10
    chk("A prof=0xD8 alt=0E zona 10", shots.registro_saque(0x0E, 0x00D8, 0, False), 0x20)
    chk("B prof=0xD8 alt=0E zona 10", shots.registro_saque(0x0E, 0x00D8, 1, False), 0x22)
    chk("X prof=0xD8 alt=0E zona 10", shots.registro_saque(0x0E, 0x00D8, 2, False), 0x24)
    chk("Y prof=0xD8 alt=0E zona 10", shots.registro_saque(0x0E, 0x00D8, 3, False), 0x26)

    print("== $B19D: objetivo $10D0 = ($142B>>2) - 0x40 + $B207[grupo] ==")
    # Grupos 0..3 (paridad 0, individual, $1084=0, dir 0..3)
    esperado = [(0, 0x00F0), (1, 0x013C), (2, 0x00C4), (3, 0x0110),
                (4, 0x00F0), (5, 0x0148), (6, 0x00B8), (7, 0x0110),
                (8, 0x00F0), (9, 0x0158), (10, 0x00A8), (11, 0x0110),
                (12, 0x00F0), (13, 0x0166), (14, 0x009A), (15, 0x0110),
                (16, 0x00F0), (17, 0x0130), (18, 0x00D0), (19, 0x0110),
                (20, 0x00F0), (21, 0x0142), (22, 0x00BE), (23, 0x0110),
                (24, 0x00F0), (25, 0x014C), (26, 0x00B4), (27, 0x0110),
                (28, 0x00F0), (29, 0x015A), (30, 0x00A6), (31, 0x0110)]
    for g, base in esperado:
        got = shots.objetivo_saque_x(0x0154, g)   # (0x154>>2)-0x40 = 0x15
        chk(f"grupo {g:2d}", got, 0x15 + base)
    print(f"  fallos seleccion: {fallos}")
    return fallos


# ----------------------------------------------------------------------
# 2) ATERRIZAJE DEL CLON
# ----------------------------------------------------------------------
def aterrizaje(boton: str, altura_obj: float, mx: float = 0.0) -> tuple:
    p = Partido(n_humanos=1, dobles=False, court_key='hard',
                chars=[0, 8, 1, 9], semilla=7)
    j = p.jugadores[0]
    j.humano = True
    p.preparar_saque()
    p.lanzar_toss(j)
    # integrar el toss hasta la altura pedida (tambien vale subiendo: la
    # altura del contacto es lo que manda, no que la pelota ya caiga).
    for _ in range(240):
        p.update(1 / 60)
        b = p.ball.ball
        if b.y >= altura_obj:
            break
    else:
        return None
    b = p.ball.ball
    target_x = -j.x * 0.70
    target_z = -j.z * 0.40
    dir_tiro = math.atan2(target_x - j.x, target_z - j.z)
    p.golpear(j, boton, dir_tiro)
    v0 = (b.vx, b.vy, b.vz)
    y0 = b.y
    for _ in range(600):
        p.update(1 / 60)
        if b.bounces > 0 or p.estado.name in ('PUNTO', 'ESPERA_SAQUE'):
            break
    dentro_x = abs(b.x) <= court.SINGLES_HALF_W
    dentro_z = -court.SERVICE_LINE <= b.z <= 0.0
    return (y0, v0, b.x, b.z, b.y, dentro_x and dentro_z,
            str(p.estado.name), p.faults)


def main() -> int:
    fallos = comprobar_seleccion()
    print()
    print("== ATERRIZAJE DEL CLON (humano, sin D-pad) ==")
    print("  boton altura  v0=(vx,vy,vz)          bote=(x,z)       cuadro estado")
    for boton in ('A', 'B', 'X', 'Y'):
        for h in (0.80, 1.50, 2.25, 2.85, 3.20):
            r = aterrizaje(boton, h)
            if r is None:
                print(f"  {boton} {h:5.2f}  no llego a esa altura")
                continue
            y0, v0, x, z, y, dentro, estado, faults = r
            print(f"  {boton} {y0:5.2f}  ({v0[0]:+6.2f},{v0[1]:+6.2f},{v0[2]:+6.2f})"
                  f"  ({x:+6.2f},{z:+6.2f})  {str(dentro):5s} {estado} f={faults}")
    print()
    print(f"FALLOS SELECCION: {fallos}")
    return 1 if fallos else 0


if __name__ == '__main__':
    raise SystemExit(main())
