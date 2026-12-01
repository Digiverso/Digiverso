# Digiverso API

API del marketplace Digiverso. Incluye los módulos **Autenticación**
(HU-01, HU-02, perfil HU-03/FUN-07 a FUN-08, roles HU-04, notificaciones HU-05
y parametrización HU-06/FUN-16), **Catálogo · Categorías**
(HU-07, FUN-17 a FUN-20), **Catálogo · Productos** (HU-08, FUN-21 a FUN-25),
**Catálogo · Medios del producto** (HU-09, FUN-26 y FUN-27) y
**Catálogo · Búsqueda, vitrina y detalle** (HU-10, FUN-28 a FUN-31), además de
**Comercio · Licencias, descargas e historial** (HU-15, FUN-44 a FUN-47) y
**Comisiones, ventas y liquidaciones** (HU-16, FUN-48 a FUN-52), además de
**Parametrización de comercio** (HU-17, FUN-53) y **Comunidad · Reseñas y
calificaciones** (HU-18, FUN-54 a FUN-57).

## Instalación y ejecución

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Documentación interactiva (OpenAPI): <http://localhost:8000/docs>

## Pruebas

```bash
pytest -q
```

Las pruebas de aceptación HU-15 usan Playwright sobre HTTP y guardan capturas
en [`artifacts/evidence/hu15`](artifacts/evidence/hu15). Ejecuta solo ese flujo
con `pytest -q tests/test_hu15_commerce_playwright.py`.
HU-16 también usa Playwright y guarda evidencia en
[`artifacts/evidence/hu16`](artifacts/evidence/hu16); ejecútala con
`pytest -q tests/test_hu16_commerce_playwright.py`.
HU-17 valida rangos, permisos, versionamiento, auditoría y efecto inmediato de
los parámetros, con evidencia en [`artifacts/evidence/hu17`](artifacts/evidence/hu17);
ejecútala con `pytest -q tests/test_hu17_commerce_parameters_playwright.py`.
HU-18 verifica compras/licencias, reseñas, sanitización, promedio y distribución.
Sus pruebas Playwright generan capturas en [`artifacts/evidence/hu18`](artifacts/evidence/hu18);
ejecútalas con `pytest -q tests/test_hu18_reviews_playwright.py`.

## Endpoints de perfil

Requieren `Authorization: Bearer <accessToken>` obtenido en `POST /api/v1/auth/login`.

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/users/me` | Consultar el perfil propio (200) |
| `PATCH` | `/api/v1/users/me` | Editar nombre, biografía o foto (200) |
| `GET` | `/api/v1/users/me/permissions` | Consultar permisos efectivos (200) |
| `PUT` | `/api/v1/users/me/notification-preferences` | Configurar canales y tipos (200/400) |
| `GET` | `/api/v1/users/me/notifications` | Consultar bandeja paginada (200) |
| `PATCH` | `/api/v1/users/me/notifications/{id}/read` | Marcar como leída (200/404) |

Documentación funcional: [`docs/HU-03_perfil_de_usuario.md`](docs/HU-03_perfil_de_usuario.md).

## Roles y permisos

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/admin/users/{id}/roles` | Asignar rol permitido por AUT-09 (200/400/403/404/409) |

Acepta sesión RS256, token de actor o `X-Actor-Id` / `X-Actor-Roles`; requiere
permiso `admin.users.roles.write`. Documentación funcional:
[`docs/HU-04_roles_y_permisos.md`](docs/HU-04_roles_y_permisos.md).

## Notificaciones y preferencias

Los canales y tipos se validan contra AUT-10; la bandeja aplica retención AUT-11
(30 días por defecto). Las notificaciones críticas de seguridad no se silencian.
Documentación funcional:
[`docs/HU-05_notificaciones_y_preferencias.md`](docs/HU-05_notificaciones_y_preferencias.md).

## Endpoints de parámetros de autenticación

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/admin/auth/parameters` | Parámetros vigentes, versión y validaciones (200) |
| `PUT` | `/api/v1/admin/auth/parameters` | Validar y guardar una nueva versión (200) |
| `GET` | `/api/v1/admin/auth/parameters/history` | Historial de versiones inmutables (200) |
| `GET` | `/api/v1/admin/auth/parameters/history/{version}` | Detalle de una versión (200/404) |

Requieren rol `administrador` o el alcance `admin.auth.parameters.write`.
Documentación funcional:
[`docs/HU-06_parametrizacion_de_autenticacion.md`](docs/HU-06_parametrizacion_de_autenticacion.md).

## Endpoints de categorías

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/catalog/categories` | Crear categoría o subcategoría (201) |
| `PATCH` | `/api/v1/catalog/categories/{id}` | Editar nombre, descripción, orden o padre (200) |
| `DELETE` | `/api/v1/catalog/categories/{id}` | Desactivación lógica (200) |
| `GET` | `/api/v1/catalog/categories` | Árbol de categorías activas (200) |

Documentación funcional: [`docs/HU-07_gestion_de_categorias.md`](docs/HU-07_gestion_de_categorias.md).

## Endpoints de productos

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/catalog/products` | Crear producto en borrador (201) |
| `PATCH` | `/api/v1/catalog/products/{id}` | Editar producto propio (200) |
| `POST` | `/api/v1/catalog/products/{id}/submit-review` | Enviar a revisión (200) |
| `PATCH` | `/api/v1/catalog/products/{id}/archive` | Archivar y retirar de la vitrina (200) |
| `PATCH` | `/api/v1/catalog/products/{id}/reactivate` | Publicar o enviar a revisión (200) |
| `GET` | `/api/v1/catalog/products` | Búsqueda paginada de publicados con filtros (200) |
| `GET` | `/api/v1/catalog/products/{id}` | Detalle público/licenciado (200) o 404 |

El autor se obtiene del token (`Authorization: Bearer <token>`) o, mientras se
integra la autenticación, de las cabeceras `X-Actor-Id` / `X-Actor-Roles`.
Documentación funcional y ciclo de vida:
[`docs/HU-08_producto_creacion_edicion_y_ciclo_de_vida.md`](docs/HU-08_producto_creacion_edicion_y_ciclo_de_vida.md).

## Endpoints de medios del producto

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/catalog/products/{id}/media` | Cargar imagen o video (201) |
| `DELETE` | `/api/v1/catalog/products/{id}/media/{mediaId}` | Eliminar medio y reordenar (200) |

Documentación funcional:
[`docs/HU-09_medios_del_producto.md`](docs/HU-09_medios_del_producto.md).

## Endpoints de búsqueda y vitrina

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/catalog/products?q=&categoria=&edad=&precioMin=&precioMax=&orden=&pagina=&tamanioPagina=` | Buscar y filtrar solo productos publicados (200) |
| `GET` | `/api/v1/catalog/showcase` | Vitrina agrupada por categoría, cacheada (200) |

Documentación funcional:
[`docs/HU-10_busqueda_filtros_vitrina_y_detalle.md`](docs/HU-10_busqueda_filtros_vitrina_y_detalle.md).

## Licencias, descargas e historial (HU-15)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/commerce/licenses/{id}` | Consultar licencia propia (200/403/404) |
| `GET` | `/api/v1/commerce/purchases/{id}/download` | Solicitar URL firmada temporal (200/403) |
| `GET` | `/api/v1/commerce/downloads/{token}` | Descargar con firma y licencia vigentes (200/403/410) |
| `GET` | `/api/v1/commerce/purchases` | Historial propio paginado y ordenable por fecha |

El servicio de pagos registra la compra y llama a `CommerceService.confirm_payment`
al confirmar el pago; el cambio a `pagada` y la emisión de licencia se realizan
en una transacción SQLite. COM-08 se configura con `COM_08_DOWNLOAD_URL_MINUTES`
(300 minutos por defecto) y COM-09 con `COM_09_MAX_DOWNLOADS` (10 por defecto).
Los archivos se sirven desde disco local por defecto; para S3, configura
`COMMERCE_S3_BUCKET`, `COMMERCE_S3_REGION` y opcionalmente
`COMMERCE_S3_ENDPOINT` (requiere el paquete opcional `boto3`).
Documentación funcional: [`docs/HU-15_licencia_descarga_e_historial.md`](docs/HU-15_licencia_descarga_e_historial.md).

## Comisiones, ventas y liquidaciones (HU-16)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/commerce/producer/sales` | Ventas propias, montos y totales de productor |
| `GET` | `/api/v1/commerce/producer/payouts` | Liquidaciones propias, paginadas |
| `GET` | `/api/v1/commerce/producer/sales/export.csv` | Exportar ventas propias a CSV |
| `GET` | `/api/v1/commerce/producer/payouts/export.csv` | Exportar liquidaciones propias a CSV |

El evento `order.paid` se integra llamando `CommerceService.confirm_payment`:
registra la venta y la licencia en la transacción del pago, y notifica al
productor después del commit. COM-01/02/03 son 15 % / 85 % / COP;
COM-10/11 son 7 días y 200.000 COP. Ajustables mediante
`COM_01_COMMISSION_PERCENT`, `COM_02_PRODUCER_PERCENT`, `COM_03_CURRENCY`,
`COM_10_PAYOUT_DELAY_DAYS` y `COM_11_MINIMUM_PAYOUT`.

El job de liquidaciones se ejecuta con el scheduler externo:
`python -m app.jobs.generate_commerce_payouts`.
Documentación funcional: [`docs/HU-16_comisiones_ventas_y_liquidaciones.md`](docs/HU-16_comisiones_ventas_y_liquidaciones.md).

## Parametrización de comercio (HU-17)

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/admin/commerce/parameters` | Parámetros vigentes, rangos y versión |
| `PUT` | `/api/v1/admin/commerce/parameters` | Validación, actualización y auditoría |
| `GET` | `/api/v1/admin/commerce/parameters/history` | Historial inmutable de versiones |

La consulta requiere rol `administrador`; la escritura exige además el permiso
`admin.commerce.parameters.write`.
COM-01/02 deben sumar 100 %; COM-03 permanece en COP mientras el catálogo
opere en esa moneda. Los cambios válidos se aplican sin reiniciar.
Documentación funcional:
[`docs/HU-17_parametrizacion_de_comercio.md`](docs/HU-17_parametrizacion_de_comercio.md).

## Reseñas y calificaciones (HU-18)

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/community/products/{id}/reviews` | Publicar reseña verificada (201/400/403/409) |
| `GET` | `/api/v1/community/products/{id}/reviews` | Consultar reseñas visibles y paginadas |
| `GET` | `/api/v1/community/products/{id}/rating` | Consultar promedio, total y distribución |

COMU-01 permite calificaciones enteras de 1 a 5, COMU-02 texto de 10 a 1.000
caracteres, COMU-03 evita duplicados por usuario/producto y COMU-04 exige
compra o licencia vigente. Los valores son configurables por ambiente.
Documentación funcional:
[`docs/HU-18_resenas_y_calificaciones.md`](docs/HU-18_resenas_y_calificaciones.md).

Todas las respuestas usan el sobre `{ "message", "data", "success" }`.
