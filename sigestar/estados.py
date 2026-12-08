"""Estados del permiso PETAR (patrón State).

Cada estado decide qué operaciones acepta y a qué estado pasa el permiso.
Las operaciones no permitidas lanzan TransicionInvalidaError, de modo que
las reglas del ciclo de vida están en un solo lugar y no en cadenas de if.

PENDIENTE ──inspeccionar──► VALIDADO
    │  ▲                       (final)
    │  └──subsanar── OBSERVADO ◄─┘ (checklist con fallas o decisión del supervisor)
REQUIERE_CONTROLES ──reevaluar──► PENDIENTE | BLOQUEADO (final)
"""
from .configuracion import Configuracion
from .excepciones import DatoInvalidoError, TransicionInvalidaError
from .riesgo import NivelRiesgo


class EstadoPermiso:
    """Estado base: por defecto ninguna operación es válida."""
    nombre = "?"
    descripcion = ""

    def reevaluar(self, permiso, controles_adicionales, evaluacion, ahora):
        raise TransicionInvalidaError(
            f"No se puede reevaluar el riesgo: el permiso está {self.nombre}. {self.descripcion}")

    def inspeccionar(self, permiso, resultado, supervisor, horas, forzar_observacion,
                     motivo, ahora):
        raise TransicionInvalidaError(
            f"No se puede validar en campo: el permiso está {self.nombre}. {self.descripcion}")

    def subsanar(self, permiso, acciones, ahora):
        raise TransicionInvalidaError(
            f"No hay observaciones que subsanar: el permiso está {self.nombre}.")

    def __repr__(self):
        return f"<Estado {self.nombre}>"


def _lista_no_vacia(textos, nombre: str) -> list:
    limpios = [t.strip() for t in (textos or []) if isinstance(t, str) and t.strip()]
    if not limpios:
        raise DatoInvalidoError(f"Debe indicar al menos {nombre}.")
    return limpios


class Pendiente(EstadoPermiso):
    nombre = "PENDIENTE"
    descripcion = "Espera la inspección del supervisor."

    def inspeccionar(self, permiso, resultado, supervisor, horas, forzar_observacion,
                     motivo, ahora):
        cfg = Configuracion()
        if isinstance(horas, bool) or not isinstance(horas, (int, float)) \
                or not 0 < horas <= cfg.horas_maximas_permiso:
            raise DatoInvalidoError(
                f"Las horas de supervisión deben ser mayores que 0 y de hasta "
                f"{cfg.horas_maximas_permiso:g}.")
        if motivo is not None and not isinstance(motivo, str):
            raise DatoInvalidoError("Para observar un permiso debe registrar el motivo.")
        motivo = (motivo or "").strip()
        if forzar_observacion and len(motivo) < 5:
            raise DatoInvalidoError("Para observar un permiso debe registrar el motivo.")
        permiso.horas_supervision = round(permiso.horas_supervision + horas, 2)
        permiso.inspecciones += 1
        permiso.supervisor = supervisor
        permiso._registrar_visita(supervisor, horas, ahora)
        permiso.checklist_resultado = resultado
        if not resultado.cumple:
            permiso.observaciones = [f"{i.codigo}: {i.descripcion}" for i in resultado.fallidos]
            permiso._cambiar_estado(Observado(), ahora,
                                    f"Observado por checklist ({supervisor.codigo})")
        elif forzar_observacion:
            permiso.observaciones = [f"Decisión del supervisor: {motivo}"]
            permiso._cambiar_estado(Observado(), ahora,
                                    f"Observado por decisión del supervisor {supervisor.codigo}")
        else:
            permiso.observaciones = []
            permiso.fecha_validacion = ahora
            permiso._cambiar_estado(Validado(), ahora, f"Validado por {supervisor.codigo}")


class RequiereControles(EstadoPermiso):
    nombre = "REQUIERE_CONTROLES"
    descripcion = "El riesgo residual sigue siendo Intolerable; faltan controles adicionales."

    def reevaluar(self, permiso, controles_adicionales, evaluacion, ahora):
        cfg = Configuracion()
        nuevos = _lista_no_vacia(controles_adicionales, "un control adicional")
        if evaluacion.puntaje > permiso.riesgo_residual.puntaje:
            raise DatoInvalidoError(
                "La nueva evaluación no puede superar al riesgo residual vigente "
                f"({permiso.riesgo_residual.puntaje} pts).")
        permiso.controles.extend(nuevos)
        permiso.riesgo_residual = evaluacion
        permiso.reevaluaciones += 1
        if evaluacion.nivel is not NivelRiesgo.INTOLERABLE:
            permiso._cambiar_estado(
                Pendiente(), ahora,
                f"Riesgo residual reducido a {evaluacion.nivel.value} ({evaluacion.puntaje} pts)")
        elif permiso.reevaluaciones >= cfg.max_reevaluaciones:
            permiso._cambiar_estado(
                Bloqueado(), ahora,
                f"Bloqueado: sigue Intolerable tras {permiso.reevaluaciones} reevaluaciones")
        else:
            permiso._evento(ahora, f"Reevaluación {permiso.reevaluaciones}: "
                                   f"sigue Intolerable ({evaluacion.puntaje} pts)")


class Observado(EstadoPermiso):
    nombre = "OBSERVADO"
    descripcion = "Tiene observaciones por subsanar."

    def subsanar(self, permiso, acciones, ahora):
        acciones = _lista_no_vacia(acciones, "una acción correctiva")
        permiso.correcciones.extend(acciones)
        permiso.observaciones = []
        permiso._cambiar_estado(Pendiente(), ahora, "Observaciones subsanadas; vuelve a inspección")


class Validado(EstadoPermiso):
    nombre = "VALIDADO"
    descripcion = "Ya fue aprobado y no admite cambios."


class Bloqueado(EstadoPermiso):
    nombre = "BLOQUEADO"
    descripcion = "El riesgo no se pudo reducir; el trabajo debe rediseñarse y registrarse de nuevo."


ESTADOS = {e.nombre: e for e in (Pendiente, RequiereControles, Observado, Validado, Bloqueado)}


def estado_desde_nombre(nombre: str) -> EstadoPermiso:
    try:
        return ESTADOS[nombre]()
    except KeyError:
        raise DatoInvalidoError(f"Estado desconocido: {nombre}") from None
