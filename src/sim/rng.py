"""
PRNG oficial de SNES (Smash Tennis / Super Family Tennis)
Desensamblado en ROM: $00:8B0B..$00:8B14
$00:8B0B: LDA $C0; ASL; ASL; SEC; ADC $C0; STA $C0; RTL

Generador Lineal Congruencial (LCG) de 16 bits:
Seed_{n+1} = (Seed_n * 5 + 1) & 0xFFFF
Garantiza paridad determinista 1:1 bit a bit entre Python y Godot.
"""
from __future__ import annotations

import math

MULT = 5
INC = 1
MASK = 65535


class SNESRandom:
    def __init__(self, seed: int = 0):
        self.seed = int(seed) & MASK

    def step(self) -> int:
        self.seed = (self.seed * MULT + INC) & MASK
        return self.seed

    def rand_bits(self, bits: int) -> int:
        return self.step() & ((1 << bits) - 1)

    def rand_bool(self) -> bool:
        return bool(self.step() & 1)

    def randi_range(self, min_val: int, max_val: int) -> int:
        if max_val <= min_val:
            return min_val
        span = max_val - min_val + 1
        return min_val + (self.step() % span)

    def randf(self) -> float:
        return float(self.step()) / 65536.0

    def randf_range(self, min_val: float, max_val: float) -> float:
        return min_val + self.randf() * (max_val - min_val)

    def randfn(self, mean: float = 0.0, stddev: float = 1.0) -> float:
        # Transformacion Box-Muller determinista
        u1 = max(1.0 / 65536.0, float(self.step()) / 65536.0)
        u2 = float(self.step()) / 65536.0
        z0 = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
        return mean + z0 * stddev

    # Metodos de compatibilidad con API estandar
    def random(self) -> float:
        return self.randf()

    def uniform(self, a: float, b: float) -> float:
        return self.randf_range(a, b)

    def randrange(self, stop: int) -> int:
        return self.randi_range(0, stop - 1)

    def gauss(self, mean: float = 0.0, stddev: float = 1.0) -> float:
        return self.randfn(mean, stddev)

    def choice(self, seq):
        if not seq:
            raise IndexError("Cannot choose from empty sequence")
        return seq[self.step() % len(seq)]
