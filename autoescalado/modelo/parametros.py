"""Parámetros de la simulación y su validación.

Todo valor por defecto que no viene de la especificación está marcado SUPUESTO.
"""
from dataclasses import dataclass
from typing import Optional

from .constantes import TRAFICOS

# Nombres legibles de los parámetros, para el registro de eventos.
NOMBRES_PARAMETROS = {
    "Kp": "Ganancia proporcional Kp",
    "Ki": "Ganancia integral Ki",
    "SP": "Valor de referencia r (set point) [% de CPU]",
    "S": "Tiempo de servicio S [s]",
    "t": "Tiempo límite t [s]",
    "p": "Fracción objetivo a tiempo p",
    "Nmin": "Mínimo de instancias Nmin",
    "R": "Máximo de instancias R",
    "enfriamiento_scale_in": "Enfriamiento de scale-in [min]",
    "minutos_falla": "Minutos al máximo para declarar falla",
    "trafico": "Tipo de tráfico",
}


@dataclass
class Parametros:
    # --- Editables en el tablero -------------------------------------------
    # Controlador PI (7.1, 7.3, 7.8)
    # SUPUESTO (provisional): el entregable no fija Kp/Ki. Elegidos por asignación de polos
    # sobre la planta linealizada en el caso base (ver SIMULACION.md).
    Kp: float = 0.03             # [instancias/%]
    Ki: float = 0.03             # [instancias/(%·min)]
    SP: float = 50.0             # r = SP [%] (spec)

    # Servicio (7.7, 8)
    S: float = 0.100             # tiempo de servicio por solicitud [s] (spec)
    t: float = 1.0               # tiempo límite [s] (spec)
    p: float = 0.99              # fracción objetivo a tiempo (spec)

    # Instancias
    N0: int = 10                 # SUPUESTO: instancias iniciales (y = 50 % con tráfico Medio)
    Nmin: int = 1                # SUPUESTO: mínimo de instancias (spec: ≥ 1)
    # SUPUESTO: máximo de instancias (tamaño máximo del ASG / cuota de la cuenta). Define la
    # capacidad máxima del sistema; si la demanda la supera en forma sostenida, hay falla.
    R: float = 40
    # SUPUESTO: minutos seguidos al máximo de instancias, con la CPU sobre r, para declarar falla.
    minutos_falla: int = 15
    # SUPUESTO: tiempo mínimo sin scale-in después de que entran instancias o de la última baja.
    enfriamiento_scale_in: int = 5   # [min]

    # Carga (8.2.1, 10.6)
    trafico: str = "Medio"

    # --- Configurados por código (sin control en el tablero) ---------------
    anti_windup: bool = True     # spec (7.8). Sólo los tests lo desactivan (ejemplo de 7.8).
    a: float = 0.0               # inercia de y(k), a ∈ [0, 1) (spec: 0 por defecto)
    ruido_medicion: bool = True  # 7.8: CPU ruidosa
    sigma_medicion: float = 1.0  # SUPUESTO: σ del ruido gaussiano de medición [puntos de % CPU]
    # SUPUESTO (indicado por el autor, no surge de datos de AWS): TA uniforme entero 1..3 min.
    ta_modo: str = "uniforme"    # "uniforme" | "fijo" (los tests usan "fijo")
    ta_fijo: int = 2
    ta_min: int = 1
    ta_max: int = 3
    max_apagar: int = 1          # SUPUESTO: máximo de instancias que se dan de baja por intervalo
    C0: Optional[float] = None   # carga base; None -> la del tipo de tráfico
    ruido_llegadas: bool = True  # C(k) ~ Poisson(Cm(k)); False -> C(k) = Cm(k)
    perfil_diario: bool = False  # SUPUESTO: forma cosenoidal (mín. 4:00, máx. 16:00)
    amplitud_diaria: float = 0.5
    hora_inicial: float = 0.0
    semilla: int = 1

    def carga_base(self) -> float:
        return TRAFICOS[self.trafico] if self.C0 is None else self.C0

    def validar(self) -> list:
        err = []
        if self.Kp < 0 or self.Ki <= 0:
            err.append("Kp debe ser ≥ 0 y Ki > 0.")
        if not 0 <= self.SP <= 100:
            err.append("El valor de referencia debe estar entre 0 y 100 %.")
        if self.S <= 0 or self.t <= 0:
            err.append("S y t deben ser mayores que 0.")
        if not 0 < self.p < 1:
            err.append("p debe estar entre 0 y 1.")
        if not 0 <= self.a < 1:
            err.append("a debe estar en [0, 1).")
        if self.Nmin < 1:
            err.append("El mínimo de instancias debe ser al menos 1.")
        if self.R < self.Nmin:
            err.append("El máximo de instancias no puede ser menor que el mínimo.")
        if not self.Nmin <= self.N0 <= self.R:
            err.append("Las instancias iniciales tienen que estar entre el mínimo y el máximo.")
        if self.minutos_falla < 1:
            err.append("Los minutos para declarar falla deben ser al menos 1.")
        if self.ta_modo not in ("fijo", "uniforme"):
            err.append(f"Modo de TA inválido: {self.ta_modo}.")
        if self.ta_fijo < 0 or self.ta_min < 0 or self.ta_max < self.ta_min:
            err.append("TA: valores ≥ 0 y mínimo ≤ máximo.")
        if self.max_apagar < 1 or self.enfriamiento_scale_in < 0:
            err.append("El enfriamiento no puede ser negativo.")
        if self.trafico not in TRAFICOS:
            err.append(f"Tipo de tráfico desconocido: {self.trafico}.")
        if self.C0 is not None and self.C0 < 0:
            err.append("La carga base no puede ser negativa.")
        return err
