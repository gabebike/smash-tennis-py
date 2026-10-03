"""
empaquetar.py - Construir el ejecutable de Smash Tennis clone con PyInstaller.

Deja dos cosas en smash-tennis-py\\dist\\:
    SmashTennis.exe    el juego (un solo fichero, sin Python instalado)
    test.exe           la bateria de comprobaciones, para verificar la copia

Notas de por que es asi:

- `--onefile` empaqueta todo en un exe. Pide la carpeta temporal de Windows,
  asi que la primera vez tarda unos segundos en arrancar. La alternativa
  `--onedir` arranca instantaneamente pero deja una carpeta entera al lado;
  como esto es para probarlo, un solo fichero se lleva mejor a otra maquina.

- `run.py` mete el directorio del propio script en sys.path. En un exe
  congelado eso no existe como directorio real, asi que el juego arranca
  siempre con `--autoplay` cuando esta congelado: sin teclado sintetico de
  otra maquina no se puede pasar el menu, y mejor una demostracion que una
  ventana en negro.

- Se usa `--windowed` para que no salga una consola de Windows detras.

Como usarlo:
    python empaquetar.py
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
NOMBRE = 'SmashTennis'

# icono: si existe, se usa; si no, PyInstaller pone el suyo
ICONO = AQUI / 'icono.ico'


def correr(args, titulo):
    print()
    print(f'--- {titulo} ---')
    r = subprocess.run(args, cwd=str(AQUI))
    if r.returncode != 0:
        print(f'FALLO ({r.returncode}) en: {" ".join(args[:3])}')
        return False
    return True


def main():
    if not shutil.which('python'):
        print('no encuentro python en el PATH')
        return 1

    # OJO: antes era shutil.rmtree(p, ignore_errors=True), que se TRAGA el
    # fallo. Con una copia del juego corriendo, dist\SmashTennis.exe se
    # quedaba puesto, el build de PyInstaller reventaba con PermissionError, y
    # main() aun asi imprimia "Tamano: 16.7 MB" y "Para jugar: ..." con el
    # EJECUTABLE VIEJO. Ahora se comprueba.
    for d in ('build', 'dist'):
        p = AQUI / d
        if not p.is_dir():
            continue
        shutil.rmtree(p, ignore_errors=True)
        if p.is_dir():
            print(f'\nERROR: no he podido borrar {d}/.')
            if (AQUI / 'dist' / f'{NOMBRE}.exe').exists():
                print('Hay una copia del juego CORRIENDO. Ciérrala')
                print('(la ventana del juego, o el proceso SmashTennis en el')
                print('administrador de tareas) y vuelve a lanzar esto.')
                print('Si no, el ejecutable que hay en dist/ es VIEJO y no')
                print('tiene los cambios nuevos.')
            return 1
        print(f'borrando {d}/ anterior')
    spec = AQUI / f'{NOMBRE}.spec'
    if spec.exists():
        spec.unlink()

    comun = [
        '--noconfirm', '--clean',
        '--onefile',
        '--windowed',
        '--hidden-import', 'pygame',
        '--exclude-module', 'tkinter',
        '--exclude-module', 'numpy',
        '--exclude-module', 'scipy',
        '--exclude-module', 'PIL',
        '--exclude-module', 'pytest',
    ]
    if ICONO.exists():
        comun += ['--icon', str(ICONO)]
    else:
        print('sin icono.ico: se usara el icono por defecto de PyInstaller')

    ok = correr([sys.executable, '-m', 'PyInstaller'] + comun
                + ['--name', NOMBRE, 'run.py'], 'construir el juego')
    if ok:
        print(f'\nEjecutable: {AQUI / "dist" / (NOMBRE + ".exe")}')

    # La bateria de tests tambien empaquetada, para poder comprobar la copia
    ok2 = correr([sys.executable, '-m', 'PyInstaller'] + comun
                 + ['--name', 'test', 'test.py'], 'construir los tests')
    if ok2:
        print(f'Tests:      {AQUI / "dist" / "test.exe"}')

    exe = AQUI / 'dist' / (NOMBRE + '.exe')
    if not ok:
        print('\nEL JUEGO NO SE HA CONSTRUIDO. Lo de abajo NO lo uses.')
        return 1
    if not exe.exists():
        print('\nEL JUEGO NO SE HA CONSTRUIDO: no existe el ejecutable.')
        return 1
    mb = exe.stat().st_size / (1024 * 1024)
    print(f'\nTamano: {mb:.1f} MB')
    print('Para jugar:   dist\\' + NOMBRE + '.exe')
    print('Para la demo: dist\\' + NOMBRE + '.exe --autoplay')
    if not ok2:
        print('\nAviso: los tests NO se han construido, solo el juego.')
    return 0


if __name__ == '__main__':
    sys.exit(main())