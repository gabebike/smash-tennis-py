"""
diag_saque.py - Barrido del sesgo del saque.

Medido con 540 puntos (diag_habilidad.py): con el MISMO personaje en los dos
lados, o sea sin ninguna diferencia de habilidad, gana el que saca el 96% de
los puntos. En tenis real es del 55-60%. El resultado, entonces, no depende
de quien juegue mejor sino de quien saca, que esta mal.

La causa medida: el receptor tiene que devolver el saque a 0.55 m de altura,
recien rebotada y alejandose. Desde ahi la elevacion que hace falta para
pasar la red convierte la devolucion en un globo lento, y el servidor lo
recupera sin esfuerzo desde el fondo.

Aqui se cambia ALT_MIN_CONTACTO y se mide el sesgo en cada valor, para
elegir el numero en vez de suponerlo.
"""
from __future__ import annotations

import sys

sys.path.insert(0, '.')
from src.sim.match import Partido, Estado
from src.sim import player as P


def jugar(chars, frames=9000, semilla=7):
    p = Partido(n_humanos=0, dobles=False, court_key='hard',
                chars=list(chars), semilla=semilla)
    saca_gana = 0
    total = 0
    en_punto = p.estado == Estado.PUNTO
    n = 0
    while n < frames and p.ganador is None:
        eq_saca = p.serve_index % 2
        p.update(1 / 60)
        n += 1
        ahora = p.estado == Estado.PUNTO
        if ahora and not en_punto:
            total += 1
            g = p.punto_ganador
            if g is not None and g % 2 == eq_saca:
                saca_gana += 1
        en_punto = ahora
    return saca_gana, total


def medir(chars, n_rep, frames=9000):
    s = t = 0
    for rep in range(n_rep):
        a, b = jugar(chars, frames, 1000 + rep)
        s += a
        t += b
    return (100 * s / max(1, t), t)


def main():
    import src.sim.shots as S
    print('=' * 74)
    print('1. Sesgo del saque segun su velocidad')
    print('   Personaje IDENTICO en los dos lados, para que la habilidad no')
    print('   influya. En tenis real gana el que saca el 55-60%.')
    print()
    print('   El saque es el unico golpe que se pega desde 2.85 m de alto y')
    print('   12 m de fondo: todos los demas se dan a 0.55 m de altura. Por eso')
    print('   domina: no es que la devolucion sea mala, es que el saque tiene')
    print('   una posicion y una altura de contacto que no tiene nadie mas.')
    print()
    print(f'  {"v saque":>8s} {"sesgo":>9s} {"puntos":>8s}')
    for v in (34.0, 31.0, 28.0, 25.0, 22.0):
        S.VEL_SAQUE = v
        S.SHOTS = S._build()          # se reconstruye la tabla
        pc, t = medir([11, 11, 11, 11], 10)
        print(f'  {v:8.1f} {pc:8.1f}% {t:8d}')
    S.VEL_SAQUE = 34.0
    S.SHOTS = S._build()
    print()
    print('=' * 74)
    print('2. Con el valor elegido, se ve la diferencia de habilidad?')
    import src.sim.characters as C
    rapidos = sorted(range(20), key=lambda i: -C.get(i).speed)[:2]
    lentos = sorted(range(20), key=lambda i: C.get(i).speed)[:2]
    print(f'  rapidos {[C.get(i).name for i in rapidos]}  '
          f'lentos {[C.get(i).name for i in lentos]}')
    print()
    a, _ = medir([rapidos[0], 8, rapidos[1], lentos[0]], 10)
    b, _ = medir([lentos[0], 8, lentos[1], rapidos[0]], 10)
    print(f'  E0 rapidos saca {a:.1f}%    E0 lentos saca {b:.1f}%')
    print(f'  diferencia {abs(a - b):.1f} puntos: si es grande, la habilidad')
    print(f'  importa pero todavia manda el saque.')


if __name__ == '__main__':
    main()