"""Estrategias de cálculo de bono (patrón Strategy).

El servicio de bono recibe una estrategia y le delega el cálculo, por lo que
se puede cambiar la política de liquidación sin tocar el resto del sistema.
"""
from abc import ABC, abstractmethod

from .configuracion import Configuracion


class EstrategiaBono(ABC):
    @abstractmethod
    def importe_permiso(self, permiso) -> float:
        """Importe del bono generado por un permiso validado."""

    def total(self, importes: list) -> float:
        """Total del período a partir de los importes de cada permiso."""
        return round(sum(importes), 2)


class BonoPorTarifaHora(EstrategiaBono):
    """horas de supervisión x tarifa del tipo de trabajo (polimorfismo)."""

    def importe_permiso(self, permiso) -> float:
        return round(permiso.horas_supervision * permiso.tipo.tarifa_hora, 2)


class BonoConTopeMensual(BonoPorTarifaHora):
    """Igual que la anterior, pero el total mensual no supera un tope."""

    def total(self, importes: list) -> float:
        return round(min(sum(importes), Configuracion().tope_bono_mensual), 2)
