# Punto de referencia — Smash Tennis clone v0.0.1

Rama: `ref-v0.0.1` · Commit inicial · Fecha: 2026-10-02

Este es el punto al que volver si se retoma la **opción 1** (extraer los
coeficientes exactos de física del ROM).

```powershell
git checkout ref-v0.0.1
```

---

## Qué es esto

Clon jugable de Smash Tennis (Super Family Tennis, Namco 1993) en Python +
Pygame. v0.0.1 significa: **el bucle de juego funciona y los datos del
original están codificados, pero la física y el árbitro están afinados con
valores estimados, no medidos del ROM.**

## Cómo jugar

```powershell
python run.py
```

| Tecla | Acción |
|---|---|
| `W A S D` | mover jugador 1 |
| `ESPACIO` | lanzar la pelota al aire (saque) |
| `J` | golpe fuerte |
| `K` | golpe débil |
| `L` | lob |
| `F1` | pausa |
| `ESC` | salir |

## Tests

```powershell
python test.py
```

Verifica que lo codificado coincide con lo verificado leyendo el ROM y el
manual europeo. **No prueba el juego: prueba los datos.**

---

## DATOS VERIFICADOS DEL ROM (fiables, no cambiar sin volver al ROM)

### Tabla de golpes — 24 entradas
`bank 01 $018DB5`, 32 bytes por entrada. Tabla de punteros en `$018D85`,
paso `$20`.

```
0-3   SENSYU       FORE-A / FORE-B / BACK-A / BACK-B   (saque)
4-7   KYOUTUU      FORE-A / FORE-B / BACK-A / BACK-B   (drop shot)
8-11  VOLLEY (L)   FORE-A / FORE-B / BACK-A / BACK-B
12-15 L-VOLLEY     FORE-A / FORE-B / BACK-A / BACK-B
16-19 H-VOLLEY     FORE-A / FORE-B / BACK-A / BACK-B
20    SMASH A
21    SMASH B
22    SERVICE A
23    SERVICE B
```

### El golpe lo decide el ESTADO, no el botón
Dispatcher en `$018D26`:
```asm
018D26  LDA $1094,Y
018D29  BIT #$0030      ; 2 bits = 4 grupos
018D35  ADC #$003C      ; offset de sprite
```
Los botones del manual (A fuerte, B débil, X lob, Y=A) solo inician el
swing. **Qué golpe sale depende de la altura de la pelota, la posición
respecto a la red y el lado de la raqueta.** Por eso el manual dice que
"el mismo jugador golpea distinto en diestro o reverso".

### 27 llamadas del árbitro
`bank 00 $00F9B4`, romaji, 1 byte/carácter.
4 service zone · 4 in (2 singles + 2 doubles) · 3 out · 4 wall ·
2 special (MIZU SHIBUKI, HITO DAKE KABE) · 4 roll (GORO) ·
2 fall (**FALL PRI 2 / FALL PRI 3**) · 2 bound (**BOUND A / BOUND B**) ·
2 line (LINE IN / LINE OUT)

Los dos BOUND y los dos FALL son ramas de código distintas.

### 20 personajes — 8 mujeres (rojo) + 12 hombres (blanco)
Campos reales del `PLAYER DATA EDITOR v0.96` (`bank 02 $028D52`):
`NAME, No., SEX, ARM, HEAD, SWING, COLOR, FORE-BACK, LARGE-SMALL`
Valores en `$028614`: `FEMALE MALE RIGHT LEFT LARGE SMALL`

⚠️ **Los "5 tipos de swing" del clon previo eran inventados.** No existen.
El eje real es `SEX / ARM / HEAD` + agarre `FORE-BACK` + `LARGE-SMALL`.

### DEBUG MODE oculto — `bank 03 $038920`
`PLAYER PATTERN TEST` · **`BALL PARAMETER TEST`** · `TOURNAMENT DISP CHECK` ·
`COURT CHECK`

### Modos (manual europeo)
- **Exhibition**: 1-4 jugadores, 9 pistas, 3 sets (gana 2) o 5 sets (gana 3)
- **Tournament**: 5 eventos mayores, partidas de 1 set, singles o dobles
  (1P&COM o 1P&2P), ganar evento = 3 partidos; perder uno → rehacer.
  Grand Slam = juego superado. Password para continuar.
- Opciones: **Ball Marker** (la pelota deja marca al golpear), Stereo/Mono

---

## LIMITACIONES CONOCIDAS

1. **La fisica no son los coeficientes del ROM.** Lo que se ha clonado es
   el COMPORTAMIENTO medido, no la rutina de integracion. La diferencia
   importa: los numeros salen de ajustar la camara del emulador y medir la
   pelota en m/s reales, no de desensamblar el codigo. Ver "FISICA MEDIDA"
   mas abajo y `../romtools/camara_orig.py`.
2. **Assets generados por codigo.** Los jugadores son siluetas de rectangulos,
   no los sprites del original.
3. **El HUD tiene una linea de depuracion** con la posicion y la velocidad de
   la pelota. Se puede quitar borrando el bloque final de `src/render/hud.py`.
4. **El menu no se puede usar desde fuera.** La entrada sintetica de
   Windows no llega a la ventana de pygame. Para jugar, teclado de verdad;
   para mirar, `run.py --autoplay`.
5. **No implementado**: Tournament/Grand Slam, password, Ball Marker, buceo,
   retratos de personaje, sonido, y el resto de los 9 escenarios con sus
   gag (solo tienen los colores de pista).

### Estado actual (medido, no estimado)

Instrumentos: `diag_golpes.py`, `diag_vel.py`, `diag_puntos.py`,
`diag_tabla.py`, `diag_uno.py`. Todos sin render.

| | Clon | Original |
|---|---|---|
| lateral \|vx\| mediana | 2.98 m/s | **3.04 m/s** |
| profundidad \|vz\| mediana | 23.12 m/s | **25.59 m/s** |
| TOTAL \|v\| mediana | 23.23 m/s | **25.77 m/s** |
| TOTAL \|v\| p90 | 34.45 m/s | **32.99 m/s** |
| reparto lateral | 9% | **11%** |
| golpes por punto (mediana) | 3 | 8 |
| velocidad real / tabla | 1.00 | - |
| golpes que pasan la red y caen en pista | 24/24 | - |

Lo que sigue alejandose del original, con honestidad:

- **Los rallies son mas cortos**: 3 golpes de mediana contra los ~8 del
  original. La IA sigue jugando mas cerca de la red de lo que deberia: el
  punto de fondo de `intercepcion()` se devuelve, pero cuando el receptor no
  llega se queda con el punto de emergencia, que esta junto a la red.
- **La velocidad en vuelo tiene mediana 14.8 m/s** contra 25.8. La
  velocidad EN EL GOLPE es la correcta (23.2); lo que baja la mediana es el
  tiempo que la pelota pasa rebotando y rodando despues, que en el original
  es mucho menos.
- **La cola alta**: el original tiene una ventana de 642 por encima de
  44 m/s (la mas rapida, 68 m/s). El clon llega a 35. No se sabe si esas
  dos ventanas son saques reales o frames mal seguidos.

---

## FISICA MEDIDA, NO INVENTADA

### 1. La camara del original, calibrada por sus lineas de pista

Las lineas de la pista son blanco puro. Midiendo las verticales en 41 frames
de partido (`../romtools/lineas.py`) salen rectas con pendiente 0.100 px por
fila, y el centro es una vertical perfecta en todo el recorrido (no hay
punto de fuga horizontal). Las tres referencias:

| referencia | fila |
|---|---|
| linea de fondo lejana | y=50 (blanco de x=3 a x=252) |
| **red** | y=105 (blanco de ANCHO COMPLETO, 256 px) |
| linea de fondo cercana | y=209 (blanco de x=0 a x=255) |

Ajustando `y(z) = y_horizonte + C/(u_red - z)`:

    y_horizonte = -128.4 px     C = 9000 px*m     camara a 38.56 m de la red

Comprobado en cuatro puntos de control; el lateral izquierdo predicho cae a
2 px del medido.

La escala horizontal **no** sigue esa perspectiva:

    px_por_m(z) = 25.20 + 0.1537*z

14% mas al lado cercano, frente al 72% de la perspectiva real. El juego
comprime el eje horizontal a proposito, y por eso la pista se ve aplastada:
**3.8 veces mas pixeles por metro en horizontal que en vertical**.

`src/render/camera.py` reproduce esa proyeccion a cualquier ventana.

### 2. La pelota es un blob AMARILLO

Esto es lo que desbloqueo la medicion. Los tres rastreadores anteriores
buscaban negro puro y se quedaban pegados a las raquetas y las sombras:
94% de los frames con mas de una deteccion, pistas con velocidad 0.

    (189,173,0)   color base, area 11-14, presente en casi todos los frames
    (255,239,66)  variante clara
    (239,222,49)  variante clara

Criterio: B<70, G>150, R>150. Explica los tonos de piel (206,140,82) y
cabello (181,115,41), que tienen G por debajo de 150.

### 3. Hay que ajustar rectas, no diferenciar frame a frame

En el eje vertical son 3.5 a 12.6 px/m, o sea que **1 px de error son de 4.7
a 17 m/s**. Las diferencias frame a frame son ruido. Con una regresion lineal
sobre ventanas deslizantes de 11 frames y R2 > 0.97 salen velocidades de
verdad (642 ventanas en 1801 capturas).

### 4. Lo medido del original

    lateral |vx|    mediana   3.04 m/s   p90   4.48   max   7.25
    profundidad |vz| mediana  25.59 m/s   p90  32.72   max  68.38
    TOTAL |v|       mediana  25.77 m/s   p10  17.82   p90  32.99
    reparto: 11% lateral, 89% profundidad

### 5. Que implica para la tabla de golpes

El alcance de un proyectil es `v^2*sin(2t)/g`. A 26 m/s solo cabe en una
pista de 23.77 m con unos 4 grados; un smash contactado a 2.3 m de altura
tiene que pegarse **hacia abajo** unos 8 grados o se va 18 m. Las
elevaciones de `src/sim/shots.py` no son un capricho: son la minima que hace
que cada golpe entre. `diag_tabla.py` simula los 24 golpes en los tres
extremos del rango de fuerza del personaje y exige que los 24 crucen la red
y caigan en pista.

Tambien de ahi salen dos decisiones que parecen arbitrarias y no lo son:

- El saque sale **detras de la linea de fondo** (`court.service_center`), no
  desde la linea de servicio. Con el servidor en la linea de servicio un
  saque de 34 m/s se va 13 m mas alla de la linea de fondo.
- El saque se contacta a **2.85 m**, en el cenit. A 1.4 m la pelota cae
  antes de la red: rebote en z=0.11 sin cruzar nunca.

---

## HERRAMIENTAS

En `../romtools/`:

| Archivo | Qué hace |
|---|---|
| `camara_orig.py` | **Calibracion de la camara del original. Lo mas importante.** |
| `pelota8.py` | Medida de la pelota con regresiones de 11 frames |
| `pelota5/6/7.py` | Evoluucion: los 3 primeros fallaron al buscar negro |
| `lineas.py` | Geometria de la pista (verticales, fondo, red) |
| `calib.py`, `sondas.py`, `red.py` | Sondas de color sobre las capturas |
| `raros.py` | **El pixel raro dentro de la pista: como se encontro la pelota** |
| `colorpelota.py` | Histograma de color y que color forma blobs moviles |
| `winprint.ps1` | Capturar una ventana aunque este tapada |
| `disasm.py`, `rutina.py`, `refs2.py`, `wram2.py` | Analisis del ROM |
| `bancos.py`, `estruct.py`, `objetos.py` | Analisis del volcado de WRAM |

En la raiz de este proyecto:

| Archivo | Qué hace |
|---|---|
| `diag_golpes.py` | Velocidad y direccion en el instante de CADA golpe |
| `diag_tabla.py` | Los 24 golpes: paso por la red y punto de caida |
| `diag_vel.py` | Velocidades en vuelo, misma regresion que el original |
| `diag_puntos.py` | Resumen por punto: golpes, motivo de fin, donde se golpea |
| `diag_uno.py` | Traza frame a frame de un punto |
| `diag_ia.py`, `diag_rebotes.py`, `diag_estado.py` | Diagnosticos anteriores |
| `empaquetar.py` | Construye el ejecutable |
