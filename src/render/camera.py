"""
camera.py - Camara y proyeccion, IGUAL que la del original.

Lo que se ve en el emulador: vista desde detras del jugador de abajo, con la
red en horizontal y la pista en trapecio. OpenRetro etiqueta el juego como
"angle / behind".

LA PROYECCION NO ES INVENTADA, ESTA MEDIDA
===========================================
La version anterior usaba una escala falsa: e = 1 - 0.48*t y el ancho
pasaba de w_near a 0.52*w_near, o sea un 48% de estrechamiento entre la
linea de fondo cercana y la lejana. La del original es un 14%: se midieron
las verticales de la pista en 41 frames (romtools/lineas.py) y salen
rectas con pendiente de 0.100 px por fila.

Ademas la original usa UNA PERSPECTIVA de verdad en el eje vertical y una
escala casi lineal en el horizontal, que es lo que hace que la pista se vea
tan aplastada (la captura de 256x224 ocupa 194 px de ancho y 159 de alto
para 10.97 x 23.77 m: 3.8 veces mas pixeles por metro en horizontal que en
vertical).

Los tres parametros salen de ajustar:

    y(z) = y_horizonte + C / (u_red - z)

con la linea de fondo lejana en y=50, la RED en y=105 (la linea blanca de
ancho completo) y la cercana en y=209:

    y_horizonte = -128.4 px      C = 9000 px*m      u_red = 38.56 m

La escala horizontal es aparte, porque NO sigue la misma perspectiva. Con la
profundidad deducida de la vertical, las medidas dan 23.45 px/m en el fondo
lejano y 26.80 en el cercano: 14% mas, frente al 72% que daria la
perspectiva real. Ajuste lineal:

    px_por_m(z) = 25.20 + 0.1537*z

Comprobacion independiente: en la red (z=0) predice 25.20 px/m, o sea
laterales en x=23.8 y 231.2 de 256. MEDIDO en y=100..108: x=26 y 228.

En 256x224 eso deja la pista de 194 a 221 px de ancho y de 50 a 209 px de
alto, que es justo lo que se ve en las capturas del emulador. Esta clase
reproduce esa proyeccion escalada a cualquier ventana.
"""

from __future__ import annotations

import math

from ..sim import court

# --- parametros medidos del original (romtools/camara_orig.py) ---------------
_C_VERT = 9000.0           # px*m
_U_RED = 38.56             # m de la camara a la red
_Y_HORIZONTE = -128.4      # px

_Y_FAR = 50.0              # linea de fondo lejana, de 224
_Y_NEAR = 209.0            # linea de fondo cercana, de 224
_REF_W = 256               # ancho de referencia
_REF_H = 224               # alto de referencia

_PX_M_RED = 25.20          # px por metro en la red, de 256
_PX_M_PEND = 0.1537

# fraccion del ancho de pantalla que ocupa el semiancho en la red
# Semiancho de las lineas de SIMPLES en metros (court.SINGLES_HALF_W). En el
# original, esas son las verticales medidas; la de dobles queda a 5.485 m, que
# en la red son 138 px de 256, o sea justo el ancho de la pantalla.
_SEM_M = 4.115
_SEMANCHO_FRAC = (_PX_M_RED * _SEM_M) / _REF_W     # 0.4052


class Camera:
    """Proyeccion del original escalada a la ventana actual."""

    def __init__(self, w: int, h: int, margen_sup: float = 0.222,
                 margen_inf: float = 0.067):
        self.w = w
        self.h = h
        self.margen_sup = margen_sup
        self.margen_inf = margen_inf
        self.calc()

    # ------------------------------------------------------------------
    def calc(self):
        mx = int(self.w * 0.03)
        self.rect = (mx, 0, self.w - 2 * mx, self.h)
        self.cx = self.rect[0] + self.rect[2] // 2
        # las dos lineas de fondo, con los margenes de la ventana
        self.y_far = int(self.h * self.margen_sup)
        self.y_near = int(self.h * (1.0 - self.margen_inf))
        # semiancho en pixeles en la red
        self.sem_red = self.rect[2] * _SEMANCHO_FRAC

    # ------------------------------------------------------------------
    @staticmethod
    def _t_original(z: float) -> float:
        """z normalizado en la proyeccion del original: 0 en el fondo
        lejano, 1 en el cercano. Reproduce la perspectiva real."""
        y = _Y_HORIZONTE + _C_VERT / (_U_RED - z)
        return (y - _Y_FAR) / (_Y_NEAR - _Y_FAR)

    @classmethod
    def _y_original(cls, z: float) -> float:
        return _Y_HORIZONTE + _C_VERT / (_U_RED - z)

    # ------------------------------------------------------------------
    def y_de_z(self, z: float) -> int:
        t = max(-0.25, min(1.35, self._t_original(z)))
        return int(self.y_far + (self.y_near - self.y_far) * t)

    def z_de_y(self, y: float) -> float:
        t = (y - self.y_far) / max(1, self.y_near - self.y_far)
        t = max(-0.25, min(1.35, t))
        y_orig = _Y_FAR + t * (_Y_NEAR - _Y_FAR)
        return _U_RED - _C_VERT / (y_orig - _Y_HORIZONTE)

    def escala_x(self, z: float) -> float:
        """Pixeles por metro en horizontal a esa profundidad.

        Escala lineal comprimida, no la perspectiva: es lo que hace que el
        original se vea aplastado y lo que hacia que el clon se viera
        estirado.
        """
        rel = (_PX_M_RED + _PX_M_PEND * z) / _PX_M_RED
        return self.sem_red / _SEM_M * rel

    # ------------------------------------------------------------------
    def proyectar(self, x: float, z: float) -> tuple[int, int, float]:
        """(sx, sy, escala) para un punto del suelo."""
        sy = self.y_de_z(z)
        e = self.escala_x(z)
        sx = int(self.cx + x * e)
        return sx, sy, e

    def proyectar_y(self, x: float, z: float, altura: float
                    ) -> tuple[int, int, float]:
        """Igual pero con altura en metros (sube en pantalla).

        La altura se escala con la EJE VERTICAL real de la proyeccion, no con
        la horizontal: como el original tiene 3.8 veces mas px/m en
        horizontal, usar la horizontal ahi haria que los jugadores fuesen
        cuatro veces mas altos de lo que son.
        """
        sx, sy, e = self.proyectar(x, z)
        px_m_v = self.px_m_vertical(z)
        px = int(altura * px_m_v)
        return sx, sy - px, e

    def px_m_vertical(self, z: float) -> float:
        """Pixeles por metro en el eje de altura, a la profundidad z."""
        y0 = self._y_original(z)
        y1 = self._y_original(z - 1.0)
        return abs(y1 - y0) * (self.y_near - self.y_far) / (_Y_NEAR - _Y_FAR)

    # ------------------------------------------------------------------
    def y_red(self) -> int:
        return self.y_de_z(0.0)

    def ancho_red(self) -> float:
        return self.escala_x(0.0) * court.DOUBLES_HALF_W * 2

    def rect_pista(self) -> tuple[int, int, int, int]:
        """(x0, y0, x1, y1) del trapecio de la pista."""
        sem_far = self.escala_x(-court.BASELINE_HALF) * court.DOUBLES_HALF_W
        sem_near = self.escala_x(court.BASELINE_HALF) * court.DOUBLES_HALF_W
        return (int(self.cx - sem_near), int(self.y_far),
                int(self.cx + sem_near), int(self.y_near))