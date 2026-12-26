"""Tests for linking the vintages of one wine."""
import json

import pytest

import vintages

AJAX = {"X-Requested-With": "XMLHttpRequest"}


def wine(wine_id, name="Petra", producer=None, vivino_id=None, group=None):
    return {"id": wine_id, "name": name, "producer": producer, "vivino_id": vivino_id, "vintage_group": group}


class TestGroupVintages:
    def test_same_vivino_id(self):
        assert vintages.group_vintages([wine(4, vivino_id=7), wine(9, "Other", vivino_id=7), wine(5)]) == {4: 4, 9: 4}

    def test_same_name_and_producer_ignoring_case_and_spaces(self):
        wines = [wine(1, "Lugana  DOC", "Tenuta A"), wine(2, "lugana doc ", "TENUTA A"), wine(3, "Lugana DOC", "Tenuta B")]
        assert vintages.group_vintages(wines) == {1: 1, 2: 1}

    def test_name_alone_is_not_enough(self):
        assert vintages.group_vintages([wine(1, "Nebbiolo"), wine(2, "Nebbiolo")]) == {}

    def test_links_chain_in_any_order(self):
        wines = [wine(1, "A", "P"), wine(2, "B", vivino_id=7), wine(3, "A", "P", vivino_id=7)]
        for order in (wines, wines[::-1], [wines[2], wines[0], wines[1]]):
            assert vintages.group_vintages(order) == {1: 1, 2: 1, 3: 1}

    def test_separate_wine_links_only_through_its_group(self):
        wines = [wine(1, vivino_id=7), wine(2, vivino_id=7, group="!x"), wine(3, vivino_id=7), wine(4, group="!x")]
        assert vintages.group_vintages(wines) == {1: 1, 3: 1, 2: 2, 4: 2}


@pytest.fixture
def add(client):
    def _add(name, year="", **fields):
        resp = client.post("/add", data={"name": name, "year": year, "quantity": "1", **fields}, headers=AJAX)
        return json.loads(resp.data)["wine"]["id"]
    return _add


def years(client, wine_id):
    return [v["year"] for v in client.get(f"/api/wine/{wine_id}").get_json()["wine"]["vintages"]]


class TestVintageApi:
    def test_wine_lists_all_vintages_oldest_first(self, client, add):
        a = add("Petra", "2021", vivino_id="7")
        assert years(client, a) == []
        b = add("Petra", vivino_id="7")
        add("Petra", "2020", vivino_id="7")
        assert years(client, a) == years(client, b) == [2020, 2021, None]

    def test_duplicate_stays_linked_after_rename(self, client, add):
        a = add("Nebbiolo", "2020")
        new = client.post(f"/duplicate/{a}", data={"new_year": "2021"}, headers=AJAX).get_json()["wine"]
        assert [v["year"] for v in new["vintages"]] == [2020, 2021]
        client.post(f"/edit/{new['id']}", data={"name": "Renamed", "year": "2021", "quantity": "1"}, headers=AJAX)
        assert years(client, a) == [2020, 2021]

    def test_link_merges_groups_and_unlink_keeps_the_rest(self, client, add):
        a, b, c, d = (add(n, y) for n, y in (("A", "2001"), ("B", "2002"), ("C", "2003"), ("D", "2004")))
        for one, two in ((a, b), (c, d), (b, c)):
            assert client.post(f"/api/wine/{one}/vintages", json={"other_id": two}).get_json()["ok"]
        assert years(client, a) == [2001, 2002, 2003, 2004]

        data = client.delete(f"/api/wine/{b}/vintages").get_json()
        assert data["wine"]["vintages"] == []
        assert data["groups"] == {str(a): a, str(c): a, str(d): a}
        assert client.get("/api/vintages").get_json()["groups"] == data["groups"]

    def test_unlinked_wine_does_not_link_by_itself_but_can_be_linked_again(self, client, add):
        a, b = add("Petra", "2020", vivino_id="7"), add("Petra", "2021", vivino_id="7")
        client.delete(f"/api/wine/{b}/vintages")
        assert years(client, a) == years(client, b) == []
        client.post(f"/api/wine/{b}/vintages", json={"other_id": a})
        assert years(client, a) == [2020, 2021]

    def test_candidates_put_similar_wines_first_and_skip_linked_ones(self, client, add):
        a = add("Ettore Grotto Frizzante Bianco", "2024", vivino_id="7")
        add("Ettore Grotto Frizzante Bianco", "2023", vivino_id="7")
        add("Amarone", "2015")
        similar = add("Vino Frizzante Bianco", "2025", producer="Az. Agr. Ettore Grotto")
        found = client.get(f"/api/wine/{a}/vintages").get_json()["candidates"]
        assert [c["name"] for c in found] == ["Vino Frizzante Bianco", "Amarone"]
        assert found[0]["id"] == similar

    @pytest.mark.parametrize("other", [None, "1", True, 999, [1]])
    def test_link_rejects_unknown_wine(self, client, add, other):
        a = add("A")
        assert client.post(f"/api/wine/{a}/vintages", json={"other_id": other}).status_code == 404

    def test_link_rejects_itself(self, client, add):
        a = add("A")
        assert client.post(f"/api/wine/{a}/vintages", json={"other_id": a}).status_code == 400

    def test_index_marks_cards_of_one_group(self, client, add):
        a = add("Petra", "2020", vivino_id="7")
        add("Petra", "2021", vivino_id="7")
        assert client.get("/").get_data(as_text=True).count(f'data-vgroup="{a}"') == 2

    def test_link_survives_delete_and_restore(self, client, add):
        a, b = add("A", "2020"), add("B", "2021")
        client.post(f"/api/wine/{a}/vintages", json={"other_id": b})
        client.post(f"/delete/{b}", headers=AJAX)
        assert years(client, a) == []
        client.post(f"/api/wine/{b}/restore", headers=AJAX)
        assert years(client, a) == [2020, 2021]


class TestVintageBackup:
    def _import(self, app, wines, strategy):
        import app as wine_app
        import export_import as ei
        with app.app_context():
            db = wine_app.get_db()
            parsed = {"wines": [ei._normalize_wine(w) for w in wines]}
            ei.apply_import(parsed, ei.match_wines(parsed["wines"], db), db, wine_app.UPLOAD_DIR, strategy)

    def test_group_is_restored(self, app, client):
        self._import(app, [{"name": "A", "year": 2020, "vintage_group": "g"},
                           {"name": "B", "year": 2021, "vintage_group": "g"}], "skip")
        assert client.get("/api/vintages").get_json()["groups"] == {"1": 1, "2": 1}

    def test_older_backup_keeps_links(self, app, client, add):
        a, b = add("A", "2020"), add("B", "2021")
        client.post(f"/api/wine/{a}/vintages", json={"other_id": b})
        self._import(app, [{"name": "A", "year": 2020, "notes": "new"}], "overwrite")
        assert years(client, a) == [2020, 2021]


def test_translations_in_all_languages():
    from translations import TRANSLATIONS
    for lang, entries in TRANSLATIONS.items():
        for key in ("settings_group_vintages", "vintages", "vintage_none", "vintage_link",
                    "vintage_unlink", "vintage_link_hint"):
            assert entries.get(key, "").strip(), f"Missing {key} in {lang}"
