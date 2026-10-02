import sys, os

# frozen = estamos dentro del .exe de PyInstaller. Ahi el directorio del
# script no existe como carpeta real, asi que sys.path no sirve de nada.
FROZEN = getattr(sys, 'frozen', False)
if FROZEN:
    os.chdir(os.path.dirname(sys.executable))
else:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.main import main

if __name__ == '__main__':
    if FROZEN and '--menu' not in sys.argv:
        # Sin el, arranca en demostracion: no hay forma de pasar el menu con
        # el teclado desde otra maquina, y es mejor una demo que un menu
        # del que no se puede salir.
        sys.argv.append('--autoplay')
    main()
