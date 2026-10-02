"""
diag_ia.py - Instrumento de diagnostico de la IA y del arbitro.

Medir sin instrumentar de mas: se cuentan los golpes acumulados en el momento
en que se prepara CADA saque (preparar_saque se llama una vez por punto), que
es un punto de corte inequivoco. Antes contando en _al_rebotar salian
números que no cuadraban con el marcador, porque _al_rebotar se sigue
llamando con el punto ya cerrado.
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M
from src.sim import player as P


def jugar(n_partidos=6, dt=1 / 60, max_frames=60 * 60 * 6):
    golpes_por_punto = []
    causas = Counter()
    golpes = [0]
    stats = Counter()

    orig_golpear = M.Partido.golpear
    orig_preparar = M.Partido.preparar_saque
    orig_posicionar = P.Player.ai_posicionar

    def golpear_instr(self, jugador, boton, direccion, **kw):
        r = orig_golpear(self, jugador, boton, direccion, **kw)
        if r is not None:
            golpes[0] += 1
        return r

    def preparar_instr(self):
        # corte limpio: aqui termina el punto anterior
        if golpes[0] > 0 or not golpes_por_punto:
            golpes_por_punto.append(golpes[0])
        golpes[0] = 0
        return orig_preparar(self)

    def posicionar_instr(self, dt, partido, b):
        # solo con la pelota claramente dentro del campo del jugador y a
        # altura golpeable: es cuando tiene que estar encima
        if b.z * self.lado > 1.2 and 0.0 <= b.y <= 1.8:
            stats['n'] += 1
            d = ((b.x - self.x) ** 2 + (b.z - self.z) ** 2) ** 0.5
            stats['dist'] += d
            if d < 1.0:
                stats['cerca'] += 1
            if d < 2.2:
                stats['alcanzable'] += 1
        return orig_posicionar(self, dt, partido, b)

    M.Partido.golpear = golpear_instr
    M.Partido.preparar_saque = preparar_instr
    P.Player.ai_posicionar = posicionar_instr

    marcadores = []
    for sem in range(n_partidos):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        f = 0
        while f < max_frames and p.ganador is None:
            p.update(dt)
            f += 1
        marcadores.append(tuple(e.puntos_set for e in p.equipos))
        for l in p.log:
            if ' -> ' in l:
                causas['llamada: ' + l.split(' -> ')[0]] += 1
            else:
                causas['doble rebote'] += 1

    M.Partido.golpear = orig_golpear
    M.Partido.preparar_saque = orig_preparar
    P.Player.ai_posicionar = orig_posicionar

    print(f'partidos: {n_partidos}')
    print(f'marcadores: {marcadores}')
    print(f'puntos totales en el log: {sum(causas.values())}')
    print()
    print('=== por que terminan los puntos ===')
    tot = max(1, sum(causas.values()))
    for k, v in causas.most_common(12):
        print(f'  {v:5d}  ({100*v/tot:4.1f}%)  {k}')
    print()
    print('=== golpes por punto ===')
    g = [x for x in golpes_por_punto]
    if g:
        h = Counter(g)
        print(f'  n={len(g)}  media={sum(g)/len(g):.2f}')
        for k in sorted(h):
            print(f'    {k:3d} golpes: {h[k]:5d} puntos  '
                  f'{"#" * max(1, int(50 * h[k] / max(h.values())))}')
    print()
    print('=== la IA con la pelota en SU campo y a altura golpeable ===')
    n = max(1, stats['n'])
    print(f'  frames relevantes: {stats["n"]}')
    print(f'  distancia media: {stats["dist"]/n:.2f} m')
    print(f'  a menos de 1.0 m: {100*stats["cerca"]/n:.1f}%')
    print(f'  a menos de 2.2 m (alcanzable): '
          f'{100*stats["alcanzable"]/n:.1f}%')


if __name__ == '__main__':
    jugar(int(sys.argv[1]) if len(sys.argv) > 1 else 6)
