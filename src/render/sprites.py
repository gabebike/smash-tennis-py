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

    Todo pasa por cam.proyectar(), que es la misma proyeccion que usa la
    pelota. La version anterior interpolaba el trapecio a mano con "interp(t)",
    y por eso las lineas de saque salian en "V": en vez de proyectar cada
    punto con la MISMA proyeccion, se interpolaba en lineal entre el ancho de
    arriba y el de abajo, que no es una perspectiva.

    EL ORDEN DE DIBUJO ES LO QUE DEFINE SI LOS LIMITES SE VEN
    ===========================================================
    Antes: relleno de dobles -> contorno blanco de dobles -> relleno de
    simples -> franjas de color. Las franjas se pintaban ENCIMA del contorno
    y lo tapaban, y el relleno de simples se comia su mitad interior. Las
    lineas desaparecian justo donde hacen falta, en los bordes.

    Ahora: relleno -> franjas -> simples -> y encima TODAS las lineas. El
    trazo se dibuja el ultimo y no hay nada que lo tape.

    EL GROSOR NO ES FIJO
    ====================
    Medido en el emulador a 256x224, las lineas de la pista son de 2 px
    (romtools/pista_exacta.py: "3-4(2) 31-32(2) 223-224(2)"). A 800x600 eso
    son 5 px. Con 2 px fijos las lineas se perdian al agrandar la ventana.

    Los colores no son inventados: salen del histograma de las capturas del
    emulador (romtools/colorpelota.py). El clon pintaba la pista azul antes,
    que no se parecia en nada.
    """
    surf = next((c for c in court.COURTS if c['key'] == court_key),
                court.COURTS[0])
    COLORES = {
        'dura':   dict(dentro=(107, 156, 132), out=(90, 132, 115),
                       linea=(255, 255, 255)),
        'tierra': dict(dentro=(176, 132, 96), out=(150, 112, 82),
                       linea=(255, 255, 255)),
        'cesped': dict(dentro=(96, 150, 84), out=(78, 126, 70),
                       linea=(240, 240, 236)),
        'noche':  dict(dentro=(58, 78, 110), out=(44, 60, 88),
                       linea=(196, 200, 214)),
        'montana': dict(dentro=(140, 146, 152), out=(112, 120, 128),
                        linea=(248, 248, 252)),
        'playa':  dict(dentro=(222, 200, 152), out=(202, 180, 134),
                       linea=(255, 255, 255)),
        'templo': dict(dentro=(160, 118, 92), out=(132, 96, 74),
                       linea=(244, 236, 220)),
        'resort': dict(dentro=(118, 178, 176), out=(94, 154, 154),
                       linea=(255, 255, 255)),
        'estadio': dict(dentro=(108, 126, 92), out=(86, 102, 74),
                        linea=(240, 244, 236)),
    }[surf['backdrop']]
    col_in = COLORES['dentro']
    col_out = COLORES['out']
    blanco = COLORES['linea']
    BH = court.BASELINE_HALF
    hw = court.DOUBLES_HALF_W
    sg = court.SINGLES_HALF_W
    SL = court.SERVICE_LINE

    def P(x, z):
        sx, sy, _e = cam.proyectar(x, z)
        return (int(sx), int(sy))

    # ---------- 0. EL EXTERIOR DE LA PISTA
    #
    # MEDIDO en el emulador, porque la camara panea y al hacerlo se ve lo que
    # hay fuera del recuadro (frame f2760: la pista sube a y=26 y debajo del
    # fondo aparece una franja marron). Por eso hay que pintar las dos bandas:
    #
    #     por encima del fondo lejano   azul casi negro
    #     por debajo del fondo cercano   marron (165,99,66)
    #
    # En el frame centrado tambien se ven, solo que menos. Antes el clon
    # llenaba la pantalla de un color plano y no los tenia.
    ARRIBA = (14, 22, 58)
    ABAJO = (165, 99, 66)
    y_far = cam.y_de_z(-BH)
    y_near = cam.y_de_z(BH)
    if y_far > 0:
        pygame.draw.rect(screen, ARRIBA, (0, 0, cam.w, y_far))
    if y_near < cam.h:
        pygame.draw.rect(screen, ABAJO, (0, max(0, y_near), cam.w,
                                         cam.h - max(0, y_near)))

    # grosor de linea proporcional a la ventana (2 px en el original)
    ref = max(1.0, (cam.y_near - cam.y_far) / 158.0)
    lw = max(1, round(2.0 * ref))
    lw_fuerte = max(1, round(3.0 * ref))

    # ---------- 1. relleno de la pista de dobles
    pygame.draw.polygon(screen, col_out,
                        [P(-hw, -BH), P(hw, -BH), P(hw, BH), P(-hw, BH)])

    # ---------- 2. franjas de cesped segado
    #
    # El original alterna (107,156,132) con (90,132,115). El contraste son
    # unos 20 niveles por canal, no un rayado fuerte.
    BANDA = tuple(min(255, int(c * 0.22 + d * 0.78))
                  for c, d in zip(col_in, col_out))
    N = 8
    for i in range(N):
        if i % 2:
            continue
        z0 = -BH + i * (2 * BH / N)
        z1 = z0 + 2 * BH / N
        pygame.draw.polygon(screen, BANDA,
                            [P(-hw, z0), P(hw, z0), P(hw, z1), P(-hw, z1)])

    # ---------- 3. pista de simples, como tono mas claro dentro
    #
    # En el original la zona de simples se distingue por el tono del cesped, no
    # por una linea: las calles de dobles son de otro color de cesped.
    pygame.draw.polygon(screen, col_in,
                        [P(-sg, -BH), P(sg, -BH), P(sg, BH), P(-sg, BH)])

    # ---------- 4. TODAS las lineas, encima de todo
    #
    # Laterales de dobles y lineas de fondo: el contorno del trapecio. En el
    # emulador van de x=31..223 en y=52 a x=16..239 en y=204.
    pygame.draw.lines(screen, blanco, True,
                      [P(-hw, -BH), P(hw, -BH), P(hw, BH), P(-hw, BH)], lw)

    # Laterales de simples: la linea interior, que en el original si se ve
    pygame.draw.line(screen, blanco, P(-sg, -BH), P(-sg, BH), lw)
    pygame.draw.line(screen, blanco, P(sg, -BH), P(sg, BH), lw)

    # Linea central de saque: de la red a la linea de servicio, a cada lado
    for s in (-1, 1):
        pygame.draw.line(screen, blanco, P(0.0, 0.0), P(0.0, s * SL), lw)

    # Lineas de servicio: cruzan la pista entera, de lateral a lateral
    for s in (-1, 1):
        pygame.draw.line(screen, blanco, P(-hw, s * SL), P(hw, s * SL), lw)

    # Marcas de saque: 0.10 m, perpendiculares a la linea de servicio, en el
    # centro. En tenis real son 10 cm; antes el clon hacia 20.
    for s in (-1, 1):
        pygame.draw.line(screen, blanco,
                         P(0.0, s * SL - 0.05), P(0.0, s * SL + 0.05),
                         lw_fuerte)

    # Las marcas de fondo (en el centro de la linea de fondo) NO se dibujan:
    # en la vista de atras del original quedan ocultas por los jugadores.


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


def sprite_jugador(ch, alto_px: float) -> Surface:
    """Silueta del jugador, de alto EXACTO el pedido, con los pies abajo.

    Se pide la altura en PIXELES y no un entero de escala. Antes era
    `esc = int(round(alto/20))` con un sprite de 20*esc px: eso cuantizaba el
    tamano a saltos del 33%, y al moverse el jugador le cambiaba el cuerpo de
    golpe.

    EL LIENZO ES EL CUERPO, NADA MAS
    =================================
    Una version anterior metia la sombra dentro del lienzo y dejaba 4 unidades
    de margen por debajo de los pies. Medido: para el jugador lejano el sprite
    media 170 px y el cuerpo 112, o sea que los pies quedaban 57 px por encima
    del suelo y el jugador flotaba.

    Aqui el lienzo mide justo 20*K de alto, con los pies en la ultima fila, y
    la sombra del suelo la dibuja main.py en la fila del suelo (que es donde
    tiene que estar: en el suelo, no pegada al cuerpo).

    Reparto vertical, en unidades desde los pies (y=0) hacia arriba, y=-20 es
    la cabeza:
        piernas -6.0..-1.0   pantaloncillo -8.5..-5.0
        torso  -14.5..-7.5   cabeza -20.0..-13.5
    Medido en la captura del emulador (romtools/sprites.py): el sprite es
    achaparrado, relacion alto/ancho de 1.7-1.9, con cabeza grande.
    """
    alto_px = max(8.0, float(alto_px))
    K = max(1, int(round(alto_px / 20.0)))       # supersample entero
    h0 = 20 * K                                  # alto del cuerpo
    w = 11 * K + 2 * K                           # margen lateral para el pelo
    s = pygame.Surface((w, h0), pygame.SRCALPHA)
    cx = w // 2
    pie = h0                                     # los pies, en la ultima fila

    skin = _d(ch.skin)
    shirt = _d(ch.shirt)
    hair = _d(ch.hair)

    def bloque(color, x0, x1, y0, y1):
        """x0..x1 desde el centro, y0..y1 desde los pies (hacia arriba).

        Todo tiene que caber entre y=0 y y=-20. Si algo se sale, se recorta y
        smoothscale aplasta lo que queda.
        """
        pygame.draw.rect(
            s, color,
            (int(cx + x0 * K), int(pie + y0 * K),
             max(1, int(round((x1 - x0) * K))),
             max(1, int(round((y1 - y0) * K)))))

    # --- piernas: se ven, el pantaloncillo es corto
    bloque(skin, -2.2, -0.5, -6.0, -1.0)
    bloque(skin, 0.5, 2.2, -6.0, -1.0)
    # zapatillas
    bloque((58, 48, 42), -2.4, -0.5, -1.0, 0.0)
    bloque((58, 48, 42), 0.5, 2.4, -1.0, 0.0)

    # --- pantaloncillo blanco
    bloque((244, 244, 248), -3.0, 3.0, -8.5, -5.0)

    # --- torso con polo
    bloque(shirt, -3.2, 3.2, -14.5, -7.5)

    # --- cabeza
    bloque(skin, -2.3, 2.3, -20.0, -13.5)

    # --- pelo segun HEAD: corto, melena, rabo, gorro, calvo
    hj = [0, 2, 1, 3, 4][ch.head % 5]
    if hj == 0:        # corto
        bloque(hair, -2.5, 2.5, -20.0, -18.0)
    elif hj == 2:      # melena
        bloque(hair, -2.9, 2.9, -20.0, -14.5)
    elif hj == 1:      # rabo
        bloque(hair, -2.5, 2.5, -20.0, -18.0)
        bloque(hair, 2.1, 3.8, -18.5, -15.0)
    elif hj == 3:      # gorro
        bloque(shirt, -2.6, 2.6, -20.0, -17.5)
    elif hj == 4:      # calvo
        bloque(skin, -2.4, 2.4, -19.8, -18.4)

    # Se escala SIEMPRE, incluso con K == 1. Con K=1 el lienzo mide 20 px y lo
    # pedido puede ser 18: sin el smoothscale la altura no era la pedida y los
    # pies no apoyaban donde tocaba.
    return pygame.transform.smoothscale(
        s, (max(1, int(round(w * alto_px / h0))), max(1, int(round(alto_px)))))


def sombra_jugador(alto_px: float, ancho_px: float) -> Surface:
    """Sombra en el suelo, aparte del cuerpo.

    Va pegada a la fila del suelo (sy), no al cuerpo: una sombra esta en el
    suelo aunque el jugador este en el aire.

    PITfall: pygame.draw NO mezcla sobre SRCALPHA, sustituye el pixel entero.
    Con alpha alto sale una mancha solida, no una sombra: por eso va bajo.
    """
    a = max(6.0, float(ancho_px))
    w = int(round(a))
    h = max(3, int(round(w * 0.34)))
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (0, 0, 0, 55), pygame.Rect(0, 0, w, h))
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