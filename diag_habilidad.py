"""
diag_habilidad.py - Gana quien saca, o gana quien juega mejor?

Lo que se quiere comprobar: que el resultado lo decida la habilidad y no el
sacar.

Midiendo con el mismo personaje en los dos lados (cero diferencia de
habilidad), gana el que saca el 96% de los puntos. En tenis real es del
55-60%. El sesgo era del saque.

Aqui se mide de dos formas distintas, que antes se confundian:
  * SAE_SACA: quien gana el punto es el equipo que saca ese punto
  * EQUIPO_0: quien gana el punto es el equipo 0 (que es lo que responde a
    "gana el que juega mejor")

Con personajes iguales, ambos tienen que dar ~50%. Con un equipo mas rapido
contra otro mas lento, EQUIPO_0 tiene que subir para el equipo rapido y bajar
si el lento es el que esta en el 0.

Cada repeticion usa una semilla distinta: con la misma, los 12 partidos eran
identicos (de ahi los valores exactos de 50.0% y 0.0% de una medicion
anterior).
"""
from __future__ import annotations

import sys

sys.path.insert(0, '.')
from src.sim.match import Partido, Estado
from src.sim import characters


def jugar(chars, frames=9000, semilla=7):
    """(puntos del equipo que saca, puntos del equipo 0, total)."""
    p = Partido(n_humanos=0, dobles=False, court_key='hard',
                chars=list(chars), semilla=semilla)
    saca_gana = 0
    eq0_gana = 0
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
            if g is not None:
                if g % 2 == eq_saca:
                    saca_gana += 1
                if g % 2 == 0:
                    eq0_gana += 1
        en_punto = ahora
    return saca_gana, eq0_gana, total


def medir(chars, n_rep=14, frames=9000):
    s = e0 = t = 0
    for rep in range(n_rep):
        a, b, c = jugar(chars, frames, 1000 + rep)
        s += a
        e0 += b
        t += c
    return (100 * s / max(1, t), 100 * e0 / max(1, t), t)


def main():
    print('=' * 78)
    print('A. Advantage del saque (personajes normales)')
    print(f'   {"partido":34s} {"saca":>7s} {"equipo0":>9s} {"pts":>6s}')
    for chars, nom in (([0, 8, 1, 9], 'AMY/BRIAN contra KIM/MATT'),
                       ([7, 14, 2, 10], 'NANCY/HIRO contra LISA/PHIL'),
                       ([5, 12, 6, 15], 'DEBBIE/MEYER contra COLETTE/STEVE')):
        a, b, t = medir(chars)
        print(f'   {nom:34s} {a:6.1f}% {b:8.1f}% {t:6d}')

    print()
    print('=' * 78)
    print('B. MISMO personaje en los dos lados')
    print('   Sin diferencia de habilidad: los dos numeros deben salir ~50%.')
    print(f'   {"personaje":34s} {"saca":>7s} {"equipo0":>9s} {"pts":>6s}')
    for c in (3, 11, 18):
        a, b, t = medir([c, c, c, c])
        print(f'   {characters.get(c).name + " en los dos lados":34s} '
              f'{a:6.1f}% {b:8.1f}% {t:6d}')

    print()
    print('=' * 78)
    print('C. Diferencia de habilidad')
    rapidos = sorted(range(20), key=lambda i: -characters.get(i).speed)[:2]
    lentos = sorted(range(20), key=lambda i: characters.get(i).speed)[:2]
    fuertes = sorted(range(20), key=lambda i: -characters.get(i).power)[:2]
    controles = sorted(range(20), key=lambda i: characters.get(i).speed)[8:10]
    print(f'   rapidos {[characters.get(i).name for i in rapidos]}   '
          f'lentos {[characters.get(i).name for i in lentos]}')
    print(f'   potentes {[characters.get(i).name for i in fuertes]}   '
          f'control {[characters.get(i).name for i in controles]}')
    print()
    print(f'   {"configuracion":40s} {"saca":>7s} {"equipo0":>9s} {"pts":>6s}')
    casos = (
        ([rapidos[0], 8, rapidos[1], lentos[0]], 'E0 rapidos  contra E1 lentos'),
        ([lentos[0], 8, lentos[1], rapidos[0]], 'E0 lentos   contra E1 rapidos'),
        ([fuertes[0], 8, fuertes[1], controles[0]], 'E0 potentes contra E1 control'),
        ([controles[0], 8, controles[1], fuertes[0]], 'E0 control contra E1 potentes'),
    )
    for chars, nom in casos:
        a, b, t = medir(chars)
        print(f'   {nom:40s} {a:6.1f}% {b:8.1f}% {t:6d}')

    print()
    print('=' * 78)
    print('LECTURA')
    print('   En B, los dos numeros cerca del 50% = no hay ventaja del saque.')
    print('   En C, si el equipo rapido saca "equipo0" alto y el lento bajo,')
    print('   la habilidad manda. Si ambos se quedan en 50%, la diferencia')
    print('   de personaje no esta influyendo en nada.')


if __name__ == '__main__':
    main()