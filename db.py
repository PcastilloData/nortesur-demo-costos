"""Acceso a SQLite y semilla inicial — NorteSur SpA."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "costos.sqlite3"


def get_connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """Crea tablas y carga seed si la base está vacía."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with get_connection() as conn:
        _create_schema(conn)
        count = conn.execute("SELECT COUNT(*) AS n FROM egresos").fetchone()["n"]
        if count == 0:
            _seed(conn)
            conn.commit()


def _create_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS egresos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            periodo TEXT NOT NULL,
            origen TEXT NOT NULL CHECK (origen IN ('oc', 'factura', 'manual')),
            folio TEXT,
            numero_oc TEXT,
            proveedor TEXT NOT NULL,
            detalle TEXT NOT NULL,
            monto REAL NOT NULL,
            centro_costo TEXT,
            familia TEXT,
            concepto TEXT,
            clasificado INTEGER NOT NULL DEFAULT 0 CHECK (clasificado IN (0, 1))
        );

        CREATE TABLE IF NOT EXISTS catalogos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tipo TEXT NOT NULL CHECK (tipo IN ('centro', 'familia', 'concepto')),
            codigo TEXT NOT NULL,
            nombre TEXT NOT NULL,
            padre_familia TEXT,
            UNIQUE (tipo, codigo)
        );

        CREATE TABLE IF NOT EXISTS candidatos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            egreso_id INTEGER NOT NULL UNIQUE,
            regla_detalle TEXT NOT NULL,
            centro_costo TEXT NOT NULL,
            familia TEXT NOT NULL,
            concepto TEXT NOT NULL,
            confirmado INTEGER NOT NULL DEFAULT 0 CHECK (confirmado IN (0, 1)),
            FOREIGN KEY (egreso_id) REFERENCES egresos(id)
        );

        CREATE TABLE IF NOT EXISTS consolidado (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            periodo TEXT NOT NULL,
            egreso_id INTEGER NOT NULL,
            origen TEXT NOT NULL,
            folio TEXT,
            numero_oc TEXT,
            proveedor TEXT NOT NULL,
            detalle TEXT NOT NULL,
            monto REAL NOT NULL,
            centro_costo TEXT NOT NULL,
            familia TEXT NOT NULL,
            concepto TEXT NOT NULL,
            publicado_ts TEXT NOT NULL,
            UNIQUE (periodo, egreso_id)
        );

        CREATE TABLE IF NOT EXISTS auditoria (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            actor TEXT NOT NULL,
            accion TEXT NOT NULL,
            entidad TEXT NOT NULL,
            detalle TEXT NOT NULL,
            ts TEXT NOT NULL
        );
        """
    )
    conn.commit()


def _seed(conn: sqlite3.Connection) -> None:
    catalogos = [
        ("centro", "CC-ADMIN", "Administración", None),
        ("centro", "CC-OBRA-01", "Obra Norte 01", None),
        ("centro", "CC-LOGISTICA", "Logística", None),
        ("familia", "FAM-SERV", "Servicios", None),
        ("familia", "FAM-MAT", "Materiales", None),
        ("familia", "FAM-ARRIENDO", "Arriendos", None),
        ("familia", "FAM-PERSONAL", "Personal externo", None),
        ("concepto", "CON-ASEO", "Aseo y limpieza", "FAM-SERV"),
        ("concepto", "CON-TRANSP", "Transporte", "FAM-SERV"),
        ("concepto", "CON-HORM", "Hormigón", "FAM-MAT"),
        ("concepto", "CON-FIERRO", "Fierro y acero", "FAM-MAT"),
        ("concepto", "CON-ANDAM", "Andamios", "FAM-ARRIENDO"),
        ("concepto", "CON-EQP", "Equipos menores", "FAM-ARRIENDO"),
        ("concepto", "CON-SEG", "Seguridad industrial", "FAM-PERSONAL"),
        ("concepto", "CON-CONS", "Consultoría", "FAM-SERV"),
    ]
    conn.executemany(
        "INSERT INTO catalogos (tipo, codigo, nombre, padre_familia) VALUES (?, ?, ?, ?)",
        catalogos,
    )

    egresos = [
        (
            "2026-07",
            "oc",
            None,
            "OC-2401",
            "Constructora Andina Ltda.",
            "Suministro hormigón H30 obra norte",
            4_850_000,
            "CC-OBRA-01",
            "FAM-MAT",
            "CON-HORM",
            1,
        ),
        (
            "2026-07",
            "factura",
            "F-8891",
            None,
            "Limpieza Austral SpA",
            "Servicio de aseo oficinas administrativas julio",
            620_000,
            "CC-ADMIN",
            "FAM-SERV",
            "CON-ASEO",
            1,
        ),
        (
            "2026-07",
            "oc",
            None,
            "OC-2408",
            "Aceros del Pacífico S.A.",
            "Barras de fierro 16mm",
            3_210_000,
            None,
            None,
            None,
            0,
        ),
        (
            "2026-07",
            "manual",
            "MAN-017",
            None,
            "Transportes Valle Sur",
            "Fletes materiales a faena",
            890_000,
            "CC-LOGISTICA",
            "FAM-SERV",
            "CON-TRANSP",
            1,
        ),
        (
            "2026-07",
            "factura",
            "F-9022",
            "OC-2410",
            "Arriendos Maipo SpA",
            "Arriendo andamios tubular 30 días",
            1_450_000,
            None,
            None,
            None,
            0,
        ),
        (
            "2026-07",
            "oc",
            None,
            "OC-2415",
            "Seguridad Norte Ltda.",
            "Guardias de seguridad obra julio",
            2_100_000,
            "CC-OBRA-01",
            "FAM-PERSONAL",
            "CON-SEG",
            1,
        ),
        (
            "2026-08",
            "factura",
            "F-9105",
            None,
            "Consultora Horizonte",
            "Asesoría técnica de terreno",
            1_780_000,
            None,
            None,
            None,
            0,
        ),
        (
            "2026-08",
            "oc",
            None,
            "OC-2501",
            "Equipos Cordillera SpA",
            "Arriendo compactadora vibratoria",
            540_000,
            "CC-OBRA-01",
            "FAM-ARRIENDO",
            "CON-EQP",
            1,
        ),
        (
            "2026-08",
            "manual",
            "MAN-021",
            None,
            "Limpieza Austral SpA",
            "Servicio de aseo oficinas administrativas agosto",
            620_000,
            None,
            None,
            None,
            0,
        ),
        (
            "2026-08",
            "factura",
            "F-9188",
            "OC-2504",
            "Aceros del Pacífico S.A.",
            "Mallas ACMA y alambres",
            975_000,
            "CC-OBRA-01",
            "FAM-MAT",
            "CON-FIERRO",
            1,
        ),
        (
            "2026-08",
            "oc",
            None,
            "OC-2507",
            "Transportes Valle Sur",
            "Retiro escombros faena",
            410_000,
            "CC-LOGISTICA",
            None,
            None,
            0,
        ),
        (
            "2026-08",
            "factura",
            "F-9201",
            None,
            "Papelería Centro SpA",
            "Insumos de oficina administrativos",
            185_000,
            "CC-ADMIN",
            "FAM-MAT",
            None,
            0,
        ),
    ]
    conn.executemany(
        """
        INSERT INTO egresos (
            periodo, origen, folio, numero_oc, proveedor, detalle, monto,
            centro_costo, familia, concepto, clasificado
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        egresos,
    )

    # ids autoincrement: 5=andamios, 7=consultoría, 9=aseo agosto
    conn.executemany(
        """
        INSERT INTO candidatos (
            egreso_id, regla_detalle, centro_costo, familia, concepto, confirmado
        ) VALUES (?, ?, ?, ?, ?, ?)
        """,
        [
            (
                5,
                "Detalle contiene 'andamios' → arriendo obra",
                "CC-OBRA-01",
                "FAM-ARRIENDO",
                "CON-ANDAM",
                0,
            ),
            (
                7,
                "Proveedor Consultora Horizonte → consultoría admin",
                "CC-ADMIN",
                "FAM-SERV",
                "CON-CONS",
                0,
            ),
            (
                9,
                "Proveedor fijo: Limpieza Austral SpA → aseo admin",
                "CC-ADMIN",
                "FAM-SERV",
                "CON-ASEO",
                0,
            ),
        ],
    )

    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    conn.execute(
        """
        INSERT INTO auditoria (actor, accion, entidad, detalle, ts)
        VALUES (?, ?, ?, ?, ?)
        """,
        (
            "sistema",
            "seed",
            "base",
            "Carga inicial de egresos, catálogos y candidatos NorteSur SpA",
            ts,
        ),
    )
