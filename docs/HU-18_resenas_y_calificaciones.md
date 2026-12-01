# HU-18 · Reseñas y calificaciones

## Endpoints

| Método | Ruta | Descripción |
|---|---|---|
| `POST` | `/api/v1/community/products/{id}/reviews` | Publica una reseña del consumidor autenticado |
| `GET` | `/api/v1/community/products/{id}/reviews` | Lista reseñas visibles con `pagina` y `tamanioPagina` |
| `GET` | `/api/v1/community/products/{id}/rating` | Devuelve promedio, total y distribución de calificaciones |

## Reglas

- COMU-01: calificación entera entre 1 y 5.
- COMU-02: texto saneado, entre 10 y 1.000 caracteres.
- COMU-03: una reseña por consumidor/producto.
- COMU-04: se exige una compra pagada o una licencia vigente.
- Las reseñas retiradas no aparecen en consultas ni en el promedio.
- Al publicar se actualiza `Product.calificacion`, se invalida la caché de vitrina
  y se emite `review.created` después de persistir la reseña.

Valores configurables desde el entorno:

| Variable | Por defecto |
|---|---:|
| `COMU_01_MIN_RATING` / `COMU_01_MAX_RATING` | 1 / 5 |
| `COMU_02_MIN_LENGTH` / `COMU_02_MAX_LENGTH` | 10 / 1000 |
| `COMU_03_UNIQUE_REVIEW` | `true` |
| `COMU_04_REQUIRE_PURCHASE` | `true` |
| `COMMUNITY_DEFAULT_PAGE_SIZE` / `COMMUNITY_MAX_PAGE_SIZE` | 20 / 100 |

Una falta de compra devuelve 403, una reseña duplicada 409 y una calificación o
texto inválido 400. Los resultados usan el sobre estándar de la API.

Pruebas Playwright:
`pytest -q tests/test_hu18_reviews_playwright.py`. Las capturas se guardan en
`artifacts/evidence/hu18/`.
