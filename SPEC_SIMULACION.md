# Refactor de la simulación del TFI: adaptarla al Entregable Final

## Contexto
Este repo tiene la simulación de un TFI de Tecnologías para la Automatización (UTN FRBA):
auto-escalado de instancias EC2 (AWS Auto Scaling, Target Tracking) modelado como lazo
cerrado de control DISCRETO con controlador PI, que controla el % de CPU. La carga es el
back office de una plataforma de estacionamientos sin ticket con lectura de patentes.

La versión actual es anterior al entregable. Hay que refactorizarla para que el modelo,
los nombres de señales/variables y los resultados coincidan con las secciones 7 (modelo
de control), 8 (teoría de colas) y 9 (simulación) del entregable, resumidas abajo.
Esta especificación es la fuente de verdad: si el código actual la contradice, gana la
especificación. Si algo no está definido acá, no lo inventes: dejalo como parámetro
configurable, marcalo con un comentario `SUPUESTO` y listalo en SIMULACION.md.

## Forma de trabajo
1. Antes de tocar código, leé todo el repo y devolveme:
   (a) stack y cómo se ejecuta hoy;
   (b) tabla de correspondencia entre lo que existe y cada punto de esta especificación
       (está / está distinto / falta);
   (c) plan del refactor en pasos.
   Esperá mi OK antes de implementar.
2. Implementá en pasos chicos. La matemática va en un módulo separado de la UI, con tests.
3. Mantené el stack actual salvo que impida cumplir el requisito de ejecución del tablero.
   Si proponés cambiarlo, justificalo en el plan.
4. Al terminar, generá SIMULACION.md con: cómo ejecutar; el modelo implementado (ecuaciones
   en el orden en que se calculan en cada paso); lista de supuestos y parámetros sin valor
   en el entregable; y un borrador en Mermaid del diagrama de flujo de un paso de simulación
   (va a la sección 9.4 del entregable).

## Especificación

### Tiempo
- Simulación por Δt constante (9.2). Un paso k = intervalo de monitoreo IM = 1 min
  (monitorización detallada de CloudWatch, 7.8). Ts = IM.

### Parámetros del servicio (7.7 y 8)
- S = 100 ms: tiempo de servicio por solicitud. Cada instancia se modela como un único
  servidor equivalente M/M/1 (9.3.2).
- t = 1 s: tiempo límite. p = 0,99: fracción objetivo de solicitudes a tiempo.
- PPM = IM / S: capacidad máxima de peticiones por minuto por instancia (600 con valores base).
- r = SP = 50 % por defecto.
- Mostrar ρmax = 1 − (S/t)·ln(1/(1−p)) como referencia (≈ 53,95 % con valores base).

### Nombres (usar exactamente estos en código, leyendas y CSV)
Señales de la sección 7: r, b(k), e(k), uP(k), uI(k), u(k), Np(k), R(k), Ne(k), N(k),
C(k), Ci(k), d(k), y(k).
Variables de 9.3.1: TPP, TPS, TPR, TA, PCU, SP, Kp, Ki, LC, PR, CI, VI, PCS, AI, IM, PPM, LP.
Equivalencias: PR = C(k) = d(k) (la misma perturbación; SUPUESTO), PCU = y(k), CI = N(k),
AI = acumulador integral, VI(k) = N(k) − N(k−1), SP = r.
Centralizá esto en un único diccionario con nombre, descripción y unidad.
Evitá letras griegas en nombres de señales nuevas (en el código, `rho` para la utilización).

### Perturbación / carga (8.2.1 y 10.6)
- Cm(k) [solicitudes/min, carga media] = base C0 + componentes activables y combinables:
  - Perfil diario: variación lenta en 24 h (bajo de noche, alto en horas de movimiento),
    forma paramétrica simple con amplitud editable.
  - Fin de evento: escalón de amplitud y duración configurables (muchos intervalos).
  - Reenvío tras corte de red: ráfaga de 1 intervalo (impulso) con cantidad configurable.
- C(k) ~ Poisson(Cm(k)) por intervalo. Opción para desactivar el ruido (C(k) = Cm(k)) y
  comparar con la teoría. Semilla configurable.

### Planta (instancias + carga)
En cada paso k, con las N(k) instancias activas en ese intervalo:
1. Ci(k)  = C(k) / N(k)                     (balanceo uniforme, 8.2.1)
2. rho(k) = Ci(k) · S / IM                  (utilización por instancia)
3. y(k)   = a·y(k−1) + (1−a)·100·min(rho(k), 1)
   a ∈ [0, 1) representa la "inercia" de 7.2; a = 0 por defecto (sin inercia).
4. b(k)   = y(k) + ruido de medición opcional (7.8: CPU ruidosa). Por defecto sin ruido.

### Resultado (8.2), usando rho = y(k)/100
- LP(k)  = S / (1 − rho) si rho < 1; si rho ≥ 1 la cola es inestable: marcar "saturado".
- PCS(k) = 1 − exp(−(1 − rho)·t / S) si rho < 1; 0 si rho ≥ 1.
- TPP(k) = PR(k); TPS(k) = PR(k)·PCS(k); TPR(k) = TPP(k) − TPS(k)
  (las rechazadas van al operador de respaldo, sin reintentos: 9.3.2).
- Acumulados de la corrida: ΣTPP, ΣTPS, ΣTPR y PCS global = ΣTPS / ΣTPP, comparado con p.

### Controlador PI discreto (7.1, 7.3, 7.8)
- e(k)  = b(k) − r   (acción inversa: CPU sobre el SP → error positivo → más instancias;
  Kp, Ki > 0)
- AI(k) = AI(k−1) + e(k)·Ts
- uP(k) = Kp·e(k);  uI(k) = Ki·AI(k);  u(k) = uP(k) + uI(k)   [instancias, sin redondear]
- u(k) es la cantidad TOTAL de instancias deseadas, no un incremento. Inicializar AI(0)
  para que u(0) = N0 (arranque sin salto).
- Np(k) = cuantización de u(k). Por defecto truncamiento (7.3: 0,8 → 0; 1,5 → 1);
  configurable: truncar / redondear / techo.
- Asimetría (7.8): el scale-in es más lento que el scale-out. El entregable no da valores:
  parámetros configurables (máx. instancias a apagar por intervalo y/o enfriamiento de
  scale-in), por defecto conservadores, marcados SUPUESTO.
- Sin acción derivativa (7.8: provoca flapping).
- Kp y Ki: el entregable no fija valores (7.6 menciona asignación de polos). Defaults que
  hagan converger el caso base, marcados como provisionales.

### Reserva (lazo ML), switch y actuador
- R(k): instancias de reserva disponibles que provee el lazo superior de ML (ΔT = 1 h).
  En la simulación es una señal exógena editable que cambia como mucho cada 60 pasos.
  NO implementar ningún modelo de ML.
- Ne(k) = min(Np(k), R(k)), acotado inferiormente por Nmin (≥ 1, configurable).
- ASG: las instancias que se encienden entran en servicio después del tiempo de
  aprovisionamiento TA (tabla de eventos futuros 9.3.4: TEF = TAI). Las que se apagan salen
  en el paso siguiente. TA configurable: fijo en minutos o aleatorio con distribución
  configurable (9.3.1 lo trata como función de densidad).
- Retardo: lo que se decide con la medición del intervalo k rige desde k+1 (más TA si
  enciende), coherente con N(k−1) en la ecuación 7.2. N(k) = instancias activas en servicio.

### Anti-windup (7.8)
- Toggle, activado por defecto: cuando Ne(k) ≠ Np(k) por el tope R(k) o por Nmin,
  no integrar el error en ese paso (integración condicional).
- Al desactivarlo se tiene que poder reproducir el efecto del ejemplo de 7.8
  (integrador cargado → el scale-in se demora cuando baja la demanda).

### Tablero interactivo (requisito del profesor)
- Configurar parámetros y señales y ver evolucionar todas las señales en forma dinámica.
  Se tienen que poder cambiar parámetros y disparar perturbaciones DURANTE la corrida.
- Controles: play / pausa / paso a paso / reset / velocidad. Botones para disparar escalón
  e impulso en el instante actual.
- Parámetros editables: Kp, Ki, SP, S, t, p, a, N0, Nmin, R(k), TA, asimetría,
  cuantización, anti-windup on/off, ruido de llegadas y de medición, C0 y amplitudes de
  perturbación, semilla.
- Gráficos (eje x en minutos). Los seis primeros son obligatorios (los pidió el profesor):
  cada uno en su propio panel, titulado con el nombre del profesor y el símbolo:
  1. Valor de referencia — r
  2. Señal de error — e(k)
  3. Salida del controlador — u(k) (sin redondear) y Np(k) (cuantizada) superpuestas
  4. Respuesta — y(k) (% CPU real), con línea en ρmax
  5. Medición — b(k) (% CPU medido por CloudWatch). Debe verse distinta de y(k)
     cuando el ruido de medición está activo.
  6. Perturbación — d(k) = C(k) (solicitudes/min)
  Complementarios (pueden ir debajo o en una pestaña aparte):
  7. Acciones uP(k), uI(k) y acumulador AI(k)
  8. Np(k), R(k), Ne(k), N(k)
  9. Ci(k)
  10. PCS(k) con línea en p; LP(k) con línea en t
- Los seis paneles obligatorios comparten eje x y se ven a la vez sin hacer scroll
  en una pantalla de notebook. Opción para superponer r, y(k) y b(k) en un solo
  panel de comparación.
- Indicadores: PCS global, ΣTPR, instancias·hora consumidas (costo relativo).
- Export CSV de todas las señales por paso, con los nombres de arriba.
- Ejecución sencilla para el profesor: idealmente un único archivo HTML que se abre en el
  navegador, o un solo comando. Documentarlo en SIMULACION.md.

## Verificación (tests automáticos)
- ρmax(S = 100 ms, t = 1 s, p = 0,99) ≈ 0,5395
- PCS(rho = 0,5) ≈ 0,9933 y LP(rho = 0,5) = 200 ms
- ρmax para S = 50 / 60 / 80 / 150 ms ≈ 77,0 / 72,4 / 63,2 / 30,9 %; ρmax ≤ 0 para S ≥ ~217 ms
- PCS(rho = 0,5, S = 150 ms) ≈ 0,964 (el entregable dice 92 %: reportá la discrepancia, no
  ajustes el código a ese número)
- Carga constante determinística, sin ruido y R sin limitar: el lazo converge a y ≈ SP
  (dentro del error de cuantización) con N estable.
- R(k) bajo + escalón grande: sin anti-windup AI crece durante la saturación y el scale-in
  se demora; con anti-windup no.
- Siempre Nmin ≤ Ne(k) ≤ R(k).

## Restricciones
- No modifiques documentos del entregable; solo código y SIMULACION.md.
- No inventes datos de AWS (tiempos reales de aprovisionamiento, cooldowns, etc.).
  Todo valor por defecto que no venga de esta especificación va marcado SUPUESTO.
