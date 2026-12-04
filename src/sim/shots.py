"""
shots.py - LA TABLA DE GOLPES, CON LA FISICA DEL PROTOTIPO.

QUE SE CAMBIO Y POR QUE
=======================
La tabla anterior llevaba `launch_deg`, una elevacion en grados: 3.5 a 7 para
los golpes de fondo y negativos para smash y saque. Medido: con g=9.81 y 4
grados, la pelota sale a 26 m/s y sube 0.17 m. CASI PLANA. Eso no se parece
nada al prototipo, cuya pelota sube 3.66 m.

El prototipo NO usa un angulo: usa una velocidad vertical ABSOLUTA,
constante para todos los golpes del mismo tipo (diag_prototipo.py):

    primer golpe (sin rebote)   vz = 3.5 px/frame
    golpes de fondo             vz = 5.5 px/frame

Y su gravedad es de 0.25 px/frame^2. Mapeando la profundidad de su pista
(540 px = 23.77 m, o sea 22.72 px/m) salen las cifras de m/s, que son las que
van aqui.

LA GRAVEDAD: POR QUE 31.7 Y NO 9.81
===================================
La gravedad del prototipo, mapeada, da 39.6 m/s^2: cuatro veces la terrestre.
Pero a 39.6 la pelota solo alcanza v^2/g = 676/39.6 = 17 m, y el prototipo
golpea a 29-40 m/s, no a 26.

Lo que se traslada no es la gravedad en absoluto sino su PAPEL, que es la
razon sin dimension g*L/v^2. El prototipo tiene 1.116 a su velocidad tipica.
Con la velocidad que se ha MEDIDO en el original (26.1 m/s, con la camara
corregida) y la longitud real de la pista:

    g = 1.116 * v^2 / L = 1.116 * 26.1^2 / 23.77 = 32.0 m/s^2

Eso es lo que se pone. Es 3.26 veces la gravedad terrestre, y es lo que hace
que a 26 m/s y 29 grados la pelota recorra 18 m y llegue a la pista: sin
ello, cualquier elevacion que sirva para pasar la red se va de largo.

COMPROBACION
============
diag_tabla.py simula los 24 golpes en los tres extremos del rango de fuerza y
comprueba que pasan la red y caen dentro. diag_vel.py mide la distribucion de
velocidad y la compara con la del original.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from ..sim.court import NET_HEIGHT

# Los 4 estados de swing que el dispatcher puede pedir
SWING_NORMAL = 0
SWING_SMASH = 1
SWING_SERVE = 2
SWING_KYOUT = 3

# --- la gravedad del juego, del prototipo -----------------------------------
# g*L/v^2 = 1.116 (medido en el prototipo) con L=23.77 y v=26.1 m/s medidos en
# el original con la camara corregida.
G_RATIO_PROTO = 1.116
G_JUEGO = G_RATIO_PROTO * 26.1 ** 2 / 23.77      # ~32.0 m/s^2


@dataclass(frozen=True)
class Shot:
    idx: int              # indice en la tabla del ROM (0..23)
    family: str           # SENSYU, KYOUTUU, VOLLEY(L), L-VOLLEY, H-VOLLEY,
                          # SMASH, SERVICE
    variant: str          # FORE-A, FORE-B, BACK-A, BACK-B, A, B
    forehand: bool
    speed: float          # m/s horizontal, velocidad real en pista
    vz: float             # m/s VERTICAL de salida, no angulo (ver cabecera)
    spin: float           # rad/s inicial (topspin+)
    sweet: float          # 0..1, cuanto esta sobre el centro (1=centro)

    @property
    def launch_deg(self) -> float:
        """Elevacion equivalente, por si somewhere se necesita en grados."""
        vh = max(1.0, self.speed)
        return math.degrees(math.atan2(self.vz, vh))


# LA FISICA DEL PROTOTIPO, PASADA A m/s
# =====================================
# El prototipo fija vz en px/frame. Con 22.72 px/m y 60 fps:
#     vz = px_por_frame * 60 / 22.72
#   primer golpe  3.5 px/frame ->  9.2 m/s
#   fondo         5.5 px/frame -> 14.5 m/s
#
# Las velocidades HORIZONTALES si se miden del original: mediana 26.1 m/s con
# la camara corregida, p25 21.5 y p75 28.6. Por eso las familias de fondo van
# de 21 a 29 y no todas iguales.
FAMILIAS = {
    # velocidad horizontal (m/s) y spin. La vz NO esta aqui: va una a una en
    # VZ_POR_GOLPE, porque hay que resolverla por golpe (ver el comentario de
    # esa tabla).
    #
    # Las velocidades horizontales son las del ORIGINAL, medidas con la camara
    # corregida (romtools/pelota9.py): mediana en planta 26.1 m/s. Estaban un
    # 11% bajas porque el rebote frenaba la horizontal y porque la tabla se
    # afinó cuando la gravedad era la de la Tierra.
    'sensyu':  dict(speed=30.0, spin=20.0),
    'kyoutuu': dict(speed=29.5, spin=32.0),
    'volley':  dict(speed=26.5, spin=26.0),
    'lvolley': dict(speed=23.0, spin=16.0),
    'hvolley': dict(speed=28.5, spin=40.0),
}

# Punto de contacto de cada familia: (distancia a la red, altura).
ORIGEN = {
    'serve':   (12.20, 2.85),
    'smash':   (3.00, 2.30),
    'normal':  (8.50, 1.05),
}


def origen_de(family: str) -> tuple[float, float]:
    return ORIGEN.get(family, ORIGEN['normal'])


# --- smash y saque ----------------------------------------------------------
#
# SMASH: contactado a 2.30 m, a 3.0 m de la red, y tiene que caer dentro de
# pista, o sea a 8.885 m del contacto como mucho. Con la vz del prototipo el
# smash se va de largo, asi que va hacia ABAJO. El valor es el maximo hacia
# abajo que aun deja pasar la red (1.22 m a 3.0 m de distancia) con margen;
# el ajuste fino lo hace el bucle de elevacion de match.py.
#
# SAQUE: el prototipo lanza el saque hacia ARRIBA con vz = 3.5 px/frame
# (9.2 m/s) y salestraight, y cae en 16.9 m, que con el servidor detras de la
# linea de fondo es justo dentro del cuadro de saque. Ese vz se conserva.
VEL_SAQUE = 33.0
VEL_SAQUE_B = 28.5
VZ_SAQUE = 9.2
VEL_SMASH = 37.0
VEL_SMASH_B = 31.5
# El smash va hacia ABAJO, pero poco: a 34 m/s desde 3.0 m de la red y 2.30 m
# de alto, con vz=-16 la pelota llegaba a la red a 0.68 m, o sea POR DEBAJO de
# la cinta de 0.914. Con -5 llega a 1.82 m y cae a 9.3 m del contacto, que son
# 6.3 m pastra la red: dentro y con profundidad de smash.
VZ_SMASH = -5.0
VZ_SMASH_B = -3.5


def _build():
    out = []
    fams = [('SENSYU', 'sensyu'), ('KYOUTUU', 'kyoutuu'),
            ('VOLLEY(L)', 'volley'), ('L-VOLLEY', 'lvolley'),
            ('H-VOLLEY', 'hvolley')]
    # los 4 sub-tipos: (etiqueta, forehand, factor de velocidad, sweet)
    subs = [
        ('FORE-A', True, 1.00, 1.00),
        ('FORE-B', False, 0.94, 0.92),
        ('BACK-A', True, 0.97, 0.96),
        ('BACK-B', False, 0.90, 0.88),
    ]
    i = 0
    for fam, key in fams:
        cfg = FAMILIAS[key]
        for j, (var, fh, sp, sw) in enumerate(subs):
            out.append(Shot(idx=i, family=fam, variant=var, forehand=fh,
                            speed=cfg['speed'] * sp,
                            vz=VZ_POR_GOLPE[i],
                            spin=cfg['spin'] * _SPIN_VAR[j],
                            sweet=sw))
            i += 1
    # SMASH A, SMASH B, SERVICE A, SERVICE B
    out.append(Shot(20, 'SMASH', 'A', True, VEL_SMASH, VZ_POR_GOLPE[20],
                    10.0, 1.00))
    out.append(Shot(21, 'SMASH', 'B', False, VEL_SMASH_B, VZ_POR_GOLPE[21],
                    6.0, 0.94))
    out.append(Shot(22, 'SERVICE', 'A', True, VEL_SAQUE, VZ_POR_GOLPE[22],
                    12.0, 1.00))
    out.append(Shot(23, 'SERVICE', 'B', False, VEL_SAQUE_B, VZ_POR_GOLPE[23],
                    4.0, 0.96))
    return tuple(out)


# La vz de CADA golpe, resuelta una a una con calibra_vz.py.
#
# Antes se multiplicaba la vz de la familia por un factor por variante
# (1.00, 0.88, 1.12, 0.88). Eso ya no vale: al bajar el drag de Cd 0.55 a 0.08
# los golpes llegan un 30% mas lejos, y ademas la vz necesaria depende de la
# velocidad, que cambia por variante. La solucion por variante no sale de un
# factor limpio (medido: 8.62, 9.81, 9.06, 11.01 para SENSYU), asi que cada
# golpe lleva la suya, ya resuelta.
#
# El objetivo de caida de cada familia (calibra_vz.py):
#   SENSYU -9.5, KYOUTUU -9.0, VOLLEY -6.5, L-VOLLEY -4.5, H-VOLLEY -10.2,
#   SMASH -7.5, SERVICE -4.2 (dentro del cuadro de saque, que esta a 6.40)
#
# ------------------------------------------------------------------
# LA ESCALA DEL ROM: 0,75
# ------------------------------------------------------------------
# Esos objetivos NO se sacaron del ROM: se sacaron del prototipo HTML de
# 400x600 de este proyecto (`diag_prototipo.py`), que es lo que dice la
# cabecera de este mismo fichero.  El ROM se puede medir, y dice otra cosa.
# Medido sobre los 2400 frames de m7probe con el MISMO filtro en los dos lados
# (en pantalla, h >= 3,5 px que es el suelo del detector de sombra, y la sombra
# DENTRO de la pista, para excluir la zona de saque donde en el original la
# tapa el propio servidor):
#
#     ORIGINAL   635 frames   mediana 21 px   max 39 px = 2,38 m
#                frames con h >= 40 px:  0
#     REPLICA    1098 frames  mediana 34 px   max 66 px = 4,02 m
#                frames con h >= 40 px:  390
#
# El original NUNCA pasa de 2,38 m en 2400 frames.  La ventana de busqueda de la
# sombra es `y_bot + 100` filas (6,1 m), asi que el techo NO es un artefacto.
#
# Barrido de k sobre `VZ_POR_GOLPE` (romtools/barrido_vz.py):
#
#       k    tabla   mediana  max  h>=40  puntos
#     0,60   58/72      22     52    104     8
#     0,70   69/72      25     52    119     7
#     0,75   72/72      25     52     95     7      <- aqui
#     0,85   72/72      31     79    365     4
#     1,00   72/72      34     66    390     6
#
# 0,75 es el valor mas bajo que conserva los 72/72 de diag_tabla (los 24 golpes
# pasando la red y cayendo en pista con los tres extremos de fuerza); mas abajo
# la tabla se rompe.  O sea que el valor esta en el borde de lo que la tabla
# aguanta, no es una eleccion comoda.
#
# Lo que SIGUE sin cuadrar: los 95 frames que aun quedan a h >= 40 px son TODOS
# el saque, que se contacta a 2,85 m (`ORIGEN['serve']` y el lanzamiento de
# match.py).  Eso se puede bajar a ~2,0 m, pero obliga a recalibrar
# VZ_SAQUE/VZ_SAQUE_B a la vez porque desde mas bajo la pelota ya no pasa la
# red con el angulo crudo de la tabla.  Pendiente y documentado, no tocado.
ESCALA_VZ_ROM = 0.75
VZ_POR_GOLPE = tuple(v * ESCALA_VZ_ROM for v in (
    8.62, 9.81, 9.06, 11.01,      # SENSYU
    8.12, 9.63, 8.73, 10.62,      # KYOUTUU
    7.94, 9.16, 8.28, 10.41,      # VOLLEY(L)
    8.44, 9.96, 9.03, 11.83,      # L-VOLLEY
    9.01, 10.66, 9.67, 12.19,     # H-VOLLEY
    -3.64, -1.56,                 # SMASH A, B
    2.13, 4.49,                   # SERVICE A, B
))

_SPIN_VAR = (1.00, 0.86, 1.12, 0.80)


SHOTS = _build()
assert len(SHOTS) == 24


def shot(idx: int) -> Shot:
    return SHOTS[idx % 24]


# ----------------------------------------------------------------------
# Seleccion del golpe: imita el dispatcher $018D26
# ----------------------------------------------------------------------
def elegir_indice(altura_rel: float, tras_red: bool, diestro: bool,
                  boton: str, en_saque: bool, cerca_red: bool) -> int:
    """Devuelve el indice 0..23 de la tabla del ROM.

    altura_rel   altura de la pelota relativa a la del jugador (m)
    tras_red     el jugador esta en el lado contrario a donde va la pelota
    diestro      True si el golpe es de diestro
    boton        'A' | 'B' | 'X' | 'Y'
    en_saque     estamos en la secuencia de saque
    cerca_red    el jugador esta cerca de la red
    """
    if en_saque:
        if boton in ('A', 'Y'):
            return 22 if not cerca_red else 20
        return 23 if not cerca_red else 21

    if cerca_red and altura_rel > 0.45:
        return 20 if diestro else 21

    if cerca_red:
        return 4 + (0 if diestro else 1)

    if boton == 'X':
        return 16 + (0 if diestro else 1)

    if boton == 'B':
        return 12 + (2 if diestro else 3)

    if altura_rel < -0.30:
        return 16 + (2 if diestro else 3)
    if altura_rel < 0.75:
        return 8 + (2 if diestro else 3) if tras_red else 8 + (0 if diestro else 1)
    return 0 + (2 if diestro else 3) if tras_red else 0 + (0 if diestro else 1)


# ----------------------------------------------------------------------
# Direccion: la cruceta en el instante del contacto (manual: "abajo y
# derecha = esquina 9"). 0 = hacia delante, 1..8 alrededor.
# ----------------------------------------------------------------------
DIRECCIONES = {
    'arriba':    0.0,
    'arriba_der': 0.55,
    'der':      1.05,
    'abajo_der': 1.62,
    'abajo':    math.pi,
    'abajo_izq': 3.72,
    'izq':      5.24,
    'arriba_izq': 5.83,
}


# ----------------------------------------------------------------------
# TABLA ROM DE GOLPES (bank $01): 26 bloques de personaje + slots fijos
# ----------------------------------------------------------------------
# Volcado literal de $01:806B..$01:86B0.  Los 26 bloques de personaje
# empiezan en $806B y miden $37 bytes; justo detras van los 44 slots fijos
# de 4 bytes ($8601..$86B0).  Cada registro es (Spd, byte de Vz, G1, G2):
#
#     Spd     velocidad de profundidad, la usa $B35F con $B2A7/$B277
#     Vz      byte x16; 12 bits con signo (rom_vz)
#     G1/G2   gravedad de subida / bajada, 1/256 px/frame^2
#
# El despacho NO es una tabla de 24 registros por id (correccion a §26.5):
# $B061 tiene 34 destinos y el puntero depende del jugador.  Ver
# rom_puntero() y HALLAZGOS §41.  El clon conserva su tabla calibrada
# GRAVEDADES_ROM; esta es la fuente ROM exacta para el siguiente paso.
ROM_TABLA_BASE = 0x806B
ROM_TABLA_HEX = "b620bb20a01590200105000000260e5ffc29293d010c184921213239211e18381a151d3128201300020b0900010303030100402d0207b09020a015ab209020010300000122115201122838050a203a1e1a192e191013341c141927130b0a0002080700020301010100c02b0508a09720a816b3208e200103000002251056fd282837070b2741211f222f0a051b30271a1a2a0e07130002070801020201010100702d0608c0a815ba20a815ba20010300000323116efc29293a070834381311112e1a140e292a33052c170f0f0002070801040100010100b0250608a0a716b720982093200104000104230d4c03092a3a0a0d293b201b1c362016202e42233e3521191900020608000000000001004028030a9099209d20bc20b3200103000005230d580001264302042c341e16182e2e350934251b1c2e18140b000106070001010100010040290408c08d20ba209420b5200104010006220d54fd20204648fa2b3a1f1a1b2a2c280a2f150f0e291918060001090a00020202010100902b040a809c15ba209f158e200103010007250f76fc2f2f4648ec29381f1720321912143228300a2f1b121205000a060002030003000080240507c0a815b320aa15bf200103000108210d4904181d414cd32529160d0c261e0f13382a1e29261d190700020b0a00010002030100302906097892209e20b7208f2001030100092011560023224348e11d361a14172c2d35082c3033092f1d12160001070800020101010100d0290609a08f20ae209b15bf20010300000a200e53fe22224648f22b2e130a1c2a180f0e2c150c1328180e0e02000b0600000101020101402d070b70b8208e20b520a015010301000b1f0d4945e6283e0b1e243a2014432b14091f2e2611502a1f12140202060601010202020101702b070c88ac20b52094202020000101010c220d5afd24244648e126351913152f2b260d3b1a11302f20141803040b0900010300000100802b05087899209f20bb20a716000000000d220c53fd1e1e4848f22b37150d282b19110d2929230a250903220200070800010101000000802a080a68a715bd20bf209f20000100000e200d4efd1c1c4348de232f170c21242722062b100721221d13080201080700000303020001402b080bb09d20a1209d20b720000301000f210f5338f42c4138fc1c30150f10241810082c05030b2d130d0d0001070601030201000000c02b070a809720a8208d20b42000030001102210491552213e48c0192b130c0c262923083d100b2731140f0f00010b09000102020301004029070b90ab202020962020200000000011220e4dfd1c1c4603063631171111300904312a1a0b22282a260903040b0a00010302020100602b080a889320bc20a7158d2000040100121f124800021b3e1022242e170f12280d0523300704142c160e0f00010a0900030002030000a029070b98972020209320202000000000131f0b46051d1e3c1a36242a1a1010250e05232407030b2a130c0d0001070600000100010001602b0a1058ac20b52094203200000101000c220d4bfe1b1b3a48bc182e150f102c0b051e2e1a0e212620111303040b0900030201010100902b060a90ac20b52094203300000101000c250e50fd201b3801021e34151212300b061932140d1a2b1e121303040b0900030202020100a0300609b8af202020af2020200000000014250d50fd20183801021d3e19181924110712391b161722181006000206070002000003010070300609c0a7162020a520202001040000153f1348001c173a48bc173d221e1e290a041a31241818281007180201090a0101030103010002290720c0922020208e20202000010000161f1c3a051814321a2d17244a23241933101021391919133f0f0e0202080800040300000000e02b1409df66207920662079200105000117150e5ffd21183007061e3203020e20170a0b43202121145a2e05010006080000020303010000250000df3d2634143122191c3a1a19192d281b1c2d1f152b3030404000000000000000002d312d282d3038380000000000000000431016204a0303384d0102345500011860fe19192b1c161e32060515350606353a0606343c05053428180e0e24200e1f1e39141f1e310e3f223412342538172c1a340d331e3612271a3b1120223a143f4d02252560fc222272fc2b2b79fc36364d02262656ff232360ff2b2b6aff333360fb252590fb3d3d98fb4141affb4b4b"


def rom_byte(addr: int) -> int:
    """Byte de la ROM en $01:addr dentro del volcado; 0 fuera."""
    i = (addr - ROM_TABLA_BASE) * 2
    if i < 0 or i + 2 > len(ROM_TABLA_HEX):
        return 0
    return int(ROM_TABLA_HEX[i:i + 2], 16)


def rom_registro(addr: int) -> tuple[int, int, int, int]:
    """Los 4 bytes (Spd, Vz, G1, G2) que hay en $01:addr."""
    return (rom_byte(addr), rom_byte(addr + 1),
            rom_byte(addr + 2), rom_byte(addr + 3))


# Los 26 bloques de personaje miden $37 bytes y empiezan en $806B.  El ROM
# sortea un bloque 0..19 por jugador y punto ($0110), no lo fija por
# personaje; para el clon se usa un bloque estable 0..19 por personaje
# (fallback reproducible, ver HALLAZGOS §41.5).
ROM_BLOQUE_TAM = 0x37
ROM_BLOQUES_JUGABLES = 20


def rom_bloque_para_personaje(char_idx: int) -> int:
    """Bloque estable de fallback para un personaje 0..19."""
    i = (char_idx % ROM_BLOQUES_JUGABLES + ROM_BLOQUES_JUGABLES) \
        % ROM_BLOQUES_JUGABLES
    return ROM_TABLA_BASE + ROM_BLOQUE_TAM * i


def rom_vz(b1: int) -> int:
    """Vz del registro ROM: byte x16, 12 bits con signo."""
    v = (b1 << 4) & 0x0FFF
    return v - 0x1000 if v & 0x0800 else v


def rom_puntero(idx: int, altura: int = 0, py: int = 0,
                bloque: int = ROM_TABLA_BASE,
                off78: int = 0, off7a: int = 0, off7c: int = 0,
                off7e: int = 0, off80: int = 0, flag1088: int = 0) -> int:
    """Puntero que devuelve el despacho $B061 para el indice de tabla idx.

    idx       $10B8,Y / 2 (0..33); el clon usa 0..23
    altura    $1433 (para el gate de volea, >= $0E)
    py        $102F,Y (para el gate de smash/saque, [$CC,$12C))
    bloque    $1074,Y (bloque de personaje; 26 bloques de $37 bytes)
    off78..   $1078/$107A/$107C/$107E/$1080,Y (offsets por jugador)
    flag1088  $1088,Y (gate del destino 30)

    Validado contra los 98 impactos de sonda_tabla_golpes: 98/98.
    """
    idx %= 34
    if idx <= 3:
        return (bloque + (0x17, 0x1B, 0x1F, 0x23)[idx]) & 0xFFFF
    if idx <= 7:
        return 0x8601 + 4 * (idx - 4)
    if idx <= 19:
        r4 = (idx - 8) % 4
        if r4 in (0, 2):
            return (0x8631 + off7a) & 0xFFFF
        if altura >= 0x0E:
            return (0x8645 + off7a) & 0xFFFF
        return ((0x8611 if r4 == 1 else 0x8621) + off78) & 0xFFFF
    if idx <= 21:
        if 0xCC <= py < 0x12C:
            return 0x8605
        return (bloque + 0x1B) & 0xFFFF
    if idx <= 23:
        if 0xCC <= py < 0x12C:
            return 0x860D
        return (bloque + 0x23) & 0xFFFF
    if idx in (24, 26):
        return 0x8659
    if idx in (25, 27):
        return 0x865D
    if idx == 28:
        return (0x8661 + off7c) & 0xFFFF
    if idx == 29:
        return (0x8671 + off7c) & 0xFFFF
    if idx == 30:
        if ((flag1088 - 8) & 0xFFFF) < 4:
            return (0x86A1 + off80) & 0xFFFF
        return (0x8681 + off7e) & 0xFFFF
    if idx == 31:
        return (0x8691 + off7e) & 0xFFFF
    if idx == 32:
        return (bloque + 0x0F) & 0xFFFF
    return (bloque + 0x13) & 0xFFFF


def rom_params(idx: int, **estado) -> tuple[int, int, int, int]:
    """(Spd, Vz, G1, G2) reales del golpe idx con el estado del jugador.

    Sin estado solo es exacto para los ids fijos 4..7, 24..27 y 31; para
    los demas hace falta pasar bloque/altura/py/offsets (ver rom_puntero).
    El bloque por defecto es el 0 ($806B), un fallback neutral; el bloque
    real de un personaje se elige con rom_bloque_para_personaje().
    """
    spd, b1, g1, g2 = rom_registro(rom_puntero(idx, **estado))
    return spd, rom_vz(b1), g1, g2


def _rom_redondeo(n: int, d: int) -> int:
    """$808CDF: cociente, +1 si el resto >= d>>1."""
    d &= 0xFF
    if d == 0:
        return 0
    q, r = divmod(n & 0xFFFF, d)
    return (q + (1 if r >= (d >> 1) else 0)) & 0xFFFF


def _rom_raiz(n: int) -> int:
    """$808D73: floor(sqrt(n)) + 1."""
    return math.isqrt(n & 0xFFFF) + 1


def rom_t(vz: int, g1: int, g2: int, z: int) -> int:
    """T de $B553, exacto (396/396 impactos de la sonda).

    vz  velocidad vertical (1/256 px/frame, 16 bits con signo)
    g1  gravedad de subida (byte)
    g2  gravedad de bajada (byte)
    z   altura del contacto (1/256 px)
    """
    vz &= 0xFFFF
    g1 &= 0xFF
    g2 &= 0xFF
    z &= 0xFFFF
    if not (vz & 0x8000):
        t1 = _rom_redondeo(vz, g1)
        a = (t1 - 1) & 0xFF
        half = (vz >> 1) & 0xFFFF
        # $808B65 trabaja en 8 bits: solo el byte bajo de half.  El byte
        # alto del producto parcial queda en B y es lo que se suma a z.
        p1 = (a * (half & 0xFF)) & 0xFFFF
        alto = p1 & 0xFF00
        w = (z + alto) & 0xFFFF
        n = (w * ((g2 << 3) & 0xFFFF) + g2 * g2) & 0xFFFFFFFF
        s = _rom_raiz((n >> 8) & 0xFFFF)
        v = ((((s << 4) & 0xFFFF) - g2 - 1) & 0xFFFF) >> 1
        return (t1 + _rom_redondeo(v, g2)) & 0xFFFF
    prod = (z * ((g1 << 3) & 0xFFFF)) & 0xFFFFFFFF
    avz = (-vz) & 0xFFFF
    x = (avz * 2 + g1) & 0xFFFF
    n = (prod + x * x) & 0xFFFFFFFF
    s = _rom_raiz((n >> 8) & 0xFFFF)
    v = ((((s << 4) & 0xFFFF) - x - 1) & 0xFFFF) >> 1
    return _rom_redondeo(v, g1)


def rom_vx(dx: int, t: int, slot_x: int | None = None,
           d2: int = 0x2000) -> int:
    """Vx del apuntado ($B49E..$B50B).

    dx      target - pelota, en px (16 bits con signo)
    t       divisor T de $B553
    slot_x  $14B8 (2*id); si esta en [0x10,0x28) se limita a +-0x300
    d2      $10D2,Y; si es < 0x1000 se escala por (d2>>4)>>8
    """
    if t <= 0:
        return 0
    vx = (abs(dx) * 256) // t
    if slot_x is not None and 0x10 <= slot_x < 0x28:
        vx = min(vx, 0x300)
    if d2 < 0x1000:
        vx = (vx * (d2 >> 4)) >> 8
    return -vx if dx < 0 else vx
