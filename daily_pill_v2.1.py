import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
from datetime import datetime, timedelta

ARCHIVO_DATOS = "daily_pill_data.json"

UNIDADES = [
    "mg", "g", "mcg (µg)", "ml", "L", "tableta(s)", "cápsula(s)", "gragea(s)",
    "gota(s)", "cucharadita(s) (5 ml)", "cucharada(s) (15 ml)",
    "UI (unidades internacionales)", "U (unidades)", "mEq", "inhalación(es)",
    "atomización(es) / spray", "nebulización(es)", "ampolla(s)", "vial(es)",
    "jeringa(s) prellenada(s)", "parche(s)", "sobre(s)", "supositorio(s)",
    "óvulo(s)", "aplicación(es)"
]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
GRIS = "#94A3B8"


def texto_dias(indices):
    """[0, 1, 3] -> 'Todos los lunes, martes y jueves'."""
    if not indices:
        return "Ningún día seleccionado"
    if len(indices) == 7:
        return "Todos los días"
    plural = {5: "sábados", 6: "domingos"}
    nombres = [plural.get(i, DIAS[i]) for i in sorted(indices)]
    if len(nombres) == 1:
        return f"Todos los {nombres[0]}"
    return f"Todos los {', '.join(nombres[:-1])} y {nombres[-1]}"


def ocurrencias(med, desde, hasta):
    """Tomas programadas en el intervalo (desde, hasta]."""
    dias = med.get("dias_semana", list(range(7)))  # datos antiguos: diario
    inicio = datetime.fromisoformat(med["inicio"]) if med.get("inicio") else None
    cada = med.get("cada_horas", 0)
    if cada:
        # Cadena continua desde la primera toma: respeta el intervalo real
        paso = timedelta(hours=cada)
        t = inicio + max(0, (desde - inicio) // paso) * paso
    else:
        hora = datetime.strptime(med["hora"], "%H:%M").time()
        paso = timedelta(days=1)
        t = datetime.combine(desde.date(), hora)
    resultado = []
    while t <= hasta:
        if t > desde and t.weekday() in dias and (not inicio or t >= inicio):
            resultado.append(t)
        t += paso
    return resultado


PIXELES = {  # mini fuente de 3x5
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111",
    "3": "111001111001111", "4": "101101111001001", "5": "111100111001111",
    "6": "111100111101111", "7": "111001001001001", "8": "111101111101111",
    "9": "111101111001111", "+": "000010111010000", "-": "000000111000000",
    "↓": "0010000100101010111000100", " ": "000000000000000"
}


def icono_movimiento(texto, color):
    img = tk.PhotoImage(width=sum(len(PIXELES[c]) // 5 * 2 + 2 for c in texto), height=10)
    x0 = 0
    for letra in texto:
        ancho = len(PIXELES[letra]) // 5
        for i, bit in enumerate(PIXELES[letra]):
            if bit == "1":
                x, y = x0 + (i % ancho) * 2, (i // ancho) * 2
                img.put(color, to=(x, y, x + 2, y + 2))
        x0 += ancho * 2 + 2
    return img


class Campo(tk.Entry):
    """Entry con texto de ejemplo en gris y filtro opcional de teclado."""

    def __init__(self, master, ejemplo, filtro=None, **kw):
        kw.setdefault("font", ("Segoe UI", 11))
        super().__init__(master, bd=2, relief="groove", **kw)
        self.ejemplo, self.filtro = ejemplo, filtro
        self.vacio = False
        self._interno = False
        self.config(validate="key", validatecommand=(self.register(self._validar), "%P"))
        self.bind("<FocusIn>", self._entrar)
        self.bind("<FocusOut>", self._salir)
        self.limpiar()

    def _validar(self, propuesto):
        return self._interno or not self.filtro or self.filtro(propuesto)

    def _escribir(self, texto, color):
        self._interno = True
        self.delete(0, tk.END)
        self.insert(0, texto)
        self._interno = False
        self.config(fg=color)

    def limpiar(self):
        self.vacio = True
        self._escribir(self.ejemplo, GRIS)

    def _entrar(self, _=None):
        if self.vacio:
            self.vacio = False
            self._escribir("", "black")

    def _salir(self, _=None):
        if not self.get():
            self.limpiar()

    def valor(self):
        return "" if self.vacio else self.get().strip()

    def poner(self, texto):
        self.vacio = False
        self._escribir(texto, "black")


def es_entero(maximo, digitos):
    return lambda t: t == "" or (t.isascii() and t.isdigit() and len(t) <= digitos and int(t) <= maximo)


def es_decimal(t):
    p = t.replace(",", ".", 1)
    return t == "" or (len(t) <= 8 and p.replace(".", "", 1).isascii() and p.replace(".", "", 1).isdigit())


class DailyPillApp:
    def __init__(self, root):
        self.root = root
        self.root.title("💊 Daily Pill - Gestión de Tratamientos")
        self.root.geometry("980x700")
        self.root.configure(bg="#F0F4F8")
        self.root.minsize(980, 700)

        # Paleta de colores de alto contraste
        self.COLOR_PRIMARIO = "#1E3A8A"    # Azul oscuro
        self.COLOR_ACENTO = "#059669"      # Verde (confirmar)
        self.COLOR_ALERTA = "#DC2626"      # Rojo (stock bajo / alarma)
        self.COLOR_FONDO = "#F0F4F8"
        self.COLOR_TARJETA = "#FFFFFF"

        # Cargar datos desde JSON (Modo Offline)
        self.datos = self.cargar_datos()
        # Reloj de la app (el DevTool puede adelantarlo o acelerarlo)
        self.base_real = self.base_sim = datetime.now()
        self.velocidad = 1
        self.simulado = False
        self.ultima_revision = self.base_sim.replace(second=0, microsecond=0) - timedelta(seconds=1)
        self.ventana_dev = None
        self.formato = tk.StringVar(value=self.datos.get("formato_hora", "24h"))

        self.configurar_estilos()
        self.crear_interfaz()
        self.actualizar_lista_medicamentos()
        self.actualizar_historial()
        self.actualizar_contactos()

        # Iniciar verificación periódica de reloj y alarmas
        self.cambiar_formato()
        self.verificar_alarmas()

    # ================= MANEJO DE DATOS (JSON) =================
    def cargar_datos(self):
        if os.path.exists(ARCHIVO_DATOS):
            try:
                with open(ARCHIVO_DATOS, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {
            "medicamentos": [],
            "historial": [],
            "contactos": []
        }

    def guardar_datos(self):
        with open(ARCHIVO_DATOS, "w", encoding="utf-8") as f:
            json.dump(self.datos, f, indent=4, ensure_ascii=False)

    # ================= ESTILOS E INTERFAZ =================
    def configurar_estilos(self):
        style = ttk.Style()
        style.theme_use("clam")
        style.map("TCombobox", fieldbackground=[("readonly", "white")])
        style.configure("Gris.TCombobox", foreground=GRIS)
        style.map("Gris.TCombobox", fieldbackground=[("readonly", "white")], foreground=[("readonly", GRIS)])
        style.configure("TNotebook", background=self.COLOR_FONDO, borderwidth=0)
        style.configure("TNotebook.Tab", font=("Segoe UI", 11, "bold"), padding=[15, 8])
        style.map("TNotebook.Tab",
                  background=[("selected", self.COLOR_PRIMARIO)],
                  foreground=[("selected", "white")])
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#E2E8F0")
        style.configure("Treeview", font=("Segoe UI", 10), rowheight=28)

    def crear_interfaz(self):
        # Encabezado principal
        header = tk.Frame(self.root, bg=self.COLOR_PRIMARIO, height=70)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(
            header, text="💊 DAILY PILL", font=("Segoe UI", 20, "bold"),
            fg="white", bg=self.COLOR_PRIMARIO
        ).pack(side="left", padx=20)

        self.lbl_proxima = tk.Label(
            header, text="Próxima toma: --:--", font=("Segoe UI", 11, "bold"),
            fg="#FEF08A", bg=self.COLOR_PRIMARIO
        )
        self.lbl_proxima.pack(side="right", padx=20)

        tk.Button(header, text="🛠 DevTools", bd=0, padx=10, cursor="hand2",
                  command=self.abrir_devtools).pack(side="right")
        self.lbl_reloj = tk.Label(header, font=("Segoe UI", 11), fg="white", bg=self.COLOR_PRIMARIO)
        self.lbl_reloj.pack(side="left", padx=10)

        # Sistema de Pestañas
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=15, pady=15)

        self.tab_inicio = tk.Frame(self.notebook, bg=self.COLOR_TARJETA)
        self.tab_registrar = tk.Frame(self.notebook, bg=self.COLOR_TARJETA)
        self.tab_historial = tk.Frame(self.notebook, bg=self.COLOR_TARJETA)
        self.tab_familia = tk.Frame(self.notebook, bg=self.COLOR_TARJETA)

        self.notebook.add(self.tab_inicio, text="  Mis Tomas  ")
        self.notebook.add(self.tab_registrar, text="  + Nuevo Medicamento  ")
        self.notebook.add(self.tab_historial, text="  Historial  ")
        self.notebook.add(self.tab_familia, text="  Familiares / Cuidadores  ")

        self.construir_tab_inicio()
        self.construir_tab_registrar()
        self.construir_tab_historial()
        self.construir_tab_familia()

    # ---------- PESTAÑA 1: MIS TOMAS ----------
    def construir_tab_inicio(self):
        tk.Label(
            self.tab_inicio, text="Tratamientos Activos",
            font=("Segoe UI", 14, "bold"), bg=self.COLOR_TARJETA, fg=self.COLOR_PRIMARIO
        ).pack(anchor="w", padx=20, pady=(15, 5))

        columnas = ("nombre", "dosis", "hora", "dias", "inventario", "agregar")
        self.tree_meds = ttk.Treeview(self.tab_inicio, columns=columnas, show="headings", height=10)
        self.tree_meds.heading("nombre", text="Medicamento")
        self.tree_meds.heading("dosis", text="Dosis")
        self.tree_meds.heading("hora", text="Primera hora")
        self.tree_meds.heading("dias", text="Frecuencia")
        self.tree_meds.heading("inventario", text="Restantes")

        self.tree_meds.heading("agregar", text="Sumar")
        self.tree_meds.column("agregar", width=60, anchor="center", stretch=False)
        self.tree_meds.bind("<ButtonRelease-1>", self.clic_tabla)
        self.tree_meds.column("nombre", width=180)
        self.tree_meds.column("dosis", width=140)
        self.tree_meds.column("hora", width=95, anchor="center")
        self.tree_meds.column("dias", width=250)
        self.tree_meds.column("inventario", width=100, anchor="center")

        self.tree_meds.tag_configure("stock_bajo", background="#FEE2E2", foreground="#991B1B")
        self.tree_meds.pack(fill="x", padx=20, pady=10)

        # Botones de acción
        frame_btn = tk.Frame(self.tab_inicio, bg=self.COLOR_TARJETA)
        frame_btn.pack(fill="x", padx=20, pady=15)

        btn_confirmar = tk.Button(
            frame_btn, text="✅ CONFIRMAR TOMA", font=("Segoe UI", 12, "bold"),
            bg=self.COLOR_ACENTO, fg="white", activebackground="#047857",
            padx=20, pady=10, bd=0, cursor="hand2", command=self.confirmar_toma
        )
        btn_confirmar.pack(side="left", padx=(0, 10))

        btn_eliminar = tk.Button(
            frame_btn, text="🗑 Eliminar", font=("Segoe UI", 11, "bold"),
            bg=self.COLOR_ALERTA, fg="white", activebackground="#B91C1C",
            padx=15, pady=10, bd=0, cursor="hand2", command=self.eliminar_medicamento
        )
        btn_eliminar.pack(side="right")

    # ---------- PESTAÑA 2: REGISTRAR MEDICAMENTO ----------
    def boton_opcion(self, master, texto, **kw):
        """Botón que queda presionado (Radiobutton o Checkbutton sin indicador)."""
        clase = tk.Radiobutton if "value" in kw else tk.Checkbutton
        return clase(master, text=texto, indicatoron=False, font=("Segoe UI", 10, "bold"),
                     bg="#E2E8F0", selectcolor="#93C5FD", padx=10, pady=4,
                     cursor="hand2", **kw)

    def etiqueta(self, master, texto):
        tk.Label(master, text=texto, font=("Segoe UI", 11, "bold"),
                 bg=self.COLOR_TARJETA).pack(anchor="w", pady=(14, 4))

    def fila(self, master):
        f = tk.Frame(master, bg=self.COLOR_TARJETA)
        f.pack(anchor="w", pady=2)
        return f

    def construir_tab_registrar(self):
        tab = self.tab_registrar
        tk.Label(tab, text="Registrar Nuevo Medicamento", font=("Segoe UI", 14, "bold"),
                 bg=self.COLOR_TARJETA, fg=self.COLOR_PRIMARIO).grid(
                     row=0, column=0, columnspan=2, sticky="w", padx=30, pady=(15, 0))
        izq = tk.Frame(tab, bg=self.COLOR_TARJETA)
        der = tk.Frame(tab, bg=self.COLOR_TARJETA)
        izq.grid(row=1, column=0, sticky="nw", padx=30)
        der.grid(row=1, column=1, sticky="nw", padx=10)

        self.etiqueta(izq, "Nombre")
        self.entry_nombre = Campo(izq, "Ej. Losartán", width=34)
        self.entry_nombre.pack(anchor="w")

        self.etiqueta(izq, "Dosis")
        f = self.fila(izq)
        self.entry_dosis = Campo(f, "Ej. 50", es_decimal, width=9)
        self.entry_dosis.pack(side="left", padx=(0, 8))
        self.combo_unidad = ttk.Combobox(f, values=UNIDADES, state="readonly",
                                         width=25, font=("Segoe UI", 10))
        self.combo_unidad.set("Selecciona unidad")
        self.combo_unidad.pack(side="left")
        self.combo_unidad.config(style="Gris.TCombobox")
        self.combo_unidad.bind("<<ComboboxSelected>>",
                               lambda _: self.combo_unidad.config(style="TCombobox"))

        self.etiqueta(izq, "Cantidad disponible")
        self.entry_stock = Campo(izq, "Ej. 30", es_entero(99999, 5), width=12)
        self.entry_stock.pack(anchor="w")

        self.etiqueta(der, "Formato de hora")
        f = self.fila(der)
        for texto, valor in (("24 horas", "24h"), ("12 horas (AM/PM)", "12h")):
            self.boton_opcion(f, texto, variable=self.formato, value=valor,
                              command=self.cambiar_formato).pack(side="left")

        self.etiqueta(der, "Hora de la primera toma")
        f = self.fila(der)
        self.formato_campo = self.formato.get()
        self.entry_hh = Campo(f, "08", self.filtro_hora, width=4, justify="center")
        self.entry_hh.pack(side="left")
        tk.Label(f, text=":", font=("Segoe UI", 13, "bold"), bg=self.COLOR_TARJETA).pack(side="left")
        self.entry_mm = Campo(f, "30", es_entero(59, 2), width=4, justify="center")
        self.entry_mm.pack(side="left")
        self.ampm = tk.StringVar(value="")
        self.frame_ampm = tk.Frame(f, bg=self.COLOR_TARJETA)
        for v in ("AM", "PM"):
            self.boton_opcion(self.frame_ampm, v, variable=self.ampm, value=v).pack(side="left")

        self.etiqueta(der, "Frecuencia")
        f = self.fila(der)
        self.modo_frec = tk.StringVar(value="diaria")
        for texto, valor in (("Una vez al día", "diaria"), ("Cada ciertas horas", "horas")):
            self.boton_opcion(f, texto, variable=self.modo_frec, value=valor,
                              command=self.cambiar_modo).pack(side="left")
        self.frame_horas = tk.Frame(der, bg=self.COLOR_TARJETA)
        tk.Label(self.frame_horas, text="Cada", bg=self.COLOR_TARJETA).pack(side="left")
        self.entry_cada = Campo(self.frame_horas, "8", es_entero(72, 2), width=4, justify="center")
        self.entry_cada.pack(side="left", padx=6)
        tk.Label(self.frame_horas, text="horas (1 a 72)", bg=self.COLOR_TARJETA).pack(side="left")

        self.fila_dias = self.fila(der)
        self.vars_dias = [tk.BooleanVar() for _ in DIAS]
        for nombre, var in zip(("Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"), self.vars_dias):
            self.boton_opcion(self.fila_dias, nombre, variable=var,
                              command=self.actualizar_resumen).pack(side="left", padx=1)
        self.lbl_dias = tk.Label(der, font=("Segoe UI", 10), bg=self.COLOR_TARJETA,
                                 fg=self.COLOR_PRIMARIO, wraplength=400, justify="left")
        self.lbl_dias.pack(anchor="w", pady=4)
        self.actualizar_resumen()

        tk.Button(
            tab, text="💾 GUARDAR MEDICAMENTO", font=("Segoe UI", 12, "bold"),
            bg=self.COLOR_PRIMARIO, fg="white", padx=25, pady=10, bd=0,
            cursor="hand2", command=self.guardar_medicamento
        ).grid(row=2, column=0, sticky="w", padx=30, pady=20)

    def filtro_hora(self, t):
        maximo = 12 if self.formato_campo == "12h" else 23
        return es_entero(maximo, 2)(t) and not (maximo == 12 and t == "00")

    def cambiar_modo(self):
        if self.modo_frec.get() == "horas":
            self.frame_horas.pack(anchor="w", pady=4, before=self.fila_dias)
        else:
            self.frame_horas.pack_forget()

    def actualizar_resumen(self):
        self.lbl_dias.config(text=texto_dias([i for i, v in enumerate(self.vars_dias) if v.get()]))

    def cambiar_formato(self):
        nuevo = self.formato.get()
        hh = self.entry_hh.valor()
        anterior, self.formato_campo = self.formato_campo, nuevo
        # Convertir lo que ya estaba escrito
        if hh and anterior != nuevo:
            h = int(hh)
            if nuevo == "12h":
                self.ampm.set("PM" if h >= 12 else "AM")
                self.entry_hh.poner(f"{h % 12 or 12:02d}")
            elif self.ampm.get():
                self.entry_hh.poner(f"{h % 12 + (12 if self.ampm.get() == 'PM' else 0):02d}")
            elif h > 12 or h == 0:
                self.entry_hh.limpiar()
        if nuevo == "12h":
            self.frame_ampm.pack(side="left", padx=10)
        else:
            self.frame_ampm.pack_forget()
        self.datos["formato_hora"] = nuevo
        self.guardar_datos()
        self.actualizar_lista_medicamentos()
        self.actualizar_historial()

    def hora_texto(self, t, segundos=False):
        s = ":%S" if segundos else ""
        if self.formato.get() == "24h":
            return t.strftime("%H:%M" + s)
        return t.strftime("%I:%M" + s) + (" AM" if t.hour < 12 else " PM")

    # ---------- PESTAÑA 3: HISTORIAL ----------
    def construir_tab_historial(self):
        tk.Label(
            self.tab_historial, text="Historial de Tomas e Inventario",
            font=("Segoe UI", 14, "bold"), bg=self.COLOR_TARJETA, fg=self.COLOR_PRIMARIO
        ).pack(anchor="w", padx=20, pady=(15, 5))

        cols = ("fecha", "hora", "medicamento", "dosis")
        self.tree_hist = ttk.Treeview(self.tab_historial, columns=cols, show="tree headings", height=12)
        self.tree_hist.heading("#0", text="Inventario")
        self.tree_hist.column("#0", width=110, stretch=False)
        self.iconos = {}
        self.tree_hist.heading("fecha", text="Fecha")
        self.tree_hist.heading("hora", text="Hora")
        self.tree_hist.heading("medicamento", text="Medicamento")
        self.tree_hist.heading("dosis", text="Dosis / Movimiento")

        self.tree_hist.column("fecha", width=130, anchor="center")
        self.tree_hist.column("hora", width=130, anchor="center")
        self.tree_hist.column("medicamento", width=220)
        self.tree_hist.column("dosis", width=180)
        self.tree_hist.pack(fill="x", padx=20, pady=10)

    # ---------- PESTAÑA 4: FAMILIARES / CUIDADORES ----------
    def construir_tab_familia(self):
        tk.Label(
            self.tab_familia, text="Notificaciones en Espejo (Cuidadores / Familiares)",
            font=("Segoe UI", 14, "bold"), bg=self.COLOR_TARJETA, fg=self.COLOR_PRIMARIO
        ).pack(anchor="w", padx=20, pady=(15, 5))

        frame_add = tk.Frame(self.tab_familia, bg=self.COLOR_TARJETA)
        frame_add.pack(fill="x", padx=20, pady=10)

        for titulo, attr, ejemplo in (("Nombre", "entry_fam_nombre", "Ej. María Pérez"),
                                      ("Teléfono / Correo", "entry_fam_contacto", "Ej. maria@correo.com")):
            col = tk.Frame(frame_add, bg=self.COLOR_TARJETA)
            col.pack(side="left", padx=(0, 12))
            tk.Label(col, text=titulo, font=("Segoe UI", 10, "bold"), bg=self.COLOR_TARJETA).pack(anchor="w")
            campo = Campo(col, ejemplo, width=26)
            campo.pack()
            setattr(self, attr, campo)

        tk.Button(
            frame_add, text="+ Agregar", font=("Segoe UI", 10, "bold"),
            bg=self.COLOR_PRIMARIO, fg="white", bd=0, padx=12, pady=4,
            cursor="hand2", command=self.agregar_contacto
        ).pack(side="left", padx=8)

        self.list_contactos = tk.Listbox(self.tab_familia, font=("Segoe UI", 11), height=9)
        self.list_contactos.pack(fill="x", padx=20, pady=10)

        tk.Button(
            self.tab_familia, text="🗑 Quitar Contacto Seleccionado", font=("Segoe UI", 10, "bold"),
            bg=self.COLOR_ALERTA, fg="white", bd=0, padx=12, pady=6,
            cursor="hand2", command=self.eliminar_contacto
        ).pack(anchor="w", padx=20)

    # ================= LÓGICA PRINCIPAL =================
    def guardar_medicamento(self):
        nombre = self.entry_nombre.valor()
        dosis = self.entry_dosis.valor().replace(",", ".")
        unidad = self.combo_unidad.get()
        hh, mm = self.entry_hh.valor(), self.entry_mm.valor()
        stock = self.entry_stock.valor()
        dias = [i for i, v in enumerate(self.vars_dias) if v.get()]
        por_horas = self.modo_frec.get() == "horas"
        cada = self.entry_cada.valor() if por_horas else "0"
        doce = self.formato.get() == "12h"

        faltan = [n for n, falta in (
            ("Nombre", not nombre),
            ("Cantidad de la dosis", not dosis),
            ("Unidad de la dosis", unidad not in UNIDADES),
            ("Hora", not hh), ("Minutos", not mm),
            ("AM o PM", doce and not self.ampm.get()),
            ("Cada cuántas horas", not cada),
            ("Al menos un día", not dias),
            ("Cantidad disponible", not stock)) if falta]
        if faltan:
            messagebox.showwarning("Campos incompletos", "Falta completar:\n• " + "\n• ".join(faltan))
            return
        if float(dosis) <= 0 or (por_horas and int(cada) < 1):
            messagebox.showerror("Valor inválido", "La dosis y el intervalo deben ser mayores que 0.")
            return
        h = int(hh)
        if doce:
            h = h % 12 + (12 if self.ampm.get() == "PM" else 0)

        inicio = self.ahora().replace(hour=h, minute=int(mm), second=0, microsecond=0)
        self.datos["medicamentos"].append({
            "nombre": nombre,
            "dosis": f"{dosis} {unidad}",
            "hora": inicio.strftime("%H:%M"),
            "dias": texto_dias(dias),
            "dias_semana": dias,
            "cada_horas": int(cada),
            "inicio": inicio.isoformat(),
            "inventario": int(stock)
        })
        self.registrar_entrada(nombre, int(stock), "Inventario inicial")
        self.guardar_datos()
        self.actualizar_lista_medicamentos()

        # Limpiar formulario
        self.root.focus_set()
        for campo in (self.entry_nombre, self.entry_dosis, self.entry_hh,
                      self.entry_mm, self.entry_cada, self.entry_stock):
            campo.limpiar()
        self.combo_unidad.set("Selecciona unidad")
        self.combo_unidad.config(style="Gris.TCombobox")
        self.ampm.set("")
        self.modo_frec.set("diaria")
        self.cambiar_modo()
        for v in self.vars_dias:
            v.set(False)
        self.actualizar_resumen()

        messagebox.showinfo("Éxito", f"'{nombre}' guardado. Primera hora: {self.hora_texto(inicio)}.")
        self.notebook.select(self.tab_inicio)

    def actualizar_lista_medicamentos(self):
        for item in self.tree_meds.get_children():
            self.tree_meds.delete(item)

        meds = sorted(self.datos["medicamentos"], key=lambda m: m["hora"])
        self.datos["medicamentos"] = meds

        for idx, m in enumerate(meds):
            tags = ("stock_bajo",) if m["inventario"] <= 3 else ()
            stock_txt = f"{m['inventario']} ⚠️" if m["inventario"] <= 3 else str(m["inventario"])
            frecuencia = m["dias"]
            if m.get("cada_horas"):
                frecuencia = f"Cada {m['cada_horas']} h · {frecuencia}"
            self.tree_meds.insert("", tk.END, iid=str(idx), values=(
                m["nombre"], m["dosis"], self.hora_texto(datetime.strptime(m["hora"], "%H:%M")),
                frecuencia, stock_txt, "➕"
            ), tags=tags)

        self.actualizar_proxima()

    def proxima_toma(self):
        ahora = self.ahora()
        siguientes = []
        for m in self.datos["medicamentos"]:
            lista = ocurrencias(m, ahora, ahora + timedelta(days=30))
            if lista:
                siguientes.append((lista[0], m["nombre"]))
        return min(siguientes) if siguientes else None

    def actualizar_proxima(self):
        p = self.proxima_toma()
        if not p:
            self.lbl_proxima.config(text="Sin medicamentos programados")
        else:
            t, nombre = p
            self.lbl_proxima.config(
                text=f"⏰ Próxima: {nombre} ({DIAS[t.weekday()][:3]} {self.hora_texto(t)})")

    def confirmar_toma(self):
        seleccion = self.tree_meds.selection()
        if not seleccion:
            messagebox.showwarning("Sin selección", "Selecciona un medicamento de la tabla para confirmar la toma.")
            return

        idx = int(seleccion[0])
        med = self.datos["medicamentos"][idx]

        if med["inventario"] <= 0:
            messagebox.showerror("Sin stock", f"No quedan pastillas de '{med['nombre']}'. ¡Debes reponer!")
            return

        med["inventario"] -= 1
        ahora = self.ahora()
        self.datos["historial"].insert(0, {
            "simulada": self.simulado,
            "fecha": ahora.strftime("%d/%m/%Y"),
            "hora": ahora.strftime("%H:%M:%S"),
            "medicamento": med["nombre"],
            "dosis": med["dosis"]
        })

        self.guardar_datos()
        self.actualizar_lista_medicamentos()
        self.actualizar_historial()

        mensaje = f"✅ Toma de '{med['nombre']}' confirmada.\nPastillas restantes: {med['inventario']}"
        if self.datos["contactos"]:
            nombres = ", ".join([c["nombre"] for c in self.datos["contactos"]])
            mensaje += f"\n\n📲 Notificación en espejo enviada a: {nombres}."
        if med["inventario"] <= 3:
            mensaje += "\n\n⚠️ ¡ALERTA! Stock bajo, considera reponer pronto."

        messagebox.showinfo("Toma Confirmada", mensaje)

    def registrar_entrada(self, nombre, cantidad, detalle):
        if cantidad <= 0:
            return
        ahora = self.ahora()
        self.datos["historial"].insert(0, {
            "tipo": "recarga", "cantidad": cantidad, "simulada": self.simulado,
            "fecha": ahora.strftime("%d/%m/%Y"), "hora": ahora.strftime("%H:%M:%S"),
            "medicamento": nombre, "dosis": detalle
        })
        self.guardar_datos()
        self.actualizar_historial()

    def clic_tabla(self, evento):
        fila = self.tree_meds.identify_row(evento.y)
        columna = self.tree_meds.identify_column(evento.x)
        if fila and self.tree_meds.column(columna, "id") == "agregar":
            self.ventana_recarga(self.datos["medicamentos"][int(fila)])

    def ventana_recarga(self, med):
        v = tk.Toplevel(self.root, bg=self.COLOR_TARJETA, padx=20, pady=15)
        v.title("Agregar inventario")
        v.transient(self.root)
        v.resizable(False, False)
        tk.Label(v, text=f"¿Cuánto compraste de {med['nombre']}?", bg=self.COLOR_TARJETA,
                 font=("Segoe UI", 11, "bold")).pack(anchor="w")
        campo = Campo(v, "Ej. 30", es_entero(99999, 5), width=14)
        campo.pack(anchor="w", pady=10)

        def sumar(_=None):
            cantidad = int(campo.valor() or 0)
            if cantidad <= 0:
                messagebox.showwarning("Cantidad inválida", "Escribe un número mayor que 0.", parent=v)
                return
            med["inventario"] += cantidad
            self.registrar_entrada(med["nombre"], cantidad, "Recarga")
            self.actualizar_lista_medicamentos()
            v.destroy()

        tk.Button(v, text="➕ Sumar al inventario", command=sumar, bg=self.COLOR_ACENTO,
                  fg="white", bd=0, padx=12, pady=6, cursor="hand2").pack(anchor="w")
        campo.bind("<Return>", sumar)
        v.wait_visibility()
        v.grab_set()
        return v, campo, sumar

    def eliminar_medicamento(self):
        seleccion = self.tree_meds.selection()
        if not seleccion:
            messagebox.showwarning("Sin selección", "Selecciona un medicamento para eliminar.")
            return
        idx = int(seleccion[0])
        nombre = self.datos["medicamentos"][idx]["nombre"]
        if messagebox.askyesno("Confirmar", f"¿Deseas eliminar '{nombre}' de tus tratamientos?"):
            self.datos["medicamentos"].pop(idx)
            self.guardar_datos()
            self.actualizar_lista_medicamentos()

    def actualizar_historial(self):
        for item in self.tree_hist.get_children():
            self.tree_hist.delete(item)
        for h in self.datos["historial"]:
            recarga = h.get("tipo") == "recarga"
            marca = f"+{h['cantidad']}" if recarga else "↓ -1"
            if marca not in self.iconos:  # guardar referencia para que Tk no la borre
                self.iconos[marca] = icono_movimiento(marca, "#059669" if recarga else "#DC2626")
            self.tree_hist.insert("", tk.END, image=self.iconos[marca], values=(
                h["fecha"], self.hora_texto(datetime.strptime(h["hora"], "%H:%M:%S"), True),
                ("🧪 " if h.get("simulada") else "") + h["medicamento"], h["dosis"]))

    def agregar_contacto(self):
        nombre = self.entry_fam_nombre.valor()
        contacto = self.entry_fam_contacto.valor()
        if not nombre or not contacto:
            messagebox.showwarning("Datos incompletos", "Ingresa nombre y teléfono/correo.")
            return
        self.datos["contactos"].append({"nombre": nombre, "contacto": contacto})
        self.guardar_datos()
        self.actualizar_contactos()
        self.root.focus_set()
        self.entry_fam_nombre.limpiar()
        self.entry_fam_contacto.limpiar()

    def eliminar_contacto(self):
        sel = self.list_contactos.curselection()
        if not sel:
            return
        self.datos["contactos"].pop(sel[0])
        self.guardar_datos()
        self.actualizar_contactos()

    def actualizar_contactos(self):
        self.list_contactos.delete(0, tk.END)
        for c in self.datos["contactos"]:
            self.list_contactos.insert(tk.END, f"👤 {c['nombre']} — {c['contacto']}")

    # ================= SISTEMA DE ALARMAS =================
    def ahora(self):
        return self.base_sim + (datetime.now() - self.base_real) * self.velocidad

    def fijar_reloj(self, momento, velocidad=None):
        if momento < self.ahora() - timedelta(seconds=1):
            self.ultima_revision = momento  # al retroceder, las alarmas vuelven a sonar
        self.base_real, self.base_sim = datetime.now(), momento
        if velocidad is not None:
            self.velocidad = velocidad

    def verificar_alarmas(self):
        # Programar primero el siguiente ciclo
        self.root.after(500, self.verificar_alarmas)
        if getattr(self, "alerta_abierta", False):
            return
        ahora = self.ahora()
        self.lbl_reloj.config(text=("🧪 SIMULADO  " if self.simulado else "")
                              + f"{DIAS[ahora.weekday()].capitalize()} {ahora:%d/%m/%Y}  "
                              + self.hora_texto(ahora, True))
        self.actualizar_proxima()

        # Revisar todo lo transcurrido, para no perder tomas al saltar en el tiempo
        pendientes = sorted(
            ((t, m) for m in self.datos["medicamentos"]
             for t in ocurrencias(m, self.ultima_revision, ahora)),
            key=lambda p: p[0])
        self.ultima_revision = ahora
        if not pendientes:
            return
        lineas = [f"💊 {m['nombre']} — {m['dosis']} ({t:%d/%m} {self.hora_texto(t)})"
                  for t, m in pendientes[:8]]
        if len(pendientes) > 8:
            lineas.append(f"... y {len(pendientes) - 8} tomas más")
        if self.datos["contactos"]:
            lineas.append("\n(Se ha enviado una alerta en espejo a tus familiares registrados.)")
        self.alerta_abierta = True  # el reloj se pausa mientras se muestra el aviso
        messagebox.showwarning("⏰ ¡HORA DE TU MEDICAMENTO!", "\n".join(lineas))
        self.fijar_reloj(ahora)
        self.alerta_abierta = False

    # ================= DEVTOOLS (solo para pruebas) =================
    def abrir_devtools(self):
        if self.ventana_dev and self.ventana_dev.winfo_exists():
            self.ventana_dev.lift()
            return
        v = self.ventana_dev = tk.Toplevel(self.root)
        v.title("🛠 DevTools - Reloj de pruebas")

        def grupo(titulo, botones):
            tk.Label(v, text=titulo, font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 2))
            f = tk.Frame(v)
            f.pack(anchor="w", padx=12)
            for texto, accion in botones:
                tk.Button(f, text=texto, command=accion).pack(side="left", padx=2)

        def mover(momento, velocidad=None):
            self.simulado = True
            self.fijar_reloj(momento, velocidad)

        def saltar(**kw):
            mover(self.ahora() + timedelta(**kw))

        def ir_a_proxima():
            p = self.proxima_toma()
            if p:
                mover(p[0] - timedelta(seconds=3), 1)

        def real():
            self.velocidad, self.simulado = 1, False
            self.base_real = self.base_sim = self.ultima_revision = datetime.now()

        grupo("Adelantar", [("+1 min", lambda: saltar(minutes=1)), ("+1 hora", lambda: saltar(hours=1)),
                            ("+1 día", lambda: saltar(days=1))])
        grupo("Velocidad", [(n, lambda x=x: mover(self.ahora(), x)) for n, x in
                            (("Pausa", 0), ("x1", 1), ("x60 (1 min/s)", 60), ("x3600 (1 h/s)", 3600))])
        grupo("Atajos", [("⏭ Ir a la próxima toma", ir_a_proxima), ("↺ Volver a la hora real", real)])
        tk.Label(v, text="Fijar fecha y hora (24h)", font=("Segoe UI", 10, "bold")).pack(anchor="w", padx=12, pady=(10, 2))
        f = tk.Frame(v)
        f.pack(anchor="w", padx=12, pady=(0, 12))
        campo = Campo(f, "DD/MM/AAAA HH:MM", width=20)
        campo.pack(side="left")

        def fijar():
            try:
                mover(datetime.strptime(campo.valor(), "%d/%m/%Y %H:%M"))
            except ValueError:
                messagebox.showerror("Fecha inválida", "Usa DD/MM/AAAA HH:MM", parent=v)

        tk.Button(f, text="Aplicar", command=fijar).pack(side="left", padx=6)


if __name__ == "__main__":
    root = tk.Tk()
    app = DailyPillApp(root)
    root.mainloop()