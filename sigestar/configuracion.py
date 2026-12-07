"""Parámetros de negocio del sistema.

Patrón Singleton: existe una única instancia de configuración compartida
por todo el programa, de modo que las reglas (escala, reevaluaciones,
horas máximas) se definan en un solo lugar.
"""


class Configuracion:
    """Singleton con las reglas de negocio configurables."""

    _instancia = None

    def __new__(cls):
        if cls._instancia is None:
            instancia = super().__new__(cls)
            instancia._cargar_valores_por_defecto()
            cls._instancia = instancia
        return cls._instancia

    def _cargar_valores_por_defecto(self) -> None:
        self.escala_minima = 1
        self.escala_maxima = 5
        self.max_reevaluaciones = 2       # intentos de bajar un riesgo residual Intolerable
        self.horas_maximas_permiso = 12.0  # tope de horas por permiso / inspección
        self.tope_bono_mensual = 3000.0    # usado por la estrategia con tope

    @classmethod
    def restablecer(cls) -> "Configuracion":
        """Devuelve los valores por defecto (útil para las pruebas)."""
        instancia = cls()
        instancia._cargar_valores_por_defecto()
        return instancia
