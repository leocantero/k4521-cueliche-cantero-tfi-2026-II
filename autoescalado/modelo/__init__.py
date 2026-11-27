"""Modelo matemático de la simulación (secciones 7, 8 y 9 del Entregable Final).

Sin dependencias de UI ni de paquetes externos. Módulos:

- constantes  IM, Ts, tipos de tráfico, factor de falla
- senales     diccionario único de señales (nombre, descripción, unidad)
- colas       sección 8: ρmax, PCS, LP, PPM
- carga       perturbaciones: Poisson, escalón, impulso, perfil diario
- control     sección 7: PI discreto, truncamiento, switch y anti-windup
- parametros  parámetros y validación
- simulacion  sección 9: el paso k, el ASG y el estado del sistema (falla)
"""
from .carga import poisson
from .colas import lp, pcs, ppm, rho_max, s_maximo
from .constantes import FACTOR_FALLA, IM_MIN, TRAFICOS
from .control import cuantizar
from .parametros import Parametros
from .senales import SENALES
from .simulacion import Simulacion
