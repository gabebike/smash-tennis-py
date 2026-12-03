"""
audio_manager.py - Gestor de audio para Smash Tennis (assets originales del ROM).

Reproduce:
  - Musica de menus continua: menus.wav (33s loop)
  - Jingle de titulo / Namco: jingle_f00352.wav (7.0s)
  - Jingle de arranque de partido: jingle_f03400.wav (6.5s)
  - Jingle de victoria / fin de partido: jingle_saca29.wav (6.8s)
  - Efecto de impacto raqueta: efecto_f06800.wav
  - Efecto de rebote suelo y red: efecto_rebote.wav (sample 26 original del ROM)
  - Efecto de publico / ovacion: efecto_f07600.wav (1.55s sostenido)
  - Efecto de arbitro / llamada: efecto_f08200.wav (2.35s silbato / aviso)
"""

from __future__ import annotations

import os
from pathlib import Path
import pygame

AUDIO_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "audio"


class AudioManager:
    def __init__(self):
        self._inicializado = False
        self._sfx_impacto: pygame.mixer.Sound | None = None
        self._sfx_rebote: pygame.mixer.Sound | None = None
        self._sfx_publico: pygame.mixer.Sound | None = None
        self._sfx_arbitro: pygame.mixer.Sound | None = None
        self._jingle_titulo: pygame.mixer.Sound | None = None
        self._jingle_partido: pygame.mixer.Sound | None = None
        self._jingle_victoria: pygame.mixer.Sound | None = None
        self._ruta_musica_menus: str | None = None

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._inicializado = True
        except Exception:
            self._inicializado = False
            return

        p_menus = AUDIO_DIR / "musica" / "menus.wav"
        if p_menus.is_file():
            self._ruta_musica_menus = str(p_menus)

        self._jingle_titulo = self._cargar_sound(AUDIO_DIR / "jingles" / "jingle_f00352.wav", 0.7)
        self._jingle_partido = self._cargar_sound(AUDIO_DIR / "jingles" / "jingle_f03400.wav", 0.7)
        self._jingle_victoria = self._cargar_sound(AUDIO_DIR / "jingles" / "jingle_saca29.wav", 0.7)
        self._sfx_impacto = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_f06800.wav", 1.0)
        self._sfx_rebote = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_rebote.wav", 0.9)
        self._sfx_publico = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_f07600.wav", 0.6)
        self._sfx_arbitro = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_f08200.wav", 0.8)
        self._sfx_cursor = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_cursor.wav", 0.6)
        self._sfx_confirmar = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_confirmar.wav", 0.7)
        self._sfx_cancelar = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_cancelar.wav", 0.7)

    def _cargar_sound(self, path: Path, vol: float = 1.0) -> pygame.mixer.Sound | None:
        if not path.is_file():
            return None
        try:
            s = pygame.mixer.Sound(str(path))
            s.set_volume(vol)
            return s
        except Exception:
            return None

    def reproducir_musica_menu(self) -> None:
        if not self._inicializado or not self._ruta_musica_menus:
            return
        try:
            pygame.mixer.music.load(self._ruta_musica_menus)
            pygame.mixer.music.set_volume(0.6)
            pygame.mixer.music.play(-1)
        except Exception:
            pass

    def detener_musica(self) -> None:
        if not self._inicializado:
            return
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass

    def reproducir_jingle_titulo(self) -> None:
        if self._jingle_titulo:
            try:
                self._jingle_titulo.play()
            except Exception:
                pass

    def reproducir_jingle_partido(self) -> None:
        if self._jingle_partido:
            try:
                self._jingle_partido.play()
            except Exception:
                pass

    def reproducir_jingle_victoria(self) -> None:
        if self._jingle_victoria:
            try:
                self._jingle_victoria.play()
            except Exception:
                pass

    def reproducir_impacto(self, pitch: float = 1.0) -> None:
        if self._sfx_impacto:
            try:
                self._sfx_impacto.play()
            except Exception:
                pass

    def reproducir_rebote(self, pitch: float = 1.0) -> None:
        if self._sfx_rebote:
            try:
                self._sfx_rebote.play()
            except Exception:
                pass

    def reproducir_golpe_cuerpo(self, es_caida: bool = False) -> None:
        self.reproducir_rebote(0.52 if es_caida else 0.65)
        self.reproducir_impacto(0.58 if es_caida else 0.68)

    def reproducir_publico(self) -> None:
        if self._sfx_publico:
            try:
                self._sfx_publico.play()
            except Exception:
                pass

    def reproducir_arbitro(self) -> None:
        if self._sfx_arbitro:
            try:
                self._sfx_arbitro.play()
            except Exception:
                pass

    def reproducir_cursor(self) -> None:
        if self._sfx_cursor:
            try:
                self._sfx_cursor.play()
            except Exception:
                pass

    def reproducir_confirmar(self) -> None:
        if self._sfx_confirmar:
            try:
                self._sfx_confirmar.play()
            except Exception:
                pass

    def reproducir_cancelar(self) -> None:
        if self._sfx_cancelar:
            try:
                self._sfx_cancelar.play()
            except Exception:
                pass
