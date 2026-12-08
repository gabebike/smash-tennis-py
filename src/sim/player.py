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

from . import court, ball as ball_mod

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
ALT_MIN_CONTACTO = 0.50

VEL_BASE = 7.0            # m/s
ACEL = 52.0
FRENO = 38.0

# Tiempo de reaccion base de la IA (s), modulado por `ai` del personaje.
REACCION_IA_S = 0.28

# PUNTERIA CALIBRADA CONTRA LOS 577 ATERRIZAJES VIVOS DEL ROM
# (romtools/depth_rom.py y romtools/landings_rom.py, HALLAZGOS 35.3):
#
#   profundidad  |z| p50 7,06 m  (p25 5,57 / p75 8,05 / p90 9,41 / max 12,38)
#   lateral      |u|  p50 0,45   (p90 0,60 / p99 0,675 / max 0,82), 0% fuera
#
# Antes el objetivo de profundidad era la LINEA DE FONDO y el tope de
# golpear() clavaba el bote en v = 0,94 (11,185 m): medido con
# landings_nosotros.py salian 14% por el costado y el resto se quedaba
# pegado a la linea (p90 |u| = 1,11 contra el 0,60 del ROM).  Ahora se
# apunta PROF_ROM metros pasada la red y PROF_MAX_ROM sigue siendo
# BASELINE_HALF - 0,7, o sea que NUNCA se apunta a la linea: el tope de
# golpear() es mas corto que antes en todos los casos (0 FONDO, y ademas
# arregla el caso de pelota ya cruzada, que antes se media mal).
PROF_ROM = 7.0           # m pasada la red (ROM: mediana 7,06)
PROF_SIGMA_ROM = 1.7     # m de dispersion (casa p25/p75/p90 del ROM)
PROF_MIN_ROM = 3.5       # ni tan corto que sea un regalo
PROF_MAX_ROM = 11.185    # BASELINE_HALF - 0,7: tope duro, NUNCA a la linea
FRAC_MIN_ROM = 0.35      # objetivo lateral como fraccion del medio ancho
FRAC_MAX_ROM = 0.55      # (ROM: |u| mediano 0,45, apuntado cruzado)
FRAC_ATAQUE_IA = 0.90    # ataque IA al espacio abierto (dentro de linea con margen)
SIGMA_LAT_ROM = 0.005    # dispersion angular base, rad
SIGMA_LAT_ROM_D = 0.0009 # ...mas 0,0009 rad por metro de distancia al objetivo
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

# AMORTIZACION DEL BUCeo
#
# Queja medida del jugador: "luego de devolver una pelota el personaje no se
# mueve; hay que soltar las teclas y volver a presionar", y "al pegarle corta
# el movimiento" (reproducida con tools/test_input2.gd en Godot: el unico
# escenario que corta el mando es el buceo, con x congelada durante el caido
# y la tecla a tope).  La causa: la rama de buceo se disparaba EN EL ACTO en
# cuanto la pelota entraba en la ventana (1,50 < d <= 2,55), y cada buceo
# deja al jugador tumbado (dive_t 0,55 s + caido, con mover() anulado).  Ademas
# el clon buceaba en el 82% de los contactos y el ROM bucea 1 de cada 11 (9%,
# HALLAZGOS 38.1): casi todas las devoluciones pasaban por el suelo.
#
# Ahora el golpe se AMORTIZA: se guarda (buceo_pend) y mientras tanto se
# SIGUE CORRIENDO hacia la pelota.  Si se llega a los 1,50 m de pie, el golpe
# sale DE PIE; solo si el plazo vence sin llegar se bucea, que es el ultimo
# recurso.  0,20 s = 12 frames cierran de sobra el hueco mediano: los
# contactos de buceo tenian d mediana 1,552 m (0,05 m por encima del alcance
# de pie) y en 0,20 s a VEL_BASE se recorren 1,24 m.
#
# NO es el "reloj de aproximacion" que se probÃ³ y se quito en HALLAZGOS 38.2:
# aquel esperaba a que la pelota se ALEJARA antes de bucear y asi bloqueaba
# vuelos salvables (24,4% de no devueltos); este espera mientras la pelota se
# ACERCA y, si al vencer no se llega, bucea igual dentro de la ventana.
AMORT_BUCEO = 0.20         # s de golpe amortizado antes de bucear
SAQUE_PICA_CICLO = 16      # frames por pique de pelota en saque ($01:9184/$91BB)
SAQUE_PICA_MAX = 3         # maximo de piques por pulsacion de abajo
SWING_DUR_NORMAL = 0.55         # ROM $01:AEBA ($1076 = #$0021 = 33f)
SWING_DUR_SMASH = 0.583333      # ROM $01:AF9B ($1076 = #$0023 = 35f)
SWING_DUR_CORTO = 0.30          # ROM $01:AF3A ($1076 = #$0012 = 18f)
SWING_FOLLOW_DUR = 0.416667     # ROM $01:A693 ($1076 = #$0019 = 25f)
SWING_WINDUP_FONDO = 0.083333   # ROM $01:AE82 (-5f windup antes de hitbox)
SWING_WINDUP_RAPIDO = 0.05      # ROM $01:AE82/AD3A (-3f windup corto/smash)
SWING_VENTANA_FONDO = 0.283333  # ROM $01:AE82 ($108A = 17f)
SWING_VENTANA_RAPIDO = 0.266667 # ROM $01:AE82 ($108A = 16f)
SWING_VENTANA_SMASH = 0.30      # ROM $01:AD43 ($108A = 18f)
SWING_VENTANA_SAQUE = 0.15      # ROM $01:A5A0 ($108A = 8-9f para el saque)
GOLPE_CAIDA_DUR = 1.066667      # 64f ROM (0x7C caida + 0x14 levantarse)
GOLPE_CUERPO_DUR = 0.733333     # 44f ROM (0x94 aturdido por pelotazo)
GOLPE_SOCIO_DUR = 0.533333      # 32f ROM (0x98 / 0x9C golpe al socio)
GOLPE_ALTURA_MIN = 0.45         # ROM $01:B7F6 ($1433 >= 8 px)
GOLPE_ALTURA_MAX = 1.65         # ROM $01:B7F6 ($1433 <= 27 px)
GOLPE_UMBRAL_CAIDA = 24.0       # m/s: pelotazo fuerte o smash -> knockdown 0x7C
GOLPE_GRAVEDAD = 18.0
GOLPE_REBOTE_VY = 2.9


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
        self._saque_espera_x = 0.0
        self._saque_espera_z = self.z
        self.vx = 0.0
        self.vy = 0.0
        self.vz = 0.0
        self.en_saque = False
        self.sacando = False
        self.puede_golpear = False
        self.swing_t = 0.0
        self.swing_dur = SWING_DUR_NORMAL
        self.swing_el = 0.0
        self.swing_windup = SWING_WINDUP_FONDO
        self.swing_ventana = SWING_VENTANA_FONDO
        self.swing_conecto = False
        self.swing_en_toss = False
        self.swing_tipo = 'derecha'
        self.swing_flip = False
        self.swing_pend_boton = 'A'
        self.swing_pend_dir = -999.0
        self.swing_pend_pot = 1.0
        self.swing_pend_obj = None
        self.bucle_swing = 0.0
        self.dive_t = 0.0
        self.dive_flip = False
        self.dive_pend_boton = 'A'
        self.dive_pend_dir = -999.0
        self.dive_pend_pot = 1.0
        self.dive_pend_obj = None
        self.caido = 0.0
        self.swing_buffer = 0.0
        self.buffer_boton = 'A'
        self.buffer_dir = -999.0
        self.pica_t = 0.0
        self.pica_dur = 0.0
        self.pica_sfx_seq = 0
        self.saque_recoge_t = 0.0
        self.saque_fallo_t = 0.0
        self.saque_fallo_dur = 0.0
        self._ai_saque_pico = False
        # GOLPE AMORTIZADO pendiente de bucear (ver AMORT_BUCEO).  Se arma en
        # intentar_golpe() cuando la pelota esta fuera del alcance de pie pero
        # dentro del de buceo, y se resuelve en update(): o se llega de pie
        # (el golpe lo ejecuta el llamante) o vence el plazo y se bucea.
        # Espejo de player.gd::buceo_pend.
        self.buceo_pend = False
        self.buceo_espera = 0.0    # plazo restante, en segundos
        # Argumentos del golpe amortizado, para poder ejecutarlo al vencer el
        # plazo aunque la persona ya haya soltado el boton.  Espejo de
        # player.gd.
        self.amort_boton = 'A'
        self.amort_dir = -999.0
        self.amort_pot = 1.0
        self.amort_obj = None
        self.buffer_pot = 1.0
        self.buffer_obj = None
        self._saque_lado_x = 1.0
        self.ultimo_fue_alcance = False
        self.golpe_tipo = ''
        self.golpe_t = 0.0
        self.golpe_dur = 0.0
        self.golpe_flip = False
        self.golpe_sfx_seq = 0
        self.golpe_sfx_tipo = ''
        self.dir_actual = 0.0
        # Entrada viva de la cruceta (D-pad) para la modulacion de potencia
        # del golpe humano: es el $1094 del ROM en el frame de contacto.
        # main.py la escribe cada frame (tambien 0 al soltar); la IA la deja
        # a 0 y match.golpear() no la aplica a los no humanos.
        self.entrada_mx = 0.0
        self.entrada_mz = 0.0
        self.dibujar_dpad = 0.0
        self.puntos = 0
        # profundidad objetivo (m pasada la red) del ULTIMO _apuntar():
        # golpear() la usa como tope de alcance para que el angulo y el
        # largo del vuelo apunten al mismo sitio.  None = no apuntado (saque
        # o golpe manual), y ahi golpear() usa el tope de siempre.
        self._prof_obj: float | None = None
        # distancia REAL en horizontal hasta ese objetivo (el alcance que
        # mide golpear() es el vuelo DIAGONAL, no la pura profundidad):
        # ver apuntar_a().  None = sin objetivo elegido.
        self._alcance_obj: float | None = None
        self._obj_bounces: int = -1

    # ------------------------------------------------------------------
    @property
    def vel_actual(self) -> float:
        v = math.hypot(self.vx, self.vz)
        return v

    def update(self, dt: float, partido):
        if not self.humano:
            self.ia(dt, partido)

        # Al iniciar el swing el personaje queda plantado: no puede trasladarse
        # mientras dura el movimiento (ROM $01:A676 estado 0x000A).
        if (self.swing_t > 0.0 and self.dive_t <= 0.0) or (
                self.golpe_t > 0.0 and self.golpe_tipo not in ('caida', 'cuerpo')):
            self.vx = 0.0
            self.vz = 0.0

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
        if self.y > 0.0 or self.vy != 0.0:
            self.vy -= GOLPE_GRAVEDAD * dt
            self.y += self.vy * dt
            if self.y <= 0.0:
                self.y = 0.0
                self.vy = 0.0
        self.z += self.vz * dt

        # limites: no cruzar la red y respetar reglas de saque
        hw = court.half_width(partido.dobles)
        lim = court.BASELINE_HALF + 0.9
        self.x = max(-hw - 1.1, min(hw + 1.1, self.x))
        if self.en_saque or self.sacando:
            self.z = (court.BASELINE_HALF + 0.35) * float(self.lado)
            self.vz = 0.0
            x_min = 0.20 if getattr(self, '_saque_lado_x', 1.0) > 0.0 else (-hw + 0.25)
            x_max = (hw - 0.25) if getattr(self, '_saque_lado_x', 1.0) > 0.0 else -0.20
            x_clamped = max(x_min, min(x_max, self.x))
            if x_clamped != self.x:
                self.x = x_clamped
                self.vx = 0.0
            if self.en_saque:
                self._actualizar_bote_saque(dt, partido)
        elif self.lado > 0:
            self.z = max(0.35, min(lim, self.z))
        else:
            self.z = max(-lim, min(-0.35, self.z))

        if not self.sacando and partido.estado.name != 'TOSS':
            self.swing_en_toss = False
        if self.saque_recoge_t > 0.0:
            self.saque_recoge_t = max(0.0, self.saque_recoge_t - dt)
        if self.saque_fallo_t > 0.0:
            self.saque_fallo_t = max(0.0, self.saque_fallo_t - dt)
            self.swing_t = 0.0
            self.swing_buffer = 0.0
        if self.swing_t > 0:
            self.swing_t -= dt
            self.swing_el += dt
            if (not self.swing_conecto and self.dive_t <= 0 and self.caido <= 0
                    and self.swing_el >= self.swing_windup
                    and self.swing_el < self.swing_windup + self.swing_ventana):
                if self._intentar_contacto_swing(partido):
                    self.swing_conecto = True
                    # ROM $01:A693: tras contacto temprano limita el bloqueo restante
                    # a 25 frames (SWING_FOLLOW_DUR) para terminar el follow-through.
                    self.swing_t = min(self.swing_t, SWING_FOLLOW_DUR)
            if self.swing_t <= 0.0:
                self.swing_t = 0.0
                self.swing_conecto = False
        elif self.sacando and self.swing_en_toss and self.saque_fallo_t <= 0.0:
            self.swing_el += dt
        if self.bucle_swing > 0:
            self.bucle_swing -= dt
        if self.dive_t > 0:
            if not self.swing_conecto and self.dive_t >= 0.16 and not self.sacando and partido.estado.name == 'RALLY':
                bd = partido.ball.ball
                if self.puede_alcanzar(bd.x, bd.z, bd.y):
                    ok_mid = self._ejecutar_contacto(partido, self.dive_pend_boton, self.dive_pend_dir,
                                                     self.dive_pend_pot, self.dive_pend_obj, 0.5)
                    self.swing_conecto = ok_mid
                    if ok_mid:
                        self.swing_t = SWING_FOLLOW_DUR
                        self.swing_dur = SWING_FOLLOW_DUR
                        self.swing_el = 0.0
                        self.bucle_swing = 0.22
            self.dive_t -= dt
            if self.dive_t <= 0:
                # 0,70 s = los 42 frames MEDIDOS del ROM para "Levantarse
                # del suelo tras buceo" ($01:A747, HALLAZGOS 30.1).  Estaba
                # en 0,9 s (54 frames): medio segundo de mas con el mando
                # muerto, justo lo que se notaba como "tras devolver no se
                # mueve".
                self.caido = 0.70
        if self.caido > 0:
            self.caido -= dt
            if self.caido <= 0:
                self.z = 3.6 * self.lado if abs(self.z) < 1.0 else self.z
        if self.golpe_t > 0.0:
            self.golpe_t = max(0.0, self.golpe_t - dt)
            if self.golpe_t <= 0.0:
                self.golpe_tipo = ''
        if self.swing_buffer > 0.0:
            self.swing_buffer -= dt
            if self.sacando:
                if partido.ball.ball.y >= 1.8 and self.intentar_golpe(
                        partido, self.buffer_boton, self.buffer_dir, self.buffer_pot):
                    self.swing_buffer = 0.0
            else:
                if self.intentar_golpe(partido, self.buffer_boton, self.buffer_dir, self.buffer_pot, self.buffer_obj):
                    self.swing_buffer = 0.0
        # GOLPE AMORTIZADO (ver AMORT_BUCEO): si mientras se corre hacia la
        # pelota esta entra en alcance de pie, se dispara el swing de pie al
        # instante (en vez de esperar a que pase de largo con dot > 0).  Solo
        # si vence el plazo o pasa de largo sin entrar en alcance se bucea.
        if self.buceo_pend:
            b = partido.ball.ball
            if (self.humano and partido.estado.name == 'RALLY'
                    and self.swing_t <= 0.0 and self.caido <= 0.0
                    and self.golpe_t <= 0.0 and self.dive_t <= 0.0
                    and self.puede_alcanzar(b.x, b.z, b.y)):
                self.buceo_pend = False
                self._iniciar_swing(partido, self.amort_boton, self.amort_dir,
                                    self.amort_pot, self.amort_obj)
            else:
                self.buceo_espera -= dt
                dot = ((b.x - self.x) * b.vx + (b.z - self.z) * b.vz)
                if self.buceo_espera <= 0 or dot > 0.0:
                    self.buceo_pend = False
                    self._buceo_amortizado(partido)

    def _actualizar_bote_saque(self, dt: float, partido):
        b = partido.ball.ball
        b.vx = 0.0
        b.vy = 0.0
        b.vz = 0.0
        b.z = self.z - float(self.lado) * 0.35
        if self.pica_t <= 0.0:
            b.x = self.x
            b.y = 0.90
            return
        prev_el = max(0.0, self.pica_dur - self.pica_t)
        self.pica_t -= dt
        if self.pica_t <= 1e-4:
            self.pica_t = 0.0
            self.pica_dur = 0.0
            b.x = self.x
            b.y = 0.90
            return
        new_el = max(0.0, self.pica_dur - self.pica_t)
        prev_b = int(math.floor((prev_el * 60.0 + 9.0) / float(SAQUE_PICA_CICLO)))
        cur_b = int(math.floor((new_el * 60.0 + 9.0) / float(SAQUE_PICA_CICLO)))
        if cur_b > prev_b:
            self.pica_sfx_seq += 1
        ciclo_f = int(math.floor(new_el * 60.0)) % SAQUE_PICA_CICLO
        curva = (15.0, 14.0, 12.0, 10.0, 8.0, 6.0, 3.0, 0.0,
                 0.0, 3.0, 6.0, 8.0, 10.0, 12.0, 14.0, 15.0)
        h_norm = curva[ciclo_f] / 15.0
        b.x = self.x + 0.25 * float(self.lado)
        b.y = ball_mod.BALL_R + h_norm * (0.85 - ball_mod.BALL_R)

    def iniciar_bote_saque(self, partido, n_botes: int = 0) -> bool:
        """Hace botar la pelota al jugador al saque entre 1 y SAQUE_PICA_MAX veces."""
        if not self.en_saque or self.pica_t > 0.0 or self.caido > 0.0:
            return False
        n = n_botes if n_botes > 0 else self.rng.randi_range(1, SAQUE_PICA_MAX)
        n = max(1, min(SAQUE_PICA_MAX, int(n)))
        self.vx = 0.0
        self.vy = 0.0
        self.vz = 0.0
        self.pica_dur = float(n * SAQUE_PICA_CICLO) / 60.0
        self.pica_t = self.pica_dur
        partido.bola_muerta_pos = None
        return True

    # ------------------------------------------------------------------
    def mover(self, dx: int, dz: int, partido):
        if (self.caido > 0 or self.golpe_t > 0.0 or self.pica_t > 0.0 or self.saque_fallo_t > 0.0
                or self.sacando or self.swing_t > 0.0 or self.dive_t > 0.0):
            return
        if self.en_saque:
            dz = 0
            self.vz = 0.0
            if dx == 0:
                return
        spd = VEL_BASE * (0.80 + 0.40 * (float(self.vel) - 0.75) / 0.15)
        # La fuerza motriz debe vencer el FRENO para que la aceleracion efectiva sea ACEL.
        # Con el '* 0.6' anterior (34*0.6 = 20.4 < FRENO 26.0), la friccion en update()
        # cancelaba la aceleracion a 0 en el mismo frame y el personaje quedaba paralizado.
        ax = (ACEL * 1.65 + FRENO) if (float(dx) * self.vx < 0.0) else (ACEL + FRENO)
        az = (ACEL * 1.65 + FRENO) if (float(dz) * self.vz < 0.0) else (ACEL + FRENO)
        if dx:
            self.vx += ax * dt_safe() * float(dx)
        if dz:
            self.vz += az * dt_safe() * float(dz)
        v_mag = math.hypot(self.vx, self.vz)
        if v_mag > spd:
            esc = spd / v_mag
            self.vx *= esc
            self.vz *= esc
        self.dibujar_dpad = 0.12

    def mirar(self, d: float):
        self.dir_actual = d

    def recibir_golpe_cuerpo(self, tipo: str, b_vx: float, b_vz: float):
        """ROM $01:B7F6..$B958 + $01:A704: pelotazo al cuerpo."""
        self.swing_t = 0.0
        self.swing_en_toss = False
        self.en_saque = False
        self.sacando = False
        self.swing_buffer = 0.0
        self.buceo_pend = False
        self.dive_t = 0.0
        self.caido = 0.0
        self.pica_t = 0.0
        self.saque_recoge_t = 0.0
        self.golpe_tipo = tipo
        if tipo == 'caida':
            self.golpe_dur = GOLPE_CAIDA_DUR
            self.golpe_flip = (b_vx * float(self.lado)) < 0.0
            self.vy = GOLPE_REBOTE_VY
            self.vx = max(-2.5, min(2.5, b_vx * 0.14))
            self.vz = max(-2.0, min(2.0, b_vz * 0.10))
        elif tipo == 'cuerpo':
            self.golpe_dur = GOLPE_CUERPO_DUR
            self.golpe_flip = (self.arm == 0)
            self.vx = max(-1.5, min(1.5, b_vx * 0.08))
            self.vz = max(-1.2, min(1.2, b_vz * 0.06))
        else:
            self.golpe_dur = GOLPE_SOCIO_DUR
            self.golpe_flip = (self.arm == 0)
            self.vx = 0.0
            self.vz = 0.0
        self.golpe_t = self.golpe_dur
        self.golpe_sfx_seq += 1
        self.golpe_sfx_tipo = 'caida' if tipo == 'caida' else 'cuerpo'

    # ------------------------------------------------------------------
    def alcance_efectivo(self) -> float:
        """Radio real de golpe, en metros, ya con RADIO_CUERPO.

        1,50 m de pie; 2,55 m mientras se bucea (ambos medidos en el ROM).
        """
        if self.caido > 0 or self.golpe_t > 0.0:
            return 0.0
        if self.dive_t > 0:
            return ALCANCE_BUCEO + RADIO_CUERPO
        return ALCANCE_RAQUETA + RADIO_CUERPO

    def pos_raqueta(self, bx: float, bz: float) -> tuple[float, float, float]:
        diestro = (self.arm == 1)
        dx_rel = (bx - self.x) * float(self.lado)
        es_forehand = (dx_rel * (1.0 if diestro else -1.0) >= 0.0)
        if self.sacando or self.en_saque:
            r_x = self.x + (0.30 if diestro else -0.30) * float(self.lado)
            r_z = self.z - 0.25 * float(self.lado)
            r_y = 2.45
        elif self.dive_t > 0:
            r_x = self.x + (1.20 if es_forehand else -1.20) * float(self.lado)
            r_z = self.z - 0.85 * float(self.lado)
            r_y = 0.45
        else:
            offset_lat = 0.72 if es_forehand else -0.68
            r_x = self.x + offset_lat * float(self.lado)
            r_z = self.z - 0.22 * float(self.lado)
            r_y = 1.05
        return (r_x, r_y, r_z)

    def puede_alcanzar(self, bx: float, bz: float, by: float = 1.0) -> bool:
        if self.caido > 0 or self.golpe_t > 0.0:
            return False
        r = self.alcance_efectivo()
        d = math.hypot(bx - self.x, bz - self.z)
        if d > r:
            return False
        if not (self.sacando or self.en_saque) and self.dive_t <= 0.0 and abs(bz - self.z) > 1.15:
            return False
        # ROM $01:B677: el impacto de pie admite 0 <= z < 35 px (0,20..1,45 m;
        # traza2 mide botes desde ~0,25 m). ALT_MIN_CONTACTO (0,50 m) gobierna
        # la decision de tiro de la IA, no el corte fisico de la raqueta.
        h_max = 3.22 if (self.sacando or self.en_saque) else (2.65 if abs(bz) < 7.2 else 1.45)
        h_min = 0.20
        return by >= h_min and by <= h_max

    def predecir_punto_golpe(self, partido, b, wu_s: float) -> tuple[float, float, float, int]:
        """ROM $01:996A + $01:B719/$B7CE/$B959: predice trayectoria al impacto para FH/BH."""
        dt = 1.0 / 60.0
        bx = float(b.x)
        by = float(b.y)
        bz = float(b.z)
        bvx = float(b.vx)
        bvy = float(b.vy)
        bvz = float(b.vz)
        g1 = float(getattr(b, 'g1', court.G_JUEGO))
        g2 = float(getattr(b, 'g2', court.G_JUEGO))
        nb = int(getattr(b, 'bounces', 0))
        picado = bool(getattr(b, 'flag_saque_picado', False))
        surf = getattr(partido, 'surface', None)
        if surf is None:
            e, fric = 0.60, 1.0
        elif isinstance(surf, dict):
            e = float(surf.get('restitution', 0.60))
            fric = float(surf.get('friction', 1.0))
        else:
            e = float(getattr(surf, 'restitution', 0.60))
            fric = float(getattr(surf, 'friction', 1.0))
        reach = ALCANCE_RAQUETA + RADIO_CUERPO
        k_wu = max(1, int(round(wu_s * 60.0)))
        first_in_box = None
        best_cross = None
        best_near = None
        best_abs_dz = abs(bz - self.z)
        prev_dz = bz - self.z
        wu_pos = (bx, by, bz, 0)
        for k in range(1, 31):
            g = g1 if bvy >= 0.0 else g2
            bvy -= g * dt
            bx += bvx * dt
            by += bvy * dt
            bz += bvz * dt
            if by <= ball_mod.BALL_R:
                by = ball_mod.BALL_R
                if bvy < -0.05:
                    bvy, g1, g2, picado = ball_mod.resolver_rebote_rom(bvy, g1, g2, nb, picado, e)
                    nb += 1
                    bvx *= fric
                    bvz *= fric
                else:
                    bvy = 0.0
            if k == k_wu:
                wu_pos = (bx, by, bz, k)
            hm = 2.65 if abs(bz) < 7.2 else 1.45
            if k >= k_wu and k <= 24:
                if abs(bz - self.z) <= 1.05 and math.hypot(bx - self.x, bz - self.z) <= reach and 0.20 <= by <= hm:
                    first_in_box = (bx, by, bz, k)
                    break
            cur_dz = bz - self.z
            if k >= k_wu and best_cross is None:
                if (prev_dz < 0.0 <= cur_dz) or (prev_dz > 0.0 >= cur_dz):
                    best_cross = (bx, by, bz, k)
            if (bvz * float(self.lado)) >= 0.0 and abs(cur_dz) < best_abs_dz:
                best_abs_dz = abs(cur_dz)
                best_near = (bx, by, bz, k)
            prev_dz = cur_dz
        if first_in_box is not None:
            return first_in_box
        if best_cross is not None:
            return best_cross
        if (float(b.vz) * float(self.lado)) > 0.1 and best_near is not None:
            return best_near
        return wu_pos

    def _elegir_swing_anim(self, partido, boton: str, b):
        diestro = (self.arm == 1)
        if self.sacando or partido.estado.name == 'TOSS':
            return ('saque', not diestro, SWING_DUR_NORMAL, SWING_WINDUP_RAPIDO, SWING_VENTANA_SAQUE)
        en_red = abs(self.z) < 4.5
        wu_est = SWING_WINDUP_RAPIDO if en_red else SWING_WINDUP_FONDO
        bx_p, by_p, bz_p, _k_p = self.predecir_punto_golpe(partido, b, wu_est)
        d_pred = math.hypot(bx_p - self.x, bz_p - self.z)
        dx_b = (bx_p - self.x) * float(self.lado)
        if abs(dx_b) < 0.04 and abs(self.vx) > 0.35:
            dx_b = self.vx * float(self.lado)
        elif abs(dx_b) < 0.04 and abs(b.vx) > 0.35:
            dx_b = b.vx * float(self.lado)
        es_forehand = (dx_b >= 0.0) if diestro else (dx_b <= 0.0)
        pred_by = b.y + b.vy * SWING_WINDUP_RAPIDO
        en_smash = (abs(self.z) < 7.5 and (b.y >= 1.45 or pred_by >= 1.50 or by_p >= 1.45)
                    and abs(b.x - self.x) < 2.2 and abs(b.z - self.z) < 3.0)
        en_volea = (en_red and not en_smash and b.bounces == 0
                    and abs(b.z - self.z) < 3.0 and abs(b.x - self.x) < 2.4 and b.y < 1.45)
        en_alcance = (not en_smash and not en_volea
                      and ALCANCE_RAQUETA + 0.15 < d_pred <= ALCANCE_RAQUETA + RADIO_CUERPO + 0.25
                      and abs(bx_p - self.x) > 0.75
                      and abs(bz_p - self.z) < 1.5 and 0.20 <= by_p <= 1.45)
        if en_smash:
            sm_clip = 'smash_alt' if (not es_forehand or boton == 'B') else 'smash'
            return (sm_clip, not diestro, SWING_DUR_SMASH, SWING_WINDUP_RAPIDO, SWING_VENTANA_SMASH)
        if en_volea:
            return ('volea_der' if es_forehand else 'volea_rev', not diestro,
                    SWING_DUR_CORTO, SWING_WINDUP_RAPIDO, SWING_VENTANA_RAPIDO)
        if en_alcance:
            return ('alcance' if es_forehand else 'alcance_rev', not diestro,
                    SWING_DUR_NORMAL, SWING_WINDUP_RAPIDO, SWING_VENTANA_RAPIDO)
        dur = SWING_DUR_NORMAL
        wu = SWING_WINDUP_RAPIDO if en_red else SWING_WINDUP_FONDO
        win = SWING_VENTANA_RAPIDO if en_red else SWING_VENTANA_FONDO
        fb = getattr(self.ch, 'foreback', 1) if not isinstance(self.ch, dict) else self.ch.get('foreback', 1)
        dos_manos = (int(fb) == 0)
        base = 'derecha' if es_forehand else 'reves'
        suf = '_2m' if dos_manos else ''
        forte = '_fuerte' if boton == 'A' else ''
        return (base + suf + forte, not diestro, dur, wu, win)

    def _iniciar_swing(self, partido, boton: str, dir_entrada: float,
                       potencia_extra: float, obj=None):
        b = partido.ball.ball
        tipo, flp, dur, wu, win = self._elegir_swing_anim(partido, boton, b)
        self.vx = 0.0
        self.vy = 0.0
        self.vz = 0.0
        self.swing_tipo = tipo
        self.swing_flip = flp
        self.swing_dur = dur
        self.swing_windup = wu
        self.swing_ventana = win
        self.swing_t = dur
        self.swing_el = 0.0
        self.swing_conecto = False
        if self.sacando or partido.estado.name == 'TOSS':
            self.swing_en_toss = True
        self.swing_pend_boton = boton
        self.swing_pend_dir = dir_entrada
        self.swing_pend_pot = potencia_extra
        self.swing_pend_obj = obj
        self.bucle_swing = dur
        self.ultimo_fue_alcance = (tipo in ('alcance', 'alcance_rev'))

    def _ejecutar_contacto(self, partido, boton: str, dir_entrada: float,
                           potencia_extra: float, obj, fase_norm: float = 0.5) -> bool:
        b = partido.ball.ball
        d = math.hypot(b.x - self.x, b.z - self.z)
        r_pos = self.pos_raqueta(b.x, b.z)
        d_raqueta = math.hypot(b.x - r_pos[0], b.z - r_pos[2])
        sweet_factor = max(0.85, min(1.0, 1.0 - (d_raqueta / max(0.85, self.alcance_efectivo())) * 0.15))
        if self.humano and not self.sacando:
            sweet_timing = 0.94 + 0.06 * (1.0 - abs(fase_norm - 0.5) * 2.0)
            sweet_factor *= sweet_timing

        alcance = self.alcance_efectivo()
        rel = d / max(alcance, 0.01)
        self.ultimo_fue_alcance = (rel > 0.65 or self.dive_t > 0.0)
        es_fh_swing = (self.swing_tipo.startswith('derecha') or self.swing_tipo in ('volea_der', 'alcance', 'smash'))
        cerca_eje = abs(b.x - self.x) < 0.25
        if obj is not None:
            r_imp = self.pos_raqueta(b.x, b.z)
            bx2 = r_imp[0] * 0.65 + b.x * 0.35
            bz2 = r_imp[2] * 0.65 + b.z * 0.35
            dir_final = self.apuntar_a(bx2, bz2, obj[0], obj[1])
            if self.humano and not self.sacando:
                es_fh = es_fh_swing if (cerca_eje and self.swing_t > 0.0 and self.dive_t <= 0.0) else ((self.arm == 1) == ((b.x - self.x) * float(self.lado) >= 0.0))
                s_fh = 1.0 if es_fh else -1.0
                dir_final += (0.5 - fase_norm) * 0.06 * float(self.lado) * s_fh
        else:
            dir_final = dir_entrada
            if self.humano:
                self._prof_obj = None
                self._alcance_obj = None
                if not self.sacando:
                    es_fh2 = es_fh_swing if (cerca_eje and self.swing_t > 0.0 and self.dive_t <= 0.0) else ((self.arm == 1) == ((b.x - self.x) * float(self.lado) >= 0.0))
                    s_fh2 = 1.0 if es_fh2 else -1.0
                    dir_final += (0.5 - fase_norm) * 0.12 * float(self.lado) * s_fh2
        self.dir_actual = dir_final
        idx = partido.golpear(self, boton, dir_final,
                              potencia_extra=(0.94 + 0.06 * (1.0 - min(1.0, rel))) * potencia_extra * sweet_factor)
        if idx in (20, 21):
            es_fh_sm = es_fh_swing if (cerca_eje and self.swing_t > 0.0 and self.dive_t <= 0.0) else ((self.arm == 1) == ((b.x - self.x) * float(self.lado) >= 0.0))
            self.swing_tipo = 'smash_alt' if (not es_fh_sm or boton == 'B') else 'smash'
            self.swing_dur = SWING_DUR_SMASH
            self.swing_t = max(self.swing_t, SWING_DUR_SMASH - self.swing_el)
        return idx is not None

    def _intentar_contacto_swing(self, partido) -> bool:
        b = partido.ball.ball
        if self.sacando:
            if partido.estado.name != 'TOSS':
                return False
            if b.y < 2.25 or b.y > 3.22 or b.vy > 1.5:
                return False
            if not self.puede_alcanzar(b.x, b.z, b.y):
                return False
        else:
            if partido.estado.name != 'RALLY':
                return False
            if not self.puede_alcanzar(b.x, b.z, b.y):
                return False
        fase = max(0.0, min(1.0, (self.swing_el - self.swing_windup) / max(0.01, self.swing_ventana)))
        return self._ejecutar_contacto(partido, self.swing_pend_boton, self.swing_pend_dir,
                                       self.swing_pend_pot, self.swing_pend_obj, fase)

    def intentar_golpe(self, partido, boton: str, dir_apuntado: float = -999.0,
                        potencia_extra: float = 1.0, obj=None) -> bool:
        if self.caido > 0 or self.golpe_t > 0.0 or self.swing_t > 0 or self.saque_fallo_t > 0.0:
            return False
        if partido.estado.name == 'SAQUE':
            return False
        b = partido.ball.ball
        d = math.hypot(b.x - self.x, b.z - self.z)
        alcance_max = ALCANCE_BUCEO + RADIO_CUERPO
        dir_entrada = dir_apuntado if dir_apuntado != -999.0 else self.dir_actual
        if self.dive_t > 0:
            if not self.swing_conecto and self.puede_alcanzar(b.x, b.z, b.y):
                ok = self._ejecutar_contacto(partido, boton, dir_entrada, potencia_extra, obj, 0.5)
                self.swing_conecto = ok
                self.swing_t = SWING_FOLLOW_DUR
                self.swing_dur = SWING_FOLLOW_DUR
                self.swing_el = 0.0
                self.bucle_swing = 0.22
                return ok
            return False
        if self.humano and not self.sacando and partido.estado.name == 'RALLY':
            alcance_pie = ALCANCE_RAQUETA + RADIO_CUERPO
            bz_rel = (b.z - self.z) * float(self.lado)
            ball_ok = (b.vz * float(self.lado) > -4.0) and bz_rel >= -0.75 and (
                (0.15 <= b.y <= 1.65) or (0.15 <= b.y + b.vy * 0.08 <= 1.65)
            )
            if ball_ok:
                wu = SWING_WINDUP_RAPIDO if abs(b.z) < 3.4 else SWING_WINDUP_FONDO
                d_wu = math.hypot((b.x + b.vx * wu) - self.x, (b.z + b.vz * wu) - self.z)
                d_wu2 = math.hypot((b.x + b.vx * (wu + 0.03)) - self.x, (b.z + b.vz * (wu + 0.03)) - self.z)
                pie_conecta = (d <= alcance_pie and min(d_wu, d_wu2) <= alcance_pie) or (d > alcance_pie and min(d_wu, d_wu2) <= alcance_pie)
                dive_cerca = (1.10 <= d <= alcance_max and not pie_conecta)
                dive_entrante = False
                tx, tz = b.x, b.z
                if not dive_cerca and d > alcance_max:
                    for tp in (0.06, 0.12):
                        px = b.x + b.vx * tp
                        pz = b.z + b.vz * tp
                        dp = math.hypot(px - self.x, pz - self.z)
                        dp_w = math.hypot((b.x + b.vx * (tp + wu)) - self.x, (b.z + b.vz * (tp + wu)) - self.z)
                        if 1.05 <= dp <= alcance_max and dp_w > alcance_pie and (pz - self.z) * float(self.lado) >= -0.75:
                            dive_entrante = True
                            tx, tz = px, pz
                            break
                elif dive_cerca:
                    tx = b.x + b.vx * 0.04
                    tz = b.z + b.vz * 0.04
                if dive_cerca or dive_entrante:
                    self.buceo_pend = False
                    self.dive_pend_boton = boton
                    self.dive_pend_dir = dir_entrada
                    self.dive_pend_pot = potencia_extra
                    self.dive_pend_obj = obj
                    self.bucear(tx, tz)
                    if self.puede_alcanzar(b.x, b.z, b.y):
                        ok_h = self._ejecutar_contacto(partido, boton, dir_entrada, potencia_extra, obj, 0.5)
                        self.swing_conecto = ok_h
                        if ok_h:
                            self.swing_t = SWING_FOLLOW_DUR
                            self.swing_dur = SWING_FOLLOW_DUR
                            self.swing_el = 0.0
                            self.bucle_swing = 0.22
                        return ok_h
                    return True
        if not self.sacando and not self.puede_alcanzar(b.x, b.z, b.y):
            dot_aprox = (b.x - self.x) * b.vx + (b.z - self.z) * b.vz
            acercando = (not self.humano) or ((b.vz * float(self.lado) > 0.2 or b.speed() < 6.0) and dot_aprox < 0.0)
            if (ALCANCE_RAQUETA + RADIO_CUERPO < d <= alcance_max
                    and 0.20 <= b.y <= 1.45 and self.dive_t <= 0.0 and acercando):
                if not self.buceo_pend:
                    self.buceo_pend = True
                    self.buceo_espera = AMORT_BUCEO
                    self.amort_boton = boton
                    self.amort_dir = dir_entrada
                    self.amort_pot = potencia_extra
                    self.amort_obj = obj
                    return False
                if self.buceo_espera > 0.0:
                    return False
                self.buceo_pend = False
                self.bucear(b.x, b.z)
                if self.puede_alcanzar(b.x, b.z, b.y):
                    ok_d = self._ejecutar_contacto(partido, boton, dir_entrada, potencia_extra, obj, 0.5)
                    self.swing_conecto = ok_d
                    self.swing_t = SWING_FOLLOW_DUR
                    self.swing_dur = SWING_FOLLOW_DUR
                    self.swing_el = 0.0
                    self.bucle_swing = 0.22
                    return ok_d
                return False
        self.buceo_pend = False
        self._iniciar_swing(partido, boton, dir_entrada, potencia_extra, obj)
        return True

    def bucear(self, hacia_x: float = 999.0, hacia_z: float = 999.0):
        if self.caido > 0 or self.golpe_t > 0.0 or self.dive_t > 0 or self.swing_t > 0:
            return
        self.dive_t = 0.55
        self.swing_conecto = False
        dx_dive = (hacia_x - self.x) if hacia_x != 999.0 else self.vx
        if abs(dx_dive) < 0.05:
            dx_dive = (1.0 if self.arm == 1 else -1.0) * float(self.lado)
        # En anim_atlas, buceo de cerca apunta a -X (izquierda) y el de lejos a +X (derecha).
        self.dive_flip = (dx_dive * float(self.lado)) >= 0.0
        if hacia_x != 999.0 and hacia_z != 999.0:
            dx = hacia_x - self.x
            dz = hacia_z - self.z
            dist = math.hypot(dx, dz)
            if dist > 0.1:
                spd_base = VEL_BASE * (0.80 + 0.40 * (float(self.vel) - 0.75) / 0.15)
                spd_dive = max(spd_base, VEL_BASE * self.vel) * 1.15
                self.vx = (dx / dist) * spd_dive
                self.vz = (dz / dist) * spd_dive
                self.dir_actual = math.atan2(dx, dz)

    def _buceo_amortizado(self, partido):
        """Ultimo recurso del golpe amortizado (ver AMORT_BUCEO).

        El plazo vencio sin llegar de pie, asi que se resuelve con los
        argumentos guardados en el pulso.  Se bucea SOLO si aun no se alcanza
        de pie, que es la condicion que pidio el jugador ("que no se tire en
        el acto; solo si de verdad no se llega").  Espejo de
        player.gd::_buceo_amortizado.
        """
        # Solo en rally: si el punto se ha cerrado mientras corria el plazo,
        # no hay pelota que salvar (intentar_golpe solo frenaba el SAQUE).
        if partido.estado.name != 'RALLY':
            return
        if self.swing_t > 0 or self.caido > 0 or self.golpe_t > 0.0 or self.dive_t > 0:
            return
        b = partido.ball.ball
        d = math.hypot(b.x - self.x, b.z - self.z)
        # Misma ventana que la rama de buceo de intentar_golpe: fuera de ella
        # no llega ni de pie ni buceando, y sin altura golpeable tampoco.
        if d > ALCANCE_BUCEO + RADIO_CUERPO or b.y < 0.20 or b.y > 1.45:
            if self.humano:
                self._iniciar_swing(partido, self.amort_boton, self.amort_dir,
                                    self.amort_pot, self.amort_obj)
            return
        if d > ALCANCE_RAQUETA + RADIO_CUERPO:
            self.bucear(b.x, b.z)
        # Con dive_t > 0 (o de pie, si se llega) puede_alcanzar() da positivo
        # y el golpe se ejecuta aqui abajo: no hay recursion posible.
        self.intentar_golpe(partido, self.amort_boton, self.amort_dir,
                            self.amort_pot, self.amort_obj)

    # ------------------------------------------------------------------
    def ai_serve_setup(self, partido):
        """Colocarse en posicion de saque y, si ya esta, lanzar el toss."""
        from .match import Estado
        hw = court.half_width(partido.dobles)
        target_x = getattr(self, '_saque_lado_x', 1.0) * (hw * 0.38)
        target_z = (court.BASELINE_HALF + 0.35) * float(self.lado)
        if self.pica_t > 0.0 or self.swing_t > 0.0 or self.caido > 0.0:
            return
        self.x += (target_x - self.x) * 0.15
        self.z = target_z
        if abs(self.x - target_x) < 0.20:
            self._serve_ready = getattr(self, '_serve_ready', 0) + 1
            if not self._ai_saque_pico and self._serve_ready == 12:
                self._ai_saque_pico = True
                if self.rng.rand_bool():
                    self.iniciar_bote_saque(partido)
                    return
            if self._serve_ready > 25:
                partido.lanzar_toss(self)

    def ia(self, dt: float, partido):
        from .match import Estado
        if self.saque_fallo_t > 0.0 or self.golpe_t > 0.0:
            return
        b = partido.ball.ball
        st = partido.estado
        srv = partido.get(partido.serve_index)
        es_srv = (srv is self)

        if st == Estado.ESPERA_SAQUE:
            if es_srv:
                self.ai_serve_setup(partido)
            else:
                self._ai_esperar_saque(dt, partido, b)
            return

        if st == Estado.TOSS:
            if es_srv:
                # Apuntar al cuadro de saque DIAGONAL proyectando al punto estimado de bote.
                sx_box = -1.0 if b.x >= 0.0 else 1.0
                sgl_hw = court.SINGLES_HALF_W
                ox_rec = 0.0
                for j in partido.jugadores:
                    if j.lado != self.lado and abs(j.z) > 6.0:
                        ox_rec = j.x
                        break
                a_t = sx_box * 0.65
                abierta = sx_box * sgl_hw * (0.50 if partido.dobles else 0.58)
                bx_box = abierta if abs(ox_rec - abierta) >= abs(ox_rec - a_t) else a_t
                tz = -b.z * 0.92
                z_est = -4.2 * float(self.lado)
                escala = (tz - b.z) / (z_est - b.z) if abs(z_est - b.z) > 1.0 else 1.0
                tx = b.x + (bx_box - b.x) * escala
                self.dir_actual = math.atan2(tx - b.x, tz - b.z)
                if (b.y <= 3.55 and b.y >= 2.35 and b.vy < -3.0
                        and self.swing_t <= 0):
                    self.intentar_golpe(partido, 'A')
            else:
                self._ai_esperar_saque(dt, partido, b)
            return

        if st == Estado.SAQUE:
            if partido.dobles and not es_srv and self.equipo != srv.equipo and abs(getattr(self, '_saque_espera_z', 10.0)) < 5.0:
                self._ai_esperar_saque(dt, partido, b)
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
        # distancia pelota-jugador de este frame (la lee la rama de buceo)
        d_ahora = math.hypot(b.x - self.x, b.z - self.z)
        #
        # Un saque a 36 m/s NO se devuelve de volea: hay que dejar que
        # rebote. Antes la IA lo hacia, porque el punto de "emergencia" de
        # intercepcion() cae justo en la red (0.4 m): en cuanto la pelota
        # cruzaba, el receptor la tenia a 2.5 m y la remataba desde ahi, a
        # 29 m/s y a 1 m de la cinta. Medido: el punto se acababa en el
        # primer vaiven, con mediana de 0 golpes por punto.
        #
        # Volea solo permitida si la bola ya boto o el jugador esta en la red
        volley = b.bounces > 0 or abs(self.z) < 4.5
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
        ai_val_ia = float(getattr(self.ch, 'ai', 0.85) if not isinstance(self.ch, dict) else self.ch.get('ai', 0.85))
        spd_ia = VEL_BASE * (0.80 + 0.40 * (float(self.vel) - 0.75) / 0.15)
        kd_wu = 0.5 * ball_mod.AIR_RHO * ball_mod.CD * ball_mod.AREA / ball_mod.MASS
        # Ventana activa del buceo en curso (ROM $01:AE42/$01:AFBF: 18f activos = dive_t >= 0.25).
        if (self.dive_t >= 0.23 and not self.swing_conecto and self.caido <= 0.0 and self.swing_t <= 0.0
                and volley and en_mi_campo and viene and self.puede_alcanzar(b.x, b.z, b.y)):
            boton_act = 'X' if (b.y < 0.45 or (d_ahora > 2.05 and abs(self.x) > court.half_width(partido.dobles) * 0.80)) else 'A'
            dir_act = self._apuntar(partido, b, boton_act)
            self.dir_actual = dir_act
            self.intentar_golpe(partido, boton_act, dir_act)
            return
        listo_windup = False
        bx_hit, by_hit, bz_hit = b.x, b.y, b.z
        if volley and en_mi_campo and viene and not self.buceo_pend and self.swing_t <= 0 and self.caido <= 0 and self.dive_t <= 0:
            n_wu = 3 if abs(self.z) < 4.5 else 5
            bxw, byw, bzw = b.x, b.y, b.z
            vxw, vyw, vzw = b.vx, b.vy, b.vz
            g1w, g2w = b.g1, b.g2
            nbw = b.bounces
            picw = b.flag_saque_picado
            e_wu = partido.surface.restitution
            f_wu = partido.surface.friction
            reach_pie = ALCANCE_RAQUETA + RADIO_CUERPO
            dt_f = 1.0 / 60.0
            for _iw in range(1, n_wu + 10):
                spw = math.sqrt(vxw * vxw + vyw * vyw + vzw * vzw)
                kkw = kd_wu * spw
                vxw += -kkw * vxw * dt_f
                vyw += (-(g1w if vyw >= 0.0 else g2w) - kkw * vyw) * dt_f
                vzw += -kkw * vzw * dt_f
                bxw += vxw * dt_f
                byw += vyw * dt_f
                bzw += vzw * dt_f
                if byw <= ball_mod.BALL_R:
                    byw = ball_mod.BALL_R
                    if vyw < -0.05:
                        vyw, g1w, g2w, picw = ball_mod.resolver_rebote_rom(
                            vyw, g1w, g2w, nbw, picw, e_wu
                        )
                        nbw += 1
                        vxw *= f_wu
                        vzw *= f_wu
                    else:
                        vyw = 0.0
                if _iw >= n_wu:
                    # Al iniciar swing el jugador se planta en (x, z); verificar alcance
                    # real contra posicion estacionaria + tope |bz - z| <= 1.15.
                    hm_w = 2.65 if abs(bzw) < 7.2 else 1.45
                    alt_w = byw > ALT_MIN_CONTACTO or (abs(bzw) < 3.0 and byw > ALT_MIN_CONTACTO * 0.64)
                    dz_wu = abs(bzw - self.z)
                    d_wu = math.hypot(bxw - self.x, bzw - self.z)
                    if (alt_w and byw <= hm_w and (bzw * float(self.lado) > -0.5)
                            and (b.bounces > 0 or nbw > 0 or abs(self.z) < 4.5)
                            and dz_wu <= 1.08 and d_wu <= reach_pie - 0.08):
                        listo_windup = True
                        bx_hit, by_hit, bz_hit = bxw, byw, bzw
                        break
        if (self.buceo_pend and altura_ok and self.puede_alcanzar(b.x, b.z, b.y)
                and self.swing_t <= 0 and self.caido <= 0 and self.dive_t <= 0):
            self.buceo_pend = False
            self.intentar_golpe(partido, self.amort_boton, self.amort_dir,
                                self.amort_pot, self.amort_obj)
            return
        if (volley and en_mi_campo and viene and listo_windup
                and self.swing_t <= 0 and self.caido <= 0 and self.dive_t <= 0):
            boton = self._elegir_boton_ia(partido, by_hit, bz_hit, ai_val_ia)
            self.dir_actual = self._apuntar(partido, b, boton, bx_hit, bz_hit)
            self.intentar_golpe(partido, boton)
        elif (volley and en_mi_campo and viene and not self.buceo_pend
              and self.swing_t <= 0 and self.caido <= 0
              and self.dive_t <= 0):
            # Buceo estilo ROM ($01:AD7A/$01:AE1A/$01:B6E1/$01:C121):
            # Primero simula la trayectoria futura (~32f) para ver si el jugador
            # aun llega DE PIE a terminar su windup antes del segundo bote. Solo si NO
            # llega de pie —y esta ya en ventana critica de buceo (k<=7f o perderia el
            # alcance si espera mas, y no cubre un companero sano en dobles)— se lanza.
            alcance_max = ALCANCE_BUCEO + RADIO_CUERPO
            hm_d = 2.65 if abs(b.z) < 7.2 else 1.45
            altura_buceo_ok = altura_ok or (
                b.bounces >= 1 and b.y >= 0.20 and b.y <= hm_d
                and (b.vy < 0.5 or d_ahora > ALCANCE_RAQUETA + RADIO_CUERPO)
            )
            if d_ahora <= alcance_max + 0.55 and b.y <= hm_d:
                reach_pie = ALCANCE_RAQUETA + RADIO_CUERPO
                bxd, byd, bzd = b.x, b.y, b.z
                vxd, vyd, vzd = b.vx, b.vy, b.vz
                g1d, g2d = b.g1, b.g2
                nbd = b.bounces
                picd = b.flag_saque_picado
                e_d = partido.surface.restitution
                f_d = partido.surface.friction
                dt_d = 1.0 / 60.0
                n_wu_d = 3 if abs(self.z) < 4.5 else 5
                lim_z_d = court.BASELINE_HALF + 0.9
                hw_d = court.half_width(partido.dobles)
                fut_bx = []
                fut_by = []
                fut_bz = []
                fut_nb = []
                run_px = [self.x]
                run_pz = [self.z]
                pxd, pzd = self.x, self.z
                pvxd, pvzd = self.vx, self.vz
                for _id in range(32):
                    spd_b = math.sqrt(vxd * vxd + vyd * vyd + vzd * vzd)
                    kkd = kd_wu * spd_b
                    vxd += -kkd * vxd * dt_d
                    vyd += (-(g1d if vyd >= 0.0 else g2d) - kkd * vyd) * dt_d
                    vzd += -kkd * vzd * dt_d
                    bxd += vxd * dt_d
                    byd += vyd * dt_d
                    bzd += vzd * dt_d
                    if byd <= ball_mod.BALL_R:
                        byd = ball_mod.BALL_R
                        if vyd < -0.05:
                            vyd, g1d, g2d, picd = ball_mod.resolver_rebote_rom(
                                vyd, g1d, g2d, nbd, picd, e_d
                            )
                            nbd += 1
                            vxd *= f_d
                            vzd *= f_d
                        else:
                            vyd = 0.0
                    if nbd >= 2 or abs(bzd) > lim_z_d + 2.5:
                        break
                    fut_bx.append(bxd)
                    fut_by.append(byd)
                    fut_bz.append(bzd)
                    fut_nb.append(nbd)
                    use_obj = self._obj_cruza and self._obj is not None
                    tx_s = self._obj[0] if use_obj else bxd
                    raw_tz = self._obj[1] if use_obj else bzd
                    if self.lado > 0:
                        tz_s = max(0.35, min(lim_z_d, raw_tz))
                    else:
                        tz_s = max(-lim_z_d, min(-0.35, raw_tz))
                    to_bx = tx_s - pxd
                    to_bz = tz_s - pzd
                    dist_p = math.hypot(to_bx, to_bz)
                    if dist_p > 0.05:
                        fx_s = (ACEL * 1.65 + FRENO) if (to_bx * pvxd < 0.0) else (FRENO + ACEL)
                        fz_s = (ACEL * 1.65 + FRENO) if (to_bz * pvzd < 0.0) else (FRENO + ACEL)
                        pvxd += (to_bx / dist_p) * fx_s * dt_d
                        pvzd += (to_bz / dist_p) * fz_s * dt_d
                        vm_s = math.hypot(pvxd, pvzd)
                        if vm_s > spd_ia:
                            pvxd *= spd_ia / vm_s
                            pvzd *= spd_ia / vm_s
                        pxd = max(-hw_d - 1.1, min(hw_d + 1.1, pxd + pvxd * dt_d))
                        if self.lado > 0:
                            pzd = max(0.35, min(lim_z_d, pzd + pvzd * dt_d))
                        else:
                            pzd = max(-lim_z_d, min(-0.35, pzd + pvzd * dt_d))
                    run_px.append(pxd)
                    run_pz.append(pzd)
                alcanza_pie_pronto = False
                for r_idx in range(max(0, len(fut_bx) - n_wu_d + 1)):
                    px_p = run_px[r_idx]
                    pz_p = run_pz[r_idx]
                    for kw in range(r_idx + n_wu_d - 1, min(len(fut_bx), r_idx + n_wu_d + 8)):
                        bx_k = fut_bx[kw]
                        by_k = fut_by[kw]
                        bz_k = fut_bz[kw]
                        nb_k = fut_nb[kw]
                        hm_k = 2.65 if abs(bz_k) < 7.2 else 1.45
                        alt_k = by_k > ALT_MIN_CONTACTO or (abs(bz_k) < 3.0 and by_k > ALT_MIN_CONTACTO * 0.64)
                        if (alt_k and by_k <= hm_k and (bz_k * float(self.lado) >= 0.35)
                                and (b.bounces > 0 or nb_k > 0 or abs(self.z) < 4.5)
                                and abs(bz_k - pz_p) <= 1.13
                                and math.hypot(bx_k - px_p, bz_k - pz_p) <= reach_pie - 0.04):
                            alcanza_pie_pronto = True
                            break
                    if alcanza_pie_pronto:
                        break
                if not alcanza_pie_pronto:
                    puede_lunge_buceo = False
                    dive_tx, dive_tz = b.x, b.z
                    first_dive_f = 99
                    spd_dive_p = max(spd_ia, VEL_BASE * self.vel) * 1.15
                    for _il in range(min(14, len(fut_bx))):
                        bx_l = fut_bx[_il]
                        by_l = fut_by[_il]
                        bz_l = fut_bz[_il]
                        nb_l = fut_nb[_il]
                        hm_l = 2.65 if abs(bz_l) < 7.2 else 1.45
                        if (by_l >= 0.20 and by_l <= hm_l and (bz_l * float(self.lado) >= 0.35)
                                and (b.bounces > 0 or nb_l > 0 or abs(self.z) < 4.5)):
                            t_l = float(_il + 1) * dt_d
                            dx_l = bx_l - self.x
                            dz_l = bz_l - self.z
                            d_l = math.hypot(dx_l, dz_l)
                            scale_l = min(d_l, spd_dive_p * t_l) / max(0.1, d_l)
                            pxl = self.x + dx_l * scale_l
                            pzl = self.z + dz_l * scale_l
                            if self.lado > 0:
                                pzl = max(0.35, min(lim_z_d, pzl))
                            else:
                                pzl = max(-lim_z_d, min(-0.35, pzl))
                            if math.hypot(bx_l - pxl, bz_l - pzl) <= alcance_max - 0.04:
                                first_dive_f = _il + 1
                                dive_tx = bx_l
                                dive_tz = bz_l
                                break
                    if (d_ahora <= alcance_max - 0.03 and altura_buceo_ok
                            and (first_dive_f <= 6 or (b.y <= ALT_MIN_CONTACTO and b.vy < 1.0) or len(fut_bx) <= 6)):
                        puede_lunge_buceo = True
                        dive_tx = b.x
                        dive_tz = b.z
                    elif first_dive_f <= 6:
                        puede_lunge_buceo = True
                    if puede_lunge_buceo and partido.dobles:
                        for mate in partido.jugadores:
                            if mate.lado == self.lado and mate is not self:
                                if mate.dive_t > 0.20 or (mate.swing_t > 0.0 and not mate.swing_conecto):
                                    puede_lunge_buceo = False
                                    break
                                if mate.caido <= 0.0 and mate.saque_fallo_t <= 0.0:
                                    if (abs(self.z) < 5.5 and b.bounces <= 1 and (b.vz * float(self.lado)) > 1.5
                                            and abs(mate.z) > 6.0 and abs(b.z) < abs(mate.z) and d_ahora > 1.55):
                                        puede_lunge_buceo = False
                                        break
                                    spd_m = VEL_BASE * (0.80 + 0.40 * (float(mate.vel) - 0.75) / 0.15)
                                    t_mate = math.hypot(dive_tx - mate.x, dive_tz - mate.z) / max(3.5, spd_m)
                                    t_yo = math.hypot(dive_tx - self.x, dive_tz - self.z) / max(3.5, spd_ia)
                                    if t_mate <= t_yo or (t_mate < t_yo + 0.10 and math.hypot(b.x - mate.x, b.z - mate.z) <= d_ahora + 0.15):
                                        puede_lunge_buceo = False
                                        break
                    if puede_lunge_buceo:
                        boton_d = 'X' if (b.y < 0.45 or (d_ahora > 2.05 and abs(self.x) > court.half_width(partido.dobles) * 0.80)) else 'A'
                        dir_d = self._apuntar(partido, b, boton_d)
                        self.bucear(dive_tx, dive_tz)
                        self.dir_actual = dir_d
                        self.intentar_golpe(partido, boton_d, dir_d)

    def _elegir_boton_ia(self, partido, alt: float, bz_hit: float, ai_val: float) -> str:
        if bz_hit * self.lado > -0.2 and alt > 1.55 and abs(bz_hit) < 6.8:
            return 'A'
        if alt < 0.45:
            return 'X'
        opp_en_red = False
        opp_lejos = False
        for j in partido.jugadores:
            if j.lado != self.lado:
                if abs(j.z) < 4.8:
                    opp_en_red = True
                if not partido.dobles and abs(j.z) > 10.6:
                    opp_lejos = True
        if opp_en_red and abs(bz_hit) > 6.2 and self.rng.random() < 0.30 * ai_val:
            return 'X'
        if opp_lejos and abs(bz_hit) < 7.2 and alt >= 0.70 and self.rng.random() < 0.22 * ai_val:
            return 'B'
        r = self.rng.random()
        return 'A' if r < 0.84 else ('B' if r < 0.94 else 'X')

    # ------------------------------------------------------------------
    def _apuntar(self, partido, b, boton: str = 'A', bx_orig: float = 999.0, bz_orig: float = 999.0) -> float:
        """Direccion del golpe, en angulo de MARCO DE MUNDO (ver golpear()).

        Apunta al espacio abierto del lado rival leyendo su posicion/inercia y
        profundidad, modulando anchura y mezcla tactica por `ai` del personaje y
        respetando el tope seguro dentro de linea. Espejo de player.gd::_apuntar.
        """
        bx_a = bx_orig if bx_orig != 999.0 else b.x
        bz_a = bz_orig if bz_orig != 999.0 else b.z
        hw = court.half_width(partido.dobles)
        ai_val = float(getattr(self.ch, 'ai', 0.85) if not isinstance(self.ch, dict) else self.ch.get('ai', 0.85))
        agilidad = max(0.0, min(1.0, (ai_val - 0.70) / 0.25))
        en_buceo = self.dive_t > 0.0
        max_frac = FRAC_MAX_ROM + (FRAC_ATAQUE_IA - FRAC_MAX_ROM) * agilidad
        if en_buceo:
            max_frac = min(max_frac, 0.56)

        opps = [j for j in partido.jugadores if j.lado != self.lado]
        min_opp_z = 12.0
        max_opp_z = 0.0
        for opp in opps:
            min_opp_z = min(min_opp_z, abs(opp.z))
            max_opp_z = max(max_opp_z, abs(opp.z))

        prof_mu = PROF_ROM - 0.55 * agilidad
        prof_sig = PROF_SIGMA_ROM * (1.0 - 0.25 * agilidad)
        if boton == 'X':
            prof_mu = PROF_MAX_ROM - 1.25
            prof_sig = 0.85
        elif boton == 'B' and not partido.dobles and max_opp_z > 9.5:
            prof_mu = PROF_MIN_ROM + 0.85
            prof_sig = 0.65
        elif min_opp_z < 5.0:
            prof_mu = PROF_ROM + 2.0
        prof = self.rng.gauss(prof_mu, prof_sig)
        if prof < PROF_MIN_ROM:
            prof = PROF_MIN_ROM
        elif prof > PROF_MAX_ROM:
            prof = PROF_MAX_ROM
        self._prof_obj = prof

        objetivo_x = 0.0
        if not opps:
            signo_f = -1 if (self.idx % 2 == 0) else 1
            if self.rng.random() < 0.35:
                signo_f = -signo_f
            objetivo_x = signo_f * hw * self.rng.uniform(FRAC_MIN_ROM, FRAC_MAX_ROM)
        elif not partido.dobles:
            opp = opps[0]
            ox = max(-hw, min(hw, opp.x + opp.vx * 0.26))
            if abs(ox) >= 0.45:
                signo = -1.0 if ox > 0.0 else 1.0
            else:
                signo = -1.0 if b.x >= 0.0 else 1.0
            if self.rng.random() < 0.14 * (1.15 - agilidad):
                signo = -signo
            frac_min = FRAC_MIN_ROM + 0.14 * agilidad
            if min_opp_z < 5.0 and not en_buceo:
                frac_min = min(max_frac, 0.56)
            frac = self.rng.uniform(min(frac_min, max_frac), max_frac)
            objetivo_x = signo * hw * frac
        else:
            w_lado = hw * min(max_frac * 0.76, 0.70)
            cand_gap = max(-w_lado, min(w_lado, (opps[0].x + opps[1].x) * 0.5)) if len(opps) >= 2 else 0.0
            cands = [-w_lado, 0.0, w_lado, cand_gap]
            best_c = 0.0
            best_score = -1.0
            for c in cands:
                d_min = 99.0
                for opp in opps:
                    ox_d = max(-hw, min(hw, opp.x + opp.vx * 0.24))
                    dd = math.hypot((c - ox_d) * 1.15, (prof - abs(opp.z)) * 0.30)
                    if dd < d_min:
                        d_min = dd
                score = d_min + self.rng.random() * (0.45 * (1.15 - agilidad))
                if score > best_score:
                    best_score = score
                    best_c = c
            objetivo_x = best_c

        objetivo_z = -(prof * self.lado)
        ang = self.apuntar_a(bx_a, bz_a, objetivo_x, objetivo_z)
        self._alcance_obj = None
        return ang

    # ------------------------------------------------------------------
    def apuntar_a(self, bx: float, bz: float, objetivo_x: float,
                  objetivo_z: float) -> float:
        """Direccion para un objetivo ELEGIDO, en angulo de MARCO DE MUNDO.

        bx/bz es por donde la pelota SALDRA de verdad (en intentar_golpe
        se le pasa la posicion ya arrastrada al punto de impacto, igual
        que hace golpear()).  Es el mismo calculo que _apuntar() hace con
        un objetivo elegido al azar: aqui el objetivo se lo pasa quien
        manda (la persona, ver Main.gd::_controlar), se calcula en el
        instante del golpe, y fija _prof_obj/_alcance_obj, que son la
        profundidad y la distancia que golpear() usa como tope de
        alcance.  Asi el mando elige a la vez HACIA DONDE (objetivo_x) y
        QUE DE LEJOS (objetivo_z = prof metros pasada la red).  Espejo
        exacto de player.gd::apuntar_a; el orden de llamadas al RNG
        termina en el gauss de sigma, igual que en _apuntar.
        """
        prof = abs(objetivo_z)
        if prof < PROF_MIN_ROM:
            prof = PROF_MIN_ROM
        elif prof > PROF_MAX_ROM:
            prof = PROF_MAX_ROM
        self._prof_obj = prof

        # EL ANGULO SE CALCULA CONTRA EL LARGO NOMINAL DEL VUELO, que es
        # d_red + prof, EXACTAMENTE el tope de golpear(): la pelota se
        # frena para botar prof metros pasada la red, asi que ese es el
        # vuelo que hay que asumir. Antes eran 13 m fijos y el vuelo real
        # era de 16-24 m: el lateral se sobrepasaba un 23-85% (medido con
        # tools/sonda_golpes.gd: los outs salian con 10-23 grados y
        # t_vuelo == t_pred, o sea fallaba la PUNTERIA, no la fisica). Con
        # atan2(dx, dz) el mismo objetivo lateral daba un angulo 2-3 veces
        # mayor cuando el objetivo estaba cerca (dz=5,5) que cuando estaba
        # lejos (dz=16).
        # EL PUNTO DE PARTIDA ES LA PELOTA, NO EL JUGADOR: la pelota sale
        # de b.x/b.z (hasta 1,5 m de alcance de distancia del jugador, y
        # 2,55 m buceando), y el angulo se construye con ese origen.  Con
        # self.x el bote se desplazaba exactamente esa Î´ (medido con
        # diag_punteria.py: el error lateral era la distancia pelota-
        # jugador, no la dispersion del tiro), y salian botes con |u| 0,2
        # por debajo o por encima del objetivo.  Espejo de player.gd.
        dx = objetivo_x - bx
        dz = objetivo_z - bz
        # ALCANCE REAL HASTA EL OBJETIVO.  golpear() mide el vuelo en
        # horizontal (la distancia DIAGONAL recorrida): con el tope
        # d_red + prof, que es solo la profundidad, un objetivo al costado
        # aterriza CORTO porque al recortar la velocidad se recorta tambien
        # el lateral.  Medido con diag_mira.py: err.z -0,61 m en la esquina
        # derecha y -1,00 en la izquierda, y el bote se quedaba 0,6-1,0 m
        # por delante del punto pedido.  Con la distancia exacta el tope
        # deja el bote en el objetivo.  Espejo de player.gd::apuntar_a.
        self._alcance_obj = math.hypot(dx, dz)
        r_nom = max(8.0, abs(bz) + prof)
        ang = math.atan2(dx, -r_nom * self.lado)

        # TOPE DE ANGULO LATERAL.  Es un RESPALDO, no un limitador: con el
        # objetivo ya dentro de FRAC_MIN_ROM..FRAC_MAX_ROM y la dispersion
        # de abajo, el angulo sistematico que hace falta esta siempre por
        # debajo de 0,45 rad (jugador en -4,115 apuntando a +2,26 m sobre
        # 15 m de vuelo).  El tope viejo era 0,21 rad (12 grados) y SE
        # COMIA el objetivo: un jugador escorado no llegaba a su punta y el
        # bote caia pegado al eje, de ahi el 40% de los botes con |u| <
        # 0,30 contra el 27% del ROM (landings_nosotros.py, HALLAZGOS 35.3).
        eje = 0.0 if dz > 0 else math.pi
        desv = (ang - eje + math.pi) % (2 * math.pi) - math.pi
        tope = 0.62
        ang = eje + max(-tope, min(tope, desv))

        # DISPERSION ANGULAR, calibrada contra los aterrizajes del ROM.
        # Con (0,018 + 0,0045*d) la sigma a 19 m era 0,104 rad, o sea
        # 2,0 m de sigma lateral: |u| p99 = 1,91 y 297 de 2129 botes
        # cruzaban la linea aunque el objetivo estuviera dentro
        # (smash-tennis-py/landings_nosotros.py, HALLAZGOS 35.3).  Con
        # (SIGMA_LAT_ROM + SIGMA_LAT_ROM_D*d) la sigma es 0,022 rad a
        # 19 m = 0,42 m de lateral = |u| p99 0,69, contra el 0,675 del
        # ROM.  Sigue creciendo con la distancia y sigue modulada por el
        # control: el error pesa cuando el objetivo esta lejos.
        d = math.hypot(dx, dz)
        ctrl_val = float(getattr(self.ch, 'control', 0.85)) if hasattr(self.ch, 'control') else 0.85
        ctrl_factor = min(1.40, max(0.65, 1.40 - 0.50 * ((ctrl_val - 0.70) / 0.26)))
        sigma = (SIGMA_LAT_ROM + SIGMA_LAT_ROM_D * d) * ctrl_factor
        ang += self.rng.gauss(0.0, sigma)
        return ang

    def ai_posicionar(self, dt: float, partido, b):
        hw = court.half_width(partido.dobles)
        viene_a_mi = (b.vz * float(self.lado)) > 0.2
        viejo = getattr(self, '_obj', None)
        edad = partido.t - getattr(self, '_obj_t', -99.0)
        flanco = viene_a_mi != getattr(self, '_obj_cruza', False)
        rebote_nuevo = viene_a_mi and b.bounces != getattr(self, '_obj_bounces', -1)

        if not viene_a_mi:
            self._react_t = -99.0
        elif flanco and getattr(self, '_react_t', -99.0) < -50.0:
            self._react_t = partido.t
        ai_val = float(getattr(self.ch, 'ai', 0.85) if not isinstance(self.ch, dict) else self.ch.get('ai', 0.85))
        react_s = REACCION_IA_S * max(0.70, min(1.30, 1.25 - 0.50 * ((ai_val - 0.75) / 0.20)))
        if partido.estado.name == 'SAQUE':
            react_s *= 0.30
        react = viene_a_mi and \
            (partido.t - getattr(self, '_react_t', -99.0)) < react_s
        spd = VEL_BASE * (0.80 + 0.40 * (float(self.vel) - 0.75) / 0.15)

        if not react and (viejo is None or not viene_a_mi
                          or edad > 0.06 or flanco or rebote_nuevo):
            if viene_a_mi:
                obj = intercepcion(b, self.lado, self.x, self.z,
                                   spd * 0.98, 2.5,
                                   partido.surface,
                                   abs(self.z) < 4.5 and partido.estado.name != 'SAQUE')
                if obj is not None:
                    bx_obj = float(obj[0])
                    bz_obj = float(obj[1])
                    yo_cubro = True
                    if partido.dobles and partido.estado.name != 'SAQUE':
                        for mate in partido.jugadores:
                            if (mate.lado == self.lado and mate is not self
                                    and mate.caido <= 0.0 and mate.dive_t <= 0.0
                                    and mate.saque_fallo_t <= 0.0):
                                spd_m = VEL_BASE * (0.80 + 0.40 * (float(mate.vel) - 0.75) / 0.15)
                                t_yo = math.hypot(bx_obj - self.x, bz_obj - self.z) / max(3.5, spd)
                                t_mate = math.hypot(bx_obj - mate.x, bz_obj - mate.z) / max(3.5, spd_m)
                                if abs(bz_obj) > 6.5:
                                    if abs(self.z) < 5.5:
                                        t_yo += 0.14
                                    if abs(mate.z) < 5.5:
                                        t_mate += 0.14
                                elif abs(bz_obj) < 5.2:
                                    if abs(self.z) > 6.5:
                                        t_yo += 0.18
                                    if abs(mate.z) > 6.5:
                                        t_mate += 0.18
                                if t_mate + 0.14 < t_yo:
                                    yo_cubro = False
                                    sup_x = max(-hw * 0.72, min(hw * 0.72, -bx_obj * 0.48))
                                    sup_z = (4.2 if (abs(bz_obj) > 6.2 or abs(mate.z) > 6.2) else 9.4) * float(self.lado)
                                    self._obj = (sup_x, sup_z)
                                break
                    if yo_cubro:
                        despl_x = bx_obj - self.x
                        r_offset = 0.0
                        if abs(despl_x) > 0.35:
                            diestro = (self.arm == 1)
                            es_forehand = (despl_x * float(self.lado) * (1.0 if diestro else -1.0) >= 0.0)
                            r_offset = (0.38 if es_forehand else -0.38) * float(self.lado)
                        self._obj = (bx_obj - r_offset, bz_obj + 0.14 * float(self.lado))
                    self._obj_t = partido.t
                    self._obj_bounces = b.bounces
                else:
                    vz_safe = b.vz if abs(b.vz) > 1.0 else (float(self.lado) * 16.0)
                    t_est = max(0.1, (float(self.lado) * 9.5 - b.z) / vz_safe)
                    px_est = max(-hw, min(hw, b.x + b.vx * t_est))
                    self._obj = (px_est, 9.5 * float(self.lado))
                    self._obj_t = partido.t
                    self._obj_bounces = b.bounces
            else:
                if partido.dobles:
                    lado_pref = -1.0 if (self.idx % 2 == 0) else 1.0
                    rec_x = max(-hw * 0.78, min(hw * 0.78, b.x * 0.32 + lado_pref * hw * 0.42))
                    rec_z = (4.0 if (self.idx % 2 == 0) else 9.3) * float(self.lado)
                    self._obj = (rec_x, rec_z)
                else:
                    ai_rec = float(getattr(self.ch, 'ai', 0.85) if not isinstance(self.ch, dict) else self.ch.get('ai', 0.85))
                    subir_red = abs(self.z) < 7.2 and b.z * float(self.lado) < -4.0 and ai_rec >= 0.80
                    rec_z = (3.9 if (abs(self.z) < 5.2 or subir_red) else 9.6) * float(self.lado)
                    self._obj = (max(-hw * 0.48, min(hw * 0.48, b.x * 0.40)), rec_z)
                self._obj_t = partido.t
                self._obj_bounces = b.bounces
            self._obj_cruza = viene_a_mi
            viejo = getattr(self, '_obj', None)

        px, pz = viejo if viejo else (0.0, 9.6 * float(self.lado))
        self._mover_ia_hacia(dt, px, pz, spd, hw)

    def _ai_esperar_saque(self, dt: float, partido, b):
        srv = partido.get(partido.serve_index)
        if not partido.dobles:
            signo_rec = -getattr(srv, '_saque_lado_x', 1.0)
            sgl_hw = court.SINGLES_HALF_W
            tx = signo_rec * max(sgl_hw * 0.46, min(sgl_hw * 0.68, sgl_hw * 0.44 + abs(b.x) * 0.25))
            tz = (court.BASELINE_HALF + 0.25) * float(self.lado)
        else:
            tx = getattr(self, '_saque_espera_x', self.x)
            tz = getattr(self, '_saque_espera_z', self.z)
        self._obj = (tx, tz)
        self._obj_t = partido.t
        self._obj_cruza = False
        self._react_t = -99.0
        spd = VEL_BASE * (0.80 + 0.40 * (float(self.vel) - 0.75) / 0.15)
        self._mover_ia_hacia(dt, tx, tz, spd, court.half_width(partido.dobles))
        if abs(tx - self.x) <= 0.10 and abs(tz - self.z) <= 0.10:
            self.dir_actual = math.atan2(b.x - self.x, b.z - self.z)

    def _mover_ia_hacia(self, dt: float, px: float, pz: float, spd: float, hw: float):
        if self.swing_t > 0.0 or self.dive_t > 0.0 or self.caido > 0.0 or self.golpe_t > 0.0:
            return
        px = max(-hw - 0.6, min(hw + 0.6, px))
        lim_p = court.BASELINE_HALF + 0.78
        if pz * self.lado < 0.35:
            pz = 0.8 * float(self.lado)
        elif pz * self.lado > lim_p:
            pz = lim_p * float(self.lado)

        dx = px - self.x
        dz = pz - self.z
        d = math.hypot(dx, dz)
        if d > 0.06:
            prisa = max(0.78, min(1.0, d / 0.35))
            fx_ai = (ACEL * 1.65 + FRENO) if (dx * self.vx < 0.0) else (FRENO + ACEL * prisa)
            fz_ai = (ACEL * 1.65 + FRENO) if (dz * self.vz < 0.0) else (FRENO + ACEL * prisa)
            self.vx += (dx / d) * fx_ai * dt
            self.vz += (dz / d) * fz_ai * dt
            v_mag_ai = math.hypot(self.vx, self.vz)
            if v_mag_ai > spd:
                esc_ai = spd / v_mag_ai
                self.vx *= esc_ai
                self.vz *= esc_ai
        if abs(dz) > 0.15 or d > 0.35:
            self.dir_actual = math.atan2(dx, dz)

    @staticmethod
    def _predecir(b, partido) -> tuple[float, float]:
        """Prediccion simple: donde tocara el suelo.

        La gravedad es la del JUEGO (32 m/s^2), no la de la Tierra: con 9.81
        la IA predecÃ­a un punto de caida 1.8 veces mas lejos de lo que era, y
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
                 superficie=None, permite_volea: bool = True):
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

    Y SOLO PROPOSE VOLEAS DONDE SE PUEDE VOLEAR: la regla del golpe
    (b.bounces > 0 o |z| del jugador < 4.5) prohibe pegarle a un balon que
    aun no ha botado a un jugador de fondo.  Sin esta guarda el predictor
    devolvia el primer punto alcanzable EN EL AIRE (56 de 67 casos medidos
    con tools/sonda_golpes.gd en Godot), el receptor corria a por el -la
    pelota pasaba a 0,00 m del punto predicho pero el jugador estaba a
    3,65 m- y no podia pegarle ni antes ni despues.  Espejo de player.gd.

    Devuelve (x, z, es_fondo) para que el llamante sepa si el punto es
    antes o despues del rebote.
    """
    from .ball import AIR_RHO, AREA, BALL_R, CD, G, MASS, resolver_rebote_rom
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
    # LAS MISMAS GRAVEDADES DUALES G1/G2 QUE LA PELOTA REAL (ball.step):
    # G1 subiendo, G2 bajando.  Con G fija = 32 el punto de cruce salia
    # desviado y el receptor se colocaba a 1,77 m (mediana) de donde caia
    # la bola de verdad.  Espejo de player.gd (intercepcion).
    g1m, g2m = b.g1, b.g2
    nb = b.bounces
    picado_m = b.flag_saque_picado
    dt = 1 / 120
    pasos = int(max_t / dt)
    v_jug = max(3.5, v_jug)

    reboto = False
    mejor_buceo = None  # (t_llegada - t_pelota, x, z, es_fondo) en ventana de buceo
    carrera = None      # (t_llegada - t_pelota, x, z, es_fondo) del mejor fallback jugable
    r_pie_x = 0.85
    r_pie_z = 0.55
    r_buceo = ALCANCE_BUCEO + RADIO_CUERPO - 0.25
    lim_z = court.BASELINE_HALF + 0.80
    lim_x = court.DOUBLES_HALF_W + 1.05
    for i in range(pasos):
        t = (i + 1) * dt
        sp = math.sqrt(vx * vx + vy * vy + vz * vz)
        kk = kd * sp
        vx += -kk * vx * dt
        vy += (-(g1m if vy >= 0.0 else g2m) - kk * vy) * dt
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
            if vy < -0.05:
                vy, g1m, g2m, picado_m = resolver_rebote_rom(
                    vy, g1m, g2m, nb, picado_m, e
                )
                nb += 1
                vx *= fric
                vz *= fric
                spin *= spin_gain
                if vy < 0.25 and abs(vz) < 0.4:
                    break
            else:
                vy = 0.0
                vx *= 0.985
                vz *= 0.985
                if abs(vx) < 0.1 and abs(vz) < 0.1:
                    break
        elif (reboto or permite_volea or abs(z) < 4.5) \
                and z * lado > 0.30 and 0.25 <= y <= (2.65 if abs(z) < 7.2 else 1.45):
            d_cuerpo = math.hypot(x - px, z - pz)
            req_dx = max(0.0, abs(x - px) - r_pie_x)
            req_dz = max(0.0, abs(z - pz) - r_pie_z)
            d_req = math.hypot(req_dx, req_dz)
            t_pie = (0.06 if d_req > 0.20 else 0.0) + d_req / v_jug
            en_pista = abs(x) <= lim_x and abs(z) <= lim_z
            if t_pie <= t and en_pista and y >= ALT_MIN_CONTACTO:
                return (x, z, reboto)
            t_dive = max(0.0, d_cuerpo - r_buceo) / v_jug + 0.06
            if t_dive <= t and en_pista:
                m_b = t_dive - t
                if mejor_buceo is None or m_b < mejor_buceo[0]:
                    mejor_buceo = (m_b, x, z, reboto)
            penal = 0.0 if en_pista else 10.0
            t_cost = (d_cuerpo / v_jug) - t + penal
            if carrera is None or t_cost < carrera[0]:
                carrera = (t_cost, x, z, reboto)

    if mejor_buceo is not None:
        return (mejor_buceo[1], mejor_buceo[2], mejor_buceo[3])
    if carrera is not None:
        return (carrera[1], carrera[2], carrera[3])
    return None
