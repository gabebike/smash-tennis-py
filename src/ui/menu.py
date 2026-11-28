"""menu.py - Recreación determinista 1:1 de los menús de SNES en Pygame.
Espejo simétrico de smash-tennis-godot/src/ui/menu.gd.
"""

from __future__ import annotations

import json
import os
import random
import sys
import pygame

class Est:
    TITULO = 0
    MENU = 1
    GAME = 2
    PLAYER = 3
    COURT = 4
    SET = 5
    NEGRO = 6
    CONTROLS = 7

COMBOS = [
    [1, False, [0]],         # 1P vs Com
    [2, False, [0, 1]],      # 1P vs 2P
    [0, False, []],          # Com vs Com
    [1, True, [0]],          # 1P Com vs Com Com
    [2, True, [0, 2]],       # 1P 2P vs Com Com
    [2, True, [0, 1]],       # 1P Com vs 2P Com
    [2, True, [0, 1]],       # 1P 2P vs 3P Com
    [2, True, [0, 1]],       # 1P 2P vs 3P 4P
    [0, True, []],           # Com Com vs Com Com
]

PISTAS_MENU = [
    "resort", "stadium", "temple", "beach", "mountain",
    "grass", "hard", "clay", "night",
]

SETS_MENU = [1, 2, 3]

PANTALLA = [
    8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,
    0, 1, 2, 3, 4, 5, 6, 7,
]

NOMBRES = [
    "MIKE", "DAN", "JOHN", "DARREN", "MATT", "MARK", "PETER", "PAUL",
    "IAN", "TONY", "BRIAN", "STEVE",
    "HELEN", "SUSAN", "JULIE", "ROSE", "CAROL", "MARINA", "KIRSTY", "NINA",
]

class MenuManager:
    def __init__(self, audio_mgr=None):
        self.audio_mgr = audio_mgr
        self.estado = Est.TITULO
        self.fila_menu = 0
        self.fila_game = 0
        self.ps_fila = 0
        self.ps_col = 0
        self.ps_etapa = 0
        self.ps_fila_eleg = 0
        self.ps_col_eleg = 0
        self.fila_court = 0
        self.fila_set = 0
        self.chars = [0, 0]
        self.negro_t = 0.0

        self.m = {}
        self.tex = {}
        self._cargar_assets()

    def _cargar_assets(self):
        base_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'menu')
        medidas_path = os.path.join(base_dir, 'medidas.json')
        if os.path.exists(medidas_path):
            with open(medidas_path, 'r', encoding='utf-8') as f:
                self.m = json.load(f)

        nombres = [
            "titulo", "menu", "cursor_tri",
            "gameselect_base", "cursor_gameselect",
            "playerselect_base", "playerselect_1p", "cursor_ps_A",
            "cursor_ps_B",
            "courtselect_base", "cursor_courtselect",
            "setselect_base", "cursor_setselect",
        ]
        for nom in nombres:
            p = os.path.join(base_dir, f"{nom}.png")
            if os.path.exists(p):
                try:
                    self.tex[nom] = pygame.image.load(p).convert_alpha()
                except Exception:
                    self.tex[nom] = None
            else:
                self.tex[nom] = None

    def manejar_evento(self, e) -> dict | None:
        if e.type != pygame.KEYDOWN:
            return None

        arr = e.key in (pygame.K_UP, pygame.K_w)
        aba = e.key in (pygame.K_DOWN, pygame.K_s)
        izq = e.key in (pygame.K_LEFT, pygame.K_a)
        der = e.key in (pygame.K_RIGHT, pygame.K_d)
        conf = e.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER, pygame.K_j)
        atras = e.key in (pygame.K_BACKSPACE, pygame.K_ESCAPE, pygame.K_q)

        if self.estado == Est.TITULO:
            if conf or arr or aba or izq or der:
                if self.audio_mgr:
                    if hasattr(self.audio_mgr, 'reproducir_confirmar'): self.audio_mgr.reproducir_confirmar()
                    if hasattr(self.audio_mgr, 'reproducir_musica_menu'): self.audio_mgr.reproducir_musica_menu()
                self.estado = Est.MENU
                self.fila_menu = 0

        elif self.estado == Est.MENU:
            if arr or aba:
                delta = -1 if arr else 1
                self.fila_menu = (self.fila_menu + delta) % 4
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif conf:
                if self.fila_menu == 0:
                    if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                        self.audio_mgr.reproducir_confirmar()
                    self.estado = Est.GAME
                    self.fila_game = 0
                elif self.fila_menu == 3:
                    if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                        self.audio_mgr.reproducir_confirmar()
                    self.estado = Est.CONTROLS

        elif self.estado == Est.GAME:
            if arr or aba:
                delta = -1 if arr else 1
                self.fila_game = (self.fila_game + delta) % 9
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif conf:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
                self.estado = Est.PLAYER
                self.ps_fila = 0
                self.ps_col = 0
                self.ps_etapa = 0
                self.ps_fila_eleg = 0
                self.ps_col_eleg = 0
            elif atras:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
                self.estado = Est.MENU

        elif self.estado == Est.PLAYER:
            if arr or aba:
                delta = -1 if arr else 1
                self.ps_fila = (self.ps_fila + delta) % 10
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif izq or der:
                self.ps_col = 1 - self.ps_col
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif conf:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
                self.chars[self.ps_etapa] = PANTALLA[self.ps_fila * 2 + self.ps_col]
                if self.ps_etapa == 0:
                    self.ps_etapa = 1
                    self.ps_fila_eleg = self.ps_fila
                    self.ps_col_eleg = self.ps_col
                else:
                    self.estado = Est.COURT
                    self.fila_court = 0
            elif atras:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
                if self.ps_etapa == 1:
                    self.ps_etapa = 0
                else:
                    self.estado = Est.GAME

        elif self.estado == Est.COURT:
            if arr or aba:
                delta = -1 if arr else 1
                self.fila_court = (self.fila_court + delta) % 9
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif conf:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
                self.estado = Est.SET
                self.fila_set = 0
            elif atras:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
                self.estado = Est.PLAYER

        elif self.estado == Est.SET:
            if arr or aba:
                delta = -1 if arr else 1
                self.fila_set = (self.fila_set + delta) % 3
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif conf:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
                self.estado = Est.NEGRO
                self.negro_t = 0.0
            elif atras:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
                self.estado = Est.COURT

        elif self.estado == Est.CONTROLS:
            if conf or atras or arr or aba or izq or der:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
                self.estado = Est.MENU

        return None

    def actualizar(self, dt: float) -> dict | None:
        if self.estado == Est.NEGRO:
            self.negro_t += dt
            if self.negro_t >= 0.75:
                combo = COMBOS[self.fila_game]
                extras = [random.randrange(20), random.randrange(20)]
                return {
                    'n_humanos': combo[0],
                    'dobles': combo[1],
                    'mascara': combo[2],
                    'court_key': PISTAS_MENU[self.fila_court],
                    'sets': SETS_MENU[self.fila_set],
                    'chars': [self.chars[0], self.chars[1], extras[0], extras[1]],
                }
        return None

    def dibujar(self, screen: pygame.Surface):
        canvas = pygame.Surface((256, 224))

        if self.estado == Est.TITULO:
            t = self.tex.get("titulo")
            if t: canvas.blit(t, (0, 0))

        elif self.estado == Est.MENU:
            m_tex = self.tex.get("menu")
            if m_tex: canvas.blit(m_tex, (0, 0))
            tri = self.tex.get("cursor_tri")
            if tri and "menu" in self.m:
                tri_info = self.m["menu"]["tri"]
                filas = self.m["menu"]["filas"]
                dy = (filas[self.fila_menu][0] - filas[0][0]) if self.fila_menu < 3 else (filas[2][0] - filas[0][0] + 16)
                canvas.blit(tri, (tri_info[0], tri_info[1] + dy))
            if self.fila_menu == 3:
                font = pygame.font.SysFont('consolas', 10, bold=True)
                lbl = font.render("CONTROLS", True, (255, 255, 255))
                canvas.blit(lbl, (128 - lbl.get_width() // 2, 183))

        elif self.estado == Est.GAME:
            self._dibujar_lista(canvas, "gameselect", "cursor_gameselect", self.fila_game)

        elif self.estado == Est.PLAYER:
            self._dibujar_player(canvas)

        elif self.estado == Est.COURT:
            self._dibujar_lista(canvas, "courtselect", "cursor_courtselect", self.fila_court)

        elif self.estado == Est.SET:
            self._dibujar_lista(canvas, "setselect", "cursor_setselect", self.fila_set)

        elif self.estado == Est.NEGRO:
            canvas.fill((0, 0, 0))

        elif self.estado == Est.CONTROLS:
            self._dibujar_controls(canvas)

        sw, sh = screen.get_size()
        if (sw, sh) == (256, 224):
            screen.blit(canvas, (0, 0))
        else:
            pygame.transform.scale(canvas, (sw, sh), screen)

    def _dibujar_lista(self, canvas, nom, curs, fila):
        base = self.tex.get(f"{nom}_base")
        c_tex = self.tex.get(curs)
        if base:
            # base es 512x448 -> escalar a 256x224
            pygame.transform.smoothscale(base, (256, 224), canvas)
        if c_tex and nom in self.m:
            info = self.m[nom]
            filas = info["filas"]
            bb = info["cursor"]
            dy = filas[fila][0] - filas[0][0]
            # Coordenadas nativas 512x448 divididas por 2
            x = int(bb[0] / 2.0)
            y = int((bb[1] + dy) / 2.0)
            w = int((bb[2] - bb[0]) / 2.0)
            h = int((bb[3] - bb[1]) / 2.0)
            scaled_cursor = pygame.transform.scale(c_tex, (w, h))
            canvas.blit(scaled_cursor, (x, y))

    def _dibujar_player(self, canvas):
        base = self.tex.get("playerselect_base")
        if base:
            pygame.transform.smoothscale(base, (256, 224), canvas)
        info = self.m.get("playerselect", {})
        if not info:
            return
        t_1p = self.tex.get("playerselect_1p")
        if t_1p and "etiqueta_1p" in info:
            le = info["etiqueta_1p"]
            x, y = int(le[0] / 2.0), int(le[1] / 2.0)
            w, h = int((le[2] - le[0]) / 2.0), int((le[3] - le[1]) / 2.0)
            canvas.blit(pygame.transform.scale(t_1p, (w, h)), (x, y))

        filas = info["filas"]
        cols = info["cols"]
        cA = self.tex.get("cursor_ps_A")
        if cA:
            fA = self.ps_fila if self.ps_etapa == 0 else self.ps_fila_eleg
            cA_idx = self.ps_col if self.ps_etapa == 0 else self.ps_col_eleg
            bbA = info["cursor_A"]
            dyA = filas[fA][0] - filas[0][0]
            dxA = cols[cA_idx] - cols[0]
            xA = int((bbA[0] + dxA) / 2.0)
            yA = int((bbA[1] + dyA) / 2.0)
            wA = int((bbA[2] - bbA[0]) / 2.0)
            hA = int((bbA[3] - bbA[1]) / 2.0)
            canvas.blit(pygame.transform.scale(cA, (wA, hA)), (xA, yA))

        if self.ps_etapa == 1:
            cB = self.tex.get("cursor_ps_B")
            if cB:
                bbB = info["cursor_B"]
                dyB = filas[self.ps_fila][0] - filas[0][0]
                dxB = cols[self.ps_col] - cols[0]
                xB = int((bbB[0] + dxB) / 2.0)
                yB = int((bbB[1] + dyB) / 2.0)
                wB = int((bbB[2] - bbB[0]) / 2.0)
                hB = int((bbB[3] - bbB[1]) / 2.0)
                canvas.blit(pygame.transform.scale(cB, (wB, hB)), (xB, yB))

    def _dibujar_controls(self, canvas):
        canvas.fill((49, 82, 123))
        font_t = pygame.font.SysFont('consolas', 12, bold=True)
        font_s = pygame.font.SysFont('consolas', 9)

        t = font_t.render("CONTROLS", True, (255, 230, 50))
        canvas.blit(t, (128 - t.get_width() // 2, 8))
        pygame.draw.line(canvas, (255, 255, 255), (15, 22), (241, 22), 1)

        filas = [
            ("JUGADOR 1 (WASD)", ""),
            ("  Mover", "W / A / S / D"),
            ("  Golpe (A)", "J / ESPACIO"),
            ("  Suave (B)", "K"),
            ("  Lob (X)", "L / SHIFT"),
            ("", ""),
            ("JUGADOR 2 (FLECHAS)", ""),
            ("  Mover", "FLECHAS"),
            ("  Golpe (A)", "Z / TAB"),
            ("  Suave (B)", "X"),
            ("  Lob (X)", "C / BKSP"),
            ("", ""),
            ("ENTER / BKSP = VOLVER", "")
        ]
        y = 28
        for act, k in filas:
            if not act and not k:
                y += 5
                continue
            col_a = (255, 230, 50) if not act.startswith(" ") else (255, 255, 255)
            lbl = font_s.render(act, True, col_a)
            canvas.blit(lbl, (18, y))
            if k:
                lbl_k = font_s.render(k, True, (100, 255, 100))
                canvas.blit(lbl_k, (238 - lbl_k.get_width(), y))
            y += 11


def ejecutar_menu(screen: pygame.Surface, clock: pygame.time.Clock, audio_mgr=None) -> dict | None:
    """Bucle interactivo del menú SNES en Pygame.
    Retorna la configuración lista para Partido(...) o None si se cancela.
    """
    manager = MenuManager(audio_mgr)
    while True:
        dt = clock.tick(60) / 1000.0
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                return None
            res = manager.manejar_evento(e)
            if res is not None:
                return res

        cfg = manager.actualizar(dt)
        if cfg is not None:
            return cfg

        manager.dibujar(screen)
        pygame.display.flip()
