"""Candidatos fijos y confirmación."""

from __future__ import annotations

from db import get_connection
from services import auditoria, egresos as egresos_svc
from services.clasificar import ClasificacionError


def listar_candidatos(solo_pendientes: bool = False) -> list[dict]:
    with get_connection() as conn:
        sql = """
            SELECT
                c.id AS candidato_id,
                c.egreso_id,
                c.regla_detalle,
                c.centro_costo AS sugerido_cc,
                c.familia AS sugerido_familia,
                c.concepto AS sugerido_concepto,
                c.confirmado,
                e.periodo,
                e.origen,
                e.folio,
                e.numero_oc,
                e.proveedor,
                e.detalle,
                e.monto,
                e.centro_costo,
                e.familia,
                e.concepto,
                e.clasificado
            FROM candidatos c
            JOIN egresos e ON e.id = c.egreso_id
        """
        if solo_pendientes:
            sql += " WHERE c.confirmado = 0"
        sql += " ORDER BY c.confirmado ASC, c.id"
        rows = conn.execute(sql).fetchall()
        return [dict(r) for r in rows]


def confirmar(candidato_id: int, actor: str = "admin") -> dict:
    with get_connection() as conn:
        cand = conn.execute(
            "SELECT * FROM candidatos WHERE id = ?", (candidato_id,)
        ).fetchone()
        if not cand:
            raise ClasificacionError("El candidato no existe.")
        if cand["confirmado"]:
            raise ClasificacionError("El candidato ya fue confirmado.")

        egreso = conn.execute(
            "SELECT * FROM egresos WHERE id = ?", (cand["egreso_id"],)
        ).fetchone()
        if not egreso:
            raise ClasificacionError("El egreso asociado no existe.")

        pub = conn.execute(
            "SELECT 1 FROM consolidado WHERE periodo = ? LIMIT 1",
            (egreso["periodo"],),
        ).fetchone()
        if pub:
            raise ClasificacionError(
                f"El período {egreso['periodo']} ya está publicado. "
                "No se puede confirmar el candidato."
            )

        for tipo, codigo in (
            ("centro", cand["centro_costo"]),
            ("familia", cand["familia"]),
            ("concepto", cand["concepto"]),
        ):
            ok = conn.execute(
                "SELECT 1 FROM catalogos WHERE tipo = ? AND codigo = ?",
                (tipo, codigo),
            ).fetchone()
            if not ok:
                raise ClasificacionError(
                    f"Valor de catálogo inválido en candidato: {tipo}={codigo}"
                )

        pertenece = conn.execute(
            """
            SELECT 1 FROM catalogos
            WHERE tipo = 'concepto' AND codigo = ? AND padre_familia = ?
            """,
            (cand["concepto"], cand["familia"]),
        ).fetchone()
        if not pertenece:
            raise ClasificacionError(
                "El concepto sugerido no pertenece a la familia indicada."
            )

        conn.execute(
            """
            UPDATE egresos
            SET centro_costo = ?, familia = ?, concepto = ?, clasificado = 1
            WHERE id = ?
            """,
            (
                cand["centro_costo"],
                cand["familia"],
                cand["concepto"],
                cand["egreso_id"],
            ),
        )
        conn.execute(
            "UPDATE candidatos SET confirmado = 1 WHERE id = ?",
            (candidato_id,),
        )
        auditoria.registrar(
            actor,
            "confirmar_candidato",
            "candidato",
            (
                f"Candidato #{candidato_id} aplicado a egreso #{cand['egreso_id']}: "
                f"{cand['centro_costo']} / {cand['familia']} / {cand['concepto']} "
                f"({cand['regla_detalle']})"
            ),
            conn=conn,
        )
        conn.commit()

    return egresos_svc.obtener_egreso(cand["egreso_id"])
