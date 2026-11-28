"""
referee.py - Las 27 llamadas del arbitro.

Fuente: bank 00 $00F9B4, texto en romaji, 1 byte por caracter. Transcripcion
literal del bloque (el separador entre entradas es el patron repetido):

  (LU  SERVICE ZONE      RD  SERVICE ZONE     RU  SERVICE ZONE
  LD  SERVICE ZONE
  U  SINGLES IN   D      U  SINGLES IN   U
  U  DOUBLES IN   D      U  DOUBLES IN   U
     OUT        D         OUT        MIZU TAMARI
     MIZU TAMARI     MIENAKUNARU
     TO LEFT   WALL  TO UP     WALL  TO RIGHT  WALL  TO DOWN   WALL
     MIZU SHIBUKI
     HITO DAKE KABE
     TO LEFT  (GORO)  TO UP    (GORO)  TO RIGHT (GORO)  TO DOWN  (GORO)
     FALL (PRI 2)     FALL (PRI 3)
         BOUND A          BOUND B
  @ @ @ @ @ @ @ @L I N E   I N !
  L I N E   O U T

Traduccion de los terminos en romaji:
  MIZU TAMARI    = zona anegada
  MIENAKUNARU    = desaparece de vista (pista de la montana)
  MIZU SHIBUKI   = salpicadura
  HITO DAKE KABE = muro
  GORO           = rodando (la pelota rueda fuera)
  BOUND          = la pelota toca la cinta de la red
  FALL PRI 2/3   = dos animaciones de caida/buceo distintas

Detalle de diseno que solo se ve en la tabla: el arbitro distingue
SINGLES de DOUBLES en las llamadas, y hay DOS variantes de BOUND y DOS de
FALL. Son ramas de codigo separadas en el original.
"""

from __future__ import annotations

from enum import Enum


class Call(Enum):
    """Las 27 llamadas, en el orden en que aparecen en la tabla del ROM."""
    SERVICE_ZONE_LU = 'SERVICE ZONE (LU)'
    SERVICE_ZONE_RD = 'SERVICE ZONE (RD)'
    SERVICE_ZONE_RU = 'SERVICE ZONE (RU)'
    SERVICE_ZONE_LD = 'SERVICE ZONE (LD)'
    SINGLES_IN_D = 'SINGLES IN (D)'
    SINGLES_IN_U = 'SINGLES IN (U)'
    DOUBLES_IN_D = 'DOUBLES IN (D)'
    DOUBLES_IN_U = 'DOUBLES IN (U)'
    OUT_D = 'OUT (D)'
    OUT_MIZU = 'OUT (MIZU TAMARI)'
    OUT_VANISH = 'MIZU TAMARI MIENAKUNARU'
    WALL_LEFT = 'TO LEFT WALL'
    WALL_UP = 'TO UP WALL'
    WALL_RIGHT = 'TO RIGHT WALL'
    WALL_DOWN = 'TO DOWN WALL'
    SPLASH = 'MIZU SHIBUKI'
    HITO_DAKE = 'HITO DAKE KABE'
    ROLL_LEFT = 'TO LEFT (GORO)'
    ROLL_UP = 'TO UP (GORO)'
    ROLL_RIGHT = 'TO RIGHT (GORO)'
    ROLL_DOWN = 'TO DOWN (GORO)'
    FALL_PRI2 = 'FALL (PRI 2)'
    FALL_PRI3 = 'FALL (PRI 3)'
    BOUND_A = 'BOUND A'
    BOUND_B = 'BOUND B'
    LINE_IN = 'LINE IN !'
    LINE_OUT = 'LINE OUT'
    FAULT = 'FAULT'
    # El anuncio del set decisivo: NO es de la tabla de 27 llamadas del
    # ROM, pero si esta medido en el framebuffer (cosecha larga: 7 frames
    # votados, texto centrado en x=128 con subrayada propia).
    FINAL_SET = 'FINAL SET'
    # "NET": tampoco es de la tabla de 27; se mide en el LAYER de VRAM
    # (banda media, filas 14-16 del mapa 0xD000, x0=106) y en el demo
    # aparece en f4840..f4959 (120 frames = 2,0 s): nace con el toque
    # de red 56 frames antes de que acabe el punto (f4896, 0/15) y le
    # sobrevive.
    NET = 'NET'


# Cuantas llamadas hay de cada familia: sirve para verificar que la
# transcripcion esta completa (deben sumar 27 sin contar FAULT).
CUENTA = {
    'service_zone': 4,
    'in': 4,
    'out': 3,
    'wall': 4,
    'special': 2,
    'roll': 4,
    'fall': 2,
    'bound': 2,
    'line': 2,
}
assert sum(CUENTA.values()) == 27


# Duracion medida de algunas llamadas, en segundos.  NET: 120 frames
# exactos (aparece en f4840, ya no hay celdas del mapa en f4960) = 2,0
# s.  OUT: los dos eventos del demo (f5600..f5712 y f7264..f7392,
# cosecha cada 16 frames, +-16) son consistentes con esos 120 frames.
# El resto: 2,4 sin medir aun por frame (no se inventa duracion).
DUR = {Call.NET: 2.0, Call.OUT_D: 2.0}


# ----------------------------------------------------------------------
class Referee:
    """Arbitra los puntos. Reproduce la logica de la tabla del ROM."""

    def __init__(self, doubles: bool = False):
        self.doubles = doubles
        self.call: Call | None = None
        self.call_t = 0.0
        self.ultimo_side = 0
        self.anuncios_totales = 0

    def announce(self, c: Call):
        self.call = c
        self.call_t = 0.0
        self.anuncios_totales += 1

    def update(self, dt: float):
        if self.call is not None:
            self.call_t += dt
            # Duracion medida de algunas llamadas, en segundos (NET:
            # 120 frames exactos en el demo, f4840..f4959 = 2,0 s).  El
            # resto sigue con los 2,4 generales sin medir aun por frame.
            if self.call_t > DUR.get(self.call, 2.4):
                self.call = None

    # ------------------------------------------------------------------
    def arbitrar(self, rebote_x: float, rebote_z: float, dobles: bool,
                 velocidad: float, cruzo_red: bool) -> Call | None:
        """Devuelve la llamada si el rebote invalida el golpe.

        rebote_x, rebote_z  donde toco el suelo la pelota
        dobles              modo de juego
        velocidad           magnitud de la velocidad al rebotar
        cruzo_red           llego a pasar la red antes de tocar
        """
        from .court import BASELINE_HALF, half_width
        hw = half_width(dobles)

        # --- segundo rebote o bola muerta: punto para el que golpeo
        if not cruzo_red:
            # toco el suelo antes de la red
            lado = 1 if rebote_z > 0 else -1
            if self.ultimo_side != 0 and self.ultimo_side != lado:
                self.ultimo_side = lado
            return None

        self.ultimo_side = 1 if rebote_z > 0 else -1

        # --- linea de fondo
        if abs(rebote_z) > BASELINE_HALF:
            if abs(rebote_z) - BASELINE_HALF < 0.15:
                return Call.LINE_OUT
            return Call.OUT_VANISH if abs(rebote_z) > BASELINE_HALF + 2.5 \
                else Call.OUT_D

        # --- laterales
        if abs(rebote_x) > hw:
            if abs(rebote_x) - hw < 0.15:
                return Call.LINE_OUT
            if abs(rebote_x) > hw + 1.2:
                return Call.WALL_LEFT if rebote_x < 0 else Call.WALL_RIGHT
            return Call.ROLL_LEFT if rebote_x < 0 else Call.ROLL_RIGHT

        # --- dentro, pero linea que toca: valida, bola en juego
        if self._en_linea(rebote_x, rebote_z, hw):
            self.announce(Call.LINE_IN)
            return None

        # --- bola viva dentro
        if velocidad < 0.6:
            return Call.SPLASH
        return None

    # ------------------------------------------------------------------
    @staticmethod
    def _en_linea(x, z, hw) -> bool:
        """Toca exactamente una linea: dentro por menos de un margen."""
        from .court import BASELINE_HALF
        m = 0.045
        return (abs(abs(x) - hw) < m) or (abs(abs(z) - BASELINE_HALF) < m)

    # ------------------------------------------------------------------
    def falta(self, saque_primero: bool, segunda_oportunidad: bool) -> Call:
        """Falta de saque. El announcer dice 'fault!' (segundo saque = doble
        falta, que el manual lo trata como falta directa)."""
        return Call.FAULT

    def arbitrar_saque(self, rebote_x: float, rebote_z: float,
                       lado_servidor: int, signo_x_saque: float) -> Call | None:
        """Arbitra el rebote del saque segun las reglas oficiales y del ROM."""
        from .court import SERVICE_LINE, SINGLES_HALF_W
        hw = SINGLES_HALF_W
        margen = 0.08

        # El saque debe cruzar obligatoriamente al campo opuesto
        if (rebote_z * float(lado_servidor)) >= 0.0:
            return Call.FAULT

        # Profundidad: debe caer antes de la linea de servicio (6.40 m)
        if abs(rebote_z) > SERVICE_LINE + margen:
            return Call.FAULT

        # Lateral: debe ser cruzado (diagonalmente opuesto)
        if signo_x_saque > 0.0:
            if rebote_x > margen or rebote_x < -hw - margen:
                return Call.FAULT
        else:
            if rebote_x < -margen or rebote_x > hw + margen:
                return Call.FAULT

        return None