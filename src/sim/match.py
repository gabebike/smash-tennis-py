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
            if self.ball.ball.y > 1.35 or self.ball.ball.vy < 0:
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
        self.ball.ball.y = BALL_R
        self.ball.ball.vy = 6.4
        self.ball.ball.vx = self.ball.ball.vz = 0.0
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

        sp = sh.speed * jugador.ch.power * self.surface.speed_mul * potencia_extra
        if b.speed() > 22:
            sp *= 0.72          # si venia muy rapido, sale mas lento
        la = math.radians(sh.launch_deg)

        b.vx = ux * sp * math.cos(la)
        b.vz = uz * sp * math.cos(la)
        b.vy = sp * math.sin(la) + b.vy * 0.18
        b.spin = sh.spin * jugador.ch.spin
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
        for e in self.ball.events:
            if e.startswith('bounce') or e == 'dead':
                self._al_rebotar()
        self.ball.events.clear()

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