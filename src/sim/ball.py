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
BOUNCE_G_PER_VY = 3.28125  # ROM $81:93B4..$93CC: 60 * 14 / 256 (s^-1)
PICADO_VY_CAP = 8.53       # ROM $81:939E..$93A9 ($14C2 = 512 subpx/f)


def resolver_rebote_rom(vy_in_val: float, g1_cur: float, g2_cur: float,
                        bounces_cur: int, picado: bool, restitution: float):
    """Calcula el rebote vertical y la gravedad post-pique segun ROM ($81:937A..$93E3)."""
    vy_abs = abs(vy_in_val)
    if bounces_cur == 0:
        saturado = False
        picado_out = picado
        if picado:
            picado_out = False
            if vy_abs > PICADO_VY_CAP:
                vy_abs = PICADO_VY_CAP
                saturado = True
        vy_out = vy_abs * restitution
        g_bounce = max(16.0, BOUNCE_G_PER_VY * vy_out) if saturado else max(g2_cur, BOUNCE_G_PER_VY * vy_out)
        return vy_out, g_bounce, g_bounce, picado_out
    return vy_abs * restitution, g1_cur, g2_cur, picado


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
    court_key: str = ''
    terrain_mode: int = 0
    terrain_timer: int = 0
    wall_cd: float = 0.0
    cliff_ledge_cd: float = 0.0
    terrain_event_pos: tuple[float, float, float] | None = None

    def speed(self) -> float:
        return math.sqrt(self.vx * self.vx + self.vy * self.vy + self.vz * self.vz)

    def reset(self):
        ck = self.court_key
        self.__init__(court_key=ck)


class BallSim:
    def __init__(self, surface: Surface | None = None, fixed_dt: float = 1 / 60.0,
                 court_key: str = ''):
        self.surface = surface or SURFACES['hard']
        self.fixed_dt = fixed_dt
        self.ball = Ball(court_key=court_key)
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
        b.terrain_mode = 0
        b.terrain_timer = 0
        b.wall_cd = 0.0
        b.cliff_ledge_cd = 0.0
        b.terrain_event_pos = None

    # ------------------------------------------------------------------
    def step(self, dt: float | None = None, net_check=True):
        dt = dt or self.fixed_dt
        if self.ball.terrain_mode in (2, 6):
            self.ball.terrain_timer += 1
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
        if b.wall_cd > 0.0:
            b.wall_cd = max(0.0, b.wall_cd - dt)
        if b.cliff_ledge_cd > 0.0:
            b.cliff_ledge_cd = max(0.0, b.cliff_ledge_cd - dt)
        if b.terrain_mode == 6:
            drag_w = math.pow(230.0 / 256.0, dt * 60.0)
            b.vx *= drag_w
            b.vz *= drag_w
            b.vy = 0.0
            b.x += b.vx * dt
            b.z += b.vz * dt
            b.y = BALL_R
            if abs(b.vx) < 0.35 and abs(b.vz) < 0.35:
                b.vx = 0.0
                b.vz = 0.0
                b.alive = False
                self.events.append('dead')
            return

        # En rodadura sobre el suelo tras el 2do pique, no aplicar gravedad hacia abajo
        # ni provocar micro-rebotes de subpaso: desaceleracion continua por rodadura.
        if (b.terrain_mode not in (12, 14)
                and b.bounces >= 2 and b.y <= BALL_R + 1e-6 and abs(b.vy) <= 1e-6):
            pz_r = b.z
            f_roll = math.pow(0.95, dt * 60.0)
            b.vx *= f_roll
            b.vz *= f_roll
            b.x += b.vx * dt
            b.z += b.vz * dt
            b.y = BALL_R
            if net_check and self._net_skip <= 0 and self._cruza_red(b, pz_r, BALL_R):
                self._resolver_red(b)
            self._resolver_terreno(b, dt)
            if not b.alive:
                return
            if b.terrain_mode not in (12, 14) and abs(b.vx) < 0.25 and abs(b.vz) < 0.25:
                b.vx = 0.0
                b.vz = 0.0
                b.alive = False
                self.events.append('dead')
            return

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

        # --- limites y accidentes de pista ($7E:9000)
        self._resolver_terreno(b, dt)

        # --- suelo
        if b.terrain_mode not in (2, 6, 12, 14):
            if b.y <= BALL_R:
                self._resolver_suelo(b)

    # ------------------------------------------------------------------
    def _resolver_terreno(self, b: Ball, dt: float):
        if not b.court_key or not b.alive:
            return
        from .court import mundo_512_desde_xzy, terreno_en_512
        wx, wy, scr_wy, k_v = mundo_512_desde_xzy(b.x, max(0.0, b.y - BALL_R), b.z)
        if b.terrain_mode in (12, 14):
            scr_wy = wy - (b.y - BALL_R) * k_v
            tid = terreno_en_512(b.court_key, wx, wy)
            if tid in (0x18, 0x19) and b.cliff_ledge_cd <= 0.0 and b.vy < 0.0:
                y_px = (b.y - BALL_R) * k_v
                if (tid == 0x18 and y_px <= 0.0) or (tid == 0x19 and y_px < -8.0):
                    b.vy = -b.vy
                    b.cliff_ledge_cd = 0.06
                    self.events.append('rock_ledge')
            if b.y < -18.0 or scr_wy > 535.0 or wx < -32.0 or wx > 544.0:
                b.alive = False
                self.events.append('dead')
            return

        tid = terreno_en_512(b.court_key, wx, wy)
        on_ground = b.y <= BALL_R + 0.06
        at_floor = b.y <= BALL_R + 1e-6
        if tid == 0x0A and at_floor:
            b.vx = 0.0
            b.vy = 0.0
            b.vz = 0.0
            b.y = BALL_R
            b.terrain_mode = 2
            b.terrain_timer = 0
            b.terrain_event_pos = (b.x, b.y, b.z)
            b.bounces += 1
            b.alive = False
            self.events.append('pond_splash')
            return
        if tid == 0x0B:
            if b.terrain_mode == 0:
                b.terrain_mode = 4
                self.events.append('vanish')
            return
        if tid in (0x0C, 0x0D, 0x0E, 0x0F) or (tid in (0x12, 0x13, 0x14, 0x15) and on_ground):
            wdir = tid - 6 if tid >= 0x12 else tid
            if b.wall_cd <= 0.0:
                hit_ev = ''
                if wdir == 0x0C and b.vx > 0.0:
                    b.vx = -b.vx * 0.5
                    b.vz *= 0.5
                    hit_ev = 'wall_right'
                elif wdir == 0x0E and b.vx < 0.0:
                    b.vx = -b.vx * 0.5
                    b.vz *= 0.5
                    hit_ev = 'wall_left'
                elif wdir == 0x0D and b.vz > 0.0:
                    b.vz = -b.vz * 0.5
                    b.vx *= 0.5
                    hit_ev = 'wall_down'
                elif wdir == 0x0F and b.vz < 0.0:
                    b.vz = -b.vz * 0.5
                    b.vx *= 0.5
                    hit_ev = 'wall_up'
                if hit_ev:
                    b.wall_cd = 0.04
                    b.x += b.vx * dt
                    b.z += b.vz * dt
                    self.events.append(hit_ev)
            return
        if tid == 0x10 and at_floor:
            if b.terrain_mode != 6:
                b.terrain_mode = 6
                b.terrain_timer = 0
                b.terrain_event_pos = (b.x, b.y, b.z)
                b.vy = 0.0
                b.y = BALL_R
                b.bounces += 1
                self.events.append('sea_splash')
            return
        if tid == 0x16 and at_floor and b.terrain_mode == 0:
            b.terrain_mode = 12
            b.terrain_timer = 0
            b.bounces += 1
            self.events.append('cliff_fall')
            return
        if tid == 0x17 and at_floor and b.terrain_mode == 0:
            b.terrain_mode = 14
            b.terrain_timer = 0
            b.bounces += 1
            self.events.append('cliff_fall')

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
        micro_lim = max(1.0, 0.03 * b.g1) if b.bounces >= 2 else 0.05
        if b.vy < -micro_lim:
            vy_out, g1_new, g2_new, pic_new = resolver_rebote_rom(
                b.vy, b.g1, b.g2, b.bounces, b.flag_saque_picado, s.restitution
            )
            b.vy = vy_out
            b.g1 = g1_new
            b.g2 = g2_new
            b.flag_saque_picado = pic_new
            # ROM $81:93E5..$940D: friccion tangencial pura por superficie
            b.vx *= s.friction
            b.vz *= s.friction
            b.bounces += 1
            b.last_bounce_side = b.z
            b.spin *= s.spin_gain
            self.events.append(f'bounce_{b.bounces}')
            if b.bounces >= 2 and b.vy < max(0.65, 0.025 * b.g1):
                b.vy = 0.0
            if b.vy < 0.25 and abs(b.vz) < 0.4:
                # casi muerta
                b.vy = 0.0
                if b.bounces >= 2:
                    b.alive = False
                    self.events.append('dead')
        else:
            b.vy = 0.0
            self.events.append('roll')

    # ------------------------------------------------------------------
    def guardar_prev(self):
        b = self.ball
        self._prev_x, self._prev_y, self._prev_z = b.x, b.y, b.z