"""Clasificación manual de egresos."""

from __future__ import annotations

from db import get_connection
from services import auditoria, egresos as egresos_svc


class ClasificacionError(ValueError):
    """Transición o valores inválidos."""


def clasificar(
    egreso_id: int,
    centro_costo: str,
    familia: str,
    concepto: str,
    actor: str = "admin",
) -> dict:
    egreso = egresos_svc.obtener_egreso(egreso_id)
    if not egreso:
        raise ClasificacionError("El egreso no existe.")

    centro_costo = (centro_costo or "").strip()
    familia = (familia or "").strip()
    concepto = (concepto or "").strip()

    if not centro_costo or not familia or not concepto:
        raise ClasificacionError(
            "Debe indicar centro de costo, familia y concepto."
        )

    if not egresos_svc.codigo_valido("centro", centro_costo):
        raise ClasificacionError(f"Centro de costo inválido: {centro_costo}")
    if not egresos_svc.codigo_valido("familia", familia):
        raise ClasificacionError(f"Familia inválida: {familia}")
    if not egresos_svc.codigo_valido("concepto", concepto):
        raise ClasificacionError(f"Concepto inválido: {concepto}")
    if not egresos_svc.concepto_pertenece_a_familia(concepto, familia):
        raise ClasificacionError(
            f"El concepto {concepto} no pertenece a la familia {familia}."
        )

    # No permitir reclasificar si el período ya está publicado
    with get_connection() as conn:
        pub = conn.execute(
            "SELECT 1 FROM consolidado WHERE periodo = ? LIMIT 1",
            (egreso["periodo"],),
        ).fetchone()
        if pub:
            raise ClasificacionError(
                f"El período {egreso['periodo']} ya está publicado. "
                "No se puede modificar la clasificación."
            )

        anterior = (
            f"{egreso['centro_costo'] or '—'} / "
            f"{egreso['familia'] or '—'} / "
            f"{egreso['concepto'] or '—'}"
        )
        conn.execute(
            """
            UPDATE egresos
            SET centro_costo = ?, familia = ?, concepto = ?, clasificado = 1
            WHERE id = ?
            """,
            (centro_costo, familia, concepto, egreso_id),
        )
        auditoria.registrar(
            actor,
            "clasificar",
            "egreso",
            (
                f"Egreso #{egreso_id}: {anterior} → "
                f"{centro_costo} / {familia} / {concepto}"
            ),
            conn=conn,
        )
        conn.commit()

    return egresos_svc.obtener_egreso(egreso_id)
