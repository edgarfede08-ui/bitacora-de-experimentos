"""Tema verde solicitado; migración visual única, sin tocar fichas científicas."""

import json

GREEN = ["#1d5637", "#6ca478", "#36754d", "#acd0a8", "#547b52", "#83b49a", "#315f4c"]
BACKGROUND = "#f3f8ef"


def apply_green(db):
    if db.execute(
        "SELECT 1 FROM journal_preferences WHERE id=?", ("theme-green-v1",)
    ).fetchone():
        return
    for ident, encoded in db.execute("SELECT id,data FROM journals").fetchall():
        d = json.loads(encoded)
        d.update(
            palette=list(GREEN[:5]),
            background=BACKGROUND,
            _revision=d.get("_revision", 0) + 1,
        )
        db.execute(
            "UPDATE journals SET data=? WHERE id=?",
            (json.dumps(d, ensure_ascii=False), ident),
        )
    row = db.execute('SELECT data FROM configuration WHERE id="main"').fetchone()
    if row:
        cfg = json.loads(row[0])
        cfg["_revision"] += 1
        for style in cfg["plot_styles"].values():
            style["colors"] = list(GREEN)
        for style in cfg.get("series_styles", {}).values():
            if "color" in style:
                style["color"] = GREEN[0]
        db.execute(
            'UPDATE configuration SET data=? WHERE id="main"',
            (json.dumps(cfg, ensure_ascii=False),),
        )
    db.execute(
        "INSERT INTO journal_preferences VALUES (?,?)", ("theme-green-v1", "applied")
    )
