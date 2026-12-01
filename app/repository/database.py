"""Conexión y esquema mínimo de SQLite para el módulo de catálogo."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id                 TEXT PRIMARY KEY,
    nombre             TEXT NOT NULL,
    nombre_normalizado TEXT NOT NULL,
    descripcion        TEXT,
    padre_id           TEXT REFERENCES categories(id) ON DELETE RESTRICT,
    estado             TEXT NOT NULL CHECK (estado IN ('activa', 'inactiva')),
    orden              INTEGER NOT NULL DEFAULT 0,
    ruta               TEXT NOT NULL,
    creado_en          TEXT NOT NULL,
    actualizado_en     TEXT NOT NULL,
    eliminado_en       TEXT
);

CREATE INDEX IF NOT EXISTS idx_categories_padre ON categories(padre_id);
CREATE INDEX IF NOT EXISTS idx_categories_ruta ON categories(ruta);

CREATE UNIQUE INDEX IF NOT EXISTS uq_categories_nombre_padre
    ON categories(COALESCE(padre_id, ''), nombre_normalizado);

-- Productos (HU-08). ``categoria_id`` conserva el contrato usado por HU-07
-- para comprobar que una categoría con productos activos no puede desactivarse;
-- ``categorias`` guarda la lista completa declarada por el productor.
CREATE TABLE IF NOT EXISTS productos (
    id                 TEXT PRIMARY KEY,
    categoria_id       TEXT NOT NULL REFERENCES categories(id),
    estado             TEXT NOT NULL DEFAULT 'borrador'
        CHECK (estado IN ('borrador', 'en_revision', 'publicado', 'rechazado', 'archivado')),
    activo             INTEGER NOT NULL DEFAULT 0 CHECK (activo IN (0, 1)),
    nombre             TEXT NOT NULL DEFAULT '',
    descripcion        TEXT NOT NULL DEFAULT '',
    autor_nombre       TEXT NOT NULL DEFAULT '',
    calificacion       REAL NOT NULL DEFAULT 0,
    precio             INTEGER NOT NULL DEFAULT 0,
    moneda             TEXT NOT NULL DEFAULT 'COP',
    edad_minima        INTEGER NOT NULL DEFAULT 0,
    edad_maxima        INTEGER NOT NULL DEFAULT 99,
    categorias         TEXT NOT NULL DEFAULT '[]',
    medios             TEXT NOT NULL DEFAULT '[]',
    autor_id           TEXT NOT NULL DEFAULT '',
    creado_en          TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    actualizado_en     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    estado_desde       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    archivado_en       TEXT,
    archivo_hash       TEXT,
    cambios_pendientes INTEGER NOT NULL DEFAULT 0 CHECK (cambios_pendientes IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_productos_categoria ON productos(categoria_id);
CREATE INDEX IF NOT EXISTS idx_productos_precio ON productos(precio);
CREATE INDEX IF NOT EXISTS idx_productos_edades ON productos(edad_minima, edad_maxima);

CREATE TABLE IF NOT EXISTS compras (
    id              TEXT PRIMARY KEY,
    comprador_id    TEXT NOT NULL,
    producto_id     TEXT NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    productor_id    TEXT NOT NULL,
    producto_nombre TEXT NOT NULL,
    estado_pago     TEXT NOT NULL CHECK (estado_pago IN ('pendiente', 'pagada', 'fallida')),
    precio          INTEGER NOT NULL,
    moneda          TEXT NOT NULL,
    nombre_archivo  TEXT NOT NULL,
    archivo_path    TEXT,
    descargas       INTEGER NOT NULL DEFAULT 0 CHECK (descargas >= 0),
    fecha_compra    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_compras_comprador_fecha
    ON compras(comprador_id, fecha_compra DESC, id DESC);

CREATE TABLE IF NOT EXISTS liquidaciones (
    id            TEXT PRIMARY KEY,
    productor_id  TEXT NOT NULL,
    periodo_desde TEXT NOT NULL,
    periodo_hasta TEXT NOT NULL,
    total         INTEGER NOT NULL CHECK (total >= 0),
    moneda        TEXT NOT NULL,
    estado        TEXT NOT NULL CHECK (estado IN ('pendiente', 'pagada', 'fallida')),
    creada_en     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_liquidaciones_productor_fecha
    ON liquidaciones(productor_id, creada_en DESC, id DESC);

CREATE TABLE IF NOT EXISTS ventas (
    id             TEXT PRIMARY KEY,
    orden_id       TEXT NOT NULL UNIQUE REFERENCES compras(id) ON DELETE RESTRICT,
    productor_id   TEXT NOT NULL,
    producto_id    TEXT NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    producto       TEXT NOT NULL,
    monto          INTEGER NOT NULL CHECK (monto >= 0),
    comision       INTEGER NOT NULL CHECK (comision >= 0),
    neto           INTEGER NOT NULL CHECK (neto >= 0),
    moneda         TEXT NOT NULL,
    fecha          TEXT NOT NULL,
    liquidacion_id TEXT REFERENCES liquidaciones(id) ON DELETE RESTRICT
);

CREATE INDEX IF NOT EXISTS idx_ventas_productor_fecha
    ON ventas(productor_id, fecha DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_ventas_liquidacion
    ON ventas(liquidacion_id);

CREATE TRIGGER IF NOT EXISTS trg_ventas_inmutables
BEFORE UPDATE OF orden_id, productor_id, producto_id, producto, monto, comision, neto, moneda, fecha
ON ventas
BEGIN
    SELECT RAISE(ABORT, 'Los movimientos de venta son inmutables.');
END;

CREATE TABLE IF NOT EXISTS auditoria_comercio (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entidad     TEXT NOT NULL,
    entidad_id  TEXT NOT NULL,
    accion      TEXT NOT NULL,
    actor_id    TEXT NOT NULL,
    fecha       TEXT NOT NULL,
    detalles    TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_auditoria_comercio_entidad
    ON auditoria_comercio(entidad, entidad_id, fecha);

-- Las licencias pertenecen a HU-15; HU-08 garantiza que archivar no las altera
-- y HU-10 añade ``actor_id`` para resolver la licencia del visitante autenticado.
CREATE TABLE IF NOT EXISTS licencias (
    id          TEXT PRIMARY KEY,
    producto_id TEXT NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    compra_id   TEXT REFERENCES compras(id) ON DELETE RESTRICT,
    actor_id    TEXT NOT NULL DEFAULT '',
    tipo        TEXT NOT NULL,
    condiciones TEXT NOT NULL DEFAULT 'Uso personal, sin edición ni reventa',
    vigente     INTEGER NOT NULL DEFAULT 1 CHECK (vigente IN (0, 1)),
    creado_en   TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_licencias_producto ON licencias(producto_id);

CREATE TABLE IF NOT EXISTS auditoria_descargas (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    compra_id    TEXT NOT NULL REFERENCES compras(id) ON DELETE RESTRICT,
    licencia_id  TEXT NOT NULL REFERENCES licencias(id) ON DELETE RESTRICT,
    producto_id  TEXT NOT NULL REFERENCES productos(id) ON DELETE RESTRICT,
    actor_id     TEXT NOT NULL,
    ip            TEXT NOT NULL,
    fecha         TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_auditoria_descargas_compra
    ON auditoria_descargas(compra_id, fecha);

CREATE TABLE IF NOT EXISTS audit_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    entidad     TEXT NOT NULL,
    entidad_id  TEXT NOT NULL,
    accion      TEXT NOT NULL,
    actor_id    TEXT NOT NULL,
    actor_roles TEXT NOT NULL,
    fecha       TEXT NOT NULL,
    cambios     TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_audit_entidad ON audit_log(entidad_id);

CREATE TABLE IF NOT EXISTS reportes (
    id                    TEXT PRIMARY KEY,
    contenido_id          TEXT NOT NULL,
    tipo_contenido        TEXT NOT NULL DEFAULT 'producto'
        CHECK (tipo_contenido IN ('producto', 'resena', 'usuario')),
    motivo                TEXT NOT NULL,
    evidencia             TEXT NOT NULL,
    estado                TEXT NOT NULL DEFAULT 'abierto'
        CHECK (estado IN ('abierto', 'en_revision', 'desestimado', 'sancionado')),
    reportante_id         TEXT NOT NULL,
    fecha                 TEXT NOT NULL,
    actualizado_en        TEXT NOT NULL,
    decision              TEXT,
    observacion           TEXT,
    sancion_id            TEXT,
    reportante_notificado INTEGER NOT NULL DEFAULT 0 CHECK (reportante_notificado IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_reportes_estado ON reportes(estado, fecha);
CREATE INDEX IF NOT EXISTS idx_reportes_contenido ON reportes(contenido_id);
CREATE INDEX IF NOT EXISTS idx_reportes_reportante ON reportes(reportante_id);

CREATE TABLE IF NOT EXISTS sanciones (
    id               TEXT PRIMARY KEY,
    reporte_id       TEXT NOT NULL REFERENCES reportes(id),
    tipo             TEXT NOT NULL
        CHECK (tipo IN ('advertencia', 'suspension_temporal', 'suspension_definitiva', 'retiro_contenido')),
    duracion_dias    INTEGER,
    usuario_afectado TEXT NOT NULL,
    contenido_id     TEXT NOT NULL,
    evidencia        TEXT NOT NULL DEFAULT '[]',
    observacion      TEXT NOT NULL DEFAULT '',
    fecha            TEXT NOT NULL,
    apelable         INTEGER NOT NULL DEFAULT 1 CHECK (apelable IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_sanciones_reporte ON sanciones(reporte_id);
CREATE INDEX IF NOT EXISTS idx_sanciones_usuario ON sanciones(usuario_afectado);

-- Parámetros de autenticación (HU-06). Cada versión es inmutable: las
-- actualizaciones insertan una fila nueva con los valores anteriores.
CREATE TABLE IF NOT EXISTS auth_parameter_versions (
    version        INTEGER PRIMARY KEY,
    vigente_desde  TEXT NOT NULL,
    modulo         TEXT NOT NULL,
    actor_id       TEXT NOT NULL,
    actor_roles    TEXT NOT NULL,
    motivo         TEXT NOT NULL DEFAULT '',
    anteriores     TEXT NOT NULL DEFAULT '{}',
    valores        TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_auth_parameter_versions_modulo
    ON auth_parameter_versions(modulo, version DESC);

-- Parámetros comerciales (HU-17), aislados de las versiones AUT.
CREATE TABLE IF NOT EXISTS commerce_parameter_versions (
    version        INTEGER PRIMARY KEY,
    vigente_desde  TEXT NOT NULL,
    modulo         TEXT NOT NULL CHECK (modulo = 'comercio'),
    actor_id       TEXT NOT NULL,
    actor_roles    TEXT NOT NULL,
    motivo         TEXT NOT NULL DEFAULT '',
    anteriores     TEXT NOT NULL DEFAULT '{}',
    valores        TEXT NOT NULL
);

-- Reseñas visibles de productos (HU-18). La unicidad por usuario/producto es
-- configurable por COMU-03 y se aplica transaccionalmente en el repositorio.
CREATE TABLE IF NOT EXISTS reviews (
    id             TEXT PRIMARY KEY,
    producto_id    TEXT NOT NULL REFERENCES productos(id) ON DELETE CASCADE,
    usuario_id     TEXT NOT NULL,
    calificacion   INTEGER NOT NULL CHECK (calificacion BETWEEN 1 AND 5),
    texto          TEXT NOT NULL,
    fecha          TEXT NOT NULL,
    visible        INTEGER NOT NULL DEFAULT 1 CHECK (visible IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_reviews_producto_visibilidad_fecha
    ON reviews(producto_id, visible, fecha DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_reviews_usuario_producto
    ON reviews(usuario_id, producto_id);
"""


# Columnas añadidas en HU-08 a una tabla ``productos`` creada por HU-07.
# SQLite no permite ``ALTER TABLE ... IF NOT EXISTS``, por lo que se aplican de
# forma idempotente consultando ``PRAGMA table_info``.
_PRODUCT_MIGRATIONS: tuple[tuple[str, str], ...] = (
    ("nombre", "TEXT NOT NULL DEFAULT ''"),
    ("descripcion", "TEXT NOT NULL DEFAULT ''"),
    ("autor_nombre", "TEXT NOT NULL DEFAULT ''"),
    ("calificacion", "REAL NOT NULL DEFAULT 0"),
    ("precio", "INTEGER NOT NULL DEFAULT 0"),
    ("moneda", "TEXT NOT NULL DEFAULT 'COP'"),
    ("edad_minima", "INTEGER NOT NULL DEFAULT 0"),
    ("edad_maxima", "INTEGER NOT NULL DEFAULT 99"),
    ("categorias", "TEXT NOT NULL DEFAULT '[]'"),
    ("medios", "TEXT NOT NULL DEFAULT '[]'"),
    ("autor_id", "TEXT NOT NULL DEFAULT ''"),
    ("creado_en", "TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP"),
    ("actualizado_en", "TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP"),
    ("estado_desde", "TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP"),
    ("archivado_en", "TEXT"),
    ("archivo_hash", "TEXT"),
    ("cambios_pendientes", "INTEGER NOT NULL DEFAULT 0"),
)


class Database:
    """Fábrica de conexiones SQLite con inicialización idempotente."""

    def __init__(self, path: Path) -> None:
        self.path = path
        # FTS5 no viene habilitado en todas las compilaciones de SQLite; si no
        # está disponible se usa un índice relacional simple con el mismo texto.
        self.fts5_available = True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as connection:
            connection.executescript(SCHEMA)
            existing = {
                row["name"] for row in connection.execute("PRAGMA table_info(productos)")
            }
            for column, definition in _PRODUCT_MIGRATIONS:
                if column not in existing:
                    connection.execute(
                        f"ALTER TABLE productos ADD COLUMN {column} {definition}"
                    )
            licencias_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(licencias)")
            }
            if "actor_id" not in licencias_columns:
                connection.execute(
                    "ALTER TABLE licencias ADD COLUMN actor_id TEXT NOT NULL DEFAULT ''"
                )
            if "compra_id" not in licencias_columns:
                connection.execute(
                    "ALTER TABLE licencias ADD COLUMN compra_id TEXT REFERENCES compras(id)"
                )
            if "condiciones" not in licencias_columns:
                connection.execute(
                    "ALTER TABLE licencias ADD COLUMN condiciones TEXT NOT NULL "
                    "DEFAULT 'Uso personal, sin edición ni reventa'"
                )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_licencias_actor "
                "ON licencias(producto_id, actor_id, vigente)"
            )
            connection.execute(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_licencias_compra "
                "ON licencias(compra_id) WHERE compra_id IS NOT NULL"
            )
            purchase_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(compras)")
            }
            for column, definition in (
                ("productor_id", "TEXT NOT NULL DEFAULT ''"),
                ("producto_nombre", "TEXT NOT NULL DEFAULT ''"),
            ):
                if column not in purchase_columns:
                    connection.execute(
                        f"ALTER TABLE compras ADD COLUMN {column} {definition}"
                    )
            connection.execute(
                """
                UPDATE compras
                SET productor_id = (
                        SELECT autor_id FROM productos WHERE productos.id = compras.producto_id
                    ),
                    producto_nombre = (
                        SELECT nombre FROM productos WHERE productos.id = compras.producto_id
                    )
                WHERE productor_id = '' OR producto_nombre = ''
                """
            )
            # Estos índices dependen de columnas añadidas arriba, por lo que no
            # pueden formar parte del ``executescript`` inicial.
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_productos_estado ON productos(estado)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_productos_autor ON productos(autor_id)"
            )
            self._init_search_index(connection)

    def _init_search_index(self, connection: sqlite3.Connection) -> None:
        existente = connection.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'productos_busqueda'"
        ).fetchone()
        if existente is not None:
            self.fts5_available = "virtual table" in existente["sql"].lower()
            return
        try:
            connection.execute(
                "CREATE VIRTUAL TABLE IF NOT EXISTS productos_busqueda USING fts5("
                "id UNINDEXED, texto, tokenize='unicode61 remove_diacritics 2')"
            )
        except sqlite3.OperationalError:
            self.fts5_available = False
            connection.execute(
                "CREATE TABLE IF NOT EXISTS productos_busqueda ("
                "id TEXT PRIMARY KEY, texto TEXT NOT NULL)"
            )

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
