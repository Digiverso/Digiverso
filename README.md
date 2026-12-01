# Digiverso API

API del marketplace Digiverso. Incluye los módulos **Autenticación**
(HU-01, HU-02, perfil HU-03/FUN-07 a FUN-08, roles HU-04, notificaciones HU-05
y parametrización HU-06/FUN-16), **Catálogo · Categorías**
(HU-07, FUN-17 a FUN-20), **Catálogo · Productos** (HU-08, FUN-21 a FUN-25),
**Catálogo · Medios del producto** (HU-09, FUN-26 y FUN-27),
**Catálogo · Búsqueda, vitrina y detalle** (HU-10, FUN-28 a FUN-31),
**Catálogo · Control de publicaciones** (HU-11, FUN-32 a FUN-34 y FUN-38),
**Catálogo · Reportes y sanciones** (HU-12, FUN-35 a FUN-37) y
**Comercio · Licencia, descarga e historial** (HU-15, FUN-44 a FUN-47).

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
Las interacciones de comunidad (HU-20/FUN-63) usan la misma bandeja y se
consultan en `GET /api/v1/users/me/notifications/comunidad`; ver
[`docs/HU-20_notificaciones_de_comunidad.md`](docs/HU-20_notificaciones_de_comunidad.md).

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

## Endpoints de parámetros de comunidad

| Método | Ruta | Descripción |
|---|---|---|
<<<<<<< HEAD
| `GET` | `/api/v1/admin/community/parameters` | Parámetros vigentes, versión y validaciones |
| `PUT` | `/api/v1/admin/community/parameters` | Validar y guardar una nueva versión |
| `GET` | `/api/v1/admin/community/parameters/history` | Historial de versiones |
| `GET` | `/api/v1/admin/community/parameters/history/{version}` | Detalle de una versión |
=======
| `GET` | `/api/v1/admin/community/parameters` | Parámetros vigentes, versión y validaciones (200) |
| `PUT` | `/api/v1/admin/community/parameters` | Validar y guardar una nueva versión (200/400/403) |
| `GET` | `/api/v1/admin/community/parameters/history` | Historial de versiones inmutables (200) |
| `GET` | `/api/v1/admin/community/parameters/history/{version}` | Detalle de una versión (200/404) |
>>>>>>> origin/development

Requieren rol `administrador` o el alcance `admin.community.parameters.write`.
Documentación funcional:
[`docs/HU-21_parametrizacion_de_comunidad.md`](docs/HU-21_parametrizacion_de_comunidad.md).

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

## Endpoints de reseñas y calificaciones

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/community/products/{id}/reviews` | Publicar reseña verificada (201/400/403/404/409) |
| `GET` | `/api/v1/community/products/{id}/reviews` | Consultar reseñas visibles paginadas (200) |
| `GET` | `/api/v1/community/products/{id}/rating` | Consultar promedio, total y distribución (200) |

La compra se valida con un adaptador local sobre licencias vigentes mientras
Comercio no exponga su API interna. Documentación funcional:
[`docs/HU-18_resenas_y_calificaciones.md`](docs/HU-18_resenas_y_calificaciones.md).

## Endpoints de reportes y sanciones

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/catalog/reports` | Reportar producto, reseña o usuario con motivo CAT-14 y evidencia (201/400/409) |
| `GET` | `/api/v1/catalog/publication-control/reports` | Cola de reportes con filtros (200/403) |
| `GET` | `/api/v1/catalog/publication-control/reports/{id}` | Detalle del reporte (200/403/404) |
| `PATCH` | `/api/v1/catalog/publication-control/reports/{id}` | Desestimar o sancionar (200/400/403/404/409) |
| `POST` | `/api/v1/catalog/publication-control/sanctions` | Aplicar sanción CAT-15 con días CAT-16 (201/400/403) |
| `GET` | `/api/v1/catalog/publication-control/sanctions` | Historial de sanciones (200/403) |

La evidencia se almacena con acceso restringido y la identidad del reportante no
se expone en las respuestas. Las decisiones se auditan y notifican a las partes.
Documentación funcional:
[`docs/HU-12_reportes_y_sanciones.md`](docs/HU-12_reportes_y_sanciones.md).

## Endpoints de control de publicaciones

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/catalog/publication-control/queue` | Cola de revisión ordenada por antigüedad (200/403) |
| `PATCH` | `/api/v1/catalog/publication-control/{id}/approve` | Aprobar con checklist completo (200/400/403/404/409) |
| `PATCH` | `/api/v1/catalog/publication-control/{id}/reject` | Rechazar con motivo CAT-14 y observación (200/400/403/404/409) |

Solo administradores; un administrador no puede revisar sus propios productos.
Cada decisión queda auditada con evidencia y publica el evento `product.reviewed`,
además de notificar al productor (FUN-38). Documentación funcional:
[`docs/HU-11_control_de_publicaciones.md`](docs/HU-11_control_de_publicaciones.md).

## Endpoints de licencias, descargas e historial

| Método | Ruta | Descripción |
|---|---|---|
| `GET` | `/api/v1/commerce/licenses/{id}` | Consultar licencia propia (200/401/403/404) |
| `GET` | `/api/v1/commerce/purchases/{id}/download` | Autorizar descarga con licencia activa (200/403/404) |
| `GET` | `/api/v1/commerce/purchases?pagina=&tamanioPagina=` | Historial paginado y ordenado por fecha (200/400/401) |
| `GET` | `/api/v1/commerce/downloads/{token}` | Validar URL firmada y redirigir a S3 (307/403/410) |

Requieren comprador autenticado con `Authorization: Bearer <token>` o las
cabeceras `X-Actor-Id` / `X-Actor-Roles` (401 si no hay actor). La URL firmada
vence en COM-08 minutos (`COM_08_DOWNLOAD_TTL_MINUTES`, 10 por defecto) y el
límite de descargas es COM-09 (`COM_09_MAX_DOWNLOADS`, 3 por defecto). Las
descargas se auditan con usuario, producto e IP. Documentación funcional:
[`docs/HU-15_licencia_descarga_e_historial.md`](docs/HU-15_licencia_descarga_e_historial.md).

Todas las respuestas usan el sobre `{ "message", "data", "success" }`.

## Comunidad · Seguimiento y feed

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/community/users/{id}/follow` | Seguir usuario (201/400/404/409) |
| `DELETE` | `/api/v1/community/users/{id}/follow` | Dejar de seguir usuario y actualizar contadores (200/404) |
| `GET` | `/api/v1/community/feed/following` | Feed paginado de seguidos (200/422) |
| `PUT` | `/api/v1/community/me/interests` | Configurar intereses (200/400/409) |
| `GET` | `/api/v1/community/feed/recommended` | Recomendar publicados, sin comprados ni propios (200) |

Documentación funcional:
[`docs/HU-19_seguimiento_feed_intereses_y_recomendaciones.md`](docs/HU-19_seguimiento_feed_intereses_y_recomendaciones.md).
