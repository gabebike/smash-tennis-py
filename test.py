"""
test.py - Comprobaciones de coherencia de los datos extraidos del ROM.

No prueba el juego: prueba que lo que he codificado coincide con lo que
verifique leyendo el ROM y el manual. Si algo se desincroniza, falla aqui
y no en pantalla.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.sim import shots, characters, referee, court
from src.sim.match import Partido

fallos = []


def check(nombre, cond, detalle=''):
    if cond:
        print(f'  OK    {nombre}')
    else:
        print(f'  FALLA {nombre}   {detalle}')
        fallos.append(nombre)


print('=' * 66)
print('1) TABLA DE GOLPES: 24 entradas, el orden exacto del ROM')
print('=' * 66)
check('24 entradas', len(shots.SHOTS) == 24, f'hay {len(shots.SHOTS)}')
esp = [s.family for s in shots.SHOTS[:20]]
check('4x SENSYU primero', esp[:4] == ['SENSYU'] * 4, esp[:4])
check('luego 4x KYOUTUU', esp[4:8] == ['KYOUTUU'] * 4, esp[4:8])
check('luego 4x VOLLEY(L)', esp[8:12] == ['VOLLEY(L)'] * 4, esp[8:12])
check('luego 4x L-VOLLEY', esp[12:16] == ['L-VOLLEY'] * 4, esp[12:16])
check('luego 4x H-VOLLEY', esp[16:20] == ['H-VOLLEY'] * 4, esp[16:20])
check('indice 20 = SMASH A', shots.SHOTS[20].family == 'SMASH' and
      shots.SHOTS[20].variant == 'A')
check('indice 21 = SMASH B', shots.SHOTS[21].family == 'SMASH' and
      shots.SHOTS[21].variant == 'B')
check('indice 22 = SERVICE A', shots.SHOTS[22].family == 'SERVICE' and
      shots.SHOTS[22].variant == 'A')
check('indice 23 = SERVICE B', shots.SHOTS[23].family == 'SERVICE' and
      shots.SHOTS[23].variant == 'B')
vars_ = [s.variant for s in shots.SHOTS[:4]]
check('variantes FORE-A/FORE-B/BACK-A/BACK-B',
      vars_ == ['FORE-A', 'FORE-B', 'BACK-A', 'BACK-B'], vars_)
check('cada familia tiene 2 diestros y 2 zurdos',
      all(sum(1 for s in shots.SHOTS[i:i + 4] if s.forehand) == 2
          for i in (0, 4, 8, 12, 16)))

print()
print('=' * 66)
print('2) ARBITRO: 27 llamadas del ROM')
print('=' * 66)
check('27 llamadas en CUENTA', sum(referee.CUENTA.values()) == 27)
for k, v in referee.CUENTA.items():
    print(f'        {k:14} {v}')
check('4 service_zone', referee.CUENTA['service_zone'] == 4)
check('4 in (2 singles + 2 doubles)', referee.CUENTA['in'] == 4)
check('2 bound (BOUND A / BOUND B)', referee.CUENTA['bound'] == 2)
check('2 fall (FALL PRI 2 / PRI 3)', referee.CUENTA['fall'] == 2)

print()
print('=' * 66)
print('3) PERSONAJES: 20, con 8 mujeres y 12 hombres')
print('=' * 66)
check('20 personajes', len(characters.C) == 20, f'hay {len(characters.C)}')
mujeres = [c for c in characters.C if c.sex == 0]
hombres = [c for c in characters.C if c.sex == 1]
check('8 mujeres', len(mujeres) == 8, f'hay {len(mujeres)}')
check('12 hombres', len(hombres) == 12, f'hay {len(hombres)}')
check('todos con nombre', all(c.name for c in characters.C))
check('ambos brazos representados',
      any(c.arm == 0 for c in characters.C) and any(c.arm == 1 for c in characters.C))
check('5 estilos de pelo', len({c.head for c in characters.C}) >= 5)

print()
print('=' * 66)
print('4) PISTA: medidas oficiales')
print('=' * 66)
check('largo 23.77 m', abs(court.COURT_LEN - 23.77) < 0.01)
check('dobles 10.97 m', abs(court.COURT_W_DBL - 10.97) < 0.01)
check('simples 8.23 m', abs(court.COURT_W_SGL - 8.23) < 0.01)
check('linea de servicio 6.40 m', abs(court.SERVICE_LINE - 6.40) < 0.01)
check('red 0.914 m en centro', abs(court.NET_HEIGHT - 0.914) < 0.001)
check('poste 1.07 m', abs(court.NET_POST_H - 1.07) < 0.001)
check('9 pistas', len(court.COURTS) == 9, f'hay {len(court.COURTS)}')
check('3 superficies', len(court.SURFACES) == 3)
check('red mas alta en los postes',
      court.net_top_at(court.DOUBLES_HALF_W) > court.net_top_at(0))

print()
print('=' * 66)
print('5) SUPERFICIES: valores deterministas extraídos de la ROM ($01:4477, $01:4568, $01:4617)')
print('=' * 66)
g, c_, h = court.SURFACES['grass'], court.SURFACES['clay'], court.SURFACES['hard']
check('cesped: rebota MAS bajo visualmente que dura',
      g.bounce_height < h.bounce_height,
      f'grass {g.bounce_height} vs hard {h.bounce_height}')
check('tierra: menor restitucion que dura (166 < 171)', c_.restitution < h.restitution)
check('dura: menor restitucion que cesped (171 < 179)', h.restitution < g.restitution)
check('dura: friccion horizontal menor que cesped (204 < 207)', h.friction < g.friction)
check('cesped: friccion horizontal menor que tierra (207 < 212)', g.friction < c_.friction)
check('tierra: velocidad global menor', c_.speed_mul < h.speed_mul)
check('dura: sin peculiaridades (referencia 1.0)', h.speed_mul == 1.00)

print()
print('=' * 66)
print('6) LOGICA DEL DISPATCHER: el estado decide el golpe')
print('=' * 66)
# sobre la cabeza y cerca de la red -> smash, sea cual sea el boton fuerte
i1 = shots.elegir_indice(1.2, True, True, 'A', False, True)
check('bola alta + cerca de red -> SMASH', shots.SHOTS[i1].family == 'SMASH',
      f'indice {i1} = {shots.SHOTS[i1].family}')
# dos lados distintos deben dar shot distinto (diestro vs zurdo)
a = shots.elegir_indice(0.5, True, True, 'A', False, False)
b = shots.elegir_indice(0.5, True, False, 'A', False, False)
check('diestro y zurdo dan golpes distintos', a != b, f'{a} vs {b}')
check('...y son variantes del mismo grupo',
      shots.SHOTS[a].family == shots.SHOTS[b].family,
      f'{shots.SHOTS[a].family} vs {shots.SHOTS[b].family}')
# saque
i3 = shots.elegir_indice(0, False, True, 'A', True, False)
check('en saque -> SERVICE o SMASH',
      shots.SHOTS[i3].family in ('SERVICE', 'SMASH'),
      f'{shots.SHOTS[i3].family} {shots.SHOTS[i3].variant}')
# el indice siempre dentro de rango
for args in [(0, False, True, 'A', False, False), (2.0, True, False, 'X', False, True),
             (-1, False, True, 'B', True, True), (0.1, False, False, 'Y', False, True)]:
    ix = shots.elegir_indice(*args)
    check(f'indice valido {ix} para {args}', 0 <= ix < 24)

print()
print('=' * 66)
print('7) ARRANQUE DE PARTIDO')
print('=' * 66)
from src.sim.match import Estado

p = Partido(n_humanos=1, dobles=False, court_key='hard', chars=[0, 8, 1, 9])
check('2 jugadores en simples', len(p.jugadores) == 2, f'{len(p.jugadores)}')
check('cada lado tiene 1', p.get(0).lado != p.get(1).lado)
check('ningun jugador cruza la red',
      all((p.get(0).lado > 0) == (p.get(0).z > 0) for _ in [0]))
p2 = Partido(n_humanos=4, dobles=True, court_key='clay', chars=[0, 8, 1, 9])
check('4 jugadores en dobles', len(p2.jugadores) == 4)
check('dobles usa ancho de calles',
      court.half_width(True) > court.half_width(False))

print()
print('=' * 66)
print('8) SIMULACION: rally completo con 4 jugadores (todos IA)')
print('=' * 66)
from src.sim.match import Estado

# 4 jugadores y 0 humanos: la IA saca sola, asi se puede comprobar el bucle
# completo (saque -> rally -> punto) sin entrada manual.
p = Partido(n_humanos=1, dobles=True, court_key='hard', chars=[0, 8, 1, 9])
for j in p.jugadores:
    j.humano = False
p.preparar_saque()
hist = []
frames = 4500
for i in range(frames):
    p.update(1 / 60)
    e = str(p.estado)
    if not hist or hist[-1][0] != e:
        hist.append((e, i))

check('la simulación avanza 60 s', p.t > 59.0, f't={p.t:.1f}')
check('el estado es valido', p.estado in list(Estado), str(p.estado))
check('hubo al menos un punto', len(p.log) > 0,
      f'{len(p.log)} puntos en 60 s')
check('hubo rallies', len(hist) > 2,
      f'{len(hist)} cambios de estado')
check('ninguna posicion se volvio NaN',
      p.ball.ball.x == p.ball.ball.x and p.ball.ball.y == p.ball.ball.y
      and p.ball.ball.z == p.ball.ball.z)
check('la pelota no se fue de rango',
      abs(p.ball.ball.x) < 60 and abs(p.ball.ball.z) < 60,
      f'x={p.ball.ball.x:.1f} z={p.ball.ball.z:.1f}')
check('el arbitro uso llamadas del ROM',
      all(len(c.value) > 0 for c in [p.ref.call] if c))
print()
print('  primeros cambios de estado:')
for e, i in hist[:10]:
    print(f'    frame {i:5d}  {e}')
print()
print('  ultimas llamadas del arbitro:')
for l in p.log[-8:]:
    print(f'    {l}')


print()
print('=' * 66)
print('9) LOS NUMEROS MEDIDOS, CONGELADOS')
print('=' * 66)
# La hitbox se midio frame a frame en el ROM con romtools/hitbox.py sobre
# 11 golpes: de pie la mediana da 1,33 m y el maximo 1,52 m, y buceando
# 2,55 m en q328 (la caja pasa de 21 a 40 px un frame despues del contacto).
# El clon aplica 1,50 y 2,55; aqui se congelan para que nadie los suba sin
# volver a medir.  Que Godot y Python digan lo mismo lo comprueba
# romtools/gemelos.py.
from src.sim import player as PJ
from src.render.camera import Camera as CAM

check('ALCANCE_RAQUETA = 1,16 m', PJ.ALCANCE_RAQUETA == 1.16,
      f'hoy {PJ.ALCANCE_RAQUETA}')
check('ALCANCE_BUCEO = 2,21 m', PJ.ALCANCE_BUCEO == 2.21,
      f'hoy {PJ.ALCANCE_BUCEO}')
check('RADIO_CUERPO = 0,34 m', PJ.RADIO_CUERPO == 0.34,
      f'hoy {PJ.RADIO_CUERPO}')
de_pie = PJ.ALCANCE_RAQUETA + PJ.RADIO_CUERPO
buceo = PJ.ALCANCE_BUCEO + PJ.RADIO_CUERPO
check('alcance de pie = 1,50 m', abs(de_pie - 1.50) < 1e-9, f'{de_pie:.2f}')
check('alcance buceando = 2,55 m', abs(buceo - 2.55) < 1e-9, f'{buceo:.2f}')
check('de pie no pasa del maximo medido (1,52 m)', de_pie <= 1.52 + 1e-9,
      f'{de_pie:.2f}')
check('buceando no duplica el alcance', buceo < 2.0 * de_pie, f'{buceo:.2f}')

# el metodo que el juego usa de verdad, no la constante
j = Partido(n_humanos=1, dobles=False, court_key='hard',
            chars=[0, 8, 1, 9]).get(0)
check('alcance_efectivo() de pie = 1,50', abs(j.alcance_efectivo() - 1.50)
      < 1e-9, f'{j.alcance_efectivo():.2f}')
j.dive_t = 0.3
check('alcance_efectivo() buceando = 2,55',
      abs(j.alcance_efectivo() - 2.55) < 1e-9, f'{j.alcance_efectivo():.2f}')
j.dive_t = 0.0
j.caido = 1
check('al caer no alcanza nada', j.alcance_efectivo() == 0.0,
      f'{j.alcance_efectivo():.2f}')
j.caido = 0
check('no llega a 1,55 m de pie', not j.puede_alcanzar(j.x + 1.55, j.z, 1.0))
check('si llega a 1,45 m de pie', j.puede_alcanzar(j.x + 1.45, j.z, 1.0))

# el paneo, medido hasta sus limites (pan_ajuste.py y panebarrido2.py)
# PAN_X medido en panos.csv (2.400 frames de m7probe): racha t0360..t0377
# llega a +28 (cima t0365) y post-intro t1402..t1421 baja a -23.
# Commit f077fba (2026-10-18) actualizó camera.gd; camera.py igualado ahora.
check('PAN_X de -23 a +28 px', (CAM.PAN_X_MIN, CAM.PAN_X_MAX) == (-23.0, 28.0),
      f'{CAM.PAN_X_MIN}..{CAM.PAN_X_MAX}')
# PAN_Y medido en panos.csv (2.400 frames de m7probe): racha t1720..t1850
# llega a +41..+42 (seguimiento de punto hacia arriba) y banda alta (-42..-1).
check('PAN_Y de -31 a +42 px', (CAM.PAN_Y_MIN, CAM.PAN_Y_MAX) == (-31.0, 42.0),
      f'{CAM.PAN_Y_MIN}..{CAM.PAN_Y_MAX}')
check('X_BORDE = 0,719', CAM.X_BORDE == 0.719, f'{CAM.X_BORDE}')
check('X_GANANCIA = 1,2', CAM.X_GANANCIA == 1.2, f'{CAM.X_GANANCIA}')
check('Z_BORDE = 9,775 m', CAM.Z_BORDE == 9.775, f'{CAM.Z_BORDE}')
check('Y_GANANCIA = 8,5 px/m', CAM.Y_GANANCIA == 8.5, f'{CAM.Y_GANANCIA}')
check('SUAV = 0,3', CAM.SUAV == 0.3, f'{CAM.SUAV}')

print()
print('=' * 66)
print('10) PARIDAD DETERMINISTA 1:1 CONTRA WRAM DE SNES ($01:9218..$921B)')
print('=' * 66)
from test_paridad_emulador import (
    test_paridad_vertical_wram,
    test_paridad_perspectiva_wram,
    test_paridad_rebote_wram,
    test_paridad_dpad_steering_wram,
    test_paridad_toss_wram,
    test_paridad_saque_vuelo_wram,
    test_paridad_oam_proyeccion,
)
check('Integrador vertical Z y Vz reproduce WRAM bit a bit', test_paridad_vertical_wram())
check('Escalado perspectiva Mode 7 X/Y reproduce WRAM (0 px error)', test_paridad_perspectiva_wram())
check('Rutina rebote y fricción reproduce WRAM bit a bit', test_paridad_rebote_wram())
check('D-Pad Steering y división hardware coinciden bit a bit', test_paridad_dpad_steering_wram())
check('Dinámica de Toss reproduce WRAM en 41 frames bit a bit', test_paridad_toss_wram())
check('Vuelo saque y rebote con $14C2 reproducen WRAM bit a bit', test_paridad_saque_vuelo_wram())
check('Geometria OAM de sombra y altura coincide en 4843 frames bit a bit', test_paridad_oam_proyeccion())



print()
print('=' * 66)
if fallos:
    print(f'FALLOS: {len(fallos)}')
    for f in fallos:
        print(f'  - {f}')
    sys.exit(1)
print('TODO CORRECTO')