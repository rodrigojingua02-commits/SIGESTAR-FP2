"""Repositorio de permisos (patrón Repository): oculta cómo se guardan los datos."""
import json
import os

from .excepciones import DatoInvalidoError, PermisoDuplicadoError, PermisoNoEncontradoError
from .permiso import PermisoPETAR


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
        clave = (codigo or "").strip().upper()
        try:
            return self._permisos[clave]
        except KeyError:
            raise PermisoNoEncontradoError(
                f"No se encontró un permiso con el código {clave or '(vacío)'}.") from None

    def listar(self, estado: str = None) -> list:
        permisos = sorted(self._permisos.values(), key=lambda p: p.codigo)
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
        carpeta = os.path.dirname(self.ruta)
        if carpeta:
            os.makedirs(carpeta, exist_ok=True)
        with open(self.ruta, "w", encoding="utf-8") as f:
            json.dump([p.a_dict() for p in self.listar()], f, ensure_ascii=False, indent=2)

    def cargar(self) -> None:
        try:
            with open(self.ruta, encoding="utf-8") as f:
                datos = json.load(f)
            self._permisos = {d["codigo"]: PermisoPETAR.desde_dict(d) for d in datos}
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as error:
            raise DatoInvalidoError(
                f"El archivo de datos {self.ruta} está dañado: {error}") from error
