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

1. **La fisica usa valores estimados, no medidos del ROM.** Ver "FISICA:
   HASTA DONDE SE LLEGO" mas abajo. Los coeficientes de drag, Magnus y
   restitucion son razonados, no extraidos.
2. **Assets generados por codigo.** No se usan sprites del original. Los
   jugadores son bloques de color, no las siluetas del original.
3. **Las lineas interiores de la pista se dibujan en "V".** Cosmetico: el
   trazado de las lineas de saque en perspectiva no es correcto, aunque la
   pista, la red, la proyeccion y el net si lo son.
4. **No implementado**: Tournament/Grand Slam, password, Ball Marker, buceo,
   retratos de personaje, sonido.
5. **Sin entrada de teclado desde fuera.** El teclado sintetico (SendInput)
   no llega a pygame ni a los menus de Avalonia de Mesen2. Para jugar hay que
   usar el teclado de verdad; para ver una demostracion, `run.py --autoplay`.

### Mediciones actuales (CPU contra CPU, 8 partidos)

| Metrica | Antes | Ahora |
|---|---|---|
| Golpes por punto (mediana) | 1 | **8** |
| Golpes por punto (media) | 1,2 | **9,0** |
| Golpes por punto (p90 / max) | 49 / 103 | **15 / 27** |
| Llamadas del arbitro | 0 | **169 en 8 partidos** |
| Puntos con falta del arbitro | 0% | **10%** |
| Marcadores | siempre 0-N | **1-3, 1-2, 3-4, 2-3** |

Para volver a medir en vez de suponer hay instrumentos sin render en la raiz:
`diag_ia.py` (golpes por punto y causas), `diag_rebotes.py` (donde caen las
pelotas y que responde el arbitro), `diag_estado.py` (maquina de estados) y
`diag_rally.py` / `diag_fallo.py` / `diag_momento.py` / `diag_escapa.py`
(rastreo frame a frame).

---

## FISICA: HASTA DONDE SE LLEGO

**El bloqueo real es del emulador, no del ROM.** Con Mesen2 + Lua (que si
funciona, a diferencia del depurador de bsnes-plus) se averiguo lo siguiente:

- El estado por frame del juego son **solo 802 bytes**, todos en el banco 0
  de WRAM; los bancos 1-31 estan vacios. Volcando los 128 KB cada 2 frames
  durante 1000 frames de partido en vivo:
  `bancos con actividad: 1 de 32; banco 0 -> 802 dirs, 209,8 cambios/frame`.
- Mapa de esas 802: rampa de camara en `$0200-$02C3` (el paso crece
  linealmente con la direccion), tabla de seno en `$0280+`, 28 registros de
  4 bytes `[X][Y][?][estado]` en `$0540/$0580/$0640/$0680` (7 por grupo),
  cuatro registros de $100 bytes en `$1000-$13FF` (capa de tilemap) y rampas
  de animacion en `$1420-$143E`.
- **La pelota NO es un sprite**, es un tile de fondo: rastreando el OAM
  (128 sprites, seguimiento por vecino mas cercano, 701 frames) ninguna pista
  cruza la pista.
- **La Y de pantalla mezcla altura y profundidad** por la proyeccion: tiene 7
  cambios de sentido en 90 frames y ninguna de las 802 direcciones los
  reproduce, asi que no se puede emparejar un eje de mundo con uno de
  pantalla.
- Deteccion en imagen: la pelota es un punto de 1-3 px. Medido en pantalla se
  mueve **de 2 a 15 px/frame** segun el golpe. Con una resolucion de 1-3 px
  la cuantizacion (+-0,5 px) da para ajustar la *sensacion*, no para extraer
  constantes exactas.

**Por que no se localizo la variable:** los callbacks de escritura de Mesen2
estan rotos para SNES (con el rango de WRAM completo solo capturan 256
direcciones, todas en `$00-$FF`), y `emu.step()` no hace nada porque el
componente `Debugger` solo existe si se abre su ventana, con menus de
Avalonia que no responden a entrada sintetica. El camino que queda, con
`emu.write()` (que si funciona), es **busqueda binaria por perturbacion**:
sostener la mitad de las 802 direcciones cada frame y ver si la pelota se
congela.

**Dos creencias que resultaron falsas:**

- `$018DB5` **no** es una tabla de coeficientes de golpes: son 24
  *etiquetas de tecnica en texto* (`"S E N S Y U "`, `"FORE-A "`, ...).
- `$1D90-$1D9E` **no** es la pelota: son las 4 posiciones de los jugadores.
  Medidos 800 frames de partido: siempre 0.

Los nombres de `$018DB5` si son correctos, y `shots.py` los usa.

---

## CÓMO RETOMAR LA OPCIÓN 1

Herramientas en `../romtools/`:

| Archivo | Qué hace |
|---|---|
| `snes.py` | Lector LoROM + cabecera, con test de ida y vuelta |
| `disasm.py` | **Desensamblador 65816 validado** (256/256 opcodes, 0 indecodificables) |
| `find.py`, `why.py` | Localización de rutinas por barrido + filtro de relleno |
| `carga.py` | Rutinas de carga de la pelota (`$02F4xx`-`$02F8xx`) |
| `bsctl.py` | Control remoto de bsnes-plus por SendInput + capturas |

**Hallazgo de última hora**: `$FA90` NO es un dispatcher de tabla. Son 7
instrucciones que escriben `$1F` en `$0300+Y` — un buffer de flags. Los
índices `$0054`…`$0094` son offsets en ese array, no entradas de tabla.
**Los valores de la pelota no están en el ROM como constantes legibles**:
los calcula la simulación cada frame. Por eso la opción 1 necesita o el
depurador del emulador (roto en este build) o desensamblar la rutina de
integración.

`romtools/HALLAZGOS.md` tiene el volcado completo.