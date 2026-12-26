"""Tests for the origin map: finding regions in free text and choosing the view."""
import json
import re

import pytest

import wine_regions
from wine_regions import AREAS, COUNTRIES, PLACES, REGION_COUNTRIES, locate, origin_map

AJAX = {"X-Requested-With": "XMLHttpRequest"}


@pytest.mark.parametrize("region, place", [
    ("Toscana, Italia", "IT-toscana"),
    ("Toskana", "IT-toscana"),
    ("Tuscany, Italy", "IT-toscana"),
    ("Chianti, Italy", "IT-toscana"),
    ("Valcalepio DOC, Lombardia, Italia", "IT-lombardia"),
    ("Umbria (Orvieto), Italia", "IT-umbria"),
    ("Vallée d'Aoste DOP, Italia", "IT-valledaosta"),
    ("Terre Siciliane IGT, Italia", "IT-sicilia"),
    ("Garda DOC, Veneto/Lombardia, Italia", "IT-veneto"),
    ("Montepulciano d'Abruzzo", "IT-abruzzo"),
    ("Bordeaux, Francia (AOC Bordeaux)", "FR-bordeaux"),
    ("Côtes du Rhône", "FR-rhone"),
    ("Mosel, Deutschland", "DE-rheinlandpfalz"),
    ("La Rioja, Argentina", "AR-larioja"),
    ("Rioja DOCa, Spagna", "ES-rioja"),
    ("Napa Valley, California, USA", "US-california"),
    ("Italia", "IT"),
    ("Trevenezie IGT", "IT"),
    ("Griechenland", "GR"),
    ("Planet Mars", None),
    ("", None),
    (None, None),
])
def test_locate(region, place):
    assert locate(region) == place


def test_wine_name_helps_when_the_text_names_no_region():
    assert locate("Italia", "Barolo Riserva") == "IT-piemonte"
    assert locate("", "Franciacorta Brut") == "IT-lombardia"
    assert locate("Italia", "Prosecco Extra Dry") == "IT"


def test_wine_name_never_contradicts_the_text():
    assert locate("Veneto, Italia", "Barolo Riserva") == "IT-veneto"
    assert locate("Francia", "Barolo Riserva") == "FR"
    assert locate("Italia", "Toro Rosso") == "IT"


def test_every_place_is_known():
    ids = {place for places in wine_regions._INDEX.values() for place in places}
    assert ids <= set(PLACES)
    assert {pid[:2] for pid in PLACES} <= set(COUNTRIES)
    with open(wine_regions.MAP_FILE, encoding="utf-8") as f:
        shapes = json.load(f)["places"]
    assert set(shapes) == set(AREAS) | {c for c, names in COUNTRIES.items() if isinstance(names, str)}
    # A ring without at least two steps is not a valid path
    assert not [pid for pid, shape in shapes.items() if re.search(r"l(\S+)?z", shape["d"])]


def wines(**bottles):
    regions = {"it": "Toscana, Italia", "fr": "Bordeaux", "gr": "Greece", "us": "Napa Valley", "mars": "Planet Mars"}
    return [{"id": i, "name": "Test", "year": 2020, "region": regions[k], "quantity": q}
            for i, (k, q) in enumerate(bottles.items())]


@pytest.mark.parametrize("bottles, auto, views", [
    ({"it": 5}, "IT", ["world", "europe", "IT"]),
    ({"it": 90, "fr": 7, "us": 3}, "IT", ["world", "europe", "IT", "FR"]),
    ({"it": 89, "fr": 11}, "europe", ["world", "europe", "IT", "FR"]),
    ({"fr": 60, "it": 35, "us": 5}, "europe", ["world", "europe", "FR", "IT"]),
    ({"it": 80, "us": 20}, "world", ["world", "europe", "IT"]),
    ({"gr": 5}, "europe", ["world", "europe"]),
    ({"us": 5}, "world", ["world"]),
    ({"it": 5, "mars": 50}, "IT", ["world", "europe", "IT"]),
    ({"mars": 1}, "world", ["world"]),
    ({}, "world", ["world"]),
])
def test_automatic_view(bottles, auto, views):
    result = origin_map(wines(**bottles))
    assert (result["auto"], result["views"]) == (auto, views)


def test_bottles_are_added_up_per_place():
    result = origin_map([
        {"id": 1, "name": "A", "year": 2020, "region": "Toscana, Italia", "quantity": 2},
        {"id": 2, "name": "B", "year": None, "region": "Tuscany", "quantity": 3},
        {"id": 3, "name": "C", "year": None, "region": "Planet Mars", "quantity": 1},
    ])
    assert list(result["places"]) == ["IT-toscana"]
    place = result["places"]["IT-toscana"]
    assert (place["name"], place["qty"], [w["id"] for w in place["wines"]]) == ("Toscana", 5, [1, 2])
    assert [w["id"] for w in result["unknown"]] == [3]
    assert result["europe"] == ["IT"]
    assert "IT" in REGION_COUNTRIES


class TestStatsPage:
    def add(self, client, region, quantity="1"):
        client.post("/add", data={"name": "Test", "region": region, "quantity": quantity}, headers=AJAX)

    def origins(self, client):
        html = client.get("/stats").data.decode()
        found = re.search(r"window\.ORIGIN_MAP = (.*?);</script>", html)
        return json.loads(found.group(1)) if found else None

    def test_page_contains_the_map(self, client):
        self.add(client, "Toscana, Italia", "3")
        origins = self.origins(client)
        assert origins["auto"] == "IT"
        assert origins["places"]["IT-toscana"]["qty"] == 3

    def test_empty_bottles_and_unknown_regions_show_no_map(self, client):
        self.add(client, "Toscana", "0")
        self.add(client, "Planet Mars")
        assert self.origins(client) is None
        assert 'id="originMap"' not in client.get("/stats").data.decode()

    def test_map_files_are_served(self, client):
        for name in ("europe-map.json", "origin-map.js"):
            assert client.get(f"/static/{name}").status_code == 200

    def test_view_preference_is_synced(self, client):
        client.post("/api/prefs", json={"wine-origin-map": "europe"})
        assert "wine-origin-map" in client.get("/stats").data.decode()
        assert 'name="originMap" value="europe"' in client.get("/").data.decode()
