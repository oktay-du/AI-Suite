"""Offline checks for the split. No weights loaded and no settings changed."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import suite_bench as bench
import suite_modes as modes
import suite_profiles as profiles
from suite_prompt_router import size


class Profiles(unittest.TestCase):
    def setUp(self):
        hw = modes.resources.identify(
            "CUDA0: NVIDIA RTX 4060 (8192 MiB)\nVulkan1: Intel UHD (4096 MiB)"
        )
        self.enterContext(patch.object(modes.resources, "devices", return_value=hw))
        if not bench.CONFIG.is_file() and self._testMethodName in (
            "test_inventory",
            "test_no_mutation",
            "test_reject",
        ):
            config = (
                Path(self.enterContext(tempfile.TemporaryDirectory()))
                / "bench-only.json"
            )
            rows = {
                mode: profiles.parse(profiles.template(mode)) for mode in ("omp", "lu")
            }
            for mode in rows:
                for i in range(3):
                    rows[mode]["synthetic-" + str(i)] = {
                        "device": "CUDA0",
                        "model": "fixture.gguf",
                    }
            model = config.parent / "fixture.gguf"
            model.write_bytes(b"fixture")
            for group in rows.values():
                for profile in group.values():
                    for key in (
                        "model",
                        "lora",
                        "mmproj",
                        "spec-draft-model",
                        "model-draft",
                    ):
                        if key in profile:
                            profile[key] = str(model)
            names = list(rows["omp"])
            variants = [
                "baseline",
                "mtp_balanced",
                "moe_cache_fit",
                "vulkan1",
                "cpu",
                "synthetic-a",
                "synthetic-b",
                "synthetic-c",
                "synthetic-d",
            ]
            ids = [
                m + "::" + v
                for v in variants
                for m in names
                if v != "baseline" or m not in names[-2:]
            ][:120]
            config.write_text(
                json.dumps(
                    dict(
                        manual_only=True,
                        profiles=rows,
                        variants={v: {} for v in variants},
                        presets=[dict(id=i, bench_status="pending") for i in ids],
                        extra_baselines=names[-2:],
                        combos=[names[i : i + 2] for i in range(4)],
                    )
                )
            )
            self.enterContext(patch.object(bench, "CONFIG", config))

    def test_capacity_choices(self):
        import suite_qwen_tasks as tasks

        draft = (
            Path(self.enterContext(tempfile.TemporaryDirectory())) / "test-draft.gguf"
        )
        draft.touch()
        self.enterContext(patch.object(tasks, "DRAFT", draft))
        for mode in ("omp", "lu"):
            template = profiles.template(mode)
            for key, ctx, cache, draft in (
                (tasks.SHARED, "61440", "1920", "draft-mtp"),
                (tasks.SOLO, "65536", "1792", "draft-mtp"),
                (tasks.SPEED, "49152", "3136", "draft-dflash2"),
            ):
                rows = profiles.parse(tasks.render(template, key))
                row = rows[modes.MAIN]
                self.assertEqual(
                    (row["ctx-size"], row["moe-cache-mib"], row["spec-type"]),
                    (ctx, cache, draft),
                )
                self.assertEqual(
                    rows[profiles.PIN]["device"], modes.resources.devices()["intel"]
                )
                self.assertEqual(rows[profiles.PIN]["sleep-idle-seconds"], "-1")
                self.assertNotIn("mmproj", row)
            self.assertEqual(tasks.render(template, tasks.SHARED), template)
        with self.assertRaises(ValueError):
            tasks.select(tasks.SPEED, [dict(content="text")], True)
        with self.assertRaises(ValueError):
            tasks.select(tasks.SPEED, [dict(content="x" * 120000)])
        self.assertEqual(
            tasks.select(tasks.AUTO, [dict(content="x" * 97000)]), tasks.SHARED
        )
        self.assertEqual(
            tasks.select(tasks.AUTO, [dict(content="x" * 142000)]), tasks.SOLO
        )

    def test_templates(self):
        for mode in ("omp", "lu"):
            rows = profiles.parse(profiles.template(mode))
            self.assertEqual(set(rows), profiles.STANDARD)
            self.assertEqual(len(rows), 14)
            hw = modes.resources.devices()
            self.assertEqual(
                rows["qwen35-4b-abl"]["device"], hw["intel" if mode == "omp" else "rtx"]
            )
            self.assertEqual(rows[modes.MAIN]["moe-cache-mib"], "1920")
            self.assertEqual(rows[modes.MAIN]["ctx-size"], "61440")
            self.assertNotIn("mmproj", rows[modes.MAIN])
            self.assertEqual(rows[bench.VISION]["ctx-size"], "49000")
            self.assertEqual(rows[bench.VISION]["moe-cache-mib"], "1280")
            for name, row in rows.items():
                self.assertEqual(row["load-on-startup"], "false")
                self.assertEqual(
                    row["sleep-idle-seconds"],
                    "-1"
                    if name == profiles.PIN or (mode == "omp" and name == modes.MAIN)
                    else "30",
                )

    def test_reordered_cuda_index(self):
        import suite_qwen_tasks as tasks

        with patch.object(
            modes.resources,
            "devices",
            return_value={"rtx": "CUDA2", "intel": "Vulkan3"},
        ):
            text = profiles.template("omp")
            rendered = tasks.render(text, tasks.SOLO)
            row = profiles.parse(rendered)[tasks.TEXT]
            self.assertEqual(row["device"], "CUDA2")
            self.assertEqual(row["spec-draft-device"], "CUDA2")
            with self.assertRaises(ValueError):
                tasks.render(text.replace("CUDA2", "CUDA0"), tasks.SOLO)

    def test_saved_profile_settings(self):
        import json

        import suite_qwen_tasks as tasks

        # The public distribution has no measured user profiles. Exercise the
        # renderer with a synthetic, non-runnable test override in that case.
        data = (
            json.loads(tasks.VERIFIED_PATH.read_text(encoding="utf8"))
            if tasks.VERIFIED_PATH.exists()
            else {
                "schema": 1,
                "entries": {
                    "Synthetic test": {
                        "model": tasks.TEXT,
                        "solo": True,
                        "profile": {
                            "device": "CUDA0",
                            "ctx-size": "65000",
                            "moe-cache-mib": "2048",
                        },
                    }
                },
            }
        )
        self.assertEqual(data["schema"], 1)
        self.assertTrue(data["entries"])
        with patch.object(
            modes.resources,
            "devices",
            return_value={"rtx": "CUDA2", "intel": "Vulkan3"},
        ):
            text = profiles.template("omp")
            for key, entry in data["entries"].items():
                row = entry["profile"]
                if not tasks.VERIFIED_PATH.exists():
                    for name in ("model", "lora", "mmproj"):
                        if name in profiles.parse(text)[tasks.TEXT]:
                            row[name] = profiles.parse(text)[tasks.TEXT][name]
                self.assertTrue(entry["solo"])
                self.assertEqual(row["device"], "CUDA0")
                profile = (
                    entry["model"],
                    int(row["ctx-size"]),
                    int(row["moe-cache-mib"]),
                )
                with (
                    patch.dict(tasks.VERIFIED, {key: entry}),
                    patch.dict(tasks.PROFILES, {key: profile}),
                ):
                    actual = profiles.parse(tasks.render(text, key))[entry["model"]]
                self.assertEqual(actual["device"], "CUDA2")
                self.assertNotIn("CUDA0", actual.values())
                self.assertEqual(actual["ctx-size"], row["ctx-size"])
                self.assertEqual(row["device"], "CUDA0")

    def test_measured_task_profiles(self):
        import suite_qwen_tasks as tasks

        if not tasks.VERIFIED:
            # Exercise the same contract with non-runnable temporary files.
            import re

            root = Path(self.enterContext(tempfile.TemporaryDirectory()))
            stub = root / "fixture.gguf"
            stub.touch()
            templates = {
                mode: re.sub(
                    r"(?m)^([ \t]*(?:model|lora|mmproj|spec-draft-model)\s*=\s*).*$",
                    lambda match: match[1] + str(stub),
                    profiles.template(mode),
                )
                for mode in ("omp", "lu")
            }
            self.enterContext(
                patch.object(profiles, "template", side_effect=templates.__getitem__)
            )
            row = profiles.parse(templates["omp"])[tasks.TEXT]
            name = "Synthetic review"
            source = root / "verified.json"
            source.write_text(
                json.dumps(
                    dict(
                        schema=1,
                        entries={name: dict(model=tasks.TEXT, profile=row, solo=True)},
                    )
                )
            )
            self.enterContext(patch.object(tasks, "VERIFIED_PATH", source))
            self.enterContext(
                patch.object(tasks, "VERIFIED", tasks.load_verified_profiles())
            )
            self.assertIn(name, tasks.VERIFIED)
            self.enterContext(
                patch.dict(
                    tasks.PROFILES,
                    {
                        name: (
                            tasks.TEXT,
                            int(row["ctx-size"]),
                            int(row["moe-cache-mib"]),
                        )
                    },
                )
            )
            self.enterContext(patch.object(tasks, "CHOICES", [*tasks.CHOICES, name]))
        for mode in ("omp", "lu"):
            template = profiles.template(mode)
            before = profiles.parse(template)
            for label, entry in tasks.VERIFIED.items():
                rows = profiles.parse(tasks.render(template, label))
                name = entry["model"]
                self.assertEqual(set(rows), set(before))
                for other in before:
                    if other != name:
                        self.assertEqual(rows[other], before[other])
                for key, value in entry["profile"].items():
                    if key not in (
                        "load-on-startup",
                        "sleep-idle-seconds",
                        "verbosity",
                        "log-colors",
                    ):
                        self.assertEqual(rows[name][key], value)
                self.assertEqual(
                    tasks.select(label, [dict(content="Test")], name == tasks.VISION),
                    label,
                )
        auto_copy = next(
            (
                k
                for k, v in tasks.VERIFIED.items()
                if k.startswith("Copy") and v.get("auto")
            ),
            None,
        )
        if auto_copy:
            self.assertEqual(
                tasks.select(
                    tasks.AUTO, [dict(content="Bitte kopiere diesen Text wortgetreu.")]
                ),
                auto_copy,
            )

    def test_dynamic_devices(self):
        source = profiles.template("omp")
        before = profiles.parse(source)
        hw = modes.resources.devices()
        names = [n for n, row in before.items() if row["device"] == hw["intel"]]
        self.assertEqual(len(names), 10)
        for name in names:
            changed = profiles.parse(profiles.render_device(source, name, hw["rtx"]))
            self.assertEqual(set(changed), set(before))
            for other in before:
                if other != name:
                    self.assertEqual(changed[other], before[other])
            for key in ("device", "mmproj-device", "spec-draft-device"):
                if key in before[name]:
                    self.assertEqual(changed[name][key], hw["rtx"])
            self.assertEqual(changed[name]["model"], before[name]["model"])

    def test_inventory(self):
        data = bench.catalog()
        self.assertEqual(len(data["presets"]), 120)
        self.assertEqual(len(bench.choices(data)), 126)
        self.assertEqual(len(set(bench.choices(data))), 126)
        self.assertEqual(len(data["combos"]), 4)
        self.assertTrue(
            all(
                p["bench_status"]
                in (
                    "pending",
                    "measured",
                    "measured_with_errors",
                    "unsupported",
                    "excluded",
                )
                for p in data["presets"]
            )
        )
        for preset in data["presets"]:
            if preset["bench_status"] in ("measured", "measured_with_errors"):
                self.assertEqual(preset["usb_A_device"], "CUDA0")
                self.assertTrue(preset["usb_A_case_id"])
        for mode in ("omp", "lu"):
            self.assertEqual(len(data["profiles"][mode]), 17)
            for name in data["profiles"][mode]:
                work = bench.resolve(data, name + "::baseline", mode)
                self.assertEqual(len(work), 1)
                self.assertEqual(work[0][0], name)
                args = bench.arguments(work[0][1])
                self.assertNotIn("--models-preset", args)
                self.assertNotIn("--load-on-startup", args)
                self.assertGreater(size({"status": {"args": args}}), 0)

    def test_reject(self):
        d = bench.catalog()
        for case in (
            "*",
            "all",
            "granite-1b::mtp_balanced",
            "ui-tars-7b::vulkan1",
            "granite-1b::moe_cache_fit",
        ):
            with self.assertRaises(ValueError):
                bench.resolve(d, case, "omp")
        for c in bench.choices(d)[-4:]:
            with self.assertRaises(ValueError):
                bench.resolve(d, c, "lu")
            self.assertEqual(
                [n for n, _ in bench.resolve(d, c, "omp")], d["combos"][int(c[6]) - 1]
            )

    def test_no_mutation(self):
        d = bench.catalog()
        before = bench.json.dumps(d)
        for mode in ("omp", "lu"):
            for case in bench.choices(d):
                try:
                    selected = bench.resolve(d, case, mode)
                except ValueError:
                    continue
                for n, row in selected:
                    self.assertIn(n, d["profiles"][mode])
                    self.assertNotIn("--models-preset", bench.arguments(row))
        self.assertEqual(bench.json.dumps(d), before)

    def test_failure_releases_lu(self):
        row = {"status": {"value": "unloaded", "args": ["--device", "CUDA0"]}}
        with (
            patch.object(modes, "serial", lambda **_: bench.contextlib.nullcontext()),
            patch.object(modes, "policy"),
            patch.object(modes, "registry", return_value={"granite-1b": row}),
            patch.object(modes, "prepare"),
            patch.object(modes, "unload") as release,
        ):

            def fail(packet):
                raise TimeoutError("worker")

            with self.assertRaises(TimeoutError):
                modes.chat({"model": "granite-1b"}, fail, force_lu=True)
            release.assert_called_once_with(["granite-1b"])

    def test_benchmark_busy(self):
        self.enterContext(
            patch.object(
                bench,
                "catalog",
                return_value={
                    "presets": [],
                    "extra_baselines": ["granite-1b"],
                    "combos": [],
                    "variants": {"baseline": {}},
                    "profiles": {"omp": {"granite-1b": {"device": "CUDA0"}}},
                },
            )
        )
        with (
            patch.object(modes, "serial", lambda **_: bench.contextlib.nullcontext()),
            patch.object(modes, "guard"),
            patch.object(
                modes, "registry", return_value={"x": {"status": {"value": "loaded"}}}
            ),
            patch.object(bench, "worker") as launch,
        ):
            with self.assertRaises(modes.Busy):
                bench.run("granite-1b::baseline")
            launch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
