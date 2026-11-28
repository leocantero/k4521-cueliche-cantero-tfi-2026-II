# Simulación del lazo de auto-escalado (TFI — Tecnologías para la Automatización)

Simulación discreta del auto-escalado de instancias EC2 (Target Tracking) como lazo
cerrado con controlador PI que regula el % de CPU. Implementa las secciones 7 (modelo de
control), 8 (teoría de colas) y 9 (simulación) del Entregable Final.

## Cómo ejecutar

Requisito: Python 3.9 o superior con Tkinter. Tkinter viene con el instalador oficial de
Python para Windows y macOS; en Linux es el paquete `python3-tk` / `tk`. No usa paquetes
externos.

```bash
python main.py            # abre el tablero interactivo
python -m unittest -v     # corre los tests de verificación
```

### Uso del tablero

**Panel lateral**

- **Simulación:** Reproducir, Pausar, Avanzar un minuto, Reiniciar, velocidad (minutos
  simulados por segundo) y cantidad de minutos visibles en los gráficos.
- **Tráfico:**
  - Tipo de tráfico: Bajo, Medio o Alto.
  - Fin de evento: aumento de la carga en % del tráfico base, durante una cantidad de
    minutos configurable.
  - Reenvío tras corte de red: ráfaga de un minuto, en % del tráfico base.
- **Controlador PI:** valor de referencia r, Kp y Ki.
- **Servicio:** S, t y p.
- **Falla:** botón "Llevar el sistema a falla" y minutos al máximo para declarar la falla.
- **Instancias:** instancias al iniciar, mínimo, máximo de instancias R y enfriamiento de
  scale-in.

Todo se puede cambiar **durante la corrida** y rige desde el próximo minuto. La única
excepción es "Instancias al iniciar", que rige al reiniciar. Si un valor es inválido, se
muestra el motivo en rojo y se siguen usando los valores anteriores.

Los campos se modifican escribiendo o con las flechitas. La rueda del mouse no cambia
valores: sólo desplaza el panel lateral.

Si el tiempo de servicio hace imposible cumplir el objetivo (S ≥ t / ln(1/(1−p)), unos
217 ms con los valores base):
- no se muestra un uso máximo de CPU negativo ni se dibuja esa línea;
- aparece un aviso en rojo que indica el tiempo de servicio máximo admisible.

**Encabezado.** Muestra en texto plano:
- el minuto actual;
- las instancias en servicio y las que se están encendiendo;
- la CPU real y la medida;
- las instancias que pide el controlador;
- las solicitudes recibidas, atendidas a tiempo y rechazadas;
- el porcentaje atendido a tiempo comparado con el objetivo p;
- el consumo en instancias-hora;
- el uso de CPU máximo para cumplir el objetivo (ρmax).

**Cartel de estado** (debajo del encabezado):
- **Normal** (verde). Muestra la capacidad máxima del sistema.
- **Perturbado** (amarillo). Puede ser "recuperándose", si la CPU está más de 5 puntos
  sobre la referencia y el controlador todavía tiene margen, o "al máximo de instancias",
  con la cuenta de minutos hasta declarar la falla.
- **FALLA** (rojo). Indica desde qué minuto.

**Gráficos.** Todos comparten el eje x, en minutos. Desde que se declara la falla, todos
quedan sombreados en rojo.
1. **Medición b(k) y valor de referencia r [% de CPU]**, con una línea en el uso máximo
   para cumplir p (ρmax). La escala se ajusta a r y b(k) (no a ρmax) para que se vea la
   distancia entre ambos; si ρmax queda fuera, se marca en el borde con su valor.
2. **Respuesta y(k): CPU real [% de CPU]**, con escala ajustada a la señal.
3. **Señal de error e(k) = b(k) − r [% de CPU].**
4. **Salida del controlador [instancias]:** u(k) sin redondear y Np(k) truncada.
5. **Perturbación d(k) = C(k) [solicitudes/min].**
6. **Solicitudes atendidas a tiempo (TPS) y rechazadas (TPR) [solicitudes/min].**

**Registro de eventos (pie).** Lista los cambios de parámetros, las perturbaciones, los
encendidos y las bajas de instancias, y la declaración de falla.

### Falla

Una **falla** es un estado del que el sistema no puede recuperarse: la demanda supera la
capacidad máxima, es decir, R instancias trabajando en el valor de referencia
(R · IM/S · r/100; 12.000 solicitudes/min con los valores base). A diferencia de una
perturbación, no es pasajera.

- **Detección:** el controlador ya pide el máximo de instancias (Np(k) ≥ R) y la CPU real
  sigue sobre la referencia (y(k) > r) durante `minutos_falla` minutos seguidos (15 por
  defecto).
- **Es permanente:** queda declarada hasta reiniciar, aunque después baje la demanda o se
  cambien parámetros.
- **Botón "Llevar el sistema a falla":** desde el minuto siguiente y para siempre, la demanda
  media queda en al menos 1,5 veces lo que procesan R instancias con la CPU al 100 %
  (1,5 · R · IM/S; 36.000 solicitudes/min con los valores base).
  - Se recalcula en cada minuto con los R y S vigentes. Aunque después se suba el máximo de
    instancias o se cambie S, la CPU queda saturada y no se atiende nada a tiempo: el
    sistema nunca se recupera.
- **Detección por persistencia:** un fin de evento que supere la capacidad durante más
  de 15 minutos también se declara falla. Por ejemplo, tráfico Alto con +100 % durante
  60 min.

### Archivos

Todo lo de la simulación está en la raíz del repositorio. La matemática (`modelo/`) no
depende de la pantalla (`tablero/`).

```
.
├── main.py                  abre el tablero
├── SIMULACION.md            este documento
├── autoescalado/
│   ├── modelo/              matemática, sin interfaz gráfica
│   │   ├── constantes.py    IM, Ts, tipos de tráfico, factor de falla
│   │   ├── senales.py       diccionario único de señales: nombre, descripción y unidad
│   │   ├── colas.py         sección 8: ρmax, PCS, LP, PPM
│   │   ├── carga.py         perturbaciones: Poisson, escalón, impulso, perfil diario
│   │   ├── control.py       sección 7: PI discreto, truncamiento, switch y anti-windup
│   │   ├── parametros.py    parámetros, valores por defecto (SUPUESTO) y validación
│   │   └── simulacion.py    sección 9: el paso k, el ASG y el estado del sistema (falla)
│   └── tablero/             tablero interactivo (Tkinter)
│       ├── app.py           ventana, panel lateral, encabezado, cartel y registro
│       ├── graficos.py      gráficos y escalas
│       ├── formato.py       formato de números (12.345,6)
│       └── estilo.py        colores y fuentes
└── tests/
    └── test_modelo.py       verificación automática
```

## Modelo implementado

Parámetros base: IM = Ts = 1 min, S = 100 ms, t = 1 s, p = 0,99, r = SP = 50 %.

Constantes derivadas:

- PPM = IM / S = 600 solicitudes/min por instancia
- ρmax = 1 − (S/t)·ln(1/(1−p)) ≈ 0,5395

### Ecuaciones de un paso k, en el orden en que se calculan

**1. Actuador (ASG), eventos que vencen en k**

- Entran en servicio las instancias de la tabla de eventos futuros (TEF) con tiempo de
  entrada ≤ k. Salen las bajas decididas en k−1.
- N(k) = N(k−1) + entradas − bajas
- VI(k) = N(k) − N(k−1)

**2. Perturbación**

- Cm(k) = C0 + Σ escalones activos + Σ impulsos en k, acotado a Cm ≥ 0. C0 depende del
  tipo de tráfico.
- C(k) ~ Poisson(Cm(k))
- PR(k) = d(k) = C(k)

**3. Planta**

- Ci(k) = C(k) / N(k)
- rho(k) = Ci(k) · S / IM
- y(k) = a·y(k−1) + (1−a)·100·min(rho(k), 1), con a = 0. Además, PCU(k) = y(k).
- b(k) = y(k) + ruido de medición ~ N(0, σ = 1 punto de %), acotado a [0, 100].

**4. Resultado, con rho = y(k)/100**

- LP(k) = S / (1 − rho). Si rho ≥ 1, el paso se marca "saturado".
- PCS(k) = 1 − exp(−(1 − rho)·t / S). Si rho ≥ 1, PCS(k) = 0.
- TPP(k) = PR(k)
- TPS(k) = PR(k)·PCS(k)
- TPR(k) = TPP(k) − TPS(k)
- Acumulados: ΣTPP, ΣTPS, ΣTPR, PCS global = ΣTPS / ΣTPP e instancias·hora += N(k)·IM/60.

**5. Controlador PI**

- e(k) = b(k) − r
- AI(k) = AI(k−1) + e(k)·Ts. En k = 0 se toma AI(0) = (N0 − Kp·e(0)) / Ki, de modo que u(0) = N0.
- uP(k) = Kp·e(k)
- uI(k) = Ki·AI(k)
- u(k) = uP(k) + uI(k). Es la cantidad total de instancias, sin redondear.
- Np(k) = truncamiento de u(k)

**6. Switch**

- Ne(k) = max(Nmin, min(Np(k), R(k)))

**7. Anti-windup**

Siempre activo. La salida está **limitada** cuando:
- el switch recorta Np(k), es decir, Ne(k) ≠ Np(k) por R o Nmin; o
- la **asimetría de scale-in** no deja bajar hasta Ne(k) en este minuto: e(k) < 0 y
  Ne(k) < piso. El piso es la capacidad comprometida menos lo que se puede apagar en el
  minuto: 0 en enfriamiento, si no 1.

Si la salida está limitada, se descarta la integración del paso, AI(k) = AI(k−1), y se
recalculan uI, u, Np y Ne.

Si sin integrar la salida ya no está limitada, es porque el salto de un solo paso cruzaba
el límite. En ese caso se integra sólo hasta el límite: AI(k) tal que u(k) = R si e > 0, o
u(k) = max(Nmin, piso) si e < 0. Así el integrador acompaña a las instancias reales:
- no queda congelado por debajo de R con la CPU saturada;
- no sigue bajando mientras la asimetría demora las bajas.

**7 bis. Estado del sistema**

- Minutos al máximo = minutos seguidos con Np(k) ≥ R y y(k) > r.
- Si llegan a `minutos_falla`, se declara FALLA, que es permanente.
- Si no hay falla, el estado es "perturbado" cuando se está al máximo o cuando
  y(k) > r + 5. Si no, es "normal".

**8. Actuador (ASG), decisión**

Se toma la capacidad comprometida = N(k) − bajas programadas + instancias en aprovisionamiento.

- **Si Ne(k) > comprometida:** se encienden Ne(k) − comprometida instancias. Se sortea
  TA ~ uniforme entero entre 1 y 3 min y se agenda en la TEF su entrada en k + 1 + TA.
- **Si Ne(k) < comprometida, y pasó el enfriamiento desde la última entrada de instancias
  o la última baja:** se quita 1 instancia.
  - Si hay alguna en aprovisionamiento, se cancela esa.
  - Si no, se da de baja una activa, que sale en k + 1.

### Sintonía provisional de Kp y Ki

El entregable no fija valores. Los defaults Kp = 0,03 instancias/% y Ki = 0,03 instancias/(%·min)
son **provisionales**. Se obtuvieron así:

1. Se linealizó la planta: δy = −K·δN, con K = y0/N0.
2. Retardo total d = 1 + TA, que vale entre 2 y 4 pasos.
3. Ecuación característica: (z − 1)·z^d + K·[(Kp + Ki)·z − Kp] = 0.
4. Módulo del polo dominante en cada tipo de tráfico:

| Tráfico | Instancias con y = 50 % | K [%/instancia] | \|z\|max (d = 2…4) |
|---|---|---|---|
| Bajo | 4 | 12,5 | 0,95 |
| Medio | 10 | 5 | 0,85 |
| Alto | 30 | 1,67 | 0,95 |

Como K = y/N, **la ganancia de la planta disminuye cuando crecen las instancias** y el lazo
responde más lento con tráfico Alto. El entregable no contempla ganancias variables, así
que no se implementan.

## Supuestos y parámetros sin valor en el entregable

Todos están marcados `SUPUESTO` en el código.

| Parámetro | Valor | ¿Editable en el tablero? | Motivo |
|---|---|---|---|
| Kp, Ki | 0,03 / 0,03 | Sí | Provisionales; ver la sintonía arriba |
| Tipos de tráfico | Bajo 1200, Medio 3000, Alto 9000 solicitudes/min, con llegadas Poisson | Sí (desplegable) | Con y = 50 % hacen falta 4, 10 y 30 instancias |
| Instancias al iniciar N0 | 10 | Sí | Equilibrio del tráfico Medio |
| Mínimo de instancias Nmin | 1 | Sí | La especificación sólo exige ≥ 1 |
| Máximo de instancias R | 40 | Sí | Tamaño máximo del grupo o cuota de la cuenta. Define la capacidad máxima y, con ella, la falla. No se modela el lazo de ML |
| Minutos al máximo para declarar falla | 15 | Sí | Distingue una falla de un pico pasajero |
| Demanda del botón de falla | 1,5 × R · IM/S (todas las instancias al 100 % de CPU), permanente y recalculada con R y S | No | Asegura que ni con el máximo de instancias, aunque se aumente, se dé abasto |
| Margen de "perturbado" | 5 puntos de % CPU sobre r | No | Evita que el ruido de llegadas marque "perturbado" en régimen |
| Enfriamiento de scale-in | 5 min desde la última entrada de instancias o la última baja | Sí | Asimetría de 7.8: tiempo que se mantienen las instancias encendidas por un pico |
| Máx. instancias a apagar por intervalo | 1 | No | Asimetría de 7.8, valor conservador |
| TA | Entero uniforme entre 1 y 3 min, uno por cada decisión de scale-out | No | Lo indicó el autor; no surge de datos de AWS |
| Truncamiento | Única cuantización | No | 7.3 |
| Anti-windup | Siempre activo; no integra cuando R, Nmin o la asimetría de scale-in limitan la salida, e integra hasta el límite si el salto lo cruzaba | No | 7.8. La asimetría se agregó a la especificación porque sin ella el integrador se descargaba durante el scale-in lento |
| Inercia a | 0 | No | La especificación lo pide por defecto |
| Ruido de medición | Gaussiano, σ = 1 punto de % CPU | No | Mínimo, para que b(k) se distinga de y(k) |
| Perturbaciones sugeridas | Fin de evento +100 % durante 60 min; reenvío +200 % | Sí | Relativas al tráfico base para que sirvan en los tres tipos |
| Perfil diario | Desactivado. Coseno con mín. a las 4:00 y máx. a las 16:00 | Sólo por código | Se simplificó la carga del tablero |
| y(−1) | Valor estacionario del primer intervalo | No | Evita un transitorio artificial de arranque |
| Cambio de Ki en vivo | Se reescala AI para que uI no salte | — | Transferencia sin salto |
| Semilla | 1 (fija) | No | Corridas reproducibles |
| PR = C(k) = d(k) | Misma perturbación | — | Equivalencia de la especificación |
| LC (latencia condicionada) | Sin valor | — | Figura en 9.3.1; falta definir su fórmula |

## Observaciones para el entregable

- **Gráficos.** La consigna pide los seis paneles por separado. En el tablero, r y b(k) se
  reúnen en un panel (junto con ρmax) e y(k) va en otro; el espacio libre se usa para las
  solicitudes atendidas y rechazadas.
- **Discrepancia en PCS con S = 150 ms.** PCS(rho = 0,5; S = 150 ms; t = 1 s) =
  1 − exp(−0,5/0,15) ≈ **0,964**. El entregable indica 92 %. El código usa la fórmula de 8.2
  sin ajustes.
- **Valor límite de S.** ρmax ≤ 0 para S ≥ t / ln(1/(1−p)) ≈ 217 ms. Con esos tiempos de
  servicio no se puede cumplir p = 0,99.
- **Windup por la asimetría (para comentar en 7.8).** Si el anti-windup sólo actuara por
  R o Nmin, como pedía originalmente la especificación, al bajar la demanda pasaría esto:
  1. El scale-in limitado demora la baja de N.
  2. Mientras tanto el integrador se sigue descargando.
  3. Al llegar al equilibrio, u(k) queda muy por debajo de lo necesario: se apagan
     instancias de más y hay un pico de CPU.

  Con tráfico Medio y un fin de evento de +100 %, N bajaba hasta 7 (equilibrio 10) y la
  CPU subía al 74 %. Con tráfico Bajo producía un ciclo límite permanente entre 3, 4 y 5
  instancias. Con la integración suspendida también por la asimetría, N baja de 20 a 10
  sin pasarse, la CPU no supera el 53 % y el tráfico Bajo se estabiliza en 4 instancias.
- **Anti-windup y R(k).** Para ver el ejemplo de 7.8, bajar el máximo de instancias (por
  ejemplo a 12) y disparar un fin de evento grande. El caso sin anti-windup se verifica en
  los tests: AI crece durante la saturación y el scale-in se demora.

## Diagrama de flujo de un paso de simulación (para 9.4)

```mermaid
flowchart TD
    A([Inicio del paso k]) --> B[Procesar TEF:<br/>entran instancias con TEI ≤ k,<br/>salen las bajas decididas en k−1]
    B --> C["N(k) = N(k−1) + entradas − bajas<br/>VI = N(k) − N(k−1)"]
    C --> D["Cm(k) = C0 + escalones + impulsos"]
    D --> F["C(k) ~ Poisson(Cm(k))<br/>PR = d(k) = C(k)"]
    F --> H["Ci(k) = C(k)/N(k)<br/>rho(k) = Ci·S/IM"]
    H --> I["y(k) = a·y(k−1) + (1−a)·100·min(rho, 1)"]
    I --> J["b(k) = y(k) + ruido de medición"]
    J --> K{"¿y(k)/100 ≥ 1?"}
    K -- Sí --> L["Saturado: PCS = 0, LP sin valor"]
    K -- No --> M["LP = S/(1−rho)<br/>PCS = 1 − e^(−(1−rho)·t/S)"]
    L --> N
    M --> N["TPP = PR; TPS = PR·PCS; TPR = TPP − TPS<br/>Acumular ΣTPP, ΣTPS, ΣTPR"]
    N --> O["e(k) = b(k) − r<br/>AI(k) = AI(k−1) + e(k)·Ts"]
    O --> P["u(k) = Kp·e(k) + Ki·AI(k)<br/>Np(k) = trunc(u(k))<br/>Ne(k) = max(Nmin, min(Np, R))"]
    P --> Q{"¿Salida limitada?<br/>Ne ≠ Np, o e < 0 y Ne < piso de la asimetría<br/>(anti-windup)"}
    Q -- Sí --> R["AI(k) = AI(k−1)<br/>recalcular u, Np, Ne<br/>(si ya no satura: integrar hasta el límite)"]
    Q -- No --> S
    R --> S{"Ne vs. capacidad comprometida"}
    S -- "Ne > comprometida" --> T["Sortear TA ∈ {1, 2, 3} min<br/>agendar entrada en k+1+TA (TEF)"]
    S -- "Ne < comprometida" --> U{"¿Pasó el enfriamiento<br/>de scale-in?"}
    U -- Sí --> V["Quitar 1 instancia:<br/>cancelar una en aprovisionamiento<br/>o dar de baja una activa en k+1"]
    U -- No --> W
    S -- "Igual" --> W
    T --> W
    V --> W{"¿Np ≥ R y y(k) > r?"}
    W -- Sí --> W1["minutos al máximo += 1"]
    W -- No --> W2["minutos al máximo = 0"]
    W1 --> F{"¿minutos al máximo ≥ minutos_falla?"}
    F -- Sí --> F1["Declarar FALLA (permanente)"]
    F -- No --> G
    W2 --> G
    F1 --> G["Guardar señales y estado del paso en el historial"]
    G --> X([k = k + 1])
```
