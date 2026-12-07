"""Jerarquía de tipos de trabajo de alto riesgo.

* Herencia: TrabajoAltura, TrabajoCaliente y EspacioConfinado heredan de TipoTrabajo.
* Polimorfismo: cada tipo define su propia tarifa por hora y sus ítems específicos
  de checklist; el resto del sistema solo usa la interfaz de TipoTrabajo.
* Template Method: TipoTrabajo.checklist() arma el checklist con un esqueleto fijo
  (ítems base + ítems específicos del subtipo).
* Factory Method: TipoTrabajoFactory crea el tipo adecuado sin que el cliente
  conozca las clases concretas.
"""
from abc import ABC, abstractmethod

from .checklist import Checklist, ItemChecklist
from .excepciones import DatoInvalidoError

ITEMS_BASE = (
    ItemChecklist("DOC-01", "Examen Médico Ocupacional (EMO) vigente y apto"),
    ItemChecklist("DOC-02", "Certificados específicos del trabajo vigentes"),
    ItemChecklist("IPE-01", "Peligros reales del área anotados en la matriz IPERC"),
    ItemChecklist("IPE-02", "Controles efectivos aplicados (no solo EPP)"),
    ItemChecklist("FIS-01", "Delimitación perimetral y señalización clara"),
    ItemChecklist("EME-01", "Botiquín, camilla y rutas de evacuación libres"),
    ItemChecklist("EME-02", "Comunicación con la brigada de rescate probada"),
)


class TipoTrabajo(ABC):
    """Clase abstracta de un tipo de trabajo de alto riesgo."""

    @property
    @abstractmethod
    def codigo(self) -> str:
        """Identificador estable (se guarda en el archivo JSON)."""

    @property
    @abstractmethod
    def nombre(self) -> str:
        """Nombre para mostrar."""

    @property
    @abstractmethod
    def tarifa_hora(self) -> float:
        """Tarifa de bono por hora de supervisión (S/)."""

    @abstractmethod
    def items_especificos(self) -> tuple:
        """Ítems de checklist propios de este tipo de trabajo."""

    def checklist(self) -> Checklist:
        """Template Method: ítems base + ítems específicos del subtipo."""
        return Checklist(ITEMS_BASE + tuple(self.items_especificos()))

    def __eq__(self, otro):
        return isinstance(otro, TipoTrabajo) and self.codigo == otro.codigo

    def __hash__(self):
        return hash(self.codigo)

    def __repr__(self):
        return f"<{type(self).__name__} S/{self.tarifa_hora:.2f}/h>"


class TrabajoAltura(TipoTrabajo):
    codigo, nombre, tarifa_hora = "ALTURA", "Trabajo en Altura", 45.0

    def items_especificos(self):
        return (ItemChecklist("ALT-01", "Arnés de cuerpo entero y línea de vida inspeccionados"),
                ItemChecklist("ALT-02", "Puntos de anclaje certificados y accesibles"))


class TrabajoCaliente(TipoTrabajo):
    codigo, nombre, tarifa_hora = "CALIENTE", "Trabajo en Caliente", 50.0

    def items_especificos(self):
        return (ItemChecklist("CAL-01", "Extintor operativo y cercano al punto de trabajo"),
                ItemChecklist("CAL-02", "Área libre de combustibles o protegida con manta ignífuga"))


class EspacioConfinado(TipoTrabajo):
    codigo, nombre, tarifa_hora = "CONFINADO", "Espacio Confinado", 60.0

    def items_especificos(self):
        return (ItemChecklist("CON-01", "Detector de gases calibrado y medición previa realizada"),
                ItemChecklist("CON-02", "Vigía exterior asignado y en posición"),
                ItemChecklist("CON-03", "Ventilación forzada operativa"))


class TipoTrabajoFactory:
    """Factory Method: crea el TipoTrabajo según la opción del menú o el código guardado."""

    _por_opcion = {1: TrabajoAltura, 2: TrabajoCaliente, 3: EspacioConfinado}
    _por_codigo = {c.codigo: c for c in (TrabajoAltura, TrabajoCaliente, EspacioConfinado)}

    @classmethod
    def crear(cls, opcion) -> TipoTrabajo:
        if isinstance(opcion, str) and opcion.strip().upper() in cls._por_codigo:
            return cls._por_codigo[opcion.strip().upper()]()
        try:
            return cls._por_opcion[int(opcion)]()
        except (KeyError, ValueError, TypeError):
            raise DatoInvalidoError(
                "Tipo de trabajo inválido (1=Altura, 2=Caliente, 3=Espacio Confinado).") from None

    @classmethod
    def todos(cls) -> list:
        return [clase() for clase in cls._por_opcion.values()]
