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

# Altura minima a la que la IA decide pegar a la pelota.
#
# Es el parametro que mas pesa en quien gana el punto. Medido (con el mismo
# personaje en los dos lados, para que la habilidad no influya): con 0.55 m
# gana el que saca el 96% de los puntos, y en tenis real es del 55-60%. La
# causa es que a 0.55 m, recien rebotada y alejandose, la elevacion que hace
# falta para pasar la red convierte la devolucion en un globo lento que el
# servidor recupera sin esfuerzo.
#
# Subirlo hace que el receptor espere a que la pelota llegue a la cintura y
# la devuelva desde mas cerca de su linea de fondo, que es lo que hace un
# jugador de verdad. Lo que pone el liston lo decide diag_saque.py.
ALT_MIN_CONTACTO = 0.55

VEL_BASE = 6.2            # m/s
ACEL = 34.0
FRENO = 26.0
# ALCANCE MEDIDO EN EL ROM, NO SUPUESTO (romtools/hitbox.py)
#
# Se midieron los 2400 frames de la pista noche (m7probe/t) y los 1800 de
# otro tramo del mismo partido (m7probe/q), que no se solapan (medido por
# hash: 0 frames identicos entre las dos).  En cada frame esta la pelota y su
# sombra (-> mundo con la camara calibrada) y las PIERNAS de los dos
# jugadores (-> el centro del cuerpo real, no el de la bounding box, que se
# come el brazo y la raqueta justo al golpear).  El rebote no invierte el
# sentido de z y la devolucion si, asi que cada inversion de vz es un golpe.
# De 17+8 inversiones salen 11 golpes medibles (el resto: la red, la pelota
# fuera de linea o detras de la linea de fondo, donde la sombra ya no es
# fiable).  Distancia en el plano del suelo pelota<->cuerpo:
#
#   de pie  (n=10):  min 0,66  mediana 1,33  max 1,52 m     <- 1,50 m
#   buceo   (n=1):   2,55 m en q328, donde la pose cambia de 21 px a 40 px
#                    de ancho UN frame despues del giro          <- 2,55 m
#
# Antes aqui ponia 1,05 + 1,85 escalando con la velocidad hasta 2,19 m en
# carrera: sin una sola medida que lo respaldara, y con 10 golpes de pie
# ninguno por encima de 1,52 m.  El alcance NO depende de la velocidad.
ALCANCE_RAQUETA = 1.16    # m desde el centro del cuerpo (+ RADIO_CUERPO = 1,50)
ALCANCE_BUCEO = 2.21      # mientras dura la inmersion (+ RADIO_CUERPO = 2,55)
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
        # La fuerza motriz debe vencer el FRENO para que la aceleracion efectiva sea ACEL.
        # Con el '* 0.6' anterior (34*0.6 = 20.4 < FRENO 26.0), la friccion en update()
        # cancelaba la aceleracion a 0 en el mismo frame y el personaje quedaba paralizado.
        if dx:
            self.vx += (ACEL + FRENO) * dt_safe() * float(dx)
            self.vx = max(-spd, min(spd, self.vx))
        if dz:
            self.vz += (ACEL + FRENO) * dt_safe() * float(dz)
            self.vz = max(-spd, min(spd, self.vz))
        self.dibujar_dpad = 0.12

    def mirar(self, d: float):
        self.dir_actual = d

    # ------------------------------------------------------------------
    def alcance_efectivo(self) -> float:
        """Radio real de golpe, en metros, ya con RADIO_CUERPO.

        1,50 m de pie; 2,55 m mientras se bucea (ambos medidos en el ROM).
        """
        if self.caido > 0:
            return 0.0
        if self.dive_t > 0:
            return ALCANCE_BUCEO + RADIO_CUERPO
        return ALCANCE_RAQUETA + RADIO_CUERPO

    def puede_alcanzar(self, bx: float, bz: float, by: float) -> bool:
        if self.caido > 0:
            return False
        r = self.alcance_efectivo()
        d = math.hypot(bx - self.x, bz - self.z)
        return d <= r

    def intentar_golpe(self, partido, boton: str, dir_apuntado: float = -999.0) -> bool:
        if self.caido > 0 or self.swing_t > 0:
            return False
        b = partido.ball.ball
        d = math.hypot(b.x - self.x, b.z - self.z)
        alcance_max = ALCANCE_BUCEO + RADIO_CUERPO
        if not self.puede_alcanzar(b.x, b.z, b.y):
            if self.ia != IA_HUMANO and d <= alcance_max and b.y >= ALT_MIN_CONTACTO and b.y <= 1.40 and self.dive_t <= 0.0:
                self.bucear()
            return False
        # Asistencia de posicionamiento / magnetismo al golpear:
        # Solo para la IA. Para el humano respetamos su posicion lateral (x)
        # para permitir posicionarse a la izquierda o derecha de la bola y cruzarla.
        if self.ia != IA_HUMANO:
            if d > 0.10:
                self.x += (b.x - self.x) * 0.35
                self.z += (b.z - self.z) * 0.35
                d = math.hypot(b.x - self.x, b.z - self.z)
        alcance = self.alcance_efectivo()
        # sweet spot: cerca del centro de la zona de golpe. El rango es
        # estrecho (0.94..1.00) porque el valor de la tabla de golpes ES la
        # velocidad real en pista; antes iba de 0.70 a 1.00 y se perdia el 30%
        # de la velocidad en el sweet spot, con lo que el mismo golpe salia a
        # 9.6 m/s cuando la tabla decia 17.
        rel = d / max(alcance, 0.01)
        dir_final = dir_apuntado if dir_apuntado != -999.0 else self.dir_actual
        self.dir_actual = dir_final
        idx = partido.golpear(self, boton, dir_final,
                              potencia_extra=0.94 + 0.06 * (1.0 - min(1.0, rel)))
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
                # Golpear el saque en el CENIT, no al subir.
                # Antes era "b.y > 1.15 and b.vy > 0", o sea en cuanto
                # pasaba por 1.15 m subiendo: la pelota salia de 1.14 m de
                # altura y a 36 m/s caia antes de llegar a la red (rebote en
                # z=0.11, sin cruzar nunca). Desde 2.6 m el alcance son 18.8 m
                # y cae dentro del cuadro de saque.
                if (b.y > 2.30 and b.vy < 1.2 and b.vy > -3.0
                        and self.swing_t <= 0):
                    self.intentar_golpe(partido, 'A')
            else:
                self.ai_posicionar(dt, partido, b)
            return

        # rally
        #
        # IMPORTANTE: sin esta guarda la IA seguia jugando con la pelota
        # muerta. En PUNTO y FIN_PARTIDO no hay saque ni rally, pero el codigo
        # caia al bloque de abajo, llamaba a golpear() en cuanto podia
        # alcanzar el bolon que ya no estaba en juego, y golpear() pone
        # estado = RALLY: el punto se resucitaba 0.58 s despues de terminar
        # (se ve en diag_puntos: despues de un punto a los 2.6 s_framework el
        # estado volvia a rally con la pelota en z=1.68, y la secuencia se
        # repitia). Medido: 634 golpes acumulados "por punto".
        if st != Estado.RALLY:
            return

        self.ai_posicionar(dt, partido, b)
        #
        # Un saque a 36 m/s NO se devuelve de volea: hay que dejar que
        # rebote. Antes la IA lo hacia, porque el punto de "emergencia" de
        # intercepcion() cae justo en la red (0.4 m): en cuanto la pelota
        # cruzaba, el receptor la tenia a 2.5 m y la remataba desde ahi, a
        # 29 m/s y a 1 m de la cinta. Medido: el punto se acababa en el
        # primer vaiven, con mediana de 0 golpes por punto.
        #
        # La regla: si la pelota aun no ha rebotado, esta junto a la red y
        # va rapido, no se toca. El jugador solo corre 5 m/s.
        volley = b.bounces > 0 or abs(b.z) > 2.2 or b.speed() < 24.0
        # Y no se toca una pelota que esta al otro lado de la red. El jugador
        # esta a 0.35 m de la cinta y la raqueta llega 1.4-2.2 m, o sea que
        # sin esta guarda pegaba pelotas situadas en el campo contrario,
        # justo en el plano de la red, y ahi no hay espacio ni para pasar la
        # cinta: el golpe salia a 58 grados de elevacion (medido) y la pelota
        # se quedaba muerta rebotando en la red una y otra vez.
        en_mi_campo = b.z * self.lado > -0.5
        # Y no se toca una pelota que se aleja. La raqueta llega 1.4-2.2 m y
        # el jugador esta a 0.35 m de la cinta, asi que en cuanto la pelota
        # pasa cerca de la red el alcance la daba por alcanzable y se
        # golpeaba en carrera hacia el campo contrario, a 8-12 m/s (la
        # velocidad se limita al espacio que queda, y pegado a la red no hay
        # espacio). Medido: mediana de 10 m/s en el golpe contra los 25.8 del
        # original, con la distribucion partida en dos: 8-12 desde la red y
        # 30-35 de fondo.
        #
        # Regla: se golpea lo que VIENE hacia el jugador, o lo que ya ha
        # rebotado y va despacio. Ojo con el signo: el jugador de lado +1
        # juega en z>0, asi que "viene hacia el" es b.vz*lado POSITIVO.
        # Con el signo al reves el receptor no devolvia nunca el saque y solo
        # se jugaban los saques (medido: 120 puntos de 1 golpe, todos desde
        # z=12.2, solo familia SERVICE).
        viene = (b.vz * self.lado) > -0.5 or b.speed() < 8.0
        #
        # Y hay que ESPERAR a que la pelota suba. La raqueta llega a la
        # pelota en cuanto esta toca el suelo, asi que sin esto la IA
        # golpeaba a 0.12-0.22 m de altura, recien rebotada, y desde ahi no
        # hay arco posible para pasar una red que esta a 7.8 m y 0.92 m de
        # alto. Medido: 100 de 107 puntos acababan con la pelota parandose
        # en z=0.0, o sea yendo contra la red, siempre en el tercer golpe y
        # con el mismo patron:
        #   SAQUE(z=12.2) H-VOLLEY(z=-3.9, y=0.22) H-VOLLEY(z=7.8, y=0.12)
        # Un jugador de verdad deja rebotar y golpea a la altura de la
        # cintura. El liston exacto esta en ALT_MIN_CONTACTO, y lo fija
        # diag_saque.py midiendo el sesgo del saque.
        altura_ok = b.y > ALT_MIN_CONTACTO or (abs(b.z) < 3.0
                                                and b.y > ALT_MIN_CONTACTO * 0.64)
        if volley and en_mi_campo and viene and altura_ok and \
                self.puede_alcanzar(b.x, b.z, b.y):
            # elegir boton segun altura y distancia a la red
            cerca = abs(b.z) < 3.2
            alt = b.y
            if b.z * self.lado < 0 and alt > 1.7 and cerca:
                boton = 'A'
            elif alt < 0.45:
                boton = 'X'
            else:
                # El original reparte casi todo en golpes de fondo: su
                # distribucion de velocidad es estrecha (p25 22, p75 30 m/s).
                # Antes el boton suave salia en el 30% de los golpes y el
                # KYOUTUU en el 37% (medido), lo que hundia la mediana a
                # 8.7 m/s. Ahora el suave es el 12% y el lob el 8%.
                r = self.rng.random()
                boton = 'A' if r < 0.80 else ('B' if r < 0.92 else 'X')
            # apuntar al hueco: al lado contrario
            self.dir_actual = self._apuntar(partido, b)
            self.intentar_golpe(partido, boton)
        elif (volley and en_mi_campo and viene and altura_ok
              and self.swing_t <= 0 and self.caido <= 0
              and self.dive_t <= 0):
            # No llega de pie pero SI buceando: el alcance medido pasa de
            # 1,50 a 2,55 m. bucear() existia desde el principio y no tenia
            # ni una llamada. El disparo tiene que ser fino: medido con
            # diag_ia.py, las dos primeras versiones ("esta cerca" y
            # "viene hacia mi campo") buceaban por pelotas que ya habian
            # pasado de largo -vz*lado > 0 solo dice que la pelota va hacia
            # MI CAMPO, no hacia MI-: 28-44 buceos y el 41-47% de los puntos
            # perdidos con el jugador caido y el balon a 0,84-0,88 m.
            # Ahora se simula la pelota 0,5 s y solo se bucea si su punto
            # de maximo acercamiento cae dentro del alcance de buceo y a
            # altura golpeable: el buceo deja 0,9 s en el suelo y no se
            # puede regalar.
            bx2, by2, bz2 = b.x, b.y, b.z
            vx2, vy2, vz2 = b.vx, b.vy, b.vz
            e_s = partido.surface.restitution
            f_s = partido.surface.friction
            d_min = math.hypot(bx2 - self.x, bz2 - self.z)
            alto_ok = ALT_MIN_CONTACTO <= by2 <= 1.75
            for _ in range(30):          # 0,5 s a 60 Hz
                vy2 -= court.G_JUEGO / 60
                bx2 += vx2 / 60
                by2 += vy2 / 60
                bz2 += vz2 / 60
                if by2 <= 0.033:
                    by2 = 0.033
                    vy2 = -vy2 * e_s
                    vx2 *= f_s
                    vz2 *= f_s
                dd = math.hypot(bx2 - self.x, bz2 - self.z)
                if dd < d_min:
                    d_min = dd
                    alto_ok = ALT_MIN_CONTACTO <= by2 <= 1.75
            if (ALCANCE_RAQUETA + RADIO_CUERPO < d_min
                    <= ALCANCE_BUCEO + RADIO_CUERPO - 0.10
                    and alto_ok):
                self.bucear()

    # ------------------------------------------------------------------
    def _apuntar(self, partido, b) -> float:
        """Direccion del golpe, en angulo de MARCO DE MUNDO (ver golpear()).

        Apunta al hueco del lado contrario, con algo de dispersion: una IA
        que nunca falla produce rallies de 25 golpes de media y un arbitro
        que no llama nunca, que no es tennis. El error crece cuando el
        objetivo esta lejos, que es cuando un humano fallaria.

        Los rangos salen de una medida: en el original el 89% de la velocidad
        de la pelota es en profundidad y solo el 11% lateral
        (romtools/pelota8.py), o sea que los golpes salen casi rectos por el
        centro de la pista, con un angulo mediano de unos 7 grados respecto al
        eje. Antes el objetivo lateral iba hasta el 72% del ancho y el de
        profundidad se quedaba en 4.2 m, lo que daba un angulo mediano de 15
        grados y un 22% de velocidad lateral.
        """
        hw = court.half_width(partido.dobles)
        # alternar lado para no quedarse siempre en la misma diagonal
        signo = -1 if (self.idx % 2 == 0) else 1
        if self.rng.random() < 0.35:
            signo = -signo
        # dentro del campo, sin pegarse a la linea. El centro de apuntado va
        # de 0,12 a 1,23 m del eje (3-30% del medio ancho): la medida del
        # original son golpes casi rectos (11% lateral, ~7 grados). Con el
        # 55% de antes (2,26 m) mas la dispersion real (sigma 1,6 m a 17 m
        # de vuelo) la pelota caia 0,4-0,7 m fuera del costado en 121 de 268
        # puntos (45%: GORO 80 + WALL 41). El vuelo es de 16-18 m, no de
        # los 13 m que asume el angulo: cada metro de centro de apuntado se
        # paga 1,3 m en el rebote.
        objetivo_x = signo * hw * self.rng.uniform(0.03, 0.30)
        objetivo_z = -(self.rng.uniform(5.5, 10.5) * self.lado)

        # EL ANGULO SE CALCULA CONTRA UN LARGO NOMINAL DE VUELO (~13 m), no
        # contra la distancia al objetivo. La direccion solo controla el
        # LATERAL: el largo lo decide la fisica del golpe (velocidad,
        # elevacion, rebote), que _apuntar no conoce. Con atan2(dx, dz) el
        # mismo objetivo lateral daba un angulo 2-3 veces mayor cuando el
        # objetivo estaba cerca (dz=5,5) que cuando estaba lejos (dz=16):
        # medido, los 34+33 GORO de 243 puntos salian todos de golpes bajos
        # (altura 0,59-0,62) con elevacion forzada, vuelo de 16-18 m y
        # 27-38% de velocidad lateral. Con el largo nominal el lateral
        # aterriza donde se apunta.
        dx = objetivo_x - self.x
        dz = objetivo_z - self.z
        ang = math.atan2(dx, -13.0 * self.lado)

        # TOPE DE ANGULO LATERAL. La medida del original (89% de la
        # velocidad en profundidad, 11% lateral = 6,3 grados) describe
        # golpes casi rectos; sin tope, un jugador escorado a un lado
        # apuntaba a la esquina contraria con 17-25 grados y 29-42% de
        # velocidad lateral. Medido con diag_ia.py: los GORO/WALL (pelota
        # fuera por el costado) eran 63 de 275 puntos (23%). Con el tope en
        # 12 grados el lanzamiento no puede irse de pista por el costado
        # salvo por la dispersion.
        eje = 0.0 if dz > 0 else math.pi
        desv = (ang - eje + math.pi) % (2 * math.pi) - math.pi
        tope = 0.21
        ang = eje + max(-tope, min(tope, desv))

        # dispersion, mayor cuanto mas lejos esta el objetivo
        d = math.hypot(dx, dz)
        ang += self.rng.gauss(0.0, 0.018 + 0.0045 * d)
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

        intercepcion() ya devuelve un punto al que el jugador LLEGA con su
        velocidad real, asi que aqui no hay que recortar nada. El recorte
        del 22% era el parche a que intercepcion devolviera puntos
        inalcanzables; medido con diag_ia.py dejaba al jugador a 2,28 m del
        balon con 1,73 m de alcance (0 de 351 puntos con un solo frame en
        alcance).
        """
        hw = court.half_width(partido.dobles)
        cruza_hacia_mi = (b.z + b.vz * 0.25) * self.lado > 0.0
        viejo = getattr(self, '_obj', None)
        edad = partido.t - getattr(self, '_obj_t', -99.0)
        # ¿ha cambiado el sentido de la pelota? Con edad > 0.35 a secas, la
        # espera se refrescaba cada frame mientras la pelota se alejaba
        # (cruza == False) y, en el instante en que empezaba a venir, el
        # objetivo seguia siendo la espera vieja 0.35 s mas. A 25 m/s son
        # 8,7 m: medido con diag_ia.py, el que debia devolver arrancaba
        # tarde, fijaba luego una "emergencia" corta junto a la red o una
        # espera ya pasada y no llegaba NI UN FRAME a su alcance.
        flanco = cruza_hacia_mi != getattr(self, '_obj_cruza', False)

        if viejo is None or not cruza_hacia_mi or edad > 0.35 or flanco:
            # velocidad conservadora: VEL_BASE*vel da 5,1-7,6 m/s de tope,
            # pero el jugador arranca parado y corrige la direccion; con el
            # 90% del tope el punto que devuelve intercepcion se cumple.
            obj = intercepcion(b, self.lado, self.x, self.z,
                               VEL_BASE * self.vel * 0.9, 2.5,
                               partido.surface)
            if obj is not None:
                self._obj = (obj[0], obj[1])
                self._obj_t = partido.t
            elif not cruza_hacia_mi:
                # Posicion de espera: DETRAS de la linea de servicio, y
                # casi en su propia linea de fondo.
                #
                # Medido: con el receptor a 7.2 m de la red el sesgo del
                # saque era del 88-100%: no devolvia NUNCA. No es que pegase
                # mal, es que no llegaba. El saque rebota en z=-4.66 y a
                # partir de ahi la pelota va a 18.6 m/s alejandose; llega a
                # 1.2 m de altura en z=-12.5, y el jugador tendria que
                # recorrer 5 m en medio segundo, o sea 10 m/s, cuando corre
                # a 5.1. Estando a 10.6 m le sale al paso.
                self._obj = (max(-hw - 0.4, min(hw + 0.4, b.x * 0.30)),
                             10.6 * self.lado)
                self._obj_t = partido.t
            # si cruza hacia mi pero aun no hay punto valido, se conserva el
            # objetivo anterior: es mejor commitirse que perseguir la pelota
            self._obj_cruza = cruza_hacia_mi
            viejo = getattr(self, '_obj', None)

        px, pz = viejo if viejo else (0.0, 10.6 * self.lado)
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
        """Prediccion simple: donde tocara el suelo.

        La gravedad es la del JUEGO (32 m/s^2), no la de la Tierra: con 9.81
        la IA predecía un punto de caida 1.8 veces mas lejos de lo que era, y
        por eso corria a destiempo.
        """
        if b.vy >= -0.05 and b.y > 0.2:
            return b.x, b.z
        vy, y = b.vy, b.y
        t = 0.0
        while t < 3.0:
            t += 1 / 60
            vy -= court.G_JUEGO * (1 / 60)
            y += vy * (1 / 60)
            if y <= 0.033 and vy < 0:
                break
        return b.x + b.vx * t, b.z + b.vz * t


def dt_safe() -> float:
    return 1 / 60


# ----------------------------------------------------------------------
def intercepcion(b, lado: int, px: float = 0.0, pz: float = 10.6,
                 v_jug: float = 4.4, max_t: float = 2.5,
                 superficie=None):
    """Donde va a jugar este jugador. Devuelve (x, z, es_fondo) o None.

    ANTES devolvia el PRIMER punto del vuelo que caia en el lado del jugador
    a una altura golpeable. Eso sonaba bien pero hacia que la IA jugase
    TODO pegada a la red: el primer punto valido esta siempre en cuanto la
    pelota pasa la red, a 0.4 m de ella. Medido: el 95% de los golpes
    salia con el grupo KYOUTUU (que es el de cerca de la red) y el angulo
    lateral de salida se iba a 48 grados.

    DESPUES se devolvian dos candidatos fijos (fondo y emergencia) y el
    llamante recortaba el 22% del camino si no llegaba. Tampoco servia,
    porque NADIE comprobaba si el jugador llegaba: medido con diag_ia.py,
    el que debia devolver no estaba ni un frame en su alcance en 0 de 351
    puntos (distancia minima mediana 2,28 m contra 1,73 m de alcance). El
    objetivo solia ser una "emergencia" junto a la red cuando la pelota ya
    estaba mas alla, o una espera vieja que no se recalculaba justo cuando
    la pelota empezaba a venir.

    AHORA se simula el vuelo igual que ball.py (gravedad + drag + rebote) y
    se recogen TODOS los puntos golpeables del lado del jugador -antes y
    despues del rebote, cada uno con su tiempo de vuelo-. Se devuelve el
    PRIMER punto al que el jugador LLEGA: distancia / velocidad <= tiempo
    de vuelo. Si no llega a ninguno se devuelve el menos imposible (menor
    t_llegada - t_pelota): correr a por el no cuesta nada y a veces se
    llega por los pelos. Si no hay ningun punto golpeable se devuelve None
    y el llamante usa la posicion de espera.

    La altura de golpeo es la MISMA a la que la IA decide pegar. Antes
    intercepcion() buscaba puntos desde 0.30 m y el golpe exigia 0.55: la
    IA se colocaba para un contacto bajo y luego se negaba a pegarle ahi.
    Medido: el sesgo del saque daba 0% en vez del 96% anterior, o sea al
    reves, porque el receptor llegaba tarde a todas partes.

    Devuelve (x, z, es_fondo) para que el llamante sepa si el punto es
    antes o despues del rebote.
    """
    from .ball import AIR_RHO, AREA, BALL_R, CD, G, MASS
    kd = 0.5 * AIR_RHO * CD * AREA / MASS

    # LAS MISMAS CONSTANTES DEL REBOTE REAL (ball._resolver_suelo), no
    # otras. Antes este modelo usaba 0,78 de restitucion y 0,86 de
    # friccion, mientras la pelota real usa las de la SUPERFICIE (dura
    # 0,60 y friccion 1,0: el rebote NO frena lo horizontal). El punto de
    # contacto previsto salia ~1,2 m corto y el jugador se colocaba detras
    # de donde pasaba la pelota de verdad. Medido en Godot con
    # tools/sondea_saque.gd, que ya usaba el modelo bueno: el saque entraba
    # en el cuadro y nadie lo devolvia.
    e = 0.60
    fric = 1.0
    spin_gain = 0.72
    if superficie is not None:
        e = superficie.restitution
        fric = superficie.friction
        spin_gain = superficie.spin_gain

    x, y, z = b.x, b.y, b.z
    vx, vy, vz = b.vx, b.vy, b.vz
    spin = b.spin
    dt = 1 / 120
    pasos = int(max_t / dt)
    v_jug = max(3.5, v_jug)

    reboto = False
    carrera = None      # (t_llegada - t_pelota, x, z, es_fondo) del menos
                        # imposible cuando no llega a ninguno
    for i in range(pasos):
        t = (i + 1) * dt
        sp = math.sqrt(vx * vx + vy * vy + vz * vz)
        kk = kd * sp
        vx += -kk * vx * dt
        vy += (-G - kk * vy) * dt
        vz += -kk * vz * dt
        x += vx * dt
        y += vy * dt
        z += vz * dt
        # el spin se enerva en vuelo, igual que en la pelota real
        spin *= (1.0 - 0.35 * dt)
        if y <= BALL_R:
            y = BALL_R
            if z * lado > 0.5:
                reboto = True
            vy = -vy * e
            vx *= fric
            vz *= fric
            # topspin acelera hacia delante, backspin frena
            if abs(vz) > 0.01:
                vz += spin * 0.0022 * vz * 0.5
            spin *= spin_gain
            # pelota casi muerta: el punto ya no va a ningun sitio
            if vy < 0.25 and abs(vz) < 0.4:
                break
        elif z * lado > 0.30 and ALT_MIN_CONTACTO <= y <= 1.75:
            d = math.hypot(x - px, z - pz)
            t_llegada = d / v_jug
            if t_llegada <= t:
                # llega: la simulacion va en orden de tiempo, asi que este
                # es el PRIMER punto alcanzable del vuelo
                return (x, z, reboto)
            if carrera is None or t_llegada - t < carrera[0]:
                carrera = (t_llegada - t, x, z, reboto)

    if carrera is not None:
        return (carrera[1], carrera[2], carrera[3])
    return None
