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


def dibujar_pista(screen: Surface, cam, court_key: str, surface_name: str,
                  bola_pos, con_banda: bool):
    """Pista en trapecio, proyectada con la camara del original.

    La version anterior interpolaba el trapecio a mano con
    "interp(t)" y sacaba las lineas de servicio de ahi. Eso era lo que hacia
    que las lineas de saque se dibujaran en "V": en vez de proyectar cada
    punto con la MISMA proyeccion que usa la pelota, se interpolaba en lineal
    entre el ancho de arriba y el de abajo, que no es como funciona una
    perspectiva. Ahora todo pasa por cam.proyectar().

    Lo que se dibuja, en el mismo sitio que el original: pista, banda de
    saque, lineas de servicio, linea central de saque, laterales de saque y
    la red. Las medidas salen de court.py.
    """
    surf = next((c for c in court.COURTS if c['key'] == court_key),
                court.COURTS[0])
    # --- los colores NO son inventados: se sacaron del histograma de las
    # capturas del emulador (romtools/colorpelota.py). Los mas frecuentes de
    # la pista del original son (107,156,132) dentro, (90,132,115) y
    # (66,107,90) en bandas, (156,206,181) y (140,181,165) en las franjas
    # claras, y (173,140,115) el exterior. Antes el clon pintaba la pista
    # azul, que no se parece en nada.
    COLORES = {
        'dura':   dict(dentro=(107, 156, 132), out=(90, 132, 115),
                       linea=(255, 255, 255), extra=(66, 107, 90),
                       fondo=(173, 140, 115)),
        'tierra': dict(dentro=(176, 132, 96), out=(150, 112, 82),
                       linea=(255, 255, 255), extra=(126, 94, 68),
                       fondo=(198, 176, 142)),
        'cesped': dict(dentro=(96, 150, 84), out=(78, 126, 70),
                       linea=(240, 240, 236), extra=(64, 104, 58),
                       fondo=(170, 168, 130)),
        'noche':  dict(dentro=(58, 78, 110), out=(44, 60, 88),
                       linea=(196, 200, 214), extra=(34, 46, 68),
                       fondo=(28, 32, 48)),
        'montana': dict(dentro=(140, 146, 152), out=(112, 120, 128),
                        linea=(248, 248, 252), extra=(92, 100, 110),
                        fondo=(186, 192, 198)),
        'playa':  dict(dentro=(222, 200, 152), out=(202, 180, 134),
                       linea=(255, 255, 255), extra=(176, 154, 112),
                       fondo=(96, 168, 186)),
        'templo': dict(dentro=(160, 118, 92), out=(132, 96, 74),
                       linea=(244, 236, 220), extra=(108, 78, 60),
                       fondo=(122, 96, 74)),
        'resort': dict(dentro=(118, 178, 176), out=(94, 154, 154),
                       linea=(255, 255, 255), extra=(74, 130, 132),
                       fondo=(228, 226, 206)),
        'estadio': dict(dentro=(108, 126, 92), out=(86, 102, 74),
                        linea=(240, 244, 236), extra=(68, 82, 60),
                        fondo=(94, 100, 108)),
    }[surf['backdrop']]
    col_in = COLORES['dentro']
    col_out = COLORES['out']
    blanco = COLORES['linea']
    BH = court.BASELINE_HALF
    hw = court.DOUBLES_HALF_W

    def P(x, z):
        # proyectar devuelve (sx, sy, escala); pygame quiere pares
        sx, sy, _e = cam.proyectar(x, z)
        return (sx, sy)

    # --- pista de dobles (la exterior) y pista de simples (la interior)
    for mitad, ancho_m, col in ((True, hw, col_out),
                                (False, court.SINGLES_HALF_W, col_in)):
        poly = [P(-ancho_m, -BH), P(ancho_m, -BH),
                P(ancho_m, BH), P(-ancho_m, BH)]
        pygame.draw.polygon(screen, col, poly)
        if mitad:
            pygame.draw.polygon(screen, blanco, poly, 2)

    # --- bandas de color alternas, como en el original ((107,156,132) alterna
    # con (90,132,115)). Suavizadas: en el original el contraste entre ellas
    # es de unos 20 niveles por canal y no un rayado.
    BANDA = tuple(min(255, int(c * 1.0 + d * 0.62))
                  for c, d in zip(col_in, col_out))
    for i in range(7):
        z0 = -BH + i * (2 * BH / 7)
        z1 = z0 + (2 * BH / 7)
        if i % 2:
            continue
        pygame.draw.polygon(screen, BANDA, [
            P(-hw, z0), P(hw, z0), P(hw, z1), P(-hw, z1)])

    # --- banda de saque y linea de servicio, a +-6.40 m
    SL = court.SERVICE_LINE
    for s in (-1, 1):
        pygame.draw.line(screen, blanco, P(-hw, s * SL), P(hw, s * SL), 2)
    # la banda de saque solo va desde el lateral hasta el centro de saque
    for s in (-1, 1):
        pygame.draw.line(screen, blanco, P(-hw, s * SL), P(0.0, s * SL), 2)

    # --- linea central de saque: solo dentro de las bandas
    for s in (-1, 1):
        pygame.draw.line(screen, blanco, P(0.0, 0.0), P(0.0, s * SL), 2)

    # --- laterales de saque: desde la linea de servicio al fondo
    for sx in (-1, 1):
        for sz in (-1, 1):
            pygame.draw.line(screen, blanco,
                             P(sx * court.SINGLES_HALF_W, sz * SL),
                             P(sx * court.SINGLES_HALF_W, sz * BH), 2)

    # --- marcas de saque junto a la linea de servicio
    for sx in (-1, 1):
        for sz in (-1, 1):
            pygame.draw.line(screen, blanco,
                             P(sx * 0.1, sz * SL), P(sx * 0.1, sz * (SL + 0.2)),
                             3)


def dibujar_red(screen: Surface, cx: int, y: int, w: int, altura_px: float):
    """Red con la altura REAL de 0.914 m escalada con el eje vertical.

    Antes se dibujaba con 26 px fijos, que en la ventana del clon son 26 px
    contra los ~9 que le tocan a 0.914 m: era una valla, no una red. Ahora es
    semitransparente con trama fina, que es como se ve en el original.
    """
    h = max(4, int(altura_px))
    x0 = cx - w // 2
    # En el original la red es una banda CLARA gris-azulada con la cinta
    # blanca arriba, no una malla oscura. Mirado en el fotograma de youtube
    # tGSa4PwE_7Y: se ve elInterior claro contra el cesped.
    tela = pygame.Surface((max(2, w), h), pygame.SRCALPHA)
    tela.fill((196, 206, 218, 150))
    for j in range(0, h, 3):
        pygame.draw.line(tela, (150, 164, 182, 170), (0, j), (w, j), 1)
    for i in range(0, w, 5):
        pygame.draw.line(tela, (150, 164, 182, 120), (i, 0), (i, h), 1)
    screen.blit(tela, (x0, y - h))
    # cinta superior, la unica linea blanca continua del original
    pygame.draw.line(screen, (250, 250, 250), (x0, y - h),
                     (x0 + w, y - h), 2)
    # postes
    for s in (-1, 1):
        pygame.draw.rect(screen, (232, 236, 244),
                         (cx + s * w // 2 - 3, y - h - 7, 6, h + 7))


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
    """Pelota con el color MEDIDO del original.

    No es blanca: en las capturas del emulador la pelota es un blob AMARILLO
    de 3 a 7 px. Los dos colores que salen son (189,173,0) y (255,239,66),
    y (239,222,49) en los frames claros (romtools/raros.py). Ese mismo
    amarillo es lo que hizo posible medirla: tres rastreadores previos
    buscaban negro puro y se quedaban pegados a las raquetas.
    """
    r = max(1, 2 * esc)
    s = pygame.Surface((r * 2 + 2, r * 2 + 2), pygame.SRCALPHA)
    # pygame.draw.circle es (superficie, color, centro, radio): se estaba
    # pasando un rect como centro y reventaba al dibujar la pelota
    pygame.draw.circle(s, (255, 240, 96), (r + 1, r + 1), r)
    pygame.draw.circle(s, (216, 200, 40), (r + 1, r + 1), r, 1)
    if r >= 3:
        pygame.draw.arc(s, (240, 226, 120),
                        pygame.Rect(2, 2, r * 2 - 2, r * 2 - 2),
                        0.5, 2.6, 2)
    return s