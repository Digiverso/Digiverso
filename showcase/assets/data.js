/* Digiverso Showcase — datos de demostración.
   Todo es local: no requiere backend ni conexión a internet. */
window.DIGIVERSO_DATA = (function () {
  "use strict";

  var meta = {
    version: "1.0.0",
    hus: 21,
    functions: 64,
    endpoints: 90,
    local: 100,
    tests: 94
  };

  var groups = {
    auth: { label: "Autenticación", color: "#a78bfa" },
    catalog: { label: "Catálogo", color: "#22d3ee" },
    commerce: { label: "Comercio", color: "#a3e635" },
    community: { label: "Comunidad", color: "#f472b6" },
    admin: { label: "Administración", color: "#fbbf24" }
  };

  var categories = [
    { id: "all", label: "Todas" },
    { id: "ilustracion", label: "Ilustración" },
    { id: "cursos", label: "Cursos" },
    { id: "diseno", label: "Diseño" },
    { id: "fotografia", label: "Fotografía" },
    { id: "audio", label: "Audio" },
    { id: "software", label: "Software" },
    { id: "ebooks", label: "Ebooks" },
    { id: "tipografia", label: "Tipografía" }
  ];

  var products = [
    {
      id: "prod_001",
      name: "Nebula · Pack de ilustraciones",
      category: "ilustracion",
      categoryName: "Ilustración",
      price: 45000,
      rating: 4.8,
      reviews: 42,
      author: "Ana Torres",
      ageMin: 0,
      ageMax: 99,
      desc: "Colección de 24 ilustraciones cósmicas en alta resolución, con versiones en PNG, PSD y fondos editables. Ideal para portadas, editoriales y contenido digital.",
      glyph: "✦",
      gradient: "g-aurora",
      tag: "Más vendido",
      format: "PNG · PSD · 4K"
    },
    {
      id: "prod_002",
      name: "React de cero a producción",
      category: "cursos",
      categoryName: "Cursos",
      price: 129900,
      rating: 4.9,
      reviews: 318,
      author: "Diego Salas",
      ageMin: 14,
      ageMax: 99,
      desc: "Curso práctico de 42 lecciones para construir aplicaciones reales con React, hooks, rutas, estado y despliegue. Incluye proyecto final y certificado.",
      glyph: "◈",
      gradient: "g-ocean",
      tag: "Top ventas",
      format: "42 lecciones · 8 h"
    },
    {
      id: "prod_003",
      name: "Identidad visual áurea",
      category: "diseno",
      categoryName: "Diseño",
      price: 89900,
      rating: 4.7,
      reviews: 76,
      author: "María López",
      ageMin: 0,
      ageMax: 99,
      desc: "Sistema de marca completo: logo editable, paleta, tipografías, manual de uso y plantillas para redes. Todo organizado en Figma y PDF.",
      glyph: "◇",
      gradient: "g-sunset",
      tag: "Nuevo",
      format: "Figma · PDF · IA"
    },
    {
      id: "prod_004",
      name: "Presets Neón Nocturno",
      category: "fotografia",
      categoryName: "Fotografía",
      price: 35000,
      rating: 4.6,
      reviews: 91,
      author: "Leo Rivas",
      ageMin: 0,
      ageMax: 99,
      desc: "24 presets para Lightroom inspirados en la ciudad de noche. Tonos fríos, luces vibrantes y grano fino listo para un clic.",
      glyph: "◎",
      gradient: "g-neon",
      tag: "",
      format: "XMP · 24 presets"
    },
    {
      id: "prod_005",
      name: "Lofi Focus · 30 pistas",
      category: "audio",
      categoryName: "Audio",
      price: 49000,
      rating: 4.8,
      reviews: 57,
      author: "Sonora Lab",
      ageMin: 0,
      ageMax: 99,
      desc: "Música instrumental sin copyright para estudiar, crear o transmitir. Incluye versiones de 30 s y 60 s para reels y videos.",
      glyph: "♫",
      gradient: "g-candy",
      tag: "Recomendado",
      format: "WAV · MP3"
    },
    {
      id: "prod_006",
      name: "Kit de iconos Orbit",
      category: "diseno",
      categoryName: "Diseño",
      price: 59900,
      rating: 4.7,
      reviews: 63,
      author: "Estudio K",
      ageMin: 0,
      ageMax: 99,
      desc: "320 iconos de trazo consistentes en SVG y fuente de iconos. Organizados por categorías y listos para interfaces.",
      glyph: "⌘",
      gradient: "g-mint",
      tag: "",
      format: "SVG · 320 iconos"
    },
    {
      id: "prod_007",
      name: "Finanzas para creativos",
      category: "ebooks",
      categoryName: "Ebooks",
      price: 39900,
      rating: 4.5,
      reviews: 120,
      author: "Camila Ruiz",
      ageMin: 12,
      ageMax: 99,
      desc: "Guía de 180 páginas para poner precio a tu trabajo, separar finanzas personales y proyectar ingresos como freelance.",
      glyph: "✎",
      gradient: "g-gold",
      tag: "",
      format: "PDF · 180 pág."
    },
    {
      id: "prod_008",
      name: "Plugin Flow para Figma",
      category: "software",
      categoryName: "Software",
      price: 79900,
      rating: 4.9,
      reviews: 204,
      author: "Pablo Gil",
      ageMin: 0,
      ageMax: 99,
      desc: "Automatiza componentes, variables y documentación dentro de Figma. Licencia por usuario con actualizaciones durante un año.",
      glyph: "⌁",
      gradient: "g-ink",
      tag: "Pro",
      format: "Plugin · v2.4"
    },
    {
      id: "prod_009",
      name: "Mockups editoriales",
      category: "diseno",
      categoryName: "Diseño",
      price: 65000,
      rating: 4.6,
      reviews: 38,
      author: "Norte Studio",
      ageMin: 0,
      ageMax: 99,
      desc: "12 escenas editables para presentar revistas, libros y empaques. Capas inteligentes, sombras realistas y luz natural.",
      glyph: "❋",
      gradient: "g-rose",
      tag: "",
      format: "PSD · 12 escenas"
    },
    {
      id: "prod_010",
      name: "Tipografía Órbita",
      category: "tipografia",
      categoryName: "Tipografía",
      price: 55000,
      rating: 4.8,
      reviews: 71,
      author: "Tipo Sur",
      ageMin: 0,
      ageMax: 99,
      desc: "Familia tipográfica variable con 8 pesos, alternativas y soporte latino extendido. Perfecta para marcas con carácter.",
      glyph: "A",
      gradient: "g-lava",
      tag: "Nueva",
      format: "OTF · Variable"
    },
    {
      id: "prod_011",
      name: "Fotografía de producto 101",
      category: "cursos",
      categoryName: "Cursos",
      price: 74900,
      rating: 4.7,
      reviews: 145,
      author: "Sara Peña",
      ageMin: 14,
      ageMax: 99,
      desc: "Aprende luz, composición y edición para fotografiar productos con recursos limitados. Incluye guía de set casero.",
      glyph: "◐",
      gradient: "g-sunset",
      tag: "",
      format: "18 lecciones · 4 h"
    },
    {
      id: "prod_012",
      name: "Pinceles texturizados",
      category: "ilustracion",
      categoryName: "Ilustración",
      price: 28000,
      rating: 4.5,
      reviews: 29,
      author: "Norte Studio",
      ageMin: 0,
      ageMax: 99,
      desc: "Set de 36 pinceles con textura de grafito, tinta y acuarela para Procreate y Photoshop. Presión y humedad configurables.",
      glyph: "❊",
      gradient: "g-mint",
      tag: "",
      format: "BRUSHSET · ABR"
    }
  ];

  var modules = [
    {
      group: "auth",
      hu: "HU-01 · HU-02",
      title: "Cuentas y sesión segura",
      desc: "Registro con verificación por correo, inicio y cierre de sesión, rotación de tokens y recuperación de contraseña.",
      icon: "shield",
      chips: ["Verificación por correo", "JWT + refresh", "Argon2", "Límite de intentos"]
    },
    {
      group: "auth",
      hu: "HU-03 · HU-04",
      title: "Perfil, roles y permisos",
      desc: "Edición de perfil y foto, consulta de permisos efectivos y asignación de roles con protección del último administrador.",
      icon: "user",
      chips: ["Perfil público", "RBAC", "Permisos efectivos", "Auditoría"]
    },
    {
      group: "auth",
      hu: "HU-05",
      title: "Notificaciones y preferencias",
      desc: "Bandeja paginada, canales configurables y retención de 30 días. Las alertas críticas de seguridad no se silencian.",
      icon: "bell",
      chips: ["Preferencias", "Bandeja", "Retención", "Críticas siempre activas"]
    },
    {
      group: "catalog",
      hu: "HU-07",
      title: "Categorías y subcategorías",
      desc: "Árbol de categorías activas con orden, jerarquía y desactivación lógica sin perder productos históricos.",
      icon: "folder",
      chips: ["Árbol jerárquico", "Orden", "Desactivación lógica", "Caché"]
    },
    {
      group: "catalog",
      hu: "HU-08",
      title: "Productos y ciclo de vida",
      desc: "Creación en borrador, edición, envío a revisión, publicación, archivo y reactivación con reglas de negocio.",
      icon: "box",
      chips: ["Borrador → publicado", "Revisión", "Archivo", "Reactivación"]
    },
    {
      group: "catalog",
      hu: "HU-09",
      title: "Medios del producto",
      desc: "Carga de imágenes y videos con orden, validación de formato y eliminación lógica. La vitrina se invalida al instante.",
      icon: "image",
      chips: ["Imágenes y video", "Orden", "Miniatura", "Límites CAT"]
    },
    {
      group: "catalog",
      hu: "HU-10",
      title: "Búsqueda, vitrina y detalle",
      desc: "Búsqueda con sinónimos y tolerancia a errores, filtros por categoría, edad y precio, vitrina cacheada y detalle con visibilidad por rol.",
      icon: "search",
      chips: ["FTS5", "Sinónimos", "Filtros AND", "Caché por categoría"]
    },
    {
      group: "catalog",
      hu: "HU-11",
      title: "Control de publicaciones",
      desc: "Cola de revisión por antigüedad, checklist de aprobación, rechazo con motivo y notificación automática al productor.",
      icon: "check",
      chips: ["Cola FIFO", "Checklist", "Aprobar / rechazar", "Evento product.reviewed"]
    },
    {
      group: "catalog",
      hu: "HU-12",
      title: "Reportes y sanciones",
      desc: "Reportes de producto, reseña o usuario con evidencia privada, decisiones auditadas e historial de sanciones.",
      icon: "flag",
      chips: ["Motivos CAT-14", "Evidencia privada", "Sanciones CAT-15", "Historial"]
    },
    {
      group: "commerce",
      hu: "HU-14",
      title: "Órdenes y pagos",
      desc: "Órdenes con precio congelado, checkout idempotente, webhook firmado con HMAC y cancelación con liberación de reserva.",
      icon: "card",
      chips: ["Idempotencia", "HMAC", "Reserva temporal", "15 % comisión"]
    },
    {
      group: "commerce",
      hu: "HU-15",
      title: "Licencias y descargas",
      desc: "Licencia de uso por compra, URL firmada con vencimiento, límite de descargas e historial paginado con auditoría.",
      icon: "download",
      chips: ["URL firmada", "TTL 10 min", "Máx. 3 descargas", "Auditoría por IP"]
    },
    {
      group: "commerce",
      hu: "HU-16",
      title: "Ventas y liquidaciones",
      desc: "Panel del productor con ventas, comisión de plataforma, neto y liquidaciones periódicas exportables a CSV.",
      icon: "chart",
      chips: ["Split 15/85", "Ventas", "Payouts", "Export CSV"]
    },
    {
      group: "community",
      hu: "HU-18",
      title: "Reseñas verificadas",
      desc: "Solo compradores con licencia vigente pueden reseñar. Promedio, distribución de estrellas y actualización de la vitrina.",
      icon: "star",
      chips: ["Compra verificada", "1 reseña por compra", "Promedio", "Distribución"]
    },
    {
      group: "community",
      hu: "HU-19 · HU-20",
      title: "Comunidad y recomendaciones",
      desc: "Seguir productores, feed de seguidos, intereses, recomendaciones sin productos comprados y notificaciones de interacción.",
      icon: "users",
      chips: ["Follow", "Feed", "Intereses", "Recomendaciones"]
    },
    {
      group: "admin",
      hu: "HU-06 · HU-13 · HU-17 · HU-21",
      title: "Parametrización versionada",
      desc: "Parámetros de autenticación, catálogo, comercio y comunidad con validación, versiones inmutables e historial auditado.",
      icon: "sliders",
      chips: ["Versiones inmutables", "Validación", "Historial", "Solo administradores"]
    }
  ];

  var producerProducts = [
    { name: "Nebula · Pack de ilustraciones", state: "publicado", sales: 42, revenue: 1890000, price: 45000, glyph: "✦", gradient: "g-aurora" },
    { name: "Identidad visual áurea", state: "publicado", sales: 21, revenue: 1887900, price: 89900, glyph: "◇", gradient: "g-sunset" },
    { name: "Presets Neón Nocturno", state: "en_revision", sales: 0, revenue: 0, price: 35000, glyph: "◎", gradient: "g-neon" },
    { name: "Pinceles texturizados", state: "borrador", sales: 0, revenue: 0, price: 28000, glyph: "❊", gradient: "g-mint" },
    { name: "Mockups editoriales", state: "archivado", sales: 12, revenue: 780000, price: 65000, glyph: "❋", gradient: "g-rose" }
  ];

  var salesWeek = [
    { day: "L", value: 38 },
    { day: "M", value: 52 },
    { day: "X", value: 44 },
    { day: "J", value: 68 },
    { day: "V", value: 84 },
    { day: "S", value: 61 },
    { day: "D", value: 92 }
  ];

  var adminQueue = [
    {
      id: "prod_012",
      name: "Pinceles texturizados",
      author: "Norte Studio",
      category: "Ilustración",
      price: 28000,
      submitted: "hace 2 h",
      glyph: "❊",
      gradient: "g-mint",
      checks: ["Licencia de uso", "Edad permitida", "Medios completos", "Contenido original"]
    },
    {
      id: "prod_013",
      name: "Plantillas de podcast",
      author: "Voz Creativa",
      category: "Diseño",
      price: 42000,
      submitted: "hace 5 h",
      glyph: "◉",
      gradient: "g-ocean",
      checks: ["Licencia de uso", "Edad permitida", "Medios completos", "Contenido original"]
    },
    {
      id: "prod_014",
      name: "Guía de fotografía móvil",
      author: "Sara Peña",
      category: "Ebooks",
      price: 31000,
      submitted: "hace 9 h",
      glyph: "◐",
      gradient: "g-gold",
      checks: ["Licencia de uso", "Edad permitida", "Medios completos", "Contenido original"]
    }
  ];

  var reports = [
    { id: "rep_014", target: "Reseña en Nebula", reason: "Lenguaje ofensivo · CAT-14", reporter: "Anónimo", when: "hace 5 h", severity: "Alta" },
    { id: "rep_015", target: "Producto: Pack de audio", reason: "Posible contenido no original", reporter: "Anónimo", when: "hace 1 día", severity: "Media" }
  ];

  var reviews = [
    { author: "Laura M.", stars: 5, text: "Las ilustraciones son increíbles y el archivo llegó perfecto. La descarga fue inmediata.", when: "hace 3 días", verified: true },
    { author: "Andrés C.", stars: 5, text: "Muy buena calidad por el precio. Me sirvieron para la portada de mi podcast.", when: "hace 1 semana", verified: true },
    { author: "Nina R.", stars: 4, text: "Hermoso pack. Me gustaría que incluyera más variaciones verticales.", when: "hace 2 semanas", verified: true }
  ];

  var feed = [
    { author: "Ana Torres", action: "publicó", product: "Nebula · Pack de ilustraciones", when: "hace 20 min", glyph: "✦", gradient: "g-aurora", likes: 24 },
    { author: "Diego Salas", action: "actualizó", product: "React de cero a producción", when: "hace 2 h", glyph: "◈", gradient: "g-ocean", likes: 15 },
    { author: "Sonora Lab", action: "publicó", product: "Lofi Focus · 30 pistas", when: "hace 4 h", glyph: "♫", gradient: "g-candy", likes: 31 }
  ];

  var endpoints = [
    {
      id: "auth-login",
      group: "auth",
      method: "POST",
      path: "/api/v1/auth/login",
      title: "Iniciar sesión",
      desc: "Valida credenciales, estado de la cuenta y emite tokens de acceso y refresco.",
      body: { correo: "ana@example.com", password: "Abcdef1!" },
      sample: {
        message: "Sesión iniciada correctamente.",
        data: {
          accessToken: "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9...",
          refreshToken: "rt_8f2c1a...",
          expiraEn: 1800,
          usuario: { id: "usr_001", rol: "consumidor" }
        },
        success: true
      }
    },
    {
      id: "auth-register",
      group: "auth",
      method: "POST",
      path: "/api/v1/auth/register",
      title: "Registrar usuario",
      desc: "Crea una cuenta pendiente de verificación y envía el enlace de confirmación por correo.",
      body: { nombre: "Ana Pérez", correo: "ana@example.com", password: "Abcdef1!", aceptar_politicas: true },
      sample: {
        message: "Registro exitoso. Revisa tu correo para verificar la cuenta.",
        data: { userId: "usr_001", correo: "ana@example.com", estado: "pendiente_verificacion", rol: "consumidor" },
        success: true
      }
    },
    {
      id: "auth-refresh",
      group: "auth",
      method: "POST",
      path: "/api/v1/auth/refresh",
      title: "Rotar refresh token",
      desc: "Revoca la sesión actual y emite un nuevo par de tokens.",
      body: { refreshToken: "rt_8f2c1a..." },
      sample: {
        message: "Sesión renovada correctamente.",
        data: { accessToken: "eyJhbGciOiJSUzI1NiIs...", refreshToken: "rt_91be7d...", expiraEn: 1800, usuario: { id: "usr_001", rol: "consumidor" } },
        success: true
      }
    },
    {
      id: "users-me",
      group: "auth",
      method: "GET",
      path: "/api/v1/users/me",
      title: "Consultar perfil propio",
      desc: "Devuelve el perfil del usuario autenticado. Requiere token Bearer.",
      auth: true,
      sample: {
        message: "Perfil consultado correctamente.",
        data: { id: "usr_001", nombre: "Ana Torres", correo: "ana@example.com", biografia: "Ilustradora digital y creadora de Nebula.", foto: null, rol: "productor", estado: "activo" },
        success: true
      }
    },
    {
      id: "users-update",
      group: "auth",
      method: "PATCH",
      path: "/api/v1/users/me",
      title: "Editar perfil",
      desc: "Actualiza nombre, biografía o foto del usuario autenticado.",
      auth: true,
      body: { nombre: "Ana Torres", biografia: "Ilustradora digital. Creando universos desde 2018." },
      sample: {
        message: "Perfil actualizado correctamente.",
        data: { id: "usr_001", nombre: "Ana Torres", biografia: "Ilustradora digital. Creando universos desde 2018.", foto: null },
        success: true
      }
    },
    {
      id: "users-permissions",
      group: "auth",
      method: "GET",
      path: "/api/v1/users/me/permissions",
      title: "Permisos efectivos",
      desc: "Consulta los permisos acumulados por los roles del usuario.",
      auth: true,
      sample: {
        message: "Permisos consultados correctamente.",
        data: { roles: ["productor"], permisos: ["catalog.products.write", "catalog.media.write", "commerce.sales.read"] },
        success: true
      }
    },
    {
      id: "users-notifications",
      group: "auth",
      method: "GET",
      path: "/api/v1/users/me/notifications",
      title: "Bandeja de notificaciones",
      desc: "Bandeja paginada con retención configurable. Las alertas críticas no se silencian.",
      auth: true,
      params: [
        { name: "pagina", in: "query", example: "1", desc: "Página base 1." },
        { name: "tamanioPagina", in: "query", example: "10", desc: "Elementos por página." }
      ],
      sample: {
        message: "Notificaciones consultadas correctamente.",
        data: {
          items: [
            { id: "not_018", tipo: "producto_aprobado", titulo: "Tu producto fue aprobado", leida: false, creadaEn: "2026-11-30T18:20:00Z" },
            { id: "not_017", tipo: "nueva_resena", titulo: "Recibiste una reseña de 5 estrellas", leida: true, creadaEn: "2026-11-29T11:05:00Z" }
          ],
          total: 2,
          pagina: 1,
          tamanioPagina: 10
        },
        success: true
      }
    },
    {
      id: "catalog-categories",
      group: "catalog",
      method: "GET",
      path: "/api/v1/catalog/categories",
      title: "Árbol de categorías",
      desc: "Devuelve el árbol de categorías activas con sus subcategorías.",
      sample: {
        message: "Categorías consultadas correctamente.",
        data: [
          { id: "cat_001", nombre: "Ilustración", estado: "activa", orden: 1, hijos: [{ id: "cat_011", nombre: "Personajes", estado: "activa", orden: 1, hijos: [] }] },
          { id: "cat_002", nombre: "Cursos", estado: "activa", orden: 2, hijos: [] }
        ],
        success: true
      }
    },
    {
      id: "catalog-products",
      group: "catalog",
      method: "GET",
      path: "/api/v1/catalog/products",
      title: "Buscar productos",
      desc: "Búsqueda paginada solo de productos publicados. Filtros combinados con AND, sinónimos y tolerancia a errores.",
      params: [
        { name: "q", in: "query", example: "ilustracion", desc: "Texto normalizado con sinónimos." },
        { name: "categoria", in: "query", example: "cat_001", desc: "Identificador de categoría activa." },
        { name: "edad", in: "query", example: "12", desc: "Edad CAT-03 entre 0 y 99." },
        { name: "precioMin", in: "query", example: "3500", desc: "Precio mínimo en COP." },
        { name: "precioMax", in: "query", example: "100000", desc: "Precio máximo en COP." },
        { name: "orden", in: "query", example: "relevancia", desc: "relevancia | fecha_desc | precio_asc..." },
        { name: "pagina", in: "query", example: "1", desc: "Página base 1." },
        { name: "tamanioPagina", in: "query", example: "8", desc: "Máximo CATALOG_MAX_PAGE_SIZE." }
      ],
      sample: {
        message: "Búsqueda realizada correctamente.",
        data: {
          items: [
            { id: "prod_001", nombre: "Nebula · Pack de ilustraciones", precio: 45000, moneda: "COP", autor: "Ana Torres", categoria: "Ilustración", categoriaId: "cat_001", calificacion: 4.8, miniatura: null, edadMinima: 0, edadMaxima: 99 },
            { id: "prod_012", nombre: "Pinceles texturizados", precio: 28000, moneda: "COP", autor: "Norte Studio", categoria: "Ilustración", categoriaId: "cat_001", calificacion: 4.5, miniatura: null, edadMinima: 0, edadMaxima: 99 }
          ],
          total: 2,
          pagina: 1,
          tamanioPagina: 8
        },
        success: true
      }
    },
    {
      id: "catalog-product-detail",
      group: "catalog",
      method: "GET",
      path: "/api/v1/catalog/products/{id}",
      title: "Detalle del producto",
      desc: "Visible para visitantes si está publicado, o para el autor, administrador o tenedor de licencia.",
      params: [{ name: "id", in: "path", example: "prod_001", desc: "Identificador del producto." }],
      sample: {
        message: "Producto consultado correctamente.",
        data: {
          id: "prod_001",
          nombre: "Nebula · Pack de ilustraciones",
          descripcion: "24 ilustraciones cósmicas en alta resolución.",
          precio: 45000,
          moneda: "COP",
          calificacion: 4.8,
          autor: "Ana Torres",
          categoria: "Ilustración",
          edadMinima: 0,
          edadMaxima: 99,
          medios: [{ id: "med_01", tipo: "imagen", url: "/media/prod_001/cover.webp", orden: 0 }],
          autorId: null,
          licencia: null
        },
        success: true
      }
    },
    {
      id: "catalog-product-create",
      group: "catalog",
      method: "POST",
      path: "/api/v1/catalog/products",
      title: "Crear producto en borrador",
      desc: "El autor se obtiene del token, nunca del cuerpo. Valida precio, edad, nombre, descripción y categorías.",
      auth: true,
      body: {
        nombre: "Nebula · Pack de ilustraciones",
        descripcion: "24 ilustraciones cósmicas en alta resolución.",
        precio: 45000,
        moneda: "COP",
        edadMinima: 0,
        edadMaxima: 99,
        categorias: ["cat_001"],
        medios: [{ tipo: "imagen", url: "/media/prod_001/cover.webp" }]
      },
      sample: {
        message: "Producto creado en borrador.",
        data: { id: "prod_001", nombre: "Nebula · Pack de ilustraciones", estado: "borrador", precio: 45000, moneda: "COP", categorias: ["cat_001"], licenciasActivas: 0 },
        success: true
      }
    },
    {
      id: "catalog-submit-review",
      group: "catalog",
      method: "POST",
      path: "/api/v1/catalog/products/{id}/submit-review",
      title: "Enviar a revisión",
      desc: "Exige al menos CAT-09 imágenes y cambia el estado a en_revision.",
      auth: true,
      params: [{ name: "id", in: "path", example: "prod_012", desc: "Producto propio." }],
      sample: {
        message: "Producto enviado a revisión.",
        data: { id: "prod_012", estadoAnterior: "borrador", estado: "en_revision", transicion: "enviar a revisión", actualizadoEn: "2026-12-01T10:15:00Z" },
        success: true
      }
    },
    {
      id: "catalog-showcase",
      group: "catalog",
      method: "GET",
      path: "/api/v1/catalog/showcase",
      title: "Vitrina por categoría",
      desc: "Vitrina agrupada por categoría y cacheada en memoria. Se invalida con cada cambio de producto.",
      sample: {
        message: "Vitrina consultada correctamente.",
        data: {
          categorias: [
            { id: "cat_001", nombre: "Ilustración", total: 2, productos: [{ id: "prod_001", nombre: "Nebula · Pack de ilustraciones", precio: 45000, calificacion: 4.8 }] },
            { id: "cat_002", nombre: "Cursos", total: 1, productos: [{ id: "prod_002", nombre: "React de cero a producción", precio: 129900, calificacion: 4.9 }] }
          ],
          total: 3
        },
        success: true
      }
    },
    {
      id: "admin-queue",
      group: "admin",
      method: "GET",
      path: "/api/v1/catalog/publication-control/queue",
      title: "Cola de revisión",
      desc: "Cola ordenada por antigüedad. Solo administradores; no pueden revisar sus propios productos.",
      auth: true,
      sample: {
        message: "Cola de revisión consultada correctamente.",
        data: {
          items: [
            { id: "prod_012", nombre: "Pinceles texturizados", autor: "Norte Studio", enviadoEn: "2026-12-01T08:00:00Z", estado: "en_revision" },
            { id: "prod_013", nombre: "Plantillas de podcast", autor: "Voz Creativa", enviadoEn: "2026-12-01T05:30:00Z", estado: "en_revision" }
          ],
          total: 2
        },
        success: true
      }
    },
    {
      id: "admin-approve",
      group: "admin",
      method: "PATCH",
      path: "/api/v1/catalog/publication-control/{id}/approve",
      title: "Aprobar publicación",
      desc: "Aprueba con checklist completo, audita la decisión y emite el evento product.reviewed.",
      auth: true,
      params: [{ name: "id", in: "path", example: "prod_012", desc: "Producto en revisión." }],
      body: { checklist: { licencia: true, edad: true, medios: true, contenido: true }, observacion: "Cumple con las políticas del catálogo." },
      sample: {
        message: "Producto aprobado y publicado.",
        data: { id: "prod_012", estadoAnterior: "en_revision", estado: "publicado", decision: "aprobado", evento: "product.reviewed" },
        success: true
      }
    },
    {
      id: "admin-reject",
      group: "admin",
      method: "PATCH",
      path: "/api/v1/catalog/publication-control/{id}/reject",
      title: "Rechazar publicación",
      desc: "Rechaza con motivo CAT-14 y observación. El productor recibe una notificación.",
      auth: true,
      params: [{ name: "id", in: "path", example: "prod_014", desc: "Producto en revisión." }],
      body: { motivo: "contenido_no_original", observacion: "El material incluye recursos de terceros sin licencia." },
      sample: {
        message: "Producto rechazado.",
        data: { id: "prod_014", estadoAnterior: "en_revision", estado: "rechazado", motivo: "contenido_no_original", notificado: true },
        success: true
      }
    },
    {
      id: "catalog-report",
      group: "catalog",
      method: "POST",
      path: "/api/v1/catalog/reports",
      title: "Reportar contenido",
      desc: "Reporta producto, reseña o usuario con motivo CAT-14 y evidencia de acceso restringido.",
      auth: true,
      body: { objetivoTipo: "producto", objetivoId: "prod_009", motivo: "contenido_no_original", descripcion: "Las imágenes parecen tomadas de otro autor.", evidencia: ["evidencia_01.png"] },
      sample: {
        message: "Reporte registrado correctamente.",
        data: { id: "rep_016", estado: "abierto", motivo: "contenido_no_original", creadoEn: "2026-12-01T10:40:00Z" },
        success: true
      }
    },
    {
      id: "commerce-order-create",
      group: "commerce",
      method: "POST",
      path: "/api/v1/commerce/orders",
      title: "Crear orden",
      desc: "Crea una orden pendiente con precio congelado, comisión y neto. El comprador se toma del token.",
      auth: true,
      body: { productId: "prod_001" },
      sample: {
        message: "Orden creada correctamente.",
        data: { id: "ord_500", productId: "prod_001", compradorId: "usr_001", precio: 45000, comision: 6750, netoProductor: 38250, estado: "pendiente", fechaExpiracion: "2026-12-01T11:10:00Z" },
        success: true
      }
    },
    {
      id: "commerce-checkout",
      group: "commerce",
      method: "POST",
      path: "/api/v1/commerce/orders/{id}/checkout",
      title: "Iniciar checkout",
      desc: "Checkout idempotente: la misma Idempotency-Key devuelve la misma respuesta sin cobrar dos veces.",
      auth: true,
      params: [{ name: "id", in: "path", example: "ord_500", desc: "Orden pendiente propia." }],
      headers: [{ name: "Idempotency-Key", example: "checkout_2026_12_01_001", desc: "Clave única del cliente." }],
      body: {},
      sample: {
        message: "Checkout iniciado correctamente.",
        data: { ordenId: "ord_500", referencia: "pay_900", url: "https://pagos.digiverso.test/checkout/pay_900", estado: "pendiente", expiraEn: "2026-12-01T11:10:00Z" },
        success: true
      }
    },
    {
      id: "commerce-purchases",
      group: "commerce",
      method: "GET",
      path: "/api/v1/commerce/purchases",
      title: "Historial de compras",
      desc: "Historial paginado y ordenado por fecha del comprador autenticado.",
      auth: true,
      params: [
        { name: "pagina", in: "query", example: "1", desc: "Página base 1." },
        { name: "tamanioPagina", in: "query", example: "10", desc: "Elementos por página." }
      ],
      sample: {
        message: "Historial consultado correctamente.",
        data: {
          items: [
            { id: "ord_500", productoId: "prod_001", producto: "Nebula · Pack de ilustraciones", total: 45000, estado: "pagada", fecha: "2026-11-28T16:40:00Z" }
          ],
          total: 1,
          pagina: 1,
          tamanioPagina: 10
        },
        success: true
      }
    },
    {
      id: "commerce-license",
      group: "commerce",
      method: "GET",
      path: "/api/v1/commerce/licenses/{id}",
      title: "Consultar licencia",
      desc: "Devuelve una licencia propia y su vigencia.",
      auth: true,
      params: [{ name: "id", in: "path", example: "lic_300", desc: "Identificador de licencia." }],
      sample: {
        message: "Licencia consultada correctamente.",
        data: { id: "lic_300", productoId: "prod_001", tipo: "uso_comercial", vigente: true, creadoEn: "2026-11-28T16:42:00Z" },
        success: true
      }
    },
    {
      id: "commerce-download",
      group: "commerce",
      method: "GET",
      path: "/api/v1/commerce/purchases/{id}/download",
      title: "Autorizar descarga",
      desc: "Genera una URL firmada con vencimiento y controla el límite de descargas.",
      auth: true,
      params: [{ name: "id", in: "path", example: "ord_500", desc: "Compra propia con licencia activa." }],
      sample: {
        message: "Descarga autorizada correctamente.",
        data: { url: "https://cdn.digiverso.test/prod_001.zip?exp=1764590000&sig=...", expiraEn: "2026-12-01T11:00:00Z", descargasRestantes: 2 },
        success: true
      }
    },
    {
      id: "commerce-sales",
      group: "commerce",
      method: "GET",
      path: "/api/v1/commerce/producer/sales",
      title: "Ventas del productor",
      desc: "Resumen de ventas, comisión y neto del productor autenticado.",
      auth: true,
      sample: {
        message: "Ventas consultadas correctamente.",
        data: { totalVentas: 128, ingresosBrutos: 4280000, comision: 642000, neto: 3638000, moneda: "COP" },
        success: true
      }
    },
    {
      id: "commerce-payouts",
      group: "commerce",
      method: "GET",
      path: "/api/v1/commerce/producer/payouts",
      title: "Liquidaciones",
      desc: "Historial de liquidaciones periódicas y su estado.",
      auth: true,
      sample: {
        message: "Liquidaciones consultadas correctamente.",
        data: { items: [{ id: "pay_021", periodo: "2026-11", neto: 3380000, estado: "programada", fechaPago: "2026-12-15" }], total: 1 },
        success: true
      }
    },
    {
      id: "community-reviews",
      group: "community",
      method: "GET",
      path: "/api/v1/community/products/{id}/reviews",
      title: "Reseñas del producto",
      desc: "Consulta paginada de reseñas visibles de un producto.",
      params: [
        { name: "id", in: "path", example: "prod_001", desc: "Identificador del producto." },
        { name: "pagina", in: "query", example: "1", desc: "Página base 1." }
      ],
      sample: {
        message: "Reseñas consultadas correctamente.",
        data: { items: [{ id: "rev_09", autor: "Laura M.", estrellas: 5, texto: "Las ilustraciones son increíbles.", verificada: true, creadaEn: "2026-11-27T09:00:00Z" }], total: 42, pagina: 1, tamanioPagina: 10 },
        success: true
      }
    },
    {
      id: "community-rating",
      group: "community",
      method: "GET",
      path: "/api/v1/community/products/{id}/rating",
      title: "Calificación promedio",
      desc: "Promedio, total y distribución de estrellas del producto.",
      params: [{ name: "id", in: "path", example: "prod_001", desc: "Identificador del producto." }],
      sample: {
        message: "Calificación consultada correctamente.",
        data: { promedio: 4.8, total: 42, distribucion: { "5": 31, "4": 8, "3": 2, "2": 1, "1": 0 } },
        success: true
      }
    },
    {
      id: "community-follow",
      group: "community",
      method: "POST",
      path: "/api/v1/community/users/{id}/follow",
      title: "Seguir usuario",
      desc: "Sigue a un productor y actualiza sus contadores.",
      auth: true,
      params: [{ name: "id", in: "path", example: "usr_002", desc: "Usuario a seguir." }],
      sample: {
        message: "Ahora sigues a Ana Torres.",
        data: { usuarioId: "usr_002", siguiendo: true, seguidores: 128 },
        success: true
      }
    },
    {
      id: "community-feed",
      group: "community",
      method: "GET",
      path: "/api/v1/community/feed/following",
      title: "Feed de seguidos",
      desc: "Feed paginado con las novedades de los usuarios que sigues.",
      auth: true,
      params: [{ name: "pagina", in: "query", example: "1", desc: "Página base 1." }],
      sample: {
        message: "Feed consultado correctamente.",
        data: { items: [{ autor: "Ana Torres", accion: "publicó", producto: "Nebula · Pack de ilustraciones", creadoEn: "2026-12-01T09:40:00Z" }], total: 3, pagina: 1 },
        success: true
      }
    },
    {
      id: "community-recommended",
      group: "community",
      method: "GET",
      path: "/api/v1/community/feed/recommended",
      title: "Recomendaciones",
      desc: "Recomienda productos publicados según intereses, sin incluir comprados ni propios.",
      auth: true,
      sample: {
        message: "Recomendaciones consultadas correctamente.",
        data: { items: [{ id: "prod_005", nombre: "Lofi Focus · 30 pistas", precio: 49000, categoria: "Audio", calificacion: 4.8 }], total: 1 },
        success: true
      }
    },
    {
      id: "admin-params-catalog",
      group: "admin",
      method: "GET",
      path: "/api/v1/admin/catalog/parameters",
      title: "Parámetros del catálogo",
      desc: "Parámetros CAT vigentes, versión y validaciones. Solo administradores.",
      auth: true,
      sample: {
        message: "Parámetros consultados correctamente.",
        data: { version: 7, vigenteDesde: "2026-11-20T12:00:00Z", parametros: { CAT_01_PRECIO_MINIMO: 3500, CAT_03_EDAD_MAXIMA: 99, CAT_09_MEDIA_MINIMA: 1 }, validaciones: { CAT_01_PRECIO_MINIMO: "entero >= 3500" } },
        success: true
      }
    },
    {
      id: "admin-params-commerce",
      group: "admin",
      method: "GET",
      path: "/api/v1/admin/commerce/parameters",
      title: "Parámetros de comercio",
      desc: "Parámetros COM vigentes: comisión, vencimientos, descargas y liquidaciones.",
      auth: true,
      sample: {
        message: "Parámetros consultados correctamente.",
        data: { version: 4, parametros: { COM_01_COMISION: 15, COM_05_ORDEN_TTL_MINUTOS: 30, COM_08_DOWNLOAD_TTL_MINUTOS: 10, COM_09_MAX_DOWNLOADS: 3 } },
        success: true
      }
    },
    {
      id: "admin-roles",
      group: "admin",
      method: "POST",
      path: "/api/v1/admin/users/{id}/roles",
      title: "Asignar rol",
      desc: "Asigna un rol permitido por AUT-09 con auditoría y protección del último administrador.",
      auth: true,
      params: [{ name: "id", in: "path", example: "usr_002", desc: "Usuario destino." }],
      body: { rol: "productor" },
      sample: {
        message: "Rol asignado correctamente.",
        data: { usuarioId: "usr_002", roles: ["consumidor", "productor"], actualizadoEn: "2026-12-01T10:50:00Z" },
        success: true
      }
    }
  ];

  return {
    meta: meta,
    groups: groups,
    categories: categories,
    products: products,
    modules: modules,
    producerProducts: producerProducts,
    salesWeek: salesWeek,
    adminQueue: adminQueue,
    reports: reports,
    reviews: reviews,
    feed: feed,
    endpoints: endpoints
  };
})();
