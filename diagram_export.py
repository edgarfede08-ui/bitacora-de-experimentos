"""Diagramas estáticos vectoriales con la misma genealogía del mapa principal."""

import html
import textwrap
import organization
from branch_projection import project


def svg(records, record_id, visible=None):
    model = project(records, record_id)
    nodes = [n for n in model["nodes"] if visible is None or n["id"] in visible]
    children = {n["id"]: [] for n in nodes}
    for n in nodes:
        if n.get("parent") in children:
            children[n["parent"]].append(n["id"])
    positions = {}
    counter = 0

    def place(ident, depth=0):
        nonlocal counter
        ys = [place(child, depth + 1) for child in children[ident]]
        if ys:
            y = sum(ys) / len(ys)
        else:
            y = counter * 185
            counter += 1
        positions[ident] = (depth * 340 + 25, y + 35)
        return y

    for n in nodes:
        if not n.get("parent"):
            place(n["id"])
    width = max((x + 320 for x, y in positions.values()), default=500)
    height = max((y + 175 for x, y in positions.values()), default=260)
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}"><rect width="100%" height="100%" fill="#f2f8ee"/>'
    ]
    for n in nodes:
        if n.get("parent") in positions:
            x, y = positions[n["parent"]]
            u, v = positions[n["id"]]
            out.append(
                f'<path d="M{x+290},{y+70} C{x+315},{y+70} {u-25},{v+70} {u},{v+70}" fill="none" stroke="#73a47b" stroke-width="2"/>'
            )
    for n in nodes:
        x, y = positions[n["id"]]
        title = textwrap.wrap(n["title"], 29, break_long_words=True)[:3]
        date = n.get("date") or "NoDate"
        badge = " · X" + str(n["replicates"]) if n.get("replicates", 1) > 1 else ""
        out.append(
            f'<g><rect x="{x}" y="{y}" width="290" height="145" rx="12" fill="white" stroke="#a8cbb0" stroke-width="1.4"/><rect x="{x+13}" y="{y+16}" width="5" height="18" rx="2" fill="#1d5637"/>'
        )
        out.append(
            f'<text x="{x+25}" y="{y+29}" fill="#43714d" font-family="DejaVu Sans" font-size="13">{html.escape(n.get("card_label",n["kind"]))}</text>'
        )
        for j, line in enumerate(title):
            out.append(
                f'<text x="{x+15}" y="{y+55+j*20}" fill="#183f29" font-family="DejaVu Sans" font-size="16" font-weight="bold">{html.escape(line)}</text>'
            )
        out.append(
            f'<text x="{x+15}" y="{y+128}" fill="#5c7c62" font-family="DejaVu Sans" font-size="12">{html.escape(date+badge)}</text></g>'
        )
    out.append("</svg>")
    return "".join(out)


def pages(records, record_id, leaves_per_page=4):
    """Páginas de detalle: cada hoja conserva todos sus ancestros reales."""
    model = project(records, record_id)
    by = {n["id"]: n for n in model["nodes"]}
    parents = {n.get("parent") for n in model["nodes"]}
    leaves = [n["id"] for n in model["nodes"] if n["id"] not in parents]
    if len(leaves) <= leaves_per_page:
        return []
    output = []
    for start in range(0, len(leaves), leaves_per_page):
        visible = set()
        for leaf in leaves[start : start + leaves_per_page]:
            while leaf in by and leaf not in visible:
                visible.add(leaf)
                leaf = by[leaf].get("parent")
        output.append(svg(records, record_id, visible))
    return output


def export(store, record_id):
    import cairosvg
    from core import encode, now

    d = store.get(record_id)
    records = organization.projected_records(store)
    raw = svg(records, record_id)
    folder = store.root / "05_Diagramas" / record_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "Timeline.svg").write_text(raw, encoding="utf-8")
    cairosvg.svg2pdf(bytestring=raw.encode(), write_to=str(folder / "Timeline.pdf"))
    (folder / "Timeline.json").write_text(
        encode(dict(record=record_id, revision=d["_revision"], created=now()))
    )
    return dict(svg=raw, pdf=str(folder / "Timeline.pdf"), record=record_id)
