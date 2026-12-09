# -*- coding: utf-8 -*-
"""Punto de entrada. Uso:  python main.py [--consola] [--bd ruta/a/base.db]

Sin opciones abre la interfaz gráfica; con --consola usa el menú de texto.
"""
import argparse
import sys

import database
import interfaz


def abrir_ventana(con):
    """Abre la interfaz gráfica. Devuelve False si no se pudo (falta PySide6 o pantalla)."""
    try:
        import gui
        return gui.ejecutar(con)
    except ImportError:
        print("No se encontró PySide6. Instálelo con:  pip install -r requirements.txt\n"
              "Se usará la consola.\n")
    except Exception as ex:
        print(f"No se pudo abrir la interfaz gráfica ({ex}).\nSe usará la consola.\n")
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Dimensionamiento preliminar de circuitos eléctricos")
    parser.add_argument("--bd", help="ruta de la base de datos SQLite "
                                     "(por defecto data/dimensionamiento.db)")
    parser.add_argument("--consola", action="store_true",
                        help="usar el menú de texto en lugar de la ventana")
    args = parser.parse_args(argv)

    for flujo in (sys.stdout, sys.stdin):          # evita errores de acentos
        try:
            flujo.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass

    con = database.conectar(args.bd)
    try:
        if args.consola or not abrir_ventana(con):
            interfaz.menu_principal(con)
    except (EOFError, KeyboardInterrupt):
        print("\n\nPrograma finalizado.")
    finally:
        con.close()


if __name__ == "__main__":
    main()
