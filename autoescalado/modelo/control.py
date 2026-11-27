"""Controlador PI discreto, truncamiento, switch y anti-windup (sección 7)."""
import math
from dataclasses import dataclass

from .constantes import TS


def cuantizar(u: float) -> int:
    """Np(k) = truncamiento de u(k) (7.3: 0,8 -> 0; 1,5 -> 1)."""
    return math.trunc(u)


@dataclass
class SalidaPI:
    uP: float       # acción proporcional
    uI: float       # acción integral
    u: float        # salida sin redondear (instancias totales deseadas)
    Np: int         # salida truncada
    Ne: int         # instancias efectivas tras el switch (R, Nmin)
    AI: float       # acumulador integral resultante
    integra: bool   # False si el anti-windup suspendió la integración


def ley_de_control(e: float, AI: float, par) -> SalidaPI:
    """u = Kp·e + Ki·AI, Np = trunc(u), Ne = max(Nmin, min(Np, R))."""
    uP = par.Kp * e
    uI = par.Ki * AI
    u = uP + uI
    Np = cuantizar(u)
    Ne = int(max(par.Nmin, min(Np, par.R)))      # switch: tope R, piso Nmin
    return SalidaPI(uP, uI, u, Np, Ne, AI, True)


def paso_pi(e: float, AI_prev: float, k: int, par, piso_asimetria=None) -> SalidaPI:
    """Un paso del PI con acción inversa (e = b − r) e integración condicional.

    - AI(k) = AI(k−1) + e(k)·Ts. En k = 0, AI(0) tal que u(0) = N0 (arranque sin salto).
    - Anti-windup (7.8): no se integra cuando la salida está limitada:
        * el switch recorta Np (por R o Nmin), o
        * la asimetría de scale-in (7.8) no deja bajar hasta Ne en este minuto:
          con e < 0, Ne < piso_asimetria (lo mínimo alcanzable apagando lo permitido).
      Si sin integrar la salida ya no está limitada, es que el salto de un paso cruzaba
      el límite: se integra sólo hasta el límite (u = R por arriba; u = max(Nmin, piso)
      por abajo). Así el integrador acompaña a las instancias reales en lugar de quedar
      congelado lejos de ellas.
    """
    if k == 0:
        return ley_de_control(e, (par.N0 - par.Kp * e) / par.Ki, par)

    def limitada(s: SalidaPI) -> bool:
        frenada_por_asimetria = piso_asimetria is not None and e < 0 and s.Ne < piso_asimetria
        return s.Ne != s.Np or frenada_por_asimetria

    salida = ley_de_control(e, AI_prev + e * TS, par)
    if not par.anti_windup or not limitada(salida):
        return salida
    salida = ley_de_control(e, AI_prev, par)
    if not limitada(salida):
        if e > 0:
            limite = par.R
        else:
            piso = par.Nmin if piso_asimetria is None else max(par.Nmin, piso_asimetria)
            limite = min(par.R, piso)
        salida = ley_de_control(e, (limite + 1e-9 - salida.uP) / par.Ki, par)
    salida.integra = False
    return salida
