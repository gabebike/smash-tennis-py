"""Que paso en los 60 s del test 8: por que no se decidio ningun punto."""
from __future__ import annotations

import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim.match import Partido, Estado

p = Partido(n_humanos=1, dobles=True, court_key='hard', chars=[0, 8, 1, 9])
for j in p.jugadores:
    j.humano = False
p.preparar_saque()
hist = []
for i in range(3600):
    p.update(1 / 60)
    e = str(p.estado)
    if not hist or hist[-1][0] != e:
        hist.append((e, i, p.ref.call))

print("cambios de estado:")
for e, i, c in hist[:40]:
    print(f"  f{i:5d}  {e:12s} call={c}")
print(f"... total {len(hist)}")
print(f"\npuntos: {len(p.log)}   golpes_totales: {p.golpes_totales}  "
      f"rally={p.rally:.3f}")
print(f"estado final: {p.estado}  pelota: x={p.ball.ball.x:.2f} "
      f"y={p.ball.ball.y:.2f} z={p.ball.ball.z:.2f} vy={p.ball.ball.vy:.1f} "
      f"alive={p.ball.alive} bounces={p.ball.bounces} "
      f"in_play={p.ball.in_play}")
print(f"ultimas llamadas: {p.log[-5:]}")
# quien tiene la pelota / puede golpear
for j in p.jugadores:
    print(f"  j{j.idx} lado={j.lado} z={j.z:.2f} x={j.x:.2f} "
          f"sacando={j.sacando} puede_golpear={j.puede_golpear} "
          f"sw={j.swing_t:.2f}")
