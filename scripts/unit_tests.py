#!/usr/bin/env python3
"""Run the release's unit tests with pytest.

This is the same suite release.yml, pages.yml and scripts/release.py run. Run it
inside the uv environment: `uv run python scripts/unit_tests.py` (or
directly after `direnv allow`). Browser tests skip when Playwright's Chromium is
not installed; run `uv run python -m playwright install chromium`.
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

SCRIPTS_XDIST = (
    "test_version.py",
    "test_uv_config.py",
    "test_build_jdk.py",
    "test_release.py",
    "test_release_assets.py",
    "test_notices.py",
    "test_sync_notice_prices.py",
    "test_history_runs.py",
    "test_tower_floors.py",
    "test_event_banners.py",
    "test_recreate_promotions.py",
    "test_check_run_quests.py",
    "test_build_event_notices.py",
    "test_audit_notices.py",
    "test_audit_summon_links.py",
    "test_build_remaining_summon_notices.py",
    "test_build_summon_notice_repair_pack.py",
    "test_native_notice_costume_bonus.py",
    "test_notice_event_bonuses.py",
    "test_notice_fidelity.py",
    "test_notice_icons.py",
    "test_notice_templates.py",
    "test_rich_notice_content.py",
    "test_game_text.py",
    "test_master_text.py",
    "test_export_translations.py",
    "test_language_packs.py",
    "test_check_translations.py",
    "test_make_noto_subsets.py",
    "test_serve.py",
)

ANDROID_XDIST = (
    "test_privacy.py",
    "test_second_screen_text.py",
    "test_second_runtime.py",
    "test_second_map.py",
    "test_second_map_page.py",
    "test_second_battle.py",
    "test_second_battle_page.py",
    "test_battle_live.py",
    "test_map_live.py",
    "test_second_screen_manifest.py",
    "test_second_screen_close.py",
    "test_update_apk.py",
    "test_build_info.py",
    "test_notice_pack.py",
    "test_master_patch.py",
    "test_assemble_stream.py",
    "test_client_days.py",
    "test_bunker_button.py",
    "test_game_regions.py",
    "test_build_signing.py",
    "test_bunker_language.py",
    "test_textures_page.py",
    "test_game_fonts.py",
    "test_info_icon_size.py",
    "test_bunker_text.py",
    "test_bunker_catalogue.py",
    "test_bunker_pseudo.py",
    "test_player_pages.py",
    "test_deckbuilder_text.py",
    "test_launcher_status.py",
    "test_sign_off.py",
    "test_bunker_text_java.py",
    "test_launcher_text.py",
    "test_android_auto_deploy.py",
    "test_battle_mods.py",
    "test_free_cam.py",
    "test_arena_points.py",
    "test_set_items.py",
    "test_archive_search.py",
    "test_story_enemies_update.py",
    "test_mods.py",
    "test_challenges.py",
    "test_challenges_live.py",
    "test_controller_rules.py",
    "test_controller_frame.py",
    "test_controller_page.py",
    "test_content_choices.py",
    "test_calendar_timeline.py",
    "test_presets.py",
    "test_players.py",
    "test_archive_links.py",
    "test_voice_language.py",
    "test_title_now.py",
    "test_display.py",
    "test_scene.py",
    "test_pods_served.py",
    "test_http_contract.py",
    "test_bunker_http.py",
    "test_visual_bunker.py",
    "test_remote_server.py",
)

ANDROID_BROWSER = (
    "test_deck_builder_page.py",
    "test_tab_strip.py",
    "test_archive_landscape.py",
    "test_archive_viewer.py",
    "test_launcher_navigation.py",
    "test_content_picker.py",
    "test_inventory_filters.py",
    "test_summon_scroll.py",
)

IOS_XDIST = (
    "test_ipa_stream.py",
    "test_sign_ipa.py",
    "test_release_updater.py",
    "test_lt_text.py",
    "test_framework_build.py",
    "test_ios_auto_deploy.py",
    "test_ios_regions.py",
    "test_server_setting.py",
)


def pytest(directory: str, tests: tuple[str, ...], *, xdist: bool = False) -> None:
    command = [sys.executable, "-m", "pytest", "-q"]
    if xdist:
        command.extend(["-n", "auto", "--dist", "loadfile"])
    subprocess.run([*command, *tests], cwd=ROOT / directory, check=True)


def run_suite() -> int:
    pytest("scripts", ("test_shared_mods.py",))
    pytest("scripts", SCRIPTS_XDIST, xdist=True)
    pytest("android/tools", ANDROID_XDIST, xdist=True)
    # One Playwright session for all browser tests. Each case gets an isolated context.
    pytest("android/tools", ANDROID_BROWSER)
    pytest("android/tools", ("test_archive_launcher.py", "test_pod_static.py"))
    pytest("ios/tools", IOS_XDIST, xdist=True)
    pytest("web", ("test_build_site.py",))
    # The release notes: CHANGELOG.md has a section for VERSION.
    subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; sys.path.insert(0, 'scripts'); import release_assets; "
            "release_assets.changelog_section(open('CHANGELOG.md').read(), open('VERSION').read().strip())",
        ],
        cwd=ROOT,
        check=True,
    )
    return 0


def main() -> int:
    return run_suite()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"unit_tests: {error}", file=sys.stderr)
        sys.exit(1)
