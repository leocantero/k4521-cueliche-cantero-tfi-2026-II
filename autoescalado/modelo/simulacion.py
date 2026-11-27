"""Simulación por Δt constante (sección 9): un paso k = un intervalo de monitoreo IM.

Lazo cerrado discreto: controlador PI -> truncamiento -> switch (R, Nmin) -> ASG
(aprovisionamiento con TA) -> planta (instancias + carga) -> medición -> PI.

Sin dependencias de UI ni de paquetes externos.
"""
import math
import random
from dataclasses import fields, replace

from . import carga
from .colas import lp, pcs, ppm, rho_max
from .constantes import (
    FACTOR_FALLA, FALLA, IM_MIN, IM_SEG, MARGEN_PERTURBADO, NORMAL, PERTURBADO,
)
from .control import paso_pi
from .parametros import NOMBRES_PARAMETROS, Parametros
from .senales import SENALES


def _inst(n: int) -> str:
    return "1 instancia" if n == 1 else f"{n} instancias"


def _num(v) -> str:
    """Número con formato argentino (miles con punto, decimales con coma)."""
    if isinstance(v, float) and math.isinf(v):
        return "sin límite"
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        texto = f"{v:,.0f}" if float(v).is_integer() else f"{v:,.3f}".rstrip("0")
        return texto.replace(",", "_").replace(".", ",").replace("_", ".")
    return str(v)


class Simulacion:
    """Cada llamada a paso() avanza un intervalo k y guarda todas las señales en `historial`."""

    def __init__(self, parametros: Parametros = None):
        self.par = parametros if parametros is not None else Parametros()
        errores = self.par.validar()
        if errores:
            raise ValueError(" ".join(errores))
        self.reiniciar()

    # -- estado -------------------------------------------------------------
    def reiniciar(self):
        sem = self.par.semilla
        # Flujos aleatorios independientes: activar un ruido no altera los otros.
        self.rng_carga = random.Random(f"{sem}:carga")
        self.rng_medicion = random.Random(f"{sem}:medicion")
        self.rng_ta = random.Random(f"{sem}:ta")

        self.k = 0                    # índice del próximo paso a calcular
        self.N = self.par.N0          # instancias activas
        self.N_anterior = self.par.N0
        self.tef = []                 # tabla de eventos futuros: [k_entrada, cantidad] (TEF = TAI)
        self.bajas_programadas = 0    # instancias que salen al inicio del paso siguiente
        self.AI = 0.0
        self.y_anterior = None
        self.ultimo_cambio = None     # último paso con entrada de instancias o scale-in
        self.minutos_al_maximo = 0    # minutos seguidos pidiendo el máximo con la CPU sobre r
        self.falla = False            # una vez declarada, queda hasta reiniciar
        self.k_falla = None
        self.k_sobrecarga = None      # minuto desde el que rige la sobrecarga del botón de falla
        self.escalones = []
        self.impulsos = []

        self.sum_TPP = 0.0
        self.sum_TPS = 0.0
        self.sum_TPR = 0.0
        self.instancias_hora = 0.0

        self.historial = {clave: [] for clave in SENALES}
        self.eventos = []

    @property
    def pendientes(self) -> int:
        return sum(c for _, c in self.tef)

    @property
    def pcs_global(self) -> float:
        return self.sum_TPS / self.sum_TPP if self.sum_TPP > 0 else 1.0

    @property
    def rho_max(self) -> float:
        return rho_max(self.par.S, self.par.t, self.par.p)

    @property
    def capacidad_procesamiento(self) -> float:
        """Solicitudes/min que procesan R instancias con la CPU al 100 %: R · IM/S."""
        return self.par.R * ppm(self.par.S)

    @property
    def capacidad_maxima(self) -> float:
        """Solicitudes/min que atienden R instancias con la CPU en el valor de referencia."""
        return self.par.R * ppm(self.par.S) * self.par.SP / 100.0

    @property
    def objetivo_alcanzable(self) -> bool:
        """False si con este S no existe utilización que cumpla p (ρmax ≤ 0)."""
        return self.rho_max > 0

    def _log(self, texto: str):
        self.eventos.append(f"Minuto {self.k}: {texto}")

    # -- cambios en vivo ----------------------------------------------------
    def actualizar(self, **cambios):
        """Cambia parámetros durante la corrida. N0 y semilla sólo rigen al reiniciar."""
        nuevo = replace(self.par, **cambios)
        errores = nuevo.validar()
        if errores:
            raise ValueError(" ".join(errores))
        for f in fields(Parametros):
            viejo, valor = getattr(self.par, f.name), getattr(nuevo, f.name)
            if viejo != valor:
                nombre = NOMBRES_PARAMETROS.get(f.name, f.name)
                self._log(f"{nombre} cambió de {_num(viejo)} a {_num(valor)}.")
        # SUPUESTO: transferencia sin salto al cambiar Ki: se reescala AI para que
        # uI = Ki·AI no salte (si no, cambiar Ki en vivo movería u(k) de golpe).
        if nuevo.Ki != self.par.Ki and self.k > 0:
            self.AI *= self.par.Ki / nuevo.Ki
        self.par = nuevo

    # -- perturbaciones -----------------------------------------------------
    def disparar_escalon(self, amplitud: float, duracion: int):
        """Fin de evento: escalón desde el próximo paso a calcular."""
        if duracion < 1:
            raise ValueError("La duración del aumento debe ser de al menos 1 minuto.")
        self.escalones.append(carga.Escalon(self.k, int(duracion), float(amplitud)))
        self._log(f"Fin de evento: la carga sube {_num(round(amplitud))} solicitudes/min "
                  f"durante {duracion} min.")

    def disparar_impulso(self, cantidad: float):
        """Reenvío tras corte de red: impulso (1 intervalo) en el próximo paso a calcular."""
        self.impulsos.append(carga.Impulso(self.k, float(cantidad)))
        self._log(f"Reenvío tras corte de red: llegan {_num(round(cantidad))} solicitudes "
                  f"extra en un minuto.")

    def disparar_falla(self):
        """Sobrecarga permanente: la demanda media queda, desde el próximo minuto y para
        siempre, en al menos FACTOR_FALLA veces lo que procesan R instancias al 100 % de CPU.
        Se recalcula en cada paso con los R y S vigentes, así que no hay forma de recuperarse."""
        if self.k_sobrecarga is not None:
            return
        self.k_sobrecarga = self.k
        demanda = FACTOR_FALLA * self.capacidad_procesamiento
        self._log(f"Falla provocada: la demanda sube en forma permanente a "
                  f"{_num(round(demanda))} solicitudes/min. Aun con {_inst(int(self.par.R))} "
                  f"al 100 % de CPU sólo se pueden procesar "
                  f"{_num(round(self.capacidad_procesamiento))}.")

    def carga_media(self, k: int) -> float:
        """Cm(k) = C0·(1 + A·perfil(h)) + escalones + impulsos (+ sobrecarga de falla), Cm ≥ 0."""
        par = self.par
        c0 = par.carga_base()
        cm = c0
        if par.perfil_diario:
            hora = (par.hora_inicial + k * IM_MIN / 60.0) % 24.0
            cm += c0 * par.amplitud_diaria * carga.perfil_diario(hora)
        cm += sum(e.amplitud for e in self.escalones if e.activo(k))
        cm += sum(i.cantidad for i in self.impulsos if i.k == k)
        if self.k_sobrecarga is not None and k >= self.k_sobrecarga:
            cm = max(cm, FACTOR_FALLA * self.capacidad_procesamiento)
        return max(cm, 0.0)

    # -- un paso ------------------------------------------------------------
    def paso(self) -> dict:
        par = self.par
        k = self.k

        # 1) ASG: entran las instancias cuyo aprovisionamiento terminó y salen las bajas
        #    decididas en k−1. N(k) = instancias activas en servicio en este intervalo.
        entran = sum(c for ke, c in self.tef if ke <= k)
        self.tef = [[ke, c] for ke, c in self.tef if ke > k]
        self.N = self.N + entran - self.bajas_programadas
        self.bajas_programadas = 0
        if entran:
            self.ultimo_cambio = k
            self._log(f"{'entra' if entran == 1 else 'entran'} en servicio {_inst(entran)}; "
                      f"quedan {_inst(self.N)} activas.")
        N = self.N
        VI = N - self.N_anterior

        # 2) Perturbación: Cm(k) y C(k) ~ Poisson(Cm(k)). PR = C(k) = d(k).
        Cm = self.carga_media(k)
        C = float(carga.poisson(Cm, self.rng_carga)) if par.ruido_llegadas else Cm

        # 3) Planta
        Ci = C / N
        rho = Ci * par.S / IM_SEG
        y_obj = 100.0 * min(rho, 1.0)
        # SUPUESTO: y(−1) = valor estacionario del primer intervalo (sin transitorio de arranque).
        y_prev = y_obj if self.y_anterior is None else self.y_anterior
        y = par.a * y_prev + (1.0 - par.a) * y_obj
        if par.ruido_medicion and par.sigma_medicion > 0:
            b = min(max(y + self.rng_medicion.gauss(0.0, par.sigma_medicion), 0.0), 100.0)
        else:
            b = y

        # 4) Resultado (8.2) con rho = y(k)/100
        rho_y = y / 100.0
        saturado = rho_y >= 1.0
        LP = lp(rho_y, par.S)
        PCS = pcs(rho_y, par.S, par.t)
        TPP = C
        TPS = C * PCS
        TPR = TPP - TPS
        self.sum_TPP += TPP
        self.sum_TPS += TPS
        self.sum_TPR += TPR
        self.instancias_hora += N * IM_MIN / 60.0

        # 5) Controlador PI discreto (acción inversa) con anti-windup
        e = b - par.SP
        pi = paso_pi(e, self.AI, k, par, self._piso_asimetria())
        self.AI = pi.AI

        # 6) ASG: lo decidido con la medición de k rige desde k+1 (+TA si enciende).
        TA = self._actuar(pi.Ne)

        # 7) Estado del sistema
        estado = self._actualizar_estado(pi.Np, y, Cm)

        fila = {
            "k": k, "minuto": k * IM_MIN,
            "r": par.SP, "b": b, "e": e, "uP": pi.uP, "uI": pi.uI, "u": pi.u, "Np": pi.Np,
            "R": None if math.isinf(par.R) else par.R, "Ne": pi.Ne, "N": N,
            "C": C, "Ci": Ci, "d": C, "y": y,
            "TPP": TPP, "TPS": TPS, "TPR": TPR, "TA": TA, "PCU": y, "SP": par.SP,
            "Kp": par.Kp, "Ki": par.Ki, "LC": None, "PR": C, "CI": N, "VI": VI,
            "PCS": PCS, "AI": pi.AI, "IM": IM_MIN, "PPM": ppm(par.S),
            "LP": None if saturado else LP,
            "Cm": Cm, "rho": rho, "saturado": int(saturado), "integra": int(pi.integra),
            "estado": estado, "falla": int(self.falla),
        }
        for clave, valor in fila.items():
            self.historial[clave].append(valor)

        self.y_anterior = y
        self.N_anterior = N
        self.k += 1
        return fila

    def correr(self, pasos: int):
        for _ in range(pasos):
            self.paso()
        return self

    # -- actuador (ASG) -----------------------------------------------------
    def _sortear_ta(self) -> int:
        if self.par.ta_modo == "fijo":
            return int(self.par.ta_fijo)
        return self.rng_ta.randint(int(self.par.ta_min), int(self.par.ta_max))

    def _en_enfriamiento(self) -> bool:
        return (self.ultimo_cambio is not None
                and self.k - self.ultimo_cambio < self.par.enfriamiento_scale_in)

    def _piso_asimetria(self) -> int:
        """Mínimo de instancias comprometidas alcanzable en este minuto: lo que hay menos
        lo que la asimetría deja apagar (0 en enfriamiento, si no max_apagar)."""
        comprometidas = self.N - self.bajas_programadas + self.pendientes
        permitido = 0 if self._en_enfriamiento() else self.par.max_apagar
        return comprometidas - permitido

    def _actuar(self, Ne: int):
        """Lleva la capacidad comprometida (activas − bajas + en aprovisionamiento) a Ne.

        Devuelve el TA sorteado si se encendieron instancias en este paso, si no None.
        """
        par = self.par
        k = self.k
        comprometidas = self.N - self.bajas_programadas + self.pendientes
        if Ne > comprometidas:
            # SUPUESTO: un único TA por decisión de scale-out (un evento en la TEF).
            n = Ne - comprometidas
            TA = self._sortear_ta()
            self.tef.append([k + 1 + TA, n])
            self._log(f"{'se pide' if n == 1 else 'se piden'} {_inst(n)} más; "
                      f"{'tarda' if n == 1 else 'tardan'} {TA} min en aprovisionarse "
                      f"y entran en servicio en el minuto {k + 1 + TA}.")
            return TA
        if Ne < comprometidas:
            # Asimetría (7.8): scale-in sólo después del enfriamiento y de a max_apagar.
            if self._en_enfriamiento():
                return None
            quitar = min(comprometidas - Ne, par.max_apagar)
            # Primero se cancelan las que todavía están aprovisionándose (las más lejanas).
            cancelar = 0
            self.tef.sort()
            while quitar > 0 and self.tef:
                ultimo = self.tef[-1]
                m = min(ultimo[1], quitar)
                ultimo[1] -= m
                quitar -= m
                cancelar += m
                if ultimo[1] == 0:
                    self.tef.pop()
            self.bajas_programadas += quitar
            self.ultimo_cambio = k
            if cancelar:
                self._log(f"se cancela el encendido de {_inst(cancelar)}.")
            if quitar:
                self._log(f"se da de baja {_inst(quitar)}; "
                          f"{'sale' if quitar == 1 else 'salen'} de servicio en el "
                          f"minuto {k + 1}.")
        return None

    # -- estado del sistema -------------------------------------------------
    def _actualizar_estado(self, Np: int, y: float, Cm: float) -> int:
        """Falla = el controlador ya pide el máximo de instancias (o más) y la CPU sigue
        sobre r durante `minutos_falla` minutos seguidos. Es permanente hasta reiniciar.

        Se usa Np ≥ R (no Np > R): con anti-windup, Np queda clavado en R al saturar.
        """
        par = self.par
        al_maximo = Np >= par.R and y > par.SP
        self.minutos_al_maximo = self.minutos_al_maximo + 1 if al_maximo else 0
        if not self.falla and self.minutos_al_maximo >= par.minutos_falla:
            self.falla = True
            self.k_falla = self.k
            self._log(f"FALLA: hace {self.minutos_al_maximo} min que el sistema está en el máximo "
                      f"de {_inst(int(par.R))} y no da abasto (llegan {_num(round(Cm))} "
                      f"solicitudes/min; con la CPU en {_num(par.SP)} % se atienden "
                      f"{_num(round(self.capacidad_maxima))} y al 100 % se procesan "
                      f"{_num(round(self.capacidad_procesamiento))}). No puede recuperarse.")
        if self.falla:
            return FALLA
        if al_maximo or y > par.SP + MARGEN_PERTURBADO:
            return PERTURBADO
        return NORMAL
