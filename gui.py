# -*- coding: utf-8 -*-
"""Interfaz gráfica paso a paso con PySide6 (Qt). Se abre desde main.py.

Reutiliza la lógica de la versión de consola (calculos, validaciones,
recomendaciones y database); solo cambia cómo se capturan y muestran los datos.
"""
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QDialog, QGridLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QMainWindow, QMessageBox, QPushButton,
    QStackedWidget, QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget)

import calculos as cal
import configuracion as cfg
import database as db
import recomendaciones as rec
import validaciones as val

NOSE = "No sé"
TIPOS = {"Monofásica (hogares y comercios pequeños)": "monofasico",
         "Trifásica (industria, motores grandes)": "trifasico"}
MATERIALES = [NOSE, "cobre", "aluminio"]
AISL = {NOSE: None, "60 °C (cable TW)": 60, "75 °C (THW, THWN)": 75,
        "90 °C (THHN, THWN-2)": 90}
BORNES = {"No sé (se supone 60 °C)": None, "60 °C": 60, "75 °C": 75}
USO = {"Más de 3 horas seguidas (iluminación, nevera)": "C",
       "Menos de 3 horas (TV, plancha, computador)": "N",
       "Es un motor (bomba, ventilador grande)": "M"}
TEXTOS = [
    ("¿Qué circuito quiere calcular?",
     "Escriba un nombre, elija el tipo de corriente y la tensión. Luego pulse «Siguiente»."),
    ("¿Qué equipos se conectan a este circuito?",
     "Agregue cada equipo con su potencia en vatios (W), que viene en su etiqueta. "
     "Cuando termine pulse «Siguiente»."),
    ("¿Cómo es la instalación?",
     "Si no sabe un dato deje «No sé» o vacío: el programa se lo advertirá y no inventará "
     "valores. Los 4 primeros datos (con *) son necesarios para recomendar cable y breaker."),
    ("Resultado", "Es una sugerencia preliminar de apoyo académico: verifíquela con un "
                  "profesional competente."),
]
QSS = """
* { font-family: 'Segoe UI', 'Noto Sans', 'DejaVu Sans', sans-serif; font-size: 11pt; }
QMainWindow, QDialog { background: #f5f7fa; }
QLineEdit, QComboBox, QTableWidget, QTextEdit {
    background: white; border: 1px solid #cfd6e0; border-radius: 6px; padding: 6px; }
QLineEdit:focus, QComboBox:focus { border: 1px solid #2563eb; }
QPushButton { background: white; border: 1px solid #cfd6e0; border-radius: 6px; padding: 8px 16px; }
QPushButton:hover { background: #eef2f8; }
QPushButton#primario { background: #2563eb; color: white; border: none;
    font-weight: bold; padding: 10px 24px; }
QPushButton#primario:hover { background: #1d4ed8; }
QPushButton#primario:disabled { background: #a9b9dc; }
QHeaderView::section { background: #eef2f8; border: none; padding: 6px; font-weight: bold; }
QGroupBox { background: white; border: 1px solid #cfd6e0; border-radius: 8px;
    margin-top: 16px; padding: 14px 10px 10px 10px; font-weight: bold; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; }
"""


def clave(dic, valor):
    return next(k for k, v in dic.items() if v == valor)


def num(texto, etiqueta, mn=None, mx=None, entero=False, excl=False, opcional=True):
    t = texto.strip()
    if not t and opcional:
        return None
    x, err = val.validar_numero(t, mn, mx, entero, excl)
    if err:
        raise ValueError(f"{etiqueta}: {err}")
    return x


def texto_resultado(circuito, calculo, r, fecha=None):
    f = lambda x, n=1: "-" if x is None else f"{x:,.{n}f}"
    L = [circuito["nombre"] + (f"   [{fecha}]" if fecha else ""),
         f"{cfg.NOMBRE_TIPO[circuito['tipo_alimentacion']]}, {circuito['tension']:g} V", "",
         f"Potencia activa total     : {f(calculo['potencia_total_w'], 0)} W",
         f"Potencia aparente         : {f(calculo['potencia_aparente_va'], 0)} VA",
         f"Factor de potencia equiv. : {f(calculo['factor_potencia_equivalente'], 2)}",
         f"Corriente estimada        : {f(calculo['corriente_total_a'], 2)} A",
         f"Corriente de diseño       : {f(calculo['corriente_diseno_a'], 2)} A"]
    if r["conductor"]:
        d = r["detalle"]
        L += ["", f"Ampacidad : {d['ampacidad_tabla_a']} A x temp. {d['factor_temperatura']}"
                  f" x agrup. {d['factor_agrupamiento']} = {d['ampacidad_corregida_a']} A",
              f"Bornes    : {d['temp_bornes_usada_c']} C"]
        if d["caida_tension_pct"] is not None:
            L.append(f"Caída de tensión: {d['caida_tension_pct']} % "
                     f"(límite de referencia {d['limite_caida_pct']:g} %)")
    for t, items in (("Datos faltantes o por verificar", r["faltantes"]),
                     ("Supuestos", r["supuestos"]), ("Advertencias", r["advertencias"])):
        if items:
            L += ["", t + ":"] + [f"  - {x}" for x in items]
    return "\n".join(L + ["", "Fuente de tablas: " + cfg.FUENTE_TABLAS, "", "*** " + cfg.AVISO_LEGAL])


# ------------------------------------------------------------------ utilidades Qt
def combo(items, editable=False):
    c = QComboBox()
    c.addItems(list(items))
    c.setEditable(editable)
    return c


def tabla(columnas, ancho0=240):
    t = QTableWidget(0, len(columnas))
    t.setHorizontalHeaderLabels(columnas)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.verticalHeader().setVisible(False)
    t.horizontalHeader().setStretchLastSection(True)
    t.setAlternatingRowColors(True)
    t.setColumnWidth(0, ancho0)
    return t


def llenar(t, filas):
    """filas: lista de (id, [textos]). El id queda guardado en la primera celda."""
    t.setRowCount(0)
    for id_, textos in filas:
        r = t.rowCount()
        t.insertRow(r)
        for c, x in enumerate(textos):
            it = QTableWidgetItem(str(x))
            if c == 0:
                it.setData(Qt.UserRole, id_)
            t.setItem(r, c, it)
    if filas:
        t.selectRow(0)


def seleccionado(t):
    f = t.currentRow()
    return t.item(f, 0).data(Qt.UserRole) if f >= 0 and t.item(f, 0) else None


def con_ayuda(widget, texto):
    caja = QWidget()
    h = QHBoxLayout(caja)
    h.setContentsMargins(0, 0, 0, 0)
    h.addWidget(widget)
    if texto:
        a = QLabel(texto)
        a.setStyleSheet("color:#6b7280;")
        h.addWidget(a)
    h.addStretch()
    return caja


def boton(texto, primario=False):
    b = QPushButton(texto)
    if primario:
        b.setObjectName("primario")
    b.setCursor(Qt.PointingHandCursor)
    return b


class Ventana(QMainWindow):
    def __init__(self, con):
        super().__init__()
        self.con, self.id, self.res, self.guardable = con, None, None, False
        self.setWindowTitle(f"Dimensionamiento preliminar de circuitos eléctricos v{cfg.VERSION}")
        self.resize(1000, 760)
        raiz = QWidget()
        self.setCentralWidget(raiz)
        lay = QVBoxLayout(raiz)
        lay.setContentsMargins(28, 18, 28, 18)
        lay.setSpacing(10)

        barra = QHBoxLayout()
        for t, f in (("Nuevo cálculo", self.nuevo), ("Abrir guardado", self.abrir),
                     ("Historial", self.historial)):
            b = boton(t)
            b.clicked.connect(lambda _=False, f=f: f())
            barra.addWidget(b)
        barra.addStretch()
        lay.addLayout(barra)

        ind = QHBoxLayout()
        self.ind = [QLabel(t) for t in ("1  Circuito", "2  Equipos", "3  Instalación", "4  Resultado")]
        for l in self.ind:
            l.setMinimumWidth(150)
            l.setAlignment(Qt.AlignCenter)
            ind.addWidget(l)
        ind.addStretch()
        lay.addLayout(ind)
        self.titulo = QLabel()
        self.titulo.setStyleSheet("font-size:20pt; font-weight:bold; color:#111827;")
        self.ayuda = QLabel()
        self.ayuda.setWordWrap(True)
        self.ayuda.setStyleSheet("color:#4b5563;")
        lay.addWidget(self.titulo)
        lay.addWidget(self.ayuda)

        self.pila = QStackedWidget()
        for pag in (self._p1(), self._p2(), self._p3(), self._p4()):
            self.pila.addWidget(pag)
        lay.addWidget(self.pila, 1)

        pie = QHBoxLayout()
        self.b_atras, self.b_sig = boton("◀  Atrás"), boton("Siguiente  ▶", True)
        self.b_atras.setMinimumWidth(180)
        self.b_sig.setMinimumWidth(200)
        self.b_atras.clicked.connect(self.atras)
        self.b_sig.clicked.connect(self.siguiente)
        pie.addWidget(self.b_atras)
        pie.addStretch()
        pie.addWidget(self.b_sig)
        lay.addLayout(pie)
        self.nuevo()

    # ----------------------------------------------------------------- páginas
    def _form(self, filas):
        w = QWidget()
        g = QGridLayout(w)
        g.setVerticalSpacing(12)
        g.setColumnStretch(1, 1)
        for i, (et, widget, hint) in enumerate(filas):
            g.addWidget(QLabel(et), i, 0)
            g.addWidget(con_ayuda(widget, hint), i, 1)
        g.setRowStretch(len(filas), 1)
        return w

    def _p1(self):
        self.f_nombre = QLineEdit()
        self.f_nombre.setPlaceholderText("Ejemplo: Sala, Cocina, Taller")
        self.f_nombre.setMinimumWidth(320)
        self.f_tipo = combo(TIPOS)
        self.f_tension = combo(["110", "120", "127", "208", "220", "240", "440", "480"], True)
        return self._form([("Nombre del circuito", self.f_nombre, ""),
                           ("Tipo de corriente", self.f_tipo, ""),
                           ("Tensión (voltios)", self.f_tension,
                            "Elija una o escriba otra. En trifásico, entre fases.")])

    def _p2(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        self.t_eq = tabla(["Equipo", "Potencia (W)", "Cantidad", "Uso"], 220)
        v.addWidget(self.t_eq, 1)
        self.pot = QLabel()
        self.pot.setStyleSheet("font-weight:bold;")
        v.addWidget(self.pot)
        g = QGroupBox("Agregar un equipo")
        gl = QGridLayout(g)
        self.e_nombre, self.e_p, self.e_n, self.e_fp = QLineEdit(), QLineEdit(), QLineEdit(), QLineEdit()
        self.e_nombre.setPlaceholderText("Ej. Lámpara LED")
        self.e_p.setPlaceholderText("Ej. 100")
        self.e_fp.setPlaceholderText("Opcional, 0 a 1")
        self.e_uso = combo(USO)
        for i, (et, wd) in enumerate((("Nombre", self.e_nombre), ("Potencia (W)", self.e_p),
                                      ("Cantidad", self.e_n), ("Factor de potencia", self.e_fp))):
            gl.addWidget(QLabel(et), 0, i)
            gl.addWidget(wd, 1, i)
        gl.addWidget(QLabel("¿Cómo se usa?"), 2, 0)
        gl.addWidget(self.e_uso, 3, 0, 1, 3)
        b_ag = boton("＋ Agregar equipo", True)
        b_ag.clicked.connect(self.agregar_equipo)
        gl.addWidget(b_ag, 3, 3)
        gl.setColumnStretch(0, 2)
        v.addWidget(g)
        b_q = boton("Quitar el equipo seleccionado")
        b_q.clicked.connect(self.quitar_equipo)
        v.addWidget(b_q, 0, Qt.AlignLeft)
        return w

    def _p3(self):
        self.i_mat, self.i_aisl, self.i_born = combo(MATERIALES), combo(AISL), combo(BORNES)
        self.i_tamb, self.i_ncond, self.i_long, self.i_brk = (QLineEdit() for _ in range(4))
        for e, ph in ((self.i_tamb, "Ej. 30"), (self.i_ncond, "Ej. 2"),
                      (self.i_long, "Ej. 15"), (self.i_brk, "Ej. 20")):
            e.setPlaceholderText(ph)
            e.setFixedWidth(120)
        return self._form([
            ("Material del cable *", self.i_mat, "el cobre es lo más común"),
            ("Aislamiento del cable *", self.i_aisl, "viene impreso en el cable"),
            ("Temperatura ambiente (°C) *", self.i_tamb, "de 0 a 80"),
            ("Cables con corriente en el mismo tubo *", self.i_ncond,
             "incluya los de otros circuitos (monofásico: mínimo 2)"),
            ("Temperatura de los bornes", self.i_born, "dato del breaker o del equipo"),
            ("Longitud del cable (m)", self.i_long, "solo ida; permite revisar la caída de tensión"),
            ("Breaker ya instalado (A)", self.i_brk, "opcional; detecta si hay sobrecarga")])

    def _p4(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        self.caja = QLabel()
        self.sub = QLabel()
        self.sub.setStyleSheet("font-weight:bold;")
        self.detalle = QTextEdit()
        self.detalle.setReadOnly(True)
        self.detalle.setStyleSheet("font-family: 'DejaVu Sans Mono', Consolas, monospace; font-size:10pt;")
        v.addWidget(self.caja)
        v.addWidget(self.sub)
        v.addWidget(QLabel("Detalles, supuestos y advertencias:"))
        v.addWidget(self.detalle, 1)
        return w

    # -------------------------------------------------------------- navegación
    def ir(self, n):
        self.paso = n
        self.pila.setCurrentIndex(n)
        for i, l in enumerate(self.ind):
            l.setStyleSheet(
                "background:#2563eb; color:white; font-weight:bold; border-radius:14px; padding:6px 16px;"
                if i == n else
                "background:#e5e9f0; color:#6b7280; border-radius:14px; padding:6px 16px;")
        self.titulo.setText(TEXTOS[n][0])
        self.ayuda.setText(TEXTOS[n][1])
        self.b_atras.setEnabled(n > 0)
        self.b_atras.setText("◀  Corregir datos" if n == 3 else "◀  Atrás")
        if n == 3:
            self.b_sig.setText("Guardar resultado")
            self.b_sig.setEnabled(self.guardable)
        else:
            self.b_sig.setText("Calcular  ▶" if n == 2 else "Siguiente  ▶")
            self.b_sig.setEnabled(True)

    def atras(self):
        self.ir(2 if self.paso == 3 else self.paso - 1)

    def siguiente(self):
        if self.paso == 0:
            if self.guardar():
                self.ir(1)
        elif self.paso == 1:
            if db.listar_equipos(self.con, self.id):
                self.ir(2)
            else:
                QMessageBox.information(self, "Faltan equipos",
                                        "Agregue al menos un equipo con el botón «Agregar equipo».")
        elif self.paso == 2:
            if self.guardar():
                self.calcular()
        else:
            self.guardar_analisis()

    # ----------------------------------------------------------------- circuito
    def nuevo(self):
        self.id, self.res, self.guardable = None, None, False
        for e in (self.f_nombre, self.i_tamb, self.i_ncond, self.i_long, self.i_brk,
                  self.e_nombre, self.e_p, self.e_fp):
            e.clear()
        for c in (self.f_tipo, self.i_mat, self.i_aisl, self.i_born, self.e_uso):
            c.setCurrentIndex(0)
        self.f_tension.setCurrentText("120")
        self.e_n.setText("1")
        self.refrescar_equipos()
        self.ir(0)

    def cargar(self, id_c):
        c = db.obtener_circuito(self.con, id_c)
        self.id, self.res, self.guardable = id_c, None, False
        g = lambda x: "" if x is None else f"{x:g}"
        self.f_nombre.setText(c["nombre"])
        self.f_tipo.setCurrentText(clave(TIPOS, c["tipo_alimentacion"]))
        self.f_tension.setCurrentText(g(c["tension"]))
        self.i_mat.setCurrentText(c["material"] or NOSE)
        self.i_aisl.setCurrentText(clave(AISL, c["aislamiento_c"]))
        self.i_born.setCurrentText(clave(BORNES, c["temp_bornes_c"]))
        self.i_tamb.setText(g(c["temp_ambiente_c"]))
        self.i_ncond.setText(g(c["conductores_portadores"]))
        self.i_long.setText(g(c["longitud_m"]))
        self.i_brk.setText(g(c["breaker_existente_a"]))
        self.refrescar_equipos()
        self.ir(0)

    def leer_form(self):
        nombre, err = val.validar_nombre(self.f_nombre.text())
        if err:
            raise ValueError(err)
        mat = self.i_mat.currentText()
        return {
            "nombre": nombre,
            "tension": num(self.f_tension.currentText(), "Tensión", cfg.TENSION_MIN_V,
                           cfg.TENSION_MAX_V, opcional=False),
            "tipo_alimentacion": TIPOS[self.f_tipo.currentText()],
            "material": None if mat == NOSE else mat,
            "aislamiento_c": AISL[self.i_aisl.currentText()],
            "temp_ambiente_c": num(self.i_tamb.text(), "Temperatura ambiente", 0, 80),
            "conductores_portadores": num(self.i_ncond.text(), "Cables en el mismo tubo", 2, 100, entero=True),
            "temp_bornes_c": BORNES[self.i_born.currentText()],
            "longitud_m": num(self.i_long.text(), "Longitud", 0, 5000, excl=True),
            "breaker_existente_a": num(self.i_brk.text(), "Breaker instalado", 0, 1000, excl=True),
        }

    def guardar(self):
        try:
            d = self.leer_form()
            errores = val.validar_circuito(d)
            if errores:
                raise ValueError("\n".join(errores))
        except ValueError as ex:
            QMessageBox.warning(self, "Revise los datos", str(ex))
            return False
        if self.id is None:
            self.id = db.crear_circuito(self.con, d)
        else:
            db.actualizar_circuito(self.con, self.id, d)
        return True

    # ----------------------------------------------------------------- equipos
    def refrescar_equipos(self):
        eqs = db.listar_equipos(self.con, self.id) if self.id else []
        llenar(self.t_eq, [(e["id_equipo"], [e["nombre"], f"{e['potencia_w']:g}", e["cantidad"],
                                             clave(USO, e["tipo_carga"])]) for e in eqs])
        self.t_eq.clearSelection()
        self.pot.setText(f"Potencia total: {cal.potencia_total(eqs):,.0f} W" if eqs
                         else "Todavía no hay equipos.")

    def agregar_equipo(self):
        try:
            nombre, err = val.validar_nombre(self.e_nombre.text())
            if err:
                raise ValueError(err)
            eq = {"nombre": nombre,
                  "potencia_w": num(self.e_p.text(), "Potencia", 0, 1_000_000, excl=True, opcional=False),
                  "cantidad": num(self.e_n.text(), "Cantidad", 1, 10_000, entero=True, opcional=False),
                  "tension": num(self.f_tension.currentText(), "Tensión", opcional=False),
                  "factor_potencia": num(self.e_fp.text(), "Factor de potencia", 0, 1, excl=True),
                  "tipo_carga": USO[self.e_uso.currentText()]}
            errores = val.validar_equipo(eq)
            if errores:
                raise ValueError("\n".join(errores))
        except ValueError as ex:
            QMessageBox.warning(self, "Revise los datos", str(ex))
            return
        db.agregar_equipo(self.con, self.id, eq)
        for e in (self.e_nombre, self.e_p, self.e_fp):
            e.clear()
        self.e_n.setText("1")
        self.refrescar_equipos()
        self.e_nombre.setFocus()

    def quitar_equipo(self):
        i = seleccionado(self.t_eq)
        if i is None:
            QMessageBox.information(self, "Quitar equipo", "Primero seleccione un equipo de la lista.")
            return
        db.eliminar_equipo(self.con, i, self.id)
        self.refrescar_equipos()

    # ---------------------------------------------------------------- resultado
    def tarjeta(self, texto, bg, fg):
        self.caja.setText(texto)
        self.caja.setStyleSheet(f"background:{bg}; color:{fg}; border-radius:10px; padding:16px;"
                                "font-size:17pt; font-weight:bold;")

    def pintar(self, c, k, r, fecha=None, guardable=False):
        ok = r["conductor"] is not None
        bg, fg = (("#d4edda", "#155724") if r["estado"] == "COMPLETA" else
                  ("#fff3cd", "#856404") if ok else ("#f8d7da", "#721c24"))
        txt = (f"Cable sugerido: {r['conductor']}\nBreaker sugerido: {r['breaker_a']:g} A" if ok else
               "No se emite cable ni breaker\n(el motivo está en los detalles de abajo)")
        if r["estado"] == "PARCIAL":
            txt += "\nRecomendación parcial: faltan datos opcionales"
        self.tarjeta(txt, bg, fg)
        self.sub.setText(f"Potencia {k['potencia_total_w']:,.0f} W   ·   Corriente estimada "
                         f"{k['corriente_total_a']:.1f} A   ·   Corriente de diseño {k['corriente_diseno_a']:.1f} A")
        self.detalle.setPlainText(texto_resultado(c, k, r, fecha))
        self.guardable = guardable
        self.ir(3)

    def calcular(self):
        c = db.obtener_circuito(self.con, self.id)
        eqs = db.listar_equipos(self.con, self.id)
        errores, avisos = val.validar_para_calculo(c, eqs)
        if errores:
            self.res, self.guardable = None, False
            self.tarjeta("No se puede calcular todavía", "#f8d7da", "#721c24")
            self.sub.setText("Pulse «Corregir datos» y revise lo siguiente:")
            self.detalle.setPlainText("\n".join("  ! " + e for e in errores))
            self.ir(3)
            return
        k = cal.analizar_corrientes(c, eqs)
        r = rec.evaluar(c, eqs, k)
        self.res = (k, r, {"circuito": c, "equipos": eqs})
        self.pintar(c, k, r, guardable=True)
        if avisos:
            self.detalle.setPlainText("Avisos:\n" + "\n".join("  - " + a for a in avisos) +
                                      "\n\n" + self.detalle.toPlainText())

    def guardar_analisis(self):
        if self.res:
            k, r, snap = self.res
            n = db.guardar_analisis(self.con, self.id, k, r, snap)
            self.guardable = False
            self.b_sig.setEnabled(False)
            QMessageBox.information(self, "Guardado", f"Análisis #{n} guardado. Lo verá en «Historial».")

    # --------------------------------------------------------------- diálogos
    def _dialogo(self, titulo, columnas, ancho0):
        d = QDialog(self)
        d.setWindowTitle(titulo)
        d.resize(680, 430)
        lay = QVBoxLayout(d)
        t = tabla(columnas, ancho0)
        lay.addWidget(t)
        fila = QHBoxLayout()
        lay.addLayout(fila)
        return d, t, fila

    def abrir(self):
        d, t, fila = self._dialogo("Circuitos guardados", ["Nombre", "Tensión", "Tipo", "Equipos"], 260)

        def llenar_():
            llenar(t, [(c["id_circuito"], [c["nombre"], f"{c['tension']:g} V",
                                           cfg.NOMBRE_TIPO[c["tipo_alimentacion"]], c["n_equipos"]])
                       for c in db.listar_circuitos(self.con)])

        def elegir():
            i = seleccionado(t)
            if i is not None:
                self.cargar(i)
                d.accept()

        def borrar():
            i = seleccionado(t)
            if i is not None and QMessageBox.question(
                    d, "Eliminar", "¿Eliminar este circuito y todos sus datos?") == QMessageBox.Yes:
                db.eliminar_circuito(self.con, i)
                if i == self.id:
                    self.nuevo()
                llenar_()

        def ejemplos():
            db.cargar_datos_ejemplo(self.con)
            llenar_()

        b1, b2, b3 = boton("Abrir", True), boton("Eliminar"), boton("Cargar 3 ejemplos")
        b1.clicked.connect(elegir)
        b2.clicked.connect(borrar)
        b3.clicked.connect(ejemplos)
        t.doubleClicked.connect(lambda *_: elegir())
        fila.addWidget(b1)
        fila.addWidget(b2)
        fila.addStretch()
        fila.addWidget(b3)
        llenar_()
        d.exec()

    def historial(self):
        if self.id is None:
            QMessageBox.information(self, "Historial", "Guarde o abra un circuito para ver sus análisis.")
            return
        d, t, fila = self._dialogo("Análisis guardados de este circuito",
                                   ["Fecha", "Potencia", "Corriente", "Cable", "Breaker"], 160)
        llenar(t, [(a["id_analisis"], [a["fecha"], f"{a['potencia_total']:.0f} W",
                                       f"{a['corriente_estimada']:.1f} A",
                                       a["conductor_sugerido"] or "sin recomendación",
                                       f"{a['breaker_sugerido']:g} A" if a["breaker_sugerido"] else "-"])
                   for a in db.listar_analisis(self.con, self.id)])

        def ver():
            i = seleccionado(t)
            if i is not None:
                x = db.obtener_analisis(self.con, i)
                d.accept()
                self.pintar(x["circuito"], x["calculo"], x["recomendacion"], x["fecha"])

        b = boton("Ver el análisis seleccionado", True)
        b.clicked.connect(ver)
        t.doubleClicked.connect(lambda *_: ver())
        fila.addWidget(b)
        fila.addStretch()
        d.exec()


def ejecutar(con):
    """Abre la ventana y espera a que se cierre. Devuelve True si pudo abrirse."""
    app = QApplication.instance() or QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(QSS)
    v = Ventana(con)
    v.show()
    app.exec()
    return True


if __name__ == "__main__":
    import main
    main.main()
