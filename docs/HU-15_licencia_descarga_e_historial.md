# HU-15 · Licencia, descarga e historial

**Módulo:** Comercio · **Submódulos:** SUB-17, SUB-18 y SUB-19  
**Funciones:** FUN-44 a FUN-47

## Endpoints

| Método | Ruta | Resultado |
|---|---|---|
| `GET` | `/api/v1/commerce/licenses/{id}` | Devuelve la licencia del comprador autenticado. |
| `GET` | `/api/v1/commerce/purchases/{id}/download` | Emite URL temporal si la compra está pagada y la licencia activa. |
| `GET` | `/api/v1/commerce/downloads/{token}` | Valida firma, expiración, licencia y límite; sirve el archivo y audita el acceso. |
| `GET` | `/api/v1/commerce/purchases` | Historial propio con `pagina`, `tamanioPagina` y `orden=fecha_asc|fecha_desc`. |

Las respuestas siguen el sobre `message`, `data` y `success`. La licencia expone
`id`, `productoId`, `compradorId`, `estado`, `condiciones` y `fechaEmision`.
Las condiciones son «Uso personal, sin edición ni reventa». El historial incluye
el estado de pago, los datos de compra, el conteo de descargas y el resumen de
licencia cuando esta ya fue emitida.

## Confirmación de pago

El módulo de pagos crea una compra pendiente mediante `CommerceService.create_purchase`
y, únicamente tras confirmación del proveedor, llama a
`CommerceService.confirm_payment`. La transición a pagada y la emisión de la
licencia se guardan en la misma transacción; la operación es idempotente para
órdenes ya pagadas. Una compra pendiente o fallida no genera licencia.

La compra conserva la ruta local o la clave S3 asociada (`archivo_path`) y el
nombre del archivo. De forma predeterminada se usa disco local; para S3 se
configuran `COMMERCE_S3_BUCKET`, `COMMERCE_S3_REGION` y opcionalmente
`COMMERCE_S3_ENDPOINT`. El adaptador transmite el archivo a través de la URL
firmada de la API para mantener la auditoría por IP y el control del límite.
Configurar un bucket requiere el paquete opcional `boto3`.

## URLs, límite y auditoría

- COM-08: `COM_08_DOWNLOAD_URL_MINUTES`, valor predeterminado de **300 minutos**.
- COM-09: `COM_09_MAX_DOWNLOADS`, valor predeterminado de **10 descargas por compra**.
- La firma HMAC incluye compra, vencimiento y nonce; enlaces alterados se rechazan.
- Cada descarga exitosa actualiza el contador y registra compra, licencia,
  producto, comprador, IP y fecha. El incremento y el registro son atómicos.
- Archivar un producto no revoca ni altera licencias ya emitidas.
- La descarga directa responde `410` para una URL vencida y `403` para una firma
  inválida, una compra ajena o una licencia inactiva.

## Pruebas y evidencia

Las pruebas Playwright levantan una instancia HTTP de prueba con base de datos
aislada. Cubren emisión tras pago, consulta de licencia, permisos, URL expirada,
límite/auditoría, historial paginado y descargas de productos archivados.
Las capturas generadas quedan en [`../artifacts/evidence/hu15`](../artifacts/evidence/hu15).
