"""
smoke_render.py - ¿Dibuja el clon con la camara nueva?

Cambiar la camara rompe cosas en silencio: el render sigue dando pixeles pero
con la pista descolocada. Esto pinta un fotograma REAL de una simulacion, con
las mismas llamadas que hace main.py, y saca un PNG para mirar.

Tambien comprueba los numeros que tienen que ser coherentes:
  * el fondo lejano mas estrecho que el cercano
  * la red en su fila
  * los laterales dentro de la ventana
  * el sprite de un jugador a escala parecida en toda la pista
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import pygame

from src.render import camera as Cam, sprites, hud
from src.sim import court
from src.sim.ball import BALL_R
from src.sim.match import Partido

ANCHO, ALTO = 800, 600


def main():
    pygame.init()
    pantalla = pygame.display.set_mode((ANCHO, ALTO))

    p = Partido(n_humanos=0, dobles=False, court_key='hard', semilla=11)
    for _ in range(1500):
        p.update(1 / 60)

    cam = Cam.Camera(ANCHO, ALTO)

    print('=' * 68)
    print('LA CAMARA NUEVA EN UNA VENTANA DE 640x480 DE REFERENCIA')
    print('=' * 68)
    ref = Cam.Camera(256, 224)
    for z, nom in ((-court.BASELINE_HALF, 'fondo lejano'),
                   (0.0, 'la red'),
                   (court.BASELINE_HALF, 'fondo cercano')):
        fila = ref.y_de_z(z)
        sep = ref.escala_x(z) * 10.97
        print(f'  {nom:<14} y={fila:>4}  ancho {sep:6.1f} px  '
              f'{ref.escala_x(z):5.2f} px/m')
    print()
    print(f'  alto de la pista: {ref.y_near - ref.y_far} px de 224')
    print(f'  red: banda de {court.NET_HEIGHT} m = '
          f'{ref.px_m_vertical(0.0) * court.NET_HEIGHT:.1f} px de alto')
    print(f'    (el original la dibuja en 15 px: medido)')
    print(f'  centro x = {ref.cx} de 256')
    print()
    print('  MEDIDO en el emulador (256x224):')
    print('    fondo lejano  y=50,  ancho 194 px')
    print('    servicio      y=81,  ancho 200 px')
    print('    BASE de la red y=120')
    print('    servicio      y=166, ancho 216 px')
    print('    fondo cercano y=208, ancho 224 px')
    print('    banda de la red: y=105..120 = 15 px')

    print()
    print('=' * 68)
    print('COMPROBACIONES')
    print('=' * 68)
    print()
    fallos = 0

    def chk(nombre, cond, detalle=''):
        nonlocal fallos
        print(f'  {"OK  " if cond else "FALLA"} {nombre}  {detalle}')
        if not cond:
            fallos += 1

    sep_far = ref.escala_x(-court.BASELINE_HALF) * 10.97
    sep_near = ref.escala_x(court.BASELINE_HALF) * 10.97
    chk('el fondo lejano es mas estrecho que el cercano',
        sep_far < sep_near, f'{sep_far:.0f} < {sep_near:.0f}')
    chk('la diferencia coincide con la medida (194 -> 224)',
        abs(sep_far - 194) < 4 and abs(sep_near - 224) < 4,
        f'modelo {sep_far:.0f} -> {sep_near:.0f}, medido 194 -> 224')
    chk('la red esta entre las dos lineas de servicio',
        ref.y_de_z(-6.4) < ref.y_de_z(0) < ref.y_de_z(6.4),
        f'{ref.y_de_z(-6.4)} < {ref.y_de_z(0)} < {ref.y_de_z(6.4)}')
    chk('la pista esta centrada', abs(ref.cx - 127.5) < 1.5,
        f'cx={ref.cx}, medido 127.5')
    chk('la banda de la red mide 15 px',
        abs(ref.px_m_vertical(0.0) * court.NET_HEIGHT - 15) < 2.5,
        f'{ref.px_m_vertical(0.0) * court.NET_HEIGHT:.1f} px, medido 15')

    # el sprite tiene que crecer con la profundidad, como todo lo demas
    alto_far = 2.40 * ref.px_m_vertical(-court.BASELINE_HALF)
    alto_near = 2.40 * ref.px_m_vertical(court.BASELINE_HALF)
    chk('el sprite crece con la profundidad', alto_near > alto_far,
        f'{alto_far:.0f} -> {alto_near:.0f} px')

    # nada se sale de la ventana
    fuera = 0
    for j in p.jugadores:
        sx, sy, _e = cam.proyectar(j.x, j.z)
        if not (0 <= sx < ANCHO and 0 <= sy < ALTO):
            fuera += 1
    chk('todos los jugadores dentro de la ventana', fuera == 0)

    # --- pintar un fotograma de verdad
    pantalla.fill((36, 74, 52))
    cam.sigue_pelota(p.ball.ball.x, p.ball.ball.z)
    print('  paneo de la camara: x=%.2f  y=%.2f  (referencia 256x224)' % (cam.pan_x, cam.pan_y))
    sprites.dibujar_pista(pantalla, cam, p.court_def['key'],
                          p.surface.name, p.ball.ball, True)
    sx, sy, _ = cam.proyectar(p.ball.ball.x, p.ball.ball.z)
    esc_s = max(4, int(cam.px_m_vertical(p.ball.ball.z) * 0.33))
    sh = pygame.Surface((esc_s * 2, max(2, esc_s // 2)), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (0, 0, 0, 90),
                        pygame.Rect(0, 0, esc_s * 2, max(2, esc_s // 2)))
    pantalla.blit(sh, (sx - esc_s, sy - max(2, esc_s // 2) // 2))
    sprites.dibujar_red(pantalla, cam.cx, cam.y_red(), int(cam.ancho_red()),
                        cam.px_m_vertical(0.0) * court.NET_HEIGHT)
    for j in sorted(p.jugadores, key=lambda j: j.z):
        sx, sy, _e = cam.proyectar(j.x, j.z)
        alto = 2.40 * cam.px_m_vertical(j.z)
        sp = sprites.sprite_jugador(j.ch, alto)
        sh = sprites.sombra_jugador(alto, sp.get_width() * 0.9)
        pantalla.blit(sh, (sx - sh.get_width() // 2,
                           sy - sh.get_height() // 2))
        pantalla.blit(sp, (sx - sp.get_width() // 2, sy - sp.get_height()))
    b = p.ball.ball
    sx, sy, _e = cam.proyectar_y(b.x, b.z, b.y)
    esc = max(1, int(round(2 * BALL_R * 1.53 * cam.px_m_vertical(b.z))))
    pantalla.blit(sprites.sprite_pelota(esc), (sx - esc, sy - esc))

    salida = Path(__file__).parent / 'smoke.png'
    pygame.image.save(pantalla, str(salida))
    print()
    print(f'  fotograma guardado en {salida}')
    print(f'  estado del partido: {p.estado}')
    print(f'  ultimo golpe: {p.ultimo_golpe.family if p.ultimo_golpe else "-"}')
    print()
    print('  TODO CORRECTO' if fallos == 0 else f'  {fallos} FALLOS')


if __name__ == '__main__':
    main()
