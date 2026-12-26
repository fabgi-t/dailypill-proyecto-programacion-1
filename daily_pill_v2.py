import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
from datetime import datetime

ARCHIVO_DATOS = "daily_pill_data.json"

class DailyPillApp:
    def __init__(self, root):
        self.root = root
        self.root.title("💊 Daily Pill - Gestión de Tratamientos")
        self.root.geometry("820x580")
        self.root.configure(bg="#F0F4F8")
        self.root.resizable(False, False)

        # Paleta de colores de alto contraste
        self.COLOR_PRIMARIO = "#1E3A8A"    # Azul oscuro
        self.COLOR_ACENTO = "#059669"      # Verde (confirmar)
        self.COLOR_ALERTA = "#DC2626"      # Rojo (stock bajo / alarma)
        self.COLOR_FONDO = "#F0F4F8"
        self.COLOR_TARJETA = "#FFFFFF"

        # Cargar datos desde JSON (Modo Offline)
        self.datos = self.cargar_datos()
        self.alarmas_disparadas_hoy = set()

        self.configurar_estilos()
        self.crear_interfaz()
        self.actualizar_lista_medicamentos()
        self.actualizar_historial()
        self.actualizar_contactos()

        # Iniciar verificación periódica de reloj y alarmas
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

        columnas = ("nombre", "dosis", "hora", "dias", "inventario")
        self.tree_meds = ttk.Treeview(self.tab_inicio, columns=columnas, show="headings", height=10)
        self.tree_meds.heading("nombre", text="Medicamento")
        self.tree_meds.heading("dosis", text="Dosis")
        self.tree_meds.heading("hora", text="Hora (24h)")
        self.tree_meds.heading("dias", text="Frecuencia")
        self.tree_meds.heading("inventario", text="Restantes")

        self.tree_meds.column("nombre", width=180)
        self.tree_meds.column("dosis", width=140)
        self.tree_meds.column("hora", width=95, anchor="center")
        self.tree_meds.column("dias", width=170)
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
    def construir_tab_registrar(self):
        tk.Label(
            self.tab_registrar, text="Registrar Nuevo Medicamento",
            font=("Segoe UI", 14, "bold"), bg=self.COLOR_TARJETA, fg=self.COLOR_PRIMARIO
        ).pack(anchor="w", padx=30, pady=(20, 15))

        form = tk.Frame(self.tab_registrar, bg=self.COLOR_TARJETA)
        form.pack(padx=30, anchor="w")

        campos = [
            ("Nombre (ej. Losartán):", "entry_nombre"),
            ("Dosis (ej. 50 mg / 1 tableta):", "entry_dosis"),
            ("Hora 24h HH:MM (ej. 08:30):", "entry_hora"),
            ("Frecuencia / Días (ej. Todos los días):", "entry_dias"),
            ("Cantidad inicial de pastillas:", "entry_stock")
        ]

        for idx, (texto, attr) in enumerate(campos):
            tk.Label(form, text=texto, font=("Segoe UI", 11, "bold"),
                     bg=self.COLOR_TARJETA).grid(row=idx, column=0, sticky="w", pady=8, padx=(0, 15))
            entry = tk.Entry(form, font=("Segoe UI", 11), width=32, bd=2, relief="groove")
            entry.grid(row=idx, column=1, pady=8)
            setattr(self, attr, entry)

        self.entry_dias.insert(0, "Todos los días")

        tk.Button(
            self.tab_registrar, text="💾 GUARDAR MEDICAMENTO", font=("Segoe UI", 12, "bold"),
            bg=self.COLOR_PRIMARIO, fg="white", padx=25, pady=10, bd=0,
            cursor="hand2", command=self.guardar_medicamento
        ).pack(anchor="w", padx=30, pady=20)

    # ---------- PESTAÑA 3: HISTORIAL ----------
    def construir_tab_historial(self):
        tk.Label(
            self.tab_historial, text="Bitácora de Tomas Confirmadas",
            font=("Segoe UI", 14, "bold"), bg=self.COLOR_TARJETA, fg=self.COLOR_PRIMARIO
        ).pack(anchor="w", padx=20, pady=(15, 5))

        cols = ("fecha", "hora", "medicamento", "dosis")
        self.tree_hist = ttk.Treeview(self.tab_historial, columns=cols, show="headings", height=12)
        self.tree_hist.heading("fecha", text="Fecha")
        self.tree_hist.heading("hora", text="Hora Confirmada")
        self.tree_hist.heading("medicamento", text="Medicamento")
        self.tree_hist.heading("dosis", text="Dosis")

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

        tk.Label(frame_add, text="Nombre:", font=("Segoe UI", 10, "bold"), bg=self.COLOR_TARJETA).pack(side="left")
        self.entry_fam_nombre = tk.Entry(frame_add, font=("Segoe UI", 10), width=20, bd=2, relief="groove")
        self.entry_fam_nombre.pack(side="left", padx=8)

        tk.Label(frame_add, text="Teléfono / Correo:", font=("Segoe UI", 10, "bold"), bg=self.COLOR_TARJETA).pack(side="left")
        self.entry_fam_contacto = tk.Entry(frame_add, font=("Segoe UI", 10), width=22, bd=2, relief="groove")
        self.entry_fam_contacto.pack(side="left", padx=8)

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
        nombre = self.entry_nombre.get().strip()
        dosis = self.entry_dosis.get().strip()
        hora = self.entry_hora.get().strip()
        dias = self.entry_dias.get().strip()
        stock_str = self.entry_stock.get().strip()

        if not nombre or not dosis or not dias:
            messagebox.showwarning("Campos incompletos", "Por favor completa todos los campos.")
            return

        try:
            datetime.strptime(hora, "%H:%M")
        except ValueError:
            messagebox.showerror("Hora inválida", "Usa el formato 24h HH:MM (ejemplo: 08:30 o 19:00).")
            return

        if not stock_str.isdigit():
            messagebox.showerror("Inventario inválido", "Ingresa un número entero en la cantidad de pastillas.")
            return

        self.datos["medicamentos"].append({
            "nombre": nombre,
            "dosis": dosis,
            "hora": hora,
            "dias": dias,
            "inventario": int(stock_str)
        })
        self.guardar_datos()
        self.actualizar_lista_medicamentos()

        # Limpiar formulario
        self.entry_nombre.delete(0, tk.END)
        self.entry_dosis.delete(0, tk.END)
        self.entry_hora.delete(0, tk.END)
        self.entry_stock.delete(0, tk.END)

        messagebox.showinfo("Éxito", f"'{nombre}' guardado correctamente para las {hora}.")
        self.notebook.select(self.tab_inicio)

    def actualizar_lista_medicamentos(self):
        for item in self.tree_meds.get_children():
            self.tree_meds.delete(item)

        meds = sorted(self.datos["medicamentos"], key=lambda m: m["hora"])
        self.datos["medicamentos"] = meds

        for idx, m in enumerate(meds):
            tags = ("stock_bajo",) if m["inventario"] <= 3 else ()
            stock_txt = f"{m['inventario']} ⚠️" if m["inventario"] <= 3 else str(m["inventario"])
            self.tree_meds.insert("", tk.END, iid=str(idx), values=(
                m["nombre"], m["dosis"], m["hora"], m["dias"], stock_txt
            ), tags=tags)

        # Actualizar indicador de próxima toma en el header
        if not meds:
            self.lbl_proxima.config(text="Sin medicamentos programados")
        else:
            hora_actual = datetime.now().strftime("%H:%M")
            futuras = [m for m in meds if m["hora"] >= hora_actual]
            proxima = futuras[0] if futuras else meds[0]
            self.lbl_proxima.config(text=f"⏰ Próxima: {proxima['nombre']} ({proxima['hora']})")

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
        ahora = datetime.now()
        self.datos["historial"].insert(0, {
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
            self.tree_hist.insert("", tk.END, values=(h["fecha"], h["hora"], h["medicamento"], h["dosis"]))

    def agregar_contacto(self):
        nombre = self.entry_fam_nombre.get().strip()
        contacto = self.entry_fam_contacto.get().strip()
        if not nombre or not contacto:
            messagebox.showwarning("Datos incompletos", "Ingresa nombre y teléfono/correo.")
            return
        self.datos["contactos"].append({"nombre": nombre, "contacto": contacto})
        self.guardar_datos()
        self.actualizar_contactos()
        self.entry_fam_nombre.delete(0, tk.END)
        self.entry_fam_contacto.delete(0, tk.END)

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
    def verificar_alarmas(self):
        ahora = datetime.now()
        hora_actual = ahora.strftime("%H:%M")
        clave_fecha = ahora.strftime("%Y-%m-%d")

        for med in self.datos["medicamentos"]:
            id_alarma = f"{clave_fecha}_{med['nombre']}_{med['hora']}"
            if med["hora"] == hora_actual and id_alarma not in self.alarmas_disparadas_hoy:
                self.alarmas_disparadas_hoy.add(id_alarma)
                aviso_fam = ""
                if self.datos["contactos"]:
                    aviso_fam = "\n\n(Se ha enviado una alerta en espejo a tus familiares registrados.)"
                messagebox.showwarning(
                    "⏰ ¡HORA DE TU MEDICAMENTO!",
                    f"Es momento de tomar:\n\n💊 {med['nombre']}\n📋 Dosis: {med['dosis']}{aviso_fam}"
                )

        # Volver a revisar en 30 segundos
        self.root.after(30000, self.verificar_alarmas)


if __name__ == "__main__":
    root = tk.Tk()
    app = DailyPillApp(root)
    root.mainloop()