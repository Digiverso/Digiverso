# [HU-12] Reportes y sanciones — implementación

**Módulo:** Catálogo · **Submódulo:** SUB-13 · **Funciones:** FUN-35, FUN-36, FUN-37
**Actores:** Consumidor, Productor, Administrador · **Prioridad:** Media · **Puntos:** 5

## Historia de usuario

**Dado** un usuario que detecta contenido que incumple las políticas,
**Para** que la plataforma investigue y aplique una medida proporcional,
**Que** reporte el contenido con evidencia y el administrador gestione el reporte y la sanción.

| FUN | Proceso | Funcionalidad |
|---|---|---|
| FUN-35 | PRC-35 | Reportar contenido |
| FUN-36 | PRC-36 | Gestionar reporte |
| FUN-37 | PRC-37 | Aplicar sanción |

## Endpoints

| FUN | Método | Ruta | Resultado |
|---|---|---|---|
| FUN-35 | `POST` | `/api/v1/catalog/reports` | `201`, reporte abierto |
| FUN-36 | `GET` | `/api/v1/catalog/publication-control/reports` | `200`, cola de reportes |
| FUN-36 | `PATCH` | `/api/v1/catalog/publication-control/reports/{id}` | `200`, reporte desestimado o decisión de sanción |
| FUN-37 | `POST` | `/api/v1/catalog/publication-control/sanctions` | `201`, sanción CAT-15 aplicada |

Todas las respuestas usan el sobre `message` / `data` / `success`.

## Reglas implementadas

- El reporte exige un motivo de `CAT-14`: `derechos_autor`, `contenido_inapropiado`,
  `informacion_falsa`, `spam`, `suplantacion`, `riesgo_seguridad` u `otro`.
- La evidencia es obligatoria y se guarda en la base de datos. Solo el listado
  administrativo la expone; las respuestas no incluyen `reportanteId`.
- Un mismo usuario no puede tener dos reportes abiertos sobre el mismo contenido:
  la API responde `409` con código `REPORTE_DUPLICADO`.
- El reporte acepta los tipos de contenido `producto`, `resena` y `usuario`.
  Para productos se valida que existan.
- La lista administrativa se ordena por antigüedad (`fecha ASC`) y admite filtro
  por `estado`, paginación y tamaño de página.
- La resolución puede desestimar (`desestimado`) o registrar la decisión de
  sancionar (`en_revision`). Si se incluye el objeto `sancion`, se aplica en la
  misma operación.
- La sanción usa los tipos `CAT-15`: `advertencia`, `suspension_temporal`,
  `suspension_definitiva` y `retiro_contenido`.
- `suspension_temporal` exige `duracionDias` entre 1 y el máximo `CAT-16`
  (`CAT_16_MAX_SUSPENSION_DAYS`, por defecto 365).
- Las sanciones que retiran contenido archivan el producto, lo quitan de la
  vitrina y del índice de búsqueda.
- Las sanciones sobre usuarios suspenden la cuenta según la medida.
- El reportante y el usuario afectado reciben una notificación después de la
  decisión; el mensaje del afectado no revela la identidad del reportante.
- Cada decisión y sanción se registra en auditoría con la evidencia y el actor.

## Crear reporte

```json
{
  "contenidoId": "prod_100",
  "tipoContenido": "producto",
  "motivo": "derechos_autor",
  "evidencia": {
    "descripcion": "Captura del contenido infractor.",
    "url": "https://evidencia.test/reporte.png"
  }
}
```

Respuesta `201`:

```json
{
  "message": "Reporte registrado correctamente.",
  "data": {
    "id": "rep_001",
    "contenidoId": "prod_100",
    "tipoContenido": "producto",
    "motivo": "derechos_autor",
    "evidencia": {
      "descripcion": "Captura del contenido infractor.",
      "url": "https://evidencia.test/reporte.png"
    },
    "estado": "abierto",
    "fecha": "2026-10-25T18:00:00Z",
    "decision": null,
    "observacion": null,
    "sancion": null
  },
  "success": true
}
```

## Resolver reporte

Desestimar:

```json
{
  "decision": "desestimada",
  "observacion": "Evidencia insuficiente."
}
```

Sancionar con la sanción en la misma operación:

```json
{
  "decision": "sancionada",
  "observacion": "Se confirma el retiro temporal.",
  "sancion": {
    "tipo": "suspension_temporal",
    "duracionDias": 7,
    "usuarioAfectado": "usr_010"
  }
}
```

También se puede registrar primero la decisión con `decision: "sancionada"` y
aplicar después la sanción mediante el endpoint de sanciones.

## Aplicar sanción

```json
{
  "reporteId": "rep_001",
  "tipo": "suspension_temporal",
  "duracionDias": 7,
  "usuarioAfectado": "usr_010",
  "observacion": "Retiro temporal por derechos de autor."
}
```

Respuesta `201`:

```json
{
  "message": "Sanción aplicada correctamente.",
  "data": {
    "id": "san_001",
    "reporteId": "rep_001",
    "tipo": "suspension_temporal",
    "duracionDias": 7,
    "usuarioAfectado": "usr_010",
    "contenidoId": "prod_100",
    "fecha": "2026-10-25T18:00:00Z",
    "apelable": true,
    "canalApelacion": "soporte@digiverso.local"
  },
  "success": true
}
```

## Códigos de error

| HTTP | Código | Caso |
|---|---|---|
| `400` | `CAT-14` | Motivo, evidencia o tipo de contenido inválido |
| `400` | `CAT-15` | Tipo de sanción no permitido |
| `400` | `CAT-16` | Duración de suspensión temporal inválida |
| `403` | `CATALOG_FORBIDDEN` | Consulta o gestión sin rol administrador |
| `404` | `REPORTE_NO_ENCONTRADO` | El reporte no existe |
| `404` | `PRODUCT_NOT_FOUND` | El producto reportado no existe |
| `409` | `REPORTE_DUPLICADO` | Reporte abierto duplicado del mismo usuario |
| `409` | `REPORTE_RESUELTO` | El reporte ya fue desestimado o sancionado |

## Auditoría

- `report.created`: alta del reporte con contenido, motivo y evidencia.
- `report.sanction-decided`: decisión de sancionar pendiente de aplicación.
- `report.resolved`: resolución final, sanción asociada y notificaciones.
- `sanction.applied`: sanción CAT-15, duración, afectado y evidencia.
- `product.sanctioned`: archivo del producto cuando la medida retira contenido.

## Pruebas

```bash
python -m pytest tests/test_reporting_api.py -v
```

Cubre reporte válido, motivo inválido, evidencia obligatoria, duplicados, acceso
no administrador, cola ordenada sin revelar al reportante, desestimación con
notificación, suspensión temporal con archivo y notificación a las partes,
tipo de sanción inválido, duración CAT-16 inválida y reporte ya resuelto.
