# SIGESTAR – Sistema de Gestión y Validación de Supervisión de Trabajos de Alto Riesgo

Trabajo final de **1FIS0275 Fundamentos de Programación 2** (ciclo 2026-2) – Grupo 01.
Empresa: SafeWork Consultores S.A.C. Aplicación de consola en **Python 3** (solo biblioteca estándar).

## Cómo ejecutar
```bash
python main.py            # usa datos/permisos.json (se crea al registrar el primer permiso)
python main.py --demo     # carga 6 permisos de ejemplo en datos/permisos_demo.json
python -m unittest discover -s tests -t . -v      # 72 pruebas unitarias
```
 
## Funcionalidades (menú)
| Opción | Funcionalidad | Tipo |
|---|---|---|
| 1 | Registrar IPERC (riesgo inicial y residual) y solicitud PETAR | Control / Cálculo |
| 2 | Reevaluar el riesgo residual con controles adicionales | Control / Cálculo |
| 3 | Validar en campo con checklist (según el tipo de trabajo) | Control |
| 4 | Subsanar las observaciones de un permiso | Control |
| 5 | Listar permisos | Control |
| 6 | Buscar permiso por código | Control |
| 7 | Calcular el bono mensual de un supervisor | Cálculo |

## Reglas de negocio
* Puntaje = Probabilidad x Severidad (escala 1-5). Niveles: 1-4 Trivial, 5-8 Moderado, 9-16 Importante, 17-25 Intolerable.
* El riesgo residual (después de los controles) no puede superar al inicial.
* Residual Intolerable → `REQUIERE_CONTROLES`: se agregan controles y se reevalúa. Si tras 2 reevaluaciones sigue Intolerable → `BLOQUEADO`.
* Checklist = ítems base + ítems propios del tipo (altura, caliente, espacio confinado). Un ítem obligatorio fallido, o la decisión motivada del supervisor, deja el permiso `OBSERVADO`; al subsanar vuelve a `PENDIENTE` y se reinspecciona.
* Bono = horas de supervisión x tarifa del tipo (Altura S/ 45, Caliente S/ 50, Confinado S/ 60). Solo cuentan permisos `VALIDADO` por ese supervisor, en el mes de su validación final, y se pagan una sola vez.

## Estructura
```
main.py                     punto de entrada
sigestar/
  excepciones.py            jerarquía de excepciones propias
  configuracion.py          Singleton con reglas configurables
  riesgo.py                 EvaluacionRiesgo, NivelRiesgo
  personas.py               Persona -> Operario, Supervisor (herencia)
  tipos_trabajo.py          TipoTrabajo -> Altura, Caliente, Confinado + Factory Method
  checklist.py              Checklist, ItemChecklist, ResultadoChecklist
  estados.py                State: Pendiente, RequiereControles, Observado, Validado, Bloqueado
  permiso.py                PermisoPETAR (entidad principal)
  repositorio.py            Repository con persistencia JSON
  estrategias_bono.py       Strategy: BonoPorTarifaHora, BonoConTopeMensual
  servicios.py              ServicioPermisos, ServicioBono
  menu.py                   MenuConsola
  demo.py                   datos de ejemplo
tests/                      pruebas unitarias (unittest)
```

## Patrones de diseño
Factory Method (tipos de trabajo), State (ciclo de vida del permiso), Strategy (cálculo del bono), Singleton (configuración), Repository (persistencia) y Template Method (armado del checklist).
