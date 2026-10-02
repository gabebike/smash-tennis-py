"""
diag_estado.py - Ver por que el partido no arranca.

El diagnostico anterior dio 0 golpes y 0 puntos en 4 partidos completos: la
maquina de estados se queda atascada. Aqui se imprime la traza de estados.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M


def main():
    dt = 1 / 60
    p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=99, semilla=1234)
    print('estado inicial:', p.estado)
    print('serve_index   :', p.serve_index)
    print('jugadores     :')
    for j in p.jugadores:
        print(f'   idx={j.idx} lado={j.lado} equipo={j.equipo} '
              f'x={j.x:.2f} z={j.z:.2f} humano={j.humano} vel={j.vel:.2f}')
    print()

    cambios = []
    anterior = p.estado
    contador = Counter()
    for f in range(60 * 200):
        p.update(dt)
        contador[p.estado] += 1
        if p.estado != anterior:
            cambios.append((f, anterior, p.estado))
            anterior = p.estado
        if len(cambios) > 25:
            break

    print('=== cambios de estado (primeros 25) ===')
    for f, a, b in cambios:
        print(f'  frame {f:6d}  {a} -> {b}')
    print()
    print('=== frames por estado ===')
    for k, v in contador.most_common():
        print(f'  {k}: {v}')
    print()
    b = p.ball.ball
    print('=== estado final ===')
    print(f'  estado={p.estado}  serve_index={p.serve_index}')
    print(f'  pelota x={b.x:.2f} y={b.y:.2f} z={b.z:.2f} '
          f'vx={b.vx:.2f} vy={b.vy:.2f} vz={b.vz:.2f} '
          f'alive={b.alive} in_play={b.in_play} bounces={b.bounces}')
    print(f'  ultimo_jugador={p.ultimo_jugador}  puntos='
          f'{[e.puntos_set for e in p.equipos]}')
    for j in p.jugadores:
        print(f'   idx={j.idx} x={j.x:.2f} z={j.z:.2f} en_saque={j.en_saque} '
              f'caido={j.caido:.2f} _serve_ready='
              f'{getattr(j, "_serve_ready", "?")}')
    print()
    print('=== log del partido ===')
    for l in p.log[:20]:
        print('  ' + l)


if __name__ == '__main__':
    main()
