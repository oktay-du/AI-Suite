"""Desktop controls shared by the full Suite and its portable CPU profile."""

import json
import os
from pathlib import Path

import suite_updates as updates

HERE = Path(__file__).resolve().parent
STYLE = (HERE / "suite_matrix.css").read_text(encoding="utf-8")
SCRIPT = (HERE / "suite_matrix.js").read_text(encoding="utf-8")
VERSION = updates.VERSION
MESSAGES = json.loads((HERE / "suite_locales.json").read_text(encoding="utf-8"))
LANGUAGES = ("en", "de", "tr", "ar", "fa")


def display_language(data):
    # Older versions saved a preference in language while ui_language stayed en.
    code = data.get("ui_language", "en")
    if code == "en" and data.get("language") in LANGUAGES:
        code = data["language"]
    return code if code in LANGUAGES else "en"


def language_change(code):
    if code not in LANGUAGES:
        raise ValueError("Unsupported interface language")
    return {"ui_language": code, "language": "en"}


def patch_settings(path, changes):
    """Change only edited top-level JSON values. Caller holds the WebUI lock."""
    from codecs import BOM_UTF8
    from tempfile import NamedTemporaryFile

    try:
        original = path.read_bytes()
    except FileNotFoundError:
        original = None
    source = (original if original is not None else b"{}").decode("utf-8-sig")

    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("Duplicate settings key")
        return result

    def invalid(value):
        raise ValueError("Invalid JSON number")

    # Validate the entire document before locating spans. Never serialize the
    # unrelated values (including precise decimal numbers and custom paths).
    decoder = json.JSONDecoder(object_pairs_hook=unique, parse_constant=invalid)
    data = decoder.decode(source)
    if not isinstance(data, dict):
        raise ValueError("Expected settings object")

    def skip(i):
        while source[i] in " \r\n\t":
            i += 1
        return i

    edits = []
    i = skip(0) + 1
    for n in range(len(data)):
        key, end = decoder.raw_decode(source, skip(i if not n else i + 1))
        start = skip(skip(end) + 1)
        value, end = decoder.raw_decode(source, start)
        i = skip(end)
        if key in changes and (
            type(value) is not type(changes[key]) or value != changes[key]
        ):
            edits.append(
                (
                    start,
                    end,
                    json.dumps(changes[key], ensure_ascii=False, allow_nan=False),
                )
            )
    missing = {k: v for k, v in changes.items() if k not in data}
    if missing:
        end = source.rindex("}")
        extra = json.dumps(missing, ensure_ascii=False, allow_nan=False)[1:-1]
        edits.append((end, end, (", " if data else "") + extra))
    if not edits:
        return
    for start, end, text in reversed(edits):
        source = source[:start] + text + source[end:]
    decoder.decode(source)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            if original and original.startswith(BOM_UTF8):
                handle.write(BOM_UTF8)
            handle.write(source.encode("utf-8"))
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            if (path.read_bytes() if path.exists() else None) != original:
                raise ValueError("Settings changed. Reload before saving.")
            temp.replace(path)
        finally:
            handle.close()
            temp.unlink(missing_ok=True)


def legacy_writer(ui):
    def save(changes):
        # The original language/catalog form sent a hidden constant as seed.
        if (
            changes.keys() == {"language", "explicit_content", "seed_default"}
            and changes["seed_default"] == ui["SEED_DEFAULT"]
        ):
            changes = dict(
                language_change(changes["language"]),
                explicit_content=changes["explicit_content"],
            )
        with ui["_settings_lock"]:
            patch_settings(ui["SETTINGS_FILE"], changes)

    return save


def system_status():
    import runpy

    return runpy.run_path(str(HERE / "qwen4-stack/suite_v3.py"))["report"]()


def attach(demo, *, portable=False, close=None, ui=None):
    import gradio as gr

    if getattr(demo, "_matrix", False):
        return demo
    demo._matrix = True
    language = None
    dropdowns = {}
    # Normalize only static component copy from older installations. Never
    # translate model values, filenames, action IDs, prompts or returned data.
    aliases = {entry["de"]: source for source, entry in MESSAGES.items()}

    def source_text(text):
        return aliases.get(text, text) if isinstance(text, str) else text

    for block in demo.blocks.values():
        if isinstance(block, gr.Dropdown) and block.label == "UI language":
            language = block
            block.label = "Interface language"
            block.elem_id = "mx-language"
            block.choices = [
                ("English", "en"),
                ("Deutsch", "de"),
                ("Türkçe", "tr"),
                ("العربية", "ar"),
                ("فارسی", "fa"),
            ]
        if isinstance(
            block,
            (gr.Dropdown, gr.Radio, gr.CheckboxGroup, gr.Textbox, gr.Slider, gr.Number),
        ):
            block.elem_classes = [*(block.elem_classes or []), "mx-field"]
            if (
                isinstance(block, (gr.Dropdown, gr.Radio))
                and block is not language
                and block.label in ("Qwen4 task", "Review", "Mode", "Model")
            ):
                block.choices = [
                    (source_text(label), key) for label, key in block.choices
                ]
                if isinstance(block, gr.Dropdown):
                    dropdowns[block] = tuple(block.choices)
        if isinstance(block, gr.Markdown) and isinstance(block.value, str):
            if block.value.startswith("Language is saved as a preference."):
                block.value = "### Language & image catalog\n\nLanguage and image catalog changes take effect immediately."
            if block.value:
                block.value = source_text(block.value)
                block.elem_classes = [*(block.elem_classes or []), "mx-copy"]
        elif isinstance(block, gr.Button):
            block.value = source_text(block.value)
        for field in ("label", "info", "placeholder"):
            if isinstance(getattr(block, field, None), str) and not isinstance(
                block, gr.Tab
            ):
                setattr(block, field, source_text(getattr(block, field)))

    current = updates.channel()
    source = current[0] if current else "Private · Offline package"
    with demo:
        if language is not None and ui is not None:

            def set_language(code):
                ui["update_settings"](language_change(code))

            language.input(set_language, language, None, api_visibility="private")
            # Display labels can change. The submitted values remain the
            # original routing keys, even for a previously selected profile.
            if dropdowns:

                def display_choices(code):
                    return tuple(
                        gr.update(
                            choices=[
                                (MESSAGES.get(text, {}).get(code, text), key)
                                for text, key in choices
                            ]
                        )
                        for choices in dropdowns.values()
                    )

                language.change(
                    display_choices, language, list(dropdowns), api_visibility="private"
                )
                demo.load(
                    lambda: display_choices(display_language(ui["read_settings"]())),
                    None,
                    list(dropdowns),
                    api_visibility="private",
                )
            language.change(
                None,
                language,
                None,
                js="""(code) => {
                document.dispatchEvent(new CustomEvent('suite-language', {detail:code}));
            }""",
                api_visibility="private",
            )
        with gr.Column(elem_id="mx-updates"):
            gr.Markdown(f"### Update\n\nInstalled version **{VERSION}** · **{source}**")
            status = gr.Markdown(
                "Only check on request. Downloads require your approval.",
                elem_id="mx-result",
            )
            with gr.Accordion("System status", open=False):
                runtime = gr.JSON(
                    value=system_status(), label="SharedSetup v3", elem_id="mx-v3"
                )
                gr.Button("Refresh").click(
                    system_status, outputs=runtime, api_visibility="private"
                )
            state = gr.State(None)
            with gr.Row():
                search = gr.Button(
                    "Check for updates", variant="primary", elem_id="mx-check"
                )
                install = gr.Button(
                    "Install update", interactive=False, elem_id="mx-install"
                )
            with gr.Column(visible=False) as confirm:
                review = gr.Markdown()
                with gr.Row():
                    yes = gr.Button("Download and continue", variant="primary")
                    cancel = gr.Button("Cancel")

            def check():
                message, offer = updates.check(current, portable=portable)
                return (
                    message,
                    offer,
                    gr.update(interactive=bool(offer)),
                    gr.update(visible=False),
                )

            def prepare(offer):
                if not offer:
                    return gr.update(visible=False), ""
                return gr.update(visible=True), (
                    f"**Version {offer['version']} · {offer['size'] / 1048576:.1f} MiB** for Windows x64.\n\n"
                    "Save your inputs and finish running jobs. Close the interface before replacing files."
                    "close the interface. The updater asks again before replacing files."
                )

            def finish(offer):
                if not offer:
                    message = "Check for updates first."
                else:
                    try:
                        updates.handoff(current, offer, HERE)
                        message = "Updater started. Close the interface before installing. Installation is still pending."
                        if close:
                            close()
                    except (ValueError, OSError, ImportError, RuntimeError):
                        message = (
                            "The offer changed or verification failed. Check again."
                        )
                return (
                    message,
                    None,
                    gr.update(interactive=False),
                    gr.update(visible=False),
                )

            outputs = [status, state, install, confirm]
            # Session state holds the offer. No client-supplied URL, path or command.
            search.click(check, None, outputs, api_visibility="private")
            install.click(prepare, state, [confirm, review], api_visibility="private")
            cancel.click(
                lambda: gr.update(visible=False),
                None,
                confirm,
                api_visibility="private",
            )
            yes.click(finish, state, outputs, api_visibility="private")
        if close:
            gr.Button("Close session", elem_id="mx-close-session").click(
                close, None, None, api_visibility="private"
            )
        opts = json.dumps(
            {
                "language": language.value if language else "en",
                "messages": MESSAGES,
                "version": VERSION,
                "portable": portable,
                "desktop": bool(close),
            }
        )
        demo.load(
            None,
            js="() => { const options = "
            + opts
            + ";\nconst sheet="
            + json.dumps(STYLE)
            + ";\n"
            + SCRIPT
            + "\n}",
        )
    return demo


def desktop_ui(ui, close=None):
    """Keep older installations usable when optional catalogs are absent."""
    import types
    from contextlib import ExitStack

    import gradio as gr

    build = ui["build_ui"]
    if "suite_matrix" in ui:
        ui["MATRIX_CLOSE"] = close
        return attach(build(), close=close, ui=ui)
    if all(
        k in ui
        for k in ("_settings_lock", "SETTINGS_FILE", "SEED_DEFAULT", "update_settings")
    ):
        ui["update_settings"] = legacy_writer(ui)
        original_reader = ui["read_settings"]

        def preferences():
            data = original_reader()
            return dict(data, language=display_language(data))

        ui["read_settings"] = preferences
    with ExitStack() as restore:
        # These adapters are used only during construction of the legacy form.
        # Do not touch the user's WebUI file or register invented model entries.
        studio = ui.get("image_studio")
        catalog = ui.get("STUDIO_CATALOG")
        if studio and catalog and not catalog.names(False):

            class EmptyStudio(studio.Studio):
                def prompt_panel(self, explicit_mode):
                    gr.Markdown(
                        "No compatible image model was found. Check the model folders and reopen the Suite."
                    )
                    return gr.Textbox(label="Draft", lines=5)

                def tags_panel(self):
                    gr.Markdown("An image model is needed to select tags.")

                def bind(self, setting):
                    pass

            ui["image_studio"] = types.SimpleNamespace(
                **{**vars(studio), "Studio": EmptyStudio}
            )
            restore.callback(ui.__setitem__, "image_studio", studio)
        import suite_bench as bench

        if hasattr(bench, "catalog") and hasattr(bench, "choices"):
            try:
                choices = bench.choices(bench.catalog())
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                choices = []
            if not choices:

                def dropdown(*args, **kwargs):
                    if kwargs.get("label") == "Benchmark case":
                        kwargs.update(value=None, interactive=False)
                    return gr.Dropdown(*args, **kwargs)

                def button(*args, **kwargs):
                    if args and args[0] in (
                        "Run selected benchmark",
                        "Cancel benchmark",
                    ):
                        kwargs["interactive"] = False
                    return gr.Button(*args, **kwargs)

                restore.callback(ui.__setitem__, "gr", ui["gr"])
                ui["gr"] = types.SimpleNamespace(
                    **{**vars(gr), "Dropdown": dropdown, "Button": button}
                )

                def unavailable_preview(case, mode):
                    return "Benchmark unavailable. Check bench-only.json."

                for key, value in (
                    ("catalog", lambda: None),
                    ("choices", lambda data: []),
                    ("preview", unavailable_preview),
                ):
                    restore.callback(setattr, bench, key, getattr(bench, key))
                    setattr(bench, key, value)
        return attach(build(), close=close, ui=ui)


def desktop():
    """User-initiated local UI, without auto-starting a router, API or model."""
    import runpy
    import threading
    import time

    os.environ.setdefault("GRADIO_ANALYTICS_ENABLED", "False")
    import gradio as gr

    ui = runpy.run_path(str(HERE / "AI-Suite-WebUI.py"))["build_ui"].__globals__
    stop = threading.Event()
    demo = desktop_ui(ui, stop.set)
    css = ui["CSS"]
    if "/* Suite Matrix */" not in css:
        css += STYLE
    demo.queue(default_concurrency_limit=2, max_size=50).launch(
        server_name="127.0.0.1",
        server_port=7860,
        inbrowser=True,
        share=False,
        prevent_thread_lock=True,
        max_threads=8,
        css=css,
        theme=gr.themes.Base(),
        allowed_paths=[
            str(ui["SUITE_DATA"] / folder)
            for folder in ("image-out", "video-out", "fix-out", "audio-out")
        ]
        + [str(ui["STACK"] / "image-runs")],
    )
    try:
        stop.wait()
        time.sleep(1.0)
    finally:
        demo.close()
    return 0
