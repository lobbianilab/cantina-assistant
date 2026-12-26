"""Cellar map: storage units drawn as rows of bottle positions.

A unit (rack, wine fridge, shelf, case) is a list of rows from top to bottom,
each row a list of slots from left to right. A slot is None for an empty
position, or a dict for the bottle in it:

    {}                              a bottle nobody identified
    {"text": "ALTRO PASSO"}         not identified, with what was read on it
    {"wine": 27}                    wine 27 of the library
    {"wine": 27, "guess": True}     probably wine 27, nobody confirmed it
    {"wine": 27, "by": "user"}      set by hand, a new scan does not replace it

A photo scan asks an AI model once for the whole layout. Its answer is never
trusted: sizes are capped, and a wine is only linked when the words the model
read on the bottle really belong to that wine. Everything else stays an
unidentified bottle, which the user may fill in later or leave as it is.

This module is pure data handling, without Flask or the database.
"""

import json
import re
import unicodedata
from difflib import SequenceMatcher

KINDS = ("rack", "fridge", "shelf", "case", "other")
MAX_UNITS = 12
MAX_ROWS = 30
MAX_COLS = 30
MAX_SCAN_PHOTOS = 4
MAX_NAME_LENGTH = 60
MAX_TEXT_LENGTH = 80

# Words on nearly every label: they never identify a wine.
GENERIC_WORDS = frozenset("""
    vino vini wine wines vin vins wein weine rosso rossa bianco bianca rosato
    rouge blanc rose red white tinto branco rot weiss brut extra dry sec secco
    dolce demi amabile doc docg dop igt igp aoc aop doca riserva reserva
    reserve superiore classico spumante frizzante cuvee metodo cantina cantine
    tenuta azienda agricola chateau domaine bodega bodegas weingut italia
    italy france francia espana spain the and les des del della delle dei
    degli dal product produce prodotto imbottigliato bottled contains sulfites
    solfiti alc vol cl ml denominazione origine controllata garantita
    indicazione geografica tipica protetta appellation
""".split())

STRONG_MATCH = 0.5      # one word shared by at most two wines, or several rarer ones
YEAR_WEIGHT = 0.3
GENERIC_WEIGHT = 0.02


# ── Text matching ────────────────────────────────────────────────────────────

def _words(text):
    """Lowercase ASCII words of at least 3 characters."""
    flat = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return [w for w in re.findall(r"[a-z0-9]+", flat.lower()) if len(w) >= 3]


def _is_year(word):
    return len(word) == 4 and word.isdigit() and word[:2] in ("19", "20")


def _same_word(read, known):
    """A word read on a label against a word of a wine: equal, cut off or misread."""
    if read == known:
        return True
    if min(len(read), len(known)) >= 4 and (read in known or known in read):
        return True
    if min(len(read), len(known)) >= 5:
        return SequenceMatcher(None, read, known).ratio() >= 0.84
    return False


class WineIndex:
    """The library wines, prepared for matching label text against them."""

    def __init__(self, wines):
        self.wines = {}
        self._words = {}
        self._frequency = {}
        for wine in wines:
            wine_id = int(wine["id"])
            self.wines[wine_id] = wine
            words = {w for w in _words(f"{wine.get('name') or ''} {wine.get('producer') or ''}")
                     if not _is_year(w)}
            self._words[wine_id] = words
            for word in words:
                self._frequency[word] = self._frequency.get(word, 0) + 1

    def __contains__(self, wine_id):
        return wine_id in self.wines

    def _twins(self, a, b):
        """Two entries for the same wine and vintage."""
        wa, wb = self.wines[a], self.wines[b]
        return (_words(wa.get("name")) == _words(wb.get("name"))
                and (wa.get("year") or None) == (wb.get("year") or None))

    def scores(self, text):
        """How well each wine is supported by the words read on a bottle."""
        read = set(_words(text))
        years = {w for w in read if _is_year(w)}
        read -= years
        result = {}
        for wine_id, words in self._words.items():
            score = 0.0
            for known in words:
                if any(_same_word(r, known) for r in read):
                    if known in GENERIC_WORDS:
                        score += GENERIC_WEIGHT
                    else:
                        score += 1.0 / self._frequency[known]
            year = self.wines[wine_id].get("year")
            if year and str(year) in years:
                score += YEAR_WEIGHT
            if score:
                result[wine_id] = score
        return result

    def match(self, text, claimed_id=None):
        """Slot for a bottle the model saw, from its label text and claimed wine.

        Linked for sure only when the claimed wine is the single best supported
        one. Weaker evidence gives a guess, none gives an unidentified bottle.
        """
        text = " ".join(str(text or "").split())[:MAX_TEXT_LENGTH]
        scores = self.scores(text)
        slot = {"text": text} if text else {}
        if claimed_id not in self.wines:
            claimed_id = None

        def rivals(wine_id):
            return max((s for other, s in scores.items()
                        if other != wine_id and not self._twins(other, wine_id)), default=0.0)

        if claimed_id is not None:
            own = scores.get(claimed_id, 0.0)
            if own >= STRONG_MATCH and own > rivals(claimed_id):
                return {**slot, "wine": claimed_id}
            if own > GENERIC_WEIGHT * 3:
                return {**slot, "wine": claimed_id, "guess": True}

        if scores:
            best = max(scores, key=scores.get)
            if scores[best] >= STRONG_MATCH and scores[best] > rivals(best) * 1.25:
                return {**slot, "wine": best, "guess": True}
        return slot


# ── Scan prompt and answer ───────────────────────────────────────────────────

def build_scan_prompt(wines, photo_count, language):
    """Prompt asking for the layout of every storage unit in the photos."""
    lines = []
    for wine in wines:
        parts = [f"{wine['id']}", str(wine.get("name") or "").strip()]
        parts.append(str(wine.get("producer") or "").strip() or "-")
        parts.append(str(wine.get("year") or "-"))
        lines.append(" | ".join(parts))
    wine_list = "\n".join(lines) if lines else "(no wines catalogued yet)"
    several = (
        f"There are {photo_count} photos of the same cellar. They may overlap or show the "
        "same unit from another distance: report every unit once and read the labels "
        "from the closest photo.\n"
        if photo_count > 1 else ""
    )
    return f"""You map a private wine cellar from photos, so the owner can find a bottle later.
{several}
Report every storage unit that holds or can hold wine bottles: wine racks, wine fridges, shelves with bottles, open cases. Ignore closed boxes, glasses and everything else. An empty rack is still a unit.

For each unit list its rows from top to bottom. In each row list every bottle position from left to right:
- null for an empty position
- {{"t": "<words you can read on this bottle>", "id": <ID from the list below, or null>}} for a bottle

Rules:
- Count the positions of a row from its notches, dividers or bottles. Every row of one rack usually has the same number of positions.
- Bottles lying in a rack often show their label upside down or sideways: read every label in its own orientation, also the small ones partly hidden by the rack.
- "t" holds only words really readable on that bottle's label or capsule, copied as written. Bottles seen from the neck or with an unreadable label get {{"t": "", "id": null}}.
- Set "id" only when words you read on that bottle belong to that wine. Never choose an id from colour or shape. When unsure use null.
- "photo" is the number of the photo that shows the unit best, starting at 1.
- "name" is a short name in {language} that tells the units apart, such as their place or material.

Wines catalogued in this cellar (ID | name | producer | vintage):
{wine_list}

Answer with JSON only, no explanation:
{{"units": [{{"name": "...", "kind": "rack|fridge|shelf|case|other", "photo": 1, "rows": [[null, {{"t": "...", "id": 12}}, {{"t": "", "id": null}}]]}}]}}
If the photos show no storage unit for wine: {{"units": []}}"""


def parse_scan_reply(text):
    """The JSON object of a model answer, tolerant of code fences and chatter."""
    text = str(text or "")
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("no JSON object in the answer")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, dict):
        raise ValueError("answer is not a JSON object")
    return data


def _scan_slot(raw, index):
    """One position of a model answer as a stored slot."""
    if raw is None or raw is False or raw == 0:
        return None
    if isinstance(raw, str):
        if raw.strip().lower() in ("", "empty", "null", "none", "e", "-", "0"):
            return None
        return index.match(raw)
    if isinstance(raw, dict):
        if str(raw.get("s") or raw.get("state") or "").lower() == "empty":
            return None
        text = raw.get("t", raw.get("text", ""))
        claimed = raw.get("id", raw.get("wine_id"))
        try:
            claimed = int(claimed) if claimed is not None else None
        except (TypeError, ValueError):
            claimed = None
        return index.match(text if isinstance(text, str) else "", claimed)
    return {}


def units_from_scan(data, wines, photo_count=1):
    """Units of a parsed model answer, cleaned and matched against the library."""
    index = WineIndex(wines)
    raw_units = data.get("units")
    if not isinstance(raw_units, list):
        raise ValueError("answer has no unit list")
    units = []
    for raw in raw_units[:MAX_UNITS]:
        if not isinstance(raw, dict):
            continue
        rows = []
        raw_rows = raw.get("rows")
        for raw_row in (raw_rows if isinstance(raw_rows, list) else [])[:MAX_ROWS]:
            if isinstance(raw_row, dict):
                raw_row = raw_row.get("slots") or raw_row.get("positions")
            if not isinstance(raw_row, list) or not raw_row:
                continue
            rows.append([_scan_slot(s, index) for s in raw_row[:MAX_COLS]])
        if not rows:
            continue
        kind = str(raw.get("kind") or "").strip().lower()
        try:
            photo = int(raw.get("photo")) - 1
        except (TypeError, ValueError):
            photo = 0
        units.append({
            "name": " ".join(str(raw.get("name") or "").split())[:MAX_NAME_LENGTH],
            "kind": kind if kind in KINDS else "rack",
            "photo": photo if 0 <= photo < photo_count else 0,
            "rows": rows,
        })
    _limit_to_stock(units, index)
    return units


def _limit_to_stock(units, index):
    """Distrust a wine the scan placed more often than the cellar holds bottles.

    A model that repeats one wine over a whole row has read nothing. One extra
    bottle turns the links into guesses, more than that removes them.
    """
    placed = {}
    for unit in units:
        for row in unit["rows"]:
            for slot in row:
                if slot and "wine" in slot:
                    placed.setdefault(slot["wine"], []).append(slot)
    for wine_id, slots in placed.items():
        try:
            stock = max(int(index.wines[wine_id].get("quantity") or 0), 1)
        except (TypeError, ValueError):
            stock = 1
        if len(slots) <= stock:
            continue
        for slot in slots:
            if len(slots) > stock + 1:
                slot.pop("wine", None)
                slot.pop("guess", None)
            else:
                slot["guess"] = True


# ── Stored layouts ───────────────────────────────────────────────────────────

def empty_rows(row_count, col_count):
    """A new unit without bottles."""
    row_count = max(1, min(int(row_count), MAX_ROWS))
    col_count = max(1, min(int(col_count), MAX_COLS))
    return [[None] * col_count for _ in range(row_count)]


def clean_rows(rows, wine_ids):
    """A layout sent by the browser, reduced to what may be stored.

    Raises ValueError when it is not a list of rows.
    """
    if not isinstance(rows, list) or not rows or len(rows) > MAX_ROWS:
        raise ValueError("invalid rows")
    cleaned = []
    for row in rows:
        if not isinstance(row, list) or not row or len(row) > MAX_COLS:
            raise ValueError("invalid row")
        out = []
        for slot in row:
            if slot is None:
                out.append(None)
                continue
            if not isinstance(slot, dict):
                raise ValueError("invalid slot")
            new = {}
            text = slot.get("text")
            if isinstance(text, str) and text.strip():
                new["text"] = " ".join(text.split())[:MAX_TEXT_LENGTH]
            wine = slot.get("wine")
            if isinstance(wine, int) and not isinstance(wine, bool) and wine in wine_ids:
                new["wine"] = wine
                if slot.get("guess") is True:
                    new["guess"] = True
            if slot.get("by") == "user":
                new["by"] = "user"
            out.append(new)
        cleaned.append(out)
    return cleaned


def merge_rescan(old_rows, new_rows):
    """New scan of a known unit, keeping what the user set by hand.

    A hand-set bottle survives where the new scan sees the same shape, still
    finds a bottle in that position and has not identified it for sure.
    """
    if [len(r) for r in old_rows] != [len(r) for r in new_rows]:
        return new_rows
    merged = []
    for old_row, new_row in zip(old_rows, new_rows):
        row = []
        for old, new in zip(old_row, new_row):
            keep = (old and old.get("by") == "user" and "wine" in old
                    and new is not None and ("wine" not in new or new.get("guess")))
            row.append(old if keep else new)
        merged.append(row)
    return merged


def count_slots(rows):
    """Totals of a layout: positions, bottles, linked, guessed, unidentified."""
    counts = {"slots": 0, "bottles": 0, "linked": 0, "guess": 0, "unknown": 0}
    for row in rows:
        for slot in row:
            counts["slots"] += 1
            if slot is None:
                continue
            counts["bottles"] += 1
            if "wine" not in slot:
                counts["unknown"] += 1
            elif slot.get("guess"):
                counts["guess"] += 1
            else:
                counts["linked"] += 1
    return counts


def forget_missing_wines(rows, wine_ids):
    """Bottles of wines that left the library become unidentified bottles."""
    return [[None if s is None else
             (s if s.get("wine") is None or s["wine"] in wine_ids
              else {k: v for k, v in s.items() if k == "text"})
             for s in row] for row in rows]
