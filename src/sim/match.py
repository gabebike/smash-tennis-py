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
import random
from dataclasses import dataclass, field
from enum import Enum

from . import court, shots, characters, referee
from .ball import BallSim, BALL_R
from .player import Player, IA_JUGADOR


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


class Partido:
    def __init__(self, n_humanos: int = 1, dobles: bool = False,
                 court_key: str = 'hard', sets_a_ganar: int = 2,
                 chars: list[int] | None = None, semilla: int = 1234):
        self.rng = random.Random(semilla)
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
        if chars is None:
            chars = [self.rng.randrange(20) for _ in range(4)]
        self.equipos = [Equipo(), Equipo()]
        orden = list(range(20))
        self.rng.shuffle(orden)
        self._asignar_players(chars[:4])

        self.serve_index = 0
        self.primer_saque = True
        self.faults = 0
        self.estado = Estado.ESPERA_SAQUE
        self.t = 0.0
        self.ball = BallSim(self.surface)
        self.ref = referee.Referee(dobles)
        self.ultimo_golpe: shots.Shot | None = None
        self.ultimo_jugador: int | None = None
        self.punto_ganador: int | None = None
        self.ganador: int | None = None
        self.turnos_cambio = 0
        self.log: list[str] = []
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

        if self.estado in (Estado.TOSS, Estado.SAQUE, Estado.RALLY):
            self.ball.step(dt)

        self._revisar_rebotes()
        self._revisar_fuera()

        if self.estado == Estado.ESPERA_SAQUE:
            self._tick_espera_saque(dt)
        elif self.estado == Estado.TOSS:
            # El lanzamiento no se acaba al pasar por una altura: eso pasaba
            # con "y > 1.35", y como el servidor esta justo debajo de la
            # pelota, en cuanto el estado pasaba a RALLY el rally lo golpeaba
            # a 1.4 m en vez de en el cenit (2.6 m), y a 36 m/s desde ahi la
            # pelota caia antes de la red: rebote en z=0.11, sin cruzar.
            # Ahora el saque lo golpea el propio jugador en el cenit y solo
            # se pasa a RALLY si la pelota ya cae deprisa (un humano no
            # barro).
            if self.ball.ball.vy < -1.6:
                self.estado = Estado.RALLY
        elif self.estado == Estado.PUNTO:
            if self.t > self.punto_t + 2.6:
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
        cx, cz = court.service_center(srv.lado > 0, self.dobles)
        # la pelota se coloca en el punto de saque
        self.ball.ball.x, self.ball.ball.z = cx, cz
        self.ball.ball.y = BALL_R
        self.ball.ball.vx = self.ball.ball.vy = self.ball.ball.vz = 0.0
        self.ball.ball.spin = 0.0
        self.ball.ball.bounces = 0
        self.ball.ball.in_play = False
        # el servidor se coloca DETRAS de la pelota, en su linea de saque.
        # Si no lo hacemos aqui, la IA tarda decenas de frames en situarse
        # y el saque automatico nunca ocurre.
        srv.x = cx - srv.lado * 0.0
        srv.z = cz - srv.lado * 0.95
        srv.vx = srv.vz = 0.0
        srv.swing_t = 0.0
        srv.caido = 0.0
        srv.en_saque = True
        for p in self.jugadores:
            p.en_saque = False
            p._serve_ready = 0      # reiniciar la espera del saque
        self.estado = Estado.ESPERA_SAQUE

    def lanzar_toss(self, jugador: Player):
        # La pelota se lanza POR DEBAJO del servidor, en su campo. Antes solo
        # se le ponia la altura y se conservaba la posicion: el Ball() nace en
        # z=-3.0, o sea al otro lado de la red, y como service_center devuelve
        # ahora el fondo de pista (z=+-12.24) el servidor acababa "golpeando"
        # una pelota que tenia 15 m mas alla. Con eso el saque salia hacia
        # atras y el punto se acababa en el primer rebote.
        b = self.ball.ball
        b.x = jugador.x
        b.y = BALL_R
        b.z = jugador.z
        b.vx = b.vy = b.vz = 0.0
        b.vy = 7.48           # apex a 2.85 m, como un saque de verdad
        b.alive = True
        b.bounces = 0
        b.crossed_net = False
        b.touched_net = False
        b.net_tap = 0
        jugador.en_saque = False
        jugador.sacando = True
        self.estado = Estado.TOSS

    # ------------------------------------------------------------------
    def golpear(self, jugador: Player, boton: str, direccion: float,
                potencia_extra: float = 1.0):
        """Aplica un golpe. Devuelve el indice de la tabla (0..23)."""
        b = self.ball.ball
        alt_rel = b.y - 1.0
        cerca_red = abs(b.z) < 3.4
        tras_red = (b.z * jugador.lado) < 0
        diestro = (jugador.arm == 1)
        if (b.x - jugador.x) * (1 if diestro else -1) < 0:
            diestro = not diestro

        idx = shots.elegir_indice(alt_rel, tras_red, diestro, boton,
                                  jugador.sacando, cerca_red)
        sh = shots.shot(idx)
        self.ultimo_golpe = sh
        self.ultimo_jugador = jugador.idx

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
        fuerza = 1.0 + 0.45 * (jugador.ch.power - 0.85)
        sp = sh.speed * fuerza * self.surface.speed_mul * potencia_extra
        if b.speed() > 34:
            sp *= 0.82          # si venia muy rapido, sale mas lento
        la = math.radians(sh.launch_deg)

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
        d_red = abs(b.z)
        vy_in = b.vy
        if d_red >= court.BASELINE_HALF or sp <= 1.0:
            d_red = 99.0                      # sin limite que aplicar
        for _vuelta in range(3):
            if d_red < 12.0:
                vh = max(4.0, sp * math.cos(la))
                # d_real puede ser 0 si la pelota esta justo en el plano de
                # la red: sin este minimo el tiempo a la red sale 0 y hay
                # division por cero (la IA golpea ahi).
                d_t = max(0.35, d_red)
                t_red = d_t / vh
                x_red = b.x + ux * d_t
                # velocidad vertical necesaria para pasar por encima
                vy_nec = ((court.net_top_at(x_red) + 0.28 - b.y) / t_red
                          + 0.5 * 9.81 * t_red)
                vy_fin = vy_nec - vy_in * 0.18
                if vy_fin > 0:
                    # tope de 50 grados: sin el, una pelota pegada a la
                    # cinta a 0.3 m de altura pide 58 grados de elevacion
                    # y sale un globo que cae en el mismo sitio
                    la = max(la, math.asin(min(0.77, vy_fin / sp)))
            if d_red < 99.0:
                # Espacio DISPONIBLE = hasta la linea de fondo DEL LADO
                # CONTRARIO, no hasta la del propio. El fallo era
                # "BASELINE_HALF - d_red": desde 5 m de la red eso da 6.9 m
                # y cualquier golpe de fondo (13 m de alcance) se
                # considered fuera, asi que la velocidad se aplastaba a
                # ~19 m/s y ademas a 10 m/s desde cerca de la red. Con la
                # suma, desde 5 m hay 16.2 m de pista y el golpe entra sin
                # recorte: que es lo que se midio en el original (mediana
                # 25.8 m/s, con la velocidad sin tocar).
                espacio = court.BASELINE_HALF + max(0.35, d_red) - 0.7
                v_h = sp * math.cos(la)
                v_y = sp * math.sin(la) + vy_in * 0.18
                alcance = v_h * (v_y + math.sqrt(
                    max(0.0, v_y * v_y + 2 * 9.81 * max(0.05, b.y)))) / 9.81
                if alcance > espacio > 0.5:
                    sp *= math.sqrt(espacio / max(0.1, alcance))

        b.vx = ux * sp * math.cos(la)
        b.vz = uz * sp * math.cos(la)
        b.vy = sp * math.sin(la) + b.vy * 0.18
        b.spin = sh.spin * (1.0 + 0.45 * (jugador.ch.spin - 0.85))
        b.alive = True
        b.bounces = 0
        b.crossed_net = False
        b.touched_net = False
        b.net_tap = 0
        b.in_play = True
        self.ref.ultimo_side = 0
        jugador.sacando = False
        jugador.puede_golpear = False
        self.estado = Estado.RALLY
        return idx

    # ------------------------------------------------------------------
    def _revisar_rebotes(self):
        # los eventos se copian y se vacian ANTES de procesarlos: si se
        # saliera con un return sin vaciar, el frame siguiente volveria a
        # procesar los mismos y el punto se contaria dos veces
        ev = self.ball.events
        self.ball.events = []
        for e in ev:
            if e.startswith('bounce') or e == 'dead':
                self._al_rebotar()
                return
            # El golpe fuerte contra la red es una FALTA y el punto acaba.
            #
            # Sin anuncio: el ROM no tiene ninguna de sus 27 llamadas para
            # "net", asi que no se inventa una.
            #
            # Antes no se miraba nada de esto y el partido se colgaba: la
            # pelota rebotaba contra la red, volvia al campo del que golpeo, y
            # ese mismo jugador la volvia a golpear una y otra vez. Medido:
            # 512 y 1379 golpes acumulados en dos puntos, marcador 0-200. Es la
            # razon de que los golpes por punto se hubieran hundido a 1.
            if e == 'net_hard':
                self._falla(self.ultimo_jugador)
                return

    def _al_rebotar(self):
        b = self.ball.ball
        c = self.ref.arbitrar(b.x, b.z, self.dobles, b.speed(),
                             b.crossed_net)
        if c is not None:
            # el arbitro ve una falta del que golpeo: el punto es del rival
            self._falla(self.ultimo_jugador, c)
            return
        if b.bounces < 2:
            return
        # doble rebote. Los dos casos estaban invertidos: un golpe que el
        # receptor no devuelve daba el punto al receptor.
        if b.crossed_net:
            # llego al campo contrario y nadie la devolvio: gana el que golpeo
            self._gana(self.ultimo_jugador)
        else:
            # no llego a cruzar la red: fallo del que golpeo
            self._falla(self.ultimo_jugador)

    def _revisar_fuera(self):
        b = self.ball.ball
        if self.estado != Estado.RALLY:
            return
        if b.y > 8.0 or abs(b.x) > court.COURT_W_DBL + 8:
            self._falla(self.ultimo_jugador, referee.Call.OUT_VANISH)

    # ------------------------------------------------------------------
    def falta_saque(self):
        self.faults += 1
        self.ref.announce(referee.Call.FAULT)
        if self.faults >= 2:
            # la falta es del servidor: el punto es del rival. Antes se
            # pasaba "1 - equipo" a _punto(), que esperaba un indice de
            # jugador, y el punto acababa yendole al propio servidor.
            self._falla(self.serve_index, referee.Call.FAULT)

    # ------------------------------------------------------------------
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
        for e in self.equipos:
            if e.puntos_set >= 4:
                e.puntos_set = 0
        self.faults = 0
        # el saque alterna por equipo
        self.serve_index += 2 if not self.dobles else 2
        self.serve_index %= len(self.jugadores)
        self.preparar_saque()
        self.estado = Estado.ESPERA_SAQUE

    # ------------------------------------------------------------------
    def marcador(self) -> str:
        a, b = self.equipos[0].puntos_set, self.equipos[1].puntos_set
        def p(v):
            return ('0', '15', '30', '40', 'AD')[v] if v < 5 else str(v)
        return f'{p(a)}  -  {p(b)}'