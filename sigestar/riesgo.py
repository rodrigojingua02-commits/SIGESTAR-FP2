"""Evaluación de riesgo IPERC: puntaje = Probabilidad x Severidad."""
from dataclasses import dataclass
from enum import Enum

from .configuracion import Configuracion
from .excepciones import DatoInvalidoError


class NivelRiesgo(Enum):
    """Niveles de riesgo según el puntaje (1-4, 5-8, 9-16, 17-25)."""
    TRIVIAL = "TRIVIAL"
    MODERADO = "MODERADO"
    IMPORTANTE = "IMPORTANTE"
    INTOLERABLE = "INTOLERABLE"

    @staticmethod
    def desde_puntaje(puntaje: int) -> "NivelRiesgo":
        if puntaje <= 4:
            return NivelRiesgo.TRIVIAL
        if puntaje <= 8:
            return NivelRiesgo.MODERADO
        if puntaje <= 16:
            return NivelRiesgo.IMPORTANTE
        return NivelRiesgo.INTOLERABLE


def validar_escala(valor, nombre: str) -> int:
    cfg = Configuracion()
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise DatoInvalidoError(f"{nombre} debe ser un número entero.")
    if not cfg.escala_minima <= valor <= cfg.escala_maxima:
        raise DatoInvalidoError(
            f"{nombre} debe estar entre {cfg.escala_minima} y {cfg.escala_maxima}.")
    return valor


@dataclass(frozen=True)
class EvaluacionRiesgo:
    """Evaluación inmutable de un riesgo (se usa para el riesgo inicial y el residual)."""
    probabilidad: int
    severidad: int

    def __post_init__(self):
        validar_escala(self.probabilidad, "La probabilidad")
        validar_escala(self.severidad, "La severidad")

    @property
    def puntaje(self) -> int:
        return self.probabilidad * self.severidad

    @property
    def nivel(self) -> NivelRiesgo:
        return NivelRiesgo.desde_puntaje(self.puntaje)

    def a_dict(self) -> dict:
        return {"probabilidad": self.probabilidad, "severidad": self.severidad}

    @staticmethod
    def desde_dict(datos: dict) -> "EvaluacionRiesgo":
        return EvaluacionRiesgo(datos["probabilidad"], datos["severidad"])
