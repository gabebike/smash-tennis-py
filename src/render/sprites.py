
_JUEZ_CACHE = {}

def _cargar_sprite_juez(nombre: str):
    if nombre not in _JUEZ_CACHE:
        ruta = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'sprites', nombre)
        if os.path.exists(ruta):
            try:
                _JUEZ_CACHE[nombre] = pygame.image.load(ruta).convert_alpha()
            except Exception:
                _JUEZ_CACHE[nombre] = None
        else:
            _JUEZ_CACHE[nombre] = None
    return _JUEZ_CACHE[nombre]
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


# --- LA PALETA DE LAS PISTAS, MEDIDA EN EL ORIGINAL -------------------------
#
# Antes esta tabla estaba dentro de dibujar_pista, y con dos errores que solo se
# ven al superponer las imagenes (romtools/paletas.py y romtools/colores.py):
#
# 1. 'dura' TENIA DENTRO Y FUERA INTERCAMBIADOS. Medido en los frames de la
#    carpeta captura (pista verde):
#        dentro (90, 132, 115)      fuera (173, 140, 115)  <- el de fuera es
#        MARRON, no verde                                          marron
#    y la tabla tenia dentro (107,156,132) y fuera (90,132,115): el color de
#    fuera era el de dentro. La pista quedaba verde donde deberia ser marron.
#
# 2. LA PISTA DURA DEL ORIGINAL ES AZUL, no verde. El frame con el que se esta
#    comparando (m7probe/t00400.png) mide:
#        dentro (57, 90, 132)       fuera (49, 82, 123)
#        linea (148, 148, 165)
#    y la linea NO es blanca, es un gris azulado claro. Con la linea en blanco la
#    comparacion pixel a pixel daba 0% aunque la geometria estuviese bien.
#
#    Esa pista azul es la clave 'night' del clon (backdrop 'noche').
#
# LO QUE SIGUE SIN MEDIR
# =====================
# Solo dos de las ocho pistas estan medidas: la verde (dura) y la azul (noche).
# Las otras seis tienen los colores que habia puesto antes, sin comprobar. No
# se han medido porque no hay capturas de ellas, no porque sean menos
# importantes.
# LOS DOS TONOS DE LA PISTA
# =========================
# La pista NO es de un solo color. Medido en el frame m7probe/t00400.png,
# separando la mitad de lejos de la de cerca (romtools/paletas.py):
#
#                pista                      linea
#     lejos    (49, 82, 123)          (148, 148, 165)
#     cerca    (57, 90, 132)          (181, 181, 198)
#
# El corte esta en la red: la franja y=103..118 es la red y a partir de y=119 el
# cesped ya es el tono claro. O sea que el original pinta la mitad lejana mas
# oscura que la cercana, y las lineas tambien cambian de tono.
#
# El clon pintaba todo con un unico color, y por eso la comparacion pixel a
# pixel daba 0% aunque la geometria estuviese bien.
#
# 'lejos' es el mismo tono que el cesped de alrededor: (49,82,123) es el 66% de
# lo que hay fuera de la pista.
COLORES_DE = {
    'dura':   dict(dentro=(74, 115, 115), lejos=(74, 107, 107),
                   out=(74, 107, 107), abajo=None,
                   linea=(181, 189, 181), linea_lejos=(148, 173, 148)),
    'tierra': dict(dentro=(132, 99, 74), lejos=(123, 90, 66),
                   out=(123, 90, 66), abajo=None,
                   linea=(181, 165, 148), linea_lejos=(181, 165, 148)),
    'cesped': dict(dentro=(82, 99, 41), lejos=(74, 90, 33),
                   out=(74, 90, 33), abajo=None,
                   linea=(181, 189, 181), linea_lejos=(148, 173, 148)),
    'noche':  dict(dentro=(57, 90, 132), lejos=(49, 82, 123),
                   out=(49, 82, 123), abajo=None,
                   linea=(181, 181, 198), linea_lejos=(148, 148, 165),
                   tramado_lejos=(66, 82, 99),
                   tramado_cerca=(74, 90, 107)),
    'montana': dict(dentro=(173, 148, 140), lejos=(173, 148, 140),
                    out=(173, 148, 140), abajo=None,
                    linea=(255, 255, 255), linea_lejos=(255, 255, 255)),
    'playa':  dict(dentro=(239, 231, 165), lejos=(239, 231, 165),
                   out=(239, 231, 165), abajo=None,
                   linea=(156, 140, 99), linea_lejos=(156, 140, 99)),
    'templo': dict(dentro=(123, 57, 41), lejos=(140, 57, 24),
                   out=(90, 57, 24), abajo=(90, 57, 24),
                   linea=(198, 198, 206), linea_lejos=(198, 198, 206)),
    'resort': dict(dentro=(107, 90, 156), lejos=(107, 115, 214),
                   out=(214, 198, 189), abajo=(165, 107, 66),
                   linea=(255, 255, 255), linea_lejos=(255, 255, 255),
                   media=(107, 99, 189)),
    'estadio': dict(dentro=(90, 132, 115), lejos=(107, 156, 132),
                    out=(173, 140, 115), abajo=(231, 165, 132),
                    linea=(255, 255, 255), linea_lejos=(255, 255, 255)),
}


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
    COLORES = COLORES_DE[surf['backdrop']]
    col_in = COLORES['dentro']
    col_lejos = COLORES['lejos']
    col_out = COLORES['out']
    blanco = COLORES['linea']
    blanco_lejos = COLORES['linea_lejos']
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
    ARRIBA = col_out
    ABAJO = COLORES.get('abajo')
    # ABAJO puede ser None: en la pista azul el cesped de cerca LLEGA HASTA EL
    # BORDE INFERIOR de la pantalla. Medido en t00400.png, de y=208 a y=223 la
    # fila es (57,90,132), que es el tono de la pista, no el de fuera. O sea
    # que en esa pista no se ve franja de fuera abajo. En la verde si se ve, y
    # es (173,140,115). Antes se pintaba siempre una franja y por eso el clon
    # metia 19 filas del color equivocado abajo del todo.
    y_far = cam.y_de_z(-BH)
    y_near = cam.y_de_z(BH)
    if y_far > 0:
        pygame.draw.rect(screen, ARRIBA, (0, 0, cam.w, y_far))
    if y_near < cam.h and ABAJO is not None:
        pygame.draw.rect(screen, ABAJO, (0, max(0, y_near), cam.w,
                                         cam.h - max(0, y_near)))
    elif y_near < cam.h:
        pygame.draw.rect(screen, col_in, (0, max(0, y_near), cam.w,
                                          cam.h - max(0, y_near)))

    # grosor de linea proporcional a la ventana (2 px en el original)
    ref = max(1.0, (cam.y_near - cam.y_far) / 158.0)
    lw = max(1, round(2.0 * ref))
    lw_fuerte = max(1, round(3.0 * ref))

    # ---------- 1. relleno de la pista, EN DOS TONOS
    #
    # La mitad lejana va con col_lejos y la cercana con col_in, y el corte esta
    # en la red (z=0), que es donde el original cambia de tono. Antes se
    # rellenaba todo con col_out, que es el color del cesped de ALREDEDOR, y
    # por eso la pista entera salia del color equivocado.
    pygame.draw.polygon(screen, col_lejos,
                        [P(-hw, -BH), P(hw, -BH), P(hw, BH), P(-hw, BH)])
    pygame.draw.polygon(screen, col_in,
                        [P(-hw, 0.0), P(hw, 0.0), P(hw, BH), P(-hw, BH)])

    # ---------- 2. NO hay franjas de cesped segado
    #
    # ANTES LAS HABIA, y eran un error de 15.523 px, el 27% de la imagen. El
    # clon pintaba ocho franjas alternas con un color mezcla de los dos tonos
    # (50,83,124), que no aparece NI UNA VEZ en el original.
    #
    # Barriendo filas del original de lado a lado, la pista es de un color solo:
    #
    #   y=140   57,90,132  57,90,132  57,90,132  74,90,107  57,90,132 ...
    #   y=170   57,90,132  57,90,132  57,90,132  57,90,132  57,90,132 ...
    #   y=190   57,90,132  57,90,132  57,90,132  57,90,132  57,90,132 ...
    #
    # Lo unico que se intercala es (74,90,107) en la mitad cercana y (66,82,99)
    # en la lejana, sueltos y en un patron disperso: es el TRAMADO del juego, no
    # un rayado de la cortadora. Esos dos colores son el 6% de la pista.

    # ---------- 3. la zona de simples NO tiene tono propio
    #
    # Antes se rellenaba con col_in, y el comentario decia que en el original la
    # zona de simples se distingue por el tono del cesped. ES FALSO, y se vio al
    # superponer: barriendo una fila de lado a lado, del x=14 al x=243, la pista
    # es (57,90,132) en todo el ancho, con unos puntos sueltos (74,90,107) que
    # son el tramado del juego. No hay ninguna diferencia entre las calles de
    # dobles y las de simples.
    #
    #   y=140   57,90,132  57,90,132  57,90,132  74,90,107  57,90,132 ...
    #   y=170   57,90,132  57,90,132  57,90,132  57,90,132  57,90,132 ...
    #   y=190   57,90,132  57,90,132  57,90,132  57,90,132  57,90,132 ...
    #
    # El limite de simples lo dibujan las LINEAS, no un cambio de color.

    # ---------- 4. TODAS las lineas, encima de todo, EN DOS TONOS
    #
    # El original dibuja la mitad lejana con un tono de linea y la cercana con
    # otro. Medido (romtools/paletas.py):
    #
    #     lejos   (148, 148, 165)
    #     cerca   (181, 181, 198)
    #
    # Antes se pintaba todo con el tono de cerca, y por eso en la mitad de arriba
    # el clon se veia con lineas mas claras de lo que son.
    #
    # El contorno del trapecio se dibuja en dos trozos, por el lateral de
    # simples (que va de x=31..223 en y=52 a x=16..239 en y=204 en el emulador).
    def linea_2colores(p0, p1):
        """Pinta un segmento con el color de la mitad en la que cae."""
        y0, y1 = p0[1], p1[1]
        y_red = cam.y_de_z(0.0)
        if (y0 < y_red) == (y1 < y_red):
            pygame.draw.line(screen, blanco_lejos if y0 < y_red else blanco,
                             p0, p1, lw)
            return
        # el segmento cruza la red: se parte en el punto de corte
        t = (y_red - y0) / max(1e-6, (y1 - y0))
        corte = (int(p0[0] + (p1[0] - p0[0]) * t), y_red)
        pygame.draw.line(screen, blanco_lejos, p0, corte, lw)
        pygame.draw.line(screen, blanco, corte, p1, lw)

    for s in (-1, 1):
        linea_2colores(P(s * hw, -BH), P(s * hw, BH))
    pygame.draw.line(screen, blanco_lejos, P(-hw, -BH), P(hw, -BH), lw)
    pygame.draw.line(screen, blanco, P(-hw, BH), P(hw, BH), lw)

    # Laterales de simples: la linea interior, que en el original si se ve
    for s in (-1, 1):
        linea_2colores(P(s * sg, -BH), P(s * sg, BH))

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

    # Jueces de linea y de silla (espejo exacto de Godot court_view)
    try:
        px, py = cam.pan_px() if hasattr(cam, 'pan_px') else (int(round(cam.pan_x)), int(round(cam.pan_y)))
        juez_izq = _cargar_sprite_juez(f'juez_izq_{court_key}.png')
        if juez_izq is None:
            juez_izq = _cargar_sprite_juez('juez_izq_noche.png')
        if juez_izq:
            screen.blit(juez_izq, (-73 + px, py))

        juez = _cargar_sprite_juez(f'juez_{court_key}.png')
        if juez is None:
            juez = _cargar_sprite_juez('juez_noche.png')
        if juez:
            screen.blit(juez, (251 + px, 47 + py))
    except Exception:
        pass


def dibujar_red(screen: Surface, cx: int, y: int, w: int, altura_px: float):
    """La red, MEDIDA, no dibujada a ojo.

    ANTES ERA INVENTADA. Se hacia una tela semitransparente gris-azulada con una
    trama, mas una cinta blanca arriba. Al superponer el clon con el frame real
    se ve que no se parece en nada: la red del original es una alternancia de
    DOS COLORES, una fila cada uno, y solo hay 14 filas.

    MEDIDO en m7probe/t00400.png, en la columna 80 de y=103 a y=119:

        y=103   (165,165,165)   el cable
        y=104   ( 74, 82, 49)   \
        y=105   (140,148,255)    |  alternando, UNA FILA cada uno
        y=106   ( 74, 82, 49)    |
        ...                     /
        y=117   (140,148,255)
        y=118   ( 41, 74, 82)   el cierre
        y=119   ( 57, 90,132)   ya es cesped

    Los dos colores de la malla se reparten al 50/50 (42.98% y 42.84%), que es
    lo que hace una alternancia de 14 filas.

    Y el ancho: el original la dibuja entre los POSTES, que estan en x=8 y
    x=245, es decir 237 px, mas ancho que la pista (que ahi mide 202). Antes se
    dibujaba al ancho de la pista. Por eso el poste va aparte, de 3 px, como en
    el original.
    """
    # 14 filas de malla en 256x224. La altura real depende del eje vertical,
    # pero la malla SIEMPRE alterna fila a fila.
    filas = max(6, int(altura_px))
    x0 = cx - w // 2
    A = (74, 82, 49)
    B = (140, 148, 255)
    for j in range(filas):
        pygame.draw.rect(screen, A if j % 2 == 0 else B,
                         (x0, y - filas + j, w, 1))
    # el cable, una fila encima de la malla
    pygame.draw.rect(screen, (165, 165, 165), (x0, y - filas - 1, w, 1))
    # los postes, fuera de la pista
    for s in (-1, 1):
        pygame.draw.rect(screen, (74, 82, 49),
                         (cx + s * w // 2 - 3, y - filas - 1, 3, filas + 1))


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
