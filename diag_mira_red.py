"""DIAGNOSTICO: la devolucion de la semilla 1 se va contra la red."""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

import math
from src.sim import match as M
from src.sim import player as PL
from src.sim import court as C

SEM = 1
OBJ = (0.0, -7.0)

p = M.Partido(n_humanos=0, dobles=False, court_key='hard',
              sets_a_ganar=2, semilla=1000 + SEM)
j = p.get(0)
b = p.ball.ball
for _ in range(6000):
    p.update(1 / 60)
    if (p.estado == M.Estado.RALLY
            and (b.vz * float(j.lado)) > 0.2
            and not j.sacando and not j.en_saque
            and j.swing_t <= 0 and j.caido <= 0 and j.dive_t <= 0
            and j.puede_alcanzar(b.x, b.z, b.y)
            and PL.ALT_MIN_CONTACTO <= b.y <= 1.75):
        break

j.humano = True
while not j.intentar_golpe(p, 'A', -999.0, 1.0, OBJ):
    p.update(1 / 60)

print(f'golpe en ({b.x:+.3f}, y={b.y:.3f}, {b.z:+.3f})')
print(f'  v = ({b.vx:+.2f}, {b.vy:+.2f}, {b.vz:+.2f})  |v|={b.speed():.2f}')
sh = p.ultimo_golpe
print(f'  alc_obj={j._alcance_obj:.3f}  prof_obj={j._prof_obj}  '
      f'ultimo={getattr(sh, "name", None) or getattr(sh, "nombre", None) or sh}')

# altura en el plano de la red (z = 0), sin mas fuerzas que la gravedad
g = C.G_JUEGO
if b.vz != 0:
    t_red = -b.z / b.vz
    y_red = b.y + b.vy * t_red - 0.5 * g * t_red * t_red
    x_red = b.x + b.vx * t_red
    print(f'  prediccion: cruza z=0 en t={t_red:.3f} s, x={x_red:+.3f}, '
          f'y={y_red:.3f}  (red ahi: {C.net_top_at(x_red):.3f})')

# y el punto donde deberia botar
x0, z0 = b.x, b.z
n0 = b.bounces
for i in range(600):
    p.update(1 / 60)
    if b.bounces > n0 or p.estado == M.Estado.PUNTO:
        break
print(f'  bote en ({b.x:+.3f}, {b.z:+.3f}) tras {i} f, estado={p.estado}')
print(f'  eventos: {p.log[-3:]}')
