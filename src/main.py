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

from src.ui.menu import ejecutar_menu
from src.sim import court, shots, characters, referee, match
from src.sim.match import Partido, Estado
from src.render import sprites
from src.render.camera import Camera
from src.render.hud import HUD
from src.sim.ball import BALL_R
from src.audio.audio_manager import AudioManager

W, H = 800, 600
FPS = 60
# El reloj de la partida va un 10 % mas lento (match.VELOCIDAD_JUEGO): se
# dibujan 54 frames por segundo y cada uno avanza un frame ROM de 1/60.  La
# fisica por frame no cambia; el juego entero tarda un 10 % mas.  Espejo de
# match.gd::VELOCIDAD_JUEGO.
FPS_JUEGO = max(1, round(FPS * match.VELOCIDAD_JUEGO))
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


def nueva_partida(n_humanos=1, dobles=False, court_key='hard', chars=None, sets=1, mascara=None, **kwargs):
    if chars is None:
        chars = [0, 8, 1, 9]
    p = Partido(n_humanos=n_humanos, dobles=dobles, court_key=court_key,
                chars=chars, sets_a_ganar=sets, semilla=random.randrange(9999))
    p.preparar_saque()
    return p


def actualizar_audio(p: Partido, audio_mgr: AudioManager | None, state: dict | None):
    if not audio_mgr or not p or not state:
        return

    if p.estado in (Estado.ESPERA_SAQUE, Estado.SAQUE):
        state['golpes_en_punto'] = 0

    # Impacto de raqueta en la pelota (variante ROM + potencia)
    if p.golpes_totales != state['golpes_totales']:
        state['golpes_totales'] = p.golpes_totales
        state['golpes_en_punto'] = state.get('golpes_en_punto', 0) + 1
        sh = p.ultimo_golpe if p.ultimo_golpe else {}
        vel = float(sh.get('speed', 25.0)) if isinstance(sh, dict) else getattr(sh, 'speed', 25.0)
        fam = str(sh.get('family', '') if isinstance(sh, dict) else getattr(sh, 'family', ''))
        p_scale = max(0.78, min(1.20, 0.80 + (vel - 15.0) / (37.0 - 15.0) * 0.35))
        audio_mgr.reproducir_impacto(p_scale, fam, vel)

    b_obj = p.ball.ball if (p.ball and hasattr(p.ball, 'ball')) else p.ball

    # Rebote de la pelota en la pista (per-court: arena playa, eco resort, estandar)
    b_bounces = b_obj.bounces if b_obj else 0
    if b_bounces > state['bounces']:
        state['bounces'] = b_bounces
        p_rebote = 1.0 + (float(b_bounces - 1) * 0.04)
        audio_mgr.reproducir_rebote(p_rebote)
    elif b_bounces == 0:
        state['bounces'] = 0

    # Toque con la red (cinta o malla)
    n_taps = b_obj.net_tap if b_obj else 0
    if n_taps > state.get('net_tap', 0):
        state['net_tap'] = n_taps
        audio_mgr.reproducir_red()
    elif n_taps == 0:
        state['net_tap'] = 0

    # Limites/accidentes del terreno ($7E:9000): muro, agua, risco, acantilado
    t_seq = getattr(p, 'terreno_sfx_seq', 0)
    if t_seq != state.get('terreno_sfx_seq', 0):
        state['terreno_sfx_seq'] = t_seq
        audio_mgr.reproducir_terreno(getattr(p, 'terreno_sfx_tipo', ''))

    # Bote previo al saque en la mano del jugador
    pica_seq = sum(getattr(j, 'pica_sfx_seq', 0) for j in p.jugadores)
    prev_pica = state.get('pica_sfx_seq', 0)
    if pica_seq > prev_pica:
        state['pica_sfx_seq'] = pica_seq
        audio_mgr.reproducir_rebote(1.0)
    elif pica_seq < prev_pica:
        state['pica_sfx_seq'] = pica_seq

    # Colision pelota-cuerpo (pelotazo / derribo 0x7C / aturdido 0x94)
    golpe_seq = sum(getattr(j, 'golpe_sfx_seq', 0) for j in p.jugadores)
    prev_golpe = state.get('golpe_sfx_seq', 0)
    if golpe_seq > prev_golpe:
        state['golpe_sfx_seq'] = golpe_seq
        golpe_caida = any(getattr(j, 'golpe_t', 0.0) > 0.0 and getattr(j, 'golpe_sfx_tipo', '') == 'caida' for j in p.jugadores)
        golpe_mujer = any(getattr(j, 'golpe_t', 0.0) > 0.0 and getattr(j.ch, 'sex', 1) == 0 for j in p.jugadores)
        audio_mgr.reproducir_golpe_cuerpo(golpe_caida, golpe_mujer)
    elif golpe_seq < prev_golpe:
        state['golpe_sfx_seq'] = golpe_seq

    # Llamada o silbato del arbitro (FAULT, OUT, NET->Let!, FINAL SET, etc.)
    an_llamado = False
    if p.ref and p.ref.anuncios_totales != state.get('anuncios_totales', 0):
        state['anuncios_totales'] = p.ref.anuncios_totales
        an_llamado = True
        audio_mgr.reproducir_arbitro(p.ref.call)

    # Al cerrar cada punto (sin jingle de victoria): voz del tanteo ROM y aplauso exterior en rallies largos
    if p.estado == Estado.PUNTO and state['estado'] != Estado.PUNTO:
        srv_eq = p.jugadores[p.serve_index].equipo if len(p.jugadores) > p.serve_index else 0
        rec_eq = 1 - srv_eq
        pts_srv = p.equipos[srv_eq].puntos_set
        pts_rec = p.equipos[rec_eq].puntos_set
        fin_juego = (not p.tiebreak) and ((pts_srv >= 4 and pts_srv - pts_rec >= 2) or (pts_rec >= 4 and pts_rec - pts_srv >= 2))
        fin_set = False
        fin_match = False
        if fin_juego:
            eq_g = srv_eq if pts_srv > pts_rec else rec_eq
            jg = p.equipos[eq_g].juegos + 1
            jo = p.equipos[1 - eq_g].juegos
            fin_set = (jg >= 6 and jg - jo >= 2)
            fin_match = fin_set and ((p.equipos[eq_g].sets_ganados + 1) >= p.sets_a_ganar)
        if not fin_match:
            audio_mgr.reproducir_voz_marcador(pts_srv, pts_rec, p.tiebreak, fin_juego, fin_set, 0.42 if an_llamado else 0.0)
        if state.get('golpes_en_punto', 0) >= 4 and p.court_def['key'] in ('hard', 'clay', 'grass', 'night'):
            audio_mgr.reproducir_publico()

    # Sin sonido de victoria por cada punto. El jingle de victoria suena
    # unicamente al terminar el partido (FIN_PARTIDO).
    if p.estado == Estado.FIN_PARTIDO and state['estado'] != Estado.FIN_PARTIDO:
        audio_mgr.detener_ambiente()
        audio_mgr.reproducir_jingle_victoria()

    state['estado'] = p.estado


_climber_glimpse = {'pid': -1, 'cambio': 0, 't': 0}


def jugar_pantalla(screen, clock, p: Partido, cam: Camera, hud: HUD,
                   fuente, audio_mgr=None, audio_state=None):
    surf = p.surface.bounce_vis
    fondo = fondo_pantalla(FONDO.get(p.court_def['backdrop'], (36, 74, 52)), 0)

    teclas = pygame.key.get_pressed()

    # --- entrada de jugadores humanos (1P usa WASD+flechas; 2P separa WASD / flechas)
    humanos = [j for j in p.jugadores if j.humano]
    solo_uno = len(humanos) <= 1
    b = p.ball.ball
    if not cam.paneo_arranque_activo():
        for idx_h, jh in enumerate(humanos[:2]):
            if jh.caido > 0:
                continue
            if idx_h == 0:
                dx = int(bool(teclas[pygame.K_d])) - int(bool(teclas[pygame.K_a] or teclas[pygame.K_q]))
                dz = int(bool(teclas[pygame.K_s])) - int(bool(teclas[pygame.K_w]))
                if solo_uno:
                    dx += int(bool(teclas[pygame.K_RIGHT])) - int(bool(teclas[pygame.K_LEFT]))
                    dz += int(bool(teclas[pygame.K_DOWN])) - int(bool(teclas[pygame.K_UP]))
            else:
                dx = int(bool(teclas[pygame.K_RIGHT])) - int(bool(teclas[pygame.K_LEFT]))
                dz = int(bool(teclas[pygame.K_DOWN])) - int(bool(teclas[pygame.K_UP]))
            dx = max(-1, min(1, dx))
            dz = max(-1, min(1, dz))
            if dx or dz:
                if not (jh.en_saque and jh.pica_t > 0.0):
                    jh.mover(dx, dz, p)
            if not jh.sacando and not jh.en_saque:
                jh.dir_actual = math.atan2(b.x - jh.x, b.z - jh.z)

        p.update(1 / FPS)
        sprites.actualizar_efectos(p)
        actualizar_audio(p, audio_mgr, audio_state)
        if audio_mgr:
            audio_mgr.actualizar_ambiente(1 / FPS, p.estado != Estado.FIN_PARTIDO)

    dt = 1 / FPS
    sprites.actualizar_animaciones(dt)

    # --- pintar
    screen.fill(FONDO.get(p.court_def['backdrop'], (36, 74, 52)))
    cam.calc()
    # LA CAMARA PANORAMICA. Persigue la pelota con zona muerta, en los limites
    # medidos sobre las 1801 capturas del emulador: paneo de 28 px en vertical
    # lateral (-14..+14), SIN zoom (el alto de la pista es 158 px constantes).
    # Al panear se ve el cesped de fuera, y eso lo pinta dibujar_pista().
    if id(p) != _climber_glimpse['pid']:
        _climber_glimpse['pid'] = id(p)
        _climber_glimpse['cambio'] = getattr(p, 'turnos_cambio', 0)
        _climber_glimpse['t'] = 0
    if p.court_def['backdrop'] == 'montana' and getattr(p, 'turnos_cambio', 0) != _climber_glimpse['cambio']:
        _climber_glimpse['cambio'] = p.turnos_cambio
        _climber_glimpse['t'] = 90
    if p.estado != Estado.ESPERA_SAQUE:
        _climber_glimpse['t'] = 0
    if cam.paneo_arranque_activo():
        cam.paneo_arranque_paso()
    elif _climber_glimpse['t'] > 0 and p.court_def['backdrop'] == 'montana':
        _climber_glimpse['t'] -= 1
        cam.set_pan_escena(cam.pan_x + (0.0 - cam.pan_x) * 0.12,
                           cam.pan_y + (-159.0 - cam.pan_y) * 0.12)
    else:
        b_cam = p.ball.ball
        eff_z = b_cam.z + ((-b_cam.y) * 0.45 if (getattr(b_cam, 'terrain_mode', 0) == 14 and b_cam.y < 0.0) else 0.0)
        cam.sigue_pelota(b_cam.x, eff_z, p.court_def['backdrop'] != 'noche')
    cx, cy = cam.cx, cam.y_near
    es_deuce = (not p.tiebreak and len(p.equipos) >= 2
                and p.equipos[0].puntos_set >= 3 and p.equipos[1].puntos_set >= 3
                and p.equipos[0].puntos_set == p.equipos[1].puntos_set)
    sprites.dibujar_pista(screen, cam, p.court_def['key'],
                          p.surface.name, p.ball.ball, True, es_deuce)
    # sombra de la pelota, en el suelo
    b_cur = p.ball.ball
    en_bote_saque = any(getattr(j, 'en_saque', False) and getattr(j, 'pica_t', 0.0) > 0.0 for j in p.jugadores)
    en_espera_muerta = (p.estado == Estado.ESPERA_SAQUE and not en_bote_saque and getattr(p, 'bola_muerta_pos', None) is not None)
    ocultar_sombra = (not en_espera_muerta and not en_bote_saque and (getattr(b_cur, 'terrain_mode', 0) in (2, 4, 6, 12, 14) or b_cur.y < 0.0 or (p.estado == Estado.ESPERA_SAQUE)))
    if not ocultar_sombra:
        bx_s, bz_s = (p.bola_muerta_pos[0], p.bola_muerta_pos[2]) if en_espera_muerta else (b_cur.x, b_cur.z)
        sx, sy, _ = cam.proyectar(bx_s, bz_s)
        esc_s = max(4, int(cam.px_m_vertical(bz_s) * 0.33))
        sh = pygame.Surface((esc_s * 2, max(2, esc_s // 2)), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (0, 0, 0, 90),
                            pygame.Rect(0, 0, esc_s * 2, max(2, esc_s // 2)))
        screen.blit(sh, (sx - esc_s, sy - max(2, esc_s // 2) // 2))
    # Nota: los 8 escenarios pista_512 ya incluyen la red pintada del ROM y
    # el escenario noche la dibuja proceduralmente en dibujar_pista / red_z0.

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
    def _dibuja_jugador(j):
        sprites.dibujar_jugador(screen, cam, j, p)

    def _dibuja_pelota():
        b = p.ball.ball
        if p.estado == Estado.ESPERA_SAQUE:
            if en_bote_saque:
                bx, by, bz = b.x, b.y, b.z
            elif getattr(p, 'bola_muerta_pos', None) is not None:
                bx, by, bz = p.bola_muerta_pos
            else:
                return
        else:
            if p.estado != Estado.PUNTO:
                for j in p.jugadores:
                    if getattr(j, 'en_saque', False):
                        return
            bx, by, bz = b.x, b.y, b.z
            t_mode = getattr(b, 'terrain_mode', 0)
            t_timer = getattr(b, 'terrain_timer', 0)
            if t_mode == 4:
                return
            if t_mode == 2:
                f_idx = min(7, t_timer >> 3) if t_timer < 64 else (8 + (((t_timer - 64) >> 3) & 3))
                px_w, py_w, _ = cam.proyectar(bx, bz)
                sprites.dibujar_efecto_terreno(screen, cam, 'efecto_agua_splash.png', f_idx, px_w, py_w, -2.0)
                return
            if t_mode == 6:
                if t_timer < 96:
                    f_idx = 12 + ((t_timer >> 3) & 3)
                    px_w, py_w, _ = cam.proyectar(bx, bz)
                    sprites.dibujar_efecto_terreno(screen, cam, 'efecto_agua_splash.png', f_idx, px_w, py_w, 0.0)
                return
            if t_mode in (12, 14) and not b.alive:
                return
            if t_mode == 12:
                wx, wy, _, k_v = court.mundo_512_desde_xzy(bx, max(0.0, by - BALL_R), bz)
                scr_wy = wy - (by - BALL_R) * k_v
                if court.terreno_en_512(p.court_def['key'], wx, scr_wy) != 0x16:
                    return

        sx, sy, _e = cam.proyectar_y(bx, bz, by)
        suelo = cam.proyectar(bx, bz)
        h_px_256 = (suelo[1] - sy) * (224.0 / float(cam.h))
        col_pelota = sprites.color_pelota_de(p.court_def['backdrop'])
        if sy < 2:
            cx = max(8, min(cam.w - 8, sx))
            sprites.dibujar_radar_balon(screen, cam, cx, col_pelota)
        elif p.estado != Estado.ESPERA_SAQUE and getattr(b, 'terrain_mode', 0) in (12, 14):
            idx_s = 0 if h_px_256 >= 56.0 else (1 if h_px_256 >= 40.0 else 2)
            sprites.dibujar_efecto_terreno(screen, cam, 'efecto_bola_chica.png', idx_s, sx, sy, 0.0, col_pelota)
        else:
            filas = (sprites.BALON_FILAS_ALTA if h_px_256 >= 56.0 else
                     (sprites.BALON_FILAS_MEDIA if h_px_256 >= 40.0 else sprites.BALON_FILAS_BAJA))
            sprites.dibujar_sprite_balon(screen, cam, sx, sy, filas, col_pelota)

    # OAM Z-ORDERING DINAMICO (espejo exacto de Godot)
    elementos = [{'tipo': 'r', 'z': 0.0}]
    elementos.extend({'tipo': 'j', 'z': j.z, 'ref': j} for j in p.jugadores)
    if p.ball and p.ball.ball:
        bz = p.bola_muerta_pos[2] if (p.estado == Estado.ESPERA_SAQUE and getattr(p, 'bola_muerta_pos', None)) else p.ball.ball.z
        elementos.append({'tipo': 'b', 'z': bz})
    elementos.sort(key=lambda el: el['z'])

    for el in elementos:
        if el['tipo'] == 'j':
            _dibuja_jugador(el['ref'])
        elif el['tipo'] == 'r':
            sprites.dibujar_red_z0(screen, cam, p)
        else:
            _dibuja_pelota()

    sprites.dibujar_efectos(screen, cam)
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
    audio_state = {'golpes_totales': 0, 'golpes_en_punto': 0, 'anuncios_totales': 0, 'bounces': 0, 'net_tap': 0, 'estado': -1, 'terreno_sfx_seq': 0, 'pica_sfx_seq': 0, 'golpe_sfx_seq': 0}

    # --autoplay / --dobles / --pista=clave: arrancar sin pasar por el menu.
    # Sirve para ver una demostracion y para hacer capturas de prueba sin
    # depender del teclado, que no llega a pygame desde entrada sintetica.
    argv = sys.argv[1:]
    paneo = '--sinpaneo' not in argv
    if '--autoplay' in argv:
        dobles = '--dobles' in argv
        key = 'hard'
        for a in argv:
            if a.startswith('--pista='):
                key = a.split('=', 1)[1]
        cfg = dict(n_humanos=4 if dobles else 0, dobles=dobles, court_key=key)
    else:
        audio_mgr.reproducir_musica_menu()
        cfg = ejecutar_menu(screen, clock, audio_mgr)
        audio_mgr.detener_musica()
        if cfg is None:
            return

    audio_mgr.reproducir_jingle_partido()
    p = nueva_partida(**cfg)
    audio_mgr.configurar_cancha(p.court_def['key'])
    cam = Camera(W, H)
    if paneo:
        cam.arranque_activo = True
        cam.paneo_arranque(p.court_def['backdrop'] != 'noche')
    pausa = False

    def _disparar_tecla(jh, shot_btn, mx):
        if p.estado == Estado.ESPERA_SAQUE and jh.en_saque:
            if jh.pica_t <= 0.0:
                p.lanzar_toss(jh)
        elif jh.sacando:
            target_saque_x = -jh.x * 0.70
            target_saque_z = -jh.z * 0.40
            dir_diag = math.atan2(target_saque_x - jh.x, target_saque_z - jh.z)
            dir_tiro = dir_diag - mx * 0.08 * float(jh.lado)
            jh.swing_buffer = 0.0
            jh.intentar_golpe(p, shot_btn, dir_tiro, 1.0)
        else:
            jh.intentar_golpe(p, shot_btn)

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
                if cam.paneo_arranque_activo():
                    continue
                humanos = [j for j in p.jugadores if j.humano]
                solo_uno = len(humanos) <= 1
                teclas = pygame.key.get_pressed()
                if len(humanos) >= 1:
                    pj = humanos[0]
                    p1_abajo = e.key == pygame.K_s or (solo_uno and e.key == pygame.K_DOWN)
                    if p1_abajo and p.estado == Estado.ESPERA_SAQUE and pj.en_saque and pj.pica_t <= 0.0:
                        pj.iniciar_bote_saque(p)
                    shot_btn = None
                    if e.key in (pygame.K_j, pygame.K_SPACE) or (solo_uno and e.key == pygame.K_z):
                        shot_btn = 'A'
                    elif e.key == pygame.K_k or (solo_uno and e.key == pygame.K_x):
                        shot_btn = 'B'
                    elif e.key == pygame.K_l or (solo_uno and e.key == pygame.K_c):
                        shot_btn = 'X'
                    elif solo_uno and e.key == pygame.K_TAB:
                        shot_btn = 'A'
                    if shot_btn is not None:
                        mx1 = int(bool(teclas[pygame.K_d])) - int(bool(teclas[pygame.K_a] or teclas[pygame.K_q]))
                        if solo_uno:
                            mx1 += int(bool(teclas[pygame.K_RIGHT])) - int(bool(teclas[pygame.K_LEFT]))
                        _disparar_tecla(pj, shot_btn, max(-1, min(1, mx1)))
                if len(humanos) >= 2:
                    p2j = humanos[1]
                    if e.key == pygame.K_DOWN and p.estado == Estado.ESPERA_SAQUE and p2j.en_saque and p2j.pica_t <= 0.0:
                        p2j.iniciar_bote_saque(p)
                    btn2 = None
                    if e.key in (pygame.K_TAB, pygame.K_z, pygame.K_RSHIFT, pygame.K_RETURN):
                        btn2 = 'A'
                    elif e.key == pygame.K_x:
                        btn2 = 'B'
                    elif e.key == pygame.K_c:
                        btn2 = 'X'
                    if btn2 is not None:
                        mx2 = int(bool(teclas[pygame.K_RIGHT])) - int(bool(teclas[pygame.K_LEFT]))
                        _disparar_tecla(p2j, btn2, mx2)

        if not pausa:
            jugar_pantalla(screen, clock, p, cam, hud, fuente, audio_mgr, audio_state)
        else:
            s = font_grande.render('PAUSA', True, (250, 240, 200))
            screen.blit(s, (W // 2 - s.get_width() // 2, H // 2 - 30))
            pygame.display.flip()
        clock.tick(FPS_JUEGO)


if __name__ == '__main__':
    main()