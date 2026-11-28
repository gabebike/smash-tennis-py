"""
court.py - Geometria de la pista y superficies.

Medidas reales de tenis (ITA/IPU): el manual japones de Family Tennis usa
las oficiales, y el Render usa la perspectiva que se ve en las capturas del
emulador: jugador abajo, net horizontal, pista en trapecio.

Sistema de coordenadas de simulacion (metros, origen en el centro de la red):
    x  lateral   (-ancho/2 .. +ancho/2)
    z  profundidad (-largo/2 .. +largo/2), +z hacia el jugador de abajo
    y  altura de la pelota, 0 = suelo
"""

from __future__ import annotations

import math

# --- medidas oficiales ------------------------------------------------------
SERVICE_LINE = 6.40          # m desde la red hasta la linea de servicio
BASELINE_HALF = 11.885       # m desde la red hasta la linea de fondo
SINGLES_HALF_W = 4.115       # m semiancho simples
DOUBLES_HALF_W = 5.485       # m semiancho dobles
NET_HEIGHT = 0.914           # m en el centro
NET_POST_H = 1.07
ALLEY_W = 1.372             # m de calle
COURT_LEN = BASELINE_HALF * 2
COURT_W_DBL = DOUBLES_HALF_W * 2
COURT_W_SGL = SINGLES_HALF_W * 2


# --- gravedad del juego ------------------------------------------------------
#
# NO es la de la Tierra. Viene del prototipo, que funciona bien, y lo que se
# traslada es la RAZON sin dimension g*L/v^2, que es la que define como cae la
# pelota respecto a como avanza. El prototipo tiene 1.116; con la velocidad
# medida en el original (26.1 m/s con la camara corregida, romtools/pelota9.py)
# y la longitud real de la pista:
#
#     g = 1.116 * 26.1^2 / 23.77 = 32.0 m/s^2
#
# Con g = 9.81 la pelota sale casi plana y no hay elevacion que la haga entrar
# en pista sin globos. Con 32 cae deprisa, y por eso 29 grados dan 18 m, que es
# justo lo que hace el prototipo. Ver la cabecera de shots.py.
G_TIERRA = 9.81
G_JUEGO = 32.0

# rebote vertical del prototipo
RESTITUCION_PROTO = 0.60


class Surface:
    """Parametros de una superficie. Los valores son estimados a partir de lo
    que documenta el manual europeo; se ajustaran con pruebas de juego.

    restitution  coeficiente de rebote vertical
    friction     perdida de velocidad tangencial en el rebote
    drag         rozamiento del aire (multiplica la velocidad)
    spin_gain    cuanto se conserva el spin en el rebote
    speed_mul    factor global de velocidad al golpear
    """

    def __init__(self, name, restitution, friction, drag, spin_gain,
                 speed_mul, bounce_vis, bounce_height):
        self.name = name
        self.restitution = restitution
        self.friction = friction
        self.drag = drag
        self.spin_gain = spin_gain
        self.speed_mul = speed_mul
        self.bounce_vis = bounce_vis
        self.bounce_height = bounce_height


# Manual europeo, verbatim:
#  NAMCO GRASS  : "El globo rebotara de forma baja"
#  NAMCO HARD   : "pista estandar con pocas peculiaridades"
#  NAMCO CLAY   : "La velocidad al rebotar se reduce... masPronunciado
#                 cuando la pelota se golpea suavemente"
# Valores exactos extraídos de la ROM SNES ($01:4477, $01:4568, $01:4617 y WRAM $0166/$0168):
# Fricción horizontal: factor de 8 bits / 256
# Restitución vertical: factor de 8 bits / 256
SURFACES = {
    'hard': Surface('DURA', 171.0 / 256.0, 204.0 / 256.0, 0.9965, 0.72, 1.00, (36, 8), 1.00),
    'clay': Surface('TIERRA', 166.0 / 256.0, 212.0 / 256.0, 0.9972, 0.80, 0.90, (30, 6), 0.86),
    'grass': Surface('CESped', 179.0 / 256.0, 207.0 / 256.0, 0.9975, 0.78, 0.94, (34, 5), 0.90),
}

# Las 9 pistas del original. Solo 3 son "reales" (namco); las otras 6 son
# escenarios con gag (gato del santuario, alpinista de la montaña...).
COURTS = [
    dict(key='hard',  surface='hard',  backdrop='dura',   gimmick=None),
    dict(key='clay',  surface='clay',  backdrop='tierra', gimmick=None),
    dict(key='grass', surface='grass', backdrop='cesped', gimmick=None),
    dict(key='night', surface='hard',  backdrop='noche',  gimmick=None),
    dict(key='mountain', surface='hard', backdrop='montana', gimmick='alpinista'),
    dict(key='beach', surface='grass', backdrop='playa',  gimmick='oleaje'),
    dict(key='temple', surface='clay',  backdrop='templo', gimmick='gato'),
    dict(key='resort', surface='grass', backdrop='resort', gimmick=None),
    dict(key='stadium', surface='clay', backdrop='estadio', gimmick='niebla'),
]


def half_width(doubles: bool) -> float:
    return DOUBLES_HALF_W if doubles else SINGLES_HALF_W


def in_bounds(x: float, z: float, doubles: bool) -> bool:
    hw = half_width(doubles)
    return abs(x) <= hw and abs(z) <= BASELINE_HALF


def in_service_box(x: float, z: float, doubles: bool, near_side: bool) -> bool:
    """Zona de saque: lado de la red, entre la linea de servicio y la red."""
    hw = half_width(doubles)
    lado = z if near_side else -z
    return abs(x) <= hw and 0.0 <= lado <= SERVICE_LINE


def service_center(near_side: bool, doubles: bool) -> tuple[float, float]:
    """Posicion de saque del servidor: DETRAS de la linea de fondo.

    Antes estaba en la linea de servicio (SERVICE_LINE*0.92 = 5.89 m), que es
    donde CAE la pelota, no donde golpea el servidor. El tenis manda sacar
    detras de la linea de fondo, y ademas lo exige la fisica: con el saque
    medido en el original (~40 m/s) el alcance es 18.8 m, y desde 5.89 m eso
    cae 13 m mas alla de la linea de fondo, siempre fuera. Desde detras de la
    linea de fondo cae dentro del cuadro de saque, que esta a 6.40 m de la
    red.
    """
    hw = half_width(doubles)
    lado = 1.0 if near_side else -1.0
    return (hw * 0.32, lado * (BASELINE_HALF + 0.35))


def net_top_at(x: float) -> float:
    """Altura de la red en funcion de x: cae ligeramente hacia los postes."""
    hw = DOUBLES_HALF_W
    if abs(x) >= hw:
        return NET_POST_H
    t = (abs(x) / hw) ** 2
    return NET_HEIGHT + (NET_POST_H - NET_HEIGHT) * t


def depth_to_screen(z: float, near_offset: float = 5.2) -> float:
    """Proyeccion simple para el render: perspectiva falsa en el eje z."""
    d = z + near_offset
    if d <= 0.5:
        d = 0.5
    return d


# --- mapas de colision 64x64 del ROM ($7E:9000, $80:F685..F6E2) -------------
TERRAIN_RLE_RESORT = "FF0FFF0FFF0F7D0F060C051102080A1107080111010C010E01110308010F04080111010C010E011107080A11010F060C051102080A1107080111020F011108080111020F011107080B11060C051102080A11070804110808041107080B11060C051102080A111E080B11060C051102080A111E080B11060C011139080111050C011139080111050C01110E08220009080111050C01110E08220009080111050C01110E08220009080211040C01110E0822000A080111040C01110E0822000A080111040C01110D08240009080111040C01110D08240009080211030C01110D0824000A080111030C01110D0824000A080111030C060F080824000A080111030C060D080924000A090211020C01110C0926000A090111020C01110C0926000A090111020C01110C0926000A090111020C01110C0926000A090211010C01110C0926000B090111010C01110C0926000B090111010C01110C0926000B0903110B0928000B0902110B0928000B0902110B0928000B0902110B0928000B0902113E0902113E0902113E0902113E0902113E0902113E0902113E0902113E0902113E0902113E0902113E0902113E0902113E09FF11FF110311"
TERRAIN_RLE_ESTADIO = "FF0FFF0FFF0F830F0111020F0111040F021122080211040F0311020F0611030B0A1122081111010C020B01113C08010C010802113E0802113E0802113E0802113E0802110E0822000E0802110E0822000E0802110E0822000E0802110E0822000E0802110E0822000E0802110D0824000D0802110D0824000D0802110D0824000D0802110D0824000D080111060F080824000808060F060D080924000809060D01110C0926000C0902110C0926000C0902110C0926000C0902110C0926000C0902110C0926000C0902110C0926000C0902110C0926000C0902110B0928000B0902110B0928000B0902110B0928000B0902110B0928000B0902113E0902113E0902113E0902113E0902113E0902113E0902113E09FF110211FF0BFF0B820B"
TERRAIN_RLE_TEMPLO = "0E0B0308010C1C0F010E0308050B0108040F120B0308010C1C0B010E0308050B0108040F120B0208010C1E0B010E0208050B0108040F110B0308010C1E0B010E0208060B0408110B0308010C1E0B010E0208060B04080A0B0208050B0308010C1E0B010E0208060B04080A0B0208050B0308010C1E0B010E0208060B0108010C060D060B0A08010C1E0B010E0908010C060F060B0A08010C1E0B010E0908070F060B0A08010C1E0B010E0D08030F060B0A08010F1E0B010F1008060B0208020B0608010F0315010F0315010F0315010C060F010E0315010F0315010F0315010F0608020B0808060B0208020B0608010F0308010F0308010F0308010C060F010E0308010F0308010F0308010F0608020B0808060B0208020B1208010C060F010E1208020B0808060B0208010F010E1208010F0615010F1208010C010F0808060B0211010F010E2C11010C010F0811060B04112C080311070D060B01112F080A11060B01112F080211080A060D04112C080211080A070D010E02112C080311070A070F010E0211050822000508021101120111060A080F02110508220005080411060A040F0611050822000508021101120111060A061109082200050802110112070A0F082200050802110112070A030804110708240005080411040A04080111020B01110708240007080111020B011106080111020B01110708240007080111020B011106080111020B01110708240007080111020B011106080111020D01110708240007080111020D0111030803090111010C010E01110709240007090111010C010E01110609041106092600060904111009260010090511050926000509051106090111030B01110509260005090111030B011106090111030B01110509260005090111030B011106090111030B01110509260005090111030B011106090111030B01110509260005090111030B011106090111030B01110409280004090111030B011106090111030D01110409280004090111030D011106090111010C010F010E01110409280004090111010C010F010E01110609051104092800040905110309020B01113A090111040B01113A090111040B01113A090111020B010D010E01113A090111010C010D010F010E01113A090111010C010F03113A0906113D0908130111370909112D090A11070A02112C0902110913080A02112B090B11070A03112A090211100A01130114021129090311100A01142D1101120114100A011301142D11011202130F0A01142E11011203130D0A01142F110913050A0113011439110613BA11"
TERRAIN_RLE_PLAYA = "FF10FF100A10020F0A10020F0A10020F0A10020F0A10020F0810040F0610020F0210040F0610040F0610020F0210040F0610040F0610020FFF10431001113E0802113E0802113E0802113E0802113E0802113E0802110E0822000E0802110E0822000E0802110E0822000E0802110E0822000E0802110E0822000E0802110D0824000D0802110208051106082400060805110208021102080111020D010E01110608240006080111010C020D01110208021102080111020F010E01110608240006080111010C020F011102080211020805110608240006080511020802110D0924000D0902110C0926000C0902110C0926000C0902110C0926000C0902110C0926000C0902110C0926000C0902110C0926000C0902110C0926000C0902110B0928000B0902110B0928000B0902110B0928000B0902110B0928000B0902113E0902113E09071134090811020D010E011134090111010C020D0411020F010E011134090111010C020F0811340907113E0902113E0902113E0902113E0902113E09FF11FF118311"
TERRAIN_RLE_MONTANA = "FF16FF16FF16FF16511622111C160211220805111616011129080111151601112A0801111416011104082200040801111416011104082200040801111316011105082200040801111316011105082200050801111216011105082200050801111116021104082400050801111016021104082400050801111016021104082400050801111016011105082400050801110F16011106082400060801110E16011106092400060901110E16011105092600050901110D16021105092600050901110D16021105092600050901110D16011106092600060901110C16011106092600060901110C16011106092600060901110B16011107092600070901110A16011106092800060901110A16011106092800060901110A16011106092800060901110A16011106092800060901110A1601113409011109160111350901110916011136090111081601113609011108160111360901110816011136090111071639110716021702190A1702190A1702190A1702190A170219061706160217021801170319061702180117031806170218011703190617021801170319031803170218011703190217061605170318031905170119031803190517011903180319051701190318031905170119031802190616021906170318031902170118061703190217011806170319021701180617031902170118031702180616021809170318091703180917031809170318081706163A1706163A1706163A1706163A1706163A1705163C170216C017"
TERRAIN_RLE_STD = "FF0FFF0FFF0F830F0E0E010F010E071106080111040F011106080711010C010F0E0C0D0E010F010E08110608061106080811010C010F0D0C0C0E010F010E2408010C010F0C0C0B0E010F010E2608010C010F0B0C0C0E28080C0C0C0E28080C0C0C0E28080C0C0C0E0308220003080C0C0B0E0408220004080B0C0B0E0408220004080B0C0B0E0408220004080B0C0B0E0408220004080B0C0A0E0408240004080A0C0A0E0408240004080A0C0A0E0408240004080A0C0A0E0408240004080A0C090E050824000508090C090E050924000509090C090E040926000409090C090E040926000409090C080E050926000509080C080E050926000509080C080E050926000509080C080E050926000509080C070E060926000609070C070E050928000509070C070E050928000509070C070E050928000509070C060E060928000609060C060E3409060C060E3409060C060E3409060C050E3609050C050E3609050C050E3609050C050E3609050C040E3809040C040E3809040C040E3809040C040E3809040C030E3A0B030C030E3A0B030C030E3A0B030C030E3A0B030C020E3C0B020C020E3C0B020C020E3C0B020CC00D"

_terrain_cache: dict[str, bytes] = {}
_terrain_u_red = 111.23
_terrain_c_vert = 81344.0
_terrain_y_horiz = -613.8
_terrain_h_cam = (81344.0 / 111.23) / (15.0 / 0.914)


def _clave_mapa_terreno(court_key: str) -> str:
    if court_key in ('resort', 'stadium', 'estadio', 'temple', 'templo', 'beach', 'playa', 'mountain', 'montana'):
        if court_key == 'stadium':
            return 'estadio'
        if court_key == 'temple':
            return 'templo'
        if court_key == 'beach':
            return 'playa'
        if court_key == 'mountain':
            return 'montana'
        return court_key
    if court_key in ('hard', 'clay', 'grass', 'night', 'dura', 'tierra', 'cesped', 'noche'):
        return 'std'
    return ''


def _mapa_terreno(court_key: str) -> bytes | None:
    mk = _clave_mapa_terreno(court_key)
    if not mk:
        return None
    cached = _terrain_cache.get(mk)
    if cached is not None:
        return cached
    rle_by_key = {
        'resort': TERRAIN_RLE_RESORT,
        'estadio': TERRAIN_RLE_ESTADIO,
        'templo': TERRAIN_RLE_TEMPLO,
        'playa': TERRAIN_RLE_PLAYA,
        'montana': TERRAIN_RLE_MONTANA,
        'std': TERRAIN_RLE_STD,
    }
    rle = rle_by_key.get(mk)
    if not rle:
        return None
    buf = bytearray()
    for i in range(0, len(rle), 4):
        cnt = int(rle[i:i + 2], 16)
        tid = int(rle[i + 2:i + 4], 16)
        buf.extend([tid] * cnt)
    out = bytes(buf)
    _terrain_cache[mk] = out
    return out


def mundo_512_desde_xzy(x: float, y: float, z: float) -> tuple[float, float, float, float]:
    """Proyecta coordenadas simuladas (x, y_alt, z) al mundo SNES 512x512 -> (wx, wy, scr_wy, k_v)."""
    denom = max(20.0, _terrain_u_red - z)
    y_ref = _terrain_y_horiz + _terrain_c_vert / denom
    sep = 181.2 + 0.2078 * y_ref
    wx = 254.5 + x * (sep / 8.23)
    wy = y_ref + 129.0
    k_v = (y_ref - _terrain_y_horiz) / _terrain_h_cam
    scr_wy = wy - y * k_v
    return wx, wy, scr_wy, k_v


def terreno_en_512(court_key: str, wx: float, wy: float) -> int:
    """Devuelve el byte de terreno ROM ($7E:9000, 64x64 celdas 8x8 px), o 0x11 si sale del mapa."""
    m = _mapa_terreno(court_key)
    if m is None:
        return 0
    if wx < 0.0 or wx >= 512.0 or wy < 0.0 or wy >= 512.0:
        return 0x11
    tx = int(wx) >> 3
    ty = int(wy) >> 3
    return m[(ty << 6) | tx]


def terreno_en_xz(court_key: str, x: float, z: float) -> int:
    wx, wy, _, _ = mundo_512_desde_xzy(x, 0.0, z)
    return terreno_en_512(court_key, wx, wy)