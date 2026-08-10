"""Auditoría de cambios."""

from __future__ import annotations

from datetime import datetime, timezone

from db import get_connection


def now_ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def registrar(
    actor: str,
    accion: str,
    entidad: str,
    detalle: str,
    conn=None,
) -> None:
    owns = conn is None
    if owns:
        conn = get_connection()
    try:
        conn.execute(
            """
            INSERT INTO auditoria (actor, accion, entidad, detalle, ts)
            VALUES (?, ?, ?, ?, ?)
            """,
            (actor, accion, entidad, detalle, now_ts()),
        )
        if owns:
            conn.commit()
    finally:
        if owns:
            conn.close()


def listar(limit: int = 200) -> list:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, actor, accion, entidad, detalle, ts
            FROM auditoria
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]
