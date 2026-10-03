"""
camera.py - Camara y proyeccion, CALIBRADAS con las cinco lineas medidas.

LA CORRECCION IMPORTANTE
========================
La version anterior usaba y_h=-128.4, C=9000, u_red=38.56. Esos numeros
venian de un ajuste de cuatro puntos de control a un pinhole, y el pinhole se
dio por bueno sin comprobarlo con las lineas que faltaban. Al comprobarlo con
las CINCO lineas de la pista, los valores viejos no encajan: la linea de
servicio lejana cae donde el modelo dice 80.8 px y la medida es 81, pero la
razon de profundidades sale mal.

La version nueva se ajusta a las cinco y da 0.43 px de error cuadratico medio.

MEDIDAS (emulador, 256x224, 1801 capturas)
=========================================
  z = -11.885 m  fondo lejano        y =  50
  z =  -6.40 m  servicio lejana     y =  81
  z =   0       BASE de la red      y = 120
  z =  +6.40 m  servicio cercana    y = 166
  z = +11.885 m  fondo cercano       y = 208

  OJO con la red: se dibuja como una BANDA de y=105 a y=120 (color (0,156,41)).
  y=105 es el borde superior; y=120, donde toca el suelo, es el z=0. Confundir
  los dos fue lo queARRY a dar por rota una camara que si funciona.

  Laterales, medidos fila a fila (simetria verificada, centro x=127.5):
  y=52  ->  x=31..224   separacion 194 px
  y=200 ->  x=16..239   separacion 224 px
  y   separacion(y) = 183.46 + 0.2027*y       (lineal: los laterales son rectas)

EL AJUSTE
=========
    y(z) = -611.45 + 81431/(111.23 - z)

  camara a 111.23 m de la red, horizonte en y=-611.5 px, error 0.43 px.

LA ANCHURA VA POR SEPARADO, Y HAY UN MOTIVO
============================================
Con la vertical, el mismo pinhole pediria que los laterales crecieran un 23.9%
de y=52 a y=200. Miden un 15.5%. No es un error de ajuste: los laterales se
han medido como rectas, una a una. El juego dibuja la anchura con su propia
escala, un 6.8% mas plana que la de profundidad. Por eso esta clase tiene DOS
escalas y no una.

LA ALTURA
=========
La red mide 0.914 m en el centro y ocupa 15 px: en z=0 hay 16.41 px por metro
de altura. Con eso, y con que la vertical del pinhole va de y=-611.5 (horizonte)
a y=120.65 (suelo en z=0), sale que la camara esta a

    H = 732.1 / 16.41 = 44.6 m de altura

que es un dato independiente de la anchura, porque sale de la banda de la red.
"""

from __future__ import annotations

import math

from ..sim import court

# --- vertical: el pinhole ajustado a las cinco lineas ------------------------
_U_RED = 111.23            # m de la camara a la red
_C_VERT = 81431.0          # px*m
_Y_HORIZONTE = -611.45     # px

# las cinco medidas, en px de una pantalla de 224 de alto
_REF_H = 224
_REF_W = 256
_Y_FAR = 50.0              # z = -11.885
_Y_NEAR = 208.0             # z = +11.885

# --- horizontal: los laterales, medidos como rectas --------------------------
_SEP_A = 183.46            # separacion(y) = _SEP_A + _SEP_B*y
_SEP_B = 0.2027
_ANCHO_REAL = 10.97        # m, dobles

# --- altura: de la banda de la red -------------------------------------------
_NET_ALTO = 0.914          # m
_NET_PX = 15.0             # la red ocupa y=105..120
_K_RED = _NET_PX / _NET_ALTO
_H_CAM = (_C_VERT / _U_RED) / _K_RED        # 44.6 m


def y_suelo_original(z: float) -> float:
    """Fila del suelo en la pantalla de referencia, para la profundidad z."""
    return _Y_HORIZONTE + _C_VERT / (_U_RED - z)


def z_de_y_original(y: float) -> float:
    return _U_RED - _C_VERT / (y - _Y_HORIZONTE)


def separacion_original(y: float) -> float:
    return _SEP_A + _SEP_B * y


def k_altura_original(z: float) -> float:
    """Pixeles por metro de ALTURA a la profundidad z (pantalla de referencia)."""
    return (y_suelo_original(z) - _Y_HORIZONTE) / _H_CAM


class Camera:
    """Proyeccion del original, escalada a la ventana actual.

    Se conservan los mismos nombres de metodo que antes, para no tocar el
    render: y_de_z, z_de_y, escala_x, proyectar, proyectar_y, px_m_vertical,
    y_red, ancho_red, rect_pista.
    """

    def __init__(self, w: int, h: int, margen_sup: float = 0.245,
                 margen_inf: float = 0.067):
        # margen_sup: en el original la pista empieza en y=50 de 224, o sea un
        # 22.3% de margen arriba, y ahi caben los 36 px del jugador que esta
        # detras de la linea de fondo. Con 0.208 el sprite se cortaba por la
        # cabeza en ventanas altas.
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
        self.y_far = int(self.h * self.margen_sup)
        self.y_near = int(self.h * (1.0 - self.margen_inf))
        # la escala de referencia que lleva de la pantalla de 224 a esta ventana
        self.ref_scale = (self.y_near - self.y_far) / (_Y_NEAR - _Y_FAR)
        # semiancho de las lineas de SIMPLES en pixeles, con la escala buena
        sem_red_m = court.SINGLES_HALF_W
        self.sem_red = sem_red_m * self._px_m_x_en_y(self._y_de_z0()) * self.w / _REF_W

    # ------------------------------------------------------------------
    @staticmethod
    def _y_original(z: float) -> float:
        return y_suelo_original(z)

    @staticmethod
    def _z_original(y: float) -> float:
        return z_de_y_original(y)

    def _y_de_z0(self) -> float:
        """Fila de z=0 en la pantalla de referencia."""
        return y_suelo_original(0.0)

    def _px_m_x_en_y(self, y_ref: float) -> float:
        """Pixeles por metro lateral, en la pantalla de referencia, fila y_ref."""
        return separacion_original(y_ref) / _ANCHO_REAL

    def _px_m_h_en_y(self, y_ref: float) -> float:
        """Pixeles por metro de altura, en la pantalla de referencia."""
        return k_altura_original(self._z_original(y_ref))

    # ------------------------------------------------------------------
    def y_de_z(self, z: float) -> int:
        """Fila en la ventana para la profundidad z (z=0 en la red)."""
        y_ref = y_suelo_original(z)
        t = (y_ref - _Y_FAR) / (_Y_NEAR - _Y_FAR)
        t = max(-0.25, min(1.35, t))
        return int(self.y_far + (self.y_near - self.y_far) * t)

    def z_de_y(self, y: float) -> float:
        """Profundidad z para la fila y de la ventana."""
        t = (y - self.y_far) / max(1, self.y_near - self.y_far)
        t = max(-0.25, min(1.35, t))
        y_ref = _Y_FAR + t * (_Y_NEAR - _Y_FAR)
        return z_de_y_original(y_ref)

    def escala_x(self, z: float) -> float:
        """Pixeles por metro LATERAL a la profundidad z, en la ventana.

        Esta es la escala de los laterales medidos: lineal con la fila. NO es
        la del pinhole, y esa diferencia (15.5% medido contra 23.9% que
        pediria la vertical) es real, no un error de ajuste.
        """
        y_ref = y_suelo_original(z)
        px_m_ref = self._px_m_x_en_y(y_ref)
        return px_m_ref * self.w / _REF_W

    def px_m_vertical(self, z: float) -> float:
        """Pixeles por metro de ALTURA a la profundidad z, en la ventana."""
        y_ref = y_suelo_original(z)
        return self._px_m_h_en_y(y_ref) * self.w / _REF_W

    def proyectar(self, x: float, z: float) -> tuple[int, int, float]:
        sy = self.y_de_z(z)
        e = self.escala_x(z)
        sx = int(self.cx + x * e)
        return sx, sy, e

    def proyectar_y(self, x: float, z: float, altura: float
                    ) -> tuple[int, int, float]:
        sx, sy, e = self.proyectar(x, z)
        px = int(altura * self.px_m_vertical(z))
        return sx, sy - px, e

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
