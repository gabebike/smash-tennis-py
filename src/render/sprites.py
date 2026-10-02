"""
sprites.py - Generacion de sprites y fondo.

v0.0.1: assets generados por codigo (no se distribuyen assets del original).
Se generan en un Surface de pygame la primera vez. La silueta del jugador
reproduce lo que se ve en las capturas del emulador: pelo, cabeza, torso
con polo, shorts, Piernas, y una raqueta que se mueve con el swing.
"""

from __future__ import annotations

import math
import os

import pygame

from ..sim import court, characters

FUENTE = os.path.join(os.path.dirname(__file__), '..', 'assets')


def _d(c):
    """Normaliza una paleta a tuplas de tuplas.

    Antes hacia tuple(int(c)), que al encontrar un elemento que ya era tupla
    reventaba con TypeError al dibujar los jugadores: skin/shirt/hair son
    tuplas de colores, no de numeros.
    """
    if isinstance(c, (tuple, list)):
        return tuple(_d(x) for x in c)
    return c


def fondo(surface: Surface, court_key: str, w: int, h: int) -> Surface:
    """Pista en perspectiva. El net se dibuja sobre el fondo."""
    defs = next((c for c in court.COURTS if c['key'] == court_key),
                court.COURTS[0])
    base = {
        'dura':   ((58, 108, 160), (72, 132, 196)),
        'tierra': ((176, 108, 62), (196, 124, 72)),
        'cesped': ((64, 130, 62), (78, 150, 72)),
        'noche':  ((24, 32, 64), (32, 44, 82)),
        'montana':((150, 140, 130), (170, 160, 148)),
        'playa':  ((212, 190, 140), (226, 206, 156)),
        'templo': ((150, 118, 96), (168, 134, 110)),
        'resort': ((96, 160, 156), (112, 178, 172)),
        'estadio':((80, 96, 120), (94, 112, 138)),
    }[defs['backdrop']]
    surf = pygame.Surface((w, h))
    surf.fill(base[0])
    surf.fill(base[1], (0, 0, w, h // 2))
    return surf


def dibujar_pista(screen: Surface, rect, court_key: str, surface_name: str,
                  bola_pos, con_banda: bool):
    """Pista en trapecio. rect = (x, y, w, h) del area util."""
    x0, y0, w, h = rect
    cx = x0 + w // 2
    # trapecio: abajo (cerca) mas ancho que arriba (lejos)
    ancho_cerca = w
    ancho_lejos = int(w * 0.52)
    y_near = y0 + h
    y_far = y0
    # cuadrilatero
    poly = [
        (cx - ancho_cerca // 2, y_near),
        (cx + ancho_cerca // 2, y_near),
        (cx + ancho_lejos // 2, y_far),
        (cx - ancho_lejos // 2, y_far),
    ]
    surf = next((c for c in court.COURTS if c['key'] == court_key),
                court.COURTS[0])
    col_in = {
        'dura': (74, 128, 184), 'tierra': (196, 128, 78),
        'cesped': (82, 148, 76), 'noche': (44, 58, 100),
        'montana': (168, 158, 146), 'playa': (226, 206, 156),
        'templo': (166, 134, 110), 'resort': (116, 180, 174),
        'estadio': (98, 116, 140),
    }[surf['backdrop']]
    pygame.draw.polygon(screen, col_in, poly)
    pygame.draw.polygon(screen, (240, 240, 236), poly, 2)

    def interp(t: float):
        """t=0 cerca, 1 lejos."""
        ax = ancho_cerca / 2 * (1 - t) + ancho_lejos / 2 * t
        ay = y_near * (1 - t) + y_far * t
        return cx, ay, ax

    # linea de servicio (dos, una por lado)
    for lado in (-1, 1):
        t = 0.5 * (court.SERVICE_LINE / court.BASELINE_HALF)
        cx2, yy, ax = interp(t)
        # solo la mitad correspondiente
        p0 = (cx2 - ax * 0.30, yy)
        p1 = (cx2 + ax * 0.30, yy)
        pygame.draw.line(screen, (240, 240, 236), p0, p1, 2)

    # linea de saque central
    t = 0.5 * (court.SERVICE_LINE / court.BASELINE_HALF)
    cx2, yy, ax = interp(t)
    pygame.draw.line(screen, (240, 240, 236),
                     (cx2, y_near), (cx2 + 0, yy), 2)
    # lineas de saque laterales
    for s in (-1, 1):
        pygame.draw.line(screen, (240, 240, 236),
                         (cx2, y_near),
                         (cx2 + s * ax * 0.86, yy), 2)


def dibujar_red(screen: Surface, cx: int, y: int, w: int):
    h = 26
    pygame.draw.rect(screen, (36, 36, 44), (cx - w // 2, y - h, w, h))
    # trama
    for i in range(0, w, 6):
        pygame.draw.line(screen, (86, 86, 96), (cx - w // 2 + i, y - h),
                         (cx - w // 2 + i, y), 1)
    pygame.draw.line(screen, (240, 240, 240), (cx - w // 2, y),
                     (cx + w // 2, y), 2)
    for s in (-1, 1):
        pygame.draw.rect(screen, (232, 232, 236),
                         (cx + s * w // 2 - 3, y - h - 8, 6, h + 8))


def sprite_jugador(ch, escala: int, frame: str = 'idle') -> Surface:
    """Silueta del jugador. escala ~1 (lejos) a 3 (cerca)."""
    w = max(8, 10 * escala)
    h = max(14, 20 * escala)
    s = pygame.Surface((w + 2 * escala, h + 2 * escala), pygame.SRCALPHA)
    cx = s.get_width() // 2
    pie = s.get_height() - escala
    cab = pie - h
    skin = _d(ch.skin)
    shirt = _d(ch.shirt)
    hair = _d(ch.hair)
    # piernas
    lw = max(1, escala)
    pygame.draw.rect(s, skin, (cx - 3 * escala, pie - 5 * escala, 2 * escala, 5 * escala))
    pygame.draw.rect(s, skin, (cx + escala, pie - 5 * escala, 2 * escala, 5 * escala))
    # torso
    pygame.draw.rect(s, shirt, (cx - 3 * escala, cab + 5 * escala, 6 * escala, 7 * escala))
    # cabeza
    pygame.draw.rect(s, skin, (cx - 2 * escala, cab, 4 * escala, 5 * escala))
    # pelo segun HEAD
    hj = [0, 2, 1, 3, 4][ch.head % 5]
    if hj == 0:      # corto
        pygame.draw.rect(s, hair, (cx - 2 * escala, cab, 4 * escala, escala))
    elif hj == 2:    # melena
        pygame.draw.rect(s, hair, (cx - 3 * escala, cab - escala, 6 * escala, 3 * escala))
    elif hj == 1:    # rabo
        pygame.draw.rect(s, hair, (cx - 2 * escala, cab, 4 * escala, escala))
        pygame.draw.rect(s, hair, (cx + 2 * escala, cab + escala, 2 * escala, 3 * escala))
    elif hj == 3:    # gorro
        pygame.draw.rect(s, shirt, (cx - 3 * escala, cab - escala, 6 * escala, 2 * escala))
    elif hj == 4:    # calvo
        pygame.draw.rect(s, skin, (cx - 2 * escala, cab, 4 * escala, escala))
    return s


def sprite_raqueta(fase: float = 0.0) -> Surface:
    """Raqueta: arco que gira con el swing."""
    r = 9
    s = pygame.Surface((r * 2 + 4, r * 2 + 4), pygame.SRCALPHA)
    cx = cy = r + 2
    ang = math.radians(-40 + fase * 140)
    ex = cx + math.cos(ang) * r
    ey = cy - math.sin(ang) * r
    pygame.draw.line(s, (60, 40, 28), (cx, cy), (int(ex), int(ey)), 2)
    pygame.draw.ellipse(s, (226, 226, 230),
                        pygame.Rect(int(ex) - 3, int(ey) - 4, 6, 8))
    return s


def sprite_pelota(esc: int = 1) -> Surface:
    r = max(1, 2 * esc)
    s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
    # pygame.draw.circle es (superficie, color, centro, radio): se estaba
    # pasando un rect como centro y reventaba al dibujar la pelota
    pygame.draw.circle(s, (244, 240, 210), (r + 1, r + 1), r)
    if esc >= 2:
        pygame.draw.line(s, (200, 200, 170), (1, 1 + r), (r * 2, 1 + r), 1)
    return s