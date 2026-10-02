"""
diag_puntos.py - Resumen por punto: cuantos golpes, de que tipo y por que
termina. Es el instrumento que hace falta para ver por que el rally es de 1.

No mira frames sueltos: agrupa por punto (transicion RALLY -> otro estado) y
dice que paso en cada uno.
"""
from __future__ import annotations

import sys
from collections import Counter

sys.path.insert(0, '.')
from src.sim.match import Partido, Estado
from src.sim import shots


def main(n_partidos=4, frames=9000):
    from src.sim.match import Partido as _P
    original = _P.golpear
    eventos = []

    def hooked(self, *a, **k):
        r = original(self, *a, **k)
        eventos.append((self.estado, a[0].idx if a else -1,
                        shots.shot(r).family, round(self.ball.ball.z, 1),
                        round(self.ball.ball.y, 2)))
        return r

    _P.golpear = hooked
    puntos = []
    try:
        for s in range(n_partidos):
            p = Partido(n_humanos=0, dobles=False, court_key='hard',
                        semilla=3000 + s)
            n = 0
            prev = p.estado
            while n < frames and p.ganador is None:
                # La transicion PUNTO->ESPERA_SAQUE ocurre DENTRO de update(),
                # asi que hay que mirar antes/despues. Si se mira al principio
                # del bucle, prev ya es ESPERA_SAQUE y nunca se limpia, y los
                # golpes se acumulan de todos los puntos (medido: 634 golpes
                # "por punto").
                antes = p.estado
                p.update(1 / 60)
                n += 1
                if antes == Estado.PUNTO and p.estado == Estado.ESPERA_SAQUE:
                    eventos.clear()
                if p.estado == Estado.PUNTO and antes != Estado.PUNTO:
                    b = p.ball.ball
                    puntos.append(dict(
                        n=len(eventos),
                        golpes=[(e[2], e[3], e[4]) for e in eventos],
                        motivo=(p.log[-1] if p.log else '?'),
                        fin=(round(b.x, 1), round(b.z, 1), b.bounces,
                             int(b.crossed_net))))
    finally:
        _P.golpear = original

    print(f'puntos: {len(puntos)}')
    if not puntos:
        return
    ns = sorted(p['n'] for p in puntos)
    print(f'golpes por punto: mediana {ns[len(ns) // 2]}  media '
          f'{sum(ns) / len(ns):.1f}  max {ns[-1]}')
    print()
    print('=== los 25 primeros puntos en detalle ===')
    for p in puntos[:25]:
        g = ' '.join(f'{fam[:6]}(z{z},y{y})' for fam, z, y in p['golpes'][:14])
        if len(p['golpes']) > 14:
            g += f' ... (+{len(p["golpes"]) - 14})'
        x, z, reb, cruz = p['fin']
        print(f'  {p["n"]:2d} golpes | {p["motivo"]:34s} | '
              f'fin ({x:5.1f},{z:6.1f}) reb={reb} cruz={cruz}')
        if g:
            print(f'      {g}')
    print()
    print('=== motivos de fin ===')
    for k, v in Counter(p['motivo'] for p in puntos).most_common():
        print(f'  {v:5d}  {k}')
    print()
    print('=== numero de golpes ===')
    for k, v in sorted(Counter(p['n'] for p in puntos).items()):
        print(f'  {k:3d} golpes: {v:5d} puntos '
              f'{"#" * min(50, v // 2)}')
    print()
    fam = Counter(f for p in puntos for f, _z, _y in p['golpes'])
    print('=== familias usadas ===')
    for k, v in fam.most_common():
        print(f'  {k:12s} {v:6d}')
    print()
    print('=== donde se golpea (z del contacto) ===')
    zs = [z for p in puntos for _f, z, _y in p['golpes']]
    zs.sort()
    if zs:
        print(f'  mediana {zs[len(zs) // 2]:6.1f} m   '
              f'min {zs[0]:6.1f}  max {zs[-1]:6.1f}')
        h = Counter(int(z // 2) * 2 for z in zs)
        for k in sorted(h):
            print(f'    {k:5d}..{k + 1:5d} m  {"#" * min(50, h[k] // 8):<50s} {h[k]}')


if __name__ == '__main__':
    main()