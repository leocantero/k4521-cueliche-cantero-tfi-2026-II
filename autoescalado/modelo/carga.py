"""Perturbación / carga (8.2.1 y 10.6): llegadas Poisson, escalones e impulsos."""
import math
import random
from dataclasses import dataclass
from typing import Optional


def poisson(lam: float, rng: random.Random) -> int:
    """Muestra exacta de Poisson(lam). Knuth para lam < 10, PTRS (Hörmann, 1993) si no.

    La biblioteca estándar no trae un muestreador de Poisson.
    """
    if lam <= 0:
        return 0
    if lam < 10:
        limite = math.exp(-lam)
        k, prod = 0, rng.random()
        while prod > limite:
            k += 1
            prod *= rng.random()
        return k
    slam = math.sqrt(lam)
    loglam = math.log(lam)
    b = 0.931 + 2.53 * slam
    a = -0.059 + 0.02483 * b
    invalpha = 1.1239 + 1.1328 / (b - 3.4)
    vr = 0.9277 - 3.6224 / (b - 2)
    while True:
        U = rng.random() - 0.5
        V = rng.random()
        us = 0.5 - abs(U)
        k = math.floor((2 * a / us + b) * U + lam + 0.43)
        if us >= 0.07 and V <= vr:
            return k
        if k < 0 or (us < 0.013 and V > us):
            continue
        if (math.log(V) + math.log(invalpha) - math.log(a / (us * us) + b)
                <= -lam + k * loglam - math.lgamma(k + 1)):
            return k


@dataclass
class Escalon:
    """Fin de evento: `amplitud` solicitudes/min extra durante `duracion` intervalos."""
    inicio: int
    duracion: int
    amplitud: float

    def activo(self, k: int) -> bool:
        return self.inicio <= k < self.inicio + self.duracion


@dataclass
class Impulso:
    """Reenvío tras corte de red: `cantidad` solicitudes extra en un único intervalo."""
    k: int
    cantidad: float


def perfil_diario(hora: float) -> float:
    """SUPUESTO: forma cosenoidal en [−1, 1], mínimo a las 4:00 y máximo a las 16:00."""
    return -math.cos(2 * math.pi * (hora - 4.0) / 24.0)
