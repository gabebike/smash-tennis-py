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

## LIMITACIONES CONOCIDAS DE v0.0.1

1. **La física usa valores estimados, no medidos del ROM.** No se pudo
   localizar la rutina de integración: el juego entra por dispatch
   indirecto y el CFG estático no llegó. Los coeficientes de drag, Magnus
   y restitución son razonados a partir del manual.
2. **Los rallies duran ~4 s con 2-3 golpes.** El original tiene rallies más
   largos. La IA no cubre bien los rebotes altos.
3. **El árbitro casi nunca llama nada.** La lógica de `arbitrar()` está
   implementada pero las condiciones son demasiado estrictas.
4. **Un lado domina el marcador.** Desequilibrio de la IA, no del juego.
5. **Assets generados por código.** No se usan sprites del original.
6. **No implementado**: modos, menús, Tournament/Grand Slam, password,
   Ball Marker, buceo, personajes con retrato.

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