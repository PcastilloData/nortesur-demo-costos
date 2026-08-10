"""Genera diagramas Mermaid a partir de las constantes de flujo."""

from __future__ import annotations

from services.flujo import CAPAS, FLUJO_FELIZ, LABEL_ETAPA, TRANSICIONES


def _node_id(estado: str) -> str:
    return "n_" + "".join(ch if ch.isalnum() else "_" for ch in estado)


def mermaid_flujo(transiciones: dict | None = None, labels: dict | None = None) -> str:
    """Construye un flowchart Mermaid desde el mapa de transiciones."""
    trans = transiciones if transiciones is not None else TRANSICIONES
    labs = labels if labels is not None else LABEL_ETAPA
    lines = [
        "flowchart TB",
        "  classDef ok fill:#E8F5E9,stroke:#2E7D32,color:#1a2332",
        "  classDef work fill:#E3F2FD,stroke:#1565C0,color:#1a2332",
        "  classDef opt fill:#FFF8E1,stroke:#F9A825,color:#1a2332",
    ]
    declarados: set[str] = set()
    for origen, destinos in trans.items():
        oid = _node_id(origen)
        olabel = labs.get(origen, origen).replace('"', "'")
        if oid not in declarados:
            cls = "opt" if origen == "candidato" else "work"
            if origen == "informe":
                cls = "ok"
            lines.append(f'  {oid}["{olabel}"]:::{cls}')
            declarados.add(oid)
        for destino in sorted(destinos):
            did = _node_id(destino)
            dlabel = labs.get(destino, destino).replace('"', "'")
            if did not in declarados:
                cls = "ok" if destino in {"informe", "consolidado"} else "work"
                if destino == "candidato":
                    cls = "opt"
                lines.append(f'  {did}["{dlabel}"]:::{cls}')
                declarados.add(did)
            lines.append(f"  {oid} --> {did}")
    return "\n".join(lines)


def mermaid_capas(capas: list | None = None) -> str:
    """Diagrama de capas y tablas SQLite."""
    capas = capas if capas is not None else CAPAS
    lines = ["flowchart LR"]
    prev = None
    for capa in capas:
        cid = _node_id(capa["id"])
        tablas = "<br/>".join(f"{t[0]}" for t in capa["tablas"])
        label = f"{capa['nombre']}<br/>{tablas}".replace('"', "'")
        lines.append(f'  {cid}["{label}"]')
        if prev:
            lines.append(f"  {prev} --> {cid}")
        prev = cid
    return "\n".join(lines)


def contexto_vista() -> dict:
    return {
        "titulo": "Arquitectura — Costos",
        "subtitulo": "Flujo del período y capas de datos SQLite",
        "flujo_feliz": FLUJO_FELIZ,
        "mermaid_flujo": mermaid_flujo(),
        "mermaid_capas": mermaid_capas(),
        "capas": CAPAS,
        "transiciones": [
            {
                "origen": LABEL_ETAPA.get(o, o),
                "destino": LABEL_ETAPA.get(d, d),
            }
            for o, dests in TRANSICIONES.items()
            for d in sorted(dests)
        ],
    }
