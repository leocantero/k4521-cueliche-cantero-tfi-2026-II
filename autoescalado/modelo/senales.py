"""Diccionario único de señales y variables de la simulación.

Los nombres siguen las secciones 7 (modelo de control) y 9.3.1 (variables de la
simulación) del Entregable Final. Lo usan el modelo (claves del historial) y la UI
(leyendas).

Cada entrada: clave interna (identificador Python) -> Senal(simbolo, descripcion, unidad).
El símbolo es el nombre "oficial" de la señal.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Senal:
    simbolo: str
    descripcion: str
    unidad: str


SENALES = {
    # --- Tiempo -------------------------------------------------------------
    "k": Senal("k", "Paso de simulación (un paso = un intervalo de monitoreo IM)", "paso"),
    "minuto": Senal("minuto", "Tiempo simulado k·IM", "min"),

    # --- Señales de la sección 7 --------------------------------------------
    "r": Senal("r", "Valor de referencia (set point) de % CPU", "%"),
    "b": Senal("b(k)", "Medición de % CPU (CloudWatch), y(k) + ruido de medición", "%"),
    "e": Senal("e(k)", "Señal de error e(k) = b(k) − r", "%"),
    "uP": Senal("uP(k)", "Acción proporcional Kp·e(k)", "instancias"),
    "uI": Senal("uI(k)", "Acción integral Ki·AI(k)", "instancias"),
    "u": Senal("u(k)", "Salida del controlador sin redondear (instancias totales deseadas)", "instancias"),
    "Np": Senal("Np(k)", "Instancias pedidas: u(k) cuantizada", "instancias"),
    "R": Senal("R(k)", "Tope de instancias disponibles (vacío = sin límite)", "instancias"),
    "Ne": Senal("Ne(k)", "Instancias efectivas pedidas al ASG: min(Np, R) acotado por Nmin", "instancias"),
    "N": Senal("N(k)", "Instancias activas en servicio durante el intervalo k", "instancias"),
    "C": Senal("C(k)", "Solicitudes recibidas en el intervalo k", "solicitudes/min"),
    "Ci": Senal("Ci(k)", "Solicitudes por instancia C(k)/N(k)", "solicitudes/min"),
    "d": Senal("d(k)", "Perturbación (= C(k))", "solicitudes/min"),
    "y": Senal("y(k)", "% CPU real por instancia", "%"),

    # --- Variables de la sección 9.3.1 --------------------------------------
    "TPP": Senal("TPP", "Total de peticiones procesadas en el intervalo (= PR)", "solicitudes"),
    "TPS": Senal("TPS", "Total de peticiones satisfechas a tiempo: PR·PCS", "solicitudes"),
    "TPR": Senal("TPR", "Total de peticiones rechazadas (al operador de respaldo): TPP − TPS", "solicitudes"),
    "TA": Senal("TA", "Tiempo de aprovisionamiento sorteado en este paso (vacío si no se encendió)", "min"),
    "PCU": Senal("PCU", "Porcentaje de CPU usado (= y(k))", "%"),
    "SP": Senal("SP", "Set point (= r)", "%"),
    "Kp": Senal("Kp", "Ganancia proporcional", "instancias/%"),
    "Ki": Senal("Ki", "Ganancia integral", "instancias/(%·min)"),
    "LC": Senal("LC", "Latencia condicionada (fórmula pendiente de definir; sin valor)", "s"),
    "PR": Senal("PR", "Peticiones recibidas en el intervalo (= C(k) = d(k))", "solicitudes/min"),
    "CI": Senal("CI", "Cantidad de instancias (= N(k))", "instancias"),
    "VI": Senal("VI", "Variación de instancias N(k) − N(k−1)", "instancias"),
    "PCS": Senal("PCS", "Probabilidad de completar una solicitud dentro de t (M/M/1)", "-"),
    "AI": Senal("AI", "Acumulador integral AI(k) = AI(k−1) + e(k)·Ts", "%·min"),
    "IM": Senal("IM", "Intervalo de monitoreo (= Ts)", "min"),
    "PPM": Senal("PPM", "Capacidad máxima de peticiones por minuto por instancia IM/S", "solicitudes/min"),
    "LP": Senal("LP", "Latencia promedio M/M/1 S/(1 − rho) (vacío si saturado)", "s"),

    # --- Auxiliares ---------------------------------------------------------
    "Cm": Senal("Cm(k)", "Carga media del intervalo (antes del ruido de Poisson)", "solicitudes/min"),
    "rho": Senal("rho(k)", "Utilización por instancia Ci(k)·S/IM", "-"),
    "saturado": Senal("saturado", "1 si y(k)/100 ≥ 1 (cola M/M/1 inestable)", "-"),
    "integra": Senal("integra", "1 si se integró el error en este paso (0 = anti-windup actuando)", "-"),
    "estado": Senal("estado", "0 = normal, 1 = perturbado (recuperándose), 2 = falla", "-"),
    "falla": Senal("falla", "1 desde que se declaró la falla (permanente hasta reiniciar)", "-"),
}


def simbolo(clave: str) -> str:
    return SENALES[clave].simbolo


def etiqueta(clave: str) -> str:
    """Símbolo con unidad, para ejes y leyendas."""
    s = SENALES[clave]
    return f"{s.simbolo} [{s.unidad}]" if s.unidad not in ("-", "") else s.simbolo
