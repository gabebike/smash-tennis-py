"""
camera.py - Camara y proyeccion.

Lo que se ve en el emulador: vista desde detras del jugador de abajo, con
la red en horizontal y la pista en trapecio (mas ancha cerca del jugador).
OpenRetro etiqueta el juego como "angle / behind".

La proyeccion es una escala falsa:  escala = f(z) con z>0 cerca del jugador.
"""

from __future__ import annotations

import math

from ..sim import court


class Camera:
    def __init__(self, w: int, h: int, offset_z: float = 3.0):
        self.w = w
        self.h = h
        self.offset_z = offset_z
        self.rect = (0, 0, w, h)
        self.ref = court.BASELINE_HALF
        self.calc()

    def calc(self):
        # banda util
        mx = int(self.w * 0.06)
        my = int(self.h * 0.10)
        self.rect = (mx, my, self.w - 2 * mx, self.h - 2 * my)
        self.cx = self.rect[0] + self.rect[2] // 2
        self.y_near = self.rect[1] + self.rect[3]
        self.y_far = self.rect[1]
        self.w_near = self.rect[2]
        self.w_far = int(self.rect[2] * 0.52)

    # ------------------------------------------------------------------
    def _t(self, z: float) -> float:
        """z normalizado: 0 en la red, 1 en la linea de fondo."""
        return (z + self.offset_z) / (self.ref + self.offset_z)

    def proyectar(self, x: float, z: float) -> tuple[int, int, float]:
        """(sx, sy, escala) para un punto del suelo."""
        t = max(0.0, min(1.25, self._t(z)))
        e = 1.0 - 0.48 * t          # escala lineal
        sy = int(self.y_near - (self.y_near - self.y_far) * t)
        ancho = int(self.w_near + (self.w_far - self.w_near) * t)
        sx = int(self.cx + (x / court.DOUBLES_HALF_W) * (ancho / 2))
        return sx, sy, e

    def proyectar_y(self, x: float, z: float, altura: float
                    ) -> tuple[int, int, float]:
        """Igual pero con altura en metros (sube en pantalla)."""
        sx, sy, e = self.proyectar(x, z)
        px = int(altura * self.h * 0.28 * e)
        return sx, sy - px, e

    # ------------------------------------------------------------------
    def y_red(self) -> int:
        return self.proyectar(0.0, 0.0)[1]

    def ancho_red(self) -> int:
        return self.proyectar(0.0, 0.0)[2] * self.w_near