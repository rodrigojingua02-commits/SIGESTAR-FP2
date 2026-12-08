"""Personas del sistema. Operario y Supervisor heredan de Persona."""
import re

from .excepciones import DatoInvalidoError


def validar_dni(valor) -> str:
    if not isinstance(valor, str):
        raise DatoInvalidoError("El DNI debe tener exactamente 8 dígitos.")
    valor = valor.strip()
    if not re.fullmatch(r"\d{8}", valor):
        raise DatoInvalidoError("El DNI debe tener exactamente 8 dígitos.")
    return valor


def validar_codigo_supervisor(valor) -> str:
    if not isinstance(valor, str):
        raise DatoInvalidoError("El código del supervisor debe tener el formato SST-014.")
    valor = valor.strip().upper()
    if not re.fullmatch(r"SST-\d{3}", valor):
        raise DatoInvalidoError("El código del supervisor debe tener el formato SST-014.")
    return valor


def validar_nombre(valor) -> str:
    if not isinstance(valor, str):
        raise DatoInvalidoError("El nombre debe tener al menos 3 letras (sin números).")
    valor = valor.strip()
    letras = sum(1 for c in valor if c.isalpha())
    if letras < 3 or not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]+", valor):
        raise DatoInvalidoError("El nombre debe tener al menos 3 letras (sin números).")
    return valor


class Persona:
    """Clase base: toda persona tiene un nombre y se describe a sí misma."""

    def __init__(self, nombre: str):
        self.nombre = validar_nombre(nombre)

    @property
    def identificador(self) -> str:
        raise NotImplementedError

    def descripcion(self) -> str:
        return f"{self.nombre} ({self.identificador})"


class Operario(Persona):
    """Operario ejecutante identificado por su DNI (8 dígitos)."""

    def __init__(self, dni: str, nombre: str):
        super().__init__(nombre)
        self.dni = validar_dni(dni)

    @property
    def identificador(self) -> str:
        return f"DNI: {self.dni}"


class Supervisor(Persona):
    """Supervisor SST identificado por un código SST-###."""

    def __init__(self, codigo: str, nombre: str):
        super().__init__(nombre)
        self.codigo = validar_codigo_supervisor(codigo)

    @property
    def identificador(self) -> str:
        return self.codigo
