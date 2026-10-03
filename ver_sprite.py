"""
ver_sprite.py - Saca el sprite del jugador solo, grande, para verlo.

En el fotograma completo las sombras salian como manchas enormes y sueltas,
que no es lo que deberia ser. Aqui se dibuja el sprite solo, sin pelota ni
pista, a varias alturas, para ver que hace.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import pygame

from src.render import sprites
from src.sim import characters

pygame.init()
ANCHO, ALTO = 900, 260
pant = pygame.display.set_mode((ANCHO, ALTO))
pant.fill((90, 132, 115))

ALTOS = (18, 26, 32, 38, 46, 56)
x = 20
for i, alto in enumerate(ALTOS):
    ch = characters.get(i % 20)
    sp = sprites.sprite_jugador(ch, alto)
    print(f'  pedido {alto:3d} px -> lienzo {sp.get_width():3d} x '
          f'{sp.get_height():3d}   (el cuerpo deberia medir {alto} px)')
    # la base del cuerpo va sobre una linea de referencia
    pygame.draw.line(pant, (255, 0, 0), (x, ALTO - 40), (x + 70, ALTO - 40), 1)
    pant.blit(sp, (x, ALTO - 40 - sp.get_height() + sp.get_height() * 0))
    x += sp.get_width() + 18

pygame.image.save(pant, 'sprite_sheet.png')
print(f'\n  -> sprite_sheet.png')
