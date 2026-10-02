# smash-tennis-py v0.1.0 — ejecutable

## Qué hay aquí

| Archivo | Qué es |
|---|---|
| `dist\SmashTennis.exe` | El juego. Un solo fichero, no hace falta Python instalado. |
| `dist\test.exe` | La batería de comprobaciones, para verificar esta copia. |

## Cómo se juega

```
dist\SmashTennis.exe --autoplay
```

Arranca directamente en un partido **CPU contra CPU** para verlo. Es lo que
hay que usar si solo quieres mirar el progreso sin tener que jugar.

```
dist\SmashTennis.exe
```

Sin argumentos, **no** hay menú: entra directo en la demostración. El menú
existe (`--menu`) y se navega con las flechas y ENTER, pero solo con un
teclado de verdad: la entrada sintética de Windows no llega a la ventana de
pygame (ni a los menús de Avalonia de Mesen2), que es la razón por la que
las capturas de este proyecto se hacen con `PrintWindow` y no simulando
teclas.

## Controles (con `--menu`)

| Tecla | Qué hace |
|---|---|
| Flechas | mover al jugador y dirigir la pelota |
| ESPACIO | lanzar el saque |
| J | golpe fuerte (A del manual) |
| K | golpe débil (B del manual) |
| L | lob (X del manual) |
| F1 | pausa |
| ESCAPE | salir |

## Reconstruir el ejecutable

```
python empaquetar.py
```

Tarda unos 90 s. Necesita PyInstaller instalado (`python -m pip install
pyinstaller`). Si pones un `icono.ico` en la raíz, lo usa.

## Verificar que la copia funciona

```
dist\test.exe
```

Sale `TODO CORRECTO` si pasa. Es el mismo `test.py` de siempre, empaquetado.