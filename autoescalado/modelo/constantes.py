"""Constantes del modelo.

Unidades internas: tiempos de servicio en segundos, tiempo simulado en minutos
(un paso k = IM = Ts = 1 min), CPU en %, carga en solicitudes/min.
"""

IM_MIN = 1.0              # Intervalo de monitoreo IM [min] (CloudWatch detallado, 7.8). Ts = IM.
IM_SEG = IM_MIN * 60.0    # IM [s]
TS = IM_MIN               # Período de muestreo del PI [min]

# Tipos de tráfico: C(k) ~ Poisson(Cm(k)) con una carga media base distinta para cada uno.
# SUPUESTO: valores elegidos para que con y = 50 % hagan falta 4, 10 y 30 instancias
# (cada instancia atiende 300 solicitudes/min al 50 % con S = 100 ms).
TRAFICOS = {"Bajo": 1200.0, "Medio": 3000.0, "Alto": 9000.0}

# SUPUESTO: el botón de falla lleva la demanda media, en forma permanente, a este múltiplo
# de lo que pueden procesar R instancias con la CPU al 100 % (R · IM/S). Como la sobrecarga
# sigue a R y a S, ni subiendo el máximo de instancias el sistema se recupera.
FACTOR_FALLA = 1.5

# SUPUESTO: margen sobre r a partir del cual se considera que el sistema está perturbado
# (evita que el ruido de llegadas marque "perturbado" en régimen) [puntos de % CPU].
MARGEN_PERTURBADO = 5.0

# Estados del sistema (señal "estado" del historial).
NORMAL, PERTURBADO, FALLA = 0, 1, 2
ESTADOS = ("Normal", "Perturbado", "Falla")
