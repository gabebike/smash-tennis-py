"""
ball.py - Fisica de la pelota.

Modelo: punto en 3D con gravedad, drag cuadratico, Magnus y rebote con
restitucion + friccion de Coulomb + conservacion de spin.

Coordenadas: x lateral, z profundidad, y altura. Ver court.py.

LA GRAVEDAD NO ES LA DE LA TIERRA
=================================
G = 32.0 m/s^2, no 9.81. Viene del prototipo, cuya pelota funciona bien. Lo
que se traslado es la razon g*L/v^2 = 1.116, y con la velocidad medida en el
original (26.1 m/s) eso da 32. Con 9.81 la pelota sale casi plana y anyade
globos; con 32 cae como en el prototipo. Ver court.py y shots.py.

La restitucion tambien es la del prototipo: 0.60, no 0.80.

Lo que NO se traslado del prototipo: el drag y el Magnus siguen, que son lo
correcto para tenis y el prototipo no los tiene.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .court import Surface, SURFACES, G_JUEGO, G_TIERRA

G = G_JUEGO               # 32.0 m/s^2, del prototipo (ver court.py)
BALL_R = 0.033          # m, radio de pelota de tenis
AIR_RHO = 1.225
CD = 0.0               # drag cuadrático: 0.0 en SNES (motor determinista 1:1)
# Cd = 0.55 es el valor real de una pelota de tenis, y con el da 13.4 m/s^2 de
# frenada a 26 m/s: la pelota salia a 26.3 m/s y veinte frames despues iba a
# 22.0, un 17% en un tercio de segundo. El original NO puede tener ese drag: se
# le midieron 72 m/s en vuelo, y a 72 m/s con Cd=0.55 la frenada serian de
# 103 m/s^2, diez veces la gravedad. El prototipo tampoco tiene drag.
#
# Barrido de Cd con el metodo del original (regresion de 11 frames), contra la
# mediana medida en el original de 26.09 m/s (barrido_drag.py):
#     Cd    0.55   0.30   0.15   0.08   0.04   0.00
#     med   21.07  23.38  23.94  24.64  24.48  22.88
# El que mas se acerca es 0.08. Ojo: es una DECISION, no una medida directa: con
# 20 tramos de vuelo en las capturas no hay muestra para medir la perdida.
# Lo que si es medida es que 72 m/s descarta el drag realista.
AREA = math.pi * BALL_R ** 2
MASS = 0.058
K_MAG = 0.0             # factor Magnus: 0.0 en SNES (motor determinista 1:1)


@dataclass
class Ball:
    x: float = 0.0
    y: float = BALL_R
    z: float = -3.0
    vx: float = 0.0
    vy: float = 0.0
    vz: float = 0.0
    spin: float = 0.0          # rad/s, positivo = topspin
    g1: float = G
    g2: float = G
    flag_saque_picado: bool = False
    alive: bool = True
    bounces: int = 0
    last_bounce_side: float = 0.0   # z del ultimo rebote
    crossed_net: bool = False
    touched_net: bool = False
    net_tap: int = 0
    in_play: bool = False

    def speed(self) -> float:
        return math.sqrt(self.vx * self.vx + self.vy * self.vy + self.vz * self.vz)

    def reset(self):
        self.__init__()


class BallSim:
    def __init__(self, surface: Surface | None = None, fixed_dt: float = 1 / 60.0):
        self.ball = Ball()
        self.surface = surface or SURFACES['hard']
        self.fixed_dt = fixed_dt
        self.events: list[str] = []
        # subpasos que quedan sin comprobar la red tras chocar con ella
        self._net_skip = 0
        # subpasos para CCD: a alta velocidad el paso fijo puede atravesar
        # el suelo o la red en un solo frame
        self.max_step = 0.02

    # ------------------------------------------------------------------
    def launch(self, x, y, z, vx, vy, vz, spin=0.0):
        b = self.ball
        b.x, b.y, b.z = x, y, z
        b.vx, b.vy, b.vz = vx, vy, vz
        b.spin = spin
        b.alive = True
        b.bounces = 0
        b.crossed_net = False
        b.touched_net = False
        b.net_tap = 0
        b.in_play = True

    # ------------------------------------------------------------------
    def step(self, dt: float | None = None, net_check=True):
        dt = dt or self.fixed_dt
        # subdivisión adaptativa
        v = self.ball.speed()
        n = max(1, min(8, int(abs(v) * dt / self.max_step) + 1))
        h = dt / n
        for _ in range(n):
            self._substep(h, net_check)

    # ------------------------------------------------------------------
    def _substep(self, dt: float, net_check: bool):
        b = self.ball
        if not b.alive:
            return
        if self._net_skip > 0:
            self._net_skip -= 1
        s = self.surface

        # --- gravedad por tramos de la ROM (§26.3 de HALLAZGOS.md)
        cur_g = b.g1 if b.vy >= 0.0 else b.g2
        ay = -cur_g

        # --- drag cuadratico:  F = -0.5*rho*Cd*A*|v| * v
        sp = b.speed()
        if sp > 1e-6:
            k = 0.5 * AIR_RHO * CD * AREA * sp / MASS
            ax = -k * b.vx
            az = -k * b.vz
            ay -= k * b.vy
        else:
            ax = az = 0.0

        # --- Magnus:  a = K * (omega x v).  omega en el eje lateral (x).
        # spin positivo (topspin) -> la fuerza apunta -y (hacia abajo) y
        # hacia +z segun el sentido de la velocidad.
        if abs(b.spin) > 1e-6:
            om = b.spin
            # (omega=(om,0,0)) x (vx,vy,vz) = (0, -om*vz, om*vy)
            am = K_MAG * om
            ay += -am * b.vz
            az += am * b.vy

        # posicion antes de integrar: hace falta para el cruce de la red
        pz, py = b.z, b.y

        # --- integracion (Euler semi-implícito)
        b.vx += ax * dt
        b.vy += ay * dt
        b.vz += az * dt
        b.x += b.vx * dt
        b.y += b.vy * dt
        b.z += b.vz * dt

        # --- decaimiento del spin
        b.spin *= (1.0 - 0.35 * dt)

        # --- red
        if net_check and self._net_skip <= 0 and self._cruza_red(b, pz, py):
            self._resolver_red(b)

        # --- suelo
        if b.y <= BALL_R:
            self._resolver_suelo(b)

    # ------------------------------------------------------------------
    def _cruza_red(self, b: Ball, pz: float, py: float) -> bool:
        """True si la pelota atraviesa el plano z=0 en este subpaso.

        Antes el estado anterior (self._prev_z) se guardaba UNA sola vez y
        solo se reiniciaba dentro de _resolver_red; ademas guardar_prev()
        no se llamaba desde ningun sitio. La deteccion de cruce estaba rota,
        asi que crossed_net no se ponia casi nunca y el arbitro -- que sale
        temprano cuando la pelota no ha cruzado la red -- no llamaba nunca.
        Ahora el subpaso anterior se pasa por parametro.
        """
        from .court import net_top_at
        if (pz < 0) == (b.z < 0):
            return False
        # _resolver_red() es quien decide si pasa, toca la cinta o rebota.
        # Aqui solo hay que avisar de que el plano z=0 se ha atravesado.
        # Antes se devolvia "yc <= net_top_at(b.x)", o sea True solo cuando
        # la pelota pasaba POR DEBAJO de la red: al superarla limpia no se
        # llamaba a _resolver_red, crossed_net no se ponia a True y el
        # arbitro no llegaba a hacer ninguna falta.
        return True

    # ------------------------------------------------------------------
    def _resolver_red(self, b: Ball):
        from .court import net_top_at
        h = net_top_at(b.x)
        if b.y <= h:
            b.z = 0.0
            b.touched_net = True
            b.net_tap += 1
            # tras chocar con la red hay que ignorar los siguientes subpasos: la
            # pelota rebota y volveria a "cruzar" el plano z=0
            self._net_skip = 4
            if b.y <= h * 0.55:
                # golpe fuerte contra la red: rebota para atras
                b.vz = -b.vz * 0.30
                b.vy = min(b.vy * 0.25, 0.4)
                b.vx *= 0.55
                self.events.append('net_hard')
            else:
                # cinta: puede pasar de largo
                b.vz *= 0.12
                b.vy = max(b.vy * 0.20, 0.55)
                b.vx *= 0.80
                self.events.append('net_cord')
            b.spin *= 0.5
        else:
            b.crossed_net = True
            self.events.append('net_pass')

    # ------------------------------------------------------------------
    def _resolver_suelo(self, b: Ball):
        s = self.surface
        b.y = BALL_R
        if b.vy < -0.05:
            # rebote
            e = s.restitution
            # conversion spin -> velocidad tangencial en el rebote
            spin_impulso = b.spin * 0.0022
            # UN REBOTE NO PUEDE GANAR ENERGIA
            # ================================
            # Cada golpe trae DOS gravedades de la ROM (G1 subiendo, G2 bajando).
            # Cuando G2 > G1 el pico del rebote crece: la salida se lanza con G1
            # (mas floja) y el impacto llega con G2 (mas fuerte), asi que
            # h' = h * e^2 * G2/G1. Medido en la sonda de rebotes (tools/
            # sonda_rebote.gd) con los golpes 9, 10 y 15 (G1/G2 = 3/56, 2/52 y
            # 5/52): 0.812 -> 0.860 -> 1.089 -> 1.389 m, o sea la pelota pica
            # cada vez mas alto y ya no muere.
            #
            # La correccion sqrt(G1/G2) deja el pico en e^2 (0.446) sin tocar la
            # forma subida/bajada de la ROM, y vale 1 cuando G1 >= G2 (los otros
            # 21 golpes y el saque medido en WRAM, G1=41 / G2=19, no cambian).
            #
            # SOLO A PARTIR DEL SEGUNDO REBOTE: el primero es el que la ROM mide
            # (restitucion pura) y es el que decide si el punto sigue vivo; el
            # corrector solo tiene que impedir que la serie se desboque.
            correccion = 1.0
            if b.bounces > 0:
                correccion = min(1.0, math.sqrt(b.g1 / max(b.g2, 0.001)))
            b.vy = -b.vy * e * correccion
            # friccion tangencial
            b.vx *= s.friction
            b.vz *= s.friction
            # topspin acelera hacia delante, backspin frena
            b.vz += spin_impulso * b.vz * 0.5 if abs(b.vz) > 0.01 else 0.0
            b.bounces += 1
            b.last_bounce_side = b.z
            b.spin *= s.spin_gain
            self.events.append(f'bounce_{b.bounces}')
            if b.vy < 0.25 and abs(b.vz) < 0.4:
                # casi muerta
                b.vy = 0.0
                if b.bounces >= 2:
                    b.alive = False
                    self.events.append('dead')
        else:
            b.vy = 0.0
            b.vx *= 0.985
            b.vz *= 0.985
            self.events.append('roll')

    # ------------------------------------------------------------------
    def guardar_prev(self):
        b = self.ball
        self._prev_x, self._prev_y, self._prev_z = b.x, b.y, b.z