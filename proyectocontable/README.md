# Proyecto Contable

## Propósito

Diseñar y desarrollar paso a paso un sistema contable en Python para registrar
compras, ventas, tesorería y nómina, con un núcleo de contabilidad de partida
doble. Las operaciones que se contabilicen en los módulos operativos generarán
asientos vinculados a su documento de origen.

La primera empresa a considerar presta servicios. El sistema será multiempresa
y su catálogo contable debe admitir también cuentas de inventario y de costo de
ventas, para empresas u operaciones que las requieran.

Este documento describe una propuesta inicial, no una certificación de
cumplimiento fiscal.

## Primera versión ejecutable

La base inicial es una aplicación Django con PostgreSQL, administrable desde
`/admin/`. Incluye empresas, catálogo de cuentas, períodos y asientos manuales
con validación antes de contabilizar, y reportes financieros del mayor
contabilizado. Es un prototipo del núcleo contable; los módulos operativos de
compras, ventas, inventario, tesorería y nómina todavía no están implementados.

### Requisitos

- Python 3.10 o posterior.
- Docker con Docker Compose, o una instancia PostgreSQL accesible.

### Ejecutar localmente

```bash
cp .env.example .env
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
docker compose up -d db
set -a; . ./.env; set +a
.venv/bin/python manage.py migrate
.venv/bin/python manage.py create_demo_data
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py runserver
```

Abre `http://127.0.0.1:8000/admin/`, inicia sesión y crea o revisa empresas,
cuentas, períodos y asientos. Selecciona la empresa activa en el selector de la
parte superior; las listas, formularios y reportes quedan limitados a esa
empresa. No se pueden registrar operaciones hasta seleccionar una empresa. El
menú principal incluye Estado de situación financiera, Estado de resultados,
Balance de comprobación, Libro diario y Libro mayor. Los reportes piden el
período y, para el libro mayor, también la cuenta. Para contabilizar un asiento,
selecciónalo en la lista y ejecuta la acción **Contabilizar asientos
seleccionados**. Un asiento requiere al menos dos líneas, estar balanceado,
usar cuentas de la empresa activa y pertenecer a un período abierto. Los
reportes incluyen solo asientos contabilizados.

Para ejecutar las pruebas con SQLite en vez de PostgreSQL:

```bash
DB_ENGINE=sqlite .venv/bin/python manage.py test
```

Para preparar una base SQLite local y cargar los datos demo sin Docker, ejecuta
`DB_ENGINE=sqlite .venv/bin/python manage.py migrate` y luego
`DB_ENGINE=sqlite .venv/bin/python manage.py create_demo_data`.

La contraseña del ejemplo de PostgreSQL es solo para desarrollo local; debe
cambiarse antes de exponer el servicio. La aplicación aún no está lista para
producción ni certifica cumplimiento SENIAT.

## Propuesta técnica inicial

- **Backend:** Python con Django.
- **Base de datos:** PostgreSQL.
- **Estructura:** monolito modular al inicio, con límites claros entre
  contabilidad, compras, ventas, inventario, tesorería y nómina.
- **Multiempresa:** cada operación, período, cuenta y asiento pertenece a una
  empresa. La información y los reportes se consultan dentro del contexto de
  esa empresa.
- **Interfaz:** se decidirá antes de implementarla; Django puede servir para
  una interfaz web inicial.

## Módulos

1. **Contabilidad:** empresas, períodos, catálogo de cuentas por empresa,
   asientos, mayores, balances y cierres.
2. **Compras:** proveedores, documentos, impuestos, retenciones y pagos.
3. **Ventas:** clientes, documentos, impuestos, retenciones y cobros.
4. **Inventario (pendiente):** artículos inventariables, existencias y
   movimientos de entrada, salida y ajuste. Las compras y ventas de artículos
   se integrarán con este módulo.
5. **Tesorería:** bancos, caja, transferencias y conciliaciones.
6. **Nómina:** empleados, conceptos, cálculos y pagos.
7. **Auditoría:** usuario, fecha y cambios relevantes de cada operación.

## Reglas del núcleo contable

- Todo asiento contabilizado debe tener al menos dos líneas y el total del
  debe debe ser igual al total del haber.
- Cada línea referencia una cuenta del catálogo y una moneda.
- Cada cuenta y asiento pertenece a una empresa; no se mezclan cuentas ni
  movimientos entre empresas.
- El catálogo de cada empresa podrá partir de una plantilla configurable e
  incluir cuentas de inventario y costo de ventas, aunque la empresa inicial
  sea de servicios.
- Las empresas que manejen inventario usarán costo promedio ponderado móvil:
  el costo unitario promedio se recalcula con cada entrada de inventario.
- La salida por venta de artículos inventariables usará el costo promedio
  vigente y generará el costo de ventas y la disminución del inventario en
  contabilidad.
- El asiento conserva el módulo y documento que lo originaron.
- La contabilización debe ser atómica: el documento y su asiento no deben
  quedar en estados inconsistentes.
- Un asiento contabilizado no se borra ni se edita silenciosamente. Las
  correcciones se realizan mediante reversión o ajuste con trazabilidad.
- No se contabilizan operaciones en períodos cerrados.
- Las operaciones repetidas deben poder detectarse para evitar asientos
  duplicados.

## Flujo de una operación

1. Crear el documento en su módulo.
2. Validar los datos requeridos y las reglas fiscales aplicables.
3. Si corresponde a un artículo inventariable, registrar el movimiento y
   calcular su costo promedio móvil.
4. Determinar las cuentas contables y calcular los importes.
5. Crear el asiento balanceado en una transacción de base de datos.
6. Marcar el documento como contabilizado y guardar la referencia al asiento.
7. Permitir consulta del documento, movimiento de inventario y asiento desde
   los módulos relacionados.

Ejemplo conceptual de compra a crédito, cuando la compra corresponde a bienes
para inventario:

| Cuenta | Debe | Haber |
| --- | ---: | ---: |
| Inventario | Base imponible | |
| IVA soportado, si aplica | Impuesto | |
| Cuentas por pagar | | Total del documento |

En una empresa de servicios, una compra puede ir a una cuenta de gasto o a una
cuenta de inventario, según la naturaleza del bien y la política contable. Si
se venden bienes inventariables, el registro de la venta podrá generar también
el asiento de costo de ventas y la salida de inventario. Las cuentas concretas
dependen del catálogo y de la operación; no deben quedar codificadas como
constantes en los módulos.

## Consideraciones fiscales venezolanas

El sistema debe permitir configurar reglas con vigencia y conservar los datos
del documento fiscal de origen. El análisis fiscal deberá considerar, según
aplique, IVA, retenciones, numeración y autorización de documentos, libros y
reportes requeridos, moneda y tasa de cambio.

Las reglas deben confirmarse para el tipo de contribuyente y la normativa
vigente antes de implementar declaraciones o afirmar cumplimiento ante el
SENIAT. Se requiere validación de un profesional contable venezolano. Los
cálculos fiscales deberán probarse con casos aprobados por ese profesional.

## Etapas de desarrollo

1. Confirmar datos y políticas de cada empresa, incluidas moneda(s) y
   necesidades fiscales.
2. Definir el catálogo por empresa, sus plantillas, períodos y políticas de
   contabilización.
3. Implementar el núcleo contable y pruebas de balance, reversión y cierre.
4. Implementar el módulo de inventario con costo promedio ponderado móvil y
   pruebas de valoración.
5. Implementar compras y ventas con documentos y reglas fiscales configurables,
   integradas con inventario cuando corresponda.
6. Integrar pagos y cobros con tesorería y conciliación bancaria.
7. Implementar nómina y sus asientos contables.
8. Añadir reportes, permisos, auditoría, respaldos y pruebas integrales.

## Decisiones pendientes

- La primera empresa es de servicios; falta definir si además venderá bienes.
- Manejo de depósitos, existencias negativas y costos adicionales de compra.
- Moneda funcional y necesidad de manejar operaciones en moneda extranjera.
- Tipos de contribuyente, impuestos, retenciones y reportes aplicables.
- Alcance de nómina y reglas laborales que deben parametrizarse.
- Interfaz inicial y perfiles de usuario.
