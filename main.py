"""Punto de entrada de SIGESTAR.

Uso:
    python main.py            # usa datos/permisos.json
    python main.py --demo     # carga datos de ejemplo en un archivo temporal de demostración
"""
import os
import sys

from sigestar.demo import cargar_demo
from sigestar.estrategias_bono import BonoPorTarifaHora
from sigestar.excepciones import SigestarError
from sigestar.menu import MenuConsola
from sigestar.repositorio import RepositorioPermisos
from sigestar.servicios import ServicioBono, ServicioPermisos

AQUI = os.path.dirname(os.path.abspath(__file__))


def main(argumentos=None) -> int:
    argumentos = sys.argv[1:] if argumentos is None else argumentos
    demo = "--demo" in argumentos
    archivo = "permisos_demo.json" if demo else "permisos.json"
    ruta = os.path.join(AQUI, "datos", archivo)
    try:
        if demo and os.path.exists(ruta):
            os.remove(ruta)
        repositorio = RepositorioPermisos(ruta)
        if demo:
            cargar_demo(repositorio)
    except SigestarError as error:
        print(f"ERROR al iniciar: {error}")
        return 1
    menu = MenuConsola(ServicioPermisos(repositorio), ServicioBono(repositorio, BonoPorTarifaHora()))
    menu.ejecutar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
 
