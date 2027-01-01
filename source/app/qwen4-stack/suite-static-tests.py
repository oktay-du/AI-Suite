"""Static AI Suite tests.

These tests read files only. They do not start the Suite, call HTTP endpoints,
load models or touch the GPU, so they are safe during quantization.
"""

import ast
import importlib.util
import json
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parent
SUITE = BASE.parent / "AI-Suite-WebUI.py"


def load_json(name):
    return json.loads((BASE / name).read_text(encoding="utf-8"))


def main():
    with tempfile.TemporaryDirectory() as directory:
        run(Path(directory))


def run(work):
    checks = []
    legacy_missing = []
    original = (BASE.parent / "AI-Suite-Original-7861.py").read_text("utf8")
    inventory = {}
    active_missing = []

    def legacy(name, condition):
        if not condition:
            legacy_missing.append(name)

    def check(name, condition):
        checks.append((name, bool(condition)))

    registry = load_json("program-registry.json")
    actions = load_json("suite-actions.json")
    settings = load_json("suite-settings.json")
    capabilities = load_json("suite-capabilities.json")
    i18n = load_json("suite-i18n.json")
    openapi = load_json("suite-openapi.json")
    lock_path = work / "gpu-lock.json"
    lock_path.write_text('{"active": true}', encoding="utf-8")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))

    check(
        "program registry tree", registry.get("tree", {}).get("id") == "user-local-ai"
    )
    action_ids = [item["id"] for item in actions["actions"]]
    check("action ids unique", len(action_ids) == len(set(action_ids)))
    for required in [
        "programs.tree",
        "llama.profiles.read",
        "actions.list",
        "settings.read",
        "capabilities.read",
        "chat.ask",
        "character.train",
    ]:
        check(f"action {required}", required in action_ids)
    check(
        "settings audit without content",
        settings.get("audit_log") is True
        and settings.get("audit_include_content") is False,
    )
    check("capability matrix", len(capabilities.get("capabilities") or []) >= 10)
    check(
        "English source language",
        settings.get("source_language") == "en" and i18n.get("source_language") == "en",
    )
    check(
        "code AI MCP CLI API English",
        all(
            settings.get(key) == "en"
            for key in [
                "code_language",
                "ai_language",
                "mcp_language",
                "cli_language",
                "api_language",
            ]
        ),
    )
    check(
        "translations separate",
        i18n.get("translation_languages") == ["de", "tr", "fa", "ar"]
        and i18n["strings"]["programs"]["en"] == "Programs",
    )
    check(
        "openapi contract",
        openapi.get("openapi") == "3.1.0"
        and "/actions/tags.build" in openapi.get("paths", {}),
    )
    check("gpu lock shape", isinstance(lock.get("active"), bool))

    suite = SUITE.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(suite)
    tabs = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "TABS"
    )
    container = next(
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.With)
        and isinstance(n.items[0].context_expr, ast.Call)
        and any(
            kw.arg == "elem_id" and getattr(kw.value, "value", None) == "suite-tabs"
            for kw in n.items[0].context_expr.keywords
        )
    )
    actual = [
        ast.literal_eval(n.items[0].context_expr.args[0])
        for n in container.body
        if isinstance(n, ast.With)
        and isinstance(n.items[0].context_expr, ast.Call)
        and getattr(n.items[0].context_expr.func, "attr", "") == "Tab"
    ]
    check("current UI tabs", len(tabs) == 10 and tuple(actual) == tabs)
    # The old UI used a single embedded JS application. Keep its coverage
    # inventory separate so renamed controls cannot mask core regressions.
    for marker in [
        "suite-actions.json",
        "suite-settings.json",
        "suite-capabilities.json",
        "suite-i18n.json",
        "suite-openapi.json",
        "suite-core.py",
        "suite-api.py",
        "suite-parity-tests.py",
        "Start-AI-Suite.py",
        "suite-manifest.webmanifest",
        "suite-sw.js",
        "suite-accessibility-tests.py",
        "suite-security-tests.py",
        "backup.plan",
        "diagnostics.read",
        "settings.export",
        "settings.import",
        "version.read",
        "system.summary",
        "changelog.read",
        "open.items.read",
        "acceptance.checklist",
        "mode.switch.plan",
        "mode.switch",
        "router.check",
        "processes.check",
        "mode.auto.recommend",
        "scheduled.tasks.check",
        "notification.plan",
        "mode.state.read",
        "mode.history.read",
        "mode.health.gate",
        "mode.rollback.plan",
        "mode.preflight",
        "tags.package.plan",
        "tags.obsidian.discover",
        "tags.learning.plan",
        "tags.memory.read",
        "tags.interactions",
        "tags.publisher.notes",
        "Installation details",
        "Interactions",
        "Mode state",
        "OMP preflight",
        "Recommend automatic mode",
        "Switch to OMP",
        "Switch to LU",
        "Stop All",
        "confirm('Switch to LU mode?",
        "Diagnostics and version",
        "Runtime acceptance plan",
        "self_config.plan",
        "runtime.acceptance.plan",
        "audit.read",
        "maintenance.plan",
        "lustify.bench.plan",
        "Reload audit log",
        "Create self-configuration plan",
        "Check trainer dataset",
        "trainer.dataset.check",
        "programs.control.plan",
        "settings.update",
        "characters.list",
        "tags.catalog",
        "applySettings",
        "SUITE_TRANSLATIONS",
        "Character previews",
        "build_tag_config",
        "pollGamepad",
        "local processing",
        "suite-audit.jsonl",
        "prefers-reduced-motion",
        "forced-colors",
        ":focus-visible",
        "SUITE_JS",
        "Alt+C",
        "result_envelope",
    ]:
        if marker not in suite:
            active_missing.append(marker)
        if marker in action_ids:
            owner = "registered_action"
            present = "/actions/" + marker in openapi["paths"]
        elif (BASE / marker).is_file() or (BASE.parent / marker).is_file():
            owner = "component"
            present = True
        elif marker in suite:
            owner = "active_ui"
            present = True
        else:
            owner = "legacy_ui"
            present = marker in original
        inventory[marker] = owner
        legacy(f"suite marker {marker}", present)
    check("no external Google Font", "GoogleFont" not in suite)
    for german_label in [
        "🧩 Programme",
        "Programmbaum",
        "Aktionsregistry",
        "Suite-Einstellungen",
        "Fähigkeits- und Abnahmematrix",
        "GPU-Sperre",
        "Fehler markieren",
        "Charakterauswahl",
        "Charakter trainieren",
    ]:
        check(f"no German UI label {german_label}", german_label not in suite)

    spec = importlib.util.spec_from_file_location("suite_mcp", BASE / "suite-mcp.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.REGISTRY_PATH = BASE / "program-registry.json"
    module.GPU_LOCK_PATH = lock_path
    module.ACTIONS_PATH = BASE / "suite-actions.json"
    module.SETTINGS_PATH = BASE / "suite-settings.json"
    module.CAPABILITIES_PATH = BASE / "suite-capabilities.json"
    module.I18N_PATH = BASE / "suite-i18n.json"
    module.OPENAPI_PATH = BASE / "suite-openapi.json"
    module.CORE_PATH = BASE / "suite-core.py"
    module.AUDIT_PATH = work / "suite-audit-test.jsonl"
    tool_names = [tool["name"] for tool in module.TOOLS]
    for required in [
        "list_actions",
        "describe_action",
        "settings_read",
        "capabilities",
        "translations_read",
        "openapi_read",
        "tags_build",
        "settings_update",
        "characters_list",
        "presets_export",
        "presets_import",
        "tags_catalog",
        "self_config_plan",
        "trainer_dataset_check",
        "program_control_plan",
        "runtime_acceptance_plan",
        "audit_read",
        "maintenance_plan",
        "lustify_bench_plan",
        "backup_plan",
        "diagnostics_read",
        "settings_export",
        "settings_import",
        "version_read",
        "system_summary",
        "changelog_read",
        "open_items_read",
        "acceptance_checklist",
        "mode_switch_plan",
        "mode_switch",
        "router_check",
        "processes_check",
        "mode_auto_recommend",
        "scheduled_tasks_check",
        "notification_plan",
        "mode_state_read",
        "mode_history_read",
        "mode_health_gate",
        "mode_rollback_plan",
        "mode_preflight",
        "tags_package_plan",
        "tags_obsidian_discover",
        "tags_learning_plan",
        "tags_memory_read",
        "tags_interactions",
        "tags_publisher_notes",
        "program_tree",
        "llama_profiles",
        "gpu_lock",
    ]:
        check(f"mcp tool {required}", required in tool_names)
    check(
        "mcp list_actions",
        len(module.call("list_actions", {})["actions"]) == len(action_ids),
    )
    check(
        "mcp translations_read",
        module.call("translations_read", {})["source_language"] == "en",
    )
    check("mcp openapi_read", module.call("openapi_read", {})["openapi"] == "3.1.0")
    tag_config = module.call(
        "tags_build",
        {
            "tags": ["wet sheets", "flash"],
            "characters": ["Noor"],
            "prompt": "adult woman in bed",
        },
    )
    check(
        "mcp tags_build",
        tag_config["chain_candidates"] == ["ebony-m8"]
        and "Noor" in tag_config["prompt"],
    )
    check(
        "mcp list_models core",
        any(item["id"] == "jib-moss" for item in module.call("list_models", {})),
    )
    check(
        "mcp self_config_plan",
        module.call("self_config_plan", {"url": "https://civitai.com/models/1"})[
            "source"
        ]
        == "civitai",
    )
    check(
        "mcp trainer_dataset_check",
        module.call("trainer_dataset_check", {"folder": "C:\\does-not-exist"})["ready"]
        is False,
    )
    check(
        "mcp runtime_acceptance_plan",
        len(module.call("runtime_acceptance_plan", {})["commands"]) == 12,
    )
    plan = {"program": "ai-suite", "action": "status"}
    try:
        module.call("program_control_plan", plan)
    except PermissionError:
        check("mcp program plan requires confirmation", True)
    else:
        raise AssertionError("Missing program plan confirmation")
    check(
        "mcp program_control_plan",
        module.call("program_control_plan", dict(plan, confirm=True))["name"]
        == "AI Suite",
    )
    check("mcp audit_read", module.call("audit_read", {})["content_included"] is False)
    check(
        "mcp maintenance_plan",
        len(module.call("maintenance_plan", {})["commands"]) == 3,
    )
    check(
        "mcp lustify_bench_plan",
        "INT8" in module.call("lustify_bench_plan", {})["warning"],
    )
    check("mcp backup_plan", len(module.call("backup_plan", {})["include"]) >= 10)
    check(
        "mcp diagnostics_read",
        module.call("diagnostics_read", {})["secrets_included"] is False,
    )
    check(
        "mcp version_read", module.call("version_read", {})["source_language"] == "en"
    )
    check(
        "mcp system_summary",
        module.call("system_summary", {})["tag_catalog_entries"] == 532,
    )
    check("mcp changelog_read", len(module.call("changelog_read", {})["entries"]) >= 2)
    check("mcp open_items_read", module.call("open_items_read", {})["count"] >= 5)
    check(
        "mcp acceptance_checklist",
        len(module.call("acceptance_checklist", {})["checks"]) >= 5,
    )
    check(
        "mcp mode_switch_plan",
        module.call("mode_switch_plan", {"mode": "lu"})["source_cmd"].endswith(
            "LU all VRAM.cmd"
        ),
    )
    check(
        "mcp router_check",
        module.call("router_check", {"mode": "omp"})["scheduled_tasks"][0]["name"]
        == "Qwen4 Daily Report",
    )
    check(
        "mcp mode_auto_recommend",
        module.call("mode_auto_recommend", {"task": "image in LU"})["recommended_mode"]
        == "lu",
    )
    check(
        "mcp scheduled_tasks_check",
        module.call("scheduled_tasks_check", {})["tasks"][0]["schedule"]
        == "daily 08:00",
    )
    check(
        "mcp mode_health_gate",
        len(module.call("mode_health_gate", {"mode": "lu"})["checks"]) >= 7,
    )
    check(
        "mcp mode_rollback_plan",
        module.call("mode_rollback_plan", {})["previous_mode"] == "omp",
    )
    check(
        "runtime plan mode checks",
        any(
            "AI Modes manual" in check
            for check in module.call("runtime_acceptance_plan", {})["checks"]
        ),
    )
    check(
        "system summary mode policy",
        module.call("system_summary", {})["mode_policy"] in {"manual", "automatic"},
    )
    check(
        "mode plan health rollback",
        module.call("mode_switch_plan", {"mode": "lu"})["rollback_plan"]["failed_mode"]
        == "lu",
    )
    check(
        "mode auto health",
        module.call("mode_auto_recommend", {"task": "image"})["health_gate"]["mode"]
        == "lu",
    )
    check(
        "mcp mode_preflight",
        module.call("mode_preflight", {"mode": "lu", "trigger": "automatic"})[
            "decision"
        ]
        in {"blocked", "confirmation_required"},
    )
    check(
        "mode auto preflight",
        module.call("mode_auto_recommend", {"task": "image"})["preflight"]["mode"]
        == "lu",
    )
    check(
        "tag package stages",
        module.call(
            "tags_package_plan", {"tags": ["gape vag", "wet", "hands spreading"]}
        )["chain"]
        == "pipe-mk",
    )
    check(
        "innie gape sequential no conflict",
        module.call("tags_package_plan", {"tags": ["innie", "gape vag"]})["conflicts"]
        == [],
    )
    check(
        "tag learning pairs",
        bool(
            module.call("tags_learning_plan", {"tags": ["gape vag"]})["candidates"][0][
                "pairs"
            ]
        ),
    )
    check(
        "tag learning feature prompt",
        "open vaginal opening"
        in module.call("tags_learning_plan", {"tags": ["gape vag"]})["candidates"][0][
            "test_prompts"
        ][1]["positive"],
    )
    check(
        "tag learning prompt differs",
        module.call("tags_learning_plan", {"tags": ["innie"]})["candidates"][0][
            "test_prompts"
        ][1]["positive"]
        != module.call("tags_learning_plan", {"tags": ["gape vag"]})["candidates"][0][
            "test_prompts"
        ][1]["positive"],
    )
    check(
        "interaction synergy",
        bool(
            module.call("tags_interactions", {"tags": ["innie", "gape vag"]})[
                "sequential_synergies"
            ]
        ),
    )
    check(
        "meaty labia open synergy",
        bool(
            module.call("tags_interactions", {"tags": ["meaty labia", "gape vag"]})[
                "sequential_synergies"
            ]
        ),
    )
    check(
        "big labia closed synergy",
        bool(
            module.call("tags_interactions", {"tags": ["big labia", "closed labia"]})[
                "sequential_synergies"
            ]
        ),
    )
    check(
        "large mons indirect modules",
        len(
            module.call("tags_package_plan", {"tags": ["large mons pubis"]})["right"][
                "included"
            ]
        )
        >= 5,
    )
    check(
        "ebony opening evidence",
        module.call("tags_package_plan", {"tags": ["open pussy"]})["right"]["included"][
            0
        ]["evidence"]
        >= 0.9,
    )
    selection = module.call("tags_package_plan", {"tags": [], "characters": ["Noor"]})[
        "left"
    ]
    check(
        "character selection and details coexist",
        selection["selected_characters"] == ["Noor"]
        and isinstance(selection["characters"], dict),
    )
    check(
        "country dropdown exact module",
        "krea-turkey"
        in module.call(
            "tags_package_plan",
            {"tags": [], "characters": ["Noor"], "country": "Turkey"},
        )["country"]["exact_modules"],
    )
    check(
        "country mix prompt fallback",
        "Kazakhstan"
        in module.call(
            "tags_package_plan",
            {"tags": [], "country": "Turkey", "country_mix": "Kazakhstan"},
        )["left"]["prompt_add"],
    )
    check(
        "teen adult prompt",
        "18-year-old adult"
        in module.call("tags_package_plan", {"tags": ["teen"]})["left"]["prompt_add"],
    )
    check(
        "milf granny prompts",
        "35-year-old"
        in module.call("tags_package_plan", {"tags": ["milf"]})["left"]["prompt_add"]
        and "50-year-old"
        in module.call("tags_package_plan", {"tags": ["granny"]})["left"]["prompt_add"],
    )
    check(
        "body sliders prompt",
        "large breasts"
        in module.call(
            "tags_package_plan",
            {"tags": [], "sliders": {"breast_size": 1, "butt_size": 1, "height": -1}},
        )["left"]["prompt_add"],
    )
    cards = module.load_core().character_cards("Turkey")["cards"]
    check(
        "turkey multiple characters",
        len([card for card in cards if card["country"] == "Turkey"]) >= 3,
    )
    check(
        "veya sunlit turkish",
        any(
            card["name"] == "Veya Yasmin" and "Sunlit" in card["description"]
            for card in cards
        ),
    )
    check(
        "character card description",
        all(card["description"] and card["label"] for card in cards),
    )
    check(
        "selected character module prompt",
        "veya yasmin"
        in module.call(
            "tags_package_plan",
            {"tags": [], "characters": ["Veya Yasmin"], "country": "Turkey"},
        )["left"]["prompt_add"],
    )
    check(
        "obsidian discovery characters sliders",
        "characters" in module.load_core().obsidian_tag_discovery(work)
        and "sliders" in module.load_core().obsidian_tag_discovery(work),
    )
    check(
        "character age range",
        all(
            18 <= card["age_min"] <= card["age_max"] <= 99
            and card["age_label"] in card["label"]
            for card in module.load_core().character_cards()["cards"]
        ),
    )
    check(
        "veya age from model card",
        next(card for card in cards if card["name"] == "Veya Yasmin")["age_label"]
        == "20–24",
    )
    check(
        "age parser explicit",
        module.load_core().estimate_age("35-year-old woman")["age_label"] == "35",
    )
    body = module.load_core().body_creator_plan(
        {"breast_size": 0, "butt_size": 30, "age": 50}, ["nipple", "navel"]
    )
    check(
        "body creator 15 steps",
        body["values"]["breast_size"]["step_0_14"] == 0
        and body["values"]["butt_size"]["step_0_14"] == 14,
    )
    check(
        "body creator flat module piercing",
        "completely flat chest" in body["prompt_add"]
        and "nipple piercings" in body["prompt_add"]
        and body["modules"],
    )
    legacy(
        "visual creator ui",
        "Visual character creator" in original
        and "bodyCreatorCamera" in original
        and "overflow-y:auto" in original,
    )
    if not (
        "Visual character creator" in suite
        and "bodyCreatorCamera" in suite
        and "overflow-y:auto" in suite
    ):
        active_missing.append("visual creator ui")
    scene = module.load_core().scene_plan("garage", "night vision", True, 2)
    check(
        "scene presets idle queue",
        len(scene["location_presets"]) == 24
        and len(scene["lighting_presets"]) == 20
        and len(scene["idle_example_queue"]) == 44,
    )
    check(
        "bdsm prompt tags",
        "BDSM roleplay" in scene["prompt_add"]
        and "consensual" not in scene["prompt_add"]
        and "staged played" not in scene["prompt_add"]
        and "smeared lipstick" in scene["tags"]
        and "forced orgasm roleplay" in scene["prompt_add"],
    )
    legacy(
        "scene ui",
        "Background / Location preset" in original
        and "Enable BDSM" in original
        and "Location and lighting preset examples" in original,
    )
    if not (
        "Background / Location preset" in suite
        and "Enable BDSM" in suite
        and "Location and lighting preset examples" in suite
    ):
        active_missing.append("scene ui")
    hair = module.load_core().body_creator_plan({}, [], "amateur_hair")
    check(
        "detailed body hair zones",
        "stubble" in hair["prompt_add"]
        and "peach fuzz" in hair["prompt_add"]
        and "leg" in hair["prompt_add"],
    )
    check(
        "face hair skin fields",
        all(
            key in hair["values"]
            for key in [
                "face_shape",
                "eye_color",
                "hair_color",
                "tattoos",
                "clit_size",
                "wetness",
                "skin_gloss",
                "pubic_around_anus_hair",
            ]
        ),
    )
    legacy(
        "body hair ui",
        "Hair around vagina" in original and "Lower butt peach fuzz" in original,
    )
    if not ("Hair around vagina" in suite and "Lower butt peach fuzz" in suite):
        active_missing.append("body hair ui")
    plan3d = module.load_core().body_3d_plan()
    check(
        "3d model plan",
        "MPFB" in plan3d["real_model"]["source"]
        and "morph" in plan3d["real_model"]["export"],
    )
    legacy("3d viewer ui", "bc-3d" in original and "bodyCreatorDraw3D" in original)
    if not ("bc-3d" in suite and "bodyCreatorDraw3D" in suite):
        active_missing.append("3d viewer ui")
    dictionary = module.load_core().character_dictionary_plan(
        {"breast_size": 26, "wetness": 20}, country="Arab", use_reference_examples=True
    )
    check(
        "slider inventory", len(dictionary["slider_inventory"]["installed_core"]) >= 14
    )
    check(
        "attribute dictionary",
        dictionary["count"] >= 70
        and dictionary["attributes"]["breast_size"]["selected_step"]["step"] == 13,
    )
    check(
        "reference example",
        any("Mia Khalifa" in x for x in dictionary["reference_examples"]),
    )
    labels = {x["label"] for x in module.load_core().tag_catalog()}
    check(
        "archetype tags",
        {
            "tomboy",
            "nerd",
            "prostitute look",
            "high class escort",
            "stripper",
            "goth",
            "emo",
            "hijabi",
            "nun",
            "teacher",
            "dental braces",
            "flat chested",
            "saggy breasts",
            "ugly",
            "beautiful",
            "messy",
            "clean",
            "spotless",
            "acne",
            "makeup",
        }
        <= labels,
    )
    teen_plan = module.load_core().tag_package_plan(["teen"])
    check(
        "teen dental braces",
        "dental braces on teeth" in teen_plan["left"]["prompt_add"]
        and "dental braces" in teen_plan["indirect_support"]["teen"],
    )
    college_plan = module.load_core().tag_package_plan(["college teen"])
    check(
        "college teen colored hair nose piercing",
        "colored two-tone hair" in college_plan["left"]["prompt_add"]
        and "nose piercing" in college_plan["left"]["prompt_add"],
    )
    check(
        "porn category tags",
        {
            "bbw",
            "ssbbw",
            "spinner",
            "pigtails",
            "giantess",
            "pawg",
            "bimbo",
            "femdom",
            "latex",
            "pantyhose",
        }
        <= {x["label"] for x in module.load_core().tag_catalog()},
    )
    check(
        "solo tags",
        {
            "solo masturbation",
            "doggy style solo",
            "clit rubbing",
            "fisting pussy",
            "hairbrush handle",
            "electric toothbrush",
            "deodorant bottle",
            "cucumber",
            "banana",
            "wand vibrator",
            "butt plug",
            "voyeur masturbating",
        }
        <= {x["label"] for x in module.load_core().tag_catalog()},
    )
    story = module.load_core().prompt_story_plan(
        ["teen", "bend over solo", "gape vag", "hands spreading", "bedroom", "flash"]
    )
    check(
        "prompt story ordered",
        "bending over on her bed" in story["prompt"]
        and "clearly visible open vaginal opening" in story["prompt"]
        and story["word_count"] <= 170,
    )
    stages = module.load_core().stage_prompt_plan(
        ["teen", "bend over solo", "gape vag"]
    )
    check(
        "stage prompts delta",
        stages["stages"][0]["repeat_full_prompt"]
        and not stages["stages"][1]["repeat_full_prompt"]
        and "negative_prompt" in stages["columns"],
    )
    check(
        "image feedback learning",
        hasattr(module.load_core(), "image_feedback_record")
        and hasattr(module.load_core(), "prompt_learning_plan"),
    )
    check(
        "seed 42 model settings",
        module.load_core().model_settings_plan()["default_seed"] == 42
        and "steps" in module.load_core().model_settings_plan()["explanations"],
    )
    check(
        "final upscale plan",
        module.load_core().final_upscale_plan()["dlss_super_resolution"][
            "usable_for_static_png"
        ]
        is False,
    )
    check("mcp tags_catalog", len(module.call("tags_catalog", {})) == 532)
    check("mcp characters_list", isinstance(module.call("characters_list", {}), dict))
    core_spec = importlib.util.spec_from_file_location(
        "suite_core_test", BASE / "suite-core.py"
    )
    core = importlib.util.module_from_spec(core_spec)
    core_spec.loader.exec_module(core)
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        core.SETTINGS_PATH = tmp_path / "suite-settings.json"
        core.AUDIT_PATH = tmp_path / "suite-audit.jsonl"
        core.GPU_LOCK_PATH = lock_path
        shutil.copyfile(BASE / "suite-settings.json", core.SETTINGS_PATH)
        try:
            core.update_settings({"theme": "dark"}, confirm=False)
        except PermissionError:
            check("settings update requires confirmation", True)
        else:
            raise AssertionError("settings update requires confirmation")
        updated = core.update_settings(
            {"theme": "dark", "ui_language": "de"}, confirm=True
        )
        check(
            "settings update validated",
            updated["theme"] == "dark" and updated["source_language"] == "en",
        )
        try:
            core.update_settings({"source_language": "de"}, confirm=True)
        except ValueError:
            check("source language immutable", True)
        else:
            raise AssertionError("source language immutable")
    api_spec = importlib.util.spec_from_file_location(
        "suite_api_test", BASE / "suite-api.py"
    )
    api = importlib.util.module_from_spec(api_spec)
    api_spec.loader.exec_module(api)
    check(
        "i18n labels all languages",
        len(
            json.loads((BASE / "suite-i18n.json").read_text(encoding="utf-8"))["labels"]
        )
        == 20,
    )
    check(
        "api static actions",
        "tags.build" in api.STATIC_ACTIONS and "settings.update" in api.STATIC_ACTIONS,
    )
    check(
        "mcp describe_action",
        module.call("describe_action", {"id": "programs.tree"})["safety"]
        == "static_read",
    )
    envelope = module.result_envelope("programs.tree", {"ok": True})
    check(
        "result envelope",
        envelope["ok"] is True
        and envelope["status"] == "ok"
        and envelope["meta"]["interface"] == "mcp",
    )
    if lock.get("active"):
        try:
            with patch(
                "urllib.request.urlopen",
                side_effect=AssertionError("Network call in lock test"),
            ):
                module.call("chat", {"prompt": "test"})
        except RuntimeError as exc:
            check("gpu lock blocks chat", "GPU lock active" in str(exc))
        else:
            raise AssertionError("gpu lock blocks chat")

    failed = [name for name, ok in checks if not ok]
    print(
        json.dumps(
            {
                "ok": not failed,
                "checks": len(checks),
                "failed": failed,
                "active_ui_missing": active_missing,
                "ownership": inventory,
                "legacy_ui_missing": legacy_missing,
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
