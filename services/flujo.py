"""Pipeline de etapas del proceso de costos (fuente de verdad del diagrama)."""

from __future__ import annotations

# Etapas del flujo operativo de un período
LABEL_ETAPA = {
    "egreso": "Egreso ingresado",
    "candidato": "Candidato sugerido",
    "clasificado": "Clasificado",
    "consolidado": "Consolidado publicado",
    "informe": "Informe",
}

# origen -> destinos permitidos (misma semántica que gobierna la demo)
TRANSICIONES: dict[str, set[str]] = {
    "egreso": {"candidato", "clasificado"},
    "candidato": {"clasificado"},
    "clasificado": {"consolidado"},
    "consolidado": {"informe"},
    "informe": set(),
}

FLUJO_FELIZ = (
    "Se cargan egresos del período (OC, factura o manual). "
    "Se clasifican con centro de costo, familia y concepto "
    "(o se confirman candidatos sugeridos). "
    "Al publicar, el consolidado queda como snapshot inmutable "
    "y el informe muestra totales por dimensión. Cada cambio queda en auditoría."
)

# Capas / tablas SQLite usadas por la demo
CAPAS = [
    {
        "id": "ref",
        "nombre": "Referencia",
        "descripcion": "Catálogos controlados",
        "tablas": [("catalogos", "Centros, familias y conceptos")],
    },
    {
        "id": "plata",
        "nombre": "Trabajo",
        "descripcion": "Datos operativos del período",
        "tablas": [
            ("egresos", "Egresos a clasificar"),
            ("candidatos", "Sugerencias de clasificación"),
        ],
    },
    {
        "id": "oro",
        "nombre": "Publicado",
        "descripcion": "Snapshot inmutable",
        "tablas": [("consolidado", "Consolidado por período")],
    },
    {
        "id": "platino",
        "nombre": "Auditoría",
        "descripcion": "Trazabilidad",
        "tablas": [("auditoria", "Eventos de cambio")],
    },
]
