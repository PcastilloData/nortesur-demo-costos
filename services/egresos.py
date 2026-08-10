"""Consultas y catálogos de egresos."""

from __future__ import annotations

from db import get_connection


def listar_periodos() -> list[str]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT periodo FROM egresos ORDER BY periodo DESC"
        ).fetchall()
        return [r["periodo"] for r in rows]


def listar_egresos(periodo: str | None = None) -> list[dict]:
    with get_connection() as conn:
        if periodo:
            rows = conn.execute(
                """
                SELECT * FROM egresos
                WHERE periodo = ?
                ORDER BY id
                """,
                (periodo,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM egresos ORDER BY periodo DESC, id"
            ).fetchall()
        return [dict(r) for r in rows]


def obtener_egreso(egreso_id: int) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM egresos WHERE id = ?", (egreso_id,)
        ).fetchone()
        return dict(row) if row else None


def catalogo_por_tipo(tipo: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT codigo, nombre, padre_familia
            FROM catalogos
            WHERE tipo = ?
            ORDER BY codigo
            """,
            (tipo,),
        ).fetchall()
        return [dict(r) for r in rows]


def conceptos_de_familia(familia: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT codigo, nombre, padre_familia
            FROM catalogos
            WHERE tipo = 'concepto' AND padre_familia = ?
            ORDER BY codigo
            """,
            (familia,),
        ).fetchall()
        return [dict(r) for r in rows]


def codigo_valido(tipo: str, codigo: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM catalogos WHERE tipo = ? AND codigo = ?",
            (tipo, codigo),
        ).fetchone()
        return row is not None


def concepto_pertenece_a_familia(concepto: str, familia: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT 1 FROM catalogos
            WHERE tipo = 'concepto' AND codigo = ? AND padre_familia = ?
            """,
            (concepto, familia),
        ).fetchone()
        return row is not None
