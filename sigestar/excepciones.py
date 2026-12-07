"""Jerarquía de excepciones propias del sistema (control de errores de negocio y de datos)."""


class SigestarError(Exception):
    """Excepción base de SIGESTAR. Todas las demás heredan de ella."""


class DatoInvalidoError(SigestarError):
    """Un dato ingresado no cumple el formato o el rango esperado."""


class PermisoNoEncontradoError(SigestarError):
    """No existe un permiso PETAR con el código indicado."""


class PermisoDuplicadoError(SigestarError):
    """Ya existe un permiso PETAR con ese código."""


class TransicionInvalidaError(SigestarError):
    """La operación no está permitida en el estado actual del permiso."""
