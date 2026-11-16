# Audio de Smash Tennis (SNES, Europa, 1996) — originario del ROM

Todo lo que hay aquí sale **del propio ROM**, vuelcado de la APU del SNES con
scripts de Mesen2 y convertido a WAV sin remuestrear.

- **Formato:** 32000 Hz, estéreo, 16 bits — es el muestreo del propio SNES,
  no se ha hecho ninguna conversión de frecuencia.
- **Sin silencio de más:** cada WAV está recortado al trozo que suena
  (`romtools/spc_corta.py`); los `.spc` originales traen 25 s + 8 s de fundido.
- **Nombres por procedencia, no por significado.** Aquí nadie ha oído nada:
  los nombres llevan el frame del emulador en el que se midió el sonido, para
  que se pueda volver a ese punto exacto del juego. Identificar qué es cada
  cosa (¿aplauso? ¿silbato? ¿jingle de punto?) queda **pendiente de escuchar**.

## Qué hay

| archivo | duración | origen medido |
|---|---|---|
| `musica/menus.wav` | 33,0 s | música **continua** en los menús: GAME SELECT, PLAYER SELECT, COURT SELECT y SET SELECT. 17 vuelcos independientes (frames 1100–3100) agrupan en **una sola pista** (`spc_clasifica`, umbral 0,06) y suenan los 33 s. |
| `jingles/jingle_f00352.wav` | 7,0 s | frame 352: entre el logo de Namco (frame 59) y el título (frame 509). |
| `jingles/jingle_f01371.wav` | 7,3 s | frame 1371, modo atracción: en la pantalla negra de transición (1149–1349) antes de que aparezca la cancha (1499). |
| `jingles/jingle_f03400.wav` | 6,5 s | frame 3400, **nuestra propia partida**: justo después de SET SELECT (negro en el 3249) y antes de que se vea la pista. |
| `jingles/jingle_saca29.wav` | 6,8 s | vuelco 29 de `spc_saca` (una foto cada 6 s de modo atracción). |
| `efectos/efecto_f06800.wav` | 2,9 s | frame 6800, en un partido Com vs Com. Impacto raqueta con cola. |
| `efectos/efecto_rebote.wav` | 0,02 s | sample 26 (0x9002) de la tabla BRR del ROM en RAM APU. Rebote seco en pista. |
| `efectos/efecto_f07600.wav` | 1,6 s | frame 7600, mismo partido. Ovación / aplauso del público en punto ganado. |
| `efectos/efecto_f08200.wav` | 2,4 s | frame 8200, mismo partido. Silbato / llamada del árbitro (FAULT, OUT, etc.). |
| `efectos/efecto_cursor.wav` | 0,05 s | sample 28 (0x98CC) de la tabla BRR del ROM. Beep de movimiento de cursor en menús. |
| `efectos/efecto_confirmar.wav` | 0,10 s | sample 27 (0x917C) de la tabla BRR del ROM. Sonido de confirmación / selección de opción. |
| `efectos/efecto_cancelar.wav` | 0,10 s | sample 29 (0x9C1A) de la tabla BRR del ROM. Sonido de retroceso / cancelación en menús. |

## Cómo se midió que son distintos

No es una impresión: `romtools/spc_coteja.py` correlaciona dos recortes
barriendo desfases de -4 a +4 s.

| par | correlación | veredicto |
|---|---|---|
| `jingle_f00352` vs su vuelco consecutivo `f00372` | **+0,987** | mismo sonido — así se valida la herramienta |
| `jingle_f01371` vs `jingle_f03400` | +0,053 | distintos |
| `jingle_f00352` vs `jingle_f03400` | +0,064 | distintos |
| `jingle_f01371` vs `jingle_f00352` | +0,090 | distintos |
| `jingle_saca29` vs los tres anteriores | +0,044 … +0,072 | distintos |
| `efecto_f06800` vs `efecto_f07600` | +0,030 | distintos |
| `efecto_f06800` vs `efecto_f08200` | +0,029 | distintos |
| `efecto_f07600` vs `efecto_f08200` | +0,055 | distintos |

O sea: **cuatro jingles y tres efectos distintos**, más una pista de música.

## Lo que NO hay (medido, no supuesto)

- **No hay música continua durante el juego.** En un partido *Exhibition*
  Com vs Com se volcaron 58 fotos de la APU entre los frames 3200 y 9800, y
  además se midió `ENVX` cada 120 frames **hasta el frame 51480**: 43 de los
  56 WAV están en silencio digital (`-114,9 dBFS`) y los otros 14 traen entre
  1,4 y 2,9 s de sonido. Lo que suena en un punto son ráfagas, no un tema.
- **El modo atracción está mudo**: 28 de 29 WAV de la primera tanda, en
  silencio digital.
- **La portada no suena**: en los frames 779 y 899, `ENVX = 0` en las ocho
  voces.

## Cómo se reprodujo esto

```powershell
# 1. vuelco (si Mesen2 GUI está abierto, no arranca en modo consola)
Mesen.exe --testrunner romtools\spc_menus.lua "smash.sfc" --timeout=400

# 2. a WAV, con el muestreo del SNES y sin fundido
spc-converter archivo.spc salida.wav --length=25 --rate=32000 --silence=0

# 3. medir, recortar y cotejar
python romtools\spc_clasifica.py  <carpeta_de_wav>   # nivel y grupos
python romtools\spc_segmenta.py   <carpeta>          # trozos que suenan
python romtools\spc_corta.py      <origen> <destino> # recorta el silencio
python romtools\spc_perfil.py     archivo.wav        # barra de energía
python romtools\spc_coteja.py     a.wav b.wav        # ¿es el mismo sonido?
```

La cadena completa, con los fallos que costaron descubrir (el `emu.read` sin
sumar el índice, el mando que solo funciona dentro de `inputPolled`, la
secuencia de pantallas medida por tamaño de PNG) está en
`romtools/HALLAZGOS.md`, sección 11.
