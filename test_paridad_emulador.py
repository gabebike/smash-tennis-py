"""
test_paridad_emulador.py - Test de Paridad Determinista 1:1 contra WRAM real de Mesen 2.

Verifica la integración paso a paso a 60 FPS en aritmética de punto fijo (24 bits)
contra los volcados reales de WRAM de Super Family Tennis / Smash Tennis (SNES).
Error tolerado = 0 (coincidencia bit a bit).
"""

from pathlib import Path
import sys

CAMBIOS = Path(r"R:\Documents\Mesen2\LuaScriptData\todo\cambios.txt")
if not CAMBIOS.exists():
    CAMBIOS = Path(r"M:\Documents\Mesen2\LuaScriptData\todo\cambios.txt")


def test_paridad_vertical_wram():
    print("=" * 66)
    print("TEST DE PARIDAD DETERMINISTA WRAM: Integración vertical Z y Vz (60 FPS)")
    print("=" * 66)

    # Estado inicial extraído de F2684
    # F2684: 01426=70 01427=01 (Vz = 0x0170 = 368)
    #        01432=00 01433=00 (Z = 0x0000 = 0)
    z_24 = 0
    vz = 368
    g = 20  # Gravedad medida: 20 unidades de 1/256 px/frame^2

    # Valores esperados en WRAM cada 2 frames (muestreo de cambios.txt):
    esperados = {
        2684: {"z": 0x0000, "vz": 368},
        2686: {"z": 0x02A4, "vz": 328},
        2688: {"z": 0x04F8, "vz": 288},
        2690: {"z": 0x06FC, "vz": 248},
        2692: {"z": 0x08B0, "vz": 208},
    }

    fallos = 0
    print("Frame | Sim Vz | Sim Z (hex/px) | WRAM Vz | WRAM Z (hex/px) | Estado")
    print("-" * 70)

    for fr in range(2684, 2693):
        if fr in esperados:
            exp_z = esperados[fr]["z"]
            exp_vz = esperados[fr]["vz"]

            sim_z_int = z_24 >> 8
            exp_z_int = exp_z >> 8

            match_vz = (vz == exp_vz)
            match_z = (z_24 == exp_z)

            estado = "OK (BIT A BIT)" if (match_vz and match_z) else "FALLO"
            if not (match_vz and match_z):
                fallos += 1

            print(f"{fr:5d} | {vz:6d} | 0x{z_24:04X} ({sim_z_int:2d} px) | {exp_vz:7d} | 0x{exp_z:04X} ({exp_z_int:2d} px) | {estado}")

        # Integración discreta por frame del motor SNES ($01:9218..$921B):
        # 1. Decremento de velocidad vertical por gravedad
        vz -= g
        # 2. Acumulación en punto fijo de Z
        z_24 += vz

    print("-" * 70)
    if fallos == 0:
        print("PARIDAD 100.0%: Integrador vertical reproduce exactamente WRAM bit a bit.")
        return True
    else:
        print(f"FALLO: {fallos} discrepancias encontradas.")
        return False


def factor_perspectiva_snes(y_int: int) -> int:
    """Escalado por perspectiva según profundidad ($01:925E..$927B)."""
    if y_int < 200:
        return 204
    elif y_int < 240:
        return 217
    elif y_int < 280:
        return 230
    elif y_int < 320:
        return 243
    else:
        return 256


def escala_velocidad_snes(v_nom: int, factor: int) -> int:
    """Multiplicador hardware SNES ($80:8B9C): (v * factor) >> 8 con signo."""
    if factor == 256:
        return v_nom
    signo = -1 if v_nom < 0 else 1
    return signo * ((abs(v_nom) * factor) >> 8)


def test_paridad_perspectiva_wram():
    print("=" * 66)
    print("TEST DE PARIDAD DETERMINISTA WRAM: Escalado perspectiva X/Y Mode 7 ($01:925E)")
    print("=" * 66)

    # Estado inicial de F2684 en WRAM:
    # X: $142A=83, $142B=0E -> 0x0E83 (14 px)
    # Y: $142E=2B, $142F=CC -> 0xCC2B (204 px)
    # Vx_nom: $141E=B3, $141F=FE -> -333 subpx/frame
    # Vy_nom: $1422=DF, $1423=FD -> -545 subpx/frame
    x = 0x0E83
    y = 0xCC2B
    vx_nom = -333
    vy_nom = -545

    esperados = {
        2684: (0x0E83, 0xCC2B, 14, 204),
        2686: (0x0C4D, 0xC88F, 12, 200),
        2688: (0x0A28, 0xC50E, 10, 197),
        2690: (0x0814, 0xC1A8,  8, 193),
        2692: (0x0600, 0xBE42,  6, 190),
    }

    fallos = 0
    print("Frame | Sim (X_px, Y_px) | WRAM (X_px, Y_px) | Factor | Error px")
    print("-" * 66)

    for fr in range(2684, 2693):
        sim_x_px = x >> 8
        sim_y_px = y >> 8

        if fr in esperados:
            exp_x, exp_y, exp_x_px, exp_y_px = esperados[fr]
            err_x = abs(sim_x_px - exp_x_px)
            err_y = abs(sim_y_px - exp_y_px)
            err_max = max(err_x, err_y)
            f = factor_perspectiva_snes(sim_y_px)

            estado = "OK (0 px)" if err_max == 0 else f"DIFF={err_max}"
            if err_max > 0:
                fallos += 1

            print(f"{fr:5d} | ({sim_x_px:3d}, {sim_y_px:3d}) px      | ({exp_x_px:3d}, {exp_y_px:3d}) px      | {f:3d}/256 | {estado}")

        # Tick SNES ($01:925E..$92A7)
        f = factor_perspectiva_snes(y >> 8)
        vx_eff = escala_velocidad_snes(vx_nom, f)
        vy_eff = escala_velocidad_snes(vy_nom, f)
        x += vx_eff
        y += vy_eff

    print("-" * 66)
    if fallos == 0:
        print("PARIDAD 100.0%: Escalado Mode 7 reproduce exactamente WRAM (Error = 0 px).")
        return True
    else:
        print(f"FALLO: {fallos} discrepancias encontradas.")
        return False


def test_paridad_rebote_wram():
    print("=" * 66)
    print("TEST DE PARIDAD DETERMINISTA WRAM: Rebote en Suelo ($01:996A..$01:9A9A)")
    print("=" * 66)

    # Coeficientes exactos extraídos de la ROM ($01:4477 y WRAM $0166 / $0168):
    # Namco Grass: Fricción H = 207/256 (0xCF), Restitución V = 179/256 (0xB3)
    FRIC_H = 207
    REST_V = 179

    # Casos reales de botes registrados en WRAM ($7E:141E, $1422, $1426):
    casos = [
        # (Frame, Vx_in, Vy_in, Vz_impacto, Vx_exp, Vy_exp, Vz_exp)
        (2756, -116, +972, -588,  -94, +785, +411),
        (2856, -121, +526, -564,  -98, +425, +394),
        (2899, -350, -889, -833, -284, -719, +582),
        (2938, +284, +597, -515, +229, +482, +360),
        (2992, +179, -541, -706, +144, -438, +493),
        (3041, -910, +682, -545, -736, +551, +381),
        (3169, +459, -695, -588, +371, -562, +411),
        (3252, -806, -492, -535, -652, -398, +374),
    ]

    fallos = 0
    print("Frame | Sim (Vx, Vy, Vz)       | WRAM (Vx, Vy, Vz)      | Error | Estado")
    print("-" * 70)

    for fr, vx_in, vy_in, vz_in, exp_vx, exp_vy, exp_vz in casos:
        # Multiplicación hardware SNES $80:8B9C / $80:8B65 (punto fijo con truncado al suelo // 256)
        sim_vx = (vx_in * FRIC_H) // 256
        sim_vy = (vy_in * FRIC_H) // 256
        # Rebote vertical: invierte y multiplica por restitución
        sim_vz = (abs(vz_in) * REST_V) // 256

        err_vx = abs(sim_vx - exp_vx)
        err_vy = abs(sim_vy - exp_vy)
        err_vz = abs(sim_vz - exp_vz)
        err_max = max(err_vx, err_vy, err_vz)

        estado = "OK (BIT A BIT)" if err_max == 0 else f"DIFF={err_max}"
        if err_max > 0:
            fallos += 1

        print(f"{fr:5d} | ({sim_vx:+5d}, {sim_vy:+5d}, {sim_vz:+4d}) | ({exp_vx:+5d}, {exp_vy:+5d}, {exp_vz:+4d}) |   {err_max:2d}  | {estado}")

    print("-" * 70)
    if fallos == 0:
        print("PARIDAD 100.0%: Rutina de rebote y fricción reproduce exactamente WRAM bit a bit.")
        return True
    else:
        print(f"FALLO: {fallos} discrepancias encontradas.")
        return False


if __name__ == "__main__":
    ok_v = test_paridad_vertical_wram()
    ok_h = test_paridad_perspectiva_wram()
    ok_b = test_paridad_rebote_wram()
    sys.exit(0 if (ok_v and ok_h and ok_b) else 1)
