"""Protocolo → productos reales → derivados → series por caracterización."""

import acquisitions
import organization
import genealogy


def project(records, selected, include_files=False):
    by_id = {d["id"]: d for d in records}
    chosen = {selected} if selected else set()
    changed = True
    while changed:
        changed = False
        for d in records:
            if d["id"] not in chosen and any(p in chosen for p in genealogy.parents(d)):
                chosen.add(d["id"])
                changed = True
    nodes = []
    quarantined = []
    event_nodes = {}
    sample_nodes = {}
    record_nodes = {}

    def add(**node):
        nodes.append(node)
        return node

    for d in sorted(
        [by_id[r] for r in chosen], key=lambda d: (d.get("date") or "9999", d["id"])
    ):
        rid = "r_" + d["id"]
        record_nodes[d["id"]] = rid
        root = add(
            id=rid,
            parent=None,
            kind="record",
            title=d["name"],
            date=d.get("date", ""),
            record_id=d["id"],
            sample_id="",
            card_label=(
                "Protocolo de síntesis" if d["category"] == "sintesis" else "Registro"
            ),
            caption=d.get("compound", ""),
            observation=d.get("observations") or d.get("notes", ""),
            detail=d.get("conditions", ""),
            data_ids=[f["id"] for f in __import__("protocol_media").images(d)],
            notebook_ids=[],
            protocol_media=True,
            workflow_status=d.get("workflow_status", ""),
            category=d["category"],
            ticket_rows=[["Protocolo", d.get("conditions") or "Por completar"]],
        )
        samples = {s["id"]: s for s in d["samples"]}
        er = organization.rules(d)["event_rules"]
        for s in d["samples"]:
            canonical = organization.canonical(d, s["id"])
            if organization.sample_status(d, s["id"]) == "unassigned":
                quarantined.append(
                    dict(record_id=d["id"], sample_id=s["id"], label=s["name"])
                )
                continue
            if canonical != s["id"]:
                continue
            rule = organization.sample_rule(d, s["id"])
            parent_id = rule.get("parent", s.get("parent"))
            parent_id = organization.canonical(d, parent_id) if parent_id else ""
            node_id = "s_" + d["id"] + "_" + s["id"]
            sample_nodes[(d["id"], s["id"])] = node_id
            producing = next(
                (e for e in d["events"] if e.get("output_sample_id") == s["id"]), None
            )
            role = rule.get("role") or (
                "wash"
                if producing and producing.get("activity_type") == "purificacion"
                else "preparation" if parent_id else "product"
            )
            add(
                id=node_id,
                parent=("s_" + d["id"] + "_" + parent_id) if parent_id else rid,
                kind="sample",
                title=rule.get("label") or s["name"],
                date=s.get("date", ""),
                record_id=d["id"],
                sample_id=s["id"],
                event_id=(producing or {}).get("id", ""),
                event_ids=[producing["id"]] if producing else [],
                card_label={
                    "wash": "Muestra lavada",
                    "preparation": "Preparación de muestra",
                    "product": "Producto obtenido",
                    "mother_alias": "Coloide madre",
                    "unconfirmed": "Etiqueta por confirmar",
                }.get(role, role),
                activity_type=(producing or {}).get("activity_type", ""),
                caption=(
                    "Muestra madre · sin lavar"
                    if not parent_id
                    else (producing or {}).get("kind") or s.get("kind", "")
                ),
                observation=s.get("notes") or (producing or {}).get("observations", ""),
                detail=s.get("conditions", ""),
                notebook_ids=[],
                data_ids=[],
                ticket_rows=[
                    ["Muestra", rule.get("label") or s["name"]],
                    ["Condiciones", s.get("conditions") or "Sin especificar"],
                ],
            )
            if producing:
                event_nodes[(d["id"], producing["id"])] = node_id
            if not parent_id and not root["sample_id"]:
                root["sample_id"] = s["id"]
        for s in d["samples"]:
            canonical = organization.canonical(d, s["id"])
            if (d["id"], canonical) in sample_nodes:
                sample_nodes[(d["id"], s["id"])] = sample_nodes[(d["id"], canonical)]
        last = {}
        for g in acquisitions.groups(d):
            sid = g["sample_id"]
            parent = sample_nodes.get((d["id"], sid), rid)
            branch = (sid, g["kind"])
            if g["date"] and branch in last:
                parent = last[branch]
            if g["date"]:
                last[branch] = g["id"]
            e = g["events"][0]
            ticket = d.get("_tickets", {}).get(g["id"]) or __import__(
                "measurement_summary"
            ).basic(d, g)
            attached = [f for f in d["files"] if f["event"] in g["event_ids"]]
            collections = [
                f
                for f in attached
                if f.get("role") == "notebook"
                and f["name"] == "Conjunto.nb"
                and set(f.get("source_ids", [])) == {f["id"] for f in g["files"]}
            ]
            notebooks = collections[-1:] or [
                f for f in attached if f["name"].lower().endswith(".nb")
            ]
            observation = "\n\n".join(
                e.get("observations") or e.get("notes", "") for e in g["events"]
            )
            add(
                id=g["id"],
                parent=parent,
                kind="event",
                record_id=d["id"],
                sample_id=sid,
                event_id=e["id"],
                event_ids=g["event_ids"],
                title=g["title"],
                heading=g["kind"],
                date=g["date"],
                date_basis=g["date_basis"],
                date_confirmed=g["date_confirmed"],
                card_label=g["kind"],
                activity_type=e.get("activity_type", "caracterizacion"),
                workflow_status=(e.get("workflow_status", "") if len(g["events"]) == 1 or len({x.get("workflow_status") for x in g["events"]}) == 1 else "Estados mixtos"),
                caption=organization.sample_rule(d, sid).get("label")
                or samples.get(sid, {}).get("name", ""),
                observation=observation,
                detail=e.get("conditions", ""),
                notebook_ids=[f["id"] for f in notebooks],
                data_ids=[f["id"] for f in g["files"]],
                ticket_rows=ticket["rows"],
                spectral_metrics=ticket.get("spectral_metrics", []),
                replicates=g["replicates"],
                replicate_details=[
                    dict(
                        event_id=e["id"],
                        date=acquisitions.measurement_date(d, e),
                        label=e.get("name") or e["kind"],
                        notes=e.get("observations") or e.get("notes", ""),
                        files=[
                            dict(id=f["id"], name=f["name"])
                            for f in g["files"]
                            if f["event"] == e["id"]
                        ],
                    )
                    for e in g["events"]
                ],
            )
            for eid in g["event_ids"]:
                event_nodes[(d["id"], eid)] = g["id"]
        # Actividades sin salida explícita se mantienen como pasos del producto.
        for e in d["events"]:
            if e.get("activity_type") == "documentacion_protocolo":
                continue
            if (d["id"], e["id"]) in event_nodes or er.get(e["id"], {}).get(
                "status"
            ) == "unassigned":
                continue
            if organization.sample_status(d, e.get("sample")) == "unassigned":
                continue
            node_id = "e_" + d["id"] + "_" + e["id"]
            event_nodes[(d["id"], e["id"])] = node_id
            add(
                id=node_id,
                parent=sample_nodes.get((d["id"], e.get("sample")), rid),
                kind="event",
                title=e["kind"],
                date=e.get("date", ""),
                record_id=d["id"],
                sample_id=e.get("sample"),
                event_id=e["id"],
                event_ids=[e["id"]],
                caption="",
                card_label=e["kind"],
                workflow_status=e.get("workflow_status", ""),
                observation=e.get("notes", ""),
                detail=e.get("conditions", ""),
                notebook_ids=[],
                data_ids=[],
            )
    for d in (by_id[i] for i in chosen):
        root = next(n for n in nodes if n["id"] == record_nodes[d["id"]])
        parent = next((p for p in genealogy.parents(d) if p in chosen), "")
        if parent:
            link = next(
                (l for l in d.get("precursor_links", []) if l["record_id"] == parent),
                {},
            )
            root["parent"] = (
                event_nodes.get((parent, link.get("event_id")))
                or sample_nodes.get((parent, link.get("sample_id")))
                or record_nodes[parent]
            )
    if include_files:
        for d in (by_id[i] for i in chosen):
            for f in d["files"]:
                parent = event_nodes.get((d["id"], f["event"]))
                if parent:
                    nodes.append(
                        dict(
                            id="f_" + d["id"] + "_" + f["id"],
                            parent=parent,
                            kind="file",
                            title=f["name"],
                            date="",
                            record_id=d["id"],
                            file_id=f["id"],
                            card_label="Archivo",
                            caption="",
                            notebook_ids=(
                                [f["id"]] if f["name"].lower().endswith(".nb") else []
                            ),
                            data_ids=[f["id"]],
                            detail="SHA-256: " + f["sha256"],
                        )
                    )
    valid = {n["id"] for n in nodes}
    for n in nodes:
        if n.get("parent") and n["parent"] not in valid:
            raise ValueError("Falta el origen de una muestra en la organización.")
    return dict(
        nodes=nodes,
        record_count=len(chosen),
        undated=sum(not n.get("date") for n in nodes),
        scope="branch",
        quarantined=quarantined,
        version=2,
    )
