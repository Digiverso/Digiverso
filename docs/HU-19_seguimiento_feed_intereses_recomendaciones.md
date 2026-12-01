# HU-19: Seguimiento, feed, intereses y recomendaciones

## Endpoints

- `POST /api/v1/community/users/{usuario_id}/follow`
- `DELETE /api/v1/community/users/{usuario_id}/follow`
- `GET /api/v1/community/feed/following`
- `PUT /api/v1/community/me/interests`
- `GET /api/v1/community/feed/recommended`

Todas las respuestas usan el sobre común `message`, `data` y `success`. El
actor se obtiene de la autenticación/cabeceras de desarrollo existentes.

## Reglas y almacenamiento

- COMU-05 limita los seguimientos por usuario. El valor inicial es 200 y puede
  cambiarse con `COMU_05_MAX_FOLLOWING`.
- COMU-07 pagina el feed; por defecto entrega 20 elementos y acepta hasta 100.
  Los valores se configuran con `COMU_07_DEFAULT_PAGE_SIZE` y
  `COMU_07_MAX_PAGE_SIZE`.
- COMU-08 permite hasta 10 categorías activas; se configura con
  `COMU_08_MAX_INTERESTS`.
- COMU-09 limita a 20 recomendaciones; se configura con
  `COMU_09_MAX_RECOMMENDATIONS`.
- COMU-10 ordena por puntuación descendente, fecha descendente e identificador
  ascendente. La señal de novedad usa 30 días (`COMU_10_RECENT_DAYS`).
- Seguimientos, intereses y contadores se guardan en SQLite. El feed y las
  recomendaciones se cachean en memoria; los cambios en seguimientos e
  intereses invalidan la caché y los cambios de productos/licencias modifican
  la firma de los datos cacheados.
- Las recomendaciones solo incluyen productos publicados y activos, y excluyen
  los productos propios y los que el usuario ya tiene licenciados.

Los valores de COMU-05/07/08/09/10 no están especificados numéricamente en la
historia; los valores anteriores son los valores iniciales aplicados.

## Validación

`tests/test_hu19_community_playwright.py` cubre seguimiento, límites, auto-
seguimiento, usuarios inexistentes, feed paginado, validación de intereses,
exclusión de recomendaciones y caché. Las capturas Playwright quedan en
`artifacts/evidence/hu19/`.
