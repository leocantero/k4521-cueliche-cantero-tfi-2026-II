"""Tablero interactivo de la simulación (Tkinter, sin dependencias externas).

La matemática vive en autoescalado.modelo; acá sólo se leen parámetros, se llama a
Simulacion.paso() y se muestran las señales (los gráficos están en graficos.py).
"""
import tkinter as tk
from tkinter import messagebox, ttk

from ..modelo import FACTOR_FALLA, TRAFICOS, Parametros, Simulacion, s_maximo
from . import graficos
from .estilo import FUENTE, GRIS, ROJO
from .formato import corto, fmt


class InterfazSimulacion:
    def __init__(self, raiz):
        self.raiz = raiz
        self.raiz.title("Simulación de autoescalado — lazo PI discreto")
        ancho_pantalla = self.raiz.winfo_screenwidth()
        alto_pantalla = self.raiz.winfo_screenheight()
        ancho = min(1400, int(ancho_pantalla * 0.97))
        alto = min(880, int(alto_pantalla * 0.92))
        self.raiz.geometry(f"{ancho}x{alto}+0+0")
        self.raiz.minsize(min(700, ancho), min(450, alto))

        self.after_id = None
        self.reproduciendo = False
        self.deuda_pasos = 0.0
        self.eventos_mostrados = 0
        self.error_parametros = ""

        base = Parametros()
        # Campos editables: clave -> (variable Tk, conversión UI -> modelo)
        self.campos = {
            "Kp": (tk.DoubleVar(value=base.Kp), float),
            "Ki": (tk.DoubleVar(value=base.Ki), float),
            "SP": (tk.DoubleVar(value=base.SP), float),
            "S": (tk.DoubleVar(value=base.S * 1000), lambda v: float(v) / 1000),
            "t": (tk.DoubleVar(value=base.t), float),
            "p": (tk.DoubleVar(value=base.p), float),
            "N0": (tk.IntVar(value=base.N0), int),
            "Nmin": (tk.IntVar(value=base.Nmin), int),
            "enfriamiento_scale_in": (tk.IntVar(value=base.enfriamiento_scale_in), int),
            "R": (tk.IntVar(value=int(base.R)), int),
            "minutos_falla": (tk.IntVar(value=base.minutos_falla), int),
            "trafico": (tk.StringVar(value=base.trafico), str),
        }
        # SUPUESTO: valores sugeridos de las perturbaciones, relativos al tráfico base.
        self.escalon_pct = tk.DoubleVar(value=100)
        self.escalon_duracion = tk.IntVar(value=60)
        self.impulso_pct = tk.DoubleVar(value=200)
        self.velocidad = tk.DoubleVar(value=5)
        self.ventana = tk.IntVar(value=240)

        self.sim = Simulacion(self._leer_parametros(al_reiniciar=True)[0])
        self._crear_interfaz()
        self._desactivar_rueda_en_campos()
        self.grafico.bind("<Configure>", lambda _e: self._dibujar())
        self._actualizar_pantalla()

    # ------------------------------------------------------------------ UI
    def _crear_interfaz(self):
        contenedor = ttk.Frame(self.raiz, padding=8)
        contenedor.pack(fill=tk.BOTH, expand=True)
        contenedor.columnconfigure(1, weight=1)
        contenedor.rowconfigure(0, weight=1)

        controles = self._crear_panel_desplazable(contenedor)
        panel = ttk.Frame(contenedor)
        panel.grid(row=0, column=1, sticky="nsew")
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(2, weight=1)

        self._crear_controles(controles)

        # Encabezado
        self.encabezado = ttk.Label(panel, justify=tk.LEFT, padding=(2, 0, 0, 4))
        self.encabezado.grid(row=0, column=0, sticky="ew")
        panel.bind("<Configure>", self._ajustar_textos)

        self.grafico = tk.Canvas(panel, background="white", highlightthickness=1,
                                 highlightbackground="#cbd5e1")
        # Cartel de estado del sistema (normal / perturbado / falla)
        self.cartel = tk.Label(panel, anchor=tk.W, justify=tk.LEFT, padx=8, pady=3,
                               font=(FUENTE, 10, "bold"))
        self.cartel.grid(row=1, column=0, sticky="ew", pady=(0, 4))

        self.grafico.grid(row=2, column=0, sticky="nsew")

        self.estado = ttk.Label(panel, foreground="#b91c1c")
        self.estado.grid(row=3, column=0, sticky="ew")

        # Pie: registro de eventos
        registro = ttk.LabelFrame(panel, text="Registro de eventos", padding=4)
        registro.grid(row=4, column=0, sticky="ew", pady=(4, 0))
        registro.columnconfigure(0, weight=1)
        self.texto_eventos = tk.Text(registro, height=4, wrap=tk.WORD, state=tk.DISABLED,
                                     font=FUENTE)
        self.texto_eventos.grid(row=0, column=0, sticky="ew")
        barra = ttk.Scrollbar(registro, orient=tk.VERTICAL, command=self.texto_eventos.yview)
        barra.grid(row=0, column=1, sticky="ns")
        self.texto_eventos.configure(yscrollcommand=barra.set)

    def _crear_controles(self, padre):
        # Simulación
        marco = ttk.LabelFrame(padre, text="Simulación", padding=8)
        marco.pack(fill=tk.X)
        fila = ttk.Frame(marco)
        fila.pack(fill=tk.X)
        self.boton_play = ttk.Button(fila, text="▶ Reproducir", command=self._play)
        self.boton_play.pack(side=tk.LEFT, expand=True, fill=tk.X)
        self.boton_pausa = ttk.Button(fila, text="⏸ Pausar", command=self._pausar, state=tk.DISABLED)
        self.boton_pausa.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))
        fila = ttk.Frame(marco)
        fila.pack(fill=tk.X, pady=(4, 0))
        ttk.Button(fila, text="Avanzar un minuto", command=self._paso_manual).pack(
            side=tk.LEFT, expand=True, fill=tk.X)
        ttk.Button(fila, text="Reiniciar", command=self._reiniciar).pack(
            side=tk.LEFT, expand=True, fill=tk.X, padx=(4, 0))
        ttk.Label(marco, text="Velocidad [minutos simulados por segundo]").pack(anchor=tk.W, pady=(6, 0))
        tk.Scale(marco, variable=self.velocidad, from_=1, to=60, orient=tk.HORIZONTAL,
                 highlightthickness=0).pack(fill=tk.X)
        self._spin(marco, "Minutos visibles en los gráficos (0 = todos)", self.ventana, 0, 100000, 30)

        # Tráfico y perturbaciones
        marco = ttk.LabelFrame(padre, text="Tráfico", padding=8)
        marco.pack(fill=tk.X, pady=(8, 0))
        ttk.Label(marco, text="Tipo de tráfico").pack(anchor=tk.W)
        ttk.Combobox(marco, textvariable=self.campos["trafico"][0], values=list(TRAFICOS),
                     state="readonly").pack(fill=tk.X, pady=(1, 2))
        detalle = ", ".join(f"{n}: {fmt(v, 0)}" for n, v in TRAFICOS.items())
        ttk.Label(marco, text=f"Promedio en solicitudes/min ({detalle}). "
                              "Llegadas aleatorias con distribución de Poisson.",
                  wraplength=250, justify=tk.LEFT, foreground=GRIS).pack(anchor=tk.W, pady=(0, 6))
        self._spin(marco, "Fin de evento: aumento [% del tráfico]", self.escalon_pct, 0, 1000, 10)
        self._spin(marco, "Fin de evento: duración [min]", self.escalon_duracion, 1, 100000, 10)
        ttk.Button(marco, text="Disparar fin de evento", command=self._disparar_escalon).pack(
            fill=tk.X, pady=(2, 8))
        self._spin(marco, "Reenvío tras corte de red [% del tráfico]", self.impulso_pct, 0, 10000, 50)
        ttk.Button(marco, text="Disparar reenvío (1 minuto)", command=self._disparar_impulso).pack(
            fill=tk.X, pady=(2, 0))

        # Falla
        marco = ttk.LabelFrame(padre, text="Falla", padding=8)
        marco.pack(fill=tk.X, pady=(8, 0))
        ttk.Button(marco, text="⚠ Llevar el sistema a falla", command=self._disparar_falla).pack(fill=tk.X)
        ttk.Label(marco, text=f"Sube la demanda para siempre a {corto(FACTOR_FALLA)} veces lo que "
                              "procesan todas las instancias al 100 % de CPU. El sistema no se "
                              "recupera aunque se suba el máximo de instancias.",
                  wraplength=250, justify=tk.LEFT, foreground=GRIS).pack(anchor=tk.W, pady=(4, 6))
        self._spin(marco, "Minutos al máximo para declarar falla",
                   self.campos["minutos_falla"][0], 1, 1440, 1)

        # Controlador
        marco = ttk.LabelFrame(padre, text="Controlador PI", padding=8)
        marco.pack(fill=tk.X, pady=(8, 0))
        self._spin(marco, "Valor de referencia r [% de CPU]", self.campos["SP"][0], 0, 100, 1)
        self._spin(marco, "Ganancia proporcional Kp [instancias/%]", self.campos["Kp"][0], 0, 2, 0.005)
        self._spin(marco, "Ganancia integral Ki [instancias/(%·min)]", self.campos["Ki"][0], 0.001, 2, 0.005)

        # Servicio
        marco = ttk.LabelFrame(padre, text="Servicio", padding=8)
        marco.pack(fill=tk.X, pady=(8, 0))
        self._spin(marco, "Tiempo de servicio por solicitud S [ms]", self.campos["S"][0], 1, 1000, 5)
        self._spin(marco, "Tiempo límite de respuesta t [s]", self.campos["t"][0], 0.05, 10, 0.05)
        self._spin(marco, "Fracción objetivo atendida a tiempo p", self.campos["p"][0], 0.5, 0.9999, 0.001)

        # Instancias
        marco = ttk.LabelFrame(padre, text="Instancias", padding=8)
        marco.pack(fill=tk.X, pady=(8, 0))
        self._spin(marco, "Instancias al iniciar (rige al reiniciar)", self.campos["N0"][0], 1, 1000, 1)
        self._spin(marco, "Mínimo de instancias", self.campos["Nmin"][0], 1, 1000, 1)
        self._spin(marco, "Máximo de instancias R", self.campos["R"][0], 1, 10000, 1)
        ttk.Label(marco, text="Capacidad máxima del sistema (tamaño máximo del grupo o cuota "
                              "de la cuenta). Si la demanda la supera en forma sostenida, hay falla.",
                  wraplength=250, justify=tk.LEFT, foreground=GRIS).pack(anchor=tk.W, pady=(0, 4))
        self._spin(marco, "Enfriamiento de scale-in [min]",
                   self.campos["enfriamiento_scale_in"][0], 0, 240, 1)
        ttk.Label(marco, text="Tiempo que se mantienen las instancias después de encenderse "
                              "o de la última baja, antes de poder apagar otra.",
                  wraplength=250, justify=tk.LEFT, foreground=GRIS).pack(anchor=tk.W)

    def _ajustar_textos(self, evento):
        ancho = max(evento.width - 10, 300)
        self.encabezado.configure(wraplength=ancho)
        self.cartel.configure(wraplength=ancho)
        self.estado.configure(wraplength=ancho)

    def _desactivar_rueda_en_campos(self):
        """La rueda del mouse no cambia valores de campos ni desplegables (sólo teclado
        o flechitas). Sin estas asociaciones el evento sigue de largo y desplaza el
        panel lateral."""
        for clase in ("TSpinbox", "TCombobox"):
            for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                self.raiz.unbind_class(clase, evento)

    @staticmethod
    def _spin(padre, etiqueta, var, minimo, maximo, inc):
        ttk.Label(padre, text=etiqueta).pack(anchor=tk.W)
        ttk.Spinbox(padre, textvariable=var, from_=minimo, to=maximo, increment=inc,
                    width=14).pack(fill=tk.X, pady=(1, 4))

    def _crear_panel_desplazable(self, contenedor):
        marco = ttk.Frame(contenedor)
        marco.grid(row=0, column=0, sticky="ns", padx=(0, 8))
        marco.rowconfigure(0, weight=1)

        lienzo = tk.Canvas(marco, highlightthickness=0, borderwidth=0)
        barra = ttk.Scrollbar(marco, orient=tk.VERTICAL, command=lienzo.yview)
        lienzo.configure(yscrollcommand=barra.set)
        lienzo.grid(row=0, column=0, sticky="ns")
        barra.grid(row=0, column=1, sticky="ns")

        interior = ttk.Frame(lienzo, padding=(0, 0, 6, 0))
        lienzo.create_window((0, 0), window=interior, anchor=tk.NW)

        def ajustar(_evento):
            lienzo.configure(
                scrollregion=lienzo.bbox("all"),
                width=interior.winfo_reqwidth(),
            )

        interior.bind("<Configure>", ajustar)

        def desplazar(evento):
            if evento.num == 4:
                lienzo.yview_scroll(-1, "units")
            elif evento.num == 5:
                lienzo.yview_scroll(1, "units")
            elif evento.delta:
                lienzo.yview_scroll(-1 if evento.delta > 0 else 1, "units")

        def activar_rueda(_evento):
            lienzo.bind_all("<MouseWheel>", desplazar)
            lienzo.bind_all("<Button-4>", desplazar)
            lienzo.bind_all("<Button-5>", desplazar)

        def desactivar_rueda(_evento):
            lienzo.unbind_all("<MouseWheel>")
            lienzo.unbind_all("<Button-4>")
            lienzo.unbind_all("<Button-5>")

        marco.bind("<Enter>", activar_rueda)
        marco.bind("<Leave>", desactivar_rueda)
        return interior

    # ----------------------------------------------------------- parámetros
    def _leer_parametros(self, al_reiniciar=False):
        """Devuelve (Parametros, errores). Un campo ilegible conserva el valor vigente."""
        actual = Parametros() if al_reiniciar or not hasattr(self, "sim") else self.sim.par
        valores, errores = {}, []
        for clave, (var, convertir) in self.campos.items():
            if clave == "N0" and not al_reiniciar:
                continue
            try:
                valores[clave] = convertir(var.get())
            except (tk.TclError, ValueError):
                errores.append(f"hay un valor ilegible ({clave})")
        nuevos = Parametros(**{**vars(actual), **valores})
        return nuevos, errores

    def _aplicar_parametros(self):
        nuevos, errores = self._leer_parametros()
        errores += nuevos.validar()
        if errores:
            self.error_parametros = "No se aplicaron los cambios: " + "; ".join(errores)
            self.estado.configure(text=self.error_parametros)
            return
        self.error_parametros = ""
        cambios = {k: v for k, v in vars(nuevos).items() if getattr(self.sim.par, k) != v}
        if cambios:
            self.sim.actualizar(**cambios)

    # ------------------------------------------------------------ acciones
    def _paso_manual(self):
        self._aplicar_parametros()
        self.sim.paso()
        self._actualizar_pantalla()

    def _play(self):
        if self.reproduciendo:
            return
        self.reproduciendo = True
        self.deuda_pasos = 0.0
        self.boton_play.configure(state=tk.DISABLED)
        self.boton_pausa.configure(state=tk.NORMAL)
        self._tick()

    def _tick(self):
        self.after_id = None
        if not self.reproduciendo:
            return
        intervalo_ms = 40
        try:
            velocidad = max(0.1, float(self.velocidad.get()))
        except (tk.TclError, ValueError):
            velocidad = 5.0
        self.deuda_pasos += velocidad * intervalo_ms / 1000.0
        pasos = int(self.deuda_pasos)
        self.deuda_pasos -= pasos
        if pasos:
            self._aplicar_parametros()
            try:
                for _ in range(pasos):
                    self.sim.paso()
            except Exception as error:   # noqa: BLE001 - se informa y se pausa
                self._pausar()
                messagebox.showerror("Error de simulación", str(error), parent=self.raiz)
                return
            self._actualizar_pantalla()
        self.after_id = self.raiz.after(intervalo_ms, self._tick)

    def _pausar(self):
        if self.after_id is not None:
            self.raiz.after_cancel(self.after_id)
            self.after_id = None
        self.reproduciendo = False
        self.boton_play.configure(state=tk.NORMAL)
        self.boton_pausa.configure(state=tk.DISABLED)

    def _reiniciar(self):
        self._pausar()
        par, errores = self._leer_parametros(al_reiniciar=True)
        errores += par.validar()
        if errores:
            messagebox.showerror("Parámetros inválidos", "\n".join(errores), parent=self.raiz)
            return
        self.sim = Simulacion(par)
        self.error_parametros = ""
        self.eventos_mostrados = 0
        self.texto_eventos.configure(state=tk.NORMAL)
        self.texto_eventos.delete("1.0", tk.END)
        self.texto_eventos.configure(state=tk.DISABLED)
        self._actualizar_pantalla()

    def _trafico_base(self):
        self._aplicar_parametros()
        return self.sim.par.carga_base()

    def _disparar_escalon(self):
        try:
            amplitud = self._trafico_base() * float(self.escalon_pct.get()) / 100
            self.sim.disparar_escalon(amplitud, int(self.escalon_duracion.get()))
        except (tk.TclError, ValueError) as error:
            messagebox.showerror("Fin de evento", str(error), parent=self.raiz)
        self._actualizar_pantalla()

    def _disparar_falla(self):
        self._aplicar_parametros()
        self.sim.disparar_falla()
        self._actualizar_pantalla()

    def _disparar_impulso(self):
        try:
            cantidad = self._trafico_base() * float(self.impulso_pct.get()) / 100
            self.sim.disparar_impulso(cantidad)
        except (tk.TclError, ValueError) as error:
            messagebox.showerror("Reenvío", str(error), parent=self.raiz)
        self._actualizar_pantalla()

    # ---------------------------------------------------------- pantalla
    def _actualizar_pantalla(self):
        sim = self.sim
        h = sim.historial
        par = sim.par
        sep = "   ·   "
        if h["k"]:
            linea1 = sep.join([
                f"Minuto {h['k'][-1]}",
                f"Instancias en servicio: {h['N'][-1]}",
                f"Encendiéndose: {sim.pendientes}",
                f"CPU real: {fmt(h['y'][-1], 1)} %",
                f"CPU medida: {fmt(h['b'][-1], 1)} %",
                f"Instancias que pide el controlador: {fmt(h['u'][-1], 2)}",
            ])
        else:
            linea1 = "Minuto 0 — todavía no se simuló ningún minuto (Reproducir o Avanzar un minuto)."
        cumple = "cumple" if sim.pcs_global >= par.p else "no cumple"
        linea2 = sep.join([
            f"Solicitudes recibidas: {fmt(sim.sum_TPP, 0)}",
            f"Atendidas a tiempo: {fmt(sim.sum_TPS, 0)}",
            f"Rechazadas: {fmt(sim.sum_TPR, 0)}",
            f"Consumo acumulado: {fmt(sim.instancias_hora, 1)} instancias-hora",
        ])
        objetivo = f"{100 * par.p:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        linea3 = sep.join([
            f"Atendidas a tiempo sobre el total: {fmt(100 * sim.pcs_global, 2)} % "
            f"({cumple} el objetivo de {objetivo} %)",
        ])
        if sim.objetivo_alcanzable:
            linea3 += sep + f"Uso de CPU máximo para cumplir el objetivo: {fmt(100 * sim.rho_max, 1)} %"
            aviso = ""
        else:
            linea3 += sep + "Uso de CPU máximo para cumplir el objetivo: no existe"
            aviso = (f"⚠ Con un tiempo de servicio de {fmt(1000 * par.S, 0)} ms no es posible "
                     f"atender el {objetivo} % de las solicitudes en menos de {corto(par.t)} s, "
                     f"ni siquiera con la CPU sin carga. Para cumplir el objetivo, el tiempo de "
                     f"servicio tiene que ser menor que {fmt(1000 * s_maximo(par.t, par.p), 0)} ms.")
        if h["k"] and h["saturado"][-1]:
            linea3 += sep + "⚠ CPU saturada"
        self.encabezado.configure(text="\n".join((linea1, linea2, linea3)))
        self.estado.configure(text=self.error_parametros or aviso)
        self._actualizar_cartel()
        self._dibujar()
        self._actualizar_eventos()

    def _actualizar_cartel(self):
        sim, par, h = self.sim, self.sim.par, self.sim.historial
        capacidad = (f"Capacidad máxima: {fmt(sim.capacidad_maxima, 0)} solicitudes/min "
                     f"({fmt(par.R, 0)} instancias al {corto(par.SP)} % de CPU)")
        estado = h["estado"][-1] if h["k"] else 0
        if estado == 2:
            demanda = h["Cm"][-1]
            texto = (f"⚠ FALLA desde el minuto {sim.k_falla}: llegan {fmt(demanda, 0)} solicitudes/min "
                     f"y {fmt(par.R, 0)} instancias al 100 % de CPU procesan "
                     f"{fmt(sim.capacidad_procesamiento, 0)}. No puede recuperarse.")
            fondo, frente = ROJO, "white"
        elif estado == 1 and sim.minutos_al_maximo > 0:
            texto = (f"Perturbado: al máximo de instancias hace {sim.minutos_al_maximo} min "
                     f"(falla a los {par.minutos_falla} min).   ·   {capacidad}")
            fondo, frente = "#f59e0b", "#1f2937"
        elif estado == 1:
            texto = f"Perturbado, recuperándose: la CPU está sobre la referencia.   ·   {capacidad}"
            fondo, frente = "#fde68a", "#1f2937"
        else:
            texto = f"Estado del sistema: normal.   ·   {capacidad}"
            fondo, frente = "#dcfce7", "#14532d"
        self.cartel.configure(text=texto, background=fondo, foreground=frente)

    def _dibujar(self):
        try:
            ventana = int(self.ventana.get())
        except (tk.TclError, ValueError):
            ventana = 0
        graficos.dibujar(self.grafico, self.sim, ventana)

    def _actualizar_eventos(self):
        eventos = self.sim.eventos
        if len(eventos) == self.eventos_mostrados:
            return
        nuevos = eventos[self.eventos_mostrados:]
        self.texto_eventos.configure(state=tk.NORMAL)
        if self.eventos_mostrados:
            self.texto_eventos.insert(tk.END, "\n")
        self.texto_eventos.insert(tk.END, "\n".join(nuevos))
        self.texto_eventos.see(tk.END)
        self.texto_eventos.configure(state=tk.DISABLED)
        self.eventos_mostrados = len(eventos)


def iniciar_interfaz():
    raiz = tk.Tk()
    InterfazSimulacion(raiz)
    raiz.mainloop()
