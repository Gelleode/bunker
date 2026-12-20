"""Design preferences, regional assets, and Pod Programs to Archive navigation."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from xml.etree import ElementTree

import bunker_ui
import pytest
from archive import catalogue, exhibits, portfolios
from archive.almanac import LAST, Stock, _window
from archive.content import Archive
from archive.discovery import Hit, excerpt, search
from archive.regions import art_variants, event_bundles, language_root
from archive.schedule import LAUNCH, Stored, with_additional_summons

ROOT = Path(__file__).resolve().parents[2]


class TestVisualDesign:
    def test_visual_by_default_and_explicit_desktop_preference_wins(self):
        request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()), cookies={})
        assert bunker_ui.enabled(request)
        request.cookies["lunar_design"] = "classic"
        assert not bunker_ui.enabled(request)
        request.cookies["lunar_design"] = "new"
        assert bunker_ui.enabled(request)
        request.app.state.new_design = lambda: False
        assert not bunker_ui.enabled(request)
        request.cookies.clear()
        request.app.state.new_design = lambda: True
        assert bunker_ui.enabled(request)

    def test_exact_record_id_even_when_two_weapons_share_a_model(self):
        record = dict(matched_text_key="weapons.name.replace.wp001516", weapon_actor_asset_id="wp001517")
        assert bunker_ui.entry("weapon", record) == "/records?tab=weapons&q=replace.wp001516"
        assert bunker_ui.entry("costume", dict(costume_actor_asset_id="ch026005")) == "/costume/ch026005"
        assert not bunker_ui.entry("costume", dict(costume_actor_asset_id="../setup"))
        assert bunker_ui.entry("memoir", dict(PartsGroupId=3)) == "/records?tab=memoirs&q=3"
        assert bunker_ui.entry("important", dict(ReportId=8)) == "/records?tab=reports&q=8"
        assert bunker_ui.entry("important", dict(CageMemoryId=17)) == "/records?tab=archives&q=17"
        assert bunker_ui.entry("debris", dict(ThoughtAssetId=123)) == "/records?tab=debris&q=123"

    def test_costume_series_are_unique_and_use_stable_ids(self):
        groups = bunker_ui._SERIES
        ids = [ident for members in groups.values() for ident in members]
        assert len(ids) == len(set(ids))
        assert len(ids) == len(bunker_ui._SERIES_BY_ID)
        assert bunker_ui._SERIES_BY_ID[31019] == "Abyssal"
        assert bunker_ui._SERIES_BY_ID[21000] == "Dissenting"
        for label in ("Guardian", "False Guardian"):
            for ident in groups[label]:
                assert bunker_ui._SERIES_BY_ID[ident] == label

    def test_gem_path_is_the_currency_icon(self):
        assert list(bunker_ui.pictures("symbol", "gem", False, ("ja",))) == ["gem/gem/gem_standard"]
        assert list(bunker_ui.pictures("symbol", "../gem", True, ("en",))) == []

    @pytest.mark.parametrize(
        ("rerun", "original"),
        ((518, 503), (525, 507), (529, 508), (533, 513)),
        ids=("518-503", "525-507", "529-508", "533-513"),
    )
    def test_record_uses_its_original_poster_if_the_rerun_art_is_missing(self, rerun, original):
        choices = list(art_variants(*event_bundles(rerun)))
        base = "ui/quest/ja/banner/event_banner_{}.assetbundle"
        assert choices.index(base.format(rerun)) < choices.index(base.format(original))
        assert len(event_bundles(575)) == 2

    def test_language_selected_from_the_installed_resources(self):
        with TemporaryDirectory() as d:
            bundles = Path(d)
            (bundles / "text/ja").mkdir(parents=True)
            assert language_root(bundles, "text").name == "ja"
            (bundles / "text/en").mkdir()
            assert language_root(bundles, "text").name == "en"
            assert language_root(bundles, "text", "ja").name == "ja"
        assert list(art_variants("ui/gacha/en/x", "ui/gacha/en/y"))[:4] == [
            "ui/gacha/en/x",
            "ui/gacha/en/y",
            "ui/gacha/ja/x",
            "ui/gacha/ja/y",
        ]


class TestRecordFilters:
    @pytest.fixture(autouse=True)
    def record_filters(self):
        self.archive = Archive(Path("unused.db"), ROOT)
        self.tables = {}
        self.archive.master = lambda table: self.tables.get(table, [])
        self.archive.texts = lambda prefix: {prefix + "318": "Variation: A. Phantom"}

    def test_weapon_rarity_belongs_to_the_catalogue_story(self):
        self.tables["m_catalog_weapon"] = [dict(WeaponId=n) for n in (1, 3, 4)]
        self.tables["m_weapon"] = [
            dict(WeaponId=n, WeaponCategoryType=category, WeaponType=1, AssetVariationId=asset, RarityType=stars)
            for n, category, asset, stars in [(1, 1, 516, 20), (2, 1, 516, 30), (3, 2, 516, 50), (4, 1, 517, 40)]
        ]
        keys = {"wp001516", "replace.wp001516", "wp001517"}
        menu, allowed = catalogue.record_filter(self.archive, "weapons", keys, {"rarity": "2"})
        assert allowed == {"wp001516"}
        assert [(o["value"], o["count"]) for o in menu["options"]] == [("", 3), ("2", 1), ("4", 1), ("unrated", 1)]
        for choice, expected in (("unrated", {"replace.wp001516"}), ("invalid", keys)):
            assert catalogue.record_filter(self.archive, "weapons", keys, {"rarity": choice})[1] == expected

    def test_event_memberships_are_distinct_and_can_overlap(self):
        self.tables["m_parts"] = [dict(PartsId=i, PartsGroupId=g) for i, g in [(1, 401), (2, 401), (3, 402), (4, 403)]]
        self.tables["m_event_quest_display_item_group"] = [
            dict(EventQuestDisplayItemGroupId=g, PossessionType=t, PossessionId=i)
            for g, t, i in [(7, 4, 1), (7, 4, 2), (7, 1, 4), (7, 4, 0), (8, 4, 1), (8, 4, 3), (9, 4, 4)]
        ]
        self.tables["m_event_quest_chapter"] = [
            dict(EventQuestChapterId=i, EventQuestType=t, EventQuestDisplayItemGroupId=g)
            for i, t, g in [(318, 2, 7), (333, 2, 8), (500, 1, 9)]
        ]
        assert self.archive.memoir_events()["318"] == ("Aurora Phantom", {"401"})
        keys = {"401", "402", "403"}
        for event, expected in [("318", {"401"}), ("333", {"401", "402"}), ("any", {"401", "402"}), ("none", {"403"})]:
            menu, allowed = catalogue.record_filter(self.archive, "memoirs", keys, {"event": event})
            assert allowed == expected
            assert len(menu["options"]) == 5

    def test_series_search_and_reader_navigation_keep_the_event(self):
        self.archive.memoir_events = lambda: {"318": ("Phantom", {"401", "402", "403", "404"})}
        base = "/records?tab=memoirs"
        groups = [dict(id=g, label=g, count=3, href=base + "&group=" + g) for g in ("0", "1", "2")]
        section = dict(buckets=[dict(tab="memoirs", label="Memoirs", href=base, groups=groups)])

        def view(**params):
            rows = [dict(key=str(401 + i), title="A & B" if i != 2 else "C", group=str(i // 3)) for i in range(9)]
            return catalogue.record_view(self.archive, section, "memoirs", rows, params)

        listing = view(group="0", event="318")
        assert [g["count"] for g in listing["groups"]] == [3, 1]
        assert listing["all_count"] == 4
        assert [row["key"] for row in listing["rows"]] == ["401", "402", "403"]
        assert listing["record_filter"]["options"][-1]["href"] == base + "&group=0&event=318"
        detail = view(group="0", event="318", entry="401", find="A & B")
        assert detail["count"] == 2
        assert detail["next"] == base + "&event=318&group=0&entry=402&find=A+%26+B"
        assert detail["back"] == base + "&event=318&group=0&find=A+%26+B&focus=401"
        assert view(event="318", q="0405")["item"]["key"] == "405"
        assert view()["shelf"]["href"] == base
        assert view()["groups"] == groups

    @pytest.mark.parametrize("tab", ("weapons", "memoirs", "reports"))
    def test_no_metadata_leaves_records_accessible(self, tab):
        assert catalogue.record_filter(self.archive, tab, {"1"}, {"event": "any"}) == (None, {"1"})


class TestMobileNavigation:
    @pytest.mark.parametrize("name", ("MainActivity", "ToolsActivity", "ArchiveActivity"))
    def test_rotation_keeps_the_webview_and_draft(self, name):
        main = ROOT / "android/app/src/main"
        activities = ElementTree.parse(main / "AndroidManifest.xml").findall("application/activity")
        ns = "{http://schemas.android.com/apk/res/android}"
        names = {node.get(ns + "name"): node for node in activities}
        config = set(names["." + name].get(ns + "configChanges", "").split("|"))
        assert {"orientation", "screenSize", "screenLayout", "smallestScreenSize"} <= config
        source = (main / "java/org/veritr1x/bunker" / (name + ".java")).read_text(encoding="utf-8")
        assert "onConfigurationChanged" in source

    def test_close_is_available_to_both_services(self):
        script = (ROOT / "overlays/python/web/static/js/visual.js").read_text(encoding="utf-8")
        assert 'home ? "/bunker/close"' in script
        assert 'link("/bunker/close"' in script
        ios = (ROOT / "ios/launcher/LunarTools.m").read_text(encoding="utf-8")
        close = next(line for line in ios.splitlines() if 'path isEqual:@"/bunker/close"' in line)
        assert "local:action.request.URL" in close
        assert "isMainFrame" in close
        assert "!self.archive" not in close


class TestBannerlessSummons:
    @pytest.fixture(autouse=True)
    def summon_archive(self):
        folder = TemporaryDirectory()
        try:
            local_root = Path(folder.name)
            self.path = local_root / "summon-list.json"
            self.archive = SimpleNamespace(
                revision=local_root,
                texts=lambda prefix: {prefix + "limited_35": "Extra summon"},
                master=lambda table: [{"ConsumableItemId": 428, "ShopTransitionGachaId": 34}],
            )
            self.base = Stored(
                {
                    "summons": [
                        {
                            "key": "2021-09",
                            "label": "September",
                            "items": [{"id": 34, "title": "Home", "medal": {"id": 11}, "shops": [{"id": 15}]}],
                        }
                    ]
                }
            )
            yield
        finally:
            folder.cleanup()

    def test_unavailable_catalogue_leaves_regular_entries_alone(self):
        for contents in (None, "{", "null", '{"summons":[{}, 1, {"id": 35, "asset": "../../file"}]}'):
            if contents:
                self.path.write_text(contents, encoding="utf-8")
            assert with_additional_summons(self.archive, self.base, self.path) is self.base

    def test_shared_medals_require_an_exact_match_and_never_guess_an_end_date(self):
        image = self.archive.revision / "assetbundle/ui/gacha/ja/limited_35/banner.assetbundle"
        image.parent.mkdir(parents=True)
        image.touch()
        extra = {"id": 35, "asset": "limited_35", "start": LAUNCH, "follows": 34, "medal": 428}
        data = {"paid": [35], "summons": [extra, extra, dict(extra, id=34), dict(extra, id=36, medal=7, start=None)]}
        self.path.write_text(json.dumps(data), encoding="utf-8")
        result = with_additional_summons(self.archive, self.base, self.path)
        assert len(self.base.tabs["summons"]) == 1
        assert [item["id"] for item in result.listing("summons")[-1]["items"]] == [35, 36]
        found = result.find("summons", 35)
        assert found["title"] == "Extra summon"
        assert found["paid"]
        assert found["opening"]
        assert not found["runs"]
        assert found["related"]["id"] == 34
        assert found["medal"]["id"] == 11
        assert found["shops"] == [{"id": 15}]
        assert "/ja/" in found["hero"]
        other = result.find("summons", 36)
        assert not other["shops"]
        assert not other["opening"]
        assert not other["paid"]


class TestArchiveDiscovery:
    def test_character_index_previews_use_installed_looks_and_keep_group_links(self):
        people = [
            dict(id=1, subject="ch010001", name="A", costumes=1, icon=None, full=None, backdrop=None),
            dict(id=2, subject="ch011001", name="B", costumes=1, icon=None, full=None, backdrop=None),
        ]

        def families(tab, available):
            return [] if tab == "cast" else [dict(family="mt001", name="Beast", section="Enemy", models=[dict(asset="mt001003")])]

        archive = SimpleNamespace(
            characters=lambda: people,
            companions=lambda **kwargs: [],
            master=lambda _: [],
            model_families=families,
            music_section=str,
            model_section=str,
        )
        present = {"mt001003", "ch011001"}.intersection
        directory = exhibits.collection(archive, "characters", "Characters", {}, present)
        buckets = {row["tab"]: row for row in directory["buckets"]}
        assert buckets["enemies"]["groups"][0]["href"] == "/models/enemies/mt001"

        def tiles():
            rows = portfolios.plates(archive, directory, {}, {p["id"]: p for p in people}, available=present)
            return {tile["href"]: tile for row in rows for tile in row["tiles"]}

        assert tiles()["/characters?tab=enemies"]["model"] == "mt001003"
        assert "/characters?tab=cast" not in tiles()
        buckets["enemies"]["groups"].clear()
        assert "/viewer/ch011001" in tiles()
        assert "/viewer/ch010001" not in tiles()
        # The viewer offers every installed character, so the tile names none of them.
        assert tiles()["/viewer/ch011001"]["detail"] == "1 character"
        assert "extra" not in directory

    def test_query_matches_localized_names_and_keeps_exact_record_keys(self):
        entries = [
            (Hit("records", "Name", "", "", "/records?entry=replace.wp001516"), "name", "wp001516"),
            (Hit("characters", "Name", "", "", "/costume/ch001001"), "name", "ch001001"),
        ]
        archive = SimpleNamespace(search=lambda _: {"records": [], "lines": []})
        menu = [("records", "Records", "/records"), ("characters", "Characters", "/characters")]
        result = search(archive, "ＮＡＭＥ", {}, (entries, {}), menu, {"section": "records", "p": "invalid"})
        assert [option["count"] for option in result["options"]] == [2, 1, 1]
        assert result["hits"] == [entries[0][0]]
        assert result["at"] == 1
        assert search(archive, "#ch001001", {}, (entries, {}), menu, {})["hits"] == [entries[1][0]]

    def test_text_snippet_includes_the_match_in_a_long_record(self):
        value = excerpt("<b>Opening</b>" + ("a" * 800) + "Needle" + ("b" * 800), "needle")
        assert "Needle" in value
        assert len(value) <= 142

    def test_calendar_hides_out_of_service_dates_and_clamps_permanent_offers(self):
        assert _window({"start": 0}) is None
        assert _window({"start": LAST + 1}) is None
        assert _window({"start": LAUNCH, "end": LAST + 1}) == [0, 100]
        assert _window({"start": LAUNCH}) == [0, 0]

    def test_shop_rewards_require_the_same_cell_order_and_counts(self):
        tables = {
            "m_shop_item_cell": [{"ShopItemCellId": 2, "ShopItemId": 3}],
            "m_shop_item": [{"ShopItemId": 3, "PriceType": 2}],
            "m_shop_item_cell_group": [{"ShopItemCellId": 2, "ShopItemCellGroupId": 4, "SortOrder": 0}],
            "m_shop_item_content_possession": [{"ShopItemId": 3, "SortOrder": 1, "PossessionType": 13, "PossessionId": 5, "Count": 1}],
            "m_shop": [{"ShopId": 7, "ShopItemCellGroupId": 4}],
            "m_important_item": [{"ImportantItemId": 5, "AssetCategoryId": 1, "AssetVariationId": 2, "ReportId": 17}],
        }
        with TemporaryDirectory() as folder:
            asset = "ui/important_item/important001002/important001002_standard.assetbundle"
            image = Path(folder) / asset
            image.parent.mkdir(parents=True)
            image.touch()
            stock = Stock(SimpleNamespace(master=lambda table: tables.get(table, []), art_root=folder))
            sale = {"gets": [{"name": "Report", "count": 1}]}
            shop = {"id": 7, "items": [sale]}
            grant = stock.lineup(shop)["items"][0]["gets"][0]
            assert grant["art"] == asset
            assert grant["link"] == "/records?tab=reports&q=17"
            assert "link" not in sale["gets"][0]
            sale["gets"][0]["count"] = 2
            assert "art" not in stock.lineup(shop)["items"][0]["gets"][0]
            sale["gets"][0]["count"] = 1
            shop["items"].append(sale)
            assert "link" not in stock.lineup(shop)["items"][0]["gets"][0]
