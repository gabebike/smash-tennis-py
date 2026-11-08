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
    CAMBIOS = Path(r"R:\Documents\Mesen2\LuaScriptData\todo\cambios.txt")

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

if __name__ == "__main__":
    exito = test_paridad_vertical_wram()
    sys.exit(0 if exito else 1)
