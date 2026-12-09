# -*- coding: utf-8 -*-
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import database as db          # noqa: E402
import validaciones as val     # noqa: E402


class TestCorrecciones(unittest.TestCase):
    def test_cantidad_booleana_rechazada(self):
        e = {"nombre": "x", "potencia_w": 100, "cantidad": True, "tension": 120,
             "factor_potencia": 1.0, "tipo_carga": "N"}
        self.assertTrue(val.validar_equipo(e))

    def test_ejemplos_no_se_duplican(self):
        con = db.conectar(":memory:")
        a, b = db.cargar_datos_ejemplo(con), db.cargar_datos_ejemplo(con)
        self.assertEqual(a, b)
        self.assertEqual(len(db.listar_circuitos(con)), 3)

    def test_actualizar_circuito(self):
        con = db.conectar(":memory:")
        i = db.crear_circuito(con, {"nombre": "A", "tension": 120, "tipo_alimentacion": "monofasico"})
        db.actualizar_circuito(con, i, {"nombre": "B", "tension": 208, "tipo_alimentacion": "trifasico"})
        c = db.obtener_circuito(con, i)
        self.assertEqual((c["nombre"], c["tension"]), ("B", 208))


if __name__ == "__main__":
    unittest.main()
