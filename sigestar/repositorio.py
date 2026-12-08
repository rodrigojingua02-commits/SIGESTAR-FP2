"""Repositorio de permisos (patrón Repository): oculta cómo se guardan los datos."""
import json
import os
import tempfile

from .excepciones import (DatoInvalidoError, PermisoDuplicadoError, PermisoNoEncontradoError,
                          SigestarError)
from .permiso import PermisoPETAR


def _clave_codigo(codigo: str) -> tuple:
    prefijo, _, numero = codigo.partition("-")
    return (prefijo, int(numero)) if numero.isdigit() else (codigo, 0)


class RepositorioPermisos:
    """Colección de permisos en memoria con persistencia opcional en un archivo JSON."""

    def __init__(self, ruta: str = None):
        self._permisos = {}
        self.ruta = ruta
        if ruta and os.path.exists(ruta):
            self.cargar()

    def agregar(self, permiso: PermisoPETAR) -> None:
        if permiso.codigo in self._permisos:
            raise PermisoDuplicadoError(f"Ya existe el permiso {permiso.codigo}.")
        self._permisos[permiso.codigo] = permiso

    def obtener(self, codigo: str) -> PermisoPETAR:
        if codigo is not None and not isinstance(codigo, str):
            raise DatoInvalidoError("El código del permiso debe ser un texto.")
        clave = (codigo or "").strip().upper()
        try:
            return self._permisos[clave]
        except KeyError:
            raise PermisoNoEncontradoError(
                f"No se encontró un permiso con el código {clave or '(vacío)'}.") from None

    def listar(self, estado: str = None) -> list:
        permisos = sorted(self._permisos.values(), key=lambda p: _clave_codigo(p.codigo))
        if estado:
            permisos = [p for p in permisos if p.estado.nombre == estado]
        return permisos

    def siguiente_codigo(self) -> str:
        numeros = [int(c.split("-")[1]) for c in self._permisos]
        return f"P-{(max(numeros) + 1) if numeros else 1:03d}"

    def __len__(self):
        return len(self._permisos)

    # ---- persistencia -------------------------------------------------------
    def guardar(self) -> None:
        if not self.ruta:
            return
        ruta_temporal = None
        try:
            carpeta = os.path.dirname(os.path.abspath(self.ruta))
            os.makedirs(carpeta, exist_ok=True)
            datos = [p.a_dict() for p in self.listar()]
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", dir=carpeta,
                prefix=".permisos_", suffix=".tmp", delete=False,
            ) as f:
                ruta_temporal = f.name
                json.dump(datos, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(ruta_temporal, self.ruta)
            ruta_temporal = None
        except OSError as error:
            raise SigestarError(
                f"No se pudo guardar el archivo de datos {self.ruta}: {error}") from error
        finally:
            if ruta_temporal and os.path.exists(ruta_temporal):
                try:
                    os.remove(ruta_temporal)
                except OSError:
                    pass

    def cargar(self) -> None:
        try:
            with open(self.ruta, encoding="utf-8") as f:
                datos = json.load(f)
            self._permisos = {d["codigo"]: PermisoPETAR.desde_dict(d) for d in datos}
        except OSError as error:
            raise SigestarError(
                f"No se pudo leer el archivo de datos {self.ruta}: {error}") from error
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise DatoInvalidoError(
                f"El archivo de datos {self.ruta} está dañado: {error}") from error
