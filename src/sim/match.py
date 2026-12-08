"""
match.py - Estado de partido, saque, marcador y bucle de juego.

Reglas del manual europeo:
  EXHIBITION : 1-4 jugadores, eliges personaje, pista (9) y numero de sets
               (a 3 sets gana quien haga 2; a 5 sets, quien haga 3)
  TOURNAMENT : 5 eventos mayores, partidas de 1 set, pistas predeterminadas,
               singles o dobles (1P&COM o 1P&2P), para ganar el evento hay
               que ganar 3 partidos; si pierdes uno se rehace desde el
               principio. Ganar los 5 = Grand Slam = juego superado.
  Password   para continuar un torneo otro dia.

Puntuacion: 15/30/40, deuce, diferencia de 2.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from . import court, shots, characters, referee, rng
from .ball import BallSim, BALL_R
from .player import Player, IA_JUGADOR


GRAVEDADES_ROM = [
    (52.0, 20.0), (25.0, 28.0), (25.0, 25.0), (27.0, 28.0),
    (21.0, 43.0), (64.0, 64.0), (45.0, 40.0), (56.0, 56.0),
    (22.0, 32.0), (3.0, 56.0), (2.0, 52.0), (1.0, 24.0),
    (25.0, 25.0), (22.0, 30.0), (5.0, 21.0), (5.0, 52.0),
    (14.0, 14.0), (14.0, 31.0), (20.0, 31.0), (17.0, 32.0),
    (34.0, 34.0), (54.0, 54.0), (61.0, 61.0), (75.0, 75.0),
]

# --- RELOJ DE PRESENTACION ------------------------------------------------
#
# VELOCIDAD GENERAL DEL JUEGO pedida: 0.9 = un 10 % mas lento.
#
# NO se toca dt ni ninguna magnitud de la fisica: cada Partido.update() sigue
# avanzando EXACTAMENTE un frame del ROM (1/60) y la paridad 1:1 del sim/ no
# cambia.  Lo que baja es cuantos pasos se ejecutan por segundo de reloj real:
# 60 -> 54.  Asi pelota, jugadores, animaciones y tiempos tardan un 10 % mas
# sin que ni un solo frame deje de ser el del original.
#
# Espejo de match.gd::VELOCIDAD_JUEGO (alli lo aplica Engine.time_scale, porque
# el bucle de Godot acumula delta real contra DT=1/60).
VELOCIDAD_JUEGO = 0.9


class Estado(Enum):
    ESPERA_SAQUE = 'espera_saque'
    TOSS = 'toss'
    SAQUE = 'saque'
    RALLY = 'rally'
    PUNTO = 'punto'
    FIN_PARTIDO = 'fin_partido'


@dataclass
class Equipo:
    jugadores: list[Player] = field(default_factory=list)
    puntos_set: int = 0
    juegos: int = 0
    sets_ganados: int = 0


def vy_necesaria_red(alto: float, b_y: float, t: float, g1: float,
                     g2: float, con_g2: bool) -> float:
    """Velocidad vertical inicial minima para cruzar la red a >= alto.

    El modelo viejo mide todo el vuelo hasta la cinta con g1, pero la
    integracion real de la pelota usa g1 subiendo y g2 BAJANDO (ball.py:
    cur_g = g1 if vy >= 0 else g2), y hay pares de la ROM como (16, 48)
    en los que la caida es 3 veces mas rapida de lo que la guarda
    asumia.  Medido con diag_mira_red.py (semilla 1001): la guarda
    prometia 1,67 m de paso y la pelota cruzaba a 0,54 m contra 0,93 de
    red -> falta NET.

    con_g2=False (IA y saque, calibrados contra los aterrizajes del ROM
    con el modelo viejo) devuelve EXACTAMENTE el calculo de siempre, la
    misma expresion bit a bit.  Solo el golpe con objetivo del mando
    (alc_obj != None en golpear) pasa con_g2=True.  Espejo de
    match.gd::vy_necesaria_red.
    """
    u1 = (alto - b_y) / t + 0.5 * g1 * t
    if not con_g2 or g2 <= g1 or u1 >= g1 * t:
        # modelo viejo: o no cambia nada (g2 <= g1 la caida es mas lenta
        # y u1 es cota por debajo), o la pelota no llega a apexar antes
        # de la cinta y g2 no se entera.
        return u1
    # La pelota apexa antes de la red: hay que invertir y(t) con la
    # caida en g2.  f(u) = y(t) - alto es una cuadratica con a < 0
    # (g2 > g1), f(0) = c y f(g1*t) > 0 (por la condicion u1 < g1*t),
    # asi que tiene dos raices positivas y vale entre ellas: la MENOR es
    # la velocidad minima que pasa la cinta.
    a = (g1 - g2) / (2.0 * g1 * g1)
    bco = g2 * t / g1
    c = b_y - 0.5 * g2 * t * t - alto
    if c >= 0.0:
        # ni siquiera un lanzamiento en plano pasa por debajo: no hay
        # nada que subir (ademas u1 < 0 y el guard ya no sube nada).
        return u1
    disc = bco * bco - 4.0 * a * c
    return (-bco + math.sqrt(disc)) / (2.0 * a)


class Partido:
    def __init__(self, n_humanos: int = 1, dobles: bool = False,
                 court_key: str = 'hard', sets_a_ganar: int = 2,
                 chars: list[int] | None = None, semilla: int = 1234):
        self.rng = rng.SNESRandom(semilla)
        self.dobles = dobles
        self.sets_a_ganar = sets_a_ganar
        # 0 humanos es legitimo (partido CPU contra CPU). Antes el minimo era
        # 1, lo que hacia imposible jugar solo y dejaba el partido colgado en
        # ESPERA_SAQUE para siempre: el unico "humano" no hacia su saque.
        self.n_humanos = max(0, min(4, n_humanos))

        cc = court.COURTS
        cd = next((c for c in cc if c['key'] == court_key), cc[0])
        self.surface = court.SURFACES[cd['surface']]
        self.court_def = cd

        # equipos
        if not chars:
            chars = []
        n_act = max(20, characters.cantidad())
        while len(chars) < (4 if self.dobles else 2):
            chars.append(self.rng.randi_range(0, n_act - 1))
        self.equipos = [Equipo(), Equipo()]
        self._asignar_players(chars[:4 if self.dobles else 2])

        self.serve_index = 0
        self.primer_saque = True
        self.faults = 0
        self.estado = Estado.ESPERA_SAQUE
        self.rally = 1.0          # rampa de velocidad, se resetea en cada punto
        self.t = 0.0
        self.ball = BallSim(self.surface, court_key=self.court_def['key'])
        self.ref = referee.Referee(dobles)
        self.bola_muerta_pos: tuple[float, float, float] | None = None
        self.ultimo_golpe: shots.Shot | None = None
        self.golpes_totales = 0
        self.terreno_sfx_seq = 0
        self.terreno_sfx_tipo = ''
        self.ultimo_jugador: int | None = None
        self.punto_ganador: int | None = None
        self.ganador: int | None = None
        self.tiebreak = False
        self.turnos_cambio = 0
        self.juegos_jugados = 0
        self.log: list[str] = []
        self.punto_t = 0.0
        self.toss_cae_t = 0.0
        self.strobo = False

    # ------------------------------------------------------------------
    def _asignar_players(self, char_idx: list[int]):
        n = 4 if self.dobles else 2
        for k in range(n):
            humano = k < self.n_humanos
            ch = characters.get(char_idx[k])
            lado = 1 if k % 2 == 0 else -1
            equipo = k % 2
            p = Player(k, ch, lado, equipo, humano, self.rng)
            self.equipos[equipo].jugadores.append(p)

    # ------------------------------------------------------------------
    @property
    def jugadores(self) -> list[Player]:
        return [p for e in self.equipos for p in e.jugadores]

    def get(self, i: int) -> Player:
        return self.jugadores[i]

    def lado_de(self, i: int) -> int:
        return 1 if i % 2 == 0 else -1

    # ------------------------------------------------------------------
    def update(self, dt: float):
        self.t += dt
        self.ref.update(dt)

        for p in self.jugadores:
            p.update(dt, self)

        b_ref = self.ball.ball
        prev_bx, prev_by, prev_bz = b_ref.x, b_ref.y, b_ref.z
        if self.estado in (Estado.TOSS, Estado.SAQUE, Estado.RALLY, Estado.PUNTO):
            # La pelota sigue su trayecto tras el punto hasta que frene (frenada medida en ROM).
            self.ball.step(dt)

        self._revisar_rebotes()
        self._revisar_fuera()
        self._revisar_colision_cuerpo(prev_bx, prev_by, prev_bz)

        if self.estado == Estado.ESPERA_SAQUE:
            self._tick_espera_saque(dt)
        elif self.estado == Estado.TOSS:
            # ROM $01:91CB..$9204: si no hubo swing y vuelve a la mano, recoge sin
            # falta; si ya se hizo swing (y se erro), cae al piso y rebota antes de
            # marcar falta.
            srv = self.get(self.serve_index)
            if self.toss_cae_t > 0.0:
                self.toss_cae_t -= dt
                if self.toss_cae_t <= 0.0:
                    self.toss_cae_t = 0.0
                    self._finalizar_falta_toss()
            elif self.ball.ball.vy < 0.0 and self.ball.ball.y <= 0.85 and srv.swing_t <= 0.0 and not srv.swing_en_toss:
                self.recoger_toss()
        elif self.estado == Estado.PUNTO:
            # LA PELOTA SALE DE ESCENA AL ACABAR EL PUNTO (espejo de match.gd).
            # El original corta la traza del OAM en cuanto acaba el punto y
            # nunca la deja mas de 3,0 m por detras del fondo ni fuera del
            # lateral de dobles (traza_pelota/traza.txt, 4843 frames). Aqui se
            # congela y se deja de dibujar en los mismos limites medidos.
            b = self.ball.ball
            if b.terrain_mode not in (12, 14):
                if abs(b.x) > 13.5 or b.z < -38.0 or b.z > 27.0:
                    b.alive = False
                    b.vx = 0.0
                    b.vy = 0.0
                    b.vz = 0.0
            if b.terrain_mode in (2, 6, 12, 14):
                dur_punto = 3.8
            else:
                dur_punto = 3.4 if (b.z < -13.0 or b.z > 14.0) else 2.6
            if self.t > self.punto_t + dur_punto:
                self._siguiente_tras_punto()

    punto_t = 0.0

    # ------------------------------------------------------------------
    def _tick_espera_saque(self, dt: float):
        srv = self.get(self.serve_index)
        # el servidor se coloca solo si es humano ya lo ha hecho
        if not srv.humano:
            srv.ai_serve_setup(self)

    # ------------------------------------------------------------------
    def preparar_saque(self):
        srv = self.get(self.serve_index)
        total_pts = 0
        if len(self.equipos) >= 2:
            total_pts = self.equipos[0].puntos_set + self.equipos[1].puntos_set
        lado_deuce = (total_pts % 2 == 0)
        # Regla oficial y del ROM ($01:A247/$A330):
        # En punto par (deuce), cada jugador defiende su derecha:
        #   cerca (lado=+1) -> +x ; lejos (lado=-1) -> -x.
        # En punto impar (ad), cada jugador defiende su izquierda:
        #   cerca (lado=+1) -> -x ; lejos (lado=-1) -> +x.
        signo_srv = (1.0 if lado_deuce else -1.0) * float(srv.lado)
        signo_rec = -signo_srv
        hw = court.half_width(self.dobles)
        x_saque = signo_srv * (hw * 0.38)
        z_saque = (court.BASELINE_HALF + 0.35) * float(srv.lado)
        self.toss_cae_t = 0.0

        if self.ball and self.ball.ball and (self.ball.ball.bounces > 0 or self.estado == Estado.PUNTO):
            b_old = self.ball.ball
            if b_old.terrain_mode in (2, 4, 6, 12, 14):
                self.bola_muerta_pos = None
            else:
                self.bola_muerta_pos = (b_old.x, b_old.y, b_old.z)

        for p in self.jugadores:
            p.vx = 0.0
            p.vz = 0.0
            p.swing_t = 0.0
            p.swing_en_toss = False
            p.dive_t = 0.0
            p.buceo_pend = False
            p.en_saque = False
            p.sacando = False
            p._serve_ready = 0
            p.pica_t = 0.0
            p.pica_dur = 0.0
            p.saque_recoge_t = 0.0
            p.saque_fallo_t = 0.0
            p.saque_fallo_dur = 0.0
            p.caido = 0.0
            p.golpe_t = 0.0
            p.golpe_dur = 0.0
            p.golpe_tipo = ''
            p.golpe_flip = False
            p.y = 0.0
            p.vy = 0.0
            p._ai_saque_pico = False
            p.swing_buffer = 0.0
            p._obj_t = -99.0
            p._react_t = -99.0
            p._obj_cruza = False
            p.dir_actual = math.pi if p.lado > 0 else 0.0

        srv.x = x_saque
        srv.z = z_saque
        srv._saque_lado_x = signo_srv
        srv._saque_espera_x = x_saque
        srv._saque_espera_z = z_saque
        srv.en_saque = True
        self.rally = 1.0
        self.estado = Estado.ESPERA_SAQUE

        b = self.ball.ball
        b.x = srv.x
        b.z = srv.z - float(srv.lado) * 0.35
        b.y = 0.90
        b.vx = b.vy = b.vz = 0.0
        b.spin = 0.0
        b.bounces = 0
        b.in_play = False
        b.terrain_mode = 0
        b.terrain_timer = 0
        b.wall_cd = 0.0
        b.cliff_ledge_cd = 0.0
        b.terrain_event_pos = None

        if self.dobles and len(self.jugadores) >= 4:
            srv_eq = srv.equipo
            comp_srv = None
            rec_team = []
            for p in self.jugadores:
                if p is srv:
                    continue
                if p.equipo == srv_eq:
                    comp_srv = p
                else:
                    rec_team.append(p)
            receptor = rec_team[0] if (lado_deuce and len(rec_team) >= 1) else (rec_team[1] if len(rec_team) >= 2 else None)
            comp_rec = rec_team[1] if (lado_deuce and len(rec_team) >= 2) else (rec_team[0] if len(rec_team) >= 1 else None)

            if comp_srv is not None:
                comp_srv.x = -signo_srv * (hw * 0.55)
                comp_srv.z = 4.45 * float(srv.lado)
                comp_srv._saque_lado_x = -signo_srv
                comp_srv._saque_espera_x = comp_srv.x
                comp_srv._saque_espera_z = comp_srv.z

            if receptor is not None:
                receptor.x = signo_rec * (court.SINGLES_HALF_W * 0.62)
                receptor.z = (court.BASELINE_HALF + 0.25) * float(receptor.lado)
                receptor._saque_lado_x = signo_rec
                receptor._saque_espera_x = receptor.x
                receptor._saque_espera_z = receptor.z

            if comp_rec is not None:
                comp_rec.x = signo_srv * (court.SINGLES_HALF_W * 0.56)
                comp_rec.z = 3.20 * float(comp_rec.lado)
                comp_rec._saque_lado_x = signo_srv
                comp_rec._saque_espera_x = comp_rec.x
                comp_rec._saque_espera_z = comp_rec.z
        else:
            for p in self.jugadores:
                if p is srv:
                    continue
                p.x = signo_rec * (court.SINGLES_HALF_W * 0.56)
                p.z = (court.BASELINE_HALF + 0.25) * float(p.lado)
                p._saque_lado_x = signo_rec
                p._saque_espera_x = p.x
                p._saque_espera_z = p.z

    def lanzar_toss(self, jugador: Player):
        if self.estado != Estado.ESPERA_SAQUE or jugador.idx != self.serve_index or jugador.sacando or jugador.pica_t > 0.0:
            return
        self.bola_muerta_pos = None
        self.toss_cae_t = 0.0
        jugador.vx = 0.0
        jugador.vz = 0.0
        jugador._serve_ready = 0
        jugador.saque_recoge_t = 0.0
        jugador.swing_buffer = 0.0
        b = self.ball.ball
        b.x = jugador.x
        b.y = 0.90
        b.z = jugador.z - float(jugador.lado) * 0.35
        b.vx = b.vy = b.vz = 0.0
        # velocidad de lanzamiento para que el apex sea el del saque, 2.85 m.
        #
        # ESTA MAGNITUD ESTABA FIJA EN 7.48, que es sqrt(2*9.81*2.85): la
        # velocidad correcta para la gravedad de la Tierra. Con la gravedad del
        # juego (32 m/s^2) el mismo 7.48 da un apex de 0.87 m, el saque se
        # contactaba a 0.81 m en vez de 2.85 y se iba de fondo: medido, el 70%
        # de los puntos acababan en el primer golpe, todos saques.
        # Impulso vertical para alcanzar un cenit alto (~4,57 m, acorde al toss
        # medido en el ROM $01:9159: sube muy por encima del alcance de raqueta
        # para que un swing temprano o alto falle por debajo).
        b.vy = math.sqrt(2.0 * court.G_JUEGO * 3.70)
        # LA GRAVEDAD DEL TOSS NO ES LA DEL GOLPE ANTERIOR
        # ================================================
        # ball.g1/g2 los fija golpear() con el par del ultimo golpe (16..48) y
        # nadie los devolvia a un valor conocido al sacar. Medido con la sonda
        # de partido (tools/sonda_partido.gd): tras un golpe con G1=16 el toss
        # subia a 4.51 m en vez de 2.85, por encima del techo de golpeo de 3.10
        # (player.h_max), y el servidor no podia contactarlo NUNCA: 29 puntos
        # seguidos de doble falta, 0 golpes. El ROM mide G_toss = 32 subpx/f^2
        # (test_paridad_toss_wram, Vz0 = 896), que es la gravedad del juego.
        b.g1 = court.G_JUEGO
        b.g2 = court.G_JUEGO
        b.alive = True
        b.bounces = 0
        b.crossed_net = False
        b.touched_net = False
        b.net_tap = 0
        jugador.en_saque = False
        jugador.sacando = True
        jugador.swing_t = 0.0
        jugador.swing_el = 0.0
        jugador.swing_conecto = False
        jugador.swing_en_toss = False
        self.estado = Estado.TOSS

    def recoger_toss(self):
        """Recoge la pelota lanzada al aire si el sacador no efectua swing."""
        srv = self.get(self.serve_index)
        srv.en_saque = True
        srv.sacando = False
        srv.saque_recoge_t = 0.20
        srv.swing_t = 0.0
        srv.swing_el = 0.0
        srv.swing_conecto = False
        srv.swing_en_toss = False
        srv.bucle_swing = 0.0
        srv.swing_buffer = 0.0
        srv.pica_t = 0.0
        srv.pica_dur = 0.0
        srv._serve_ready = 0
        srv._ai_saque_pico = True
        self.toss_cae_t = 0.0
        b = self.ball.ball
        b.x = srv.x
        b.z = srv.z - float(srv.lado) * 0.35
        b.y = 0.90
        b.vx = b.vy = b.vz = 0.0
        b.spin = 0.0
        b.bounces = 0
        b.alive = False
        b.in_play = False
        self.estado = Estado.ESPERA_SAQUE

    # ------------------------------------------------------------------
    def golpear(self, jugador: Player, boton: str, direccion: float,
                potencia_extra: float = 1.0):
        """Aplica un golpe. Devuelve el indice de la tabla (0..23)."""
        b = self.ball.ball
        alt_rel = b.y - 1.0
        cerca_red = abs(b.z) < 3.4
        tras_red = (b.z * jugador.lado) < 0
        es_forehand = ((b.x - jugador.x) * float(jugador.lado) * (1.0 if jugador.arm == 1 else -1.0)) >= 0.0

        idx = shots.elegir_indice(alt_rel, tras_red, es_forehand, boton,
                                  jugador.sacando, cerca_red or (abs(b.z) < 7.2 and alt_rel > 0.45))
        sh = shots.shot(idx)
        self.ultimo_golpe = sh
        self.golpes_totales += 1
        self.ultimo_jugador = jugador.idx

        j_idx = int(getattr(jugador.ch, 'idx', jugador.idx))
        base_pot = -1.0
        if 0 <= j_idx < shots.ROM_BLOQUES_JUGABLES:
            from . import characters as _chars
            base_ch = _chars._get_rom_char(j_idx)
            base_pot = float(base_ch.serve if jugador.sacando else base_ch.power)
        rom_sh = shots.rom_shot_para_personaje(
            idx, jugador.ch, b.y, abs(jugador.z),
            abs(b.x - jugador.x), boton, jugador.sacando, base_pot)

        # --- direccion
        #
        # IMPORTANTE: todos los que llaman pasan un angulo en MARCO DE MUNDO
        # (atan2(dx, dz) con la z del mundo). Antes gol pear lo interpretaba
        # como angulo RELATIVO AL JUGADOR y multiplicaba uz por un factor que
        # dependia de en que lado estaba la pelota, de modo que el mismo
        # "apuntar a la esquina" mandaba la pelota al campo contrario. Asi la
        # pelota se iba 12 m de lado (la pista tiene 8,23 m de ancho) y el
        # arbitro no llamaba nada porque nunca cruzaba la red.
        ang = direccion
        ux = math.sin(ang)
        uz = math.cos(ang)
        # la pelota nunca debe salir hacia el propio campo del jugador
        if uz * jugador.lado > 0.0:
            ang += math.pi
            ux = math.sin(ang)
            uz = math.cos(ang)
        if abs(uz) < 0.28:
            uz = 0.28 if uz >= 0 else -0.28
        n = math.hypot(ux, uz)
        ux, uz = ux / n, uz / n

        # --- velocidad de salida
        #
        # Aqui se perdia casi la mitad de la velocidad: ch.power va de 0.72 a
        # 0.98 y potencia_extra de 0.70 a 1.00, o sea un factor medio de 0.71
        # (medido: 0.56 con el recorte por velocidad de entrada). Ademas la
        # tabla de golpes estaba calibrada en valores que despues se
        # multiplicaban por eso, asi que un VOLLEY de 17 m/s salia a 9.6.
        #
        # La tabla se define con la velocidad REAL en pista (medida en el
        # original: mediana 25.8 m/s), asi que los modificadores de personaje
        # y de "sweet spot" se centran en 1.0.
        #
        # El rango de fuerza es estrecho a proposito. ch.power va de 0.72 a
        # 0.98, y mapearlo a +-12% de velocidad hace que los golpes mas
        # rapidos se salgan de pista: con +-12%, el H-VOLLEY caia entre -11.99
        # y -12.47 m y la linea de fondo esta en -11.885. Con +-6% entra
        # siempre. diag_tabla.py prueba los tres extremos.
        sp = float(rom_sh['speed']) * self.surface.speed_mul * potencia_extra
        if b.speed() > 38:
            sp *= 0.88          # absorber ligeramente pelotas muy rapidas

        # --- ELEVACION: velocidad vertical desde tabla ROM del personaje
        vz_salida = float(rom_sh['vz'])
        rom_tipo = str(rom_sh['tipo'])
        if boton == 'X' and rom_tipo not in ('smash', 'strobo'):
            vz_salida = max(vz_salida, 12.0)
        elif boton == 'B' and potencia_extra <= 0.92 and not jugador.sacando and rom_tipo not in ('smash', 'strobo'):
            sp *= 0.70
            vz_salida = max(vz_salida * 0.85, 4.5)
        la = math.atan2(vz_salida, max(4.0, sp))
        sp = math.hypot(sp, vz_salida)

# --- levantar el golpe si el jugador esta cerca de la red.
        #
        # La elevacion de la tabla esta calibrada para un contacto a 8.5 m de
        # la red (ver shots.ORIGEN). Con el mismo angulo, un golpe a 2 m de
        # la cinta se va contra ella: a 25 m/s y 4.7 grados la pelota llega a
        # la red 5 cm despues de salir y roza los 0.59 m de alto contra los
        # 0.914 de la red. Medido: el receptor sacaba a 25 m/s desde z=-2.17 y
        # la pelota perdiia el 87% de la velocidad contra la red.
        #
        # --- el golpe tiene que PODER entrar en pista Y pasar la red.
        #
        # El alcance de un proyectil es v^2*sin(2t)/g, asi que la velocidad
        # maxima depende de cuanto espacio queda por delante: un golpe de
        # 23 m/s desde 3.1 m de la red sale a 24 m y se va por el fondo (la
        # pista acaba a 11.885); a 13 m/s entra. Sin este limite el
        # receptor devolvia el saque siempre fuera y el 100% de los puntos
        # acababa en 2 golpes a favor del servidor.
        #
        # Las dos restricciones estan ACOPLADAS: levantar el golpe para pasar
        # la red multiplica el alcance (a 19 m/s y 17 grados el alcance son
        # 23 m, no 8). Por eso se itera en vez de aplicar una y luego la
        # otra, que es lo que se hacia y no funcionaba.
        #
        # El angulo de paso por la red se calcula sobre la VELOCIDAD VERTICAL
        # de salida, no sobre un angulo: la velocidad vertical final es
        # sp*sin(la) + b.vy*0.18, y con la pelota cayendo a 5.8 m/s tras el
        # rebote ese termino se come 1.05 m/s. Calcularlo como un angulo
        # daba 18.9 grados, quedaban 13.7 efectivos, y la pelota pasaba a
        # 0.837 m cuando la red ahi esta a 0.917: rozaba siempre.
        # OJO: la elevacion para pasar la red y el limite de velocidad son dos
        # reglas DISTINTAS y no se pueden anular juntas con el mismo
        # "si estas detras de la linea de fondo no hago nada".
        #
        # Antes, cuando d_red >= BASELINE_HALF seponia d_red = 99 y eso
        # apagaba las dos. Medido: el jugador del lado lejano acababa
        # golpeando desde z=-12.2 (detras de SU linea de fondo), ahi no se
        # levantaba nada y su golpe se iba contra la red TODAS las veces:
        # ganaba el equipo 0 el 95-98% de los puntos. El jugador de cerca
        # golpeaba desde z=+10, donde si se aplicaba, y nunca fallaba.
        #
        #   elevacion: siempre que haga falta, este donde este el jugador.
        #              Un golpe desde detras de la linea necesita MAS
        #              elevacion, no menos.
        #   velocidad: SIEMPRE, tambien detras de la linea de fondo.  Antes
        #              solo si dentro (|z| < BASELINE_HALF): los golpes
        #              con la pelota en |z| >= 11,885 quedaban sin tope y
        #              el primer bote se iba hasta 12,6 m mas alla (63 de
        #              285 salian por FONDO, medido con tools/sonda_golpes.gd).
        # --- RAMPA DE VELOCIDAD DE RALLY (del prototipo)
        #
        # El prototipo sube la velocidad en cada golpe: de 11 a 15 px/frame con
        # +0.5 por golpe, o sea +4.5% por golpe con tope. Eso es lo que hace
        # que un rally largo se estire en vez de quedarse en un intercambio
        # plano de golpes identicos. Aqui +3.5% por golpe con tope en 1.30.
        #
        # VA ANTES DEL TOPE DE ALCANCE, NO DESPUES. Aplicada despues, el tope
        # calculaba el alcance con la velocidad sin rampar y la rampa sumaba
        # hasta +30% a un golpe que ya estaba en el limite: a 1.3 el alcance
        # crece un 69% y la pelota se iba 8.9 m de fondo. Medido: los OUT (D)
        # salian con velocidad mediana 33.4 m/s, justo el tope de rampa
        # (25.7 * 1.30) sobre el tope de alcance. El tope existe para que el
        # golpe PUEDA ENTRAR: con la rampa por delante vuelve a hacer su
        # trabajo, y la velocidad sigue subiendo en los golpes que tienen
        # sitio de sobra.
        self.rally = min(1.30, self.rally * 1.035)
        sp *= self.rally

        # --- MODULACION DE POTENCIA POR DIRECCION ($1422, $B3C1..$B421)
        #
        # El ROM escala la velocidad de PROFUNDIDAD ($1422) segun la cruceta
        # en el contacto: 0,75 al avanzar hacia la red, 1,125 al retroceder
        # y 1,25 al retroceder con $10B8 en [$10,$28) (idx 8..19).  NO toca
        # la lateral ($141E) ni la vertical ($1426).  Aqui se calcula el
        # factor y se aplica al final, solo a la componente z: el tope de
        # alcance sigue calculando el golpe neutral (la IA no entra) y la
        # modulacion no queda neutralizada por el tope.  Solo camino humano.
        # Espejo de match.gd.
        f_dir = 1.0
        if jugador.humano and not jugador.sacando and not jugador.en_saque:
            prod = float(getattr(jugador, 'entrada_mz', 0.0)) * float(jugador.lado)
            f_dir = shots.factor_potencia(idx, prod < -0.25, prod > 0.25)

        g1 = float(rom_sh['g1']) * (court.G_JUEGO / 32.0)
        g2 = float(rom_sh['g2']) * (court.G_JUEGO / 32.0)

        # GOLPE CON OBJETIVO DEL MANDO (la persona, ver intentar_golpe):
        # se lee aqui arriba porque el arrastre de impacto y la guarda de
        # red lo usan ANTES de que el bucle lea el tope.  La IA va con
        # _alcance_obj = None (lo borra _apuntar) y no entra en ninguna
        # de las dos ramas nuevas: su comportamiento es el de siempre,
        # calibrado contra los aterrizajes del ROM.  Espejo de match.gd.
        prof = None if (jugador.sacando or jugador.en_saque) \
            else getattr(jugador, '_prof_obj', None)
        alc_obj = None if prof is None \
            else getattr(jugador, '_alcance_obj', None)
        con_obj = alc_obj is not None and alc_obj > 0.35
        impacto_hecho = False
        if con_obj:
            # EL ARRASTRE DE IMPACTO ANTES DE MIRAR NADA.  golpear()
            # arrastra la pelota un 65% hacia la raqueta (al final del
            # metodo), y d_red, la guarda de red y el tope se calculaban
            # contra la posicion VIEJA: con el jugador detras de la
            # pelota todo salia 0,8-1,0 m mas corto de lo que el vuelo
            # real recorre (medido con diag_mira_red.py: la devolucion
            # aterriza corta y hasta se va contra la red).  Aqui se
            # arrastra PRIMERO y todo lo demas mide la posicion de la
            # que la pelota saldra.  Espejo de match.gd.
            r_imp = jugador.pos_raqueta(b.x, b.z)
            b.x = r_imp[0] * 0.65 + b.x * 0.35
            b.z = r_imp[2] * 0.65 + b.z * 0.35
            impacto_hecho = True

        d_red = abs(b.z)
        vy_in = b.vy
        dentro = d_red < court.BASELINE_HALF
        g_ef = g1
        vy_fin = 0.0

        for _vuelta in range(3):
            if sp > 1.0:
                vh = max(4.0, sp * math.cos(la))
                d_t = max(0.35, min(d_red, 20.0))
                t_red = d_t / vh
                x_red = b.x + ux * d_t * (1.0 if uz >= 0 else -1.0)
                # SIN MAGNUS EN LA PELOTA: medido en el ROM, K=0 (el
                # topspin de la ROM es la conmutacion G1/G2, no una fuerza
                # aerodinamica).  Con 0.0022*spin*vh la prediccion de vuelo
                # se quedaba 6-8% corta (t_vuelo real > t_pred en todos los
                # golpes, medido con tools/sonda_golpes.gd) y el tope de
                # alcance no cortaba lo suficiente.  Espejo de match.gd.
                g_ef = g1
                vy_nec = vy_necesaria_red(
                    court.net_top_at(x_red) + 0.38, b.y, t_red, g1, g2,
                    con_obj or jugador.sacando)
                vy_fin = vy_nec - vy_in * 0.18
                if vy_fin > 0:
                    if vy_fin > sp * 0.77:
                        sp = vy_fin / 0.75
                    la = max(la, math.asin(min(0.77, vy_fin / sp)))
            # EL TOPE DE PROFUNDIDAD VA SIEMPRE, TAMBIEN DETRAS DE LA
            # LINEA DE FONDO: antes solo se aplicaba si dentro (|z| <
            # BASELINE_HALF) y los golpes con la pelota en |z| >= 11,885
            # quedaban sin tope (63 de 285 salian por FONDO, medido con
            # tools/sonda_golpes.gd).  Espejo de match.gd.
            #
            # AHORA el objetivo es la profundidad que pidio _apuntar()
            # (PROF_ROM = 7 m pasada la red, medida en el ROM: mediana
            # 7,06 m) y NO la linea de fondo.  Medido antes del cambio:
            # el tope viejo clavaba el bote en 0,7 m de la linea
            # (v = 0,94, p75..p95 = 0,93-0,94) con 14% por el costado,
            # mientras el ROM aterriza a v p50 = 0,59 con 0% (HALLAZGOS
            # 35.3).  Como prof <= BASELINE_HALF - 0,7, el espacio nuevo
            # es SIEMPRE menor o igual que el viejo: no puede aparecer
            # ningun FONDO nuevo, y el caso de pelota ya cruzada (que el
            # viejo media mal, con espacio de mas) ahora sale corto.
            # (La rama alc_obj de abajo fija el espacio en la distancia
            # hasta el OBJETIVO, que puede ser un poco mayor que d_red+prof
            # por lo diagonal, pero el bote acaba EN ese objetivo y su
            # profundidad esta clampada a PROF_MAX_ROM = 11,185 < 11,885,
            # asi que tampoco inventa FONDO: lo comprueba
            # landings_nosotros.py.)
            # El SAQUE no cambia: su objetivo es el cuadro de servicio
            # (6,40 m) y no pasa por _apuntar(), asi que _prof_obj no
            # le corresponde.  Espejo de match.gd.
            # (prof/alc_obj/con_obj se leen arriba, antes del bucle:
            # el bucle no los modifica y la guarda de red los necesita
            # antes).  Espejo de match.gd.
            if prof is None:
                espacio = court.BASELINE_HALF + max(0.35, d_red) - 0.7
            elif con_obj:
                # EL TOPE ES LA DISTANCIA REAL HASTA EL OBJETIVO.  alcance
                # (mas abajo) es el vuelo HORIZONTAL completo, o sea la
                # diagonal: con solo d_red + prof (la profundidad) un
                # objetivo al costado se recortaba contra una distancia
                # menor que la que hay que volar y aterrizaba corto en las
                # dos coordenadas (medido con diag_mira.py: err.z -0,61 m
                # en la esquina derecha, -1,00 en la izquierda).  Ver
                # player.py::apuntar_a.  Espejo de match.gd.
                espacio = alc_obj
            else:
                espacio = max(0.35, d_red) + prof
            v_h = sp * math.cos(la)
            v_y = sp * math.sin(la) + vy_in * 0.18
            # ALCANCE REAL CON LAS DOS GRAVEDADES DE LA ROM: la pelota
            # sube con G1 y baja con G2, o sea v_h*v_y*(1/G1 +
            # 1/sqrt(G1*G2)), no v_h*2*v_y/G1.  Con G2 < G1 el tope
            # anterior se quedaba corto en (1+sqrt(G1/G2))/2 - 1 (27%
            # con 48/20) y el primer bote caia fuera de fondo.  Espejo
            # de match.gd (golpear).
            vy_pos = max(0.0, v_y)
            t1 = vy_pos / max(0.001, g_ef)
            h_ap = max(0.0, b.y) + vy_pos * vy_pos / (2 * max(0.001, g_ef))
            t2 = math.sqrt(2 * h_ap / max(0.001, g2))
            alcance = v_h * (t1 + t2)
            if alcance > espacio > 0.5:
                nuevo_sp = sp * math.sqrt(espacio / max(0.1, alcance))
                # EL GUARD TIENE QUE MIRAR EL PASO POR LA RED DE LA
                # VELOCIDAD YA RECORTADA.  vy_fin se calcula con el vh
                # SIN recortar (t_red = d_t / vh), y ademas ya resta
                # 0,18*vy_in, asi que comparar contra el recorte nuevo
                # hacia fallar siempre que el golpe viniera cayendo fuerte
                # con poca elevacion, que es exactamente la volea dura.
                # Medido: los 9 FONDO que quedaban (0,27% de 3384) eran
                # H-VOLEY a 4,4-5,8 m de la red con alcance natural de
                # 31-36 m y un tope que no podia recortarlos
                # (smash-tennis-py/diag_fondo.py).  Con el vh ya
                # recortado el guard es autoconsistente: la altura de paso
                # que exige es la que la trayectoria recortada realmente
                # tiene, y sigue sin dejar pasar nada que choque contra la
                # cinta.  Espejo de match.gd.
                if nuevo_sp > 1.0:
                    d_t_n = max(0.35, min(d_red, 20.0))
                    x_red_n = b.x + ux * d_t_n * (1.0 if uz >= 0 else -1.0)
                    vh_n = max(4.0, nuevo_sp * math.cos(la))
                    t_n = d_t_n / vh_n
                    vy_nec_n = vy_necesaria_red(
                        court.net_top_at(x_red_n) + 0.38, b.y, t_n, g1,
                        g2, con_obj or jugador.sacando)
                    lanz_n = nuevo_sp * math.sin(la) + vy_in * 0.18
                    sp = nuevo_sp
                    if vy_nec_n > 0.0 and lanz_n < vy_nec_n:
                        # EL RECORTE NO PASABA LA RED: en vez de desecharlo
                        # (y dejar el tiro rapido, que se iba 36 m de fondo:
                        # 2 de 3321 con diag_fondo.py), se sube la
                        # elevacion con la velocidad ya recortada, igual que
                        # el bloque de arriba.  La siguiente vuelta del
                        # bucle recalcula el alcance con ese la mas alto y
                        # vuelve a recortar si hace falta.  Espejo de
                        # match.gd.
                        la = max(la, math.asin(min(0.77, vy_nec_n / sp)))

        # Impacto preciso con la raqueta: alinear la pelota con el punto de contacto
        # (si con_obj ya se arrastro arriba, antes de medir d_red)
        if not impacto_hecho:
            r_impacto = jugador.pos_raqueta(b.x, b.z)
            b.x = r_impacto[0] * 0.65 + b.x * 0.35
            b.z = r_impacto[2] * 0.65 + b.z * 0.35

        b.vx = ux * sp * math.cos(la)
        # $1422: la profundidad se modula por la direccion; $141E (lateral)
        # y $1426 (vertical) quedan como estaban.  f_dir = 1.0 para la IA y
        # para el saque.  Espejo de match.gd.
        b.vz = uz * sp * math.cos(la) * f_dir
        b.vy = sp * math.sin(la) + b.vy * 0.18
        b.spin = float(rom_sh['spin'])
        b.g1 = g1
        b.g2 = g2
        b.flag_saque_picado = (idx in (20, 21, 22, 23))
        b.alive = True
        b.bounces = 0
        b.crossed_net = False
        b.touched_net = False
        b.net_tap = 0
        b.in_play = True
        self.ref.ultimo_side = 0
        era_saque = jugador.sacando
        jugador.sacando = False
        jugador.puede_golpear = False
        self.estado = Estado.SAQUE if era_saque else Estado.RALLY
        return idx

    # ------------------------------------------------------------------
    def _revisar_rebotes(self):
        # los eventos se copian y se vacian ANTES de procesarlos: si se
        # saliera con un return sin vaciar, el frame siguiente volveria a
        # procesar los mismos y el punto se contaria dos veces
        ev = self.ball.events
        self.ball.events = []
        b = self.ball.ball
        wall_calls = {
            'wall_left': referee.Call.WALL_LEFT,
            'wall_right': referee.Call.WALL_RIGHT,
            'wall_up': referee.Call.WALL_UP,
            'wall_down': referee.Call.WALL_DOWN,
        }
        for e in ev:
            if e in wall_calls:
                self.terreno_sfx_tipo = 'wall'
                self.terreno_sfx_seq += 1
                if self.estado in (Estado.TOSS, Estado.SAQUE):
                    self.falta_saque()
                    return
                if self.estado == Estado.RALLY:
                    wc = wall_calls[e]
                    if b.bounces >= 1:
                        if b.crossed_net:
                            self._gana(self.ultimo_jugador, wc)
                        else:
                            self._falla(self.ultimo_jugador, wc)
                    else:
                        self._falla(self.ultimo_jugador, wc)
                    return
                continue
            if e in ('pond_splash', 'sea_splash'):
                self.terreno_sfx_tipo = 'water'
                self.terreno_sfx_seq += 1
                if self.estado in (Estado.TOSS, Estado.SAQUE):
                    self.falta_saque()
                    return
                if self.estado == Estado.RALLY:
                    if b.bounces >= 2:
                        if b.crossed_net:
                            self._gana(self.ultimo_jugador)
                        else:
                            self._falla(self.ultimo_jugador)
                    else:
                        self._falla(self.ultimo_jugador, referee.Call.SPLASH)
                    return
                continue
            if e == 'cliff_fall':
                self.terreno_sfx_tipo = 'cliff'
                self.terreno_sfx_seq += 1
                if self.estado in (Estado.TOSS, Estado.SAQUE):
                    self.falta_saque()
                    return
                if self.estado == Estado.RALLY:
                    if b.bounces >= 2:
                        if b.crossed_net:
                            self._gana(self.ultimo_jugador)
                        else:
                            self._falla(self.ultimo_jugador)
                    else:
                        self._falla(self.ultimo_jugador, referee.Call.OUT_VANISH)
                    return
                continue
            if e == 'rock_ledge':
                self.terreno_sfx_tipo = 'rock'
                self.terreno_sfx_seq += 1
                continue
            if e.startswith('bounce') or e == 'dead':
                self._al_rebotar()
                return
            # El golpe fuerte contra la red es una FALTA y el punto acaba,
            # CON anuncio "NET".  El comentario viejo ("el ROM no tiene
            # ninguna de sus 27 llamadas para net") estaba refutado por el
            # propio demo: el ROM SI anuncia NET en la banda media de texto
            # (filas 14-16 del mapa 0xD000, que no es la tabla del
            # announcer).  Medido con Mesen:
            #   * NET ocupa 18 celdas del mapa en f4848..f4944 (cosecha
            #     FL13 cada 16 frames), sin celdas en f4832 ni f4960; el
            #     framebuffer FL15 de f4840 ya muestra NET y el de f4960
            #     ya no -> 120 frames = 2,0 s.
            #   * el punto acaba en f4896 (WRAM $0130/$0132 = "0 / 15"):
            #     la llamada nace 56 frames antes y le sobrevive.
            # net_hard y net_cord son el mismo toque de red visto con la
            # pelota baja o en la cinta; los dos anuncian NET.
            #
            # Antes no se miraba nada de esto y el partido se colgaba: la
            # pelota rebotaba contra la red, volvia al campo del que golpeo, y
            # ese mismo jugador la volvia a golpear una y otra vez. Medido:
            # 512 y 1379 golpes acumulados en dos puntos, marcador 0-200. Es la
            # razon de que los golpes por punto se hubieran hundido a 1.
            if e == 'net_hard':
                if self.estado == Estado.RALLY:
                    self.ref.announce(referee.Call.NET)
                self._falla(self.ultimo_jugador)
                return
            if e == 'net_cord' and self.estado == Estado.RALLY:
                # roce de cinta con el rally vivo: solo el anuncio (la
                # pelota sigue jugable y el anuncio se va solo a los
                # 2,0 s medidos)
                self.ref.announce(referee.Call.NET)

    def _al_rebotar(self):
        b = self.ball.ball
        if self.estado == Estado.TOSS:
            if self.toss_cae_t <= 0.0:
                self.faults += 1
                self.ref.announce(referee.Call.FAULT)
                self.toss_cae_t = 1.35 if self.faults < 2 else 0.70
                srv = self.jugadores[self.serve_index]
                srv.vx = 0.0
                srv.vz = 0.0
                srv.swing_t = 0.0
                srv.saque_fallo_dur = 1.35 if self.faults < 2 else 2.50
                srv.saque_fallo_t = srv.saque_fallo_dur
            return
        if self.estado == Estado.SAQUE:
            if b.bounces == 1:
                srv = self.jugadores[self.serve_index]
                c_saque = self.ref.arbitrar_saque(b.x, b.z, srv.lado, srv._saque_lado_x)
                if c_saque is not None:
                    self.falta_saque()
                    return
                else:
                    self.estado = Estado.RALLY
                    return
            elif b.bounces >= 2:
                if b.crossed_net:
                    self._gana(self.ultimo_jugador)
                else:
                    self._falla(self.ultimo_jugador)
            return

        # SOLO EL PRIMER REBOTE DE CADA GOLPE SE JUEGA LA LINEA (y el resto
        # de llamadas del arbitro). El segundo rebote no decide nada: si el
        # primero era bueno, la pelota seguia viva y el punto es del que
        # golpeo (el rival no llego), sea donde sea ese segundo rebote.
        #
        # Antes se pasaba TAMBIEN el segundo a arbitrar(). Medido con
        # diag_ia.py sobre 6 partidos (447 puntos): el 93% de los puntos
        # (416/447) acababa con un falso OUT en el segundo rebote -el
        # PRIMER rebote dentro en el 100% de los 357 MIZU y el 97% de los
        # 61 OUT(D), 2 rebotes por vuelo en 357/357-, porque la pelota
        # aterriza dentro (z mediana +3,7 m), patina mas alla del fondo
        # (el prototipo no frena la velocidad horizontal al rebote) y el
        # arbitro llamaba OUT CONTRA el que habia acertado. Consecuencias:
        # media de 2,01 golpes por punto, 80% de puntos regalados y la IA
        # parecia debil cuando en realidad sus buenos golpes se le
        # contaban como faltas suyas. Era el corazon de "la IA no quiere
        # pegarle": ni hacian falta rallies, el punto ya se habia perdido
        # con un OUT inventado.
        if b.bounces >= 2:
            if b.crossed_net:
                # llego al campo contrario y nadie la devolvio: gana el
                # que golpeo
                self._gana(self.ultimo_jugador)
            else:
                # no llego a cruzar la red: fallo del que golpeo
                self._falla(self.ultimo_jugador)
            return
        if not b.crossed_net:
            # ROM $01:95E0 (tipo 4, PC $95E3): el PRIMER contacto en el
            # propio campo cierra el punto; no se espera al segundo bote.
            # Medido en la traza de 32k: f=7263, bloqueo desde el fondo que
            # cae en el campo del que golpeo sin cruzar la red.  Antes se
            # devolvia None en arbitrar() y el punto se retrasaba un bote.
            self._falla(self.ultimo_jugador)
            return
        c = self.ref.arbitrar(b.x, b.z, self.dobles, b.speed(),
                             b.crossed_net)
        if c is not None:
            # el arbitro ve una falta del que golpeo: el punto es del rival
            self._falla(self.ultimo_jugador, c)

    def _revisar_fuera(self):
        b = self.ball.ball
        if self.estado != Estado.RALLY:
            return
        if b.y > 8.0 or abs(b.x) > court.COURT_W_DBL + 8:
            self._falla(self.ultimo_jugador, referee.Call.OUT_VANISH)

    # ------------------------------------------------------------------
    def _finalizar_falta_toss(self):
        if self.faults >= 2:
            self._falla(self.serve_index, referee.Call.FAULT)
        else:
            self.preparar_saque()

    def falta_saque(self):
        self.faults += 1
        self.ref.announce(referee.Call.FAULT)
        if self.faults >= 2:
            # la falta es del servidor: el punto es del rival. Antes se
            # pasaba "1 - equipo" a _punto(), que esperaba un indice de
            # jugador, y el punto acababa yendole al propio servidor.
            srv = self.jugadores[self.serve_index]
            srv.vx = 0.0
            srv.vz = 0.0
            srv.swing_t = 0.0
            srv.saque_fallo_dur = 2.50
            srv.saque_fallo_t = 2.50
            self._falla(self.serve_index, referee.Call.FAULT)
        else:
            self.preparar_saque()

    @staticmethod
    def _seg_en_caja(x0: float, z0: float, x1: float, z1: float,
                     cx: float, cz: float, rx: float, rz: float) -> float:
        tmin = 0.0
        tmax = 1.0
        for p0, dp, bmin, bmax in ((x0, x1 - x0, cx - rx, cx + rx),
                                   (z0, z1 - z0, cz - rz, cz + rz)):
            if abs(dp) < 1e-6:
                if p0 < bmin or p0 > bmax:
                    return -1.0
            else:
                t1 = (bmin - p0) / dp
                t2 = (bmax - p0) / dp
                if t1 > t2:
                    t1, t2 = t2, t1
                tmin = max(tmin, t1)
                tmax = min(tmax, t2)
                if tmin > tmax:
                    return -1.0
        return tmin

    # ------------------------------------------------------------------
    def _revisar_colision_cuerpo(self, prev_bx: float, prev_by: float, prev_bz: float):
        """ROM $01:B7F6..$B958: colision cuerpo-pelota en rally/saque."""
        from . import player as player_mod
        if self.estado not in (Estado.SAQUE, Estado.RALLY):
            return
        b = self.ball.ball
        if not b.in_play or getattr(b, 'terrain_mode', 0) != 0:
            return
        for p in self.jugadores:
            if p.idx == self.ultimo_jugador:
                continue
            if p.caido > 0.0 or p.dive_t > 0.0 or p.golpe_t > 0.0:
                continue
            if p.swing_t > 0.0 and not p.swing_conecto and p.swing_el < p.swing_windup + p.swing_ventana:
                continue
            t_hit = self._seg_en_caja(
                prev_bx, prev_bz, b.x, b.z,
                p.x, p.z, player_mod.RADIO_CUERPO * 0.75, player_mod.RADIO_CUERPO * 0.70)
            if t_hit < 0.0:
                continue
            by_hit = prev_by + (b.y - prev_by) * t_hit
            if by_hit < player_mod.GOLPE_ALTURA_MIN or by_hit > player_mod.GOLPE_ALTURA_MAX:
                continue
            bvx = b.vx
            bvz = b.vz
            vel_ent = b.speed()
            sh = self.ultimo_golpe
            fam = sh.get('family', '') if isinstance(sh, dict) else getattr(sh, 'family', '')
            es_smash = (fam == 'SMASH')
            mismo_eq = (self.ultimo_jugador is not None
                        and (p.idx % 2) == (self.ultimo_jugador % 2))
            tipo = 'cuerpo'
            if mismo_eq:
                if es_smash:
                    tipo = 'caida'
                elif bvz < 0.0:
                    tipo = 'socio_a'
                else:
                    tipo = 'socio_b'
            elif es_smash or vel_ent >= player_mod.GOLPE_UMBRAL_CAIDA:
                tipo = 'caida'
            b.x = prev_bx + (b.x - prev_bx) * t_hit
            b.y = by_hit
            b.z = prev_bz + (b.z - prev_bz) * t_hit
            b.vx = bvx * 0.125
            b.vz = -bvz * 0.125
            b.vy = 0.0
            b.spin = 0.0
            p.recibir_golpe_cuerpo(tipo, bvx, bvz)
            self._falla(p.idx)
            return

    def _gana(self, ganador_idx: int | None,
              call: referee.Call | None = None):
        """El punto es PARA jugador_idx."""
        if self.estado == Estado.PUNTO or self.estado == Estado.FIN_PARTIDO:
            return
        eq = self._equipo_de(ganador_idx) if ganador_idx is not None else 0
        self.equipos[eq].puntos_set += 1
        self.punto_ganador = ganador_idx
        if call is not None:
            self.ref.announce(call)
        self.estado = Estado.PUNTO
        self.punto_t = self.t
        self.log.append(f'{call.value if call else "punto"} -> equipo {eq}')

    def _falla(self, perdedor_idx: int | None,
               call: referee.Call | None = None):
        """El punto es para el RIVAL de perdedor_idx."""
        if perdedor_idx is None:
            self._gana(None, call)
            return
        self._gana(perdedor_idx + 1 if perdedor_idx % 2 == 0 else perdedor_idx - 1,
                   call)

    @staticmethod
    def _equipo_de(jugador_idx: int | None) -> int:
        return 0 if jugador_idx is None else jugador_idx % 2

    # ------------------------------------------------------------------
    def _siguiente_tras_punto(self):
        # El saque NO cambia en cada punto: en tenis alterna entre los dos
        # equipos al ganar un JUEGO.
        #
        # Antes estaba "self.serve_index += 2 ... %= len(self.jugadores)".
        # En individual len(jugadores) == 2, asi que (i + 2) % 2 == i: el
        # indice NUNCA cambiaba y el mismo jugador sacaba el partido entero.
        # Medido: con el mismo personaje en los dos lados ganaba el que
        # saca el 96% de los puntos, y parte de eso no era ventaja del
        # saque sino que un equipo se pasaba el partido sirviendo.
        # Ademas el splice estaba dentro de un for sobre equipos, asi que
        # con los dos equipos en 4 puntos el splice se ejecutaba dos veces.
        #
        # REGLAS DE PUNTOS (ronda 3): antes bastaban 4 puntos
        # ("if e.puntos_set >= 4") sin deuce ni diferencia: 40-40 y el
        # siguiente punto daba el juego, y lo peor: NO existia el set, asi
        # que los juegos subian sin parar y el marcador de la atraccion
        # llegaba a 250 games.  Ahora, reglas de tenis estandar (el original
        # exacto sigue sin medir, se documento como pendiente):
        #   * JUEGO: el primero con >=4 puntos y diferencia >=2 (deuce/AD).
        #   * SET  : el primero con 6 juegos y diferencia >=2; el 6-6 juega
        #     TIEBREAK: el primero con 7 y diferencia de 2, y el saque
        #     alterna cada dos puntos tras el primero.
        #   * PARTIDO: sets_a_ganar sets (el manual: 3-set => 2, 5-set => 3).
        # El saque NO se resetea al empezar set (el comportamiento del
        # original en el cambio de set no esta medido): asi la secuencia
        # fisica queda identica a la de antes en los partidos sin deuce.
        a, b = self.equipos[0].puntos_set, self.equipos[1].puntos_set
        if self.tiebreak:
            if (a >= 7 and a - b >= 2) or (b >= 7 and b - a >= 2):
                self.juegos_jugados += 1
                if self.juegos_jugados % 2 == 0:
                    self._cambiar_lados()
                self._gana_set(0 if a > b else 1)
            elif (a + b) % 2 == 1:
                self._alternar_saque()
        elif (a >= 4 and a - b >= 2) or (b >= 4 and b - a >= 2):
            eq = 0 if a > b else 1
            self.equipos[eq].juegos += 1
            self.equipos[0].puntos_set = 0
            self.equipos[1].puntos_set = 0
            self._alternar_saque()
            self.juegos_jugados += 1
            if self.juegos_jugados % 2 == 0:
                self._cambiar_lados()
            ja, jb = self.equipos[0].juegos, self.equipos[1].juegos
            if (ja >= 6 and ja - jb >= 2) or (jb >= 6 and jb - ja >= 2):
                self._gana_set(0 if ja > jb else 1)
            elif ja == 6 and jb == 6:
                self.tiebreak = True
        if self.estado != Estado.FIN_PARTIDO:
            self.faults = 0
            self.preparar_saque()
            self.estado = Estado.ESPERA_SAQUE

    def _cambiar_lados(self):
        """Cambio de lado de los jugadores cada 2 juegos completados."""
        self.turnos_cambio += 1
        for p in self.jugadores:
            p.lado = -p.lado
            p.vx = 0.0
            p.vz = 0.0
            p.z = 3.6 * float(p.lado)
            p._obj_t = -99.0

    def _gana_set(self, eq: int):
        """El set es para el equipo eq: suma, limpia los juegos y, si era el
        ultimo set del partido, lo cierra."""
        self.equipos[eq].sets_ganados += 1
        self.equipos[0].juegos = 0
        self.equipos[1].juegos = 0
        self.tiebreak = False
        if self.equipos[eq].sets_ganados >= self.sets_a_ganar:
            self.estado = Estado.FIN_PARTIDO
            self.ganador = eq
            self.log.append(f'fin del partido: gana el equipo {eq}')
        else:
            self.log.append(f'set para el equipo {eq}')
            # el anuncio del set decisivo: el ROM lo enseña ~3 s antes del
            # primer punto del set final (cosecha: llam_01830 del demo)
            if (self.equipos[0].sets_ganados == self.sets_a_ganar - 1
                    and self.equipos[1].sets_ganados == self.sets_a_ganar - 1):
                self.ref.announce(referee.Call.FINAL_SET)

    # ------------------------------------------------------------------
    def _alternar_saque(self):
        """Siguiente servidor: el del equipo contrario.

        En individual (2 jugadores) pasa de 0 a 1 y al reves. En dobles son
        4 jugadores y los dos del mismo equipo sirven, asi que el paso es 2.
        """
        n = len(self.jugadores)
        paso = 2 if self.dobles else 1
        self.serve_index = (self.serve_index + paso) % n

    # ------------------------------------------------------------------
    def marcador(self) -> str:
        a, b = self.equipos[0].puntos_set, self.equipos[1].puntos_set
        if self.tiebreak:
            return f'{a}  -  {b}'
        if a >= 3 and b >= 3:
            # vocabulario medido del ROM (paridad con match.gd): DEUCE
            # sustituye al marcador entero; la ventaja es "Adv"
            if a == b:
                return 'DEUCE'
            return 'Adv  -  40' if a > b else '40  -  Adv'

        def p(v):
            return ('0', '15', '30', '40', 'AD')[v] if v < 5 else str(v)
        return f'{p(a)}  -  {p(b)}'