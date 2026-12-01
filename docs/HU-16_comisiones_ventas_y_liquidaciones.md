# HU-16 · Comisiones, ventas y liquidaciones

**Módulo:** Comercio · **Submódulo:** SUB-20  
**Funciones:** FUN-48 a FUN-52

## Parámetros COM

| Parámetro | Valor por defecto | Configuración |
|---|---:|---|
| COM-01 · Comisión de plataforma | 15 % | `COM_01_COMMISSION_PERCENT` |
| COM-02 · Neto del productor | 85 % | `COM_02_PRODUCER_PERCENT` |
| COM-03 · Moneda de liquidación | COP | `COM_03_CURRENCY` |
| COM-10 · Espera de liquidación | 7 días | `COM_10_PAYOUT_DELAY_DAYS` |
| COM-11 · Mínimo por liquidación | 200.000 COP | `COM_11_MINIMUM_PAYOUT` |

Los valores de porcentaje se configuran como números enteros (`15`, `85`).
El backend verifica que ambos porcentajes sumen 100 %. Para COP aplica
aritmética `Decimal` y redondeo al peso; la comisión es el restante para que
`monto = comision + neto` se cumpla en cada venta.

## Flujo de pago

El evento `order.paid` debe invocar `CommerceService.confirm_payment(orden_id)`.
En una transacción SQLite, la orden cambia a pagada, se emite la licencia HU-15
y se registra la venta inmutable con productor/producto y montos. La restricción
única por orden y la operación idempotente evitan duplicar ventas al recibir
reintentos del evento.

Tras el commit, se crea una notificación `nueva_venta` en la bandeja del
productor con el producto y el neto en COP. La notificación usa clave de
idempotencia asociada a la venta. Los cambios de venta y liquidación se
registran también en `auditoria_comercio`.

## Endpoints del productor

| Método | Ruta | Resultado |
|---|---|---|
| `GET` | `/api/v1/commerce/producer/sales` | Ventas propias, montos, comisiones, netos y totales. |
| `GET` | `/api/v1/commerce/producer/payouts` | Liquidaciones propias con período, total y estado. |
| `GET` | `/api/v1/commerce/producer/sales/export.csv` | Exportación CSV de ventas. |
| `GET` | `/api/v1/commerce/producer/payouts/export.csv` | Exportación CSV de liquidaciones. |

Las consultas aceptan `pagina`, `tamanioPagina` y `orden=fecha_asc|fecha_desc`.
Requieren actor con rol productor y solo muestran registros de ese actor.
Las exportaciones también son propias y protegen celdas que podrían interpretarse
como fórmulas por hojas de cálculo.

## Job de liquidaciones

`CommerceService.generate_due_payouts()` agrupa ventas no liquidadas que
cumplieron COM-10 por productor y período. Solo crea una liquidación cuando el
neto acumulado alcanza COM-11; las ventas bajo el mínimo permanecen disponibles
para el próximo ciclo. La creación del payout, asociación de ventas y auditoría
son atómicas.

No hay un scheduler dentro del proyecto. El proceso de despliegue debe invocar
`python -m app.jobs.generate_commerce_payouts` con la frecuencia definida por
operaciones (por ejemplo, diariamente).

## Pruebas y evidencia

Playwright prueba la venta 15/85, rechazo de órdenes pendientes, idempotencia,
notificación en la bandeja, inmutabilidad, roles, plazo/mínimo del payout,
consulta y exportación CSV. Las capturas quedan en
[`../artifacts/evidence/hu16`](../artifacts/evidence/hu16).
