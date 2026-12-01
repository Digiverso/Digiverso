# HU-17 · Parametrización de comercio

Los parámetros comerciales se consultan y actualizan mediante:

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/admin/commerce/parameters` | Consulta valores, rangos y versión vigente |
| `PUT` | `/api/v1/admin/commerce/parameters` | Valida y guarda una nueva versión |
| `GET` | `/api/v1/admin/commerce/parameters/history` | Historial de versiones con actor y valores anteriores |
| `GET` | `/api/v1/admin/commerce/parameters/history/{version}` | Detalle de una versión histórica |

La consulta requiere el rol `administrador` o el permiso explícito
`admin.commerce.parameters.write`. La escritura exige ambos: rol `administrador`
y permiso `admin.commerce.parameters.write`. El catálogo de Comercio es independiente del
de autenticación: aceptar códigos de otros módulos no modifica sus valores.
Las actualizaciones parciales se fusionan con la versión vigente, se validan
antes de guardar y generan una versión inmutable junto con su evento de auditoría.

| Código | Valor inicial | Validación |
|---|---:|---|
| COM-01 | 15 | Entero entre 0 y 100; junto con COM-02 suma 100 |
| COM-02 | 85 | Entero entre 0 y 100; junto con COM-01 suma 100 |
| COM-03 | `COP` | Solo `COP` mientras el catálogo opere en pesos colombianos |
| COM-08 | 300 | Entero entre 1 y 1.440 minutos |
| COM-09 | 10 | Entero entre 1 y 100 descargas |
| COM-10 | 7 | Entero entre 1 y 90 días |
| COM-11 | 200.000 | Entero entre 1 y 100.000.000 COP |

Las versiones se guardan en la tabla aislada `commerce_parameter_versions`.
El servicio invalida su caché versionada tras cada cambio; ventas, generación de
liquidaciones y descargas consultan los valores vigentes en cada operación, sin
reiniciar la aplicación.

Las pruebas Playwright de aceptación se ejecutan con
`pytest -q tests/test_hu17_commerce_parameters_playwright.py` y almacenan las
capturas en `artifacts/evidence/hu17/`.
