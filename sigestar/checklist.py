"""Checklist de Ayuda Memoria que completa el supervisor en campo."""
from dataclasses import dataclass, field

from .excepciones import DatoInvalidoError


@dataclass(frozen=True)
class ItemChecklist:
    codigo: str
    descripcion: str
    obligatorio: bool = True


@dataclass
class ResultadoChecklist:
    """Resultado de aplicar el checklist: qué ítems se cumplieron y cuáles fallaron."""
    items: list
    respuestas: dict = field(default_factory=dict)

    @property
    def fallidos(self) -> list:
        return [i for i in self.items if i.obligatorio and not self.respuestas[i.codigo]]

    @property
    def cumple(self) -> bool:
        return not self.fallidos


class Checklist:
    """Conjunto de ítems a verificar. Evalúa las respuestas (True = cumple)."""

    def __init__(self, items):
        if not items:
            raise DatoInvalidoError("El checklist debe tener al menos un ítem.")
        self.items = list(items)

    def evaluar(self, respuestas: dict) -> ResultadoChecklist:
        faltantes = [i.codigo for i in self.items if i.codigo not in respuestas]
        if faltantes:
            raise DatoInvalidoError("Faltan respuestas para: " + ", ".join(faltantes))
        for codigo, valor in respuestas.items():
            if not isinstance(valor, bool):
                raise DatoInvalidoError(f"La respuesta de {codigo} debe ser Sí o No.")
        return ResultadoChecklist(self.items, {i.codigo: respuestas[i.codigo] for i in self.items})
