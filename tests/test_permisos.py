"""Pruebas del ciclo de vida del permiso, servicios, repositorio y bono."""
import json
import os
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch

from sigestar.configuracion import Configuracion
from sigestar.estrategias_bono import BonoConTopeMensual, BonoPorTarifaHora
from sigestar.excepciones import (DatoInvalidoError, PermisoDuplicadoError,
                                  PermisoNoEncontradoError, SigestarError,
                                  TransicionInvalidaError)
from sigestar.repositorio import RepositorioPermisos
from sigestar.servicios import ServicioBono, ServicioPermisos


class Base(unittest.TestCase):
    def setUp(self):
        Configuracion.restablecer()
        self.hoy = datetime(2026, 11, 10, 9, 0)
        self.repo = RepositorioPermisos()
        self.srv = ServicioPermisos(self.repo, reloj=lambda: self.hoy)

    def registrar(self, tipo=1, inicial=(4, 4), residual=(3, 3), horas=4, **extra):
        return self.srv.registrar("45892310", "Luis Quispe", tipo, "Torre 3", "Caida de altura",
                                  ["Arnes"], horas, inicial[0], inicial[1],
                                  residual[0], residual[1], **extra)

    def todo_ok(self, codigo):
        return {i.codigo: True for i in self.srv.checklist_de(codigo).items}


class PruebasRegistro(Base):
    def test_registro_valido_queda_pendiente(self):
        p = self.registrar()
        self.assertEqual((p.codigo, p.estado.nombre), ("P-001", "PENDIENTE"))
        self.assertEqual(self.registrar().codigo, "P-002")

    def test_riesgo_residual_intolerable_requiere_controles(self):
        p = self.registrar(inicial=(5, 5), residual=(5, 4))
        self.assertEqual(p.estado.nombre, "REQUIERE_CONTROLES")

    def test_riesgo_inicial_intolerable_con_residual_aceptable_sigue_a_pendiente(self):
        p = self.registrar(inicial=(5, 5), residual=(2, 3))
        self.assertEqual(p.estado.nombre, "PENDIENTE")

    def test_residual_no_puede_superar_inicial(self):
        with self.assertRaises(DatoInvalidoError):
            self.registrar(inicial=(2, 2), residual=(3, 3))

    def test_requiere_al_menos_un_control(self):
        with self.assertRaises(DatoInvalidoError):
            self.srv.registrar("45892310", "Luis Quispe", 1, "Torre 3", "Caida", [], 3, 3, 3, 2, 2)

    def test_horas_fuera_de_rango(self):
        for horas in (0, -2, 13, "4", True):
            with self.subTest(horas=horas), self.assertRaises(DatoInvalidoError):
                self.registrar(horas=horas)

    def test_codigo_duplicado(self):
        self.registrar(codigo="P-007")
        with self.assertRaises(PermisoDuplicadoError):
            self.registrar(codigo="P-007")

    def test_codigo_con_formato_invalido(self):
        with self.assertRaises(DatoInvalidoError):
            self.registrar(codigo="X-1")

    def test_dato_invalido_no_deja_permiso_a_medias(self):
        with self.assertRaises(DatoInvalidoError):
            self.srv.registrar("123", "Luis Quispe", 1, "Torre 3", "Caida", ["Arnes"], 3, 3, 3, 2, 2)
        self.assertEqual(len(self.repo), 0)

    def test_campos_texto_no_str_lanzan_dato_invalido(self):
        with self.assertRaises(DatoInvalidoError):
            self.registrar(codigo=123)
        with self.assertRaises(DatoInvalidoError):
            self.srv.registrar("45892310", "Luis Quispe", 1, 12345, "Caida", ["Arnes"],
                               3, 3, 3, 2, 2)
        with self.assertRaises(DatoInvalidoError):
            self.srv.registrar("45892310", "Luis Quispe", 1, "Torre 3", 99999, ["Arnes"],
                               3, 3, 3, 2, 2)


class PruebasRiesgoResidual(Base):
    def test_reevaluacion_que_baja_el_riesgo_pasa_a_pendiente(self):
        self.registrar(inicial=(5, 5), residual=(5, 4))
        p = self.srv.reevaluar("P-001", ["Detector de gases"], 3, 4)
        self.assertEqual(p.estado.nombre, "PENDIENTE")
        self.assertEqual(p.controles, ["Arnes", "Detector de gases"])

    def test_sigue_intolerable_cuenta_reevaluaciones_y_luego_bloquea(self):
        self.registrar(inicial=(5, 5), residual=(5, 4))
        p = self.srv.reevaluar("P-001", ["Control A"], 5, 4)
        self.assertEqual((p.estado.nombre, p.reevaluaciones), ("REQUIERE_CONTROLES", 1))
        p = self.srv.reevaluar("P-001", ["Control B"], 4, 5)
        self.assertEqual((p.estado.nombre, p.reevaluaciones), ("BLOQUEADO", 2))

    def test_limite_de_reevaluaciones_es_configurable(self):
        Configuracion().max_reevaluaciones = 1
        self.registrar(inicial=(5, 5), residual=(5, 4))
        self.assertEqual(self.srv.reevaluar("P-001", ["A"], 5, 4).estado.nombre, "BLOQUEADO")

    def test_nueva_evaluacion_no_puede_aumentar_el_riesgo(self):
        self.registrar(inicial=(5, 5), residual=(4, 5))
        with self.assertRaises(DatoInvalidoError):
            self.srv.reevaluar("P-001", ["A"], 5, 5)

    def test_exige_control_adicional(self):
        self.registrar(inicial=(5, 5), residual=(5, 4))
        with self.assertRaises(DatoInvalidoError):
            self.srv.reevaluar("P-001", ["  "], 3, 3)

    def test_no_se_reevalua_un_permiso_pendiente(self):
        self.registrar()
        with self.assertRaises(TransicionInvalidaError):
            self.srv.reevaluar("P-001", ["A"], 2, 2)

    def test_permiso_con_riesgo_intolerable_no_se_puede_inspeccionar(self):
        self.registrar(inicial=(5, 5), residual=(5, 4))
        with self.assertRaises(TransicionInvalidaError):
            self.srv.checklist_de("P-001")


class PruebasInspeccion(Base):
    def test_checklist_completo_valida_el_permiso(self):
        self.registrar()
        p = self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-014", "Carlos Rojas", 2)
        self.assertEqual(p.estado.nombre, "VALIDADO")
        self.assertEqual((p.supervisor.codigo, p.fecha_validacion), ("SST-014", self.hoy))

    def test_item_obligatorio_fallido_observa_el_permiso(self):
        self.registrar()
        resp = self.todo_ok("P-001")
        resp["ALT-01"] = False
        p = self.srv.inspeccionar("P-001", resp, "SST-014", "Carlos Rojas", 1)
        self.assertEqual(p.estado.nombre, "OBSERVADO")
        self.assertTrue(p.observaciones[0].startswith("ALT-01"))

    def test_checklist_depende_del_tipo_de_trabajo(self):
        self.registrar(tipo=2)   # caliente
        resp = self.todo_ok("P-001")
        self.assertIn("CAL-01", resp)
        self.assertNotIn("ALT-01", resp)
        resp["CAL-01"] = False   # extintor no operativo
        p = self.srv.inspeccionar("P-001", resp, "SST-014", "Carlos Rojas", 1)
        self.assertEqual(p.estado.nombre, "OBSERVADO")

    def test_supervisor_puede_observar_aunque_el_checklist_este_completo(self):
        self.registrar()
        p = self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-014", "Carlos Rojas", 1,
                                  forzar_observacion=True, motivo="Piso resbaloso")
        self.assertEqual(p.estado.nombre, "OBSERVADO")
        self.assertIn("Piso resbaloso", p.observaciones[0])

    def test_observar_exige_motivo(self):
        self.registrar()
        with self.assertRaises(DatoInvalidoError):
            self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-014", "Carlos Rojas", 1,
                                  forzar_observacion=True, motivo="")
        self.assertEqual(self.srv.buscar("P-001").estado.nombre, "PENDIENTE")

    def test_horas_de_supervision_invalidas_no_cambian_el_estado(self):
        self.registrar()
        for horas in (0, -1, 20):
            with self.subTest(horas=horas), self.assertRaises(DatoInvalidoError):
                self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-014", "Carlos Rojas", horas)
        self.assertEqual(self.srv.buscar("P-001").estado.nombre, "PENDIENTE")

    def test_supervisor_invalido(self):
        self.registrar()
        with self.assertRaises(DatoInvalidoError):
            self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "14", "Carlos Rojas", 1)

    def test_permiso_validado_no_admite_mas_cambios(self):
        self.registrar()
        self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-014", "Carlos Rojas", 1)
        with self.assertRaises(TransicionInvalidaError):
            self.srv.checklist_de("P-001")
        with self.assertRaises(TransicionInvalidaError):
            self.srv.subsanar("P-001", ["algo"])


class PruebasSubsanacion(Base):
    def observar(self):
        self.registrar()
        resp = self.todo_ok("P-001")
        resp["ALT-02"] = False
        self.srv.inspeccionar("P-001", resp, "SST-014", "Carlos Rojas", 1)

    def test_subsanar_devuelve_el_permiso_a_pendiente_y_luego_se_valida(self):
        self.observar()
        p = self.srv.subsanar("P-001", ["Se certificó el anclaje"])
        self.assertEqual((p.estado.nombre, p.observaciones), ("PENDIENTE", []))
        p = self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-014", "Carlos Rojas", 3)
        self.assertEqual(p.estado.nombre, "VALIDADO")
        self.assertEqual((p.inspecciones, p.horas_supervision), (2, 4.0))

    def test_subsanar_exige_accion_correctiva(self):
        self.observar()
        with self.assertRaises(DatoInvalidoError):
            self.srv.subsanar("P-001", [])

    def test_no_se_subsana_un_permiso_pendiente(self):
        self.registrar()
        with self.assertRaises(TransicionInvalidaError):
            self.srv.subsanar("P-001", ["algo"])


class PruebasBusquedaYListado(Base):
    def test_buscar_normaliza_el_codigo(self):
        self.registrar()
        self.assertEqual(self.srv.buscar(" p-001 ").codigo, "P-001")

    def test_buscar_inexistente(self):
        with self.assertRaises(PermisoNoEncontradoError):
            self.srv.buscar("P-999")

    def test_listado_y_filtro_por_estado(self):
        self.registrar()
        self.registrar(inicial=(5, 5), residual=(5, 4))
        self.assertEqual([p.codigo for p in self.srv.listar()], ["P-001", "P-002"])
        self.assertEqual([p.codigo for p in self.srv.listar("REQUIERE_CONTROLES")], ["P-002"])
        self.assertEqual(self.srv.resumen_estados(), {"PENDIENTE": 1, "REQUIERE_CONTROLES": 1})

    def test_listar_ordena_numericamente_codigos_de_cuatro_digitos(self):
        for codigo in ("P-1000", "P-002", "P-010", "P-999", "P-001"):
            self.registrar(codigo=codigo)
        self.assertEqual([p.codigo for p in self.srv.listar()],
                         ["P-001", "P-002", "P-010", "P-999", "P-1000"])


class PruebasBono(Base):
    def validar(self, tipo, horas_sup, dia, sup="SST-014"):
        self.hoy = datetime(2026, 11, dia, 9, 0)
        self.registrar(tipo=tipo)
        codigo = self.repo.listar()[-1].codigo
        self.srv.inspeccionar(codigo, self.todo_ok(codigo), sup, "Carlos Rojas", horas_sup)

    def test_bono_suma_horas_por_tarifa_de_cada_tipo(self):
        self.validar(2, 4, 10)   # caliente 4 h x 50 = 200
        self.validar(3, 2, 12)   # confinado 2 h x 60 = 120
        self.validar(1, 5, 14)   # altura 5 h x 45 = 225
        r = ServicioBono(self.repo).calcular("SST-014", "2026-11")
        self.assertEqual((r.total_horas, r.total), (11.0, 545.0))
        self.assertEqual([l.importe for l in r.lineas], [200.0, 120.0, 225.0])

    def test_no_cuentan_permisos_pendientes_observados_ni_de_otro_supervisor(self):
        self.validar(1, 2, 10)                       # cuenta: 2 x 45 = 90
        self.validar(1, 3, 11, sup="SST-020")        # otro supervisor
        self.registrar()                             # pendiente
        resp = self.todo_ok("P-003"); resp["ALT-01"] = False
        self.srv.inspeccionar("P-003", resp, "SST-014", "Carlos Rojas", 1)   # observado
        r = ServicioBono(self.repo).calcular("SST-014", "2026-11")
        self.assertEqual(r.total, 90.0)

    def test_se_paga_en_el_mes_de_la_validacion_final(self):
        self.hoy = datetime(2026, 10, 30, 9, 0)
        self.registrar()
        resp = self.todo_ok("P-001"); resp["ALT-01"] = False
        self.srv.inspeccionar("P-001", resp, "SST-014", "Carlos Rojas", 1)   # octubre, observado
        self.hoy = datetime(2026, 11, 3, 9, 0)
        self.srv.subsanar("P-001", ["Arnés cambiado"])
        self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-014", "Carlos Rojas", 2)
        bono = ServicioBono(self.repo)
        self.assertEqual(bono.calcular("SST-014", "2026-10").total, 0.0)
        r = bono.calcular("SST-014", "2026-11")
        self.assertEqual((r.total_horas, r.total), (3.0, 135.0))   # 1 h + 2 h, una sola vez

    def test_periodo_y_codigo_invalidos(self):
        bono = ServicioBono(self.repo)
        for periodo in ("2026-13", "11-2026", "", "2026/11"):
            with self.subTest(periodo=periodo), self.assertRaises(DatoInvalidoError):
                bono.calcular("SST-014", periodo)
        with self.assertRaises(DatoInvalidoError):
            bono.calcular("14", "2026-11")

    def test_supervisor_sin_permisos_devuelve_cero(self):
        r = ServicioBono(self.repo).calcular("SST-099", "2026-11")
        self.assertEqual((r.lineas, r.total), ([], 0.0))

    def test_estrategia_con_tope(self):
        Configuracion().tope_bono_mensual = 300.0
        self.validar(3, 5, 10)    # 5 x 60 = 300
        self.validar(3, 5, 11)    # 300 más
        sin = ServicioBono(self.repo, BonoPorTarifaHora()).calcular("SST-014", "2026-11")
        con = ServicioBono(self.repo, BonoConTopeMensual()).calcular("SST-014", "2026-11")
        self.assertEqual((sin.total, con.total), (600.0, 300.0))

    def test_bono_multiples_supervisores_paga_solo_sus_horas(self):
        self.registrar(tipo=1)   # altura: S/ 45/h
        resp = self.todo_ok("P-001")
        resp["ALT-01"] = False
        self.srv.inspeccionar("P-001", resp, "SST-014", "Carlos Rojas", 1.5)
        self.srv.subsanar("P-001", ["Arnés reemplazado"])
        p = self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-020", "María Díaz", 2.5)
        self.assertEqual((p.supervisor.codigo, p.horas_supervision, p.inspecciones),
                         ("SST-020", 4.0, 2))
        bono = ServicioBono(self.repo)
        r1 = bono.calcular("SST-014", "2026-11")
        r2 = bono.calcular("SST-020", "2026-11")
        self.assertEqual((r1.total_horas, r1.total), (1.5, 67.5))
        self.assertEqual((r2.total_horas, r2.total), (2.5, 112.5))

    def test_bono_multiples_supervisores_con_reinspeccion_del_primero(self):
        self.registrar(tipo=2)   # caliente: S/ 50/h
        resp = self.todo_ok("P-001")
        resp["CAL-01"] = False
        self.srv.inspeccionar("P-001", resp, "SST-014", "Carlos Rojas", 1.0)
        self.srv.subsanar("P-001", ["Extintor cargado"])
        self.srv.inspeccionar("P-001", resp, "SST-020", "María Díaz", 2.0)
        self.srv.subsanar("P-001", ["Manta colocada"])
        self.srv.inspeccionar("P-001", self.todo_ok("P-001"), "SST-014", "Carlos Rojas", 1.5)
        bono = ServicioBono(self.repo)
        self.assertEqual((bono.calcular("SST-014", "2026-11").total_horas,
                          bono.calcular("SST-014", "2026-11").total), (2.5, 125.0))
        self.assertEqual((bono.calcular("SST-020", "2026-11").total_horas,
                          bono.calcular("SST-020", "2026-11").total), (2.0, 100.0))

    def test_periodo_no_str_lanza_dato_invalido(self):
        with self.assertRaises(DatoInvalidoError):
            ServicioBono(self.repo).calcular("SST-014", 202611)


class PruebasRepositorio(Base):
    def test_guardar_y_cargar_conserva_todo(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, "datos", "permisos.json")
            repo = RepositorioPermisos(ruta)
            srv = ServicioPermisos(repo, reloj=lambda: self.hoy)
            srv.registrar("45892310", "Luis Quispe", 3, "Tanque", "Gases", ["Ventilación"], 5,
                          4, 4, 3, 3)
            srv.inspeccionar("P-001", {i.codigo: True for i in srv.checklist_de("P-001").items},
                             "SST-014", "Carlos Rojas", 2)
            otro = RepositorioPermisos(ruta)
            p = otro.obtener("P-001")
            self.assertEqual((p.estado.nombre, p.tipo.nombre, p.horas_supervision),
                             ("VALIDADO", "Espacio Confinado", 2.0))
            self.assertEqual((p.supervisor.codigo, p.fecha_validacion), ("SST-014", self.hoy))
            self.assertEqual(otro.siguiente_codigo(), "P-002")

    def test_archivo_danado(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, "malo.json")
            with open(ruta, "w", encoding="utf-8") as f:
                f.write("{ no es json")
            with self.assertRaises(DatoInvalidoError):
                RepositorioPermisos(ruta)

    def test_cargar_json_antiguo_sin_visitas_supervision(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, "legado.json")
            repo = RepositorioPermisos(ruta)
            srv = ServicioPermisos(repo, reloj=lambda: self.hoy)
            srv.registrar("45892310", "Luis Quispe", 1, "Torre 1", "Caida", ["Arnes"], 4,
                          4, 4, 3, 3)
            srv.inspeccionar("P-001", {i.codigo: True for i in srv.checklist_de("P-001").items},
                             "SST-014", "Carlos Rojas", 3)
            srv.registrar("45892310", "Luis Quispe", 1, "Torre 2", "Caida", ["Arnes"], 4,
                          4, 4, 3, 3)
            resp = {i.codigo: True for i in srv.checklist_de("P-002").items}
            resp["ALT-01"] = False
            srv.inspeccionar("P-002", resp, "SST-014", "Carlos Rojas", 1)
            # Simular formato antiguo eliminando el campo nuevo del JSON en disco
            with open(ruta, encoding="utf-8") as f:
                crudo = json.load(f)
            for item in crudo:
                item.pop("visitas_supervision", None)
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(crudo, f, ensure_ascii=False, indent=2)

            cargado = RepositorioPermisos(ruta)
            srv2 = ServicioPermisos(cargado, reloj=lambda: self.hoy)
            self.assertEqual(ServicioBono(cargado).calcular("SST-014", "2026-11").total, 135.0)
            # Al subsanar y validar P-002 con otro supervisor, se conservan las horas previas de SST-014
            srv2.subsanar("P-002", ["Se cambio el arnes"])
            srv2.inspeccionar("P-002", {i.codigo: True for i in srv2.checklist_de("P-002").items},
                              "SST-020", "María Díaz", 2)
            bono = ServicioBono(cargado)
            self.assertEqual((bono.calcular("SST-014", "2026-11").total_horas,
                              bono.calcular("SST-014", "2026-11").total), (4.0, 180.0))
            self.assertEqual((bono.calcular("SST-020", "2026-11").total_horas,
                              bono.calcular("SST-020", "2026-11").total), (2.0, 90.0))

    def test_guardar_y_cargar_conserva_visitas_multiples_supervisores(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, "permisos.json")
            repo = RepositorioPermisos(ruta)
            srv = ServicioPermisos(repo, reloj=lambda: self.hoy)
            srv.registrar("45892310", "Luis Quispe", 3, "Tanque", "Gases", ["Ventilación"], 5,
                          4, 4, 3, 3)
            resp = {i.codigo: True for i in srv.checklist_de("P-001").items}
            resp["CON-01"] = False
            srv.inspeccionar("P-001", resp, "SST-014", "Carlos Rojas", 1)
            srv.subsanar("P-001", ["Detector calibrado"])
            srv.inspeccionar("P-001", {i.codigo: True for i in srv.checklist_de("P-001").items},
                             "SST-020", "María Díaz", 2)

            otro = RepositorioPermisos(ruta)
            bono = ServicioBono(otro)
            self.assertEqual((bono.calcular("SST-014", "2026-11").total_horas,
                              bono.calcular("SST-014", "2026-11").total), (1.0, 60.0))
            self.assertEqual((bono.calcular("SST-020", "2026-11").total_horas,
                              bono.calcular("SST-020", "2026-11").total), (2.0, 120.0))

    def test_guardar_atomico_conserva_archivo_ante_oserror_y_no_deja_temporales(self):
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = os.path.join(carpeta, "permisos.json")
            repo = RepositorioPermisos(ruta)
            srv = ServicioPermisos(repo, reloj=lambda: self.hoy)
            srv.registrar("45892310", "Luis Quispe", 1, "Torre 1", "Caida", ["Arnes"], 3,
                          4, 4, 3, 3)
            self.assertEqual(os.listdir(carpeta), ["permisos.json"])
            with open(ruta, encoding="utf-8") as f:
                contenido_previo = f.read()

            with patch("sigestar.repositorio.os.replace", side_effect=OSError("disco lleno")):
                with self.assertRaises(SigestarError):
                    repo.guardar()

            self.assertEqual(os.listdir(carpeta), ["permisos.json"])
            with open(ruta, encoding="utf-8") as f:
                self.assertEqual(f.read(), contenido_previo)

    def test_cargar_oserror_lanza_sigestar_error(self):
        with tempfile.TemporaryDirectory() as carpeta:
            with self.assertRaises(SigestarError):
                RepositorioPermisos(carpeta)


if __name__ == "__main__":
    unittest.main()
