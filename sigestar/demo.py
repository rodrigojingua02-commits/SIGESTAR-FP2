"""Datos de ejemplo para probar y mostrar el sistema (opción --demo)."""
from datetime import datetime

from .servicios import ServicioPermisos

CHECK_OK = lambda srv, codigo: {i.codigo: True for i in srv.checklist_de(codigo).items}


def cargar_demo(repositorio) -> None:
    """Crea 6 permisos que recorren todos los estados del ciclo de vida."""
    ahora = {"t": datetime(2026, 11, 8, 8, 0)}
    srv = ServicioPermisos(repositorio, reloj=lambda: ahora["t"])

    def en(dia, hora=9):
        ahora["t"] = datetime(2026, 11, dia, hora, 0)

    # P-001: Espacio confinado, riesgo que no baja -> BLOQUEADO
    en(8)
    srv.registrar("45892311", "Marcos Huaman Rios", 3, "Tanque de relaves 2",
                  "Atmosfera deficiente de oxigeno", ["Ventilacion forzada"], 6, 5, 5, 5, 4,
                  codigo="P-001")
    srv.reevaluar("P-001", ["Detector de gases personal"], 4, 5)
    srv.reevaluar("P-001", ["Vigia exterior permanente"], 5, 4)
    # P-002: Trabajo en caliente -> VALIDADO (4 h)
    en(10)
    srv.registrar("45892310", "Luis Alberto Quispe", 2, "Taller de soldadura",
                  "Chispas cerca de solventes", ["Manta ignifuga", "Extintor PQS"], 4,
                  4, 4, 3, 4, codigo="P-002")
    srv.inspeccionar("P-002", CHECK_OK(srv, "P-002"), "SST-014", "Carlos Rojas Vega", 4)
    # P-003: Altura -> PENDIENTE
    en(12)
    srv.registrar("46120987", "Ana Torres Campos", 1, "Planta Concentradora - Torre 1",
                  "Caida desde 3 m en mantenimiento", ["Arnes y linea de vida"], 3,
                  3, 3, 2, 3, codigo="P-003")
    # P-004: Altura -> OBSERVADO (falla ALT-01)
    en(13)
    srv.registrar("45892310", "Luis Alberto Quispe", 1, "Planta Concentradora - Torre 3",
                  "Trabajo en altura a 4.5 m sin barandas", ["Arnes cuerpo entero", "Linea de vida"],
                  6, 4, 4, 3, 3, codigo="P-004")
    respuestas = CHECK_OK(srv, "P-004")
    respuestas["ALT-01"] = False
    srv.inspeccionar("P-004", respuestas, "SST-014", "Carlos Rojas Vega", 1)
    # P-015: Espacio confinado -> VALIDADO (2 h)
    en(12, 14)
    srv.registrar("47110233", "Pedro Salas Mena", 3, "Cisterna de agua industrial",
                  "Espacio con poca ventilacion", ["Ventilacion forzada", "Vigia exterior"], 2,
                  4, 4, 3, 3, codigo="P-015")
    srv.inspeccionar("P-015", CHECK_OK(srv, "P-015"), "SST-014", "Carlos Rojas Vega", 2)
    # P-021: Altura -> OBSERVADO por decision del supervisor, luego subsanado y VALIDADO (5 h)
    en(13, 15)
    srv.registrar("46120987", "Ana Torres Campos", 1, "Techo de almacen central",
                  "Caida por superficie resbalosa", ["Arnes", "Linea de vida"], 5,
                  4, 3, 2, 3, codigo="P-021")
    srv.inspeccionar("P-021", CHECK_OK(srv, "P-021"), "SST-014", "Carlos Rojas Vega", 1,
                     forzar_observacion=True, motivo="Falta cinta antideslizante")
    en(14, 8)
    srv.subsanar("P-021", ["Se coloco cinta antideslizante"])
    srv.inspeccionar("P-021", CHECK_OK(srv, "P-021"), "SST-014", "Carlos Rojas Vega", 4)
