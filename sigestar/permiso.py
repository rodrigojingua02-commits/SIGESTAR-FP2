"""Entidad principal: el Permiso de Trabajo de Alto Riesgo (PETAR)."""
import re
from datetime import datetime

from .checklist import ResultadoChecklist
from .configuracion import Configuracion
from .estados import Pendiente, RequiereControles, estado_desde_nombre
from .excepciones import DatoInvalidoError
from .personas import Operario, Supervisor
from .riesgo import EvaluacionRiesgo, NivelRiesgo
from .tipos_trabajo import TipoTrabajo, TipoTrabajoFactory

FORMATO_FECHA = "%Y-%m-%dT%H:%M:%S"


def _texto(valor, nombre: str, minimo: int = 3) -> str:
    if not isinstance(valor, str):
        raise DatoInvalidoError(f"{nombre} debe tener al menos {minimo} caracteres.")
    valor = valor.strip()
    if len(valor) < minimo:
        raise DatoInvalidoError(f"{nombre} debe tener al menos {minimo} caracteres.")
    return valor


class PermisoPETAR:
    """Permiso con su evaluación de riesgo inicial y residual y su ciclo de vida.

    Las operaciones de negocio (reevaluar, inspeccionar, subsanar) se delegan
    al objeto estado (patrón State).
    """

    def __init__(self, codigo: str, operario: Operario, tipo: TipoTrabajo, ubicacion: str,
                 peligro: str, controles, horas_estimadas: float,
                 riesgo_inicial: EvaluacionRiesgo, riesgo_residual: EvaluacionRiesgo,
                 fecha_registro: datetime):
        if not isinstance(codigo, str) or not re.fullmatch(r"P-\d{3,}", codigo.strip().upper()):
            raise DatoInvalidoError("El código del permiso debe tener el formato P-004.")
        controles = [c.strip() for c in (controles or []) if isinstance(c, str) and c.strip()]
        if not controles:
            raise DatoInvalidoError("Debe registrar al menos una medida de control.")
        cfg = Configuracion()
        if isinstance(horas_estimadas, bool) or not isinstance(horas_estimadas, (int, float)) \
                or not 0 < horas_estimadas <= cfg.horas_maximas_permiso:
            raise DatoInvalidoError(
                f"Las horas estimadas deben ser mayores que 0 y de hasta "
                f"{cfg.horas_maximas_permiso:g}.")
        if riesgo_residual.puntaje > riesgo_inicial.puntaje:
            raise DatoInvalidoError(
                "El riesgo residual no puede ser mayor que el riesgo inicial: "
                "los controles no pueden aumentar el riesgo.")
        self.codigo = codigo.strip().upper()
        self.operario = operario
        self.tipo = tipo
        self.ubicacion = _texto(ubicacion, "La ubicación")
        self.peligro = _texto(peligro, "El peligro identificado")
        self.controles = controles
        self.horas_estimadas = float(horas_estimadas)
        self.riesgo_inicial = riesgo_inicial
        self.riesgo_residual = riesgo_residual
        self.fecha_registro = fecha_registro
        # Datos del ciclo de vida
        self.reevaluaciones = 0
        self.inspecciones = 0
        self.horas_supervision = 0.0
        self.supervisor = None
        self.visitas_supervision = []
        self.fecha_validacion = None
        self.observaciones = []
        self.correcciones = []
        self.checklist_resultado = None
        self.historial = []
        self.estado = (RequiereControles() if riesgo_residual.nivel is NivelRiesgo.INTOLERABLE
                       else Pendiente())
        self._evento(fecha_registro,
                     f"Registrado (inicial {riesgo_inicial.nivel.value}, "
                     f"residual {riesgo_residual.nivel.value}) -> {self.estado.nombre}")

    # ---- consulta -------------------------------------------------------------
    @property
    def nivel_residual(self) -> NivelRiesgo:
        return self.riesgo_residual.nivel

    @property
    def esta_validado(self) -> bool:
        return self.estado.nombre == "VALIDADO"

    def horas_de_supervisor(self, codigo_supervisor: str) -> float:
        codigo = codigo_supervisor.strip().upper()
        if self.visitas_supervision:
            return round(
                sum(v["horas"] for v in self.visitas_supervision
                    if v["supervisor"]["codigo"] == codigo),
                2,
            )
        if self.supervisor and self.supervisor.codigo == codigo:
            return round(float(self.horas_supervision), 2)
        return 0.0

    # ---- operaciones de negocio (delegadas al estado) -------------------------
    def reevaluar(self, controles_adicionales, evaluacion: EvaluacionRiesgo, ahora: datetime):
        self.estado.reevaluar(self, controles_adicionales, evaluacion, ahora)

    def inspeccionar(self, resultado: ResultadoChecklist, supervisor: Supervisor, horas: float,
                     ahora: datetime, forzar_observacion: bool = False, motivo: str = ""):
        self.estado.inspeccionar(self, resultado, supervisor, horas, forzar_observacion,
                                 motivo, ahora)

    def subsanar(self, acciones, ahora: datetime):
        self.estado.subsanar(self, acciones, ahora)

    # ---- uso interno por los estados -----------------------------------------
    def _cambiar_estado(self, nuevo, ahora: datetime, detalle: str):
        self.estado = nuevo
        self._evento(ahora, f"{detalle} -> {nuevo.nombre}")

    def _evento(self, ahora: datetime, texto: str):
        self.historial.append({"fecha": ahora.strftime(FORMATO_FECHA), "evento": texto})

    def _registrar_visita(self, supervisor: Supervisor, horas: float, ahora: datetime):
        self.visitas_supervision.append({
            "supervisor": {"codigo": supervisor.codigo, "nombre": supervisor.nombre},
            "horas": round(float(horas), 2),
            "fecha": ahora.strftime(FORMATO_FECHA),
        })

    # ---- persistencia -----------------------------------------------------------
    def a_dict(self) -> dict:
        return {
            "codigo": self.codigo,
            "operario": {"dni": self.operario.dni, "nombre": self.operario.nombre},
            "tipo": self.tipo.codigo,
            "ubicacion": self.ubicacion, "peligro": self.peligro,
            "controles": self.controles, "horas_estimadas": self.horas_estimadas,
            "riesgo_inicial": self.riesgo_inicial.a_dict(),
            "riesgo_residual": self.riesgo_residual.a_dict(),
            "fecha_registro": self.fecha_registro.strftime(FORMATO_FECHA),
            "estado": self.estado.nombre,
            "reevaluaciones": self.reevaluaciones, "inspecciones": self.inspecciones,
            "horas_supervision": self.horas_supervision,
            "supervisor": ({"codigo": self.supervisor.codigo, "nombre": self.supervisor.nombre}
                           if self.supervisor else None),
            "visitas_supervision": self.visitas_supervision,
            "fecha_validacion": (self.fecha_validacion.strftime(FORMATO_FECHA)
                                 if self.fecha_validacion else None),
            "observaciones": self.observaciones, "correcciones": self.correcciones,
            "checklist": ({i.codigo: self.checklist_resultado.respuestas[i.codigo]
                           for i in self.checklist_resultado.items}
                          if self.checklist_resultado else None),
            "historial": self.historial,
        }

    @staticmethod
    def desde_dict(d: dict) -> "PermisoPETAR":
        tipo = TipoTrabajoFactory.crear(d["tipo"])
        permiso = PermisoPETAR(
            d["codigo"], Operario(d["operario"]["dni"], d["operario"]["nombre"]), tipo,
            d["ubicacion"], d["peligro"], d["controles"], d["horas_estimadas"],
            EvaluacionRiesgo.desde_dict(d["riesgo_inicial"]),
            EvaluacionRiesgo.desde_dict(d["riesgo_residual"]),
            datetime.strptime(d["fecha_registro"], FORMATO_FECHA))
        permiso.estado = estado_desde_nombre(d["estado"])
        permiso.reevaluaciones = d["reevaluaciones"]
        permiso.inspecciones = d["inspecciones"]
        permiso.horas_supervision = d["horas_supervision"]
        if d["supervisor"]:
            permiso.supervisor = Supervisor(d["supervisor"]["codigo"], d["supervisor"]["nombre"])
        if d["fecha_validacion"]:
            permiso.fecha_validacion = datetime.strptime(d["fecha_validacion"], FORMATO_FECHA)
        visitas = d.get("visitas_supervision")
        if visitas is not None:
            permiso.visitas_supervision = []
            for v in visitas:
                sup = Supervisor(v["supervisor"]["codigo"], v["supervisor"]["nombre"])
                horas_visita = v["horas"]
                if isinstance(horas_visita, bool) or not isinstance(horas_visita, (int, float)) \
                        or horas_visita <= 0:
                    raise DatoInvalidoError("Las horas de visita de supervisión no son válidas.")
                permiso.visitas_supervision.append({
                    "supervisor": {"codigo": sup.codigo, "nombre": sup.nombre},
                    "horas": round(float(horas_visita), 2),
                    "fecha": v.get("fecha"),
                })
        elif permiso.supervisor and permiso.horas_supervision > 0:
            permiso.visitas_supervision = [{
                "supervisor": {
                    "codigo": permiso.supervisor.codigo,
                    "nombre": permiso.supervisor.nombre,
                },
                "horas": round(float(permiso.horas_supervision), 2),
                "fecha": (permiso.fecha_validacion.strftime(FORMATO_FECHA)
                          if permiso.fecha_validacion else None),
            }]
        permiso.observaciones = d["observaciones"]
        permiso.correcciones = d["correcciones"]
        if d["checklist"]:
            items = [i for i in tipo.checklist().items if i.codigo in d["checklist"]]
            permiso.checklist_resultado = ResultadoChecklist(items, dict(d["checklist"]))
        permiso.historial = d["historial"]
        return permiso
