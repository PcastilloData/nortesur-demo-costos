"""Demo Costos — NorteSur SpA (Flask + SQLite)."""

from __future__ import annotations

from flask import Flask, flash, redirect, render_template, request, url_for

from db import init_db
from services import auditoria as auditoria_svc
from services import arquitectura as arq_svc
from services import candidatos as candidatos_svc
from services import consolidar as consolidar_svc
from services import egresos as egresos_svc
from services.clasificar import ClasificacionError, clasificar

app = Flask(__name__)
app.secret_key = "nortesur-demo-costos-local"

init_db()


@app.template_filter("clp")
def format_clp(value) -> str:
    try:
        n = float(value or 0)
    except (TypeError, ValueError):
        return "—"
    return f"${n:,.0f}".replace(",", ".")


@app.route("/")
def index():
    return redirect(url_for("egresos"))


@app.route("/egresos")
def egresos():
    periodo = request.args.get("periodo") or ""
    periodos = egresos_svc.listar_periodos()
    if not periodo and periodos:
        periodo = periodos[0]
    filas = egresos_svc.listar_egresos(periodo or None)
    return render_template(
        "egresos.html",
        egresos=filas,
        periodos=periodos,
        periodo=periodo,
        activo="egresos",
    )


@app.route("/clasificar", methods=["GET", "POST"])
@app.route("/clasificar/<int:egreso_id>", methods=["GET", "POST"])
def clasificar_view(egreso_id: int | None = None):
    periodos = egresos_svc.listar_periodos()
    periodo = request.args.get("periodo") or request.form.get("periodo") or ""
    if not periodo and periodos:
        periodo = periodos[0]

    if request.method == "POST":
        egreso_id = int(request.form.get("egreso_id") or 0)
        try:
            clasificar(
                egreso_id,
                request.form.get("centro_costo", ""),
                request.form.get("familia", ""),
                request.form.get("concepto", ""),
                actor="admin",
            )
            flash("Clasificación guardada correctamente.", "ok")
            return redirect(url_for("clasificar_view", egreso_id=egreso_id, periodo=periodo))
        except ClasificacionError as exc:
            flash(str(exc), "error")
            return redirect(
                url_for("clasificar_view", egreso_id=egreso_id or None, periodo=periodo)
            )

    pendientes = [
        e
        for e in egresos_svc.listar_egresos(periodo or None)
        if not e["clasificado"]
        or not e["centro_costo"]
        or not e["familia"]
        or not e["concepto"]
    ]
    # Incluir también clasificados del período para reclasificar (si no publicado)
    todos = egresos_svc.listar_egresos(periodo or None)

    egreso = None
    if egreso_id:
        egreso = egresos_svc.obtener_egreso(egreso_id)
        if egreso and periodo and egreso["periodo"] != periodo:
            periodo = egreso["periodo"]

    centros = egresos_svc.catalogo_por_tipo("centro")
    familias = egresos_svc.catalogo_por_tipo("familia")
    conceptos = egresos_svc.catalogo_por_tipo("concepto")

    return render_template(
        "clasificar.html",
        egreso=egreso,
        egresos=todos,
        pendientes=pendientes,
        periodos=periodos,
        periodo=periodo,
        centros=centros,
        familias=familias,
        conceptos=conceptos,
        activo="clasificar",
    )


@app.route("/candidatos", methods=["GET", "POST"])
def candidatos():
    if request.method == "POST":
        candidato_id = int(request.form.get("candidato_id") or 0)
        try:
            candidatos_svc.confirmar(candidato_id, actor="admin")
            flash("Candidato confirmado; clasificación aplicada.", "ok")
        except ClasificacionError as exc:
            flash(str(exc), "error")
        return redirect(url_for("candidatos"))

    filas = candidatos_svc.listar_candidatos()
    return render_template(
        "candidatos.html",
        candidatos=filas,
        activo="candidatos",
    )


@app.route("/consolidar", methods=["GET", "POST"])
def consolidar():
    periodos = egresos_svc.listar_periodos()
    periodo = request.args.get("periodo") or request.form.get("periodo") or ""
    if not periodo and periodos:
        periodo = periodos[0]

    if request.method == "POST":
        periodo = (request.form.get("periodo") or "").strip()
        try:
            resultado = consolidar_svc.publicar(periodo, actor="admin")
            flash(
                (
                    f"Consolidado {resultado['periodo']} publicado: "
                    f"{resultado['lineas']} líneas, "
                    f"total {resultado['total']:,.0f} CLP."
                ).replace(",", "."),
                "ok",
            )
        except ClasificacionError as exc:
            flash(str(exc), "error")
        return redirect(url_for("consolidar", periodo=periodo))

    info = consolidar_svc.info_publicacion(periodo) if periodo else None
    pendientes = (
        consolidar_svc.egresos_pendientes_periodo(periodo) if periodo else []
    )
    clasificados = (
        consolidar_svc.egresos_clasificados_periodo(periodo) if periodo else []
    )
    snapshot = consolidar_svc.listar_consolidado(periodo) if info else []

    return render_template(
        "consolidar.html",
        periodos=periodos,
        periodo=periodo,
        info=info,
        pendientes=pendientes,
        clasificados=clasificados,
        snapshot=snapshot,
        activo="consolidar",
    )


@app.route("/informe")
def informe():
    periodos = egresos_svc.listar_periodos()
    periodo = request.args.get("periodo") or ""
    if not periodo and periodos:
        periodo = periodos[0]
    data = consolidar_svc.informe(periodo) if periodo else None
    return render_template(
        "informe.html",
        periodos=periodos,
        periodo=periodo,
        data=data,
        activo="informe",
    )


@app.route("/auditoria")
def auditoria():
    eventos = auditoria_svc.listar()
    return render_template(
        "auditoria.html",
        eventos=eventos,
        activo="auditoria",
    )


@app.route("/arquitectura")
def arquitectura():
    ctx = arq_svc.contexto_vista()
    return render_template("arquitectura.html", activo="arquitectura", **ctx)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001, debug=True)
