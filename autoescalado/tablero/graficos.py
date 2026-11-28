"""Dibujo de los gráficos del tablero sobre un Canvas de Tkinter.

Escalas con valores redondos (1, 2, 2,5 o 5 × 10^n), eje x en minutos y sombreado
desde que se declara la falla.
"""
import math
import tkinter as tk

from .estilo import FUENTE, GRILLA, GRIS, ROJO, SOMBRA_FALLA, TEXTO
from .formato import fmt

# Gráficos obligatorios. Series: (clave del historial, color, estilo, leyenda).
# estilo: "linea" | "escalon" | "punteada".
# escala: ("fija", min, max, paso) | ("simetrica",) | ("desde_cero", entero) | ("auto", entero)
#         | ("ajustada", min_semi_rango): se ajusta sólo a las series (no a las referencias)
#           para que se vea la distancia entre la medición y el valor de referencia.
GRAFICO_MEDICION = {
    "titulo": "Medición b(k) y Valor de referencia r [% de CPU]",
    "series": [
        ("r", "#475569", "punteada", "Valor de referencia r (set point)"),
        ("b", "#7c3aed", "linea", "Medición b(k): CPU medida por CloudWatch"),
    ],
    "referencias": ["rho_max"],
    "escala": ("ajustada", 1.0),
    "unidad": "%",
}
GRAFICO_RESPUESTA = {
    "titulo": "Respuesta y(k): CPU real [% de CPU]",
    "series": [("y", "#16a34a", "linea", "Respuesta y(k): CPU real")],
    "referencias": [],
    "escala": ("ajustada", 1.0),
    "unidad": "%",
}
GRAFICOS = [
    GRAFICO_MEDICION,
    GRAFICO_RESPUESTA,
    {
        "titulo": "Señal de error e(k) = b(k) − r [% de CPU]",
        "series": [("e", ROJO, "linea", "Error e(k): CPU medida menos referencia")],
        "referencias": ["cero"],
        "escala": ("simetrica",),
        "unidad": "%",
    },
    {
        "titulo": "Salida del controlador: instancias deseadas [instancias]",
        "series": [
            ("u", "#2563eb", "linea", "u(k): salida del PI sin redondear"),
            ("Np", "#f59e0b", "escalon", "Np(k): salida truncada"),
        ],
        "referencias": [],
        "escala": ("auto", True),
        "unidad": "",
    },
    {
        "titulo": "Perturbación d(k) = C(k): solicitudes recibidas [solicitudes/min]",
        "series": [("d", "#ea580c", "linea", "d(k): solicitudes recibidas por minuto")],
        "referencias": [],
        "escala": ("desde_cero", True),
        "unidad": "",
    },
    {
        "titulo": "Solicitudes atendidas a tiempo y rechazadas [solicitudes/min]",
        "series": [
            ("TPS", "#16a34a", "linea", "Atendidas dentro del tiempo límite t (TPS)"),
            ("TPR", ROJO, "linea", "Rechazadas, van al operador de respaldo (TPR)"),
        ],
        "referencias": [],
        "escala": ("desde_cero", True),
        "unidad": "",
    },
]


def _rango_visible(n, ventana):
    i0 = max(0, n - ventana) if ventana > 0 else 0
    k1 = max(n - 1, i0 + (ventana - 1 if ventana > 0 else 10))
    return i0, n, i0, k1

def dibujar(c, sim, ventana):
    """Dibuja los gráficos del historial de `sim` en el canvas `c`.

    ventana: minutos visibles (0 = todos)."""
    c.delete("all")
    rango = _rango_visible(len(sim.historial["k"]), ventana)
    ancho = max(c.winfo_width(), 400)
    alto = max(c.winfo_height(), 300)
    sep = 6
    pw = (ancho - 3 * sep) / 2
    ph = (alto - 4 * sep) / 3
    for idx, g in enumerate(GRAFICOS):
        col, fila = idx % 2, idx // 2
        _dibujar_panel(c, sim, rango, sep + col * (pw + sep), sep + fila * (ph + sep), pw, ph, g)

def _referencias(sim, nombres):
    salida = []
    for nombre in nombres:
        if nombre == "rho_max":
            if sim.objetivo_alcanzable:
                v = 100 * sim.rho_max
                salida.append((v, ROJO, f"Uso máximo para cumplir el objetivo p: {fmt(v, 1)} %"))
            else:   # sin línea: no hay uso de CPU que cumpla el objetivo
                salida.append((None, ROJO, "⚠ Con este tiempo de servicio no es posible "
                                           "cumplir el objetivo p"))
        elif nombre == "cero":
            salida.append((0.0, "#94a3b8", None))
    return salida

def _dibujar_panel(c, sim, rango, x, y, w, h, g):
    c.create_rectangle(x, y, x + w, y + h, outline="#cbd5e1")
    c.create_text(x + 6, y + 4, anchor=tk.NW, text=g["titulo"], fill="#0f172a",
                  font=(FUENTE, 9, "bold"))

    hist = sim.historial
    i0, i1, k0, k1 = rango
    referencias = _referencias(sim, g["referencias"])

    # Leyenda (con salto de línea si no entra)
    entradas = [(color, estilo == "punteada", texto) for _, color, estilo, texto in g["series"]]
    entradas += [(color if v is not None else None, True, texto)
                 for v, color, texto in referencias if texto]
    lx, ly = x + 8, y + 24
    for color, punteada, texto in entradas:
        relleno = TEXTO if color is not None else ROJO
        item = c.create_text(lx + 18, ly, anchor=tk.W, text=texto, fill=relleno, font=(FUENTE, 8))
        x_fin = c.bbox(item)[2]
        if x_fin > x + w - 6 and lx > x + 8:
            c.delete(item)
            lx, ly = x + 8, ly + 14
            item = c.create_text(lx + 18, ly, anchor=tk.W, text=texto, fill=relleno,
                                 font=(FUENTE, 8))
            x_fin = c.bbox(item)[2]
        if color is not None:
            c.create_line(lx, ly, lx + 14, ly, fill=color, width=2,
                          dash=(4, 2) if punteada else None)
        lx = x_fin + 14

    izq, der = x + 58, x + w - 10
    arr, aba = ly + 12, y + h - 18
    if der - izq < 40 or aba - arr < 24:
        return

    # Escala Y con valores redondos
    valores = [v for clave, _, _, _ in g["series"] for v in hist[clave][i0:i1] if v is not None]
    if g["escala"][0] != "ajustada":
        valores += [v for v, _, _ in referencias if v is not None]
    lo, hi, paso = _escala(valores, g["escala"])
    dif = hi - lo

    def py(v):
        return aba - (v - lo) / dif * (aba - arr)

    def px(k):
        return izq + (k - k0) / max(k1 - k0, 1) * (der - izq)

    # Sombreado desde que se declaró la falla
    if sim.k_falla is not None and sim.k_falla <= k1:
        c.create_rectangle(px(max(sim.k_falla, k0)), arr, der, aba,
                           fill=SOMBRA_FALLA, outline="")

    decimales = _decimales(paso)
    n_marcas = int(round(dif / paso))
    for j in range(n_marcas + 1):
        v = lo + j * paso
        yy = py(v)
        c.create_line(izq, yy, der, yy, fill=GRILLA)
        texto = fmt(v, decimales) + (f" {g['unidad']}" if g["unidad"] else "")
        c.create_text(izq - 4, yy, anchor=tk.E, text=texto, fill=GRIS, font=(FUENTE, 8))
    for kk in _marcas(k0, k1):
        xx = px(kk)
        c.create_line(xx, arr, xx, aba, fill=GRILLA)
        c.create_text(xx, aba + 2, anchor=tk.N, text=fmt(kk, 0), fill=GRIS, font=(FUENTE, 8))
    c.create_text(der, y + h - 2, anchor=tk.SE, text="minutos", fill=GRIS, font=(FUENTE, 8))

    for v, color, _ in referencias:
        if v is None:
            continue
        if lo <= v <= hi:
            c.create_line(izq, py(v), der, py(v), fill=color, dash=(3, 3))
        else:   # fuera de la escala ajustada: flecha en el borde hacia donde está
            arriba = v > hi
            yy = arr + 2 if arriba else aba - 2
            c.create_line(izq, yy, der, yy, fill=color, dash=(1, 4))
            c.create_text(der - 4, yy + (2 if arriba else -2), anchor=tk.NE if arriba else tk.SE,
                          text=f"{'▲' if arriba else '▼'} {fmt(v, 1)} {g['unidad']} (fuera de escala)",
                          fill=color, font=(FUENTE, 8))

    ks = hist["k"][i0:i1]
    for clave, color, estilo, _ in g["series"]:
        for tramo in _tramos(ks, hist[clave][i0:i1], int(der - izq), estilo == "escalon"):
            puntos = []
            for kk, v in tramo:
                puntos.extend((px(kk), py(min(max(v, lo), hi))))
            if len(puntos) >= 4:
                c.create_line(*puntos, fill=color, width=1.4,
                              dash=(5, 3) if estilo == "punteada" else None)
            elif puntos:
                c.create_oval(puntos[0] - 1.5, puntos[1] - 1.5, puntos[0] + 1.5,
                              puntos[1] + 1.5, fill=color, outline=color)


def _paso_redondo(crudo, entero=False):
    """Paso de grilla 1, 2, 2,5 o 5 × 10^n (sin 2,5 en ejes de enteros)."""
    if crudo <= 0 or (entero and crudo <= 1):
        return 1.0
    mag = 10 ** math.floor(math.log10(crudo))
    for m in ((1, 2, 5, 10) if entero else (1, 2, 2.5, 5, 10)):
        if m * mag >= crudo:
            return m * mag
    return 10 * mag


def _decimales(paso):
    for d in range(6):
        if abs(round(paso, d) - paso) < 1e-9:
            return d
    return 6


def _escala(valores, tipo, marcas=4):
    """Devuelve (mínimo, máximo, paso) con valores redondos."""
    if tipo[0] == "fija":
        _, lo, hi, paso = tipo
        if valores:   # no recortar datos ni referencias fuera del rango fijo
            hi = max(hi, math.ceil(max(valores) / paso) * paso)
            lo = min(lo, math.floor(min(valores) / paso) * paso)
        return lo, hi, paso
    entero = tipo[0] in ("auto", "desde_cero") and len(tipo) > 1 and tipo[1]
    if not valores:
        valores = [0.0, 1.0]
    vmin, vmax = min(valores), max(valores)
    if tipo[0] == "simetrica":
        m = max(abs(vmin), abs(vmax), 1e-9)
        paso = _paso_redondo(2 * m / marcas)
        hi = math.ceil(m / paso) * paso
        return -hi, hi, paso
    if tipo[0] == "ajustada":
        # margen del 10 % y un semi-rango mínimo para no amplificar diferencias ínfimas
        centro, semi = (vmin + vmax) / 2, max((vmax - vmin) / 2 * 1.1, tipo[1])
        vmin, vmax = centro - semi, centro + semi
        if min(valores) >= 0:
            vmin = max(vmin, 0.0)
    if tipo[0] == "desde_cero":
        vmin = min(vmin, 0.0)
    if vmax - vmin < 1e-9:
        vmin, vmax = vmin - 1, vmax + 1
    paso = _paso_redondo((vmax - vmin) / marcas, entero)
    lo = math.floor(vmin / paso) * paso
    hi = math.ceil(vmax / paso) * paso
    if hi - lo < 1e-12:
        hi = lo + paso
    return lo, hi, paso


def _marcas(k0, k1, objetivo=6):
    rango = max(k1 - k0, 1)
    paso_crudo = rango / objetivo
    for paso in (1, 2, 5, 10, 15, 30, 60, 120, 240, 360, 720, 1440, 2880, 7200, 14400):
        if paso >= paso_crudo:
            break
    inicio = math.ceil(k0 / paso) * paso
    return range(inicio, k1 + 1, paso)


def _tramos(ks, datos, ancho_px, escalon):
    """Divide en tramos continuos (None corta) y reduce a mín/máx por píxel
    para no perder impulsos cuando hay más puntos que píxeles."""
    tramos, actual = [], []
    for kk, v in zip(ks, datos):
        if v is None or (isinstance(v, float) and math.isinf(v)):
            if actual:
                tramos.append(actual)
            actual = []
            continue
        if escalon and actual:
            actual.append((kk, actual[-1][1]))
        actual.append((kk, v))
    if actual:
        tramos.append(actual)

    salida = []
    for tramo in tramos:
        if ancho_px > 0 and len(tramo) > 2 * ancho_px:
            k_ini, k_fin = tramo[0][0], tramo[-1][0]
            tam = max((k_fin - k_ini) / ancho_px, 1e-9)
            reducido, cubeta, idx_actual = [], [], None
            for kk, v in tramo:
                idx = int((kk - k_ini) / tam)
                if idx != idx_actual and cubeta:
                    reducido.extend(_min_max(cubeta))
                    cubeta = []
                idx_actual = idx
                cubeta.append((kk, v))
            if cubeta:
                reducido.extend(_min_max(cubeta))
            tramo = reducido
        salida.append(tramo)
    return salida


def _min_max(cubeta):
    lo = min(cubeta, key=lambda p: p[1])
    hi = max(cubeta, key=lambda p: p[1])
    return sorted({lo, hi}, key=lambda p: p[0])
