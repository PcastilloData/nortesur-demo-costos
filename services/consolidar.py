"""Publicación de consolidado e informe."""

from __future__ import annotations

from db import get_connection
from services import auditoria
from services.auditoria import now_ts
from services.clasificar import ClasificacionError


def periodo_publicado(periodo: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT 1 FROM consolidado WHERE periodo = ? LIMIT 1",
            (periodo,),
        ).fetchone()
        return row is not None


def info_publicacion(periodo: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            """
            SELECT periodo, publicado_ts, COUNT(*) AS n, SUM(monto) AS total
            FROM consolidado
            WHERE periodo = ?
            GROUP BY periodo, publicado_ts
            """,
            (periodo,),
        ).fetchone()
        return dict(row) if row else None


def egresos_pendientes_periodo(periodo: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT id, proveedor, detalle, monto, clasificado,
                   centro_costo, familia, concepto
            FROM egresos
            WHERE periodo = ? AND clasificado = 0
            ORDER BY id
            """,
            (periodo,),
        ).fetchall()
        return [dict(r) for r in rows]


def egresos_clasificados_periodo(periodo: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM egresos
            WHERE periodo = ? AND clasificado = 1
            ORDER BY id
            """,
            (periodo,),
        ).fetchall()
        return [dict(r) for r in rows]


def publicar(periodo: str, actor: str = "admin") -> dict:
    periodo = (periodo or "").strip()
    if not periodo:
        raise ClasificacionError("Debe indicar un período.")

    with get_connection() as conn:
        existe = conn.execute(
            "SELECT 1 FROM egresos WHERE periodo = ? LIMIT 1", (periodo,)
        ).fetchone()
        if not existe:
            raise ClasificacionError(f"No hay egresos para el período {periodo}.")

        ya = conn.execute(
            "SELECT 1 FROM consolidado WHERE periodo = ? LIMIT 1", (periodo,)
        ).fetchone()
        if ya:
            raise ClasificacionError(
                f"El período {periodo} ya fue publicado. "
                "El consolidado es un snapshot inmutable."
            )

        pendientes = conn.execute(
            """
            SELECT COUNT(*) AS n FROM egresos
            WHERE periodo = ? AND clasificado = 0
            """,
            (periodo,),
        ).fetchone()["n"]
        if pendientes:
            raise ClasificacionError(
                f"Quedan {pendientes} egreso(s) sin clasificar en {periodo}. "
                "Clasifique todos antes de publicar."
            )

        clasificados = conn.execute(
            """
            SELECT * FROM egresos
            WHERE periodo = ? AND clasificado = 1
            ORDER BY id
            """,
            (periodo,),
        ).fetchall()
        if not clasificados:
            raise ClasificacionError(
                f"No hay egresos clasificados para publicar en {periodo}."
            )

        # Validar que todos tengan las tres categorías
        for e in clasificados:
            if not e["centro_costo"] or not e["familia"] or not e["concepto"]:
                raise ClasificacionError(
                    f"Egreso #{e['id']} marcado como clasificado pero incompleto."
                )

        ts = now_ts()
        for e in clasificados:
            conn.execute(
                """
                INSERT INTO consolidado (
                    periodo, egreso_id, origen, folio, numero_oc, proveedor,
                    detalle, monto, centro_costo, familia, concepto, publicado_ts
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    periodo,
                    e["id"],
                    e["origen"],
                    e["folio"],
                    e["numero_oc"],
                    e["proveedor"],
                    e["detalle"],
                    e["monto"],
                    e["centro_costo"],
                    e["familia"],
                    e["concepto"],
                    ts,
                ),
            )

        total = sum(e["monto"] for e in clasificados)
        auditoria.registrar(
            actor,
            "publicar_consolidado",
            "consolidado",
            (
                f"Período {periodo} publicado: {len(clasificados)} líneas, "
                f"total {total:,.0f} CLP (snapshot inmutable)"
            ),
            conn=conn,
        )
        conn.commit()

        return {
            "periodo": periodo,
            "lineas": len(clasificados),
            "total": total,
            "publicado_ts": ts,
        }


def listar_consolidado(periodo: str) -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT * FROM consolidado
            WHERE periodo = ?
            ORDER BY id
            """,
            (periodo,),
        ).fetchall()
        return [dict(r) for r in rows]


def informe(periodo: str) -> dict:
    """Totales desde consolidado si existe; si no, desde egresos clasificados."""
    with get_connection() as conn:
        fuente = "consolidado"
        pub = conn.execute(
            "SELECT 1 FROM consolidado WHERE periodo = ? LIMIT 1", (periodo,)
        ).fetchone()

        if pub:
            base_sql = "FROM consolidado WHERE periodo = ?"
            params = (periodo,)
        else:
            fuente = "borrador"
            base_sql = (
                "FROM egresos WHERE periodo = ? AND clasificado = 1 "
                "AND centro_costo IS NOT NULL AND familia IS NOT NULL "
                "AND concepto IS NOT NULL"
            )
            params = (periodo,)

        por_cc = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT centro_costo AS clave, SUM(monto) AS total, COUNT(*) AS n
                {base_sql}
                GROUP BY centro_costo
                ORDER BY total DESC
                """,
                params,
            ).fetchall()
        ]
        por_familia = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT familia AS clave, SUM(monto) AS total, COUNT(*) AS n
                {base_sql}
                GROUP BY familia
                ORDER BY total DESC
                """,
                params,
            ).fetchall()
        ]
        por_concepto = [
            dict(r)
            for r in conn.execute(
                f"""
                SELECT concepto AS clave, SUM(monto) AS total, COUNT(*) AS n
                {base_sql}
                GROUP BY concepto
                ORDER BY total DESC
                """,
                params,
            ).fetchall()
        ]
        total_row = conn.execute(
            f"SELECT COALESCE(SUM(monto), 0) AS total, COUNT(*) AS n {base_sql}",
            params,
        ).fetchone()

        return {
            "periodo": periodo,
            "fuente": fuente,
            "publicado": bool(pub),
            "total": total_row["total"],
            "lineas": total_row["n"],
            "por_cc": por_cc,
            "por_familia": por_familia,
            "por_concepto": por_concepto,
        }
