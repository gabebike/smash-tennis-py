"""
hud.py - Marcador, mensajes del arbitro y estado del saque.

Manual europeo: "A cada vez que marcas un punto durante el juego el numero
de puntos se muestra en pantalla" y "Cuando pulsas el boton START en el
momento del servicio, la puntuacion tambien se muestra".
Tambien: "Tiempo desde el inicio del partido. No se incluye el tiempo
cuando se muestra la puntuacion."
"""

from __future__ import annotations

import pygame


class HUD:
    def __init__(self, fuente):
        self.f = fuente
        self.t = 0.0

    def dibujar(self, screen, p, fuente=None):
        self.t += 1 / 60
        f = self.f
        W = screen.get_width()
        H = screen.get_height()      # se usaba H sin definir en el HUD
        # barra superior
        pygame.draw.rect(screen, (24, 26, 30), (0, 0, W, 26))
        # marcadores por equipo
        for eq in (0, 1):
            js = p.equipos[eq].jugadores
            txt = ''.join(j.ch.name[:3] for j in js)
            col = (255, 255, 255) if js and js[0].ch.sex == 1 else (240, 140, 140)
            s = f.render(txt, True, col)
            x = 10 if eq == 0 else W - s.get_width() - 10
            screen.blit(s, (x, 5))
        # puntos centrales
        s = f.render(p.marcador(), True, (250, 230, 140))
        screen.blit(s, (W // 2 - s.get_width() // 2, 5))
        # reloj
        mm, ss = divmod(int(p.t), 60)
        s = f.render(f'{mm:02d}:{ss:02d}', True, (170, 180, 170))
        screen.blit(s, (W // 2 - s.get_width() // 2, 28))

        # pista y superficie
        s = f.render(f"{p.court_def['backdrop'].upper()} / {p.surface.name}",
                     True, (150, 160, 150))
        screen.blit(s, (10, 30))

        # mensaje del arbitro (las 27 llamadas del ROM)
        if p.ref.call is not None:
            txt = p.ref.call.value
            s = f.render(txt, True, (255, 90, 80))
            blink = int(self.t * 4) % 2 == 0
            if blink:
                w = s.get_width()
                box = pygame.Rect(W // 2 - w // 2 - 12, 84, w + 24, 26)
                pygame.draw.rect(screen, (20, 20, 24), box)
                pygame.draw.rect(screen, (255, 90, 80), box, 2)
                screen.blit(s, (W // 2 - w // 2, 88))

        if getattr(p, 'turnos_cambio', 0) > 0:
            if not hasattr(self, '_prev_cambio'):
                self._prev_cambio = 0
                self._t_cambio = -999.0
            if p.turnos_cambio != self._prev_cambio:
                self._prev_cambio = p.turnos_cambio
                self._t_cambio = self.t
            if self.t - self._t_cambio < 1.8:
                s = f.render("CHANGE COURT", True, (255, 255, 255))
                w = s.get_width()
                box = pygame.Rect(W // 2 - w // 2 - 12, 100, w + 24, 26)
                pygame.draw.rect(screen, (20, 20, 24), box)
                pygame.draw.rect(screen, (255, 90, 80), box, 2)
                screen.blit(s, (W // 2 - w // 2, 104))

        # estado del saque: 4 pasos del manual
        # Va en UNA sola linea, con la info de debug y la del ultimo golpe,
        # porque antes se solapaban las tres en el borde inferior y se
        # leian encimadas.
        base = H - 20
        if p.estado == Estado_ESPERA:
            s = f.render('SAQUE: ESPACIO para lanzar', True, (200, 220, 160))
            screen.blit(s, (W // 2 - s.get_width() // 2, base - 18))
        elif p.estado == Estado_TOSS:
            s = f.render('en el aire...  J fuerte  K debil  L lob',
                         True, (230, 220, 150))
            screen.blit(s, (W // 2 - s.get_width() // 2, base - 18))

        # info de debug de la simulacion
        b = p.ball.ball
        s = f.render(f'x{b.x:6.2f} y{b.y:5.2f} z{b.z:6.2f}  '
                     f'v{b.speed():5.1f}  reb{b.bounces}  '
                     f'spin{b.spin:+5.1f}', True, (110, 120, 110))
        screen.blit(s, (10, H - 22))

        # ultimos golpes (la tabla de 24)
        if p.ultimo_golpe is not None:
            sh = p.ultimo_golpe
            s = f.render(f'golpe #{sh.idx:02d} {sh.family} {sh.variant}',
                         True, (140, 200, 160))
            screen.blit(s, (W - s.get_width() - 10, H - 22))


from src.sim.match import Estado as _E
Estado_ESPERA = _E.ESPERA_SAQUE
Estado_TOSS = _E.TOSS