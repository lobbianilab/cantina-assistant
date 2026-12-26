"""
Vintages of the same wine.

Every vintage is a wine of its own, with its own stock, price, photos and
drinking window. This module only tells which wines belong together:

- wines with the same `vintage_group` are linked. The app sets it when a wine
  is duplicated or linked by hand.
- wines with the same Vivino ID, or the same name and producer, are linked
  without storing anything, so wines saved earlier are recognised too.

A group starting with SEPARATE belongs to a wine the user unlinked: it never
links by itself, only to wines carrying the same group.
"""
import re
import uuid

SEPARATE = "!"


def _normalize(text):
    return " ".join((text or "").casefold().split())


def _link_keys(wine):
    """Values that link a wine to every other wine sharing one of them."""
    group = wine["vintage_group"]
    if group:
        yield ("group", group)
        if group.startswith(SEPARATE):
            return
    if wine["vivino_id"]:
        yield ("vivino", wine["vivino_id"])
    name, producer = _normalize(wine["name"]), _normalize(wine["producer"])
    if name and producer:
        yield ("name", name, producer)


def group_vintages(wines):
    """Map the ID of each wine that has other vintages to the ID of its group.

    The group ID is the lowest wine ID in it. Wines without other vintages are
    left out.
    """
    parent = {}

    def root(wine_id):
        while parent[wine_id] != wine_id:
            wine_id = parent[wine_id]
        return wine_id

    first_with_key = {}
    for wine in wines:
        parent[wine["id"]] = wine["id"]
        for key in _link_keys(wine):
            a, b = root(first_with_key.setdefault(key, wine["id"])), root(wine["id"])
            parent[max(a, b)] = min(a, b)

    roots = {wine_id: root(wine_id) for wine_id in parent}
    sizes = {}
    for group_id in roots.values():
        sizes[group_id] = sizes.get(group_id, 0) + 1
    return {wine_id: g for wine_id, g in roots.items() if sizes[g] > 1}


def load_groups(db):
    return group_vintages(db.execute(
        "SELECT id, name, producer, vivino_id, vintage_group FROM wines"
    ).fetchall())


def vintages_of(db, wine_id):
    """All vintages of a wine including itself, oldest first; [] if it has no others."""
    groups = load_groups(db)
    if wine_id not in groups:
        return []
    ids = [i for i, g in groups.items() if g == groups[wine_id]]
    rows = db.execute(
        "SELECT id, name, year, quantity, bottle_format FROM wines "
        f"WHERE id IN ({','.join('?' * len(ids))}) ORDER BY year IS NULL, year, id", ids
    )
    return [dict(row) for row in rows]


def link(db, wine_ids):
    """Link wines by hand, together with everything already linked to them by hand."""
    marks = ",".join("?" * len(wine_ids))
    old = [r[0] for r in db.execute(
        f"SELECT DISTINCT vintage_group FROM wines WHERE id IN ({marks}) AND vintage_group IS NOT NULL",
        wine_ids,
    )]
    db.execute(
        f"UPDATE wines SET vintage_group=? WHERE id IN ({marks}) "
        f"OR vintage_group IN ({','.join('?' * len(old))})",
        [uuid.uuid4().hex, *wine_ids, *old],
    )


def unlink(db, wine_id):
    db.execute("UPDATE wines SET vintage_group=? WHERE id=?", (SEPARATE + uuid.uuid4().hex, wine_id))


def link_candidates(db, wine_id):
    """Wines that could be linked to a wine, the most similar first."""
    def words(wine):
        return {w for w in re.findall(r"\w+", _normalize(f"{wine['name']} {wine['producer'] or ''}")) if len(w) > 2}

    linked = {v["id"] for v in vintages_of(db, wine_id)} | {wine_id}
    rows = db.execute("SELECT id, name, producer, year, type FROM wines ORDER BY name, year").fetchall()
    own = next(r for r in rows if r["id"] == wine_id)
    others = [r for r in rows if r["id"] not in linked]
    others.sort(key=lambda r: (-len(words(r) & words(own)), r["type"] != own["type"]))
    return [{k: r[k] for k in ("id", "name", "producer", "year")} for r in others]
