"""controls.py - Controles programables (teclado + joystick XInput / PlayStation).
Espejo simetrico de smash-tennis-godot/src/sim/controls.gd.
"""

from __future__ import annotations

import copy
import json
import os
import pygame

RUTA_CUSTOM = os.path.join(os.path.expanduser("~"), ".smash_tennis", "controles_custom.json")
PAD_DEADZONE = 0.35
PAD_CAPTURA_UMBRAL = 0.60

ESTILOS_PAD = ["AUTO", "XINPUT", "PS"]
ASIG_OPCIONES = ["AUTO", "JOY0", "JOY1", "TODOS", "OFF"]
PRESETS_PAD = ["ESTANDAR", "GATILLOS", "CLASICO"]

ACCIONES_ORDEN = [
    "p1_arriba", "p1_abajo", "p1_izq", "p1_der",
    "p1_fuerte", "p1_suave", "p1_globo",
    "p2_arriba", "p2_abajo", "p2_izq", "p2_der",
    "p2_fuerte", "p2_suave", "p2_globo",
    "confirmar", "atras",
]

ETIQUETAS = {
    "p1_arriba": "1P ARRIBA",
    "p1_abajo": "1P ABAJO",
    "p1_izq": "1P IZQ",
    "p1_der": "1P DER",
    "p1_fuerte": "1P FUERTE (A)",
    "p1_suave": "1P SUAVE (B)",
    "p1_globo": "1P GLOBO (X)",
    "p2_arriba": "2P ARRIBA",
    "p2_abajo": "2P ABAJO",
    "p2_izq": "2P IZQ",
    "p2_der": "2P DER",
    "p2_fuerte": "2P FUERTE (A)",
    "p2_suave": "2P SUAVE (B)",
    "p2_globo": "2P GLOBO (X)",
    "confirmar": "MENU OK",
    "atras": "MENU ATRAS",
}


class _CtrlStore:
    loaded: bool = False
    ruta: str = ""
    cfg: dict = {}


class _PadRuntime:
    init_done: bool = False
    controllers: list = []      # lista de dicts: {slot, inst_id, ctrl, joy, is_ctrl, nombre, guid, tipo}
    ctrl_inst_ids: set = set()
    axis_prev: dict = {}        # (slot, axis) -> int (-1/0/1)
    hat_prev: dict = {}         # slot -> (hx, hy)


def _construir_tabla_teclas() -> dict[str, tuple[int, ...]]:
    t: dict[str, tuple[int, ...]] = {
        "SPACE": (pygame.K_SPACE,),
        "ENTER": (pygame.K_RETURN,),
        "KP_ENTER": (pygame.K_KP_ENTER,),
        "BACKSPACE": (pygame.K_BACKSPACE,),
        "TAB": (pygame.K_TAB,),
        "BACKTAB": (pygame.K_TAB,),
        "SHIFT": (pygame.K_LSHIFT, pygame.K_RSHIFT),
        "CTRL": (pygame.K_LCTRL, pygame.K_RCTRL),
        "ALT": (pygame.K_LALT, pygame.K_RALT),
        "ESC": (pygame.K_ESCAPE,),
        "UP": (pygame.K_UP,),
        "DOWN": (pygame.K_DOWN,),
        "LEFT": (pygame.K_LEFT,),
        "RIGHT": (pygame.K_RIGHT,),
        "INS": (pygame.K_INSERT,),
        "DEL": (pygame.K_DELETE,),
        "HOME": (pygame.K_HOME,),
        "END": (pygame.K_END,),
        "PGUP": (pygame.K_PAGEUP,),
        "PGDN": (pygame.K_PAGEDOWN,),
        "COMMA": (pygame.K_COMMA,),
        "PERIOD": (pygame.K_PERIOD,),
        "MINUS": (pygame.K_MINUS,),
        "EQUAL": (pygame.K_EQUALS,),
        "SLASH": (pygame.K_SLASH,),
        "SEMICOLON": (pygame.K_SEMICOLON,),
        "BRACKETLEFT": (pygame.K_LEFTBRACKET,),
        "BRACKETRIGHT": (pygame.K_RIGHTBRACKET,),
        "BACKSLASH": (pygame.K_BACKSLASH,),
    }
    for c in range(ord("A"), ord("Z") + 1):
        kc = getattr(pygame, f"K_{chr(c).lower()}", None)
        if kc is not None:
            t[chr(c)] = (kc,)
    for d in range(10):
        kc = getattr(pygame, f"K_{d}", None)
        if kc is not None:
            t[str(d)] = (kc,)
    for fi in range(1, 13):
        kc = getattr(pygame, f"K_F{fi}", None)
        if kc is not None:
            t[f"F{fi}"] = (kc,)
    for kp in range(10):
        kc = getattr(pygame, f"K_KP{kp}", None)
        if kc is not None:
            t[f"KP{kp}"] = (kc,)
    return t


_TABLA_TECLAS = _construir_tabla_teclas()


def keycode_a_nombre(code: int, mod: int = 0) -> str:
    if code == pygame.K_TAB and (mod & pygame.KMOD_SHIFT):
        return "BACKTAB"
    for nom, codes in _TABLA_TECLAS.items():
        if nom == "BACKTAB":
            continue
        if code in codes:
            return nom
    if code <= 0:
        return "---"
    return f"PY_{code}"


def nombre_a_keycodes(nombre: str) -> tuple[int, ...]:
    u = str(nombre).strip().upper()
    if u in _TABLA_TECLAS:
        return _TABLA_TECLAS[u]
    if u.startswith("PY_"):
        try:
            return (int(u[3:]),)
        except Exception:
            return ()
    return ()


def etiqueta_tecla(nombre: str) -> str:
    u = str(nombre).strip().upper()
    cortos = {
        "SPACE": "SPC",
        "ENTER": "ENT",
        "KP_ENTER": "KENT",
        "BACKSPACE": "BKSP",
        "BACKTAB": "BTAB",
        "SHIFT": "SHF",
        "UP": "ARR",
        "DOWN": "ABJ",
        "LEFT": "IZQ",
        "RIGHT": "DER",
        "ESCAPE": "ESC",
        "DELETE": "DEL",
    }
    if u in cortos:
        return cortos[u]
    if u.startswith("PY_"):
        try:
            return pygame.key.name(int(u[3:])).upper()[:5] or u
        except Exception:
            return u[:5]
    return u[:5]


def _btn(code: int) -> dict:
    return {"kind": "btn", "code": int(code), "dir": 0}


def _axis(code: int, direction: int) -> dict:
    return {"kind": "axis", "code": int(code), "dir": 1 if direction >= 0 else -1}


def _preset_pad_para(nombre: str) -> dict:
    d = {
        "p1_arriba": [_btn(11), _axis(1, -1)],
        "p1_abajo": [_btn(12), _axis(1, 1)],
        "p1_izq": [_btn(13), _axis(0, -1)],
        "p1_der": [_btn(14), _axis(0, 1)],
        "p2_arriba": [_btn(11), _axis(1, -1)],
        "p2_abajo": [_btn(12), _axis(1, 1)],
        "p2_izq": [_btn(13), _axis(0, -1)],
        "p2_der": [_btn(14), _axis(0, 1)],
        "confirmar": [_btn(0), _btn(6)],
        "atras": [_btn(1), _btn(4)],
    }
    p = str(nombre).upper()
    if p == "GATILLOS":
        d["p1_fuerte"] = [_btn(10)]
        d["p1_suave"] = [_btn(0)]
        d["p1_globo"] = [_btn(9)]
        d["p2_fuerte"] = [_btn(10)]
        d["p2_suave"] = [_btn(0)]
        d["p2_globo"] = [_btn(9)]
    elif p == "CLASICO":
        d["p1_fuerte"] = [_btn(0)]
        d["p1_suave"] = [_btn(2)]
        d["p1_globo"] = [_btn(3)]
        d["p2_fuerte"] = [_btn(0)]
        d["p2_suave"] = [_btn(2)]
        d["p2_globo"] = [_btn(3)]
    else:
        d["p1_fuerte"] = [_btn(0)]
        d["p1_suave"] = [_btn(1)]
        d["p1_globo"] = [_btn(2)]
        d["p2_fuerte"] = [_btn(0)]
        d["p2_suave"] = [_btn(1)]
        d["p2_globo"] = [_btn(2)]
    return d


def cfg_defecto() -> dict:
    pads = _preset_pad_para("ESTANDAR")
    keys = {
        "p1_arriba": ["W"],
        "p1_abajo": ["S"],
        "p1_izq": ["A", "Q"],
        "p1_der": ["D"],
        "p1_fuerte": ["J", "Z", "SPACE"],
        "p1_suave": ["K", "X"],
        "p1_globo": ["L", "C", "SHIFT"],
        "p2_arriba": ["UP"],
        "p2_abajo": ["DOWN"],
        "p2_izq": ["LEFT"],
        "p2_der": ["RIGHT"],
        "p2_fuerte": ["Z", "TAB"],
        "p2_suave": ["X"],
        "p2_globo": ["C", "BACKTAB"],
        "confirmar": ["ENTER", "SPACE", "TAB"],
        "atras": ["BACKSPACE"],
    }
    acc = {}
    for a in ACCIONES_ORDEN:
        acc[a] = {
            "keys": list(keys.get(a, [])),
            "pads": copy.deepcopy(pads.get(a, [])),
        }
    return {
        "pad_estilo": "AUTO",
        "pad_1p": "AUTO",
        "pad_2p": "AUTO",
        "pad_preset": "ESTANDAR",
        "acciones": acc,
    }


def _ruta_actual() -> str:
    return _CtrlStore.ruta if _CtrlStore.ruta else RUTA_CUSTOM


def establecer_ruta_custom(ruta: str):
    _CtrlStore.ruta = str(ruta)
    _CtrlStore.loaded = False
    _CtrlStore.cfg = {}


def _normalizar_pad_item(raw) -> dict:
    if not isinstance(raw, dict):
        return {}
    k = str(raw.get("kind", "btn"))
    if k not in ("btn", "axis", "jbtn"):
        return {}
    return {
        "kind": k,
        "code": int(raw.get("code", 0)),
        "dir": int(raw.get("dir", 0)),
    }


def _normalizar_cfg(raw: dict) -> dict:
    d = cfg_defecto()
    est = str(raw.get("pad_estilo", "AUTO")).upper()
    if est in ESTILOS_PAD:
        d["pad_estilo"] = est
    for pk in ("pad_1p", "pad_2p"):
        pv = str(raw.get(pk, "AUTO")).upper()
        if pv in ASIG_OPCIONES:
            d[pk] = pv
    pr = str(raw.get("pad_preset", "ESTANDAR")).upper()
    if pr in PRESETS_PAD:
        d["pad_preset"] = pr
    acc_in = raw.get("acciones") or {}
    if isinstance(acc_in, dict):
        for a in ACCIONES_ORDEN:
            entry = acc_in.get(a)
            if isinstance(entry, dict):
                if isinstance(entry.get("keys"), list):
                    ks = []
                    for kv in entry["keys"]:
                        kn = str(kv).strip().upper()
                        if kn and kn not in ks:
                            ks.append(kn)
                    d["acciones"][a]["keys"] = ks
                if isinstance(entry.get("pads"), list):
                    ps = []
                    for pv in entry["pads"]:
                        np = _normalizar_pad_item(pv)
                        if np:
                            ps.append(np)
                    d["acciones"][a]["pads"] = ps
    return d


def cargar_custom(forzar: bool = False):
    if _CtrlStore.loaded and not forzar:
        return
    _CtrlStore.loaded = True
    _CtrlStore.cfg = cfg_defecto()
    ruta = _ruta_actual()
    if not os.path.exists(ruta):
        return
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            parsed = json.load(f)
        if isinstance(parsed, dict):
            _CtrlStore.cfg = _normalizar_cfg(parsed)
    except Exception:
        pass


def guardar_custom() -> bool:
    cargar_custom()
    ruta = _ruta_actual()
    try:
        d = os.path.dirname(ruta)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(_CtrlStore.cfg, f, indent=2)
        return True
    except Exception:
        return False


def obtener_cfg() -> dict:
    cargar_custom()
    return _CtrlStore.cfg


def etiqueta_accion(accion: str) -> str:
    return ETIQUETAS.get(accion, accion.upper())


def clasificar_tipo_pad_nombre(nombre: str, guid: str = "") -> str:
    txt = (str(nombre) + " " + str(guid)).lower()
    if any(t in txt for t in ("sony", "playstation", "dualshock", "dualsense", "ps3", "ps4", "ps5", "sixaxis", "054c")):
        return "PS"
    if any(t in txt for t in ("xbox", "xinput", "x-box", "360", "series", "045e")):
        return "XINPUT"
    return "XINPUT"


def inicializar_pads():
    if _PadRuntime.init_done:
        return
    _PadRuntime.init_done = True
    try:
        if not pygame.joystick.get_init():
            pygame.joystick.init()
    except Exception:
        pass
    try:
        from pygame._sdl2 import controller
        if not controller.get_init():
            controller.init()
    except Exception:
        pass
    sincronizar_pads()


def sincronizar_pads():
    for rec in _PadRuntime.controllers:
        try:
            if rec.get("ctrl") is not None:
                rec["ctrl"].quit()
            elif rec.get("joy") is not None:
                rec["joy"].quit()
        except Exception:
            pass
    _PadRuntime.controllers = []
    _PadRuntime.ctrl_inst_ids = set()
    _PadRuntime.axis_prev = {}
    _PadRuntime.hat_prev = {}
    try:
        from pygame._sdl2 import controller
        has_ctrl_mod = True
    except Exception:
        controller = None
        has_ctrl_mod = False
    try:
        cnt = pygame.joystick.get_count()
    except Exception:
        cnt = 0
    for i in range(cnt):
        is_c = bool(has_ctrl_mod and controller.is_controller(i))
        try:
            if is_c:
                ctrl = controller.Controller(i)
                joy = ctrl.as_joystick()
                inst_id = joy.get_instance_id()
                nom = ctrl.name or joy.get_name()
                guid = joy.get_guid()
                _PadRuntime.ctrl_inst_ids.add(inst_id)
                _PadRuntime.controllers.append({
                    "slot": i,
                    "inst_id": inst_id,
                    "ctrl": ctrl,
                    "joy": joy,
                    "is_ctrl": True,
                    "nombre": nom,
                    "guid": guid,
                    "tipo": clasificar_tipo_pad_nombre(nom, guid),
                })
            else:
                joy = pygame.joystick.Joystick(i)
                joy.init()
                inst_id = joy.get_instance_id()
                nom = joy.get_name()
                guid = joy.get_guid()
                _PadRuntime.controllers.append({
                    "slot": i,
                    "inst_id": inst_id,
                    "ctrl": None,
                    "joy": joy,
                    "is_ctrl": False,
                    "nombre": nom,
                    "guid": guid,
                    "tipo": clasificar_tipo_pad_nombre(nom, guid),
                })
        except Exception:
            pass


def pads_conectados_info() -> list[dict]:
    inicializar_pads()
    return [
        {"dev": rec["slot"], "inst_id": rec["inst_id"], "nombre": rec["nombre"], "tipo": rec["tipo"], "conocido": rec["is_ctrl"]}
        for rec in _PadRuntime.controllers
    ]


def estilo_activo() -> str:
    cfg = obtener_cfg()
    est = str(cfg.get("pad_estilo", "AUTO"))
    if est != "AUTO":
        return est
    pads = pads_conectados_info()
    return pads[0]["tipo"] if pads else "XINPUT"


def _slots_para_jugador(jug: int) -> set[int] | None:
    cfg = obtener_cfg()
    asig = str(cfg.get("pad_1p" if jug == 1 else "pad_2p", "AUTO"))
    pads = _PadRuntime.controllers
    if asig == "OFF":
        return set()
    if asig == "TODOS":
        return None  # cualquiera
    if asig == "JOY0":
        return {pads[0]["slot"]} if len(pads) >= 1 else {0}
    if asig == "JOY1":
        return {pads[1]["slot"]} if len(pads) >= 2 else {1}
    if jug == 1:
        return {pads[0]["slot"]} if len(pads) >= 1 else None
    return {pads[1]["slot"]} if len(pads) >= 2 else set()


def _slots_de_accion(accion: str) -> set[int] | None:
    if accion.startswith("p1_"):
        return _slots_para_jugador(1)
    if accion.startswith("p2_"):
        return _slots_para_jugador(2)
    return None


def _slot_de_inst_id(inst_id: int) -> int | None:
    for rec in _PadRuntime.controllers:
        if rec["inst_id"] == inst_id:
            return int(rec["slot"])
    return None


def nombre_pad_corto(p: dict, estilo: str = "") -> str:
    st = estilo if estilo else estilo_activo()
    kind = str(p.get("kind", "btn"))
    code = int(p.get("code", 0))
    d = int(p.get("dir", 0))
    if kind == "jbtn":
        return f"JB{code}"
    if kind == "axis":
        if code == 4:
            return "L2" if st == "PS" else "LT"
        if code == 5:
            return "R2" if st == "PS" else "RT"
        if code == 0:
            return "ST-IZQ" if d < 0 else "ST-DER"
        if code == 1:
            return "ST-ARR" if d < 0 else "ST-ABJ"
        if code == 2:
            return "RS-IZQ" if d < 0 else "RS-DER"
        if code == 3:
            return "RS-ARR" if d < 0 else "RS-ABJ"
        return f"AX{code}{'+' if d >= 0 else '-'}"
    ps_btns = {
        0: "CRUZ", 1: "CIRC", 2: "CUAD", 3: "TRIA",
        4: "SHARE", 5: "PS", 6: "OPT", 7: "L3", 8: "R3",
        9: "L1", 10: "R1", 11: "DP-ARR", 12: "DP-ABJ", 13: "DP-IZQ", 14: "DP-DER",
    }
    xb_btns = {
        0: "BTN A", 1: "BTN B", 2: "BTN X", 3: "BTN Y",
        4: "BACK", 5: "GUIDE", 6: "START", 7: "LS", 8: "RS",
        9: "LB", 10: "RB", 11: "DP-ARR", 12: "DP-ABJ", 13: "DP-IZQ", 14: "DP-DER",
    }
    tabla = ps_btns if st == "PS" else xb_btns
    return tabla.get(code, f"B{code}")


def resumen_teclas(accion: str) -> str:
    ks = obtener_cfg()["acciones"][accion]["keys"]
    if not ks:
        return "---"
    return "/".join(etiqueta_tecla(k) for k in ks[:2])


def resumen_pad(accion: str) -> str:
    st = estilo_activo()
    ps = obtener_cfg()["acciones"][accion]["pads"]
    if not ps:
        return "---"
    return "/".join(nombre_pad_corto(p, st) for p in ps[:2])


def asignar_tecla(accion: str, key_str: str):
    cfg = obtener_cfg()
    if accion not in cfg["acciones"]:
        return
    cfg["acciones"][accion]["keys"] = [key_str]
    guardar_custom()


def asignar_pad(accion: str, pad_dict: dict):
    cfg = obtener_cfg()
    if accion not in cfg["acciones"]:
        return
    np = _normalizar_pad_item(pad_dict)
    if np:
        cfg["acciones"][accion]["pads"] = [np]
        guardar_custom()


def limpiar_columna(accion: str, es_pad: bool):
    cfg = obtener_cfg()
    if accion not in cfg["acciones"]:
        return
    cfg["acciones"][accion]["pads" if es_pad else "keys"] = []
    guardar_custom()


def ciclar_opcion_cfg(clave: str, delta: int):
    cfg = obtener_cfg()
    ops = ESTILOS_PAD if clave == "pad_estilo" else (PRESETS_PAD if clave == "pad_preset" else ASIG_OPCIONES)
    cur = ops.index(str(cfg.get(clave, ops[0]))) if str(cfg.get(clave, ops[0])) in ops else 0
    nxt = ops[(cur + delta) % len(ops)]
    cfg[clave] = nxt
    if clave == "pad_preset":
        pmap = _preset_pad_para(nxt)
        for a, val in pmap.items():
            cfg["acciones"][a]["pads"] = copy.deepcopy(val)
    guardar_custom()


def restaurar_defecto():
    _CtrlStore.loaded = True
    _CtrlStore.cfg = cfg_defecto()
    guardar_custom()


def es_evento_hotplug(e) -> bool:
    hot_types = tuple(
        getattr(pygame, n) for n in (
            "CONTROLLERDEVICEADDED", "CONTROLLERDEVICEREMOVED",
            "JOYDEVICEADDED", "JOYDEVICEREMOVED",
        )
        if hasattr(pygame, n)
    )
    return e.type in hot_types


def normalizar_evento_entrada(e) -> dict:
    """Convierte evento Pygame (KEYDOWN o GameController/Joystick) en token canonico con edge."""
    if e.type == pygame.KEYDOWN:
        if e.key == pygame.K_ESCAPE:
            return {"tipo": "esc"}
        nom = keycode_a_nombre(e.key, getattr(e, "mod", 0))
        return {"tipo": "key", "valor": nom, "key": e.key, "mod": getattr(e, "mod", 0)}

    if hasattr(pygame, "CONTROLLERBUTTONDOWN") and e.type == pygame.CONTROLLERBUTTONDOWN:
        slot = _slot_de_inst_id(getattr(e, "instance_id", -1))
        if slot is None:
            slot = getattr(e, "which", 0)
        return {"tipo": "pad", "valor": _btn(int(e.button)), "slot": slot}

    if hasattr(pygame, "CONTROLLERAXISMOTION") and e.type == pygame.CONTROLLERAXISMOTION:
        slot = _slot_de_inst_id(getattr(e, "instance_id", -1))
        if slot is None:
            slot = getattr(e, "which", 0)
        ax = int(e.axis)
        val_f = float(e.value) / 32767.0
        cur_dir = 1 if val_f >= PAD_DEADZONE else (-1 if val_f <= -PAD_DEADZONE else 0)
        prev_dir = _PadRuntime.axis_prev.get((slot, ax), 0)
        _PadRuntime.axis_prev[(slot, ax)] = cur_dir
        if cur_dir != 0 and cur_dir != prev_dir:
            if ax in (4, 5) and cur_dir < 0:
                return {}
            return {
                "tipo": "pad",
                "valor": _axis(ax, cur_dir),
                "slot": slot,
                "strong": abs(val_f) >= PAD_CAPTURA_UMBRAL,
            }
        return {}

    if e.type == pygame.JOYBUTTONDOWN:
        inst = getattr(e, "instance_id", -1)
        if inst in _PadRuntime.ctrl_inst_ids:
            return {}
        slot = _slot_de_inst_id(inst)
        if slot is None:
            slot = getattr(e, "joy", 0)
        return {"tipo": "pad", "valor": {"kind": "jbtn", "code": int(e.button), "dir": 0}, "slot": slot}

    if e.type == pygame.JOYHATMOTION:
        inst = getattr(e, "instance_id", -1)
        if inst in _PadRuntime.ctrl_inst_ids:
            return {}
        slot = _slot_de_inst_id(inst)
        if slot is None:
            slot = getattr(e, "joy", 0)
        hx, hy = e.value
        px, py = _PadRuntime.hat_prev.get(slot, (0, 0))
        _PadRuntime.hat_prev[slot] = (hx, hy)
        if hy > 0 and py <= 0:
            return {"tipo": "pad", "valor": _btn(11), "slot": slot}
        if hy < 0 and py >= 0:
            return {"tipo": "pad", "valor": _btn(12), "slot": slot}
        if hx < 0 and px >= 0:
            return {"tipo": "pad", "valor": _btn(13), "slot": slot}
        if hx > 0 and px <= 0:
            return {"tipo": "pad", "valor": _btn(14), "slot": slot}
        return {}

    if e.type == pygame.JOYAXISMOTION:
        inst = getattr(e, "instance_id", -1)
        if inst in _PadRuntime.ctrl_inst_ids:
            return {}
        slot = _slot_de_inst_id(inst)
        if slot is None:
            slot = getattr(e, "joy", 0)
        ax = int(e.axis)
        val_f = float(e.value)
        cur_dir = 1 if val_f >= PAD_DEADZONE else (-1 if val_f <= -PAD_DEADZONE else 0)
        prev_dir = _PadRuntime.axis_prev.get((slot, ax), 0)
        _PadRuntime.axis_prev[(slot, ax)] = cur_dir
        if cur_dir != 0 and cur_dir != prev_dir:
            return {
                "tipo": "pad",
                "valor": _axis(ax, cur_dir),
                "slot": slot,
                "strong": abs(val_f) >= PAD_CAPTURA_UMBRAL,
            }
    return {}


def capturar_evento_input(e) -> dict:
    tok = normalizar_evento_entrada(e)
    if not tok:
        return {}
    if tok["tipo"] == "esc":
        return {"tipo": "cancel"}
    if tok["tipo"] == "key":
        return {"tipo": "key", "valor": tok["valor"]}
    if tok["tipo"] == "pad":
        v = tok["valor"]
        if v["kind"] == "axis" and not tok.get("strong", True):
            return {}
        return {"tipo": "pad", "valor": v}
    return {}


def coincide_accion_token(accion: str, tok: dict) -> bool:
    if not tok:
        return False
    cfg = obtener_cfg()
    entry = cfg["acciones"].get(accion)
    if not entry:
        return False
    if tok["tipo"] == "key":
        k_val = tok["valor"]
        if k_val in entry["keys"]:
            return True
        if k_val == "BACKTAB" and "TAB" in entry["keys"]:
            return True
        return False
    if tok["tipo"] == "pad":
        slots = _slots_de_accion(accion)
        if slots is not None and tok.get("slot", 0) not in slots:
            return False
        tv = tok["valor"]
        for p in entry["pads"]:
            if p["kind"] == tv["kind"] and int(p["code"]) == int(tv["code"]):
                if p["kind"] != "axis" or int(p["dir"]) == int(tv["dir"]):
                    return True
        return False
    return False


def es_accion_activa(accion: str, teclas) -> bool:
    cfg = obtener_cfg()
    entry = cfg["acciones"].get(accion)
    if not entry:
        return False
    for kn in entry["keys"]:
        for kc in nombre_a_keycodes(kn):
            try:
                if teclas[kc]:
                    return True
            except Exception:
                pass
    slots = _slots_de_accion(accion)
    if slots is not None and not slots:
        return False
    inicializar_pads()
    for rec in _PadRuntime.controllers:
        if slots is not None and rec["slot"] not in slots:
            continue
        for p in entry["pads"]:
            kind = p["kind"]
            code = int(p["code"])
            d = int(p["dir"])
            if rec["is_ctrl"] and rec["ctrl"] is not None:
                ctrl = rec["ctrl"]
                try:
                    if kind == "btn" and code <= 14 and ctrl.get_button(code):
                        return True
                    if kind == "axis":
                        raw = float(ctrl.get_axis(code)) / 32767.0
                        if (d > 0 and raw >= PAD_DEADZONE) or (d < 0 and raw <= -PAD_DEADZONE):
                            return True
                except Exception:
                    pass
            elif rec["joy"] is not None:
                joy = rec["joy"]
                try:
                    if kind == "jbtn" and code < joy.get_numbuttons() and joy.get_button(code):
                        return True
                    if kind == "btn" and 11 <= code <= 14 and joy.get_numhats() > 0:
                        hx, hy = joy.get_hat(0)
                        if (code == 11 and hy > 0) or (code == 12 and hy < 0) or (code == 13 and hx < 0) or (code == 14 and hx > 0):
                            return True
                    if kind == "axis" and code < joy.get_numaxes():
                        raw = float(joy.get_axis(code))
                        if (d > 0 and raw >= PAD_DEADZONE) or (d < 0 and raw <= -PAD_DEADZONE):
                            return True
                except Exception:
                    pass
    return False


def eje_jugador(jug: int, teclas) -> tuple[int, int]:
    pref = "p1_" if jug == 1 else "p2_"
    dx = int(es_accion_activa(pref + "der", teclas)) - int(es_accion_activa(pref + "izq", teclas))
    dz = int(es_accion_activa(pref + "abajo", teclas)) - int(es_accion_activa(pref + "arriba", teclas))
    return dx, dz


def accion_disparo_token(tok: dict, jug: int) -> str | None:
    pref = "p1_" if jug == 1 else "p2_"
    if coincide_accion_token(pref + "fuerte", tok):
        return "A"
    if coincide_accion_token(pref + "suave", tok):
        return "B"
    if coincide_accion_token(pref + "globo", tok):
        return "X"
    return None
