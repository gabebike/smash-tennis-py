"""diag_hitbox.py - Nuestro hitbox medido con la MISMA vara que hitbox.py.

El ROM (romtools/salida/hitbox.csv, 11 golpes medidos en pantalla) da:

    de pie  : d planar 0,66 .. 1,52 (mediana 1,33), altura 0,41 .. 1,32
    buceando: d planar 2,55, altura 0,50

Aqui se mide lo mismo en nuestras partidas CPU vs CPU, mas tres cosas que el
ROM no guardo y que son las que se ven en pantalla:

  1. EL HUECO pelota <-> cabeza de la raqueta en el instante del contacto,
     con el arrastre final ya aplicado (golpear() arrastra x,z un 65% hacia
     pos_raqueta(); la ALTURA nunca se arrastra, por eso un golpe alto
     "pega sin tocar la raqueta").
  2. LOS INTENTOS: golpe, buceo con golpe, buceo sin golpe (estirada que no
     conecta) y rechazo puro, con la d y la y de cada intento.
  3. LOS VUELOS PERDIDOS, CLASIFICADOS POR LA PUERTA QUE LOS PERDIO:
     para cada vuelo sin contacto se guarda el instante mas cercano (dmin, y)
     y las ventanas que la pelota llego a cruzar en ALGUN frame:
       - ventana pie  (d<=1,50 y y en la ventana ROM)      -> no hubo golpe
       - ventana buceo(1,50<d<=2,55 y 0,20<=y<=1,45)      -> no hubo contacto
       - techo 1,45   (d<=1,50 y 1,45<y<=2,15, solo fondo)-> h_max nuevo
       - bajo liston  (d<=1,50 y y<0,55/0,385)
     y ademas, en el instante mas cercano: si la pelota venia hacia el
     jugador (regla de la IA), si aun se acercaba en ese instante (d
     disminuyendo: reloj de aproximacion propio del diagnostico, ya no
     hay gate en la IA) y cuantas veces se llamo a intentar_golpe /
     se buceo en ese vuelo.

Uso: python diag_hitbox.py [frames] [semillas]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, str(Path(__file__).resolve().parent))

from src.sim import match as M          # noqa: E402
from src.sim import player as P         # noqa: E402

# --- las 11 filas de romtools/salida/hitbox.csv --------------------------
ROM_PIE_D = [1.4579, 0.9595, 1.1471, 1.3969, 1.3543,
             0.6590, 1.0872, 1.3318, 1.5250, 1.0892]
ROM_PIE_Y = [0.6983, 0.4161, 1.2415, 0.4136, 0.6385,
             1.3185, 0.8401, 0.8401, 0.7812, 0.8938]
ROM_BUC_D = [2.5455]
ROM_BUC_Y = [0.4988]

# ventana de contacto fisico que el ROM sostiene (medidas + ruido +-0,1)
ROM_Y_MIN, ROM_Y_MAX = 0.41, 1.32
ALC_PIE, ALC_BUC = 1.50, 2.55

GOLPES: list[dict] = []
INTENTOS: list[dict] = []
SEG: dict[int, dict] = {}
ULTIMO = {"idx": -1}        # quien hizo el ULTIMO golpe (no es receptor)

orig_golp = M.Partido.golpear
orig_int = P.Player.intentar_golpe


def _seg_nuevo() -> dict:
    # w_* = la pelota llego a cruzar esa ventana en ALGUN frame del vuelo.
    # p_*  = ademas, en un frame con esa ventana, se cumplian las puertas
    #        de la IA (viene / volea / altura / libre) -> la rama A habria
    #        llamado a intentar_golpe.
    return {"dmin": 99.0, "y": 0.0, "prev_d": None,
            "w_pie": False, "w_pie_v": False, "w_pie_vol": False,
            "w_pie_alt": False, "w_pie_lib": False,
            "w_alto": False, "w_bajo": False,
            "w_buc": False, "w_buc_ap": False, "w_buc_noap": False,
            "w_buc_alto": False, "w_buc_old": False,
            "vien": False, "aprox": False, "sw_ok": False,
            "intento": 0, "buceo": False, "last": None,
            "contacto": False}


def golpear(self, jugador, boton, direccion, *a, **k):
    # OJO: golpear() BORRA sacando/en_saque al final, asi que la bandera de
    # saque se captura ANTES de llamar al original (medido: sin esto los
    # saques salian clasificados como golpes de pie a 2,8 m de altura).
    era_saque = bool(jugador.sacando or jugador.en_saque)
    r = orig_golp(self, jugador, boton, direccion, *a, **k)
    ULTIMO["idx"] = jugador.idx
    b = self.ball.ball
    d = math.hypot(b.x - jugador.x, b.z - jugador.z)
    rx, ry, rz = jugador.pos_raqueta(b.x, b.z)
    gx, gy, gz = b.x - rx, b.y - ry, b.z - rz
    GOLPES.append({
        "d": d, "y": b.y,
        "gap": math.sqrt(gx * gx + gy * gy + gz * gz),
        "gp": math.hypot(gx, gz), "gy": abs(gy),
        "dive": jugador.dive_t > 0.0,
        "saque": era_saque,
        "z": abs(b.z), "idx": jugador.idx,
    })
    # el contacto cierra el segmento de ESTE jugador y empieza uno nuevo
    SEG.pop(jugador.idx, None)
    for j in getattr(self, "jugadores", []):
        SEG[j.idx] = _seg_nuevo()
    return r


def intentar_golpe(self, partido, boton, dir_apuntado=-999.0,
                    potencia_extra=1.0, obj=None):
    b = partido.ball.ball
    d = math.hypot(b.x - self.x, b.z - self.z)
    y = b.y
    dive0 = self.dive_t
    # el segmento del vuelo ANTES de llamar: si el golpe conecta, golpear()
    # resetea SEG y este dict queda cerrado (descartado); si no conecta, es
    # el segmento vigente.  OJO: registrarlo DESPUES de llamar (como antes)
    # escribia el intento en el segmento NUEVO que crea el propio golpe y
    # todo vuelo perdedor salia como "ultimo intento: conectado".
    seg0 = SEG.get(self.idx)
    r = orig_int(self, partido, boton, dir_apuntado, potencia_extra, obj)
    nuevo_buceo = self.dive_t > 0.0 and dive0 <= 0.0
    INTENTOS.append({
        "d": d, "y": y, "hit": bool(r), "dive": nuevo_buceo,
        "dive_prev": dive0 > 0.0, "idx": self.idx,
        "saque": bool(self.sacando or self.en_saque),
    })
    if seg0 is not None:
        seg0["intento"] += 1
        seg0["last"] = (d, y, bool(r))
        if nuevo_buceo:
            seg0["buceo"] = True
    return r


M.Partido.golpear = golpear
P.Player.intentar_golpe = intentar_golpe


def _pcts(xs, ps=(5, 25, 50, 75, 95, 100)):
    if not xs:
        return {}
    s = sorted(xs)
    return {p: round(s[min(len(s) - 1, int(p / 100 * len(s)))], 3)
            for p in ps}


def _causa(seg: dict) -> str:
    """Que puerta perdio este vuelo (solo para dmin <= 2,55)."""
    if seg["w_pie"]:
        return "ventana pie sin golpe"
    if seg["w_alto"]:
        return "techo 1,45 de pie (1,45<y<=2,15)"
    if seg["w_buc"]:
        return "ventana buceo actual sin contacto"
    if seg["w_buc_alto"]:
        return "techo 1,45 buceo (1,45<y<=1,65)"
    if seg["w_buc_old"]:
        return "buceo viejo (d<=3,05, y 0,55-1,65)"
    if seg["w_bajo"]:
        return "bajo del liston"
    return "sin ventana (paso de largo)"


def main() -> None:
    frames = int(sys.argv[1]) if len(sys.argv) > 1 else 30000
    semillas = int(sys.argv[2]) if len(sys.argv) > 2 else 6

    perdidos: list[dict] = []
    prev_estado = None
    for sem in range(semillas):
        p = M.Partido(n_humanos=0, dobles=False, sets_a_ganar=999,
                      semilla=1000 + sem)
        prev_estado = None
        ULTIMO["idx"] = -1
        for _f in range(frames):
            p.update(1 / 60)
            est = p.estado.name
            if est in ("RALLY", "SAQUE") and not SEG:
                for j in p.jugadores:
                    SEG[j.idx] = _seg_nuevo()
            if est in ("RALLY", "SAQUE"):
                b = p.ball.ball
                for j in p.jugadores:
                    seg = SEG.get(j.idx)
                    if seg is None:
                        continue
                    d = math.hypot(b.x - j.x, b.z - j.z)
                    prev_d = seg["prev_d"]
                    seg["prev_d"] = d
                    ap = prev_d is not None and d < prev_d
                    # --- ventanas cumplidas en ALGUN frame del vuelo ----
                    if j.caido <= 0 and 0.20 <= b.y <= 2.20:
                        hmin = 0.385 if abs(b.z) < 3.2 else P.ALT_MIN_CONTACTO
                        hmax = 3.10 if abs(b.z) < 3.5 else 1.45
                        viene = ((b.vz * j.lado) > -0.5
                                 or b.speed() < 8.0)
                        volea = b.bounces > 0 or abs(j.z) < 4.5
                        en_mi = b.z * j.lado > -0.5
                        alt_ok = (b.y > P.ALT_MIN_CONTACTO
                                  or (abs(b.z) < 3.0
                                      and b.y > P.ALT_MIN_CONTACTO * 0.64))
                        libre = (j.swing_t <= 0.0 and j.dive_t <= 0.0
                                 and j.caido <= 0.0)
                        if d <= ALC_PIE and hmin <= b.y <= hmax:
                            seg["w_pie"] = True
                            if viene:
                                seg["w_pie_v"] = True
                            if volea:
                                seg["w_pie_vol"] = True
                            if alt_ok:
                                seg["w_pie_alt"] = True
                            if viene and volea and en_mi and alt_ok \
                                    and libre:
                                seg["w_pie_lib"] = True
                        if (d <= ALC_PIE and 1.45 < b.y <= 2.15
                                and abs(b.z) >= 3.5):
                            seg["w_alto"] = True
                        if d <= ALC_PIE and b.y < hmin:
                            seg["w_bajo"] = True
                        if ALC_PIE < d <= ALC_BUC and b.y <= 1.45:
                            seg["w_buc"] = True
                            if ap:
                                seg["w_buc_ap"] = True     # aun se acercaba
                            else:
                                seg["w_buc_noap"] = True   # ya en el mas cercano
                        if ALC_PIE < d <= ALC_BUC and 1.45 < b.y <= 1.65:
                            seg["w_buc_alto"] = True
                        if ALC_PIE < d <= 3.05 and 0.55 <= b.y <= 1.65:
                            seg["w_buc_old"] = True
                    # --- instante mas cercano ---------------------------
                    if d < seg["dmin"]:
                        seg["dmin"] = d
                        seg["y"] = b.y
                        seg["vien"] = ((b.vz * j.lado) > -0.5
                                       or b.speed() < 8.0)
                        # el buceo se estaba disparando mientras la pelota
                        # se acercaba (d < prev_d) o ya en el mas cercano
                        seg["aprox"] = ap
                        seg["sw_ok"] = (j.swing_t <= 0.0
                                        and j.dive_t <= 0.0)
            if est == "PUNTO" and prev_estado != "PUNTO":
                for idx, seg in list(SEG.items()):
                    # el que acaba de GOLPEAR no falla ninguna devolucion:
                    # su segmento es el vuelo que EL inicio con ese golpe y
                    # la pelota se va de su raqueta (dmin ~0,3-0,9 y todas
                    # las ventanas cruza al salir).  Contarlo duplicaba y
                    # falseaba la atribucion.
                    if idx == ULTIMO["idx"]:
                        continue
                    seg["idx"] = idx
                    perdidos.append(seg)
                SEG.clear()
            prev_estado = est
        print(f"semilla {sem}: golpes {len(GOLPES)} "
              f"intentos {len(INTENTOS)}")

    # -----------------------------------------------------------------
    pie = [g for g in GOLPES if not g["dive"] and not g["saque"]]
    buc = [g for g in GOLPES if g["dive"]]
    sq = [g for g in GOLPES if g["saque"]]

    print("\n=== CONTACTOS DE PIE (ROM: d 0,66..1,52 p50 1,33 | "
          "y 0,41..1,32) ===")
    print(f"n = {len(pie)}")
    print(f"d m      : {_pcts([g['d'] for g in pie])}")
    print(f"y m      : {_pcts([g['y'] for g in pie])}")
    print(f"gap 3D   : {_pcts([g['gap'] for g in pie])}")
    print(f"gap horiz: {_pcts([g['gp'] for g in pie])}")
    print(f"gap vert : {_pcts([g['gy'] for g in pie])}")
    n = len(pie) or 1
    print(f"y > 1,45 (ROM no pasa de 1,32): "
          f"{sum(1 for g in pie if g['y'] > 1.45)} "
          f"({100 * sum(1 for g in pie if g['y'] > 1.45) / n:.1f}%)")
    print(f"y < 0,41 (el ROM si los golpea): "
          f"{sum(1 for g in pie if g['y'] < 0.41)}")
    print(f"d > 1,52 (ROM no pasa de 1,52) : "
          f"{sum(1 for g in pie if g['d'] > 1.52)}")
    for um in (0.45, 0.60, 0.80):
        c = sum(1 for g in pie if g["gap"] > um)
        print(f"gap > {um:.2f} m (sin tocar): {c} ({100 * c / n:.1f}%)")
    # desglose: cerca de la red (ventana 3,10) vs fondo (ventana 1,45)
    for nombre, sel in (("cerca |z|<3,5", [g for g in pie if g["z"] < 3.5]),
                        ("fondo |z|>=3,5", [g for g in pie if g["z"] >= 3.5])):
        if sel:
            print(f"  {nombre}: n={len(sel)} y={_pcts([g['y'] for g in sel])} "
                  f"gap={_pcts([g['gap'] for g in sel])}")

    print("\n=== CONTACTOS EN BUCEO (ROM: d 2,55 | y 0,50) ===")
    print(f"n = {len(buc)}")
    if buc:
        print(f"d m   : {_pcts([g['d'] for g in buc])}")
        print(f"y m   : {_pcts([g['y'] for g in buc])}")
        print(f"gap   : {_pcts([g['gap'] for g in buc])}")
        for um in (0.45, 0.60, 0.80):
            c = sum(1 for g in buc if g["gap"] > um)
            print(f"gap > {um:.2f} m: {c} ({100 * c / len(buc):.1f}%)")

    print("\n=== SAQUE ===")
    if sq:
        print(f"n = {len(sq)}  y: {_pcts([g['y'] for g in sq])}  "
              f"gap: {_pcts([g['gap'] for g in sq])}")

    # --- intentos -----------------------------------------------------
    tot = len(INTENTOS) or 1
    golpe = sum(1 for i in INTENTOS if i["hit"])
    buc_hit = sum(1 for i in INTENTOS if i["dive"] and i["hit"])
    buc_whiff = sum(1 for i in INTENTOS if i["dive"] and not i["hit"])
    rech = [i for i in INTENTOS if not i["hit"] and not i["dive"]
            and not i["dive_prev"] and not i["saque"]]
    print("\n=== INTENTOS ===")
    print(f"total {len(INTENTOS)} | golpe {golpe} | "
          f"buceo+golpe {buc_hit} | buceo SIN golpe {buc_whiff} | "
          f"rechazo puro {len(rech)}")
    if rech:
        # ¿el ROM habria podido hacerlo de pie o con buceo?
        pie_pos = [i for i in rech if i["d"] <= ALC_PIE
                   and i["y"] >= ROM_Y_MIN - 0.05]
        buc_pos = [i for i in rech if ALC_PIE < i["d"] <= ALC_BUC
                   and i["y"] <= 1.60 and i["y"] >= ROM_Y_MIN - 0.05]
        print(f"  rechazos con d<=1,50 y y>=0,36 (ROM de pie los pega): "
              f"{len(pie_pos)}  "
              f"d: {_pcts([i['d'] for i in pie_pos])}  "
              f"y: {_pcts([i['y'] for i in pie_pos])}")
        print(f"  rechazos con 1,50<d<=2,55 y y<=1,60 (candidatos a buceo): "
              f"{len(buc_pos)}  "
              f"d: {_pcts([i['d'] for i in buc_pos])}  "
              f"y: {_pcts([i['y'] for i in buc_pos])}")
        print(f"  rechazo con y>1,60 (altura): "
              f"{sum(1 for i in rech if i['y'] > 1.60)}")
        print(f"  rechazo con d>2,55 (lejos de todo alcance): "
              f"{sum(1 for i in rech if i['d'] > 2.55)}")

    # --- vuelos perdidos, clasificados por la puerta que los perdio -----
    print("\n=== VUELOS PERDIDOS (receptor sin contacto, por puerta) ===")
    tot_per = len(perdidos) or 1
    alcanz = [s for s in perdidos if s["dmin"] <= ALC_BUC + 1e-6]
    print(f"vuelos sin contacto (sin contar al ultimo golpeador): "
          f"{len(perdidos)} | "
          f"con dmin<=2,55 (salvables): {len(alcanz)} "
          f"({100 * len(alcanz) / tot_per:.1f}%) | "
          f"dmin>2,55 (inalcanzables): {len(perdidos) - len(alcanz)}")
    if alcanz:
        print(f"dmin: {_pcts([s['dmin'] for s in alcanz])}  "
              f"y en dmin: {_pcts([s['y'] for s in alcanz])}")
        causas: dict[str, list[dict]] = {}
        for s in alcanz:
            causas.setdefault(_causa(s), []).append(s)
        for c, lst in sorted(causas.items(), key=lambda kv: -len(kv[1])):
            print(f"  {c}: {len(lst)} "
                  f"({100 * len(lst) / len(alcanz):.1f}%)  "
                  f"dmin={_pcts([s['dmin'] for s in lst])}  "
                  f"y={_pcts([s['y'] for s in lst])}")
        # --- desglose de las puertas grandes ---------------------------
        pie_l = causas.get("ventana pie sin golpe", [])
        if pie_l:
            sin_llamar = [s for s in pie_l if s["intento"] == 0]
            print(f"    [pie] nunca llamo a intentar_golpe: "
                  f"{len(sin_llamar)}/{len(pie_l)}  "
                  f"(puertas cumplidas en esos vuelos: viene="
                  f"{sum(1 for s in sin_llamar if s['w_pie_v'])} "
                  f"volea={sum(1 for s in sin_llamar if s['w_pie_vol'])} "
                  f"altura={sum(1 for s in sin_llamar if s['w_pie_alt'])} "
                  f"libre={sum(1 for s in sin_llamar if s['w_pie_lib'])})")
            ult = [s["last"] for s in pie_l if s["last"]]
            if ult:
                print(f"    [pie] ultimo intento: "
                      f"d={_pcts([u[0] for u in ult])} "
                      f"y={_pcts([u[1] for u in ult])} "
                      f"conectados={sum(1 for u in ult if u[2])}")
        buc_l = causas.get("ventana buceo actual sin contacto", [])
        if buc_l:
            tiro = [s for s in buc_l if s["buceo"]]
            print(f"    [buceo] se tiro y no conecto: {len(tiro)}/{len(buc_l)}")
            sin_tiro = [s for s in buc_l if not s["buceo"]]
            nunca = [s for s in sin_tiro if s["intento"] == 0]
            print(f"    [buceo] no se tiro: {len(sin_tiro)} "
                  f"(nunca llamo intentar_golpe: {len(nunca)})")
            print(f"      ventanas mientras la pelota se ACERCABA: "
                  f"{sum(1 for s in buc_l if s['w_buc_ap'])}/{len(buc_l)}; "
                  f"ya en el punto mas cercano: "
                  f"{sum(1 for s in buc_l if s['w_buc_noap'])}")
            if nunca:
                print(f"      nunca llamo: dmin="
                      f"{_pcts([s['dmin'] for s in nunca])}  "
                      f"y={_pcts([s['y'] for s in nunca])}  "
                      f"vien_en_dmin="
                      f"{sum(1 for s in nunca if s['vien'])}  "
                      f"aprox_en_dmin="
                      f"{sum(1 for s in nunca if s['aprox'])}")

    # --- resumen vs ROM ------------------------------------------------
    print("\n=== RESUMEN vs ROM ===")
    if pie:
        dp = sorted(g["d"] for g in pie)
        yp = sorted(g["y"] for g in pie)
        print(f"  nosotros de pie: d p50 {dp[len(dp)//2]:.2f} "
              f"(ROM 1,33) | y {yp[0]:.2f}..{yp[-1]:.2f} (ROM 0,41..1,32)")
        print(f"  hueco medio en el contacto: "
              f"{sum(g['gap'] for g in pie)/len(pie):.2f} m")
    print(f"  buceos: {sum(1 for i in INTENTOS if i['dive'])} intentos, "
          f"{sum(1 for i in INTENTOS if i['dive'] and i['hit'])} conectados")


if __name__ == "__main__":
    main()
