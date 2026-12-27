"""
Tests for the label scan with front and back photo: lot code and bottling
date, disgorgement, vintage only when printed, photos turned upright.
The AI provider is mocked.
"""
import io
import json
import os
from datetime import date
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

import app as wine_app
from lot_codes import decode_lot, lot_info, vintage_hint

AJAX = {"X-Requested-With": "XMLHttpRequest"}
TODAY = date(2026, 12, 27)
AI_OPTS = {"ai_provider": "anthropic", "anthropic_api_key": "sk-test"}


def photo(size=(60, 40), color="white"):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format="JPEG")
    buf.seek(0)
    return buf


def stored_size(name):
    with Image.open(os.path.join(wine_app.UPLOAD_DIR, name)) as img:
        return img.size


@pytest.fixture
def ai():
    """Mocks the provider; set `ai.answer` to the fields it returns."""
    with patch("app.load_options", return_value={**wine_app.HA_OPTIONS, **AI_OPTS}), \
            patch("app._call_ai_single") as call:
        call.answer = {"name": "Barolo", "wine_type": "Rotwein"}
        call.side_effect = lambda *a, **k: json.dumps(call.answer)
        yield call


def scan(client, back=False, **photos):
    data = {"image": (photos.get("front") or photo(), "front.jpg")}
    if back:
        data["image_back"] = (photos.get("back") or photo(), "back.jpg")
    resp = client.post("/api/analyze-wine", data=data, content_type="multipart/form-data")
    return resp, json.loads(resp.data)


# ── Lot codes ─────────────────────────────────────────────────────────────────

class TestDecodeLot:
    @pytest.mark.parametrize("lot, year, month", [
        ("L26145", 2026, 5),            # YYDDD
        ("L.25154", 2025, 6),
        ("26293", 2026, 10),
        ("L22066L1", 2022, 3),          # letters after the date are ignored
        ("L07424", 2024, 3),            # DDDYY
        ("L13524", 2024, 5),
        ("L300322", 2022, 3),           # DDMMYY
        ("L11/19", 2019, 11),           # month/year
        ("L10/25Y2S427V", 2025, 10),
        ("L311/23", 2023, 11),          # day of the year/year
        ("Lotto N° 26145", 2026, 5),
    ])
    def test_reads_the_bottling_date(self, lot, year, month):
        assert decode_lot(lot, today=TODAY) == {"year": year, "month": month, "sure": True}

    @pytest.mark.parametrize("lot", [
        "L.M33", "L7ROV23", "LR3173",   # no date at the start
        "L56047",                       # neither layout gives a date
        "L200499A",                     # would be 1999
        "L1518104", "L056705D107105",   # unknown layouts
        "L0097/23",                     # not day/year
        "L 28/08",                      # day/month, no year
        "L12124",                       # day 124 of 2012 or day 121 of 2024
        "L140922",                      # 14.09.2022 or 22.09.2014
        "L27001",                       # in the future
        "", None, 26145,
    ])
    def test_gives_no_date_when_it_is_not_certain(self, lot):
        assert decode_lot(lot, today=TODAY) is None

    def test_the_vintage_settles_an_ambiguous_code(self):
        assert decode_lot("L140922", today=TODAY, vintage=2021) == {"year": 2022, "month": 9, "sure": True}

    def test_no_bottling_before_the_harvest(self):
        assert decode_lot("L07424", today=TODAY, vintage=2025) is None

    def test_no_bottling_long_after_the_vintage(self):
        assert decode_lot("L26145", today=TODAY, vintage=2012) is None

    def test_one_digit_year_is_the_latest_one_and_not_sure(self):
        assert decode_lot("L6016", today=TODAY) == {"year": 2026, "month": 1, "sure": False}
        assert decode_lot("5340", today=TODAY) == {"year": 2025, "month": 12, "sure": False}

    def test_one_digit_year_follows_a_known_vintage(self):
        assert decode_lot("L6328", today=TODAY, vintage=2012) == {"year": 2016, "month": 11, "sure": True}


class TestVintageHint:
    def test_young_white_bottled_before_the_next_harvest(self):
        assert vintage_hint({"year": 2024, "month": 3, "sure": True}, "Weisswein") == 2023
        assert vintage_hint({"year": 2024, "month": 8, "sure": True}, "Rosé") == 2023

    @pytest.mark.parametrize("bottled, wine_type", [
        ({"year": 2024, "month": 3, "sure": True}, "Rotwein"),       # aged for years
        ({"year": 2024, "month": 3, "sure": True}, "Schaumwein"),
        ({"year": 2024, "month": 10, "sure": True}, "Weisswein"),    # this year's or last year's
        ({"year": 2024, "month": None, "sure": True}, "Weisswein"),
        ({"year": 2026, "month": 1, "sure": False}, "Weisswein"),
        (None, "Weisswein"),
    ])
    def test_no_hint_when_the_bottling_says_too_little(self, bottled, wine_type):
        assert vintage_hint(bottled, wine_type) is None

    def test_lot_info_for_a_wine_without_vintage(self):
        assert lot_info("L07424", wine_type="Weisswein", today=TODAY) == {
            "bottled": "2024-03", "sure": True, "vintage_hint": 2023}

    def test_lot_info_gives_no_hint_when_the_vintage_is_known(self):
        info = lot_info("L07424", wine_type="Weisswein", vintage=2023, today=TODAY)
        assert info == {"bottled": "2024-03", "sure": True, "vintage_hint": None}

    def test_lot_info_of_an_unreadable_code(self):
        assert lot_info("L.M33", wine_type="Weisswein", today=TODAY) is None

    def test_endpoint(self, client):
        data = client.get("/api/lot-info?lot=L300322&type=Weisswein").get_json()
        assert data == {"ok": True, "info": {"bottled": "2022-03", "sure": True, "vintage_hint": 2021}}
        assert client.get("/api/lot-info?lot=&type=").get_json() == {"ok": True, "info": None}


# ── Scan with one or two photos ───────────────────────────────────────────────

class TestScanPhotos:
    def test_front_and_back_go_to_the_ai_in_one_call(self, client, ai):
        resp, data = scan(client, back=True)
        assert resp.status_code == 200 and data["ok"] is True
        assert [i["kind"] for i in data["images"]] == ["front", "back"]
        assert data["image_filename"] == data["images"][0]["file"]
        assert ai.call_count == 1
        assert len(ai.call_args.kwargs["extra_images"]) == 1
        prompt = ai.call_args.args[3]
        assert "these photos of one wine bottle" in prompt
        assert '"lot_code"' in prompt and '"photos"' in prompt

    def test_single_photo_keeps_the_old_call(self, client, ai):
        resp, data = scan(client)
        assert [i["kind"] for i in data["images"]] == ["generic"]
        assert "extra_images" not in ai.call_args.kwargs
        assert "this wine bottle label image" in ai.call_args.args[3]

    def test_single_photo_takes_its_kind_from_the_ai(self, client, ai):
        ai.answer = {"name": "Barolo", "photos": [{"kind": "back", "rotation": 0}]}
        assert scan(client)[1]["images"][0]["kind"] == "back"

    def test_ai_can_swap_front_and_back(self, client, ai):
        ai.answer = {"name": "Barolo", "photos": [{"kind": "back"}, {"kind": "front"}]}
        assert [i["kind"] for i in scan(client, back=True)[1]["images"]] == ["back", "front"]

    def test_kinds_the_ai_cannot_tell_apart_follow_the_order(self, client, ai):
        ai.answer = {"name": "Barolo", "photos": [{"kind": "back"}, {"kind": "back"}]}
        assert [i["kind"] for i in scan(client, back=True)[1]["images"]] == ["front", "back"]

    def test_photos_are_not_part_of_the_fields(self, client, ai):
        ai.answer = {"name": "Barolo", "photos": [{"kind": "front", "rotation": 0}]}
        assert "photos" not in scan(client)[1]["fields"]

    def test_sideways_photo_is_turned_upright(self, client, ai):
        ai.answer = {"name": "Barolo", "photos": [{"kind": "front", "rotation": 0},
                                                  {"kind": "back", "rotation": 90}]}
        _, data = scan(client, back=True)
        assert stored_size(data["images"][0]["file"]) == (60, 40)
        assert stored_size(data["images"][1]["file"]) == (40, 60)

    def test_rotation_is_clockwise(self, client, ai):
        # Red on the left ends up at the top after a quarter turn clockwise
        img = Image.new("RGB", (60, 40), "white")
        img.paste((255, 0, 0), (0, 0, 20, 40))
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        ai.answer = {"name": "Barolo", "photos": [{"rotation": 90}]}
        resp = client.post("/api/analyze-wine", data={"image": (buf, "label.png")},
                           content_type="multipart/form-data")
        name = resp.get_json()["images"][0]["file"]
        with Image.open(os.path.join(wine_app.UPLOAD_DIR, name)) as turned:
            assert turned.size == (40, 60)
            assert turned.convert("RGB").getpixel((20, 5)) == (255, 0, 0)
            assert turned.convert("RGB").getpixel((20, 55)) == (255, 255, 255)

    @pytest.mark.parametrize("hints", [None, "upside down", [None], [{"rotation": 45}], [{"rotation": "90"}]])
    def test_odd_photo_hints_change_nothing(self, client, ai, hints):
        ai.answer = {"name": "Barolo", "photos": hints}
        resp, data = scan(client)
        assert data["ok"] is True
        assert stored_size(data["images"][0]["file"]) == (60, 40)

    def test_both_photos_are_kept_when_the_ai_fails(self, client, ai):
        ai.side_effect = RuntimeError("boom")
        resp, data = scan(client, back=True)
        assert resp.status_code == 500 and data["error"] == "api_error"
        assert len(data["images"]) == 2
        assert all(os.path.isfile(os.path.join(wine_app.UPLOAD_DIR, i["file"])) for i in data["images"])

    def test_answer_without_text_is_a_parse_error(self, client, ai):
        ai.side_effect = lambda *a, **k: None
        resp, data = scan(client)
        assert resp.status_code == 500 and data["error"] == "parse_error"


class TestLabelFields:
    def test_lot_and_disgorgement_are_returned(self, client, ai):
        ai.answer = {"name": "Franciacorta", "wine_type": "Schaumwein", "vintage": None,
                     "lot_code": " L10/25Y2S427V ", "disgorgement": "Sboccatura 2025"}
        fields = scan(client)[1]["fields"]
        assert fields["lot_code"] == "L10/25Y2S427V"
        assert fields["disgorgement"] == "2025"
        assert fields["vintage"] is None

    def test_time_stamp_after_the_lot_is_dropped(self, client, ai):
        ai.answer = {"name": "Vino", "lot_code": "L26293 12:24"}
        assert scan(client)[1]["fields"]["lot_code"] == "L26293"

    @pytest.mark.parametrize("answer, expected", [
        ({"lot_code": ""}, None), ({"lot_code": 26293}, None), ({}, None),
        ({"lot_code": "L" + "1" * 60}, "L" + "1" * 39),
    ])
    def test_unusable_lot(self, client, ai, answer, expected):
        ai.answer = {"name": "Vino", **answer}
        assert scan(client)[1]["fields"]["lot_code"] == expected

    @pytest.mark.parametrize("vintage, expected", [
        (2020, 2020), ("2020", 2020), (None, None), ("NV", None), (1492, None), (date.today().year + 1, None),
    ])
    def test_vintage_must_be_a_real_year(self, client, ai, vintage, expected):
        ai.answer = {"name": "Vino", "vintage": vintage}
        assert scan(client)[1]["fields"]["vintage"] == expected

    def test_prompt_keeps_lot_and_disgorgement_out_of_the_vintage(self, client, ai):
        scan(client)
        prompt = ai.call_args.args[3]
        assert "Never build it from the digits of a lot code" in prompt
        assert "disgorgement date" in prompt

    def test_text_only_analysis_asks_for_no_label_fields(self, client, ai):
        resp = client.post("/api/reanalyze-wine", json={"wine_context": {"name": "Barolo"}})
        assert resp.get_json()["ok"] is True
        prompt = ai.call_args.args[3]
        assert '"lot_code"' not in prompt and '"photos"' not in prompt
        assert "vintage must be a 4-digit year or null" in prompt


class TestReanalyzeLabels:
    def store(self, name):
        with open(os.path.join(wine_app.UPLOAD_DIR, name), "wb") as f:
            f.write(photo().getvalue())

    def test_reads_front_and_back(self, client, ai):
        self.store("f.jpg")
        self.store("b.jpg")
        ai.answer = {"name": "Barolo", "lot_code": "L26145", "photos": [{}, {}]}
        data = client.post("/api/reanalyze-wine", json={"image_filenames": ["f.jpg", "b.jpg"]}).get_json()
        assert data["fields"]["lot_code"] == "L26145"
        assert "photos" not in data["fields"]
        assert len(ai.call_args.kwargs["extra_images"]) == 1

    def test_single_filename_still_works(self, client, ai):
        self.store("f.jpg")
        assert client.post("/api/reanalyze-wine", json={"image_filename": "f.jpg"}).get_json()["ok"] is True
        assert ai.call_args.args[1] is not None and "extra_images" not in ai.call_args.kwargs

    def test_stored_photos_are_not_turned(self, client, ai):
        self.store("f.jpg")
        ai.answer = {"name": "Barolo", "photos": [{"rotation": 90}]}
        client.post("/api/reanalyze-wine", json={"image_filenames": ["f.jpg"]})
        assert stored_size("f.jpg") == (60, 40)

    def test_paths_outside_the_uploads_are_ignored(self, client, ai):
        resp = client.post("/api/reanalyze-wine", json={"image_filenames": ["../wine.db"],
                                                        "wine_context": {"name": "Barolo"}})
        assert resp.get_json()["ok"] is True
        assert ai.call_args.args[1] is None


# ── Providers ─────────────────────────────────────────────────────────────────

class TestProviderCalls:
    def test_openai_compatible_sends_every_image(self):
        client = MagicMock()
        client.chat.completions.create.return_value.choices = [MagicMock(message=MagicMock(content="{}"))]
        with patch("openai.OpenAI", return_value=client):
            wine_app._call_ai_single("openrouter", "QUJD", "image/jpeg", "p", {"openrouter_api_key": "k"},
                                     extra_images=[("REVG", "image/png")])
        kwargs = client.chat.completions.create.call_args.kwargs
        urls = [c["image_url"]["url"] for c in kwargs["messages"][0]["content"] if c["type"] == "image_url"]
        assert urls == ["data:image/jpeg;base64,QUJD", "data:image/png;base64,REVG"]
        assert kwargs["messages"][0]["content"][-1] == {"type": "text", "text": "p"}

    def test_list_of_photos_and_temperature(self):
        """The cellar scan sends its photos as a list, at temperature 0."""
        with patch("openai.OpenAI") as client:
            wine_app._call_ai("openrouter", [{"role": "user", "content": "p"}], None, {"openrouter_api_key": "k"},
                              image_b64=[("QUJD", "image/jpeg"), (None, None), ("REVG", "image/png")],
                              fast=True, temperature=0)
        kwargs = client.return_value.chat.completions.create.call_args.kwargs
        assert [part["type"] for part in kwargs["messages"][0]["content"]] == ["image_url", "image_url", "text"]
        assert kwargs["temperature"] == 0 and kwargs["extra_body"]["reasoning"]

    def test_openrouter_scan_asks_for_little_reasoning(self):
        client = MagicMock()
        client.chat.completions.create.return_value.choices = [MagicMock(message=MagicMock(content="{}"))]
        with patch("openai.OpenAI", return_value=client):
            wine_app._call_ai_single("openrouter", "QUJD", "image/jpeg", "p", {"openrouter_api_key": "k"})
            scan_kwargs = client.chat.completions.create.call_args.kwargs
            wine_app._call_chat("openrouter", [{"role": "user", "content": "hi"}], "sys",
                                {"openrouter_api_key": "k"})
            chat_kwargs = client.chat.completions.create.call_args.kwargs
        assert scan_kwargs["extra_body"] == {"reasoning": {"effort": "low"}}
        assert "extra_body" not in chat_kwargs

    def test_other_openai_compatible_providers_get_no_extra_parameters(self):
        client = MagicMock()
        client.chat.completions.create.return_value.choices = [MagicMock(message=MagicMock(content="{}"))]
        with patch("openai.OpenAI", return_value=client):
            wine_app._call_ai_single("openai", "QUJD", "image/jpeg", "p", {"openai_api_key": "k"})
        assert "extra_body" not in client.chat.completions.create.call_args.kwargs

    def test_anthropic_sends_every_image(self):
        client = MagicMock()
        client.messages.create.return_value.content = [MagicMock(type="text", text="{}")]
        with patch("anthropic.Anthropic", return_value=client):
            wine_app._call_ai_single("anthropic", "QUJD", "image/jpeg", "p", {"anthropic_api_key": "k"},
                                     extra_images=[("REVG", "image/png")])
        content = client.messages.create.call_args.kwargs["messages"][0]["content"]
        assert [c["source"]["data"] for c in content if c["type"] == "image"] == ["QUJD", "REVG"]

    def test_ollama_sends_every_image(self):
        with patch("requests.post") as post:
            post.return_value.json.return_value = {"message": {"content": "{}"}}
            wine_app._call_ai_single("ollama", "QUJD", "image/jpeg", "p", {},
                                     extra_images=[("REVG", "image/png")])
        assert post.call_args.kwargs["json"]["messages"][0]["images"] == ["QUJD", "REVG"]


# ── Storing lot and disgorgement ──────────────────────────────────────────────

class TestStoredLabelFields:
    WINE = {"name": "Franciacorta", "type": "Schaumwein", "quantity": "1",
            "lot_code": "L10/25Y2S427V", "disgorgement": "2025"}

    def add(self, client, **values):
        return client.post("/add", data={**self.WINE, **values}, headers=AJAX).get_json()["wine"]

    def test_add_stores_them_and_derives_the_bottling_date(self, client):
        wine = self.add(client)
        assert wine["lot_code"] == "L10/25Y2S427V"
        assert wine["disgorgement"] == "2025"
        assert wine["lot_bottled"] == "2025-10"

    def test_unreadable_lot_has_no_bottling_date(self, client):
        assert self.add(client, lot_code="L.M33")["lot_bottled"] is None

    def test_edit_changes_and_clears_them(self, client):
        wine = self.add(client)
        edited = client.post(f"/edit/{wine['id']}", headers=AJAX,
                             data={**self.WINE, "lot_code": "L07424", "disgorgement": ""}).get_json()["wine"]
        assert edited["lot_code"] == "L07424" and edited["disgorgement"] is None
        assert edited["lot_bottled"] == "2024-03"

    def test_edit_without_the_fields_keeps_them(self, client):
        wine = self.add(client)
        edited = client.post(f"/edit/{wine['id']}", headers=AJAX,
                             data={"name": "Franciacorta", "quantity": "2"}).get_json()["wine"]
        assert edited["lot_code"] == "L10/25Y2S427V" and edited["disgorgement"] == "2025"

    def test_card_carries_them_for_the_detail_view(self, client):
        self.add(client)
        html = client.get("/").get_data(as_text=True)
        assert 'data-lot_code="L10/25Y2S427V"' in html
        assert 'data-lot_bottled="2025-10"' in html
        assert 'data-disgorgement="2025"' in html

    def test_copy_for_another_vintage_drops_them(self, client):
        wine = self.add(client, year="2020")
        other = client.post(f"/duplicate/{wine['id']}", data={"new_year": "2021"},
                            headers=AJAX).get_json()["wine"]
        same = client.post(f"/duplicate/{wine['id']}", data={}, headers=AJAX).get_json()["wine"]
        assert other["lot_code"] is None and other["disgorgement"] is None
        assert same["lot_code"] == "L10/25Y2S427V"

    def test_existing_database_gets_the_columns(self, db):
        columns = {row[1] for row in db.execute("PRAGMA table_info(wines)")}
        assert {"lot_code", "disgorgement"} <= columns

    def test_export_and_import_keep_them(self, client):
        import zipfile
        self.add(client)
        archive = zipfile.ZipFile(io.BytesIO(client.get("/export").data))
        exported = json.loads(archive.read("wines.json"))
        assert exported[0]["lot_code"] == "L10/25Y2S427V" and exported[0]["disgorgement"] == "2025"
        assert "lot_code" in archive.read("wines.csv").decode("utf-8-sig").splitlines()[0]


# ── Texts ─────────────────────────────────────────────────────────────────────

class TestScanTexts:
    KEYS = ("scan_back_title", "scan_back_hint", "scan_back_btn", "scan_skip_back", "scan_shoot",
            "scan_system_camera", "scan_app_camera", "label_lot", "placeholder_lot",
            "label_disgorgement", "placeholder_disgorgement", "label_bottled",
            "lot_bottled_unsure", "lot_vintage_hint", "lot_vintage_use")

    def test_every_language_has_the_scan_texts(self):
        from translations import TRANSLATIONS
        for lang, texts in TRANSLATIONS.items():
            for key in self.KEYS:
                assert texts.get(key), f"{lang}: {key}"
            assert "{date}" in texts["lot_bottled_unsure"] and "{year}" in texts["lot_vintage_hint"]

    def test_scan_panel_and_form_fields_are_rendered(self, client):
        with patch("app.load_options", return_value={**wine_app.HA_OPTIONS, **AI_OPTS}):
            html = client.get("/").get_data(as_text=True)
        for marker in ('id="scanVideo"', 'id="scanFileInput"', 'onclick="scanSkipBack()"',
                       'static/ai-scan.js', 'id="wine_lot_code"', 'id="wine_disgorgement"', 'id="lotHint"'):
            assert marker in html, marker


# ── Web search for the grape varieties ────────────────────────────────────────

class TestWebSearch:
    OPENROUTER = {"ai_provider": "openrouter", "openrouter_api_key": "k", "ai_web_search": "on"}

    @pytest.fixture
    def web(self):
        """OpenRouter with web search on; `web.scan` and `web.found` are the two AI answers."""
        with patch("app.load_options", return_value={**wine_app.HA_OPTIONS, **self.OPENROUTER}) as opts, \
                patch("app._call_ai_single") as single, patch("app._call_ai") as lookup:
            single.side_effect = lambda *a, **k: json.dumps(lookup.scan)
            lookup.side_effect = lambda *a, **k: json.dumps(lookup.found)
            lookup.scan = {"name": "il Grigio", "producer": "Collavini", "wine_type": "Schaumwein", "grape": None}
            lookup.found = {"grape": "Chardonnay, Pinot Grigio", "found": True}
            lookup.opts = opts
            yield lookup

    def test_missing_grape_is_looked_up(self, client, web):
        _, data = scan(client)
        assert data["fields"]["grape"] == "Chardonnay, Pinot Grigio"
        assert data["web_filled"] == ["grape"]
        assert web.call_count == 1
        assert web.call_args.kwargs["web"] is True and web.call_args.kwargs["fast"] is True
        prompt = web.call_args.args[1][0]["content"]
        assert "il Grigio, Collavini, sparkling wine" in prompt

    def test_grape_on_the_label_needs_no_search(self, client, web):
        web.scan = {"name": "Barolo", "grape": "Nebbiolo"}
        _, data = scan(client)
        assert data["fields"]["grape"] == "Nebbiolo" and data["web_filled"] == []
        assert web.call_count == 0

    def test_no_search_without_a_name(self, client, web):
        web.scan = {"name": "", "grape": None}
        scan(client)
        assert web.call_count == 0

    @pytest.mark.parametrize("found", [
        {"grape": "Glera", "found": False},       # a guess, not a search result
        {"grape": None, "found": True}, {"grape": "  ", "found": True}, {"grape": ["Glera"], "found": True},
        ["Glera"], "no json",
    ])
    def test_unconfirmed_answers_are_dropped(self, client, web, found):
        web.found = found
        resp, data = scan(client)
        assert resp.status_code == 200 and data["ok"] is True
        assert data["fields"]["grape"] is None and data["web_filled"] == []

    def test_failed_search_does_not_fail_the_scan(self, client, web):
        web.side_effect = RuntimeError("search down")
        resp, data = scan(client)
        assert resp.status_code == 200 and data["ok"] is True and data["web_filled"] == []

    def test_off_by_default(self, client, web):
        web.opts.return_value = {**wine_app.HA_OPTIONS, **self.OPENROUTER, "ai_web_search": ""}
        _, data = scan(client)
        assert web.call_count == 0 and data["web_filled"] == []

    def test_only_with_openrouter(self, client, web):
        web.opts.return_value = {**wine_app.HA_OPTIONS, "ai_provider": "openai", "openai_api_key": "k",
                                 "ai_web_search": "on"}
        scan(client)
        assert web.call_count == 0

    def test_reload_via_ai_looks_it_up_too(self, client, web):
        data = client.post("/api/reanalyze-wine", json={"wine_context": {"name": "il Grigio"}}).get_json()
        assert data["fields"]["grape"] == "Chardonnay, Pinot Grigio"

    def test_request_carries_the_search_plugin(self):
        client = MagicMock()
        client.chat.completions.create.return_value.choices = [MagicMock(message=MagicMock(content="{}"))]
        with patch("openai.OpenAI", return_value=client):
            wine_app._call_ai("openrouter", [{"role": "user", "content": "q"}], None,
                              {"openrouter_api_key": "k"}, fast=True, web=True)
            body = client.chat.completions.create.call_args.kwargs["extra_body"]
            wine_app._call_ai("openai", [{"role": "user", "content": "q"}], None,
                              {"openai_api_key": "k"}, fast=True, web=True)
            other = client.chat.completions.create.call_args.kwargs
        assert body["plugins"] == [{"id": "web", "engine": "parallel", "mode": "fast", "max_results": 3}]
        assert body["reasoning"] == {"effort": "low"}
        assert "extra_body" not in other

    def test_setting_is_saved_and_cleared(self, client):
        assert client.get("/api/ai-settings").get_json()["settings"]["ai_web_search"] == ""
        client.post("/api/ai-settings", json={"ai_provider": "openrouter", "ai_web_search": "on"})
        assert client.get("/api/ai-settings").get_json()["settings"]["ai_web_search"] == "on"
        assert wine_app.web_search_enabled(wine_app.load_options()) is True
        client.post("/api/ai-settings", json={"ai_web_search": ""})
        assert client.get("/api/ai-settings").get_json()["settings"]["ai_web_search"] == ""

    def test_texts_and_toggle(self, client):
        from translations import TRANSLATIONS
        for lang, texts in TRANSLATIONS.items():
            for key in ("settings_ai_web_search", "settings_ai_web_search_hint", "ai_web_filled"):
                assert texts.get(key), f"{lang}: {key}"
        assert 'id="aiWebSearchToggle"' in client.get("/").get_data(as_text=True)
