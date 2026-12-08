"""Pruebas de la interfaz de consola con entradas simuladas."""
import unittest
from datetime import datetime

from sigestar.configuracion import Configuracion
from sigestar.estrategias_bono import BonoPorTarifaHora
from sigestar.menu import MenuConsola
from sigestar.repositorio import RepositorioPermisos
from sigestar.servicios import ServicioBono, ServicioPermisos


def correr(entradas, repo=None):
    Configuracion.restablecer()
    repo = repo or RepositorioPermisos()
    cola, salida = list(entradas), []
    def entrada(prompt=""):
        if not cola:
            raise EOFError
        valor = cola.pop(0)
        salida.append(f"{prompt}{valor}")
        return valor
    menu = MenuConsola(ServicioPermisos(repo, reloj=lambda: datetime(2026, 11, 10, 9, 0)),
                       ServicioBono(repo, BonoPorTarifaHora()), entrada, salida.append)
    menu.ejecutar()
    return "\n".join(salida), repo


REGISTRO = ["1", "45892310", "Luis Quispe", "1", "Torre 3", "Caida a 4.5 m", "6",
            "4", "4", "Arnes", "", "3", "3"]


class PruebasMenu(unittest.TestCase):
    def test_registro_completo_y_salida(self):
        texto, repo = correr(REGISTRO + ["0"])
        self.assertEqual(len(repo), 1)
        self.assertIn("creada en estado: PENDIENTE", texto)
        self.assertIn("Hasta luego", texto)

    def test_reintenta_ante_datos_invalidos(self):
        entradas = ["1", "123", "45892310", "Luis Quispe", "9", "1", "Torre 3", "Caida",
                    "0", "6", "6", "4", "4", "", "Arnes", "", "3", "3", "0"]
        texto, repo = correr(entradas)
        self.assertIn("El DNI debe tener exactamente 8 dígitos", texto)
        self.assertIn("Tipo de trabajo inválido", texto)
        self.assertIn("Las horas deben ser mayores que 0", texto)
        self.assertIn("debe estar entre 1 y 5", texto)
        self.assertIn("Debe ingresar al menos 1", texto)
        self.assertEqual(len(repo), 1)

    def test_riesgo_residual_intolerable_avisa(self):
        entradas = ["1", "45892310", "Luis Quispe", "3", "Tanque", "Gases", "5", "5", "5",
                    "Ventilacion", "", "5", "4", "0"]
        texto, _ = correr(entradas)
        self.assertIn("REQUIERE_CONTROLES", texto)
        self.assertIn("opcion 2", texto)

    def test_opcion_invalida(self):
        texto, _ = correr(["9", "0"])
        self.assertIn("Opcion no valida", texto)

    def test_flujo_validacion_observacion_y_subsanacion(self):
        sin_alt01 = ["S"] * 7          # 7 ítems base
        entradas = (REGISTRO
                    + ["3", "P-001", "SST-014", "Carlos Rojas", "1"] + sin_alt01
                    + ["N", "S"]        # ALT-01 falla, ALT-02 cumple
                    + ["4", "P-001", "Se cambio el arnes", ""]
                    + ["3", "P-001", "SST-014", "Carlos Rojas", "2"] + ["S"] * 9 + ["N"]
                    + ["6", "P-001", "0"])
        texto, repo = correr(entradas)
        self.assertIn("OBSERVADO. Observaciones", texto)
        self.assertIn("ALT-01", texto)
        self.assertIn("vuelve a estado PENDIENTE", texto)
        self.assertIn("VALIDADO por SST-014", texto)
        self.assertEqual(repo.obtener("P-001").estado.nombre, "VALIDADO")

    def test_inspeccion_de_permiso_inexistente(self):
        texto, _ = correr(["3", "P-404", "0"])
        self.assertIn("No se encontró un permiso con el código P-404", texto)

    def test_listado_vacio_y_busqueda_inexistente(self):
        texto, _ = correr(["5", "6", "P-404", "0"])
        self.assertIn("Total de registros: 0", texto)
        self.assertIn("No se encontró un permiso", texto)

    def test_bono_con_datos_demo(self):
        from sigestar.demo import cargar_demo
        repo = RepositorioPermisos()
        cargar_demo(repo)
        texto, _ = correr(["7", "SST-014", "2026-11", "0"], repo)
        self.assertIn("S/ 545.00", texto)
        self.assertIn("11.0 hrs", texto)

    def test_bono_sin_permisos(self):
        texto, _ = correr(["7", "SST-099", "2026-11", "0"])
        self.assertIn("no tiene permisos VALIDADOS", texto)

    def test_fin_de_entrada_no_rompe_el_programa(self):
        texto, _ = correr(["5"])     # se acaba la entrada: EOFError controlado
        self.assertIn("Hasta luego", texto)

    def test_keyboard_interrupt_en_menu_sale_limpiamente(self):
        repo = RepositorioPermisos()
        salida = []

        def entrada(_prompt=""):
            raise KeyboardInterrupt

        menu = MenuConsola(ServicioPermisos(repo), ServicioBono(repo, BonoPorTarifaHora()),
                           entrada, salida.append)
        menu.ejecutar()
        self.assertIn("interrumpida", "\n".join(salida).lower())

    def test_keyboard_interrupt_durante_operacion_sale_limpiamente(self):
        repo = RepositorioPermisos()
        respuestas = iter(["1"])
        salida = []

        def entrada(_prompt=""):
            try:
                return next(respuestas)
            except StopIteration:
                raise KeyboardInterrupt

        menu = MenuConsola(ServicioPermisos(repo), ServicioBono(repo, BonoPorTarifaHora()),
                           entrada, salida.append)
        menu.ejecutar()
        self.assertEqual(len(repo), 0)
        self.assertIn("interrumpida", "\n".join(salida).lower())


if __name__ == "__main__":
    unittest.main()
