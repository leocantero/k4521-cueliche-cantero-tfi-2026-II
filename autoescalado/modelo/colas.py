"""Teoría de colas (sección 8): cada instancia es un servidor equivalente M/M/1."""
import math

from .constantes import IM_SEG


def rho_max(S: float, t: float, p: float) -> float:
    """Utilización máxima que garantiza P(T ≤ t) ≥ p: 1 − (S/t)·ln(1/(1−p))."""
    return 1.0 - (S / t) * math.log(1.0 / (1.0 - p))


def pcs(rho: float, S: float, t: float) -> float:
    """PCS = P(T ≤ t) = 1 − exp(−(1 − rho)·t/S) si rho < 1; 0 si la cola es inestable."""
    if rho >= 1.0:
        return 0.0
    return 1.0 - math.exp(-(1.0 - rho) * t / S)


def lp(rho: float, S: float) -> float:
    """Latencia promedio M/M/1 S/(1 − rho) [s]; inf si rho ≥ 1 (saturado)."""
    if rho >= 1.0:
        return math.inf
    return S / (1.0 - rho)


def s_maximo(t: float, p: float) -> float:
    """Tiempo de servicio desde el cual ρmax ≤ 0: t / ln(1/(1−p)) [s].

    Con S ≥ s_maximo no hay utilización que permita atender la fracción p dentro de t.
    """
    return t / math.log(1.0 / (1.0 - p))


def ppm(S: float) -> float:
    """Capacidad máxima de peticiones por minuto por instancia: IM/S."""
    return IM_SEG / S
