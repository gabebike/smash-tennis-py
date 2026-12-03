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
#
# CORRECCION DE 3 PX, Y EL ERROR DE DONDE VINO
# ============================================
# Antes: _Y_HORIZONTE = -611.45, _C_VERT = 81431, _Y_FAR = 50, _Y_NEAR = 208.
# Ese 50/208 salio de medir las capturas con MEDIANAS, y la mediana cae en el
# caso "palo al centro"... pero no: cae en un frame que tenia +3 px de paneo, y
# ese +3 se quedo horneado como si fuera la posicion neutra.
#
# Midiendo un frame CONCRETO con paneo 0 (romtools/t00400.png, pista dura) las
# lineas estan en:
#
#     y = 47    fondo lejano
#     y = 78    linea de servicio lejos
#     y = 103..118   la banda de la red (15 px, igual que antes)
#     y = 163   linea de servicio cerca
#     y = 205   fondo cercano
#
# O sea 3 px mas arriba de lo que tenia, de arriba abajo.
#
# _Y_HORIZONTE y _C_VERT se vuelven a despejar con los dos extremos nuevos
# (z = -11.885 -> y = 47, z = +11.885 -> y = 205):
#
#     _C_VERT = 158 / (1/99.345 - 1/123.115) = 81344
#     _Y_HORIZONTE = 47 - 81344/123.115        = -613.8
#
_U_RED = 111.23            # m de la camara a la red
_C_VERT = 81344.0          # px*m
_Y_HORIZONTE = -613.8      # px

# las cinco medidas, en px de una pantalla de 224 de alto
_REF_H = 224
_REF_W = 256
_Y_FAR = 47.0              # z = -11.885
_Y_NEAR = 205.0            # z = +11.885

# --- horizontal: los laterales, medidos como rectas --------------------------
#
# Medido fila a fila en el mismo frame con paneo 0, con la separacion de los
# laterales en cada fila:
#
#     y=122..126   207 px       y=158..166   215 px
#     y=128..136   209 px       y=168..176   217 px
#     y=138..146   211 px       y=178..186   219 px
#     y=148..156   213 px       y=188..196   221 px
#                                  y=198..204   223 px
#
# Sale separacion(y) = 181.2 + 0.2078*y, con un residuo de 1 px porque el
# original cambia de anchura a saltos de 2 px cada 8 filas y no de forma
# continua. Antes tenia 183.46 + 0.2027*y, que daba 208.6 en y=124 y 224.2 en
# y=201, o sea entre 1 y 2 px mas ancha de lo real en toda la pista.
_SEP_A = 181.2             # separacion(y) = _SEP_A + _SEP_B*y
_SEP_B = 0.2078
_ANCHO_REAL = 8.23         # m, singles (ancho de la cancha visible)

# --- el centro: NO esta en el centro de la pantalla ---------------------------
#
# El centro medido de la pista es x = 126.5 de 256, exacto en las 43 filas
# medidas de y=122 a y=204. O sea que la pista esta 1 px a la IZQUIERDA del
# centro de la pantalla, que esta en 127.5. Antes el clon la ponia en 128, dos
# px y medio a la derecha, por el margen del 3% que hace el rectangulo.
_CENTRO_CORR = -1.5

# --- altura: de la banda de la red -------------------------------------------
_NET_ALTO = 0.914          # m
_NET_PX = 15.0             # la banda ocupa y=103..118
_K_RED = _NET_PX / _NET_ALTO
_H_CAM = (_C_VERT / _U_RED) / _K_RED        # 44.6 m


def y_suelo_original(z: float) -> float:
    """Fila del suelo en la pantalla de referencia, para la profundidad z."""
    return _Y_HORIZONTE + _C_VERT / (_U_RED - z)


def z_de_y_original(y: float) -> float:
    return _U_RED - _C_VERT / (y - _Y_HORIZONTE)


def separacion_original(y: float) -> float:
    """Separacion de los laterales, en px de la pantalla de referencia.

    MEDIDA, y con un detalle que no se ve mirando una sola fila: la anchura NO
    crece de forma continua, sino A SALTOS DE 2 PX CADA 10 FILAS. Medido en el
    frame con paneo 0:

        207 en y = 122..126        215 en y = 158..166
        209 en y = 128..136        217 en y = 168..176
        211 en y = 138..146        219 en y = 178..186
        213 en y = 148..156        221 en y = 188..196
                                   223 en y = 198..204

    O sea 209 + 2*floor((y - 127) / 10). Cada tramo de 10 filas el lateral es
    exactamente vertical y luego salta 2 px. Eso hace que el trapecio se lea
    "más marcado" que con una recta suave, que es como lo tenia el clon antes.
    La diferencia maxima es de 1 px, pero es un escalon y el ojo lo nota.
    """
    return 209.0 + 2.0 * math.floor((y - 127.0) / 10.0)


def k_altura_original(z: float) -> float:
    """Pixeles por metro de ALTURA a la profundidad z (pantalla de referencia)."""
    return (y_suelo_original(z) - _Y_HORIZONTE) / _H_CAM


class Camera:
    """Proyeccion del original, escalada a la ventana actual.

    Se conservan los mismos nombres de metodo que antes, para no tocar el
    render: y_de_z, z_de_y, escala_x, proyectar, proyectar_y, px_m_vertical,
    y_red, ancho_red, rect_pista.
    """

    def __init__(self, w: int, h: int, margen_sup: float = 0.2135,
                 margen_inf: float = 0.0848):
        # margen_sup: en el original la pista empieza en y=50 de 224, o sea un
        # 22.3% de margen arriba, y ahi caben los 36 px del jugador que esta
        # detras de la linea de fondo. Con 0.208 el sprite se cortaba por la
        # cabeza en ventanas altas.
        #
        # PANEO: ver la seccion "LA CAMARA PANORAMICA" mas abajo. pan_x y
        # pan_y estan en PIXELES DE REFERENCIA (pantalla de 256x224), que es
        # como se han medido.
        self.pan_x = 0.0
        self.pan_y = 0.0
        self._arranque_i = 0
        self._arranque_activo = False
        self._arranque_completo = False
        self.arranque_activo = True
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
        # la pista esta 1 px a la izquierda del centro de la pantalla: medido
        # x = 126.5 exacto en las 43 filas de y=122 a y=204, con el centro de
        # la pantalla en 127.5
        self.cx += _CENTRO_CORR * (self.w / _REF_W)
        self.cy = self.rect[1] + self.rect[3] // 2
        self.y_far = int(self.h * self.margen_sup)
        self.y_near = int(self.h * (1.0 - self.margen_inf))
        # la escala de referencia que lleva de la pantalla de 224 a esta ventana
        self.ref_scale = (self.y_near - self.y_far) / (_Y_NEAR - _Y_FAR)
        # factor para pasar de los pixeles de referencia (256x224) a esta ventana
        self.pan_scale = self.w / _REF_W
        # semiancho de las lineas de SIMPLES en pixeles, con la escala buena
        sem_red_m = court.SINGLES_HALF_W
        self.sem_red = sem_red_m * self._px_m_x_en_y(self._y_de_z0()) * self.w / _REF_W

    # ------------------------------------------------------------------
    # LA CAMARA PANORAMICA
    # ------------------------------------------------------------------
    # MEDIDO sobre las 1801 capturas consecutivas del emulador
    # (R:\Documents\Mesen2\LuaScriptData\captura), con el filtro de limpieza de
    # panefino.py: 1692 frames validos de 1801.
    #
    # LO QUE NO HAY (importante, porque yo antes decia que si):
    #     NO hay zoom. El alto de la pista es 158 px con recorrido 0.0 en los
    #     261 frames de "ambos", y la separacion de los laterales va de 214 a
    #     227 px. Es una traslacion pura.
    #
    # LO QUE SI HAY:
    #     vertical   -26 .. +2 px   recorrido 28
    #     lateral    -16 .. +16 px  recorrido 33
    #
    # Y AQUI ESTA EL DATO QUE CAMBIO LA IMPLEMENTACION: la camara se mueve
    # POCO y a RARAS VECES, no de forma continua. Con un umbral de 5 px (por
    # debajo, los valores de +-1 y +-2 son ruido de medir el borde de una linea
    # de 2 px como un numero entero, no movimiento de camara):
    #
    #     vertical   101 frames de 1632 =  6.2%   en  8 episodios
    #     lateral     47 frames de 1632 =  2.9%   en  6 episodios
    #
    #     episodio vertical:  10 a 18 frames (mediana 13), amplitud 16-26 px
    #     episodio lateral:     3 a 16 frames (mediana  8), amplitud  7-16 px
    #
    # O sea 8 tirones en 30 segundos. NO es una camara que persigue a la
    # pelota de forma continua.
    #
    # Y NO la persigue por posicion. La correlacion entre el desplazamiento de
    # la camara y la posicion en pantalla de la pelota, con los 1632 frames
    # limpios, es r = -0.06: practicamente cero. Comparando solo los frames en
    # los que la camara se mueve de verdad, la pelota esta en x=184 de 256
    # (mediana) cuando panea y en x=94 cuando no, o sea que lo que la dispara
    # es que la pelota se vaya LEJOS Y ABAJO, no que este en cualquier sitio.
    #
    # Al panear, la pista sube y por debajo del fondo de pista aparece el
    # cesped de fuera (marron 165,99,66), que es lo que se ve en el frame
    # f2760.
    #
    # TODO ESTO ESTABA EN LAS CAPTURAS DESDE EL PRINCIPIO Y YO NO LO VI,
    # porque medi con MEDIANAS: la mediana da el caso "palo al centro" y el
    # paneo se escondia en los minimos.
    #
    # CONFIRMADO EN EL ESTADO DEL PPU, QUE ES MAS FUERTE QUE VERLO EN UNA
    # ======================================================================
    # Todo lo de arriba lo medi yo en las capturas, mirando pixeles. Despues
    # lei el estado del PPU del propio emulador (emu.getState()) y se confirma
    # desde dentro del juego:
    #
    #     ppu.bgMode = 1                    con el bit 3 activo: HAY MODE 7
    #     ppu.mode7.matrix = (256, 0, 0, 256)
    #                                      en 8.8 fijo eso es A=1.0, B=0,
    #                                      C=0, D=1.0: la IDENTIDAD. Sin zoom
    #                                      y sin rotacion.
    #     ppu.mode7.centerX = 128           M7X: NO SE MUEVE NUNCA
    #     ppu.mode7.centerY = 56            M7Y: NO SE MUEVE NUNCA
    #
    # Leidos durante 7200 frames del modo atraccion. Ni centerX ni centerY se
    # mueven un solo valor. O sea que el paneo NO es una traslacion del centro
    # de Mode 7, que era lo que yo suponia.
    #
    # Y la matriz en la identidad CONFIRMA desde dentro del juego lo que habia
    # medido en las capturas por otra via: el alto de la pista son 158 px
    # constantes. Dos medidas independientes que dicen lo mismo.
    #
    # LA QUE SI FUNCIONA: EL SCROLL DE LA CAPA
    # =========================================
    # La tercera via de traslacion del Mode 7 (el scroll de la capa, que
    # sustituye al centro cuando M7SEL tiene el bit de H/V-scroll) SI es la
    # buena. La ecuacion, medida sobre 937 frames CONSECUTIVOS de una misma
    # escena (f104-f1040), con una captura por frame:
    #
    #     pan_y = 128 - ppu.mode7.vscroll
    #
    # La regresion sale en pan = -0,9627 * vscroll + 123,27, y el cero de esa
    # recta esta en vscroll = 128,05. O sea, exactamente 128 menos el scroll.
    # UN VALOR DE SCROLL MOUE UN PIXEL, y con el signo invertido.
    #
    #     vscroll 110  ->  paneo +19 px    (medido +19.0)
    #     vscroll 128  ->  paneo   0 px    (medido  0.0)
    #     vscroll 126  ->  paneo  +2 px    (medido +2.0)
    #     vscroll 152  ->  paneo -20 px    (medido -20.0)
    #
    # R2 = 0,9667 con 0,44 px de error. Y la comprobacion que de verdad
    # importa, que es la que no la puede dar el azar: ajustada con los
    # primeros 468 frames y probada con los 469 siguientes, que no se han
    # usado para nada, el error es de 0,67 px. Se sostiene fuera de muestra.
    #
    # POR QUE ANTES SALIO R2 = 0,11 Y AHORA 0,97
    # ===========================================
    # Porque antes se mezclaron escenas. En los 2400 frames registrados hay
    # 1304 frames de partido normal (paneo 0), 486 de otra pista (paneo -47) y
    # 229 de una tercera (paneo -17). Al meter todo junto, el mejor R2 era
    # 0,11. Dentro de UNA sola escena sale 0,97. El error no estaba en la
    # medicion, estaba en mezclar cosas que no tienen que ver. Esto ya me
    # habia pasado antes con las medianas y no lo habia aprendido.
    #
    # EL LATERAL NO
    # =============
    # mode7.hscroll explica el lateral con R2 = 0,34 y 1,95 px de error, que no
    # pasa el filtro. Asi que el paneo lateral viene por otro mecanismo, y no
    # se ha encontrado.
    #
    # LO QUE SIGUE SIN ESTAR
    # ======================
    # QUE hace que vscroll cambie. Ahora se sabe que variable mirar, que es
    # una: ppu.mode7.vscroll. Antes no habia forma de encontrarlo.
    # TOPES MEDIDOS, no puestos a ojo.
    #
    # LATERAL: pan_banda.py, dos sesiones (noche t00001..t02400 y dura
    # f2600..f4400) fijaron -12/+12 y ese valor fue el punto de partida.
    # Después, los 2.400 frames de m7probe (panos.csv, gameplay t0200..t1034)
    # mostraron que dx llega hasta +28: racha de 18 frames por encima de +12
    # (t0360..t0377, cima en t0365 con +28), con BG1 y modo 7 moviéndose
    # juntas al 100,0 % contra t00401.  El -12 también estaba corto: el
    # segmento post-intro (t1221..t2400) muestra dx en [-23, +1]; la racha
    # 1402..1421 (X_BORDE a 106 px) llega a -23 sin ningún frame por debajo
    # en los 2.400.  Con la propia fórmula (X_GANANCIA=1.2): (106-87)*1,2=22,8.
    # Medición: panos.csv, commit f077fba (2026-10-18), camera.gd.
    PAN_X_MIN, PAN_X_MAX = -23.0, 28.0
    PAN_Y_MIN, PAN_Y_MAX = -31.0, 42.0
    # Limites completos del escenario 512x512 en el ROM ($81:9B56..$81:9CF3):
    # $A2 en [0..256] (pan_x en [-128..+128]), $A6 en [0..287] (pan_y en [-159..+128]).
    PAN_ESCENA_X_MIN, PAN_ESCENA_X_MAX = -128.0, 128.0
    PAN_ESCENA_Y_MIN, PAN_ESCENA_Y_MAX = -159.0, 128.0

    # Tabla de paneo del arranque de noche (frames 76..209, espejo de camera.gd)
    _PANEO_ARRANQUE_X = (
        -61, -63, -62, -61, -60, -59, -58, -57, -56, -55, -54, -53, -52, -51, -50,
        -49, -48, -47, -46, -45, -44, -43, -42, -41, -40, -39, -38, -37, -36, -35,
        -34, -33, -32, -31, -31, -30, -30, -29, -29, -28, -27, -27, -26, -26, -25,
        -25, -24, -24, -23, -23, -23, -22, -22, -21, -21, -20, -20, -20, -19, -19,
        -19, -18, -18, -18, -18, -17, -17, -17, -17, -16, -16, -16, -15, -15, -15,
        -15, -14, -14, -14, -14, -13, -13, -13, -13, -12, -12, -12, -11, -11, -11,
        -11, -10, -10, -10, -10, -9, -9, -9, -9, -8, -8, -8, -7, -7, -7, -7, -6, -6,
        -6, -6, -5, -5, -5, -5, -4, -4, -4, -4, -3, -3, -3, -2, -2, -2, -2, -1, -1,
        -1, -1, 0, 0, 0, 0, 1,
    )
    _PANEO_ARRANQUE_Y = (
        42, 41, 40, 39, 38, 37, 36, 35, 35, 34, 33, 32, 31, 31, 30, 29, 28, 28, 27,
        26, 25, 25, 24, 23, 22, 21, 21, 20, 19, 18, 18, 17, 16, 16, 15, 15, 14, 13,
        13, 12, 11, 11, 10, 9, 9, 8, 8, 7, 7, 6, 6, 5, 5, 4, 4, 3, 3, 2, 2, 2, 1, 1,
        1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
    )

    # Paneo inicial completo de la cancha 512x512 (espejo de camera.gd)
    _PANEO_ARRANQUE_512_X = (
        128, 123, 118, 113, 108, 103, 98, 93, 88, 83, 78, 73, 68, 63, 58, 53, 48,
        43, 38, 33, 28, 23, 18, 13, 8, 3, -2, -7, -12, -17, -22, -27, -32, -37,
        -42, -47, -52, -57, -62, -67, -72, -77, -82, -87, -92, -97, -102, -107,
        -112, -117, -122, -127,
        -127, -127, -127, -127, -127, -127, -127, -127, -127, -127, -127, -127,
        -127, -127, -127, -127, -127, -127, -127, -127, -127, -127, -127, -127,
        -127, -127, -127, -127, -127, -127, -127, -127, -127, -127, -127, -127,
        -127, -127, -127, -127, -127, -127, -127, -127, -127, -127, -127, -127,
        -127, -127, -127, -127, -127, -127, -127, -127, -127, -127,
        -122, -117, -112, -107, -102, -97, -92, -87, -82, -77, -72, -67, -62,
        -57, -52, -47, -42, -37, -32, -27, -22, -17, -12, -7, -2, 3, 8, 13, 18,
        23, 28, 33, 38, 43, 48, 53, 58, 63, 68, 73, 78, 83, 88, 93, 98, 103, 108,
        113, 118, 123, 128,
        128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128,
        128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128,
        128, 128,
        123, 118, 113, 108, 103, 98, 93, 88, 83, 78, 73, 68, 63, 58, 53, 48, 43,
        38, 33, 28, 23, 18, 14, 10, 7, 5, 3, 2, 1, 0,
    )
    _PANEO_ARRANQUE_512_Y = (
        128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128,
        128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128,
        128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128, 128,
        128, 128, 128, 128, 128, 128, 128,
        123, 118, 113, 108, 103, 98, 93, 88, 83, 78, 73, 68, 63, 58, 53, 48, 43,
        38, 33, 28, 23, 18, 13, 8, 3, -2, -7, -12, -17, -22, -27, -32, -37, -42,
        -47, -52, -57, -62, -67, -72, -77, -82, -87, -92, -97, -102, -107, -112,
        -117, -122, -127, -132, -137, -142, -147, -152, -157, -159,
        -159, -159, -159, -159, -159, -159, -159, -159, -159, -159, -159, -159,
        -159, -159, -159, -159, -159, -159, -159, -159, -159, -159, -159, -159,
        -159, -159, -159, -159, -159, -159, -159, -159, -159, -159, -159, -159,
        -159, -159, -159, -159, -159, -159, -159, -159, -159, -159, -159, -159,
        -159, -159, -159,
        -154, -149, -144, -139, -134, -129, -124, -119, -114, -109, -104, -99, -94,
        -89, -84, -79, -74, -69, -64, -59, -54, -49, -44, -39, -34, -29, -24, -19,
        -14, -9, -4, 0,
        0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
        0, 0, 0, 0, 0, 0,
    )

    # POR QUE NO HAY ZONA MUERTA CENTRADA
    # ===================================
    # Lo primero que intente fue una zona muerta alrededor del centro de la
    # pantalla, que es lo normal. NO PUEDE FUNCIONAR, y el barrido de
    # romtools/panebarrido.py lo demuestra con numeros:
    #
    #     con la zona justa para disparar el 6% de las veces, el paneo mas
    #     profundo que llega es de -4,9 px, no de -31.
    #
    # La razon es geometrica: para llegar a -31 px con zona centrada haria
    # falta que la pelota estuviera a 31 px del borde de la zona, y para que eso
    # pasara con poca frecuencia la zona tendria que ser enorme, con lo cual
    # el tope se cae. Las dos cosas no caben juntas.
    #
    # LO QUE DECIA ANTES ESTA SUSTITUIDO POR LO MEDIDO
    # =================================================
    # Z_BORDE e Y_GANANCIA NO venian del emulador: se imponian a la vez la
    # frecuencia de disparo (6,2%) y el tope (-26 px) con las profundidades
    # que el clon tiene disponibles, y no daban para las dos (el barrido esta
    # en romtools/panebarrido2.py). Se habia elegido priorizar el tope.
    #
    # Y la FRECUENCIA sigue sin cuadrar, pero por el juego y no por la camara:
    # en el clon la pelota pasa el fondo de pista mas del doble de veces que
    # en el original, porque los rallies son otros, asi que el paneo vertical
    # se dispara mas veces aqui que alla.
    #
    # LO MEDIDO, PAN_AJUSTE.PY:
    # -------------------------
    # MEDIDO con pan_ajuste.py sobre 159 pares de la pista noche: error medio
    # 0,34 px en metros y 0,36 px en filas, que dan lo mismo. Antes eran los dos
    # numeros de abajo impuestos por la frecuencia y el tope; ahora salen del
    # dato:
    #     fila de sombra 188 (z =  9.775 m) ->   0 px
    #     fila de sombra 204 (z = 11.885 m) -> -17,9 px  (la linea de fondo)
    #     fila de sombra 216 (z = 13.42  m) -> -31 px, topado
    # El -17,9 de la linea de fondo es el -17 en el que se queda el paneo en
    # 227 frames seguidos: no es un tope, es la pelota detras de la linea.
    Z_BORDE = 9.775           # m
    Y_GANANCIA = 8.5          # px de paneo por metro de exceso
    # El lateral TAMBIEN esta medido, con pan_lista.py frame a frame: la racha
    # 1402-1408 pasa de 72,5 a 85,5 px de descentramiento con el paneo en 0, y
    # en el 1409 arranca. En 96-97 px ya esta en el tope. O sea, zona muerta
    # de 87 px y pendiente 1,1-1,4.
    X_BORDE = 0.719           # 87 px / 121 px = fraccion del medio ancho
    X_GANANCIA = 1.2
    # El suavizado. Medido: el paneo se mueve de 0 a 4 px/frame con saltos de
    # hasta 8. Con 0.45 el primer frame salta 5,4 px y al final va a 4,3
    # px/frame; con 0.3 va a 3,6 y 2,6, que es la serie 1,2,2,2,2,1 de la
    # racha 1409-1415.
    SUAV = 0.3

    def set_pan(self, dx: float, dy: float):
        """Paneo en pixeles de REFERENCIA (256x224), acotado a lo medido."""
        self.pan_x = max(self.PAN_X_MIN, min(self.PAN_X_MAX, float(dx)))
        self.pan_y = max(self.PAN_Y_MIN, min(self.PAN_Y_MAX, float(dy)))

    def set_pan_escena(self, dx: float, dy: float):
        """Paneo de escena completo 512x512 (espejo de camera.gd::set_pan_escena)."""
        self.pan_x = max(self.PAN_ESCENA_X_MIN, min(self.PAN_ESCENA_X_MAX, float(dx)))
        self.pan_y = max(self.PAN_ESCENA_Y_MIN, min(self.PAN_ESCENA_Y_MAX, float(dy)))

    def paneo_arranque(self, completo: bool = False) -> None:
        self._arranque_i = 0
        self._arranque_completo = bool(completo)
        self._arranque_activo = bool(self.arranque_activo)
        if self._arranque_activo:
            tx = self._PANEO_ARRANQUE_512_X if self._arranque_completo else self._PANEO_ARRANQUE_X
            ty = self._PANEO_ARRANQUE_512_Y if self._arranque_completo else self._PANEO_ARRANQUE_Y
            self.pan_x = float(tx[0])
            self.pan_y = float(ty[0])
        else:
            self.pan_x = 0.0
            self.pan_y = 0.0
            self.set_pan(self.pan_x, self.pan_y)

    def paneo_arranque_paso(self) -> bool:
        if not self._arranque_activo:
            return False
        tx = self._PANEO_ARRANQUE_512_X if self._arranque_completo else self._PANEO_ARRANQUE_X
        ty = self._PANEO_ARRANQUE_512_Y if self._arranque_completo else self._PANEO_ARRANQUE_Y
        if self._arranque_i >= len(tx):
            self._arranque_activo = False
            self.pan_x = 0.0 if self._arranque_completo else 1.0
            self.pan_y = 0.0
            self.set_pan(self.pan_x, self.pan_y)
            return False
        self.pan_x = float(tx[self._arranque_i])
        self.pan_y = float(ty[self._arranque_i])
        self._arranque_i += 1
        return True

    def paneo_arranque_activo(self) -> bool:
        return self._arranque_activo

    def paso_arranque(self) -> int:
        return self._arranque_i

    def _pan_px(self) -> tuple[int, int]:
        return (int(round(self.pan_x * self.pan_scale)),
                int(round(self.pan_y * self.pan_scale)))

    def pan_px(self) -> tuple[int, int]:
        return self._pan_px()

    def sigue_pelota(self, bx: float, bz: float, permitir_escena: bool = False):
        """Mueve la camara cuando la pelota llega al fondo de pista.

        El VERTICAL no es un seguimiento con zona muerta: es un BORDE con
        ganancia por PROFUNDIDAD, porque una zona muerta centrada no llega al
        tope sin dispararse en mas de la mitad de los frames (arriba).
        El LATERAL si tiene zona muerta, de 87 px, y esta medido frame a frame
        con pan_lista.py.
        """
        sx, sy, e = self.proyectar(bx, bz)
        en_escena = bool(permitir_escena) and (abs(bx) > 6.2 or bz < -12.8 or bz > 13.5)
        if en_escena:
            sx = self.cx + bx * e

        # vertical: por el borde de PROFUNDIDAD, para que el disparador sea el
        # mismo con cualquier tamano de ventana
        if bz > self.Z_BORDE:
            objetivo_y = -self.Y_GANANCIA * (bz - self.Z_BORDE)
        elif bz < -self.Z_BORDE:
            objetivo_y = self.Y_GANANCIA * (-self.Z_BORDE - bz)
        else:
            objetivo_y = 0.0

        # lateral: simetrico, con el tope medido de +-12 px
        #
        # EL SIGNO ESTA INVERTIDO respecto a lo que parece logico, y esta
        # medido: la camara SIGUE a la pelota. Racha 1422 (noche): pelota sin
        # paneo a +94,5 px del centro y paneo -12, con lo que en pantalla
        # aparece a +82,5, 12 px mas cerca del centro. Racha 378: pelota a
        # -84,5 px y paneo +12, aparece a -72,5. Con el signo viejo la pelota
        # se iba 16 px mas para fuera de donde ya estaba.
        borde_x = (self.rect[2] / 2) * self.X_BORDE
        exceso = abs(sx - self.cx) - borde_x
        objetivo_x = (-math.copysign(self.X_GANANCIA * exceso / self.pan_scale,
                                     sx - self.cx) if exceso > 0 else 0.0)

        self.pan_x += (objetivo_x - self.pan_x) * self.SUAV
        self.pan_y += (objetivo_y - self.pan_y) * self.SUAV
        if en_escena:
            self.set_pan_escena(self.pan_x, self.pan_y)
        else:
            px_min = self.PAN_ESCENA_X_MIN if (permitir_escena and self.pan_x < self.PAN_X_MIN) else self.PAN_X_MIN
            px_max = self.PAN_ESCENA_X_MAX if (permitir_escena and self.pan_x > self.PAN_X_MAX) else self.PAN_X_MAX
            py_min = self.PAN_ESCENA_Y_MIN if (permitir_escena and self.pan_y < self.PAN_Y_MIN) else self.PAN_Y_MIN
            py_max = self.PAN_ESCENA_Y_MAX if (permitir_escena and self.pan_y > self.PAN_Y_MAX) else self.PAN_Y_MAX
            self.pan_x = max(px_min, min(px_max, float(self.pan_x)))
            self.pan_y = max(py_min, min(py_max, float(self.pan_y)))
        return self.pan_x, self.pan_y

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
        t = max(-0.95, min(2.10, t))
        _px, py = self._pan_px()
        return int(self.y_far + (self.y_near - self.y_far) * t) + py

    def z_de_y(self, y: float) -> float:
        """Profundidad z para la fila y de la ventana."""
        _px, py = self._pan_px()
        y = y - py
        t = (y - self.y_far) / max(1, self.y_near - self.y_far)
        t = max(-0.95, min(2.10, t))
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
        px, _py = self._pan_px()
        sx = int(self.cx + x * e) + px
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
