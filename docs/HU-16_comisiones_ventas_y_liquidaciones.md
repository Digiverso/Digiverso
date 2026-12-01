# [HU-16] Comisiones, ventas y liquidaciones

**Módulo:** Comercio · **Submódulo:** SUB-20 (Comisiones, ventas y liquidaciones)
**Funciones:** FUN-48, FUN-49, FUN-50, FUN-51, FUN-52 · **Procesos:** PRC-48, PRC-49, PRC-50, PRC-51, PRC-52
**Actor:** Productor · **Prioridad:** Alta · **Puntos:** 8

> Estado: historia implementada. El evento `order.paid`, las consultas de
> ventas/liquidaciones, el cálculo 15/85, el job de liquidación y sus pruebas se
> incorporan en esta rama sobre el módulo de Comercio de HU-15.

### Historia de usuario

**Dado** un productor con productos vendidos y pagados,
**Para** que reciba el pago de su trabajo y pueda auditar sus ingresos,
**Que** el sistema registre cada venta con su comisión, calcule el neto, genere
liquidaciones periódicas y permita consultar y exportar el detalle.

**Beneficio esperado:** el productor tiene visibilidad clara de sus ventas y
cobros, y la plataforma aplica una comisión homogénea con trazabilidad y sin
duplicados.

| FUN | Módulo | Submódulo | Funcionalidad | Proceso |
|---|---|---|---|---|
| FUN-48 | Comercio | Comisiones, ventas y liquidaciones | Registrar venta desde orden pagada | PRC-48 |
| FUN-49 | Comercio | Comisiones, ventas y liquidaciones | Calcular comisión y neto del productor | PRC-49 |
| FUN-50 | Comercio | Comisiones, ventas y liquidaciones | Consultar y exportar ventas del productor | PRC-50 |
| FUN-51 | Comercio | Comisiones, ventas y liquidaciones | Consultar liquidaciones del productor | PRC-51 |
| FUN-52 | Comercio | Comisiones, ventas y liquidaciones | Generar liquidaciones periódicas | PRC-52 |

## Flujo esperado

1. El pago confirmado publica el evento `order.paid` con `ordenId`, `productId`,
   `monto`, `estado`, `fecha` y `moneda` (FUN-48).
2. El sistema comprueba que `estado == "pagada"`. Si la orden está pendiente,
   cancelada o rechazada, responde `409 ORDER_NOT_PAID` y **no** registra venta,
   **no** notifica y **no** publica auditoría.
3. Se calcula la comisión de la plataforma y el neto del productor con
   aritmética decimal (FUN-49, COM-01/COM-02/COM-03).
4. Se inserta la venta de forma idempotente: una orden pagada produce una sola
   venta, aunque el evento se replay. Se audita `venta_registrada`.
5. Después del commit se notifica al productor con producto, monto neto y fecha
   (HU-05). Un fallo del notificador no revierte la venta registrada.
6. El job de liquidación toma las ventas con antigüedad ≥ COM-10 que aún no
   estén liquidadas. Si el neto acumulado alcanza COM-11, genera una
   liquidación; si no, las deja pendientes para la siguiente ejecución
   (FUN-52).
7. El productor consulta sus ventas y liquidaciones por API paginada y puede
   exportar el detalle de ventas a CSV (FUN-50/FUN-51).

## Contratos expuestos

Todas las respuestas HTTP usan el sobre `{ message, data, success }`.

| FUN | Tipo | Ruta / evento | Resultado |
|---|---|---|---|
| FUN-48/49 | Evento | `order.paid` | Suscripción en el bus en memoria; `409` si la orden no está pagada |
| FUN-50 | `GET` | `/api/v1/commerce/producer/sales` | `200` paginado; `400`/`401`/`403` |
| FUN-51 | `GET` | `/api/v1/commerce/producer/payouts` | `200` paginado; `400`/`401`/`403` |
| FUN-52 | Job interno | `CommerceService.generar_liquidaciones()` | Devuelve `generadas` y `omitidas` |
| FUN-50 | Servicio | `CommerceService.exportar_ventas_csv()` | CSV con cabecera y una fila por venta |

La exportación CSV se expone como capacidad de servicio para el backoffice; no
se añade un endpoint público adicional en esta historia.

### Autorización y origen del productor

- Se reutiliza `get_producer_actor`, que deriva el `productorId` del actor
  autenticado (sesión RS256, token de actor o `X-Actor-Id` / `X-Actor-Roles`).
  El productor **nunca** se toma del cuerpo ni de la query.
- Se autoriza el rol `productor`, el rol `administrador` o el alcance explícito
  `commerce.sales.read`. Cualquier otro actor responde `403 SALES_FORBIDDEN`.
- Sin credenciales responde `401 CONSUMER_REQUIRED`.
- Las ventas y liquidaciones se filtran siempre por el `actorId` resuelto: un
  productor no ve las ventas de otro.

### Evento `order.paid` (FUN-48)

Payload esperado:

```json
{
  "ordenId": "ord_9001",
  "productId": "prod_100",
  "monto": 100000,
  "estado": "pagada",
  "fecha": "2026-10-25T18:05:00+00:00",
  "moneda": "COP"
}
```

- `estado` admite `pagada` por defecto; cualquier otro valor se normaliza a
  minúsculas y se rechaza con `ORDER_NOT_PAID` (HTTP `409` cuando se traduce a
  respuesta).
- `productId` debe existir; el productor se deriva de `product.autor_id`, no del
  evento. El nombre del producto se congela en la venta para que el detalle no
  cambie si luego se edita el catálogo.
- `fecha` se convierte a UTC; si no viene, se usa el reloj inyectado.
- La tabla `ventas` tiene `orden_id UNIQUE`, por lo que un replay del evento
  devuelve la venta existente sin duplicar registro, auditoría ni notificación.

### Cálculo de comisión y neto (FUN-49)

| Código | Concepto | Campo | Valor configurado | Override |
|---|---|---|---|---|
| `COM-01` | Comisión de la plataforma | `commerce_commission_percentage` | `15` % | `COM_01_COMMISSION_PERCENTAGE` |
| `COM-02` | Porcentaje neto del productor | `commerce_producer_percentage` | `85` % | `COM_02_PRODUCER_PERCENTAGE` |
| `COM-03` | Moneda de liquidación | `commerce_currency` | `COP` | `COM_03_CURRENCY` |
| `COM-10` | Días antes de liquidar | `commerce_payout_days` | `15` | `COM_10_PAYOUT_DAYS` |
| `COM-11` | Mínimo a liquidar | `commerce_payout_minimum` | `50000` | `COM_11_PAYOUT_MINIMUM` |

- Los porcentajes se leen como `Decimal` y se aplican sobre `Decimal(monto)`;
  el redondeo es `ROUND_HALF_UP` y el resultado se guarda como entero en la
  moneda configurada.
- Se mantiene la invariante `comision + neto == monto`: COM-01 calcula la
  comisión y COM-02 se usa como contrato comercial de verificación del neto.
- Ejemplo: `monto = 100000 COP` → `comision = 15000 COP`, `neto = 85000 COP`.
- Los importes son enteros (sin decimales en COP) y se almacenan en `ventas` y
  `liquidaciones`; no se recomputan en las consultas.

### GET `/api/v1/commerce/producer/sales` (FUN-50)

Parámetros: `pagina` (desde 1) y `tamanioPagina` (1 al máximo configurado).
Valores inválidos responden `400 PAGINATION_INVALID`. El orden por defecto es
fecha descendente.

```json
{
  "message": "Ventas consultadas correctamente.",
  "data": {
    "items": [
      {
        "ventaId": "sale_001",
        "ordenId": "ord_9001",
        "productId": "prod_100",
        "producto": "Pack de ilustraciones",
        "monto": 100000,
        "comision": 15000,
        "neto": 85000,
        "moneda": "COP",
        "fecha": "2026-10-25T18:05:00+00:00"
      }
    ],
    "totalNeto": 85000,
    "pagina": 1,
    "tamanioPagina": 20,
    "total": 1,
    "totalPaginas": 1
  },
  "success": true
}
```

`exportar_ventas_csv(actor)` produce una cabecera estable:

```csv
ventaId,ordenId,productId,producto,monto,comision,neto,moneda,fecha
sale_001,ord_9001,prod_100,"Pack de ilustraciones",100000,15000,85000,COP,2026-10-25T18:05:00+00:00
```

Los campos de texto se escapan con comillas dobles; el CSV solo contiene las
ventas del actor autenticado.

### GET `/api/v1/commerce/producer/payouts` (FUN-51)

```json
{
  "message": "Liquidaciones consultadas correctamente.",
  "data": {
    "items": [
      {
        "payoutId": "pay_001",
        "productorId": "usr_010",
        "periodo": "2026-10",
        "total": 93500,
        "moneda": "COP",
        "estado": "pendiente",
        "fechaGeneracion": "2026-10-30T12:00:00+00:00"
      }
    ],
    "pagina": 1,
    "tamanioPagina": 20,
    "total": 1,
    "totalPaginas": 1
  },
  "success": true
}
```

### Job de liquidación (FUN-52)

`generar_liquidaciones(now)` se ejecuta de forma periódica (el dominio no fija
frecuencia; el reloj se inyecta para pruebas):

1. `cutoff = now - COM-10 días`.
2. Se seleccionan las ventas del productor con `fecha <= cutoff` y sin fila en
   `liquidacion_ventas`.
3. Si no hay ventas elegibles, no se hace nada.
4. Si `sum(neto) < COM-11`, no se crea liquidación y se devuelve una entrada en
   `omitidas` con `motivo: "MINIMO_NO_ALCANZADO"`, `totalElegible` y `minimo`.
   Las ventas siguen disponibles para el próximo ciclo.
5. Si se alcanza el mínimo, se inserta `pay_NNN` con `periodo = YYYY-MM`,
   `total`, `moneda`, `estado = "pendiente"` y `fechaGeneracion`; se enlaza cada
   venta en `liquidacion_ventas` y se audita `liquidacion_generada`.
6. La operación es idempotente por vínculo venta/liquidación: una venta no puede
   pertenecer a dos liquidaciones (`UNIQUE (venta_id)`).

## Notificación al productor

- Tipo `venta_registrada` (AUT-10), añadido a `NotificationType` y con plantilla
  propia en HU-05.
- Contexto: `producto`, `monto_neto`, `fecha` y un `detalle` con el neto y la
  fecha. La plantilla produce, por ejemplo:
  `Registraste una venta de Pack de ilustraciones. Monto neto: 85000 COP. Fecha: 2026-10-25T18:05:00+00:00.`
- Clave de idempotencia: `sale:{ordenId}:{productorId}`, de modo que un replay
  del evento no envía dos notificaciones.
- Se envía **después** de que `create_sale` confirme la transacción. El servicio
  comprueba que la venta ya existe antes de notificar; si el notificador falla,
  la excepción se contiene y la venta permanece registrada.

## Inmutabilidad y auditoría

- `ventas` solo admite `INSERT`: no hay endpoints ni métodos de repositorio para
  editar o borrar una venta. El importe, la comisión, el neto, la moneda y la
  fecha quedan congelados.
- Cada alta registra `AuditEvent(entidad="venta", accion="venta_registrada")`
  con `ordenId`, `productoId`, `monto`, `comision`, `neto` y `moneda`.
- Cada liquidación registra `AuditEvent(entidad="liquidacion",
  accion="liquidacion_generada")` con `total`, `periodo` y número de ventas.
- Las respuestas de error no escriben en `ventas`, `liquidaciones`,
  `audit_log` ni en la bandeja de notificaciones.

## Errores

| Situación | HTTP | `data.codigo` |
|---|---|---|
| Sin actor autenticado | 401 | `CONSUMER_REQUIRED` |
| Actor sin permiso de productor | 403 | `SALES_FORBIDDEN` |
| Orden no pagada en `order.paid` | 409 | `ORDER_NOT_PAID` |
| Producto inexistente en el evento | 404 | `PRODUCT_NOT_FOUND` |
| Paginación inválida | 400 | `PAGINATION_INVALID` |

## Decisiones técnicas y límites con otros módulos

1. **Origen del productor:** se toma de `product.autor_id` (HU-08). El evento no
   puede designar otro beneficiario.
2. **Frontera con HU-14/HU-15:** HU-14 confirma el pago; HU-15 entrega licencia y
   descarga; HU-16 solo contabiliza. `order.paid` es el punto de integración,
   suscrito en `app/main.py` al mismo bus en memoria que HU-11.
3. **Base de datos:** se amplía el esquema compartido con `ventas`,
   `liquidaciones` y `liquidacion_ventas`. La creación es idempotente y no altera
   las tablas `compras`, `licencias` ni `descargas`.
4. **Parámetros:** COM-01/02/03/10/11 pertenecen a Comercio y se leen de la
   configuración vigente en cada operación. HU-13 y HU-21 rechazan el prefijo
   `COM-`, por lo que no hay solapamiento de alcances.
5. **Consistencia:** la venta se inserta en transacción `BEGIN IMMEDIATE` y la
   notificación es un efecto posterior al commit. No se usa un broker externo;
   el bus es en memoria, igual que en las historias previas.
6. **Auditoría y CSV:** la auditoría usa `AuditEvent` como HU-11/HU-14/HU-15. El
   CSV es una proyección de solo lectura; no altera ni reescribe ventas.

## Criterios de aceptación

- [x] La comisión es el 15 % (COM-01) y el neto el 85 % (COM-02) con Decimal.
- [x] La moneda de ventas y liquidaciones es COM-03 (`COP` por defecto).
- [x] Solo se registra una venta si la orden está pagada.
- [x] Una orden pendiente responde `409 ORDER_NOT_PAID` y no genera registro.
- [x] El evento `order.paid` está suscrito y es idempotente por `ordenId`.
- [x] `GET /producer/sales` devuelve ventas paginadas, filtradas por productor.
- [x] `GET /producer/payouts` devuelve liquidaciones paginadas.
- [x] Las liquidaciones esperan COM-10 días y respetan el mínimo COM-11.
- [x] La notificación incluye producto, monto neto y fecha, y se envía tras el commit.
- [x] Las ventas son inmutables y quedan auditadas.
- [x] El detalle de ventas se puede exportar a CSV.
- [x] La paginación inválida responde `400 PAGINATION_INVALID`.
- [x] Un actor sin permiso de productor responde `403 SALES_FORBIDDEN`.

## Casos de prueba previstos

1. **Cálculo 15/85:** venta de 100000 COP → comisión 15000, neto 85000, con
   aritmética decimal y redondeo controlado.
2. **Venta sin pago:** evento `order.paid` con `estado = "pendiente"` → `409`,
   sin fila en `ventas`, sin notificación y sin auditoría.
3. **Consulta de ventas:** orden pagada → `GET /producer/sales` → `200` con
   importes, `totalNeto` y paginación; consumidor → `403`.
4. **Liquidación mínima:** venta elegible de 8500 → omitida por COM-11; al
   sumar otra de 85000 → liquidación de 93500 y consulta `200`.
5. **Notificación de venta:** venta registrada → notificación
   `venta_registrada` con producto, neto y fecha, emitida cuando la venta ya
   existe en base de datos.

Se cubren además el replay del evento (sin duplicados), la exportación CSV, la
paginación inválida y la autorización de productor.

## Definición de hecho

- [x] Historia, contratos, parámetros y errores documentados.
- [x] Evento `order.paid` cableado y probado.
- [x] Cálculo 15/85 verificado con Decimal.
- [x] Consultas de ventas y liquidaciones implementadas.
- [x] Job de liquidación con COM-10 y COM-11 probado.
- [x] Notificación posterior al commit verificada.
- [x] Inmutabilidad, auditoría y exportación CSV activas.

## Pruebas

```bash
.\.venv\Scripts\python.exe -m pytest -q tests/test_commerce_sales_domain.py tests/test_commerce_sales_api.py
.\.venv\Scripts\python.exe -m pytest -q
```

`test_commerce_sales_domain.py` cubre el cálculo 15/85, el redondeo, la
elegibilidad por COM-10 y el nombre del evento. `test_commerce_sales_api.py`
cubre los cinco casos de aceptación anteriores, la idempotencia del replay, la
exportación CSV y la autorización. La suite completa pasa con 216 pruebas.
