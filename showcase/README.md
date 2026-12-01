# Digiverso · Showcase

Vitrina interactiva del marketplace de productos digitales **Digiverso**. Es un
sitio estático (HTML + CSS + JavaScript, sin frameworks, sin build y sin CDN)
que presenta la aplicación y todas sus funciones con datos de ejemplo.

No modifica ni depende del backend: se puede abrir solo con el navegador.

## Abrir

### Opción 1 · Doble clic (lo más rápido)

Abre `index.html` en el navegador. La demo, las funciones y el explorador de API
funcionan con respuestas de ejemplo.

### Opción 2 · Servidor local (recomendado)

```bat
iniciar.bat
```

o

```bash
python server.py           # abre http://localhost:4173 automáticamente
python server.py --open    # fuerza la apertura del navegador
```

Luego visita <http://localhost:4173>.

El servidor usa solo la biblioteca estándar de Python y hace proxy de
`/api`, `/docs` y `/openapi.json` hacia `http://127.0.0.1:8000`, de modo que el
explorador puede probar la API real sin problemas de CORS.

## Conectar la API real (opcional)

1. En la raíz del proyecto, arranca el backend:

   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

2. Abre el showcase con `iniciar.bat` (o `python server.py`).
3. En el **Explorador de API**, deja la URL base en `http://localhost:4173`
   (el servidor la redirige al backend) o cámbiala por `http://localhost:8000`.
4. Pega un token Bearer si el endpoint lo requiere.

Si la API no responde, el explorador muestra el contrato de ejemplo y lo indica
con un aviso. El resto de la página nunca necesita red.

También puedes apuntar a otro puerto:

```bash
python server.py --port 5000 --api http://127.0.0.1:9000
```

## Qué incluye

| Sección | Contenido |
| --- | --- |
| Hero | Marca, propuesta de valor y métricas del proyecto |
| Demo | Cuatro vistas jugables: comprador, productor, administrador y comunidad |
| Funciones | 15 bloques funcionales agrupados en 5 módulos (21 HU) |
| Arquitectura | Capas, stack, garantías y sobre de respuesta uniforme |
| API | Explorador con ~30 endpoints reales, parámetros, cuerpo JSON y respuestas |
| Local | Instrucciones de ejecución |

### Demo interactiva

- **Comprador**: busca, filtra por categoría, abre el detalle y compra una licencia.
- **Productor**: métricas, ventas de la semana, comisión 15/85 y ciclo de vida
  de productos (borrador → revisión → publicado / archivado).
- **Administrador**: cola FIFO de revisión, aprobación/rechazo, reportes,
  sanciones e historial.
- **Comunidad**: feed de seguidos, seguir/dejar de seguir, likes, intereses,
  calificación y reseñas verificadas.

## Estructura

```
showcase/
├── index.html
├── iniciar.bat
├── server.py
├── README.md
└── assets/
    ├── base.css       # variables, navegación, hero, pie
    ├── demo.css       # interfaz de la demo (tema claro)
    ├── sections.css   # funciones, arquitectura, API, CTA
    ├── data.js        # datos de ejemplo y contratos de endpoints
    ├── app.js         # navegación + demo interactiva
    └── api.js         # explorador de API
```

## Notas

- Los precios están en COP y usan formato `es-CO`.
- Las cifras (21 HU, 64 funciones, 90+ endpoints) provienen del proyecto real.
- Los datos de productos, autores y ventas son ficticios.
- La preferencia de URL base y el token se guardan en `localStorage`; se pueden
  borrar con el botón de reinicio del explorador.
- Respeta `prefers-reduced-motion` y funciona sin conexión.
