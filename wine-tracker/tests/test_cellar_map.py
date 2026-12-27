"""
Tests for the cellar map: the data rules in cellar_map.py and the /cellar routes.
"""
import io
import json
import os
import re
from unittest.mock import patch

import pytest
from PIL import Image

import cellar_map

WINES = [
    {"id": 13, "name": "Antica Sala Chianti", "producer": "Antica Sala", "year": 2022, "quantity": 1},
    {"id": 16, "name": "Gutturnio Vino Frizzante", "producer": None, "year": 2025, "quantity": 1},
    {"id": 23, "name": "Antica Sala Chianti", "producer": "Antica Sala", "year": 2022, "quantity": 1},
    {"id": 27, "name": "Altro Passo Trevenezie Rosso", "producer": "Reguta", "year": 2020, "quantity": 2},
    {"id": 51, "name": "Valdobbiadene Prosecco Superiore Extra Dry", "producer": None, "year": 2023, "quantity": 1},
    {"id": 52, "name": "Valdobbiadene Prosecco Superiore DOCG Extra Dry", "producer": None, "year": 2025, "quantity": 1},
    {"id": 11, "name": "Petra HEBO (Suvereto)", "producer": "Petra", "year": 2020, "quantity": 1},
    {"id": 12, "name": "Petra HEBO (Suvereto)", "producer": "Petra", "year": 2021, "quantity": 1},
]


class TestMatching:
    """A wine is linked only when the words read on the bottle belong to it."""

    def setup_method(self):
        self.index = cellar_map.WineIndex(WINES)

    def test_claim_supported_by_label_text_is_linked(self):
        assert self.index.match("ALTRO PASSO REGUTA", 27) == {"text": "ALTRO PASSO REGUTA", "wine": 27}

    def test_claim_without_any_text_is_not_trusted(self):
        assert self.index.match("", 27) == {}

    def test_claim_contradicted_by_text_is_dropped(self):
        slot = self.index.match("CHATEAU MARGAUX", 27)
        assert "wine" not in slot and slot["text"] == "CHATEAU MARGAUX"

    def test_cut_off_or_misread_word_still_matches(self):
        assert self.index.match("GUTA", 27).get("wine") == 27
        assert self.index.match("GUTTURNO", 16) == {"text": "GUTTURNO", "wine": 16}

    def test_text_without_claim_gives_a_guess(self):
        assert self.index.match("Gutturnio") == {"text": "Gutturnio", "wine": 16, "guess": True}

    def test_two_entries_of_the_same_wine_do_not_block_each_other(self):
        assert self.index.match("ANTICA SALA Chianti", 23) == {"text": "ANTICA SALA Chianti", "wine": 23}

    def test_common_words_alone_never_link(self):
        slot = self.index.match("Prosecco Extra Dry DOC", 51)
        assert slot.get("guess") or "wine" not in slot

    def test_vintage_decides_between_two_years_of_a_wine(self):
        assert self.index.match("PETRA HEBO 2021", 12) == {"text": "PETRA HEBO 2021", "wine": 12}
        assert self.index.match("PETRA HEBO", 12) == {"text": "PETRA HEBO", "wine": 12, "guess": True}

    def test_unknown_id_is_ignored(self):
        assert self.index.match("", 9999) == {}


class TestScanAnswer:
    def test_reply_with_code_fence_and_chatter(self):
        reply = 'Here is the map:\n```json\n{"units": []}\n```\nDone.'
        assert cellar_map.parse_scan_reply(reply) == {"units": []}

    @pytest.mark.parametrize("reply", ["", "no storage visible", "[1, 2]", '{"units": [}'])
    def test_unreadable_reply_raises(self, reply):
        with pytest.raises(ValueError):
            cellar_map.parse_scan_reply(reply)

    def test_units_are_cleaned_and_matched(self):
        data = {"units": [
            {"name": "  Rack   in bambù ", "kind": "rack", "photo": 2, "rows": [
                [None, None],
                [{"t": "ALTRO PASSO", "id": 27}, {"t": "", "id": None}],
            ]},
            {"name": "", "kind": "spaceship", "photo": 9, "rows": [["empty", "REGUTA", 0, {"s": "empty"}]]},
            {"name": "no rows", "kind": "rack", "rows": []},
            "garbage",
        ]}
        units = cellar_map.units_from_scan(data, WINES, photo_count=2)
        assert [u["name"] for u in units] == ["Rack in bambù", ""]
        assert units[0]["photo"] == 1 and units[1]["photo"] == 0
        assert units[1]["kind"] == "rack"
        assert units[0]["rows"] == [[None, None], [{"text": "ALTRO PASSO", "wine": 27}, {}]]
        assert units[1]["rows"] == [[None, {"text": "REGUTA", "wine": 27, "guess": True}, None, None]]

    def test_answer_without_unit_list_raises(self):
        with pytest.raises(ValueError):
            cellar_map.units_from_scan({"racks": []}, WINES)

    def test_sizes_are_capped(self):
        row = [None] * 100
        data = {"units": [{"name": f"u{i}", "rows": [row] * 100} for i in range(40)]}
        units = cellar_map.units_from_scan(data, WINES)
        assert len(units) == cellar_map.MAX_UNITS
        assert len(units[0]["rows"]) == cellar_map.MAX_ROWS
        assert len(units[0]["rows"][0]) == cellar_map.MAX_COLS

    def test_wine_repeated_beyond_stock_is_not_linked(self):
        """A model that fills a whole row with one wine has read nothing."""
        row = [{"t": "REGUTA", "id": 27}] * 9
        units = cellar_map.units_from_scan({"units": [{"name": "r", "rows": [row]}]}, WINES)
        assert all("wine" not in slot for slot in units[0]["rows"][0])

    def test_one_bottle_more_than_stock_becomes_a_guess(self):
        row = [{"t": "REGUTA", "id": 27}] * 3
        units = cellar_map.units_from_scan({"units": [{"name": "r", "rows": [row]}]}, WINES)
        assert all(slot == {"text": "REGUTA", "wine": 27, "guess": True} for slot in units[0]["rows"][0])

    def test_prompt_lists_the_wines(self):
        prompt = cellar_map.build_scan_prompt(WINES, 2, "Italian")
        assert "27 | Altro Passo Trevenezie Rosso | Reguta | 2020" in prompt
        assert "2 photos" in prompt and "Italian" in prompt
        assert "photos of the same cellar" not in cellar_map.build_scan_prompt(WINES, 1, "Italian")


class TestLayouts:
    def test_clean_rows_keeps_only_valid_data(self):
        rows = [[None, {"wine": 27, "guess": True, "text": " A  B ", "by": "user", "junk": 1}],
                [{"wine": 999}, {"wine": True}, {}]]
        assert cellar_map.clean_rows(rows, {27}) == [
            [None, {"text": "A B", "wine": 27, "guess": True, "by": "user"}],
            [{}, {}, {}],
        ]

    @pytest.mark.parametrize("rows", [None, [], [[]], "x", [[1]], [None], [[None] * 31]])
    def test_clean_rows_rejects_bad_shapes(self, rows):
        with pytest.raises(ValueError):
            cellar_map.clean_rows(rows, set())

    def test_rescan_keeps_hand_set_bottles(self):
        old = [[{"wine": 16, "by": "user"}, {"wine": 13, "by": "user"}, {"wine": 27, "by": "user"}, {"wine": 12}]]
        new = [[{}, {"wine": 23}, None, {}]]
        assert cellar_map.merge_rescan(old, new) == [[
            {"wine": 16, "by": "user"},     # still a bottle, not identified: the user's choice stays
            {"wine": 23},                   # the scan is sure about another wine
            None,                           # the bottle is gone
            {},                             # set by an earlier scan, not by the user
        ]]

    def test_rescan_with_another_shape_replaces_the_layout(self):
        old = [[{"wine": 16, "by": "user"}]]
        new = [[{}, {}]]
        assert cellar_map.merge_rescan(old, new) == new

    def test_count_slots(self):
        rows = [[None, {}, {"wine": 1}, {"wine": 2, "guess": True}]]
        assert cellar_map.count_slots(rows) == {"slots": 4, "bottles": 3, "linked": 1, "guess": 1, "unknown": 1}

    def test_forget_missing_wines(self):
        rows = [[{"wine": 1, "text": "A", "by": "user"}, {"wine": 2}, None]]
        assert cellar_map.forget_missing_wines(rows, {2}) == [[{"text": "A"}, {"wine": 2}, None]]


# ── Routes ───────────────────────────────────────────────────────────────────

def _photo(name="cellar.jpg"):
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(buf, "JPEG")
    buf.seek(0)
    return (buf, name)


def _enable_ai(monkeypatch):
    import app as wine_app
    options = dict(wine_app.HA_OPTIONS, ai_provider="openrouter", openrouter_api_key="test")
    monkeypatch.setattr(wine_app, "load_options", lambda: options)


def _reply(wine_id):
    return json.dumps({"units": [
        {"name": "Scaffale alto", "kind": "rack", "photo": 1, "rows": [[None, None, None]]},
        {"name": "Scaffale basso", "kind": "rack", "photo": 2, "rows": [
            [{"t": "CHATEAU TEST", "id": wine_id}, {"t": "", "id": None}, None],
        ]},
    ]})


class TestCellarRoutes:
    def test_page_renders_empty(self, client):
        resp = client.get("/cellar")
        assert resp.status_code == 200
        assert b"cellarUnits" in resp.data

    def test_scan_needs_ai(self, client):
        resp = client.post("/api/cellar/scan", data={"photos": [_photo()]}, content_type="multipart/form-data")
        assert resp.status_code == 400
        assert resp.get_json()["error"] == "no_api_key"

    def test_scan_needs_a_photo(self, client, monkeypatch):
        _enable_ai(monkeypatch)
        resp = client.post("/api/cellar/scan", data={}, content_type="multipart/form-data")
        assert resp.get_json()["error"] == "no_image"

    def test_scan_creates_units_and_links_wines(self, client, db, sample_wine, monkeypatch):
        import app as wine_app
        _enable_ai(monkeypatch)
        wine_id = sample_wine["wine"]["id"]
        with patch("app._call_ai", return_value=_reply(wine_id)) as call:
            resp = client.post("/api/cellar/scan", data={"photos": [_photo("a.jpg"), _photo("b.jpg")]},
                               content_type="multipart/form-data")
        data = resp.get_json()
        assert data["ok"] and len(data["created"]) == 2
        assert data["found"] == {"units": 2, "bottles": 2, "linked": 1, "guess": 0}
        assert len(call.call_args.kwargs["image_b64"]) == 2      # one request for both photos
        low = data["units"][1]
        assert low["name"] == "Scaffale basso"
        assert low["rows"] == [[{"text": "CHATEAU TEST", "wine": wine_id}, {}, None]]
        # each unit keeps the photo that shows it
        assert data["units"][0]["photo"] != low["photo"]
        assert os.path.isfile(os.path.join(wine_app.UPLOAD_DIR, low["photo"]))
        # the wine knows where it lies
        wine = client.get(f"/api/wine/{wine_id}").get_json()["wine"]
        assert wine["cellar_places"] == [{"unit": low["id"], "name": "Scaffale basso", "row": 1, "col": 1, "guess": False}]

    def test_scan_retries_once_on_unreadable_answer(self, client, sample_wine, monkeypatch):
        _enable_ai(monkeypatch)
        with patch("app._call_ai", side_effect=["sorry?", _reply(sample_wine["wine"]["id"])]) as call:
            resp = client.post("/api/cellar/scan", data={"photos": [_photo(), _photo()]},
                               content_type="multipart/form-data")
        assert resp.get_json()["ok"] and call.call_count == 2

    def test_failed_scan_changes_nothing(self, client, db, monkeypatch):
        import app as wine_app
        _enable_ai(monkeypatch)
        with patch("app._call_ai", return_value="still not JSON") as call:
            resp = client.post("/api/cellar/scan", data={"photos": [_photo()]}, content_type="multipart/form-data")
        assert resp.status_code == 502 and resp.get_json()["error"] == "parse_error"
        assert call.call_count == 2
        assert db.execute("SELECT COUNT(*) FROM cellar_units").fetchone()[0] == 0
        assert os.listdir(wine_app.UPLOAD_DIR) == []

    def test_scan_api_error(self, client, monkeypatch):
        _enable_ai(monkeypatch)
        with patch("app._call_ai", side_effect=RuntimeError("boom")):
            resp = client.post("/api/cellar/scan", data={"photos": [_photo()]}, content_type="multipart/form-data")
        assert resp.status_code == 502 and resp.get_json()["error"] == "api_error"

    def test_scan_without_units_keeps_no_photo(self, client, monkeypatch):
        import app as wine_app
        _enable_ai(monkeypatch)
        with patch("app._call_ai", return_value='{"units": []}'):
            data = client.post("/api/cellar/scan", data={"photos": [_photo()]},
                               content_type="multipart/form-data").get_json()
        assert data["ok"] and data["created"] == [] and data["found"]["units"] == 0
        assert os.listdir(wine_app.UPLOAD_DIR) == []

    def test_manual_unit_edit_move_delete(self, client, sample_wine):
        wine_id = sample_wine["wine"]["id"]
        first = client.post("/api/cellar/units", json={"name": "", "kind": "fridge", "rows": 2, "cols": 3}).get_json()
        second = client.post("/api/cellar/units", json={"name": "Cassa", "kind": "case", "rows": 1, "cols": 6}).get_json()
        assert first["ok"] and second["ok"]
        units = second["units"]
        assert [u["kind"] for u in units] == ["fridge", "case"]
        assert units[0]["name"]                      # named after its kind
        assert units[0]["rows"] == [[None] * 3, [None] * 3]

        rows = [[{"wine": wine_id, "by": "user"}, None, {"wine": 424242}], [None, None, None]]
        data = client.put(f"/api/cellar/units/{first['id']}", json={"name": "Cantinetta", "rows": rows}).get_json()
        assert data["units"][0]["name"] == "Cantinetta"
        assert data["units"][0]["rows"][0] == [{"wine": wine_id, "by": "user"}, None, {}]

        assert client.put(f"/api/cellar/units/{first['id']}", json={"rows": "x"}).status_code == 400

        data = client.post(f"/api/cellar/units/{first['id']}/move", json={"by": 1}).get_json()
        assert [u["name"] for u in data["units"]] == ["Cassa", "Cantinetta"]

        data = client.delete(f"/api/cellar/units/{second['id']}").get_json()
        assert [u["name"] for u in data["units"]] == ["Cantinetta"]
        assert client.delete("/api/cellar/units/999").status_code == 404

    def test_deleted_wine_shows_as_unidentified_and_comes_back(self, client, sample_wine):
        wine_id = sample_wine["wine"]["id"]
        unit = client.post("/api/cellar/units", json={"name": "R", "rows": 1, "cols": 1}).get_json()
        client.put(f"/api/cellar/units/{unit['id']}", json={"rows": [[{"wine": wine_id}]]})
        client.post(f"/delete/{wine_id}", headers={"X-Requested-With": "XMLHttpRequest"})
        assert client.get("/api/cellar").get_json()["units"][0]["rows"] == [[{}]]
        client.post(f"/api/wine/{wine_id}/restore")
        assert client.get("/api/cellar").get_json()["units"][0]["rows"] == [[{"wine": wine_id}]]

    def test_rescan_updates_one_unit_and_keeps_hand_set_wine(self, client, db, sample_wine, monkeypatch):
        import app as wine_app
        _enable_ai(monkeypatch)
        wine_id = sample_wine["wine"]["id"]
        unit = client.post("/api/cellar/units", json={"name": "Mio", "rows": 1, "cols": 3}).get_json()
        client.put(f"/api/cellar/units/{unit['id']}",
                   json={"rows": [[None, {"wine": wine_id, "by": "user"}, None]]})
        with patch("app._call_ai", return_value=_reply(None)):
            data = client.post("/api/cellar/scan", data={"photos": [_photo()], "unit_id": str(unit["id"])},
                               content_type="multipart/form-data").get_json()
        assert data["ok"] and data["created"] == [] and data["updated"] == unit["id"]
        assert len(data["units"]) == 1 and data["units"][0]["name"] == "Mio"
        assert data["units"][0]["rows"] == [[
            {"text": "CHATEAU TEST", "wine": wine_id, "guess": True},   # read on the label, nobody claimed it
            {"wine": wine_id, "by": "user"},
            None,
        ]]
        assert os.listdir(wine_app.UPLOAD_DIR) == [data["units"][0]["photo"]]

    def test_map_link_appears_once_a_unit_exists(self, client):
        assert b'href="/cellar"' not in client.get("/timeline").data
        client.post("/api/cellar/units", json={"name": "R"})
        assert b'href="/cellar"' in client.get("/timeline").data

    def test_scan_model_setting(self, client, monkeypatch):
        import app as wine_app
        opts = {"ai_provider": "openrouter", "openrouter_model": "a/label", "scan_model": "b/scan"}
        assert wine_app.scan_opts(opts)["openrouter_model"] == "b/scan"
        assert wine_app.scan_opts({**opts, "scan_model": ""})["openrouter_model"] == "a/label"
        client.post("/api/ai-settings", json={"scan_model": "x/y"})
        assert client.get("/api/ai-settings").get_json()["settings"]["scan_model"] == "x/y"

    def test_wine_list_has_no_duplicate_ids(self, client, monkeypatch):
        """The cellar scan and the label scan share one page: clashing ids mix them up."""
        _enable_ai(monkeypatch)
        page = client.get("/").get_data(as_text=True)
        static_ids = re.findall(r'<[a-z]+\b[^<>]*\sid="([\w-]+)"', re.sub(r"<script\b.*?</script>", "", page, flags=re.S))
        assert "scanFileInput" in static_ids and "cellarScanFileInput" in static_ids
        assert sorted(i for i in set(static_ids) if static_ids.count(i) > 1) == []
