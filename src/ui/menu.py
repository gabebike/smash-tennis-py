"""menu.py - Recreación determinista 1:1 de los menús de SNES en Pygame.
Espejo simétrico de smash-tennis-godot/src/ui/menu.gd.
"""

from __future__ import annotations

import json
import os
import random
import sys
import pygame
from ..sim import characters, controls
from ..render import sprites

class Est:
    TITULO = 0
    MENU = 1
    GAME = 2
    PLAYER = 3
    COURT = 4
    SET = 5
    NEGRO = 6
    CONTROLS = 7
    EDITOR = 8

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
    0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11,
    12, 13, 14, 15, 16, 17, 18, 19,
]

NOMBRES = [
    "MIKE", "DAN", "JOHN", "DARREN", "MATT", "MARK", "PETER", "PAUL",
    "IAN", "TONY", "BRIAN", "STEVE",
    "HELEN", "SUSAN", "JULIE", "ROSE", "CAROL", "MARINA", "KIRSTY", "NINA",
]

PS_GRUPOS_ORDEN = ["OFF", "DEF", "BAL"]

class MenuManager:
    def __init__(self, audio_mgr=None):
        self.audio_mgr = audio_mgr
        self.estado = Est.TITULO
        self.fila_menu = 0
        self.fila_game = 0
        self.ps_filas_vis = []
        self.ps_slots = []
        self.ps_sel = 0
        self.ps_scroll = 0
        self.ps_etapa = 0
        self.ps_idx_1p = 0
        self.ps_vis_1p = 0
        self.ps_col_1p = 0
        self.fila_court = 0
        self.fila_set = 0
        self.chars = [0, 0]
        self.negro_t = 0.0

        self.ed_slots = []
        self.ed_slot_pos = 0
        self.ed_ch = {}
        self.ed_campo = 0
        self.ed_editando_nombre = False
        self.ed_desde_ps = False
        self.ed_msg = ""
        self.ed_msg_t = 0.0
        self._ed_atlas_surf = None
        self._ed_surf_cerca = None
        self._ed_surf_lejos = None
        self._ed_pose_cerca = None
        self._ed_pose_lejos = None
        self._ed_prev_clave = ""
        self._ed_prev_surf = None
        self._ed_prev_lejos_surf = None

        self.ctrl_fila = 0
        self.ctrl_col = 0
        self.ctrl_scroll = 0
        self.ctrl_esperando = False
        self.ctrl_msg = ""
        self.ctrl_msg_t = 0.0

        self.m = {}
        self.tex = {}
        controls.cargar_custom()
        controls.inicializar_pads()
        self._cargar_assets()
        self._cargar_assets_editor()
        self._reconstruir_ps()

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

    def _cargar_assets_editor(self):
        anim_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'assets', 'anim')
        p_atlas = os.path.join(anim_dir, 'anim_atlas.png')
        p_json = os.path.join(anim_dir, 'anim_acciones.json')
        if os.path.exists(p_atlas):
            try:
                self._ed_atlas_surf = pygame.image.load(p_atlas).convert_alpha()
            except Exception:
                self._ed_atlas_surf = None
        if os.path.exists(p_json):
            try:
                with open(p_json, 'r', encoding='utf-8') as f:
                    doc = json.load(f)
                poses = doc.get('poses', {})
                lados = doc.get('lados', {})
                for lado in ('cerca', 'lejos'):
                    frs = lados.get(lado, {}).get('clips', {}).get('espera', {}).get('fotogramas', [])
                    if frs:
                        r = poses.get(str(frs[0][0]), {}).get('rect')
                        if isinstance(r, list) and len(r) >= 4:
                            rect = pygame.Rect(int(r[0]), int(r[1]), int(r[2]), int(r[3]))
                            if lado == 'cerca':
                                self._ed_pose_cerca = rect
                            else:
                                self._ed_pose_lejos = rect
            except Exception:
                pass

    def _reconstruir_ps(self, mantener_idx: int = -99):
        prev_idx = mantener_idx
        if prev_idx == -99:
            prev_idx = int(self.ps_slots[self.ps_sel]['idx']) if (0 <= self.ps_sel < len(self.ps_slots)) else 0
        grupos = characters.grupos_por_tipo()
        self.ps_filas_vis = []
        self.ps_slots = []

        rnd_ch = {
            'idx': -1,
            'name': "RANDOM",
            'tipo': "RND",
            'shirt': [168, 80, 240],
            'arm': 1,
            'foreback': 1,
        }
        self.ps_filas_vis.append({'tipo': 'RANDOM', 'items': [rnd_ch, None], 'grupo': 'RND', 'vr': 0})
        self.ps_slots.append({'idx': -1, 'vr': 0, 'col': 0, 'ch': rnd_ch})

        for grp in PS_GRUPOS_ORDEN:
            raw_arr = grupos.get(grp, [])
            creados_grp = [c for c in raw_arr if int(getattr(c, 'idx', 0)) >= 20]
            rom_grp = [c for c in raw_arr if int(getattr(c, 'idx', 0)) < 20]
            arr = creados_grp + rom_grp
            vr_hdr = len(self.ps_filas_vis)
            self.ps_filas_vis.append({'tipo': 'HDR', 'grupo': grp, 'cnt': len(arr), 'vr': vr_hdr})
            i = 0
            while i < len(arr):
                vr = len(self.ps_filas_vis)
                c0 = characters._char_a_dict(arr[i])
                c1 = characters._char_a_dict(arr[i + 1]) if (i + 1) < len(arr) else None
                self.ps_filas_vis.append({'tipo': 'PAR', 'items': [c0, c1], 'grupo': grp, 'vr': vr})
                self.ps_slots.append({'idx': int(c0['idx']), 'vr': vr, 'col': 0, 'ch': c0})
                if c1 is not None:
                    self.ps_slots.append({'idx': int(c1['idx']), 'vr': vr, 'col': 1, 'ch': c1})
                i += 2
        if not self.ps_slots:
            self.ps_sel = 0
            return
        self.ps_sel = 0
        for si, sl in enumerate(self.ps_slots):
            if int(sl['idx']) == prev_idx:
                self.ps_sel = si
                break
        self._ajustar_ps_scroll()

    def _ajustar_ps_scroll(self):
        if not self.ps_slots or self.ps_sel >= len(self.ps_slots):
            self.ps_scroll = 0
            return
        vr = int(self.ps_slots[self.ps_sel]['vr'])
        max_vis = 16
        if len(self.ps_filas_vis) <= max_vis:
            self.ps_scroll = 0
            return
        if vr < self.ps_scroll + 1:
            self.ps_scroll = max(0, vr - 1)
        elif vr >= self.ps_scroll + max_vis:
            self.ps_scroll = vr - max_vis + 1
        self.ps_scroll = max(0, min(len(self.ps_filas_vis) - max_vis, self.ps_scroll))

    def _mover_ps(self, d_row: int, d_col: int):
        if not self.ps_slots:
            return
        cur = self.ps_slots[self.ps_sel]
        vr = int(cur['vr'])
        col = int(cur['col'])
        if d_col != 0:
            par = self.ps_filas_vis[vr]
            if par['items'][1] is not None:
                ncol = 1 - col
                for i, sl in enumerate(self.ps_slots):
                    if int(sl['vr']) == vr and int(sl['col']) == ncol:
                        self.ps_sel = i
                        self._ajustar_ps_scroll()
                        return
            return
        if d_row != 0:
            par_rows = [int(f['vr']) for f in self.ps_filas_vis if f['tipo'] in ('PAR', 'RANDOM')]
            if not par_rows:
                return
            pos = par_rows.index(vr)
            target_vr = par_rows[(pos + d_row) % len(par_rows)]
            best = -1
            for i, sl in enumerate(self.ps_slots):
                if int(sl['vr']) == target_vr:
                    if int(sl['col']) == col:
                        best = i
                        break
                    if best < 0:
                        best = i
            if best >= 0:
                self.ps_sel = best
                self._ajustar_ps_scroll()

    def _recargar_editor_slots(self, prefer_idx: int):
        act = characters.lista_activa()
        self.ed_slots = [characters._char_a_dict(c) for c in act]
        self.ed_slot_pos = 0
        for i, sl in enumerate(self.ed_slots):
            if int(sl['idx']) == prefer_idx:
                self.ed_slot_pos = i
                break
        if self.ed_slots:
            self.ed_ch = dict(self.ed_slots[self.ed_slot_pos])
        else:
            self.ed_ch = characters._char_a_dict(characters.get(0))
        self._ed_prev_clave = ""

    def _abrir_editor(self, char_idx: int, desde_ps: bool):
        self.ed_desde_ps = desde_ps
        self.ed_editando_nombre = False
        self.ed_campo = 0
        self.ed_msg = ""
        self.ed_msg_t = 0.0
        self._recargar_editor_slots(char_idx)
        self.estado = Est.EDITOR

    def _indice_color(self, pal_arr, col) -> int:
        rgb = characters._rgb_tuple(col)
        best_i = 0
        best_d = 999999
        for i, c in enumerate(pal_arr):
            d = abs(rgb[0] - c[0]) + abs(rgb[1] - c[1]) + abs(rgb[2] - c[2])
            if d < best_d:
                best_d = d
                best_i = i
        return best_i

    def _abrir_controls(self):
        controls.cargar_custom()
        controls.inicializar_pads()
        self.ctrl_fila = 0
        self.ctrl_col = 0
        self.ctrl_scroll = 0
        self.ctrl_esperando = False
        self.ctrl_msg = ""
        self.ctrl_msg_t = 0.0
        self.estado = Est.CONTROLS

    def _ajustar_ctrl_scroll(self):
        MAX_VIS = 11
        if self.ctrl_fila < self.ctrl_scroll:
            self.ctrl_scroll = self.ctrl_fila
        elif self.ctrl_fila >= self.ctrl_scroll + MAX_VIS:
            self.ctrl_scroll = self.ctrl_fila - MAX_VIS + 1
        self.ctrl_scroll = max(0, min(22 - MAX_VIS, self.ctrl_scroll))

    def _manejar_controls_input(self, arr, aba, izq, der, conf, atras):
        TOTAL_FILAS = 22
        if arr or aba:
            self.ctrl_fila = (self.ctrl_fila + (-1 if arr else 1)) % TOTAL_FILAS
            self._ajustar_ctrl_scroll()
            if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                self.audio_mgr.reproducir_cursor()
            return
        if atras:
            if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                self.audio_mgr.reproducir_cancelar()
            self.estado = Est.MENU
            return
        if izq or der:
            delta = -1 if izq else 1
            if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                self.audio_mgr.reproducir_cursor()
            if self.ctrl_fila == 0:
                controls.ciclar_opcion_cfg("pad_estilo", delta)
            elif self.ctrl_fila == 1:
                controls.ciclar_opcion_cfg("pad_1p", delta)
            elif self.ctrl_fila == 2:
                controls.ciclar_opcion_cfg("pad_2p", delta)
            elif self.ctrl_fila == 3:
                controls.ciclar_opcion_cfg("pad_preset", delta)
                self.ctrl_msg = f"PRESET {controls.obtener_cfg()['pad_preset']}"
                self.ctrl_msg_t = 1.6
            elif 4 <= self.ctrl_fila < 20:
                self.ctrl_col = 1 - self.ctrl_col
            return
        if conf:
            if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                self.audio_mgr.reproducir_confirmar()
            if self.ctrl_fila == 0:
                controls.ciclar_opcion_cfg("pad_estilo", 1)
            elif self.ctrl_fila == 1:
                controls.ciclar_opcion_cfg("pad_1p", 1)
            elif self.ctrl_fila == 2:
                controls.ciclar_opcion_cfg("pad_2p", 1)
            elif self.ctrl_fila == 3:
                controls.ciclar_opcion_cfg("pad_preset", 1)
                self.ctrl_msg = f"PRESET {controls.obtener_cfg()['pad_preset']}"
                self.ctrl_msg_t = 1.6
            elif 4 <= self.ctrl_fila < 20:
                self.ctrl_esperando = True
                self.ctrl_msg = ""
            elif self.ctrl_fila == 20:
                controls.restaurar_defecto()
                self.ctrl_msg = "DEFECTOS OK"
                self.ctrl_msg_t = 1.6
            elif self.ctrl_fila == 21:
                self.estado = Est.MENU

    def manejar_evento(self, e) -> dict | None:
        if controls.es_evento_hotplug(e):
            controls.sincronizar_pads()
            return None

        if self.estado == Est.EDITOR and self.ed_editando_nombre:
            if e.type != pygame.KEYDOWN:
                return None
            if e.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_ESCAPE):
                self.ed_editando_nombre = False
                if not str(self.ed_ch.get('name', '')).strip():
                    self.ed_ch['name'] = "PLAYER"
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
                return None
            if e.key == pygame.K_BACKSPACE:
                nm = str(self.ed_ch.get('name', ''))
                self.ed_ch['name'] = nm[:-1]
                return None
            ch_u = getattr(e, 'unicode', '')
            if ch_u and len(ch_u) == 1:
                c_up = ch_u.upper()
                if ('A' <= c_up <= 'Z') or ('0' <= c_up <= '9') or c_up in (' ', '-'):
                    nm = str(self.ed_ch.get('name', ''))
                    if len(nm) < 8:
                        self.ed_ch['name'] = nm + c_up
            return None

        if self.estado == Est.CONTROLS and self.ctrl_esperando:
            cap = controls.capturar_evento_input(e)
            if not cap:
                return None
            act = controls.ACCIONES_ORDEN[self.ctrl_fila - 4]
            if cap["tipo"] == "cancel":
                self.ctrl_esperando = False
                self.ctrl_msg = "CANCELADO"
                self.ctrl_msg_t = 1.2
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
            elif cap["tipo"] == "key":
                controls.asignar_tecla(act, cap["valor"])
                self.ctrl_esperando = False
                self.ctrl_col = 0
                self.ctrl_msg = "TECLA GUARDADA"
                self.ctrl_msg_t = 1.6
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
            elif cap["tipo"] == "pad":
                controls.asignar_pad(act, cap["valor"])
                self.ctrl_esperando = False
                self.ctrl_col = 1
                self.ctrl_msg = "JOYSTICK OK"
                self.ctrl_msg_t = 1.6
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
            return None

        if self.estado == Est.CONTROLS and e.type == pygame.KEYDOWN:
            if e.key == pygame.K_ESCAPE:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
                self.estado = Est.MENU
                return None
            if e.key == pygame.K_DELETE and 4 <= self.ctrl_fila < 20:
                act = controls.ACCIONES_ORDEN[self.ctrl_fila - 4]
                controls.limpiar_columna(act, self.ctrl_col == 1)
                self.ctrl_msg = "LIMPIADO"
                self.ctrl_msg_t = 1.2
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
                return None

        tok = controls.normalizar_evento_entrada(e)
        if not tok:
            return None

        arr = controls.coincide_accion_token("p1_arriba", tok) or controls.coincide_accion_token("p2_arriba", tok)
        aba = controls.coincide_accion_token("p1_abajo", tok) or controls.coincide_accion_token("p2_abajo", tok)
        izq = controls.coincide_accion_token("p1_izq", tok) or controls.coincide_accion_token("p2_izq", tok)
        der = controls.coincide_accion_token("p1_der", tok) or controls.coincide_accion_token("p2_der", tok)
        conf = controls.coincide_accion_token("confirmar", tok)
        atras = controls.coincide_accion_token("atras", tok) or (tok["tipo"] == "esc")
        if self.estado == Est.CONTROLS and e.type == pygame.KEYDOWN:
            arr = arr or (e.key == pygame.K_UP)
            aba = aba or (e.key == pygame.K_DOWN)
            izq = izq or (e.key == pygame.K_LEFT)
            der = der or (e.key == pygame.K_RIGHT)
            conf = conf or (e.key in (pygame.K_RETURN, pygame.K_KP_ENTER))
            atras = atras or (e.key == pygame.K_BACKSPACE)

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
                self.fila_menu = (self.fila_menu + delta) % 5
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif (izq or der) and self.fila_menu >= 3:
                self.fila_menu = 4 if self.fila_menu == 3 else 3
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif conf:
                if self.fila_menu == 0:
                    if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                        self.audio_mgr.reproducir_confirmar()
                    self.estado = Est.GAME
                    self.fila_game = 0
                elif self.fila_menu in (2, 4):
                    if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                        self.audio_mgr.reproducir_confirmar()
                    u_idx = characters.ultimo_custom_idx()
                    ini_idx = u_idx if u_idx >= 0 else (int(self.ps_slots[self.ps_sel]['idx']) if (self.ps_slots and int(self.ps_slots[self.ps_sel]['idx']) >= 0) else 0)
                    self._abrir_editor(ini_idx, False)
                elif self.fila_menu == 3:
                    if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                        self.audio_mgr.reproducir_confirmar()
                    self._abrir_controls()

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
                pref_idx = characters.ultimo_custom_idx()
                self._reconstruir_ps(pref_idx if pref_idx >= 0 else 0)
                self.ps_etapa = 0
                self.ps_idx_1p = 0
                self.ps_vis_1p = 0
                self.ps_col_1p = 0
            elif atras:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                    self.audio_mgr.reproducir_cancelar()
                self.estado = Est.MENU

        elif self.estado == Est.PLAYER:
            if arr or aba:
                self._mover_ps(-1 if arr else 1, 0)
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif izq or der:
                self._mover_ps(0, -1 if izq else 1)
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                    self.audio_mgr.reproducir_cursor()
            elif (e.type == pygame.KEYDOWN and e.key == pygame.K_e) or (tok.get("tipo") == "pad" and tok["valor"].get("kind") == "btn" and tok["valor"].get("code") == 3):
                cur_idx = int(self.ps_slots[self.ps_sel]['idx']) if self.ps_slots else 0
                if cur_idx < 0:
                    uc = characters.ultimo_custom_idx()
                    cur_idx = uc if uc >= 0 else 0
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
                self._abrir_editor(cur_idx, True)
            elif conf and self.ps_slots:
                if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                    self.audio_mgr.reproducir_confirmar()
                sl = self.ps_slots[self.ps_sel]
                self.chars[self.ps_etapa] = int(sl['idx'])
                if self.ps_etapa == 0:
                    self.ps_etapa = 1
                    self.ps_idx_1p = int(sl['idx'])
                    self.ps_vis_1p = int(sl['vr'])
                    self.ps_col_1p = int(sl['col'])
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
            self._manejar_controls_input(arr, aba, izq, der, conf, atras)

        elif self.estado == Est.EDITOR:
            self._manejar_editor_input(arr, aba, izq, der, conf, atras)

        return None

    def _manejar_editor_input(self, arr, aba, izq, der, conf, atras):
        TOTAL_CAMPOS = 27
        if arr or aba:
            self.ed_campo = (self.ed_campo + (-1 if arr else 1)) % TOTAL_CAMPOS
            if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                self.audio_mgr.reproducir_cursor()
            return
        if atras:
            if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cancelar'):
                self.audio_mgr.reproducir_cancelar()
            if self.ed_desde_ps:
                self.estado = Est.PLAYER
                self._reconstruir_ps(int(self.ed_ch.get('idx', 0)))
            else:
                self.estado = Est.MENU
            return
        if izq or der:
            delta = -1 if izq else 1
            if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_cursor'):
                self.audio_mgr.reproducir_cursor()
            fc = self.ed_campo
            if fc == 0 and self.ed_slots:
                self.ed_slot_pos = (self.ed_slot_pos + delta) % len(self.ed_slots)
                self.ed_ch = dict(self.ed_slots[self.ed_slot_pos])
            elif fc == 2:
                ti = characters.TIPOS_ORDEN.index(characters.tipo_de(self.ed_ch))
                self.ed_ch['tipo'] = characters.TIPOS_ORDEN[(ti + delta) % 3]
            elif fc == 3:
                self.ed_ch['sex'] = 1 - int(self.ed_ch.get('sex', 1))
            elif fc == 4:
                self.ed_ch['arm'] = 1 - int(self.ed_ch.get('arm', 1))
            elif fc == 5:
                self.ed_ch['head'] = (int(self.ed_ch.get('head', 0)) + delta) % (characters.HEAD_MAX + 1)
            elif fc == 6:
                self.ed_ch['foreback'] = 1 - int(self.ed_ch.get('foreback', 1))
            elif fc == 7:
                self.ed_ch['large'] = 1 - int(self.ed_ch.get('large', 1))
            elif fc == 8:
                self.ed_ch['glasses'] = 1 - int(self.ed_ch.get('glasses', 0))
            elif fc == 9:
                self.ed_ch['headband'] = 1 - int(self.ed_ch.get('headband', 0))
            elif fc == 10:
                self.ed_ch['wristband'] = 1 - int(self.ed_ch.get('wristband', 0))
            elif fc == 11:
                self.ed_ch['socks'] = 1 - int(self.ed_ch.get('socks', 1))
            elif 12 <= fc <= 17:
                kstat = ['speed', 'power', 'control', 'spin', 'serve', 'ai'][fc - 12]
                nv = round(max(0.60, min(0.98, float(self.ed_ch.get(kstat, 0.84)) + delta * 0.02)), 2)
                self.ed_ch[kstat] = nv
            elif fc == 18:
                i_s = (self._indice_color(characters.COLORES_SHIRT, self.ed_ch.get('shirt')) + delta) % len(characters.COLORES_SHIRT)
                self.ed_ch['shirt'] = list(characters.COLORES_SHIRT[i_s])
            elif fc == 19:
                i_h = (self._indice_color(characters.COLORES_HAIR, self.ed_ch.get('hair')) + delta) % len(characters.COLORES_HAIR)
                self.ed_ch['hair'] = list(characters.COLORES_HAIR[i_h])
            elif fc == 20:
                i_k = (self._indice_color(characters.COLORES_SKIN, self.ed_ch.get('skin')) + delta) % len(characters.COLORES_SKIN)
                self.ed_ch['skin'] = list(characters.COLORES_SKIN[i_k])
            elif fc == 21:
                i_r = (self._indice_color(characters.COLORES_SHORTS, self.ed_ch.get('shorts', (255, 255, 255))) + delta) % len(characters.COLORES_SHORTS)
                self.ed_ch['shorts'] = list(characters.COLORES_SHORTS[i_r])
            elif fc == 22:
                i_a = (self._indice_color(characters.COLORES_ACC, self.ed_ch.get('acc_color', (222, 41, 33))) + delta) % len(characters.COLORES_ACC)
                self.ed_ch['acc_color'] = list(characters.COLORES_ACC[i_a])
            elif 23 <= fc <= 26:
                self.ed_campo = 23 + ((fc - 23 + delta) % 4)
            return
        if conf:
            if self.audio_mgr and hasattr(self.audio_mgr, 'reproducir_confirmar'):
                self.audio_mgr.reproducir_confirmar()
            fc = self.ed_campo
            if fc == 1:
                self.ed_editando_nombre = True
            elif fc == 2:
                ti = characters.TIPOS_ORDEN.index(characters.tipo_de(self.ed_ch))
                self.ed_ch['tipo'] = characters.TIPOS_ORDEN[(ti + 1) % 3]
            elif fc == 3:
                self.ed_ch['sex'] = 1 - int(self.ed_ch.get('sex', 1))
            elif fc == 4:
                self.ed_ch['arm'] = 1 - int(self.ed_ch.get('arm', 1))
            elif fc == 5:
                self.ed_ch['head'] = (int(self.ed_ch.get('head', 0)) + 1) % (characters.HEAD_MAX + 1)
            elif fc == 6:
                self.ed_ch['foreback'] = 1 - int(self.ed_ch.get('foreback', 1))
            elif fc == 7:
                self.ed_ch['large'] = 1 - int(self.ed_ch.get('large', 1))
            elif fc == 8:
                self.ed_ch['glasses'] = 1 - int(self.ed_ch.get('glasses', 0))
            elif fc == 9:
                self.ed_ch['headband'] = 1 - int(self.ed_ch.get('headband', 0))
            elif fc == 10:
                self.ed_ch['wristband'] = 1 - int(self.ed_ch.get('wristband', 0))
            elif fc == 11:
                self.ed_ch['socks'] = 1 - int(self.ed_ch.get('socks', 1))
            elif fc == 18:
                i_s = (self._indice_color(characters.COLORES_SHIRT, self.ed_ch.get('shirt')) + 1) % len(characters.COLORES_SHIRT)
                self.ed_ch['shirt'] = list(characters.COLORES_SHIRT[i_s])
            elif fc == 19:
                i_h = (self._indice_color(characters.COLORES_HAIR, self.ed_ch.get('hair')) + 1) % len(characters.COLORES_HAIR)
                self.ed_ch['hair'] = list(characters.COLORES_HAIR[i_h])
            elif fc == 20:
                i_k = (self._indice_color(characters.COLORES_SKIN, self.ed_ch.get('skin')) + 1) % len(characters.COLORES_SKIN)
                self.ed_ch['skin'] = list(characters.COLORES_SKIN[i_k])
            elif fc == 21:
                i_r = (self._indice_color(characters.COLORES_SHORTS, self.ed_ch.get('shorts', (255, 255, 255))) + 1) % len(characters.COLORES_SHORTS)
                self.ed_ch['shorts'] = list(characters.COLORES_SHORTS[i_r])
            elif fc == 22:
                i_a = (self._indice_color(characters.COLORES_ACC, self.ed_ch.get('acc_color', (222, 41, 33))) + 1) % len(characters.COLORES_ACC)
                self.ed_ch['acc_color'] = list(characters.COLORES_ACC[i_a])
            elif fc == 23:
                saved_idx = characters.guardar_personaje(self.ed_ch)
                _rec_idx = saved_idx
                self._recargar_editor_slots(_rec_idx)
                self._reconstruir_ps(_rec_idx)
                self.ed_msg = "GUARDADO OK"
                self.ed_msg_t = 2.0
            elif fc == 24:
                new_idx = characters.crear_personaje(self.ed_ch)
                self._recargar_editor_slots(new_idx)
                self._reconstruir_ps(new_idx)
                self.ed_msg = f"NUEVO PJ #{new_idx + 1}"
                self.ed_msg_t = 2.0
            elif fc == 25:
                tp = characters.tipo_de(self.ed_ch)
                if tp == characters.TIPO_OFF:
                    self.ed_ch.update({'speed': 0.84, 'power': 0.92, 'control': 0.78, 'spin': 0.86, 'serve': 0.94, 'ai': 0.86})
                elif tp == characters.TIPO_DEF:
                    self.ed_ch.update({'speed': 0.90, 'power': 0.76, 'control': 0.94, 'spin': 0.86, 'serve': 0.78, 'ai': 0.88})
                else:
                    self.ed_ch.update({'speed': 0.86, 'power': 0.84, 'control': 0.86, 'spin': 0.86, 'serve': 0.86, 'ai': 0.86})
                self.ed_msg = f"STATS {tp}"
                self.ed_msg_t = 1.6
            elif fc == 26:
                cidx = int(self.ed_ch.get('idx', 0))
                characters.reset_o_eliminar(cidx)
                next_i = 0 if cidx >= 20 else cidx
                self._recargar_editor_slots(next_i)
                self._reconstruir_ps(next_i)
                self.ed_msg = "ELIMINADO" if cidx >= 20 else "RESTAURADO ROM"
                self.ed_msg_t = 2.0

    def _resolver_char_idx(self, raw_idx: int) -> int:
        act = characters.lista_activa()
        if not act:
            return 0
        if raw_idx < 0:
            return int(random.choice(act).idx)
        return raw_idx

    def actualizar(self, dt: float) -> dict | None:
        if self.ed_msg_t > 0.0:
            self.ed_msg_t = max(0.0, self.ed_msg_t - dt)
            if self.ed_msg_t <= 0.0:
                self.ed_msg = ""
        if self.ctrl_msg_t > 0.0:
            self.ctrl_msg_t = max(0.0, self.ctrl_msg_t - dt)
            if self.ctrl_msg_t <= 0.0:
                self.ctrl_msg = ""
        if self.estado == Est.NEGRO:
            self.negro_t += dt
            if self.negro_t >= 0.75:
                combo = COMBOS[self.fila_game]
                act = characters.lista_activa()
                c0 = self._resolver_char_idx(int(self.chars[0]))
                c1 = self._resolver_char_idx(int(self.chars[1]))
                extras = [int(random.choice(act).idx), int(random.choice(act).idx)] if act else [0, 0]
                return {
                    'n_humanos': combo[0],
                    'dobles': combo[1],
                    'mascara': combo[2],
                    'court_key': PISTAS_MENU[self.fila_court],
                    'sets': SETS_MENU[self.fila_set],
                    'chars': [c0, c1, extras[0], extras[1]],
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
            if tri and "menu" in self.m and self.fila_menu < 3:
                tri_info = self.m["menu"]["tri"]
                filas = self.m["menu"]["filas"]
                dy = filas[self.fila_menu][0] - filas[0][0]
                canvas.blit(tri, (tri_info[0], tri_info[1] + dy))
            y_bar = 206
            f_btn = pygame.font.SysFont('consolas', 8, bold=True)
            pygame.draw.rect(canvas, (48, 82, 160) if self.fila_menu == 3 else (24, 38, 82), (34, y_bar, 90, 14))
            pygame.draw.rect(canvas, (255, 230, 50) if self.fila_menu == 3 else (130, 150, 190), (34, y_bar, 90, 14), 1)
            l_ctrl = f_btn.render("CONTROLS", True, (255, 230, 50) if self.fila_menu == 3 else (255, 255, 255))
            canvas.blit(l_ctrl, (79 - l_ctrl.get_width() // 2, y_bar + 3))
            pygame.draw.rect(canvas, (48, 82, 160) if self.fila_menu == 4 else (24, 38, 82), (132, y_bar, 90, 14))
            pygame.draw.rect(canvas, (255, 230, 50) if self.fila_menu == 4 else (130, 150, 190), (132, y_bar, 90, 14), 1)
            l_ed = f_btn.render("EDITOR PJ", True, (255, 230, 50) if self.fila_menu == 4 else (120, 235, 255))
            canvas.blit(l_ed, (177 - l_ed.get_width() // 2, y_bar + 3))
            if tri and self.fila_menu >= 3:
                cx_tri = 22 if self.fila_menu == 3 else 120
                canvas.blit(pygame.transform.scale(tri, (12, 12)), (cx_tri, y_bar + 1))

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

        elif self.estado == Est.EDITOR:
            self._dibujar_editor(canvas)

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

    def _color_grupo(self, grp: str):
        if grp == "OFF":
            return (255, 115, 75)
        if grp == "DEF":
            return (80, 220, 255)
        return (255, 220, 75)

    def _dibujar_player(self, canvas):
        base = self.tex.get("playerselect_base")
        if base:
            pygame.transform.smoothscale(base, (256, 224), canvas)
        info = self.m.get("playerselect", {})
        if not info:
            return
        if not self.ps_slots:
            self._reconstruir_ps()
        t_1p = self.tex.get("playerselect_1p")
        if t_1p and "etiqueta_1p" in info:
            le = info["etiqueta_1p"]
            x, y = int(le[0] / 2.0), int(le[1] / 2.0)
            w, h = int((le[2] - le[0]) / 2.0), int((le[3] - le[1]) / 2.0)
            canvas.blit(pygame.transform.scale(t_1p, (w, h)), (x, y))

        font7 = pygame.font.SysFont('consolas', 8, bold=True)
        font6 = pygame.font.SysFont('consolas', 7)
        pygame.draw.rect(canvas, (0, 0, 108), (19, 34, 134, 170))
        pygame.draw.rect(canvas, (60, 95, 185), (19, 34, 134, 170), 1)

        cur_slot = self.ps_slots[self.ps_sel] if self.ps_sel < len(self.ps_slots) else {}
        cur_vr = int(cur_slot.get('vr', -1))
        cur_col = int(cur_slot.get('col', -1))

        y = 36
        max_vis = 16
        end_vr = min(len(self.ps_filas_vis), self.ps_scroll + max_vis)
        for vr in range(self.ps_scroll, end_vr):
            row = self.ps_filas_vis[vr]
            rtipo = row['tipo']
            if rtipo == 'RANDOM':
                is_1p_locked = (self.ps_etapa == 1 and self.ps_vis_1p == vr and self.ps_col_1p == 0)
                is_cursor = (vr == cur_vr and cur_col == 0)
                bg_rnd = (110, 42, 165) if is_cursor else ((130, 60, 20) if is_1p_locked else (56, 22, 102))
                pygame.draw.rect(canvas, bg_rnd, (23, y, 126, 10))
                bd_rnd = (255, 225, 75) if is_cursor else (205, 130, 255)
                pygame.draw.rect(canvas, bd_rnd, (23, y, 126, 10), 1)
                pygame.draw.rect(canvas, (255, 210, 60), (25, y + 1, 9, 8))
                canvas.blit(font6.render("?", True, (0, 0, 0)), (27, y + 1))
                xr_txt = 38
                if is_1p_locked:
                    pygame.draw.rect(canvas, (255, 140, 20), (36, y + 1, 7, 8))
                    canvas.blit(font6.render("1", True, (0, 0, 0)), (37, y + 1))
                    xr_txt += 9
                    if is_cursor:
                        pygame.draw.rect(canvas, (80, 255, 150), (44, y + 1, 7, 8))
                        canvas.blit(font6.render("2", True, (0, 0, 0)), (45, y + 1))
                        xr_txt += 9
                elif is_cursor:
                    rtag = "1" if self.ps_etapa == 0 else "2"
                    rtbg = (255, 180, 40) if self.ps_etapa == 0 else (80, 255, 150)
                    pygame.draw.rect(canvas, rtbg, (36, y + 1, 7, 8))
                    canvas.blit(font6.render(rtag, True, (0, 0, 0)), (37, y + 1))
                    xr_txt += 9
                canvas.blit(font6.render("RANDOM  (AL AZAR)", True, (255, 240, 80) if is_cursor else (240, 220, 255)), (xr_txt, y + 2))
                y += 11
            elif rtipo == 'HDR':
                grp = row['grupo']
                col_g = self._color_grupo(grp)
                pygame.draw.rect(canvas, (12, 22, 72), (22, y, 128, 9))
                pygame.draw.rect(canvas, col_g, (22, y + 1, 22, 7))
                canvas.blit(font6.render(grp, True, (10, 12, 28)), (24, y + 1))
                sub = f"ATACANTE ({row['cnt']})" if grp == "OFF" else (f"DEFENSIVO ({row['cnt']})" if grp == "DEF" else f"EQUILIBRADO ({row['cnt']})")
                canvas.blit(font6.render(sub, True, col_g), (48, y + 1))
                y += 10
            else:
                items = row['items']
                for col in range(2):
                    ch = items[col]
                    if ch is None:
                        continue
                    ch_idx = int(ch.get('idx', 0))
                    is_creado = (ch_idx >= 20)
                    rx = 23 + col * 64
                    is_1p_locked = (self.ps_etapa == 1 and self.ps_vis_1p == vr and self.ps_col_1p == col)
                    is_cursor = (vr == cur_vr and col == cur_col)
                    if is_creado and not is_cursor and not is_1p_locked:
                        pygame.draw.rect(canvas, (14, 48, 118), (rx, y, 62, 9))
                        pygame.draw.rect(canvas, (70, 210, 255), (rx, y, 62, 9), 1)
                    if is_1p_locked:
                        pygame.draw.rect(canvas, (140, 75, 10), (rx, y, 62, 9))
                        pygame.draw.rect(canvas, (255, 185, 60), (rx, y, 62, 9), 1)
                    if is_cursor:
                        c_bg = (35, 95, 185) if self.ps_etapa == 0 else (25, 130, 95)
                        c_bd = (255, 220, 70) if self.ps_etapa == 0 else (120, 255, 170)
                        if is_1p_locked:
                            pygame.draw.rect(canvas, c_bg, (rx + 1, y + 1, 60, 7))
                        else:
                            pygame.draw.rect(canvas, c_bg, (rx, y, 62, 9))
                        pygame.draw.rect(canvas, c_bd, (rx, y, 62, 9), 1)
                    sh_c = characters._rgb_tuple(ch.get('shirt', (198, 0, 0)))
                    pygame.draw.rect(canvas, sh_c, (rx + 2, y + 1, 4, 7))
                    pygame.draw.rect(canvas, (220, 220, 220), (rx + 2, y + 1, 4, 7), 1)
                    x_txt = rx + 8
                    if is_1p_locked:
                        pygame.draw.rect(canvas, (255, 140, 20), (rx + 7, y + 1, 6, 7))
                        canvas.blit(font6.render("1", True, (0, 0, 0)), (rx + 8, y + 1))
                        x_txt += 8
                        if is_cursor:
                            pygame.draw.rect(canvas, (80, 255, 150), (rx + 14, y + 1, 6, 7))
                            canvas.blit(font6.render("2", True, (0, 0, 0)), (rx + 15, y + 1))
                            x_txt += 7
                    elif is_cursor:
                        tag = "1" if self.ps_etapa == 0 else "2"
                        tbg = (255, 180, 40) if self.ps_etapa == 0 else (80, 255, 150)
                        pygame.draw.rect(canvas, tbg, (rx + 7, y + 1, 6, 7))
                        canvas.blit(font6.render(tag, True, (0, 0, 0)), (rx + 8, y + 1))
                        x_txt += 8
                    nm = str(ch.get('name', ''))
                    if characters.es_custom(ch_idx):
                        nm += "*"
                    col_nm = (255, 240, 80) if is_cursor else ((130, 245, 255) if is_creado else (235, 240, 255))
                    canvas.blit(font6.render(nm, True, col_nm), (x_txt, y + 1))
                y += 10

        if self.ps_scroll > 0:
            canvas.blit(font7.render("^", True, (255, 230, 50)), (146, 36))
        if end_vr < len(self.ps_filas_vis):
            canvas.blit(font7.render("v", True, (255, 230, 50)), (146, 194))

        if cur_slot:
            hch = cur_slot['ch']
            if int(hch.get('idx', 0)) < 0:
                pygame.draw.rect(canvas, (52, 16, 86), (165, 67, 78, 49))
                pygame.draw.rect(canvas, (255, 210, 60), (167, 69, 22, 9))
                canvas.blit(font6.render("RND", True, (0, 0, 0)), (169, 69))
                canvas.blit(font6.render("RANDOM", True, (255, 255, 255)), (192, 69))
                canvas.blit(font6.render("ELIGE UN PJ", True, (235, 215, 255)), (167, 83))
                canvas.blit(font6.render("AL AZAR DEL", True, (235, 215, 255)), (167, 93))
                canvas.blit(font6.render("ROSTER ACTIVO", True, (160, 245, 210)), (167, 103))
            else:
                hgrp = characters.tipo_de(hch)
                pygame.draw.rect(canvas, (68, 8, 8), (165, 67, 78, 49))
                pygame.draw.rect(canvas, self._color_grupo(hgrp), (167, 69, 22, 9))
                canvas.blit(font6.render(hgrp, True, (0, 0, 0)), (169, 69))
                canvas.blit(font6.render(str(hch.get('name', '')), True, (255, 255, 255)), (192, 69))
                hand = ("R" if int(hch.get('arm', 1)) == 1 else "L") + " " + ("2H" if int(hch.get('foreback', 1)) == 1 else "1H")
                canvas.blit(font6.render(hand, True, (210, 220, 240)), (167, 79))
                stats_mini = [
                    ("SP", float(hch.get('speed', 0.84)), (90, 220, 255)),
                    ("PW", float(hch.get('power', 0.84)), (255, 110, 80)),
                    ("CT", float(hch.get('control', 0.84)), (110, 240, 130)),
                    ("SV", float(hch.get('serve', 0.84)), (255, 220, 80)),
                ]
                for si, (lbl_s, val_s, col_s) in enumerate(stats_mini):
                    sy = 89 + si * 6
                    canvas.blit(font6.render(lbl_s, True, (200, 200, 200)), (167, sy))
                    pygame.draw.rect(canvas, (30, 10, 10), (180, sy + 1, 56, 4))
                    fw = int(max(0.1, min(1.0, (val_s - 0.55) / 0.45)) * 56)
                    pygame.draw.rect(canvas, col_s, (180, sy + 1, fw, 4))

        pygame.draw.rect(canvas, (12, 34, 24), (16, 208, 224, 13))
        pie = font6.render("ENTER: ELEGIR   [E/Y]: EDITAR PJ   BKSP: ATRAS", True, (230, 245, 190))
        canvas.blit(pie, (128 - pie.get_width() // 2, 210))

    def _obtener_previews_editor(self, ch):
        if self._ed_atlas_surf is None:
            return (None, None)
        cl = characters.paleta_clave(ch)
        if cl == self._ed_prev_clave and self._ed_prev_surf is not None and self._ed_prev_lejos_surf is not None:
            return (self._ed_prev_surf, self._ed_prev_lejos_surf)
        if self._ed_surf_cerca is None and self._ed_pose_cerca is not None:
            self._ed_surf_cerca = self._ed_atlas_surf.subsurface(self._ed_pose_cerca).copy()
        if self._ed_surf_lejos is None and self._ed_pose_lejos is not None:
            self._ed_surf_lejos = self._ed_atlas_surf.subsurface(self._ed_pose_lejos).copy()
        if self._ed_surf_cerca is not None:
            self._ed_prev_surf = characters.aplicar_rasgos_superficie(self._ed_surf_cerca, ch, lado="cerca", forzar_rasgos=True)
        if self._ed_surf_lejos is not None:
            self._ed_prev_lejos_surf = characters.aplicar_rasgos_superficie(self._ed_surf_lejos, ch, lado="lejos", forzar_rasgos=True)
        self._ed_prev_clave = cl
        return (self._ed_prev_surf, self._ed_prev_lejos_surf)

    def _obtener_preview_editor(self, ch):
        return self._obtener_previews_editor(ch)[0]

    def _dibujar_editor(self, canvas):
        font8 = pygame.font.SysFont('consolas', 9, bold=True)
        font7 = pygame.font.SysFont('consolas', 7, bold=True)
        font6 = pygame.font.SysFont('consolas', 6)
        canvas.fill((18, 28, 56))
        pygame.draw.rect(canvas, (10, 56, 44), (4, 3, 248, 14))
        pygame.draw.rect(canvas, (90, 210, 160), (4, 3, 248, 14), 1)
        canvas.blit(font8.render("PLAYER DATA EDITOR", True, (255, 230, 80)), (10, 5))
        cidx = int(self.ed_ch.get('idx', 0))
        badge_src = "CUSTOM" if cidx >= 20 else ("EDIT" if characters.es_custom(cidx) else "ROM")
        canvas.blit(font7.render(f"#{cidx + 1:02d} {badge_src}", True, (140, 240, 255)), (190, 6))

        pygame.draw.rect(canvas, (12, 18, 38), (4, 20, 154, 185))
        pygame.draw.rect(canvas, (64, 98, 156), (4, 20, 154, 185), 1)
        h_names = characters.HEAD_NOMBRES
        grp = characters.tipo_de(self.ed_ch)
        nm_disp = str(self.ed_ch.get('name', '')) + ("_" if self.ed_editando_nombre else "")
        filas_izq = [
            ("SLOT", f"< #{cidx + 1:02d} ({self.ed_slot_pos + 1}/{max(1, len(self.ed_slots))}) >", (255, 255, 255)),
            ("NAME", nm_disp, (255, 230, 60) if self.ed_editando_nombre else (255, 255, 255)),
            ("TYPE", grp, self._color_grupo(grp)),
            ("SEX", "MAN" if int(self.ed_ch.get('sex', 1)) == 1 else "WOMAN", (255, 255, 255)),
            ("ARM", "RIGHT" if int(self.ed_ch.get('arm', 1)) == 1 else "LEFT", (160, 240, 255)),
            ("HEAD", h_names[max(0, min(characters.HEAD_MAX, int(self.ed_ch.get('head', 0))))], (255, 255, 255)),
            ("GRIP", "2-HAND" if int(self.ed_ch.get('foreback', 1)) == 1 else "1-HAND", (255, 255, 255)),
            ("SWING", "LARGE" if int(self.ed_ch.get('large', 1)) == 1 else "SMALL", (255, 255, 255)),
            ("ANTEOJOS", "SI" if int(self.ed_ch.get('glasses', 0)) == 1 else "NO", (120, 240, 255) if int(self.ed_ch.get('glasses', 0)) == 1 else (170, 180, 200)),
            ("HEADBAND", "SI" if int(self.ed_ch.get('headband', 0)) == 1 else "NO", (255, 220, 100) if int(self.ed_ch.get('headband', 0)) == 1 else (170, 180, 200)),
            ("WRISTBND", "SI" if int(self.ed_ch.get('wristband', 0)) == 1 else "NO", (255, 220, 100) if int(self.ed_ch.get('wristband', 0)) == 1 else (170, 180, 200)),
            ("SOCKS", "SI" if int(self.ed_ch.get('socks', 1)) == 1 else "NO", (220, 255, 200) if int(self.ed_ch.get('socks', 1)) == 1 else (170, 180, 200)),
        ]
        y = 22
        for i, (lbl, val, col_v) in enumerate(filas_izq):
            sel = (self.ed_campo == i)
            if sel:
                pygame.draw.rect(canvas, (42, 82, 148), (6, y, 150, 9))
            canvas.blit(font6.render(lbl, True, (255, 230, 50) if sel else (165, 190, 230)), (8, y + 1))
            canvas.blit(font6.render(val, True, col_v), (60, y + 1))
            y += 10

        stat_keys = [
            ("SPEED", "speed", (90, 220, 255)),
            ("POWER", "power", (255, 115, 80)),
            ("CONTRL", "control", (110, 240, 130)),
            ("SPIN", "spin", (220, 140, 255)),
            ("SERVE", "serve", (255, 220, 80)),
            ("AI", "ai", (200, 215, 255)),
        ]
        for si, (lbl, key, col_s) in enumerate(stat_keys):
            idx_c = 12 + si
            val = float(self.ed_ch.get(key, 0.84))
            sel = (self.ed_campo == idx_c)
            if sel:
                pygame.draw.rect(canvas, (42, 82, 148), (6, y, 150, 9))
            canvas.blit(font6.render(lbl, True, (255, 230, 50) if sel else (165, 190, 230)), (8, y + 1))
            pygame.draw.rect(canvas, (28, 36, 60), (56, y + 2, 72, 5))
            fw = int(max(0.05, min(1.0, (val - 0.58) / 0.42)) * 72)
            pygame.draw.rect(canvas, col_s, (56, y + 2, fw, 5))
            canvas.blit(font6.render(f"{int(round(val * 100.0))}", True, (255, 255, 255)), (133, y + 1))
            y += 10

        pygame.draw.rect(canvas, (24, 58, 92), (161, 20, 91, 68))
        pygame.draw.rect(canvas, (90, 140, 200), (161, 20, 91, 68), 1)
        pygame.draw.rect(canvas, (42, 92, 54), (163, 62, 87, 24))
        pygame.draw.line(canvas, (220, 220, 220), (163, 62), (250, 62), 1)
        prev_c, prev_l = self._obtener_previews_editor(self.ed_ch)
        if prev_c is not None and self._ed_pose_cerca is not None:
            sc_c = pygame.transform.scale(prev_c, (int(self._ed_pose_cerca.width * 1.5), int(self._ed_pose_cerca.height * 1.5)))
            canvas.blit(sc_c, (174, 32))
        if prev_l is not None and self._ed_pose_lejos is not None:
            sc_l = pygame.transform.scale(prev_l, (int(self._ed_pose_lejos.width * 1.5), int(self._ed_pose_lejos.height * 1.5)))
            canvas.blit(sc_l, (214, 38))
        canvas.blit(font6.render(str(self.ed_ch.get('name', '')), True, (255, 255, 255)), (165, 22))
        canvas.blit(font6.render(grp, True, self._color_grupo(grp)), (226, 22))

        col_rows = [("SHIRT", "shirt"), ("HAIR", "hair"), ("SKIN", "skin"), ("SHORT", "shorts"), ("ACCES", "acc_color")]
        cy = 91
        for ci, (lbl, key) in enumerate(col_rows):
            idx_c = 18 + ci
            sel = (self.ed_campo == idx_c)
            if sel:
                pygame.draw.rect(canvas, (42, 82, 148), (161, cy, 91, 10))
            canvas.blit(font6.render(lbl, True, (255, 230, 50) if sel else (180, 200, 235)), (164, cy + 2))
            def_sw = (222, 41, 33) if key == "acc_color" else (255, 255, 255)
            swc = characters._rgb_tuple(self.ed_ch.get(key, def_sw), def_sw)
            pygame.draw.rect(canvas, swc, (204, cy + 2, 34, 7))
            pygame.draw.rect(canvas, (255, 255, 255), (204, cy + 2, 34, 7), 1)
            canvas.blit(font6.render("<", True, (255, 255, 255)), (197, cy + 2))
            canvas.blit(font6.render(">", True, (255, 255, 255)), (241, cy + 2))
            cy += 11

        btn_names = ["GUARDAR", "+ NUEVO", f"PRESET {grp}", "BORRAR" if cidx >= 20 else "RESET"]
        for bi in range(4):
            idx_c = 23 + bi
            bx = 161 + (bi % 2) * 46
            by = 149 + (bi // 2) * 16
            sel = (self.ed_campo == idx_c)
            base_bg = (36, 125, 72) if bi == 0 else ((40, 88, 152) if bi < 3 else (130, 44, 44))
            bg = base_bg if sel else (base_bg[0] // 2, base_bg[1] // 2, base_bg[2] // 2)
            pygame.draw.rect(canvas, bg, (bx, by, 44, 14))
            pygame.draw.rect(canvas, (255, 230, 50) if sel else (150, 175, 210), (bx, by, 44, 14), 1)
            lb = font6.render(btn_names[bi], True, (255, 255, 255))
            canvas.blit(lb, (bx + (44 - lb.get_width()) // 2, by + 3))

        if self.ed_msg:
            pygame.draw.rect(canvas, (20, 110, 60), (161, 184, 91, 12))
            canvas.blit(font6.render(self.ed_msg, True, (255, 230, 50)), (166, 186))

        font5 = pygame.font.SysFont('consolas', 6)
        pygame.draw.rect(canvas, (10, 16, 36), (4, 208, 248, 13))
        pie_txt = "ESCRIBE NOMBRE + ENTER" if self.ed_editando_nombre else "ARRIBA/ABAJO | IZQ/DER | ENTER EDIT/ACC | BKSP SALIR"
        pie = font5.render(pie_txt, True, (215, 230, 255))
        canvas.blit(pie, (128 - pie.get_width() // 2, 211))

    def _dibujar_controls(self, canvas):
        font8 = pygame.font.SysFont('consolas', 9, bold=True)
        font7 = pygame.font.SysFont('consolas', 7, bold=True)
        font6 = pygame.font.SysFont('consolas', 6)
        canvas.fill((18, 28, 56))
        pygame.draw.rect(canvas, (10, 56, 44), (4, 3, 248, 17))
        pygame.draw.rect(canvas, (90, 210, 160), (4, 3, 248, 17), 1)
        canvas.blit(font8.render("CONTROLS & JOYSTICK", True, (255, 230, 80)), (9, 6))

        pads = controls.pads_conectados_info()
        pad_txt = "SIN PAD" if not pads else f"{len(pads)} PAD: {pads[0]['tipo']}"
        pad_col = (160, 175, 200) if not pads else (110, 255, 160)
        lp = font6.render(pad_txt, True, pad_col)
        canvas.blit(lp, (246 - lp.get_width(), 8))

        est_act = controls.estilo_activo()
        pygame.draw.rect(canvas, (12, 20, 44), (4, 22, 248, 11))
        canvas.blit(font6.render("ACCION", True, (165, 195, 235)), (9, 24))
        canvas.blit(font6.render("TECLADO", True, (165, 195, 235)), (114, 24))
        canvas.blit(font6.render(f"JOY ({est_act})", True, (120, 240, 255)), (179, 24))

        pygame.draw.rect(canvas, (10, 16, 36), (4, 34, 248, 171))
        pygame.draw.rect(canvas, (64, 98, 156), (4, 34, 248, 171), 1)

        cfg = controls.obtener_cfg()
        MAX_VIS = 11
        end_r = min(22, self.ctrl_scroll + MAX_VIS)
        y = 37
        for r in range(self.ctrl_scroll, end_r):
            sel = (r == self.ctrl_fila)
            if sel:
                pygame.draw.rect(canvas, (26, 52, 102), (6, y, 244, 14))
            if r < 4:
                tit = ["ESTILO PAD", "PAD JUG 1", "PAD JUG 2", "PRESET PAD"][r]
                key_c = ["pad_estilo", "pad_1p", "pad_2p", "pad_preset"][r]
                val = str(cfg.get(key_c, ""))
                if r == 0 and val == "AUTO":
                    val = f"AUTO ({est_act})"
                elif r == 0 and val == "PS":
                    val = "PLAYSTATION"
                canvas.blit(font7.render(tit, True, (255, 230, 50) if sel else (165, 225, 255)), (10, y + 3))
                pygame.draw.rect(canvas, (36, 74, 140) if sel else (18, 30, 62), (112, y + 1, 134, 12))
                if sel:
                    pygame.draw.rect(canvas, (255, 230, 50), (112, y + 1, 134, 12), 1)
                lv = font7.render(f"< {val} >", True, (255, 255, 255) if sel else (215, 235, 255))
                canvas.blit(lv, (179 - lv.get_width() // 2, y + 3))
            elif r < 20:
                act = controls.ACCIONES_ORDEN[r - 4]
                col_lbl = (225, 235, 255)
                if act.startswith("p2_"):
                    col_lbl = (170, 245, 200)
                elif not act.startswith("p1_"):
                    col_lbl = (255, 225, 130)
                if sel:
                    col_lbl = (255, 230, 50)
                canvas.blit(font7.render(controls.etiqueta_accion(act), True, col_lbl), (9, y + 3))

                wait_row = (sel and self.ctrl_esperando)
                if wait_row:
                    pygame.draw.rect(canvas, (170, 88, 12), (112, y + 1, 134, 12))
                    pygame.draw.rect(canvas, (255, 230, 50), (112, y + 1, 134, 12), 1)
                    lw = font6.render("PULSA TECLA O PAD...", True, (255, 255, 255))
                    canvas.blit(lw, (179 - lw.get_width() // 2, y + 4))
                else:
                    col_k_sel = (sel and self.ctrl_col == 0)
                    col_p_sel = (sel and self.ctrl_col == 1)
                    pygame.draw.rect(canvas, (44, 92, 165) if col_k_sel else (18, 28, 54), (112, y + 1, 63, 12))
                    if col_k_sel:
                        pygame.draw.rect(canvas, (255, 230, 50), (112, y + 1, 63, 12), 1)
                    lk = font6.render(controls.resumen_teclas(act), True, (255, 255, 255))
                    canvas.blit(lk, (143 - lk.get_width() // 2, y + 4))

                    pygame.draw.rect(canvas, (24, 118, 86) if col_p_sel else (18, 28, 54), (178, y + 1, 68, 12))
                    if col_p_sel:
                        pygame.draw.rect(canvas, (255, 230, 50), (178, y + 1, 68, 12), 1)
                    lp2 = font6.render(controls.resumen_pad(act), True, (255, 255, 255) if col_p_sel else (165, 250, 220))
                    canvas.blit(lp2, (212 - lp2.get_width() // 2, y + 4))
            else:
                is_rst = (r == 20)
                base_bg = (135, 44, 44) if is_rst else (36, 98, 138)
                bg = base_bg if sel else (base_bg[0] // 2, base_bg[1] // 2, base_bg[2] // 2)
                pygame.draw.rect(canvas, bg, (36, y + 1, 184, 12))
                pygame.draw.rect(canvas, (255, 230, 50) if sel else (140, 170, 210), (36, y + 1, 184, 12), 1)
                lb = font7.render("RESTAURAR DEFECTOS" if is_rst else "VOLVER AL MENU", True, (255, 255, 255))
                canvas.blit(lb, (128 - lb.get_width() // 2, y + 3))
            y += 15

        if self.ctrl_scroll > 0:
            canvas.blit(font7.render("^", True, (255, 230, 50)), (246, 37))
        if end_r < 22:
            canvas.blit(font7.render("v", True, (255, 230, 50)), (246, 193))

        if self.ctrl_msg:
            pygame.draw.rect(canvas, (22, 112, 58), (150, 4, 96, 14))
            lm = font6.render(self.ctrl_msg, True, (255, 230, 50))
            canvas.blit(lm, (198 - lm.get_width() // 2, 8))

        pygame.draw.rect(canvas, (10, 16, 36), (4, 208, 248, 13))
        pie_txt = "PULSA TECLA / BOTON / STICK  (ESC: CANCELAR)" if self.ctrl_esperando else "ARR/ABJ:FIL | IZQ/DER:COL | ENT:PROG | DEL:CLR | BKSP:SALIR"
        pie = font6.render(pie_txt, True, (215, 230, 255))
        canvas.blit(pie, (128 - pie.get_width() // 2, 211))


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
