# [HU-11] Control de publicaciones — implementación

**Módulo:** Catálogo · **Submódulo:** SUB-13 · **Funciones:** FUN-32, FUN-33, FUN-34, FUN-38
**Actor:** Administrador · **Prioridad:** Alta · **Puntos:** 8

### Historia de usuario

**Dado** un administrador responsable de verificar el cumplimiento de las políticas,
**Para** que solo se publiquen productos propios, seguros y con derechos de autor claros,
**Que** consulte la cola de revisión, apruebe o rechace con justificación y notifique al productor.

| FUN | Proceso | Funcionalidad |
|---|---|---|
| FUN-32 | PRC-32 | Consultar cola de revisión |
| FUN-33 | PRC-33 | Aprobar publicación |
| FUN-34 | PRC-34 | Rechazar publicación |
| FUN-38 | PRC-38 | Notificar resultado de revisión |

## Endpoints

Base: `/api/v1/catalog/publication-control`. Todas las respuestas usan el sobre
`message` / `data` / `success`. Las tres operaciones exigen rol `administrador`.

| FUN | Método | Ruta | Resultado |
|---|---|---|---|
| FUN-32 | `GET` | `/queue` | `200`, productos `en_revision` ordenados por `fechaEnvio` |
| FUN-33 | `PATCH` | `/{id}/approve` | `200`, producto `publicado` e indexado |
| FUN-34 | `PATCH` | `/{id}/reject` | `200`, producto `rechazado` con motivo y observación |

### GET `/queue` (FUN-32)

Cada item incluye `producto`, `autorId`, `autor`, `fechaEnvio`, `medios` y
`politicas` (`CAT-01`, `CAT-03`, `CAT-09`, `CAT-11`, `CAT-12`, `CAT-13`, `AUT-10`).
Solo aparecen productos que fueron enviados a revisión.

### PATCH `/{id}/approve` (FUN-33)

El checklist debe estar completo:

```json
{
  "autoria": true,
  "edad": true,
  "derechos": true,
  "contenido": true,
  "funciones": true
}
```

Si falta alguno, la API responde `400` con código `CAT-14` y `camposFaltantes`.
La aprobación cambia el estado a `publicado`, actualiza el índice de búsqueda,
registra `product.reviewed` en auditoría y notifica al productor.

Respuesta `200`:

```json
{
  "message": "Publicación aprobada correctamente.",
  "data": {
    "productoId": "prod_100",
    "estado": "publicado",
    "fechaPublicacion": "2026-10-25T18:00:00Z",
    "notificado": true
  },
  "success": true
}
```

### PATCH `/{id}/reject` (FUN-34)

Exige `motivo` y `observacion`; si falta cualquiera, responde `400` con código
`CAT-14`. El producto queda en `rechazado`, conserva su contenido para corrección
y puede volver a enviarse a revisión.

```json
{
  "motivo": "Derechos de autor no acreditados",
  "observacion": "Adjuntar contrato de licencia."
}
```

Respuesta `200`:

```json
{
  "message": "Publicación rechazada correctamente.",
  "data": {
    "productoId": "prod_100",
    "estado": "rechazado",
    "motivo": "Derechos de autor no acreditados",
    "observacion": "Adjuntar contrato de licencia.",
    "notificado": true
  },
  "success": true
}
```

## Separación de funciones, evento y notificación

- Un administrador no puede revisar un producto cuyo `autorId` sea igual a su
  `actorId`; la API responde `403` con código `SEPARACION_DE_FUNCIONES`.
- Toda decisión escribe un evento `product.reviewed` en `audit_log` con el
  checklist o el motivo/observación, una evidencia del producto y el indicador
  `notificado`.
- Después de confirmar el cambio de estado se envía `producto_publicado` o
  `producto_rechazado` a la bandeja del productor, con la decisión y el detalle.
- El rechazo no elimina el producto: el productor puede corregirlo y llamar de
  nuevo a `POST /api/v1/catalog/products/{id}/submit-review`.

## Pruebas

```bash
python -m pytest tests/test_publication_control_api.py -v
```

Cubre cola ordenada y con expediente, acceso no administrador, aprobación e
indexación, checklist incompleto, rechazo sin motivo, rechazo con justificación,
separación de funciones, reenvío después del rechazo y notificación en bandeja.
