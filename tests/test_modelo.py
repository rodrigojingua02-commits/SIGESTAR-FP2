"""Pruebas unitarias del modelo: riesgo, tipos de trabajo (polimorfismo), checklist, personas."""
import unittest

from sigestar.checklist import Checklist, ItemChecklist
from sigestar.configuracion import Configuracion
from sigestar.excepciones import DatoInvalidoError
from sigestar.personas import (Operario, Supervisor, validar_codigo_supervisor, validar_dni,
                               validar_nombre)
from sigestar.riesgo import EvaluacionRiesgo, NivelRiesgo
from sigestar.tipos_trabajo import (EspacioConfinado, TipoTrabajoFactory, TrabajoAltura,
                                    TrabajoCaliente)


class PruebasRiesgo(unittest.TestCase):
    def test_puntaje_es_probabilidad_por_severidad(self):
        self.assertEqual(EvaluacionRiesgo(4, 4).puntaje, 16)

    def test_limites_de_cada_nivel(self):
        casos = {1: NivelRiesgo.TRIVIAL, 4: NivelRiesgo.TRIVIAL, 5: NivelRiesgo.MODERADO,
                 8: NivelRiesgo.MODERADO, 9: NivelRiesgo.IMPORTANTE,
                 16: NivelRiesgo.IMPORTANTE, 17: NivelRiesgo.INTOLERABLE,
                 25: NivelRiesgo.INTOLERABLE}
        for puntaje, nivel in casos.items():
            with self.subTest(puntaje=puntaje):
                self.assertIs(NivelRiesgo.desde_puntaje(puntaje), nivel)

    def test_valores_fuera_de_escala_lanzan_excepcion(self):
        for p, s in [(0, 3), (6, 3), (3, 0), (3, 6), (-1, 2)]:
            with self.subTest(p=p, s=s), self.assertRaises(DatoInvalidoError):
                EvaluacionRiesgo(p, s)

    def test_valores_no_enteros_lanzan_excepcion(self):
        for p in ("3", 2.5, None, True):
            with self.subTest(p=p), self.assertRaises(DatoInvalidoError):
                EvaluacionRiesgo(p, 3)

    def test_ida_y_vuelta_a_diccionario(self):
        e = EvaluacionRiesgo(2, 5)
        self.assertEqual(EvaluacionRiesgo.desde_dict(e.a_dict()), e)


class PruebasTiposDeTrabajo(unittest.TestCase):
    def test_tarifas_polimorficas(self):
        self.assertEqual(TrabajoAltura().tarifa_hora, 45.0)
        self.assertEqual(TrabajoCaliente().tarifa_hora, 50.0)
        self.assertEqual(EspacioConfinado().tarifa_hora, 60.0)

    def test_checklist_tiene_items_base_mas_especificos(self):
        for tipo in TipoTrabajoFactory.todos():
            codigos = [i.codigo for i in tipo.checklist().items]
            self.assertIn("DOC-01", codigos)
            self.assertEqual(len(codigos), len(set(codigos)))

    def test_cada_tipo_exige_su_item_propio(self):
        c_caliente = [i.codigo for i in TrabajoCaliente().checklist().items]
        c_conf = [i.codigo for i in EspacioConfinado().checklist().items]
        c_altura = [i.codigo for i in TrabajoAltura().checklist().items]
        self.assertIn("CAL-01", c_caliente)
        self.assertNotIn("CON-01", c_caliente)
        self.assertIn("CON-01", c_conf)
        self.assertIn("ALT-01", c_altura)
        self.assertNotIn("CAL-01", c_altura)

    def test_fabrica_por_opcion_y_por_codigo(self):
        self.assertIsInstance(TipoTrabajoFactory.crear(1), TrabajoAltura)
        self.assertIsInstance(TipoTrabajoFactory.crear("2"), TrabajoCaliente)
        self.assertIsInstance(TipoTrabajoFactory.crear("confinado"), EspacioConfinado)

    def test_fabrica_rechaza_opcion_invalida(self):
        for opcion in (0, 4, "x", None, ""):
            with self.subTest(opcion=opcion), self.assertRaises(DatoInvalidoError):
                TipoTrabajoFactory.crear(opcion)

    def test_igualdad_por_codigo(self):
        self.assertEqual(TrabajoAltura(), TrabajoAltura())
        self.assertNotEqual(TrabajoAltura(), TrabajoCaliente())


class PruebasChecklist(unittest.TestCase):
    def setUp(self):
        self.lista = Checklist([ItemChecklist("A", "uno"), ItemChecklist("B", "dos"),
                                ItemChecklist("C", "opcional", obligatorio=False)])

    def test_cumple_cuando_todo_obligatorio_es_verdadero(self):
        r = self.lista.evaluar({"A": True, "B": True, "C": False})
        self.assertTrue(r.cumple)

    def test_no_cumple_y_lista_los_fallidos(self):
        r = self.lista.evaluar({"A": True, "B": False, "C": True})
        self.assertFalse(r.cumple)
        self.assertEqual([i.codigo for i in r.fallidos], ["B"])

    def test_faltan_respuestas(self):
        with self.assertRaises(DatoInvalidoError):
            self.lista.evaluar({"A": True})

    def test_respuesta_no_booleana(self):
        with self.assertRaises(DatoInvalidoError):
            self.lista.evaluar({"A": "si", "B": True, "C": True})

    def test_checklist_vacio(self):
        with self.assertRaises(DatoInvalidoError):
            Checklist([])


class PruebasPersonas(unittest.TestCase):
    def test_operario_valido(self):
        self.assertEqual(Operario("45892310", "Luis Quispe").identificador, "DNI: 45892310")

    def test_dni_invalido(self):
        for dni in ("1234567", "123456789", "abcdefgh", "", None):
            with self.subTest(dni=dni), self.assertRaises(DatoInvalidoError):
                Operario(dni, "Luis Quispe")

    def test_nombre_invalido(self):
        for nombre in ("", "Lu", "Luis123", None):
            with self.subTest(nombre=nombre), self.assertRaises(DatoInvalidoError):
                Operario("45892310", nombre)

    def test_supervisor_normaliza_codigo(self):
        self.assertEqual(Supervisor(" sst-014 ", "Carlos Rojas").codigo, "SST-014")

    def test_codigo_supervisor_invalido(self):
        for codigo in ("SST14", "014", "SST-0144", ""):
            with self.subTest(codigo=codigo), self.assertRaises(DatoInvalidoError):
                Supervisor(codigo, "Carlos Rojas")

    def test_polimorfismo_de_descripcion(self):
        personas = [Operario("45892310", "Luis Quispe"), Supervisor("SST-014", "Carlos Rojas")]
        self.assertEqual([p.descripcion() for p in personas],
                         ["Luis Quispe (DNI: 45892310)", "Carlos Rojas (SST-014)"])

    def test_nombre_sin_tres_letras_alfabeticas_falla(self):
        for nombre in ("---", "...", "'''", "   ---   ", "A.B", "A-B-"):
            with self.subTest(nombre=nombre), self.assertRaises(DatoInvalidoError):
                validar_nombre(nombre)

    def test_validadores_rechazan_tipos_no_str(self):
        for valor in (12345678, ["45892310"], {"v": "x"}, True):
            with self.subTest(valor=valor):
                with self.assertRaises(DatoInvalidoError):
                    validar_dni(valor)
                with self.assertRaises(DatoInvalidoError):
                    validar_codigo_supervisor(valor)
                with self.assertRaises(DatoInvalidoError):
                    validar_nombre(valor)


class PruebasConfiguracion(unittest.TestCase):
    def test_es_singleton(self):
        self.assertIs(Configuracion(), Configuracion())

    def test_cambio_se_comparte(self):
        Configuracion().max_reevaluaciones = 5
        self.assertEqual(Configuracion().max_reevaluaciones, 5)
        Configuracion.restablecer()
        self.assertEqual(Configuracion().max_reevaluaciones, 2)


if __name__ == "__main__":
    unittest.main()
