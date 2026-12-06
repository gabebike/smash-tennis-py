"""
audio_manager.py - Gestor de audio para Smash Tennis (assets extraidos 1:1 de Smash Tennis EUR).

Parametros medidos del driver SPC700 "Ver S1.20*" y S-DSP del ROM:
  - Frecuencia nativa: 32000 Hz estereo 16-bit PCM.
  - Eco hardware S-DSP: activo unicamente en Resort ($9D:E204, SONG $1D):
    EON=$FF, EDL=6 (96 ms), EFB=-99, EVOL=(70,70), FIR[2]=[12,33,43,43,19,-2,-13,-7].
    Los WAVs resort_*.wav se renderizan directo por snes_spc con ese eco hardware.
  - Las otras 8 pistas operan en seco DSP con sus propios packs de muestras:
      * stadium  (LODGE, $9D:E875): 3 cantos de pajaros + follaje.
      * temple   (SHRINE, $9E:A74F): graznido de cuervo + campana/poza.
      * beach    (BEACH, $9E:E110): oleaje continuo + bote en arena + agua + cangrejo.
      * mountain (MOUNTAIN, $9E:E39C): viento alpino + silbido comico de caida.
      * hard, clay, grass, night (OUTDOOR, $9F:928D): aplauso exterior + brisa.
"""

from __future__ import annotations

from pathlib import Path
import pygame

AUDIO_DIR = Path(__file__).resolve().parent.parent.parent / "assets" / "audio"

RESORT_ECO_EDL_MS = 96
RESORT_ECO_EFB = -99
RESORT_ECO_EVOL = 70
BUS_RESORT_ECO = "SfxResort"

ALIAS_CANCHA = {
    "dura": "hard",
    "tierra": "clay",
    "cesped": "grass",
    "noche": "night",
    "montana": "mountain",
    "playa": "beach",
    "templo": "temple",
    "estadio": "stadium",
    "resort": "resort",
    "hard": "hard",
    "clay": "clay",
    "grass": "grass",
    "night": "night",
    "mountain": "mountain",
    "beach": "beach",
    "temple": "temple",
    "stadium": "stadium",
}


class AudioManager:
    def __init__(self):
        self._inicializado = False
        self._cancha_actual = ""
        self._eco_activo = False
        self._amb_timer = 0.0
        self._amb_paso = 0
        self._amb_pendiente_inicial = False
        self._voz_cola_id = ""
        self._voz_cola_timer = 0.0

        self._sfx_impacto: pygame.mixer.Sound | None = None
        self._sfx_impactos: dict[str, pygame.mixer.Sound | None] = {}
        self._sfx_rebote: pygame.mixer.Sound | None = None
        self._sfx_red: pygame.mixer.Sound | None = None
        self._sfx_muro: pygame.mixer.Sound | None = None
        self._sfx_muro_suave: pygame.mixer.Sound | None = None
        self._sfx_cuerpo_m: pygame.mixer.Sound | None = None
        self._sfx_cuerpo_f: pygame.mixer.Sound | None = None
        self._sfx_publico: pygame.mixer.Sound | None = None
        self._sfx_publico_ovacion: pygame.mixer.Sound | None = None
        self._sfx_publico_sorpresa: pygame.mixer.Sound | None = None
        self._sfx_arbitro: pygame.mixer.Sound | None = None
        self._sfx_cursor: pygame.mixer.Sound | None = None
        self._sfx_confirmar: pygame.mixer.Sound | None = None
        self._sfx_cancelar: pygame.mixer.Sound | None = None
        self._jingle_titulo: pygame.mixer.Sound | None = None
        self._jingle_partido: pygame.mixer.Sound | None = None
        self._jingle_victoria: pygame.mixer.Sound | None = None
        self._ruta_musica_menus: str | None = None
        self._voces: dict[str, pygame.mixer.Sound] = {}
        self._cancha_sounds: dict[str, dict] = {}
        self._canal_ambiente: pygame.mixer.Channel | None = None

        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=32000, size=-16, channels=2)
            pygame.mixer.set_num_channels(16)
            self._canal_ambiente = pygame.mixer.Channel(15)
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

        self._sfx_impacto = self._cargar_primer(["efectos/golpe_fuerte.wav", "efectos/efecto_f06800.wav"], 1.0)
        self._sfx_impactos = {
            "fuerte": self._sfx_impacto,
            "medio": self._cargar_primer(["efectos/golpe_medio.wav", "efectos/efecto_f06800.wav"], 1.0),
            "suave": self._cargar_primer(["efectos/golpe_suave.wav", "efectos/efecto_f06800.wav"], 0.95),
            "smash": self._cargar_primer(["efectos/golpe_smash.wav", "efectos/efecto_f06800.wav"], 1.0),
        }

        self._sfx_rebote = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_rebote.wav", 0.9)
        self._sfx_red = self._cargar_primer(["efectos/red_toque.wav", "efectos/efecto_rebote.wav"], 0.9)
        self._sfx_muro = self._cargar_primer(["efectos/muro_rebote.wav", "efectos/efecto_rebote.wav"], 0.9)
        self._sfx_muro_suave = self._cargar_primer(["efectos/muro_suave.wav", "efectos/efecto_rebote.wav"], 0.85)
        self._sfx_cuerpo_m = self._cargar_primer(["efectos/cuerpo_m.wav", "efectos/efecto_f06800.wav"], 0.95)
        self._sfx_cuerpo_f = self._cargar_primer(["efectos/cuerpo_f.wav", "efectos/efecto_f06800.wav"], 0.95)

        self._sfx_publico = self._cargar_primer(["efectos/publico_ooh.wav", "efectos/canchas/outdoor_aplauso.wav"], 0.55)
        self._sfx_publico_ovacion = self._cargar_primer(["efectos/publico_ovacion.wav", "efectos/publico_ooh.wav"], 0.6)
        self._sfx_publico_sorpresa = self._cargar_primer(["efectos/publico_sorpresa.wav", "efectos/publico_ooh.wav"], 0.55)
        self._sfx_arbitro = self._cargar_primer(["efectos/arbitro_pitido.wav", "efectos/efecto_f08200.wav"], 0.8)

        self._sfx_cursor = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_cursor.wav", 0.6)
        self._sfx_confirmar = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_confirmar.wav", 0.7)
        self._sfx_cancelar = self._cargar_sound(AUDIO_DIR / "efectos" / "efecto_cancelar.wav", 0.7)

        for vid in (
            "0_15", "0_30", "0_40", "15_0", "15_15", "15_30", "15_40",
            "30_0", "30_15", "30_30", "30_40", "40_0", "40_15", "40_30",
            "deuce", "adv_server", "adv_receiver", "let", "game", "game_set",
        ):
            s = self._cargar_sound(AUDIO_DIR / "efectos" / "voces" / f"{vid}.wav", 0.85)
            if s is not None:
                self._voces[vid] = s

        self._cancha_sounds = {
            "resort": {
                "impacto_fuerte": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_golpe_fuerte.wav", 1.0),
                "impacto_medio": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_golpe_medio.wav", 1.0),
                "impacto_suave": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_golpe_suave.wav", 0.95),
                "impacto_smash": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_golpe_smash.wav", 1.0),
                "rebote": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_rebote.wav", 0.92),
                "red": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_red.wav", 0.92),
                "muro": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_muro.wav", 0.92),
                "cuerpo_m": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_cuerpo_m.wav", 0.95),
                "cuerpo_f": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_cuerpo_f.wav", 0.95),
                "agua": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "resort_agua.wav", 0.9),
            },
            "stadium": {
                "foliaje": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "stadium_foliaje.wav", 0.72),
                "pajaros": [
                    self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "stadium_pajaro1.wav", 0.45),
                    self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "stadium_pajaro2.wav", 0.45),
                    self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "stadium_pajaro3.wav", 0.45),
                ],
            },
            "temple": {
                "cuervo": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "temple_cuervo.wav", 0.65),
                "campana": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "temple_campana.wav", 0.85),
            },
            "beach": {
                "ambiente": self._cargar_sound(AUDIO_DIR / "ambiente" / "beach_olas.wav", 0.28),
                "rebote": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "beach_rebote.wav", 0.92),
                "agua": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "beach_agua.wav", 0.90),
                "cangrejo": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "beach_cangrejo.wav", 0.88),
            },
            "mountain": {
                "ambiente": self._cargar_sound(AUDIO_DIR / "ambiente" / "mountain_viento.wav", 0.30),
                "caida": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "mountain_caida.wav", 0.90),
            },
            "outdoor": {
                "aplauso": self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "outdoor_aplauso.wav", 0.55),
                "brisas": [
                    self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "outdoor_brisa1.wav", 0.26),
                    self._cargar_sound(AUDIO_DIR / "efectos" / "canchas" / "outdoor_brisa2.wav", 0.26),
                ],
            },
        }

    def _cargar_sound(self, path: Path, vol: float = 1.0) -> pygame.mixer.Sound | None:
        if not path.is_file():
            return None
        try:
            s = pygame.mixer.Sound(str(path))
            s.set_volume(vol)
            return s
        except Exception:
            return None

    def _cargar_primer(self, rels: list[str], vol: float = 1.0) -> pygame.mixer.Sound | None:
        for rel in rels:
            s = self._cargar_sound(AUDIO_DIR / rel, vol)
            if s is not None:
                return s
        return None

    @staticmethod
    def normalizar_cancha(pista_key: str) -> str:
        k = (pista_key or "").strip().lower()
        return ALIAS_CANCHA.get(k, k)

    @staticmethod
    def obtener_perfil_cancha(pista_key: str) -> dict:
        k = AudioManager.normalizar_cancha(pista_key)
        if k == "resort":
            return {
                "key": "resort", "pack": "$9D:E204", "eco": True,
                "edl_ms": RESORT_ECO_EDL_MS, "efb": RESORT_ECO_EFB, "evol": RESORT_ECO_EVOL,
                "fir": [12, 33, 43, 43, 19, -2, -13, -7],
                "ambiente": "pool",
            }
        if k == "stadium":
            return {"key": "stadium", "pack": "$9D:E875", "eco": False, "edl_ms": 0, "efb": 0, "evol": 0, "fir": [], "ambiente": "forest_birds"}
        if k == "temple":
            return {"key": "temple", "pack": "$9E:A74F", "eco": False, "edl_ms": 0, "efb": 0, "evol": 0, "fir": [], "ambiente": "shrine_crow"}
        if k == "beach":
            return {"key": "beach", "pack": "$9E:E110", "eco": False, "edl_ms": 0, "efb": 0, "evol": 0, "fir": [], "ambiente": "ocean_surf"}
        if k == "mountain":
            return {"key": "mountain", "pack": "$9E:E39C", "eco": False, "edl_ms": 0, "efb": 0, "evol": 0, "fir": [], "ambiente": "alpine_wind"}
        return {"key": k or "hard", "pack": "$9F:928D", "eco": False, "edl_ms": 0, "efb": 0, "evol": 0, "fir": [], "ambiente": "outdoor_wind"}

    def tiene_eco_cancha(self) -> bool:
        return self._eco_activo

    def obtener_cancha_actual(self) -> str:
        return self._cancha_actual

    def configurar_cancha(self, pista_key: str, iniciar_amb: bool = True) -> None:
        self.detener_ambiente()
        self._cancha_actual = self.normalizar_cancha(pista_key)
        perfil = self.obtener_perfil_cancha(self._cancha_actual)
        self._eco_activo = bool(perfil["eco"])
        self._amb_timer = 0.0
        self._amb_paso = 0
        self._amb_pendiente_inicial = True

        if not self._inicializado or not iniciar_amb:
            return
        amb = self._cancha_sounds.get(self._cancha_actual, {}).get("ambiente")
        if amb is not None and self._canal_ambiente is not None:
            try:
                self._canal_ambiente.play(amb, loops=-1)
            except Exception:
                pass

    def detener_ambiente(self) -> None:
        self._voz_cola_id = ""
        self._voz_cola_timer = 0.0
        self._amb_timer = 0.0
        self._amb_pendiente_inicial = False
        if self._canal_ambiente is not None:
            try:
                self._canal_ambiente.stop()
            except Exception:
                pass

    def actualizar_ambiente(self, delta: float, en_juego: bool = True) -> None:
        if self._voz_cola_id:
            self._voz_cola_timer -= delta
            if self._voz_cola_timer <= 0.0:
                vid = self._voz_cola_id
                self._voz_cola_id = ""
                self._reproducir_voz(vid)

        if not en_juego or not self._cancha_actual or not self._inicializado:
            return

        self._amb_timer += delta
        if self._cancha_actual == "temple":
            umbral = 0.50 if self._amb_pendiente_inicial else 15.0
            if self._amb_timer >= umbral:
                self._amb_timer = 0.0
                self._amb_pendiente_inicial = False
                self._tocar(self._cancha_sounds.get("temple", {}).get("cuervo"))
        elif self._cancha_actual == "stadium":
            umbral = 2.4 if self._amb_pendiente_inicial else 9.0
            if self._amb_timer >= umbral:
                self._amb_timer = 0.0
                self._amb_pendiente_inicial = False
                pajaros = self._cancha_sounds.get("stadium", {}).get("pajaros", [])
                if pajaros:
                    s = pajaros[self._amb_paso % len(pajaros)]
                    self._amb_paso += 1
                    self._tocar(s)
        elif self._cancha_actual in ("hard", "clay", "grass", "night"):
            umbral = 4.5 if self._amb_pendiente_inicial else 14.0
            if self._amb_timer >= umbral:
                self._amb_timer = 0.0
                self._amb_pendiente_inicial = False
                brisas = self._cancha_sounds.get("outdoor", {}).get("brisas", [])
                if brisas:
                    s = brisas[self._amb_paso % len(brisas)]
                    self._amb_paso += 1
                    self._tocar(s)

    def _tocar(self, s: pygame.mixer.Sound | None) -> None:
        if s is not None:
            try:
                s.play()
            except Exception:
                pass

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
        self._tocar(self._jingle_titulo)

    def reproducir_jingle_partido(self) -> None:
        self._tocar(self._jingle_partido)

    def reproducir_jingle_victoria(self) -> None:
        self._tocar(self._jingle_victoria)

    @staticmethod
    def _clave_golpe(familia: str, velocidad: float) -> str:
        f = (familia or "").lower()
        if f == "smash" or velocidad >= 33.0:
            return "smash"
        if velocidad >= 26.5:
            return "fuerte"
        if velocidad >= 20.0:
            return "medio"
        return "suave"

    def reproducir_impacto(self, pitch: float = 1.0, familia: str = "", velocidad: float = 25.0) -> None:
        variante = self._clave_golpe(familia, velocidad)
        s = None
        if self._cancha_actual == "resort":
            s = self._cancha_sounds.get("resort", {}).get("impacto_" + variante)
        if s is None:
            s = self._sfx_impactos.get(variante, self._sfx_impacto)
        self._tocar(s)

    def reproducir_rebote(self, pitch: float = 1.0) -> None:
        s = self._sfx_rebote
        if self._cancha_actual == "beach":
            sb = self._cancha_sounds.get("beach", {}).get("rebote")
            if sb is not None:
                s = sb
        elif self._cancha_actual == "resort":
            sr = self._cancha_sounds.get("resort", {}).get("rebote")
            if sr is not None:
                s = sr
        self._tocar(s)

    def reproducir_red(self) -> None:
        s = self._sfx_red
        if self._cancha_actual == "resort":
            sr = self._cancha_sounds.get("resort", {}).get("red")
            if sr is not None:
                s = sr
        self._tocar(s)

    def reproducir_terreno(self, tipo: str) -> None:
        s = None
        if tipo == "wall":
            if self._cancha_actual == "resort":
                s = self._cancha_sounds.get("resort", {}).get("muro")
            elif self._cancha_actual == "stadium":
                s = self._cancha_sounds.get("stadium", {}).get("foliaje")
            if s is None:
                s = self._sfx_muro
        elif tipo == "water":
            if self._cancha_actual == "resort":
                s = self._cancha_sounds.get("resort", {}).get("agua")
            elif self._cancha_actual == "beach":
                s = self._cancha_sounds.get("beach", {}).get("agua")
            elif self._cancha_actual == "temple":
                s = self._cancha_sounds.get("temple", {}).get("campana")
            if s is None:
                s = self._cancha_sounds.get("beach", {}).get("agua") or self._sfx_muro_suave
        elif tipo == "rock":
            if self._cancha_actual == "beach":
                s = self._cancha_sounds.get("beach", {}).get("cangrejo")
            if s is None:
                s = self._sfx_muro_suave
        elif tipo == "cliff":
            if self._cancha_actual == "mountain":
                s = self._cancha_sounds.get("mountain", {}).get("caida")
            if s is None:
                s = self._sfx_muro_suave
        elif tipo == "gimmick":
            if self._cancha_actual == "beach":
                s = self._cancha_sounds.get("beach", {}).get("cangrejo")
            elif self._cancha_actual == "temple":
                s = self._cancha_sounds.get("temple", {}).get("campana")
            elif self._cancha_actual == "stadium":
                s = self._cancha_sounds.get("stadium", {}).get("foliaje")
            elif self._cancha_actual == "resort":
                s = self._cancha_sounds.get("resort", {}).get("agua")
        self._tocar(s)

    def reproducir_golpe_cuerpo(self, es_caida: bool = False, es_mujer: bool = False) -> None:
        s = None
        if self._cancha_actual == "resort":
            s = self._cancha_sounds.get("resort", {}).get("cuerpo_f" if es_mujer else "cuerpo_m")
        if s is None:
            s = self._sfx_cuerpo_f if es_mujer else self._sfx_cuerpo_m
        self._tocar(s)

    def reproducir_publico(self) -> None:
        s = self._sfx_publico
        if self._cancha_actual in ("hard", "clay", "grass", "night"):
            apl = self._cancha_sounds.get("outdoor", {}).get("aplauso")
            if apl is not None:
                s = apl
        elif self._cancha_actual == "resort" and self._sfx_publico_ovacion is not None:
            s = self._sfx_publico_ovacion
        self._tocar(s)

    def reproducir_arbitro(self, call_id=None) -> None:
        if call_id is not None and str(call_id).upper().endswith("NET") and "let" in self._voces:
            self._reproducir_voz("let")
            return
        self._tocar(self._sfx_arbitro)

    def _reproducir_voz(self, vid: str) -> None:
        self._tocar(self._voces.get(vid))

    def reproducir_voz_marcador(
        self,
        pts_srv: int,
        pts_rec: int,
        es_tiebreak: bool = False,
        es_fin_juego: bool = False,
        es_fin_set: bool = False,
        retraso: float = 0.0,
    ) -> None:
        vid = ""
        if es_fin_set:
            vid = "game_set"
        elif es_fin_juego:
            vid = "game"
        elif not es_tiebreak:
            if pts_srv >= 3 and pts_rec >= 3:
                if pts_srv == pts_rec:
                    vid = "deuce"
                elif pts_srv > pts_rec:
                    vid = "adv_server"
                else:
                    vid = "adv_receiver"
            else:
                etiquetas = {0: "0", 1: "15", 2: "30", 3: "40"}
                if pts_srv in etiquetas and pts_rec in etiquetas:
                    cand = f"{etiquetas[pts_srv]}_{etiquetas[pts_rec]}"
                    if cand in self._voces:
                        vid = cand
        if not vid or vid not in self._voces:
            return
        if retraso > 0.0:
            self._voz_cola_id = vid
            self._voz_cola_timer = retraso
        else:
            self._voz_cola_id = ""
            self._reproducir_voz(vid)

    def reproducir_cursor(self) -> None:
        self._tocar(self._sfx_cursor)

    def reproducir_confirmar(self) -> None:
        self._tocar(self._sfx_confirmar)

    def reproducir_cancelar(self) -> None:
        self._tocar(self._sfx_cancelar)
