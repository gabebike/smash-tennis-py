# Audio de Smash Tennis (SNES, Europa, 1996) — originario del ROM

Todo lo que hay aquí sale **del propio ROM** (`Smash Tennis (Europe).sfc`),
extraído desde el driver SPC700 `"Ver S1.20*"` y sus paquetes IPL en ROM y
renderizado directamente con `snes_spc` a **32000 Hz estéreo 16-bit PCM** (la
frecuencia nativa del DSP del SNES, sin remuestrear).

## Arquitectura de audio y eco por cancha en el ROM (`$02:C3A2` / `$02:CE59`)

En el ROM cada partido carga primero el paquete base `MATCH_BASE` (`$9A:DDE6` +
`$9B:E1E2`) y luego superpone el paquete específico de la cancha según `$012E`:

| Clave | ROM `$012E` | Pack SPC700 | Eco S-DSP Hardware | Sonidos y ambiente propios del ROM |
|---|---|---|---|---|
| `resort` | `0` (`Resort`) | `$9D:E204` | **ACTIVO** (`SONG $1D`): `EON=$FF`, `EDL=6` (**96 ms**), `EFB=-99`, `EVOL=(70,70)`, `FIR[2]=[12,33,43,43,19,-2,-13,-7]` | `resort_golpe_*`, `resort_rebote`, `resort_red`, `resort_muro`, `resort_cuerpo_m/f`, `resort_agua` (`P41 $23` chapuzón con eco) + bus `SfxResort` (`96 ms`). |
| `stadium` | `2` (`Lodge`) | `$9D:E875` | Seco DSP | `stadium_pajaro1/2/3` (`P41 $2D/$2E/$2F`, 3 cantos de pájaros del bosque), `stadium_foliaje` (`P41 $23`). |
| `temple` | `4` (`Templo`) | `$9E:A74F` | Seco DSP | `temple_cuervo` (`SONG $1D`, cuervo `"Caw!"` + cigarras crepusculares), `temple_campana` (`P42 $0A` impacto/poza del santuario). |
| `beach` | `6` (`Playa`) | `$9E:E110` | Seco DSP | Loop continuo de olas `ambiente/beach_olas` (`SONG $01`), bote blando en arena `beach_rebote` (`P42 $06`), agua `beach_agua` (`P42 $0A`), impacto cangrejo/obstáculo `beach_cangrejo` (`P42 $23`). |
| `mountain` | `8` (`Montana`) | `$9E:E39C` | Seco DSP | Loop continuo de viento alpino `ambiente/mountain_viento` (`SONG $01`), silbido cómico de caída por el risco `mountain_caida` (`P42 $0A`). |
| `hard`, `clay`, `grass`, `night` | `10,12,14,18` (`Outdoor`) | `$9F:928D` | Seco DSP | Comparten el pack exterior `$9F:928D`: aplauso cálido de estadio `outdoor_aplauso` (`P41 $2D`) y ráfagas de brisa `outdoor_brisa1/2` (`P41 $2E/$2F`). |

## Qué hay en esta carpeta

- `musica/menus.wav`: música continua de menús (33,0 s loop).
- `jingles/`: jingles de título (`jingle_f00352.wav`), transición/arranque de partido (`jingle_f01371.wav`, `jingle_f03400.wav`) y fin de partido (`jingle_saca29.wav`, reservado exclusivamente a `FIN_PARTIDO`).
- `efectos/`: golpes de raqueta (`golpe_fuerte/medio/suave/smash.wav` = `P42 $02..$05`), rebote base (`efecto_rebote.wav` = `P42 $06`), toque de red (`red_toque.wav` = `P41 $1E`), impactos en muro/obstáculo (`muro_rebote.wav` = `P42 $0D`, `muro_suave.wav` = `P42 $0E`), voces de golpe en cuerpo/caída (`cuerpo_m.wav` = `P42 $24`, `cuerpo_f.wav` = `P42 $27`), tono de árbitro (`arbitro_pitido.wav` = `P41 $20`), reacciones de público (`publico_ooh/ovacion/sorpresa.wav` = `P41 $2A..$2C`) y efectos de menú (`efecto_cursor/confirmar/cancelar.wav`).
- `efectos/voces/`: las 20 voces auténticas de tanteo y llamada del árbitro (`P41 $01..$14`: `0_15`..`40_30`, `deuce`, `adv_server`, `adv_receiver`, `let`, `game`, `game_set`).
- `efectos/canchas/`: efectos propios por cancha renderizados desde su pack ROM (incluyendo los renderizados nativos de `resort_*` con el eco S-DSP real de `SONG $1D`).
- `ambiente/`: loops continuos de entorno (`beach_olas.wav`, `mountain_viento.wav`).
