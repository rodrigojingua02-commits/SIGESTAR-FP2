"""Casos de uso del sistema: coordinan el repositorio, el modelo y las estrategias."""
import re
from dataclasses import dataclass, field
from datetime import datetime

from .checklist import Checklist
from .estados import Pendiente
from .excepciones import DatoInvalidoError, TransicionInvalidaError
from .estrategias_bono import BonoPorTarifaHora, EstrategiaBono
from .permiso import PermisoPETAR
from .personas import Operario, Supervisor, validar_codigo_supervisor
from .repositorio import RepositorioPermisos
from .riesgo import EvaluacionRiesgo
from .tipos_trabajo import TipoTrabajoFactory


class ServicioPermisos:
    """Registro, reevaluación, validación en campo, subsanación, búsqueda y listado."""

    def __init__(self, repositorio: RepositorioPermisos, reloj=datetime.now):
        self.repo = repositorio
        self._reloj = reloj

    def registrar(self, dni, nombre_operario, tipo_opcion, ubicacion, peligro, controles,
                  horas_estimadas, prob_inicial, sev_inicial, prob_residual, sev_residual,
                  codigo: str = None) -> PermisoPETAR:
        operario = Operario(dni, nombre_operario)
        tipo = TipoTrabajoFactory.crear(tipo_opcion)
        inicial = EvaluacionRiesgo(prob_inicial, sev_inicial)
        residual = EvaluacionRiesgo(prob_residual, sev_residual)
        permiso = PermisoPETAR(codigo or self.repo.siguiente_codigo(), operario, tipo,
                               ubicacion, peligro, controles, horas_estimadas,
                               inicial, residual, self._reloj())
        self.repo.agregar(permiso)
        self.repo.guardar()
        return permiso

    def reevaluar(self, codigo, controles_adicionales, prob, sev) -> PermisoPETAR:
        permiso = self.repo.obtener(codigo)
        permiso.reevaluar(controles_adicionales, EvaluacionRiesgo(prob, sev), self._reloj())
        self.repo.guardar()
        return permiso

    def checklist_de(self, codigo) -> Checklist:
        """Checklist que corresponde al tipo de trabajo del permiso (solo si está PENDIENTE)."""
        permiso = self.repo.obtener(codigo)
        if not isinstance(permiso.estado, Pendiente):
            raise TransicionInvalidaError(
                f"El permiso {permiso.codigo} está {permiso.estado.nombre}: "
                f"{permiso.estado.descripcion}")
        return permiso.tipo.checklist()

    def inspeccionar(self, codigo, respuestas: dict, codigo_supervisor, nombre_supervisor,
                     horas, forzar_observacion=False, motivo="") -> PermisoPETAR:
        permiso = self.repo.obtener(codigo)
        supervisor = Supervisor(codigo_supervisor, nombre_supervisor)
        resultado = permiso.tipo.checklist().evaluar(respuestas)
        permiso.inspeccionar(resultado, supervisor, horas, self._reloj(),
                             forzar_observacion, motivo)
        self.repo.guardar()
        return permiso

    def subsanar(self, codigo, acciones) -> PermisoPETAR:
        permiso = self.repo.obtener(codigo)
        permiso.subsanar(acciones, self._reloj())
        self.repo.guardar()
        return permiso

    def buscar(self, codigo) -> PermisoPETAR:
        return self.repo.obtener(codigo)

    def listar(self, estado=None) -> list:
        return self.repo.listar(estado)

    def resumen_estados(self) -> dict:
        resumen = {}
        for p in self.repo.listar():
            resumen[p.estado.nombre] = resumen.get(p.estado.nombre, 0) + 1
        return resumen


@dataclass
class LineaBono:
    codigo: str
    tipo: str
    horas: float
    tarifa: float
    importe: float


@dataclass
class ResultadoBono:
    codigo_supervisor: str
    periodo: str
    lineas: list = field(default_factory=list)
    total_horas: float = 0.0
    total: float = 0.0


class _VistaPermisoSupervisor:
    """Vista liviana de un permiso con las horas inspeccionadas por un supervisor."""

    def __init__(self, permiso: PermisoPETAR, horas_supervision: float):
        self._permiso = permiso
        self.horas_supervision = horas_supervision

    def __getattr__(self, nombre):
        return getattr(self._permiso, nombre)


class ServicioBono:
    """Liquida el bono mensual de un supervisor.

    Reglas: solo cuentan permisos VALIDADOS cuya fecha de validación cae en el
    período (YYYY-MM). Un permiso se paga una sola vez, en el mes de su
    validación final, pagando a cada supervisor únicamente las horas que
    realmente inspeccionó en sus visitas (incluidas las que lo observaron).
    """

    def __init__(self, repositorio: RepositorioPermisos, estrategia: EstrategiaBono = None):
        self.repo = repositorio
        self.estrategia = estrategia or BonoPorTarifaHora()

    def calcular(self, codigo_supervisor: str, periodo: str) -> ResultadoBono:
        codigo = validar_codigo_supervisor(codigo_supervisor)
        if not isinstance(periodo, str) or not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", periodo.strip()):
            raise DatoInvalidoError("El período debe tener el formato AAAA-MM (ej. 2026-11).")
        periodo = periodo.strip()
        resultado = ResultadoBono(codigo, periodo)
        importes = []
        for p in self.repo.listar("VALIDADO"):
            if not p.fecha_validacion or p.fecha_validacion.strftime("%Y-%m") != periodo:
                continue
            horas = p.horas_de_supervisor(codigo)
            if horas <= 0:
                continue
            permiso_calculo = (p if horas == p.horas_supervision
                               else _VistaPermisoSupervisor(p, horas))
            importe = self.estrategia.importe_permiso(permiso_calculo)
            importes.append(importe)
            resultado.lineas.append(LineaBono(p.codigo, p.tipo.nombre, horas,
                                              p.tipo.tarifa_hora, importe))
        resultado.total_horas = round(sum(l.horas for l in resultado.lineas), 2)
        resultado.total = self.estrategia.total(importes)
        return resultado
