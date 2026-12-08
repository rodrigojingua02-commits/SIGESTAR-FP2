"""Menú de consola de SIGESTAR (capa de presentación)."""
from datetime import datetime

from .configuracion import Configuracion
from .excepciones import DatoInvalidoError, SigestarError
from .personas import validar_codigo_supervisor, validar_dni, validar_nombre
from .riesgo import validar_escala
from .servicios import ServicioBono, ServicioPermisos
from .tipos_trabajo import TipoTrabajoFactory

LINEA = "=" * 68
GUIONES = "-" * 68


def _entero(texto: str) -> int:
    try:
        return int(texto.strip())
    except ValueError:
        raise DatoInvalidoError("Ingrese un número entero válido.") from None


def _decimal(texto: str) -> float:
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError:
        raise DatoInvalidoError("Ingrese un número válido (ej. 4 o 2.5).") from None


class MenuConsola:
    """Interfaz de consola. Recibe las funciones de entrada/salida para poder probarla."""

    def __init__(self, servicio: ServicioPermisos, bono: ServicioBono, entrada=input, salida=print):
        self.servicio = servicio
        self.bono = bono
        self._entrada = entrada
        self._salida = salida
        self._opciones = {
            "1": self.registrar_permiso, "2": self.reevaluar_riesgo,
            "3": self.validar_en_campo, "4": self.subsanar_observaciones,
            "5": self.listar_permisos, "6": self.buscar_permiso,
            "7": self.calcular_bono,
        }

    # ---- utilidades de entrada ---------------------------------------------
    def _pedir(self, etiqueta: str, validador=lambda t: t.strip(), ancho: int = 42):
        """Repite la pregunta hasta que el dato sea válido (control de excepciones)."""
        while True:
            texto = self._entrada(f"{etiqueta:<{ancho}}: ")
            try:
                return validador(texto)
            except (DatoInvalidoError, ValueError) as error:
                self._salida(f"ERROR: {error} Intente nuevamente.")

    def _pedir_escala(self, etiqueta: str) -> int:
        return self._pedir(etiqueta, lambda t: validar_escala(_entero(t), "El valor"))

    def _pedir_lista(self, etiqueta: str, minimo: int = 1) -> list:
        items = []
        while True:
            texto = self._entrada(f"{etiqueta} (Enter para terminar): ").strip()
            if texto:
                items.append(texto)
            elif len(items) >= minimo:
                return items
            else:
                self._salida(f"ERROR: Debe ingresar al menos {minimo}.")

    def _si_no(self, pregunta: str) -> bool:
        while True:
            r = self._entrada(f"{pregunta} (S/N): ").strip().upper()
            if r in ("S", "SI", "SÍ"):
                return True
            if r in ("N", "NO"):
                return False
            self._salida("ERROR: Responda S o N.")

    # ---- ciclo principal -----------------------------------------------------
    def mostrar_menu(self):
        s = self._salida
        s(LINEA)
        s("                     SAFEWORK CONSULTORES S.A.C.")
        s("      SISTEMA DE GESTION DE TRABAJOS DE ALTO RIESGO (SIGESTAR)")
        s(LINEA)
        s("  1. Registrar nuevo IPERC y Solicitud PETAR")
        s("  2. Reevaluar riesgo residual (controles adicionales)")
        s("  3. Validar PETAR en campo (Checklist Ayuda Memoria)")
        s("  4. Subsanar observaciones de un PETAR")
        s("  5. Listar permisos PETAR registrados")
        s("  6. Buscar permiso PETAR por codigo")
        s("  7. Calcular bono de riesgo del supervisor")
        s("  0. Salir")
        s(GUIONES)

    def ejecutar(self):
        while True:
            self.mostrar_menu()
            try:
                opcion = self._entrada("Seleccione una opcion: ").strip()
            except EOFError:
                opcion = "0"
            except KeyboardInterrupt:
                self._salida("\nEjecución interrumpida. Los datos quedaron guardados.")
                return
            if opcion == "0":
                self._salida("Hasta luego. Los datos quedaron guardados.")
                return
            accion = self._opciones.get(opcion)
            if accion is None:
                self._salida("ERROR: Opcion no valida. Elija un numero del 0 al 7.")
                continue
            try:
                accion()
            except SigestarError as error:     # errores de negocio no previstos en el flujo
                self._salida(f"ERROR: {error}")
            except EOFError:
                self._salida("Entrada finalizada.")
                return
            except KeyboardInterrupt:
                self._salida("\nOperación interrumpida. Los datos guardados se conservan.")
                return
            self._salida("")

    # ---- opciones -----------------------------------------------------------------
    def registrar_permiso(self):
        s = self._salida
        s("--- REGISTRAR NUEVO IPERC Y SOLICITUD PETAR ---")
        dni = self._pedir("DNI del operario responsable", validar_dni)
        nombre = self._pedir("Nombre del operario", validar_nombre)
        tipo = self._pedir("Tipo (1=Altura, 2=Caliente, 3=Esp. Conf.)",
                           lambda t: TipoTrabajoFactory.crear(t).codigo)
        ubicacion = self._pedir("Ubicacion de la labor", lambda t: _min(t, 3, "La ubicacion"))
        peligro = self._pedir("Peligro identificado", lambda t: _min(t, 3, "El peligro"))
        horas = self._pedir("Horas estimadas de exposicion", self._validar_horas)
        s("Riesgo INICIAL (sin controles):")
        p0 = self._pedir_escala("  Probabilidad (1-5)")
        s0 = self._pedir_escala("  Severidad (1-5)")
        controles = self._pedir_lista("Medida de control")
        s("Riesgo RESIDUAL (con los controles aplicados):")
        p1 = self._pedir_escala("  Probabilidad (1-5)")
        s1 = self._pedir_escala("  Severidad (1-5)")
        try:
            permiso = self.servicio.registrar(dni, nombre, tipo, ubicacion, peligro, controles,
                                              horas, p0, s0, p1, s1)
        except DatoInvalidoError as error:
            s(f"ERROR: {error}")
            return
        ini, res = permiso.riesgo_inicial, permiso.riesgo_residual
        s(GUIONES)
        s(f"Riesgo inicial : {ini.puntaje} pts -> {ini.nivel.value}")
        s(f"Riesgo residual: {res.puntaje} pts -> {res.nivel.value}")
        s(f">> Solicitud PETAR {permiso.codigo} creada en estado: {permiso.estado.nombre}.")
        if permiso.estado.nombre == "REQUIERE_CONTROLES":
            s("   El riesgo residual es Intolerable: agregue controles adicionales (opcion 2).")

    def reevaluar_riesgo(self):
        s = self._salida
        s("--- REEVALUAR RIESGO RESIDUAL ---")
        codigo = self._pedir("Codigo del PETAR")
        permiso = self.servicio.buscar(codigo)
        s(f"{permiso.codigo} | {permiso.tipo.nombre} | residual vigente: "
          f"{permiso.riesgo_residual.puntaje} pts ({permiso.nivel_residual.value}) | "
          f"estado: {permiso.estado.nombre}")
        if permiso.estado.nombre != "REQUIERE_CONTROLES":
            s("ERROR: Solo se reevalua un permiso en estado REQUIERE_CONTROLES.")
            return
        controles = self._pedir_lista("Control adicional")
        p = self._pedir_escala("  Nueva probabilidad (1-5)")
        sev = self._pedir_escala("  Nueva severidad (1-5)")
        try:
            permiso = self.servicio.reevaluar(codigo, controles, p, sev)
        except SigestarError as error:
            s(f"ERROR: {error}")
            return
        s(f">> Nuevo riesgo residual: {permiso.riesgo_residual.puntaje} pts "
          f"({permiso.nivel_residual.value}). Estado: {permiso.estado.nombre}.")

    def validar_en_campo(self):
        s = self._salida
        s("--- VALIDACION EN CAMPO CON CHECKLIST DE AYUDA MEMORIA ---")
        codigo = self._pedir("Codigo del PETAR a inspeccionar")
        try:
            checklist = self.servicio.checklist_de(codigo)
        except SigestarError as error:
            s(f"ERROR: {error}")
            return
        permiso = self.servicio.buscar(codigo)
        sup_codigo = self._pedir("Codigo del supervisor (SST-###)", validar_codigo_supervisor)
        sup_nombre = self._pedir("Nombre del supervisor", validar_nombre)
        horas = self._pedir("Horas de supervision en esta visita", self._validar_horas)
        s(f"Checklist para {permiso.tipo.nombre} ({len(checklist.items)} items). Responda S/N:")
        respuestas = {}
        for item in checklist.items:
            respuestas[item.codigo] = self._si_no(f"  [{item.codigo}] {item.descripcion}")
        forzar, motivo = False, ""
        if all(respuestas.values()):
            forzar = self._si_no("Checklist completo. Desea observar el permiso de todas formas")
            if forzar:
                motivo = self._pedir("Motivo de la observacion", lambda t: _min(t, 5, "El motivo"))
        try:
            permiso = self.servicio.inspeccionar(codigo, respuestas, sup_codigo, sup_nombre,
                                                 horas, forzar, motivo)
        except SigestarError as error:
            s(f"ERROR: {error}")
            return
        s(GUIONES)
        if permiso.esta_validado:
            s(f">> PETAR {permiso.codigo} VALIDADO por {sup_codigo} "
              f"({permiso.fecha_validacion:%d/%m/%Y %H:%M}).")
        else:
            s(f">> PETAR {permiso.codigo} OBSERVADO. Observaciones:")
            for obs in permiso.observaciones:
                s(f"   - {obs}")
            s("   Use la opcion 4 para subsanarlas.")

    def subsanar_observaciones(self):
        s = self._salida
        s("--- SUBSANAR OBSERVACIONES DE UN PETAR ---")
        codigo = self._pedir("Codigo del PETAR")
        permiso = self.servicio.buscar(codigo)
        if permiso.estado.nombre != "OBSERVADO":
            s(f"ERROR: El permiso esta {permiso.estado.nombre}; solo se subsana un permiso OBSERVADO.")
            return
        s("Observaciones pendientes:")
        for obs in permiso.observaciones:
            s(f"   - {obs}")
        acciones = self._pedir_lista("Accion correctiva realizada")
        permiso = self.servicio.subsanar(codigo, acciones)
        s(f">> {permiso.codigo} vuelve a estado {permiso.estado.nombre} para nueva inspeccion.")

    def listar_permisos(self):
        s = self._salida
        permisos = self.servicio.listar()
        s("--- LISTADO GENERAL DE PERMISOS PETAR ---")
        s(f"{'CODIGO':<9}{'TIPO TRABAJO':<20}{'RIESGO RESIDUAL':<17}{'ESTADO':<20}SUPERVISOR")
        s(GUIONES)
        for p in permisos:
            sup = p.supervisor.codigo if p.supervisor else "-"
            s(f"{p.codigo:<9}{p.tipo.nombre:<20}{p.nivel_residual.value:<17}"
              f"{p.estado.nombre:<20}{sup}")
        s(GUIONES)
        resumen = self.servicio.resumen_estados()
        detalle = " | ".join(f"{n} {e}" for e, n in sorted(resumen.items()))
        s(f"Total de registros: {len(permisos)}" + (f" ({detalle})" if detalle else ""))

    def buscar_permiso(self):
        s = self._salida
        s("--- BUSCAR PERMISO PETAR POR CODIGO ---")
        codigo = self._pedir("Ingrese codigo del PETAR a buscar")
        try:
            p = self.servicio.buscar(codigo)
        except SigestarError as error:
            s(f"ERROR: {error}")
            return
        s(GUIONES)
        s(f"Codigo      : {p.codigo} | Tipo: {p.tipo.nombre} ({p.horas_estimadas:g} hrs estimadas)")
        s(f"Operario    : {p.operario.descripcion()}")
        s(f"Ubicacion   : {p.ubicacion}")
        s(f"Peligro     : {p.peligro}")
        s(f"Controles   : {'; '.join(p.controles)}")
        s(f"Riesgo      : inicial {p.riesgo_inicial.puntaje} pts ({p.riesgo_inicial.nivel.value}) -> "
          f"residual {p.riesgo_residual.puntaje} pts ({p.nivel_residual.value})")
        s(f"Estado      : {p.estado.nombre}"
          + (f" (Sup. {p.supervisor.codigo})" if p.supervisor else ""))
        for obs in p.observaciones:
            s(f"Observacion : {obs}")
        s("Historial   :")
        for h in p.historial:
            s(f"   {h['fecha'].replace('T', ' ')}  {h['evento']}")

    def calcular_bono(self):
        s = self._salida
        s("--- CALCULO DE BONO DE RIESGO POR SUPERVISION ---")
        codigo = self._pedir("Codigo del supervisor (SST-###)", validar_codigo_supervisor)
        por_defecto = datetime.now().strftime("%Y-%m")
        periodo = self._pedir(f"Periodo AAAA-MM [{por_defecto}]",
                              lambda t: (t.strip() or por_defecto))
        r = self.bono.calcular(codigo, periodo)
        s(GUIONES)
        if not r.lineas:
            s(f"El supervisor {r.codigo_supervisor} no tiene permisos VALIDADOS en {r.periodo}.")
            return
        s(f"Permisos VALIDADOS por {r.codigo_supervisor} en {r.periodo}:")
        for l in r.lineas:
            s(f"- {l.codigo} | {l.tipo:<19} | {l.horas:g} hrs x S/ {l.tarifa:.2f} = S/ {l.importe:.2f}")
        s(GUIONES)
        s(f"TOTAL HORAS SUPERVISADAS            : {r.total_horas:.1f} hrs")
        s(f"TOTAL BONO A LIQUIDAR (POLIMORFICO) : S/ {r.total:.2f}")

    # ---- validadores ----------------------------------------------------------------
    @staticmethod
    def _validar_horas(texto: str) -> float:
        horas = _decimal(texto)
        maximo = Configuracion().horas_maximas_permiso
        if not 0 < horas <= maximo:
            raise DatoInvalidoError(f"Las horas deben ser mayores que 0 y de hasta {maximo:g}.")
        return horas


def _min(texto: str, minimo: int, nombre: str) -> str:
    texto = texto.strip()
    if len(texto) < minimo:
        raise DatoInvalidoError(f"{nombre} debe tener al menos {minimo} caracteres.")
    return texto
