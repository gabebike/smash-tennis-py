"""
main.py - Bucle principal de v0.0.1.

Controles:
  WASD / flechas  mover (WASD jugador 1; flechas jugador 2)
  J / L / K       golpe fuerte / debil / lob   (jugador 1)
  ESPACIO         lanzar la pelota al aire
  F1              pausa
  ESC             salir

El jugador 1 es humano; el resto lo lleva la IA.
"""

from __future__ import annotations

import math
import os
import sys
import random

import pygame

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.sim import court, shots, characters, referee, match
from src.sim.match import Partido, Estado
from src.render import sprites
from src.render.camera import Camera
from src.render.hud import HUD
from src.sim.ball import BALL_R
from src.audio.audio_manager import AudioManager

W, H = 800, 600
FPS = 60
VER = '0.1.0'


# color de fondo por escenario (court.COURTS[].backdrop)
FONDO = {
    'dura': (36, 74, 52), 'tierra': (118, 80, 56), 'cesped': (44, 96, 48),
    'noche': (22, 28, 48), 'montana': (72, 86, 98), 'playa': (206, 190, 146),
    'templo': (126, 72, 56), 'resort': (46, 104, 118), 'estadio': (84, 72, 58),
}


def fondo_pantalla(cd, alto):
    """Cielo + suelo de fondo. `cd` es un color RGB del escenario."""
    if not (isinstance(cd, (tuple, list)) and len(cd) == 3
            and all(isinstance(c, int) and 0 <= c <= 255 for c in cd)):
        cd = (36, 74, 52)
    surf = pygame.Surface((W, H))
    surf.fill(cd)
    pygame.draw.rect(surf, (232, 226, 200), (0, 0, W, alto))
    pygame.draw.rect(surf, (168, 196, 208), (0, alto, W, H - alto))
    return surf


def nueva_partida(n_humanos=1, dobles=False, court_key='hard'):
    # El menu devuelve las claves 'n_humanos'/'dobles'/'court_key', pero el
    # parametro se llamaba n_hum: al arrancar una partida desde el menu
    # reventaba con TypeError. El juego no era jugable de principio a fin.
    return Partido(n_humanos=n_humanos, dobles=dobles, court_key=court_key,
                   chars=[0, 8, 1, 9], semilla=random.randrange(9999))


def actualizar_audio(p: Partido, audio_mgr: AudioManager | None, state: dict | None):
    if not audio_mgr or not p or not state:
        return

    # Impacto de raqueta en la pelota (cada golpe sin excepcion, con modulacion de pitch segun potencia)
    if p.golpes_totales != state['golpes_totales']:
        state['golpes_totales'] = p.golpes_totales
        sh = p.ultimo_golpe if p.ultimo_golpe else {}
        vel = float(sh.get('speed', 25.0)) if isinstance(sh, dict) else getattr(sh, 'speed', 25.0)
        p_scale = max(0.78, min(1.20, 0.80 + (vel - 15.0) / (37.0 - 15.0) * 0.35))
        audio_mgr.reproducir_impacto(p_scale)

    # Rebote de la pelota en la pista (sample 26 original del ROM)
    b_bounces = p.ball.bounces if p.ball else 0
    if b_bounces > state['bounces']:
        state['bounces'] = b_bounces
        p_rebote = 1.0 + (float(b_bounces - 1) * 0.04)
        audio_mgr.reproducir_rebote(p_rebote)
    elif b_bounces == 0:
        state['bounces'] = 0

    # Toque con la red (cinta o malla)
    n_taps = p.ball.net_tap if p.ball else 0
    if n_taps > state.get('net_tap', 0):
        state['net_tap'] = n_taps
        audio_mgr.reproducir_rebote(0.75)
    elif n_taps == 0:
        state['net_tap'] = 0

    # Llamada o silbato del arbitro (FAULT, OUT, NET, FINAL SET, etc.)
    if p.ref and p.ref.anuncios_totales != state.get('anuncios_totales', 0):
        state['anuncios_totales'] = p.ref.anuncios_totales
        audio_mgr.reproducir_arbitro()

    # Ovacion / aplauso del publico al terminar un punto
    if p.estado == Estado.PUNTO and state['estado'] != Estado.PUNTO:
        audio_mgr.reproducir_publico()

    # Jingle de victoria al terminar el partido
    if p.estado == Estado.FIN_PARTIDO and state['estado'] != Estado.FIN_PARTIDO:
        audio_mgr.reproducir_jingle_victoria()

    state['estado'] = p.estado


def jugar_pantalla(screen, clock, p: Partido, cam: Camera, hud: HUD,
                   fuente, audio_mgr=None, audio_state=None):
    surf = p.surface.bounce_vis
    fondo = fondo_pantalla(FONDO.get(p.court_def['backdrop'], (36, 74, 52)), 0)

    teclas = pygame.key.get_pressed()

    # --- entrada del jugador 1
    p1 = p.get(0)
    if p1.humano and p1.caido <= 0:
        dx = (teclas[pygame.K_RIGHT] or teclas[pygame.K_d]) - \
             (teclas[pygame.K_LEFT] or teclas[pygame.K_a])
        dz = (teclas[pygame.K_DOWN] or teclas[pygame.K_s]) - \
             (teclas[pygame.K_UP] or teclas[pygame.K_w])
        if dx or dz:
            p1.mover(dx, dz, p)
            p1.vel = 6.2 * p1.ch.speed
        b = p.ball.ball
        p1.dir_actual = math.atan2(b.x - p1.x, b.z - p1.z)

    dt = 1 / FPS
    p.update(dt)
    actualizar_audio(p, audio_mgr, audio_state)

    # --- pintar
    screen.fill(FONDO.get(p.court_def['backdrop'], (36, 74, 52)))
    cam.calc()
    # LA CAMARA PANORAMICA. Persigue la pelota con zona muerta, en los limites
    # medidos sobre las 1801 capturas del emulador: paneo de 28 px en vertical
    # (-26..+2) y 28 px en lateral (-14..+14), SIN zoom (el alto de la pista es
    # 158 px constantes). Al panear se ve el cesped de fuera, y eso lo pinta
    # dibujar_pista().
    cam.sigue_pelota(p.ball.ball.x, p.ball.ball.z)
    cx, cy = cam.cx, cam.y_near
    sprites.dibujar_pista(screen, cam, p.court_def['key'],
                          p.surface.name, p.ball.ball, True)
    # sombra de la pelota, en el suelo
    sx, sy, _ = cam.proyectar(p.ball.ball.x, p.ball.ball.z)
    esc_s = max(4, int(cam.px_m_vertical(p.ball.ball.z) * 0.33))
    sh = pygame.Surface((esc_s * 2, max(2, esc_s // 2)), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 90),
                        pygame.Rect(0, 0, esc_s * 2, max(2, esc_s // 2)))
    screen.blit(sh, (sx - esc_s, sy - max(2, esc_s // 2) // 2))
    # red, con la altura real de 0.914 m
    sprites.dibujar_red(screen, cx, cam.y_red(), int(cam.ancho_red()),
                        cam.px_m_vertical(0.0) * court.NET_HEIGHT)

    # jugadores ordenados por profundidad (los de lejos primero).
    # La escala del sprite sale del EJE VERTICAL, que es el que codifica la
    # altura: usar la escala horizontal (3.8 veces mayor en el centro de la
    # pista) hacia que los jugadores fuesen desproporcionados de lejos.
    # La altura dibujada NO es 1.80 m. Mirando un fotograma del juego
    # original (youtube tGSa4PwE_7Y, "Super Nintendo - Smash Tennis (c) 1993
    # Namco") el jugador de abajo ocupa en torno al 15% de la altura de la
    # pantalla; con la escala vertical calibrada (11.5 px/m a 8 m de la red,
    # sobre 224 px de alto) eso son unos 34 px, o sea 2.9 m. Igual que la
    # pelota, que se dibuja unas 3 veces su tamano real, los personajes se
    # agrandan para que se vean. Se usa 2.4 m: algo menos que la medida,
    # porque en la copia de video la relacion de aspecto viene algo estirada.
    for j in sorted(p.jugadores, key=lambda j: j.z):
        sx, sy, _e = cam.proyectar(j.x, j.z)
        alto = 2.40 * cam.px_m_vertical(j.z)
        # sprite_jugador pide la ALTURA EN PIXELES, no un entero de escala.
        # Antes era esc = int(round(alto/20)) con un sprite de 20*esc px, y eso
        # cuantizaba el tamano a saltos del 33%: un jugador de 36 px se
        # dibujaba a 40 px y uno de 44 px tambien a 40. Al moverse por la
        # pista le cambiaba el cuerpo de golpe.
        sp = sprites.sprite_jugador(j.ch, alto)
        # La sombra va en el SUELO, en sy, y aparte del cuerpo: una sombra esta
        # en el suelo aunque el jugador este en el aire. Antes estaba dentro
        # del sprite, y ademas el lienzo del sprite era mas alto que el cuerpo
        # (170 px de lienzo para 112 px de cuerpo), con lo que los pies quedaban
        # 57 px por encima del suelo y el jugador flotaba.
        sh = sprites.sombra_jugador(alto, sp.get_width() * 0.9)
        screen.blit(sh, (sx - sh.get_width() // 2,
                         sy - sh.get_height() // 2))
        # El sprite mide EXACTAMENTE el cuerpo, con los pies en su ultima fila,
        # asi que get_height() es la altura del cuerpo y los pies caen en sy.
        screen.blit(sp, (sx - sp.get_width() // 2, sy - sp.get_height()))
        if j.swing_t > 0:
            fase = 1.0 - (j.swing_t / 0.30)
            rq = sprites.sprite_raqueta(fase)
            screen.blit(rq, (sx + sp.get_width() // 5,
                             sy - sp.get_height() + 6))

    # pelota
    #
    # MULTIPLICADOR DE TAMANO: 1.53 veces su diametro real.
    #
    # El valor inicial era 3.0. Se ha ido bajando a pedimento:
    #     3.00  ->  un 15% mas chica  ->  2.55  (3.00 * 0.85)
    #     2.55  ->  un 40% mas chica  ->  1.53  (2.55 * 0.60)
    # O sea un 49% mas pequena que al principio, contando las dos reducciones.
    #
    # Medido en el original: el blob amarillo ocupa de 3 a 7 px en la pantalla
    # de 256x224, y con 16.4 px/m de altura eso son de 0.18 a 0.43 m, cuando
    # una pelota de tenis real mide 0.067 m. A tamano real aqui quedaria en un
    # pixel y no se veria, asi que el multiplicador no es 1.
    b = p.ball.ball
    sx, sy, _e = cam.proyectar_y(b.x, b.z, b.y)
    esc = max(1, int(round(2 * BALL_R * 1.53 * cam.px_m_vertical(b.z))))
    if sy < 2:
        # Radar indicador OAM: flecha hacia abajo en el margen superior
        cx = max(8, min(cam.w - 8, sx))
        pygame.draw.polygon(screen, (255, 240, 96), [(cx - 2, 4), (cx + 2, 4), (cx, 7)])
    else:
        screen.blit(sprites.sprite_pelota(esc), (sx - esc, sy - esc))

    hud.dibujar(screen, p, fuente)
    pygame.display.flip()


def menu(screen, clock, fuente, font_grande):
    sel = 0
    court_keys = [c['key'] for c in court.COURTS]
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return None
            if e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_ESCAPE, pygame.K_q):
                    return None
                if e.key in (pygame.K_UP, pygame.K_w):
                    sel = (sel - 1) % 3
                if e.key in (pygame.K_DOWN, pygame.K_s):
                    sel = (sel + 1) % 3
                if e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                    n_hum = [1, 2, 4][sel]
                    return dict(n_humanos=n_hum, dobles=(n_hum == 4),
                                court_key=court_keys[0])
        screen.fill((18, 40, 28))
        t = font_grande.render('SMASH TENNIS', True, (250, 240, 200))
        screen.blit(t, (W // 2 - t.get_width() // 2, 60))
        v = fuente.render(f'version {VER}  -  clon en Pygame', True, (170, 200, 170))
        screen.blit(v, (W // 2 - v.get_width() // 2, 110))

        ops = ['1 jugador  (vs CPU)', '2 jugadores', '4 jugadores  (dobles)']
        for i, o in enumerate(ops):
            c = (255, 230, 120) if i == sel else (150, 170, 150)
            s = fuente.render(('> ' if i == sel else '  ') + o, True, c)
            screen.blit(s, (W // 2 - s.get_width() // 2, 220 + i * 40))

        s = fuente.render('ENTER para empezar   ESC para salir', True, (130, 150, 130))
        screen.blit(s, (W // 2 - s.get_width() // 2, 420))
        s = fuente.render('W/S mover    ESPACIO golpear    F1 pausa', True, (110, 130, 110))
        screen.blit(s, (W // 2 - s.get_width() // 2, 450))
        pygame.display.flip()
        clock.tick(30)


def main():
    pygame.init()
    pygame.display.set_caption(f'Smash Tennis clone {VER}')
    screen = pygame.display.set_mode((W, H))
    clock = pygame.time.Clock()
    fuente = pygame.font.SysFont('consolas', 17)
    font_grande = pygame.font.SysFont('consolas', 46, bold=True)
    hud = HUD(fuente)
    audio_mgr = AudioManager()
    audio_state = {'golpes_totales': 0, 'anuncios_totales': 0, 'bounces': 0, 'net_tap': 0, 'estado': -1}

    # --autoplay / --dobles / --pista=clave: arrancar sin pasar por el menu.
    # Sirve para ver una demostracion y para hacer capturas de prueba sin
    # depender del teclado, que no llega a pygame desde entrada sintetica.
    argv = sys.argv[1:]
    if '--autoplay' in argv:
        dobles = '--dobles' in argv
        key = 'hard'
        for a in argv:
            if a.startswith('--pista='):
                key = a.split('=', 1)[1]
        cfg = dict(n_humanos=4 if dobles else 0, dobles=dobles, court_key=key)
    else:
        audio_mgr.reproducir_musica_menu()
        cfg = menu(screen, clock, fuente, font_grande)
        audio_mgr.detener_musica()
        if cfg is None:
            return

    audio_mgr.reproducir_jingle_partido()
    p = nueva_partida(**cfg)
    cam = Camera(W, H)
    pausa = False

    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                pygame.quit()
                return
            if e.type == pygame.KEYDOWN:
                if e.key == pygame.K_ESCAPE:
                    pygame.quit()
                    return
                if e.key == pygame.K_F1:
                    pausa = not pausa
                if e.key in (pygame.K_j, pygame.K_z):
                    p.get(0).intentar_golpe(p, 'A')
                if e.key in (pygame.K_k, pygame.K_x):
                    p.get(0).intentar_golpe(p, 'B')
                if e.key in (pygame.K_l, pygame.K_c):
                    p.get(0).intentar_golpe(p, 'X')
                if e.key == pygame.K_SPACE:
                    # Mismo esquema que Main._controlar en Godot: en espera
                    # de saque lanza el toss; en cualquier otro momento
                    # golpea (devolucion incluida). Antes ESPACIO solo
                    # lanzaba y el menuncio prometia "ESPACIO golpear".
                    pj = p.get(0)
                    if p.estado == Estado.ESPERA_SAQUE and p.serve_index == 0:
                        p.lanzar_toss(pj)
                    else:
                        pj.intentar_golpe(p, 'A')

        if not pausa:
            jugar_pantalla(screen, clock, p, cam, hud, fuente, audio_mgr, audio_state)
        else:
            s = font_grande.render('PAUSA', True, (250, 240, 200))
            screen.blit(s, (W // 2 - s.get_width() // 2, H // 2 - 30))
            pygame.display.flip()
        clock.tick(FPS)


if __name__ == '__main__':
    main()