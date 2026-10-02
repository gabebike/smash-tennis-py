"""
player.py - Jugador: movimiento, golpe, buceo e IA.

Controles (manual europeo, verificado):
  DIRECCION PAD  -> mueve al jugador Y dirige la pelota
  (A)           -> golpe potente / lanza la pelota al aire
  (B)           -> golpe debil / lanza la pelota al aire
  (X)           -> lob / lanza la pelota al aire
  (Y)           -> igual que (A)
  START         -> pausa / marcador en el saque

Secuencia de saque (verbatim del manual):
  1. Mover con <-/-> hasta la posicion de saque
  2. Pulsar ABAJO -> el jugador hace botar la pelota
  3. Pulsar A/B/X/Y -> lanza la pelota al aire
  4. Pulsar <-/-> durante el vuelo -> la direccion cambia poco a poco
     segun cuanto tiempo se mantenga pulsada la cruceta
  5. Golpear mientras esta en el aire

Ademas: "Algunos jugadores iran hasta bucear para ir a buscar la pelota,
segun el tiempo y la distancia... pero hay que tener cuidado: despues de
golpear la pelota tardan un tiempo en levantarse".
"""

from __future__ import annotations

import math

from . import court

IA_HUMANO = -1
IA_JUGADOR = 0

VEL_BASE = 6.2            # m/s
ACEL = 34.0
FRENO = 26.0
ALCANCE_RAQUETA = 1.05    # m desde el centro del cuerpo
ALCANCE_LUNGE = 1.85
RADIO_CUERPO = 0.34


class Player:
    def __init__(self, idx: int, ch, lado: int, equipo: int,
                 humano: bool, rng):
        self.idx = idx
        self.ch = ch
        self.lado = lado          # +1 abajo, -1 arriba
        self.equipo = equipo
        self.humano = humano
        self.rng = rng
        self.arm = ch.arm
        self.vel = ch.speed

        self.x = 0.0
        self.y = 0.0
        self.z = 3.6 * lado
        self.vx = 0.0
        self.vz = 0.0
        self.en_saque = False
        self.sacando = False
        self.puede_golpear = False
        self.swing_t = 0.0
        self.bucle_swing = 0.0
        self.dive_t = 0.0
        self.caido = 0.0
        self.dir_actual = 0.0
        self.dibujar_dpad = 0.0
        self.puntos = 0

    # ------------------------------------------------------------------
    @property
    def vel_actual(self) -> float:
        v = math.hypot(self.vx, self.vz)
        return v

    def update(self, dt: float, partido):
        if not self.humano:
            self.ia(dt, partido)

        # friccion
        f = FRENO * dt
        if abs(self.vx) <= f:
            self.vx = 0.0
        else:
            self.vx -= math.copysign(f, self.vx)
        if abs(self.vz) <= f:
            self.vz = 0.0
        else:
            self.vz -= math.copysign(f, self.vz)

        self.x += self.vx * dt
        self.y += self.vy if hasattr(self, 'vy') else 0.0
        self.z += self.vz * dt

        # limites: no cruzar la red
        hw = court.half_width(partido.dobles)
        lim = court.BASELINE_HALF + 0.9
        self.x = max(-hw - 1.1, min(hw + 1.1, self.x))
        if self.lado > 0:
            self.z = max(0.35, min(lim, self.z))
        else:
            self.z = max(-lim, min(-0.35, self.z))

        if self.swing_t > 0:
            self.swing_t -= dt
        if self.bucle_swing > 0:
            self.bucle_swing -= dt
        if self.dive_t > 0:
            self.dive_t -= dt
            if self.dive_t <= 0:
                self.caido = 0.9
        if self.caido > 0:
            self.caido -= dt
            if self.caido <= 0:
                self.z = 3.6 * self.lado if abs(self.z) < 1.0 else self.z

    # ------------------------------------------------------------------
    def mover(self, dx: int, dz: int, partido):
        if self.caido > 0:
            return
        spd = VEL_BASE * self.vel
        if dx:
            self.vx += (ACEL * dt_safe()) * dx * 0.6
            self.vx = max(-spd, min(spd, self.vx))
        if dz:
            self.vz += (ACEL * dt_safe()) * dz * 0.6
            self.vz = max(-spd, min(spd, self.vz))
        self.dibujar_dpad = 0.12

    def mirar(self, d: float):
        self.dir_actual = d

    # ------------------------------------------------------------------
    def puede_alcanzar(self, bx: float, bz: float, by: float) -> bool:
        if self.caido > 0:
            return False
        r = ALCANCE_RAQUETA + (ALCANCE_LUNGE - ALCANCE_RAQUETA) * \
            min(1.0, self.vel_actual / 5.0)
        d = math.hypot(bx - self.x, bz - self.z)
        return d <= r + RADIO_CUERPO

    def intentar_golpe(self, partido, boton: str) -> bool:
        if self.caido > 0 or self.swing_t > 0:
            return False
        b = partido.ball.ball
        if not self.puede_alcanzar(b.x, b.z, b.y):
            return False
        d = math.hypot(b.x - self.x, b.z - self.z)
        alcance = ALCANCE_RAQUETA + (ALCANCE_LUNGE - ALCANCE_RAQUETA) * \
            min(1.0, self.vel_actual / 5.0)
        # sweet spot: cerca del centro de la zona de golpe
        rel = d / max(alcance, 0.01)
        idx = partido.golpear(self, boton, self.dir_actual,
                              potencia_extra=0.7 + 0.3 * (1.0 - min(1.0, rel)))
        self.swing_t = 0.30
        self.bucle_swing = 0.22
        return idx is not None

    def bucear(self):
        if self.caido > 0 or self.dive_t > 0 or self.swing_t > 0:
            return
        self.dive_t = 0.55

    # ------------------------------------------------------------------
    def ai_serve_setup(self, partido):
        """Colocarse en posicion de saque y, si ya esta, lanzar el toss."""
        from .match import Estado
        cx, cz = court.service_center(self.lado > 0, partido.dobles)
        self.x += (cx - self.x) * 0.12
        self.z += (cz - self.z) * 0.12
        if abs(self.x - cx) < 0.30 and abs(self.z - cz) < 0.30:
            # contador propio para no depender de la probabilidad por frame
            self._serve_ready = getattr(self, '_serve_ready', 0) + 1
            if self._serve_ready > 20:
                partido.lanzar_toss(self)

    def ia(self, dt: float, partido):
        from .match import Estado
        b = partido.ball.ball
        st = partido.estado

        if st == Estado.ESPERA_SAQUE:
            if partido.serve_index == self.idx:
                self.ai_serve_setup(partido)
            else:
                self.ai_posicionar(dt, partido, b)
            return

        if st in (Estado.TOSS, Estado.SAQUE):
            if partido.serve_index == self.idx:
                # Colocarse DETRAS de la pelota para sacar (manual: se mueve
                # a la posicion de saque, tira al aire y golpea). Hay que ir
                # hacia la pelota, no a un z fijo.
                # La pelota esta en el aire: hay que estar bajo y cerca.
                objetivo_x = b.x - self.lado * 0.15
                objetivo_z = b.z - self.lado * 0.75
                dx = objetivo_x - self.x
                dz = objetivo_z - self.z
                d = math.hypot(dx, dz)
                if d > 0.12:
                    spd = VEL_BASE * self.vel
                    self.vx += (dx / d) * ACEL * dt * 0.6
                    self.vz += (dz / d) * ACEL * dt * 0.6
                    self.vx = max(-spd, min(spd, self.vx))
                    self.vz = max(-spd, min(spd, self.vz))
                # Apuntar al cuadro de saque DIAGONAL del receptor.
                #
                # Antes usaba atan2(-b.x, -lado): el segundo termino era una
                # magnitud de 1 en vez de la distancia real hasta el objetivo,
                # asi que el angulo salia enorme (unos 65 grados) y la
                # pelota se iba lateralmente fuera de la pista.
                tx = -b.x * 0.8 if abs(b.x) > 0.1 else 0.0
                tz = -b.z * 0.92
                self.dir_actual = math.atan2(tx - b.x, tz - b.z)
                # golpear cuando la pelota esta en el punto alto
                if b.y > 1.15 and b.vy > 0 and self.swing_t <= 0:
                    self.intentar_golpe(partido, 'A')
            else:
                self.ai_posicionar(dt, partido, b)
            return

        # rally
        self.ai_posicionar(dt, partido, b)
        if self.puede_alcanzar(b.x, b.z, b.y):
            # elegir boton segun altura y distancia a la red
            cerca = abs(b.z) < 3.2
            alt = b.y
            if b.z * self.lado < 0 and alt > 1.7 and cerca:
                boton = 'A'
            elif alt > 1.2:
                boton = 'A'
            elif alt < 0.45:
                boton = 'X'
            else:
                boton = 'A' if self.rng.random() < 0.7 else 'B'
            # apuntar al hueco: al lado contrario
            self.dir_actual = self._apuntar(partido, b)
            self.intentar_golpe(partido, boton)

    # ------------------------------------------------------------------
    def _apuntar(self, partido, b) -> float:
        """Direccion del golpe, en angulo de MARCO DE MUNDO (ver golpear()).

        Apunta al hueco del lado contrario, con algo de dispersion: una IA
        que nunca falla produce rallies de 25 golpes de media y un arbitro
        que no llama nunca, que no es tennis. El error crece cuando el
        objetivo esta lejos, que es cuando un humano fallaria.
        """
        hw = court.half_width(partido.dobles)
        # alternar lado para no quedarse siempre en la misma diagonal
        signo = -1 if (self.idx % 2 == 0) else 1
        if self.rng.random() < 0.35:
            signo = -signo
        # dentro del campo, sin pegarse a la linea
        objetivo_x = signo * hw * self.rng.uniform(0.35, 0.72)
        objetivo_z = -(self.rng.uniform(4.2, 9.5) * self.lado)

        dx = objetivo_x - self.x
        dz = objetivo_z - self.z
        ang = math.atan2(dx, dz)

        # dispersion, mayor cuanto mas lejos esta el objetivo
        d = math.hypot(dx, dz)
        ang += self.rng.gauss(0.0, 0.035 + 0.010 * d)
        return ang

    def ai_posicionar(self, dt: float, partido, b):
        """Colocarse para interceptar la pelota en su lado.

        Antes apuntaba al punto de caida con un sesgo del 18% al centro, lo
        que garantizaba llegar corto: la pelota ya habia rebotado y el
        receptor no podia devolverla.

        Lo que faltaba ademas era FIJAR el objetivo. recalculando
        intercepcion() cada frame el punto va moviendose con la pelota y el
        jugador se queda oscilando sin llegar a ninguna parte. Ahora el
        objetivo se recalcula solo cuando cambia la situacion (la pelota
        cruza hacia nuestro lado, rebota, o el objetivo envejece).
        """
        hw = court.half_width(partido.dobles)
        cruza_hacia_mi = (b.z + b.vz * 0.25) * self.lado > 0.0
        viejo = getattr(self, '_obj', None)
        edad = partido.t - getattr(self, '_obj_t', -99.0)

        if viejo is None or not cruza_hacia_mi or edad > 0.35:
            obj = intercepcion(b, self.lado)
            if obj is not None:
                self._obj = obj
                self._obj_t = partido.t
            elif not cruza_hacia_mi:
                # la pelota no va a venir a nuestro lado: posicion de espera,
                # ligeramente abierta hacia donde esta la pelota
                self._obj = (max(-hw - 0.4, min(hw + 0.4, b.x * 0.45)),
                             2.2 * self.lado)
                self._obj_t = partido.t
            # si cruza hacia mi pero aun no hay punto valido, se conserva el
            # objetivo anterior: es mejor commitirse que perseguir la pelota
            viejo = getattr(self, '_obj', None)

        px, pz = viejo if viejo else (0.0, 2.2 * self.lado)
        px = max(-hw - 0.4, min(hw + 0.4, px))
        if pz * self.lado < 0.35:
            pz = 0.8 * self.lado

        dx = px - self.x
        dz = pz - self.z
        d = math.hypot(dx, dz)
        if d > 0.25:
            # acelerar con mas fuerza cuanto mas lejos este el objetivo:
            # sin esto el jugador se queda corto en los golpes largos
            prisa = min(1.0, d / 2.5)
            self.vx += (dx / d) * ACEL * dt * (0.6 + 0.9 * prisa)
            self.vz += (dz / d) * ACEL * dt * (0.6 + 0.9 * prisa)
            spd = VEL_BASE * self.vel
            self.vx = max(-spd, min(spd, self.vx))
            self.vz = max(-spd, min(spd, self.vz))
        if abs(dz) > 0.15:
            self.dir_actual = math.atan2(dx, dz)

    @staticmethod
    def _predecir(b, partido) -> tuple[float, float]:
        """Prediccion simple: donde tocara el suelo."""
        if b.vy >= -0.05 and b.y > 0.2:
            return b.x, b.z
        vy, y = b.vy, b.y
        t = 0.0
        while t < 3.0:
            t += 1 / 60
            vy -= 9.81 * (1 / 60)
            y += vy * (1 / 60)
            if y <= 0.033 and vy < 0:
                break
        return b.x + b.vx * t, b.z + b.vz * t


def dt_safe() -> float:
    return 1 / 60


# ----------------------------------------------------------------------
def intercepcion(b, lado: int, max_t: float = 2.5):
    """PRIMER punto del vuelo que cae en el lado del jugador y a una altura
    golpeable. Devuelve (x, z) o None.

    Esto es lo que arregla los rallies de 2-3 golpes. La IA apuntaba al punto
    de caida en el suelo (demasiado tarde: la pelota ya ha rebotado) y con un
    sesgo del 18% hacia el centro, asi que llegaba siempre corto. Y como la
    pelota va a ~19 m/s contra 6,2 m/s del jugador, hay que estar YA colocado
    cuando llega en vez de correr a por ella.

    Replica la fisica real de ball.py (gravedad + drag cuadratico + rebote)
    para que la prediccion case con la simulacion.
    """
    from .ball import AIR_RHO, AREA, BALL_R, CD, G, MASS
    kd = 0.5 * AIR_RHO * CD * AREA / MASS

    x, y, z = b.x, b.y, b.z
    vx, vy, vz = b.vx, b.vy, b.vz
    dt = 1 / 120
    pasos = int(max_t / dt)

    for _ in range(pasos):
        sp = math.sqrt(vx * vx + vy * vy + vz * vz)
        kk = kd * sp
        vx += -kk * vx * dt
        vy += (-G - kk * vy) * dt
        vz += -kk * vz * dt
        x += vx * dt
        y += vy * dt
        z += vz * dt
        if y <= BALL_R:
            y = BALL_R
            vy = -vy * 0.78
            vx *= 0.86
            vz *= 0.86
        if z * lado > 0.30 and 0.04 <= y <= 1.75:
            return x, z
    return None
