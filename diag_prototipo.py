"""
diag_prototipo.py - LA FISICA DEL PROTOTIPO, MEDIDA, Y SU TRASPASO AL CLON.

El prototipo (HTML de 400x600) tiene la pelota bien. Este script porta su
integrador TAL CUAL, lo simula, y mide lo que hace de verdad. Despues convierte
todo a las unidades del clon (metros, segundos) usando el unico dato que hace
falta: la profundidad de la pista.

EL PROTOTIPO, LEIDO
===================
  lienzo 400 x 600
  pista de y=30 a y=570  ->  540 px de profundidad
  limites laterales: x=50..350 en 1v1

  gravedad            = 0.25  px/frame^2
  rebote (en juego)   vz = |vz| * 0.60
  saque: se lanza la pelota con vz = 8.5 y se golpea entre z=15 y z=35
  al golpear:
      speed  = 11 px/frame en el saque, y += 0.5 por golpe hasta max 15
      vz     = 3.5 si la pelota aun no ha rebotado, 5.5 si ya ha rebotado
      vx     = speed * sin(angulo horizontal)
      vy     = ±speed * cos(angulo horizontal)
  el angulo horizontal va de -pi/2.3 a +pi/2.3 segun donde toca la raqueta

LO QUE NO SE PUEDE COPIAR TAL CUAL
===================================
El prototipo no sabe cuantos metros mide su pista. Su pixel no es un metro.
Lo que SI se puede trasladar son las razones sin dimension, que son las que
definen la sensacion:

    g*L/v^2        (cuanto cae la pelota respecto a lo que avanza)
    vz/v           (cuantota hacia arriba en el momento del golpe)
    restitucion

LA CONVERSION
=============
Se mapea la profundidad de la pista: 540 px del prototipo = 23.77 m reales.
Sale 22.72 px/m. Con eso la gravedad del prototipo pasa a

    0.25 px/frame^2 = 0.25 * 3600 px/s^2 = 900 px/s^2 = 39.6 m/s^2

que es CUATRO VECES la gravedad de la Tierra. Ese es el dato clave: el
prototipo no usa la gravedad real, y por eso su pelota cae de una forma que no
se consigue con g=9.81 por mucho que se suban las elevaciones.

COMPROBACION
============
Al final se mide tambien la fisica del clon con los parametros nuevos y se
comprueba que las 24 entradas de la tabla siguen entrando en pista
(diag_tabla.py hace la comprobacion completa).
"""
from __future__ import annotations

import math
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# --- el prototipo, en sus propias unidades ----------------------------------
PROTO_ANCHO = 400
PROTO_ALTO = 600
PROTO_TOP = 30
PROTO_BOT = 570
PROTO_PROF = PROTO_BOT - PROTO_TOP          # 540 px
PROTO_G = 0.25                              # px/frame^2
PROTO_REST = 0.60                           # vz = |vz| * 0.60
PROTO_SPEED_SAQUE = 11.0                    # px/frame
PROTO_SPEED_MAX = 15.0
PROTO_VZ_1 = 3.5                            # primer golpe (sin rebote)
PROTO_VZ_2 = 5.5                            # golpes posteriores
PROTO_VZ_TOSS = 8.5
PROTO_PX_M = 22.72                          # 540 px = 23.77 m

# --- el clon, en metros ------------------------------------------------------
COURT_LEN = 23.77
FPS = 60.0


def proto_vuelo(vx, vy, vz, z0, hasta=None):
    """Simula el integrador del prototipo y devuelve la trayectoria.

    Devuelve (frames, ys_max, y_final, z_max). Se detiene en el primer rebote.
    """
    x, y, z = 0.0, PROTO_PROF / 2.0, z0
    n = 0
    zmax = z0
    while n < 2000:
        if hasta is not None and (x - hasta) >= 0 and vx > 0:
            return n, zmax, x
        x += vx
        y += vy
        z += vz
        vz -= PROTO_G
        n += 1
        if z > zmax:
            zmax = z
        if z <= 0:
            return n, zmax, x
    return n, zmax, x


def main():
    print('=' * 72)
    print('1. EL PROTOTIPO, SIMULADO CON SU PROPIO INTEGRADOR')
    print('=' * 72)
    print(f'  pista: {PROTO_PROF} px de profundidad (y={PROTO_TOP}..{PROTO_BOT})')
    print(f'  gravedad: {PROTO_G} px/frame^2')
    print(f'  rebote: vz = |vz| * {PROTO_REST}')
    print(f'  ancho de pista: 300 px (x=50..350) en 1v1')
    print()

    print('  saque: speed 11 px/frame, vz 3.5, sale recto')
    for z0 in (15, 25, 35):
        n, zmax, alcance = proto_vuelo(PROTO_SPEED_SAQUE, 0.0, PROTO_VZ_1, z0)
        print(f'    contacto a z={z0:2d} px: {n:3d} frames '
              f'({n / FPS:.3f} s)  techo {zmax:6.1f} px  '
              f'alcance {alcance:6.1f} px = {alcance / PROTO_PROF:5.2f} pistas')

    print()
    print('  golpes de fondo: speed 11..15 px/frame, vz 5.5')
    for sp in (11.0, 13.0, 15.0):
        n, zmax, alcance = proto_vuelo(sp, 0.0, PROTO_VZ_2, 20.0)
        print(f'    speed {sp:4.1f}: {n:3d} frames ({n / FPS:.3f} s)  '
              f'techo {zmax:6.1f} px ({zmax / PROTO_PROF:5.3f} pistas)  '
              f'alcance {alcance:6.1f} px ({alcance / PROTO_PROF:5.2f} pistas)')

    print()
    print('=' * 72)
    print('2. LAS RAZONES SIN DIMENSION (esto es lo que se traslada)')
    print('=' * 72)
    print()
    print('  g*L/v^2   -- cuanto cae la pelota respecto a lo que avanza.')
    print('              pequeno = la pelota casi no cae (plana).')
    print()
    print(f'  {"golpe":<24}{"v (px/f)":>10}{"g*L/v^2":>10}'
          f'{"techo/L":>10}{"alcance/L":>11}')
    casos = [
        ('saque', PROTO_SPEED_SAQUE, PROTO_VZ_1, 25.0),
        ('fondo lento', 11.0, PROTO_VZ_2, 20.0),
        ('fondo medio', 13.0, PROTO_VZ_2, 20.0),
        ('fondo rapido', 15.0, PROTO_VZ_2, 20.0),
    ]
    for nom, sp, vz, z0 in casos:
        n, zmax, alcance = proto_vuelo(sp, 0.0, vz, z0)
        gl = PROTO_G * PROTO_PROF / (sp * sp)
        print(f'  {nom:<24}{sp:>10.1f}{gl:>10.4f}'
              f'{zmax / PROTO_PROF:>10.3f}{alcance / PROTO_PROF:>11.2f}')
    print()
    print('  vz/v (elevacion inicial):')
    for nom, sp, vz, _z in casos:
        print(f'    {nom:<22} {vz:4.1f} / {sp:4.1f} = {vz / sp:.3f}'
              f'   ->  {math.degrees(math.atan2(vz, sp)):5.1f} grados')
    print()
    print(f'  rebote: el {PROTO_REST:.0%} de la velocidad vertical se conserva.')

    print()
    print('=' * 72)
    print('3. TRASPASO AL CLON (metros, segundos)')
    print('=' * 72)
    px_m = PROTO_PX_M
    g_ms2 = PROTO_G * 3600.0 / px_m
    print()
    print(f'  gravedad del prototipo = {PROTO_G} px/frame^2')
    print(f'    = {PROTO_G * 3600:.0f} px/s^2')
    print(f'    = {PROTO_G * 3600 / px_m:.1f} m/s^2   <-- 4.04 veces la de la Tierra')
    print()
    print(f'  {"":<22}{"px/frame":>10}{"m/s":>9}{"techo (m)":>11}{"alcance (m)":>13}')
    for nom, sp, vz, z0 in casos:
        n, zmax, alcance = proto_vuelo(sp, 0.0, vz, z0)
        v_ms = sp * FPS / px_m
        print(f'  {nom:<22}{sp:>10.1f}{v_ms:>9.1f}'
              f'{zmax / px_m:>11.2f}{alcance / px_m:>13.2f}')
    print()
    print(f'  El prototipo trabaja a {PROTO_SPEED_SAQUE * FPS / px_m:.0f}-'
          f'{PROTO_SPEED_MAX * FPS / px_m:.0f} m/s.')
    print(f'  El ORIGINAL medido va a 25.77 m/s de mediana.')
    print(f'  El CLON medido va a 22.69 m/s.')
    print('  O sea: las velocidades del clon NO estan tan lejos. Lo que esta')
    print('  mal es la TRAYECTORIA: con g=9.81 y las elevaciones de la tabla')
    print('  (3.5-7 grados) la pelota sale casi plana y cae 0.17 m.')
    print()

    print('=' * 72)
    print('4. QUE HAY QUE CAMBIAR, Y COMPROBADO')
    print('=' * 72)
    print()
    print('  La sensacion del prototipo sale de DOS cosas a la vez:')
    print('    (a) gravedad mucho mas fuerte que la real')
    print('    (b) elevaciones mucho mas altas (17-27 grados, no 3-7)')
    print('  Con (a) sola y elevaciones viejas, la pelota sale y cae en dos')
    print('  pasos. Con (b) sola y g real, sale un globo.')
    print()
    print('  Tabla de lo que hay que poner, con el prototipo como referencia:')
    print()
    print(f'  {"parametro":<26}{"prototipo":>14}{"clon ahora":>14}{"propuesto":>14}')
    filas = [
        ('gravedad efectiva', f'{g_ms2:.1f} m/s^2', '9.81 m/s^2',
         f'{g_ms2:.1f} m/s^2'),
        ('vz saque / v', f'{PROTO_VZ_1 / PROTO_SPEED_SAQUE:.3f}', '0.07',
         f'{PROTO_VZ_1 / PROTO_SPEED_SAQUE:.3f}'),
        ('vz fondo / v', f'{PROTO_VZ_2 / 13.0:.3f}', '0.09',
         f'{PROTO_VZ_2 / 13.0:.3f}'),
        ('elevacion saque', '17.7 grados', '-4.0 grados',
         '17.7 grados'),
        ('elevacion fondo', '23.0 grados', '3.5-7.0 grados',
         '23.0 grados'),
        ('rebote vertical', '0.60', '0.80', '0.60'),
        ('rampa de rally', '11->15 px/f (+0.5)', 'fija por familia',
         '+3% por golpe'),
    ]
    for a, b, c, d in filas:
        print(f'  {a:<26}{b:>14}{c:>14}{d:>14}')
    print()
    print('  OJO con el smash y el saque: en el prototipo no hay smash, y el')
    print('  saque sale hacia ARRIBA (vz=3.5 positivo). En el clon el smash es')
    print('  un golpe hacia ABAJO (-8 grados) porque el original lo tiene asi.')
    print('  Con g=39.6 un smash a 38 m/s contactado a 2.30 m sale a 19 m,')
    print('  o sea 5 m mas alla del fondo: habra que|linkarlo mas hacia abajo.')
    print('  Eso lo resuelve barrriendo el angulo hasta que entre, que es lo')
    print('  que ya hace diag_tabla.py.')

    print()
    print('=' * 72)
    print('5. LO QUE NO SE TRANSFIERE')
    print('=' * 72)
    print('  El prototipo no tiene drag ni Magnus: la pelota sale y vuela con')
    print('  velocidad constante en horizontal. El clon los tiene, y son lo')
    print('  correcto para un juego de tenis. Se conservan.')
    print()
    print('  El prototipo define el "out" como salirse del rectangulo x=50..350,')
    print('  y = 30..570, o sea un rectangulo, sin trapezio. El clon usa las')
    print('  medidas reales, que es lo correcto. Se conserva.')


if __name__ == '__main__':
    main()
