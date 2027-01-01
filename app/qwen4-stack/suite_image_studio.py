"""Image studio UI. Keep one tag selection and one run per browser session."""

import contextlib
import copy

import gradio as gr
import suite_image_brain as brain
import suite_image_finish as finish
import suite_image_player as player
import suite_modes as modes
from suite_image_catalog import REFINE, TURBO
from suite_image_catalog import Catalog as Catalog

CSS = """
.gradio-container .options > ul.option-list[role="listbox"], .gradio-container .options[role="listbox"] {
  max-height:min(34vh,290px) !important; overflow-y:auto !important; overflow-x:hidden !important;
  overscroll-behavior:contain; scrollbar-width:thin;
}
.gradio-container [role="option"] {overflow-wrap:anywhere !important; white-space:normal !important;}
.gradio-container .studio-controls .form {align-items:end !important;}

.gradio-container .tag-list.block, .gradio-container fieldset.tag-list.block {
  overflow-y:auto !important; height:390px !important; max-height:390px !important;
  padding-right:8px !important; scrollbar-width:thin !important; overscroll-behavior:contain;
  scrollbar-color:var(--suite-accent) var(--suite-surface-2);
}
.gradio-container .tag-list .wrap {display:grid !important;
  grid-template-columns:repeat(auto-fit,minmax(min(190px,100%),1fr)) !important;
  align-content:start !important; gap:5px !important; }
.gradio-container .tag-list .wrap label {padding:6px 8px !important; font-size:13px !important;
  min-height:34px !important; border-radius:7px !important; margin:0 !important;}
.gradio-container .studio-grid > * {min-width:0 !important;}
.gradio-container .tag-browser .form, .gradio-container .studio-fields .form {
  display:flex !important; flex-direction:column !important; gap:9px !important; align-items:stretch !important;}
.gradio-container .studio-fields .form > *, .gradio-container .tag-browser .form > * {width:100% !important;}
.gradio-container .studio-grid {display:grid !important; grid-template-columns:minmax(0,1.22fr) minmax(0,1fr);
 gap:clamp(14px,2.5vw,40px) !important; align-items:start !important;}
.gradio-container .studio-controls .form {grid-template-columns:repeat(auto-fit,minmax(min(180px,100%),1fr)) !important;}
.gradio-container .studio-controls .block {min-width:0 !important;}
.gradio-container .studio-grid textarea {font-size:15px; line-height:1.45;}
.gradio-container .studio-grid .tag-list {min-width:0 !important;}
.gradio-container .preview-result {height:auto !important;}
.gradio-container .preview-result img {object-fit:contain !important;}
.gradio-container .studio-grid .tag-list .wrap {max-height:none !important; overflow:visible !important;}
.gradio-container .finish-report .prose {max-width:none !important;}
@media(max-width:820px){.gradio-container .studio-grid{grid-template-columns:minmax(0,1fr) !important;}
.gradio-container .tag-list.block, .gradio-container fieldset.tag-list.block {height:295px !important;}}
"""


class Studio:
    def __init__(self, ui):
        self.ui = ui
        self.cat = ui.STUDIO_CATALOG
        self.browsers = []

    def browser(self):
        ui = self.ui
        allowed = brain.enabled_tags(ui, ui.load_explicit_default(), False, False)
        with gr.Column(elem_classes=["tag-browser"]):
            with gr.Row():
                search = gr.Textbox(
                    label="Search tags",
                    placeholder="Name, category or description",
                    scale=3,
                    min_width=155,
                )
                category = gr.Dropdown(
                    ["All"] + ui.TAG_CATEGORIES,
                    value="All",
                    label="Category",
                    min_width=120,
                )
            quick_tags = gr.CheckboxGroup(
                allowed,
                value=[],
                label=f"{len(allowed)} tags",
                interactive=True,
                elem_classes=["tag-list"],
            )
            with gr.Row():
                insert = gr.Button(
                    "Insert selected tags into prompt", scale=3, min_width=165
                )
                clear = gr.Button("Clear tags", min_width=90)
        self.browsers.append((search, category, quick_tags, insert, clear))

    def prompt_panel(self, explicit_mode):
        ui, cat = self.ui, self.cat
        self.show = explicit_mode
        show = ui.load_explicit_default()
        with gr.Row(elem_classes=["studio-controls"]):
            self.style = gr.Radio(brain.STYLES, value="Realistic", label="Art style")
            self.variant = gr.Radio(
                brain.VARIANTS, value="Cartoon", visible=False, label="Animated style"
            )
            self.adult = gr.Checkbox(label="Adult", value=False, interactive=show)
            self.bdsm = gr.Checkbox(label="BDSM", value=False, visible=False)
            self.level = gr.Slider(
                1, 3, step=1, value=1, label="BDSM intensity", visible=False
            )
        self.look = gr.Markdown("**Realistic**")
        with gr.Row(elem_classes=["studio-grid"]):
            with gr.Column(elem_classes=["studio-fields"]):
                self.prompt = gr.Textbox(
                    label="Prompt",
                    lines=3,
                    placeholder="Describe the subject, action and setting.",
                )
                models = brain.prompt_models()
                with gr.Row():
                    self.ai = gr.Dropdown(
                        models,
                        value=models[0],
                        label="Jarvis model · text input",
                        min_width=190,
                        info="Auto uses the 2B chat profile. Select 4B for a manual comparison. The editor releases the model after each reply.",
                        interactive=True,
                        filterable=True,
                    )
                    refresh_models = gr.Button(
                        "Refresh models", size="sm", scale=0, min_width=110
                    )
                    improve = gr.Button(
                        "Improve with Jarvis", variant="primary", min_width=158
                    )

                def reload_models(current):
                    choices = brain.prompt_models()
                    return gr.update(
                        choices=choices,
                        value=current if current in choices else choices[0],
                    )

                refresh_models.click(
                    reload_models, self.ai, self.ai, show_progress="hidden"
                )
                self.ai_note = gr.Markdown(
                    "Prefill either prompt below. Jarvis keeps your text and adds suggestions. Tags are detected when you leave a field."
                )
                self.positive = gr.Textbox(
                    label="Positive prompt",
                    lines=4,
                    placeholder="Editable generation prompt. Leave empty to use the original.",
                )
                self.negative = gr.Textbox(
                    label="Negative prompt",
                    lines=2,
                    value=brain.negatives(ui.MODULES["suite-core"], "Realistic"),
                )
                self.picked = gr.Dropdown(
                    brain.enabled_tags(ui, show, False, False),
                    multiselect=True,
                    label="Selected tags",
                    value=[],
                    interactive=True,
                )
            self.browser()
        self.idea = gr.State({})
        self.chosen = gr.Radio(
            [],
            label="Suggested chains · only the selected chain runs",
            visible=False,
            interactive=True,
        )
        self.summary = gr.Textbox(
            label="Models and ordered LoRAs",
            lines=4,
            max_lines=9,
            visible=False,
            interactive=False,
        )
        gr.Markdown("### Model chain")
        names = cat.names(False)
        default_base = "krea2-turbo" if "krea2-turbo" in names else names[0]
        defaults = brain.defaults(cat, default_base)
        self.base = gr.Dropdown(
            names, value=default_base, label="Base model", interactive=True
        )
        self.available = gr.Dropdown(
            cat.allowed(default_base),
            label="Compatible LoRA · search by filename",
            value=None,
            interactive=True,
        )
        add = gr.Button("Append LoRA")
        self.loras = gr.Textbox(
            label="LoRA order · file:strength, separated by commas",
            lines=2,
            interactive=True,
        )
        self.more = gr.Dropdown(
            ["Off"] + self.refiners(False),
            value="Off",
            label="Second model · image-to-image at 0.35 denoise",
            interactive=True,
        )
        self.available2 = gr.Dropdown(
            [],
            value=None,
            label="Compatible second-stage LoRA",
            interactive=True,
            visible=False,
        )
        add2 = gr.Button("Append second-stage LoRA", visible=False)
        self.loras2 = gr.Textbox(
            label="Second-stage LoRA order", lines=2, visible=False, interactive=True
        )
        self.more_note = gr.Markdown("")
        self.extra = []
        for n in (3, 4):
            model = gr.Dropdown(
                ["Off"] + self.refiners(False),
                value="Off",
                label=f"Model {n} · optional refinement",
                interactive=True,
            )
            with gr.Row():
                choice = gr.Dropdown(
                    [],
                    value=None,
                    label=f"Compatible LoRA for model {n}",
                    interactive=True,
                    visible=False,
                )
                add_extra = gr.Button(f"Append LoRA to model {n}", visible=False)
            raw = gr.Textbox(
                label=f"Model {n} LoRA order", lines=2, visible=False, interactive=True
            )
            note = gr.Markdown("")
            model.input(self.second_changed, model, [choice, add_extra, raw, note])
            add_extra.click(self.append, [model, choice, raw], raw)
            self.extra.append([model, choice, add_extra, raw, note])
        self.models = [self.base, self.more] + [row[0] for row in self.extra]
        self.plan_view = gr.Textbox(
            label="Execution order · 5 LoRAs per pass · extra LoRAs repeat the same model",
            value=brain.describe_plan(cat, [dict(base=default_base, loras="")]),
            interactive=False,
            lines=2,
            max_lines=9,
        )

        def preview_plan(*values):
            return brain.describe_plan(
                cat,
                [
                    dict(base=b, loras=raw)
                    for b, raw in zip(values[::2], values[1::2], strict=False)
                    if b and b != "Off"
                ],
            )

        plan_inputs = [
            self.base,
            self.loras,
            self.more,
            self.loras2,
            *[w for row in self.extra for w in (row[0], row[3])],
        ]
        gr.on(
            triggers=[w.change for w in plan_inputs],
            fn=preview_plan,
            inputs=plan_inputs,
            outputs=self.plan_view,
            trigger_mode="always_last",
            show_progress="hidden",
        )

        def last_model(*models):
            return next(v for v in reversed(models) if v and v != "Off")

        with gr.Row(elem_classes=["studio-controls"]):
            self.width = gr.Slider(512, 1536, value=1024, step=64, label="Width")
            self.height = gr.Slider(512, 1536, value=1536, step=64, label="Height")
            self.steps = gr.Slider(
                1, 60, value=defaults["steps"], step=1, label="Steps"
            )
            self.cfg = gr.Slider(0, 10, value=defaults["cfg"], step=0.1, label="CFG")
            image_seed = gr.Number(
                value=ui.SEED_DEFAULT,
                precision=0,
                scale=0,
                min_width=150,
                label="Seed",
                info="Default 42",
            )
            self.seed = image_seed
        with gr.Row():
            self.sampler = gr.Dropdown(
                [
                    "euler",
                    "euler_ancestral",
                    "lcm",
                    "er_sde",
                    "dpmpp_2m",
                    "dpmpp_2m_sde",
                ],
                value=defaults["sampler"],
                label="Sampler",
                interactive=True,
            )
            self.scheduler = gr.Dropdown(
                ["beta", "simple", "karras", "normal"],
                value=defaults["scheduler"],
                label="Scheduler",
                interactive=True,
            )
        gr.Markdown("### Finishing passes")

        def supported(last):
            issues = finish.availability(ui, last)
            return [
                (finish.LABELS[k], k)
                for k in finish.FILTERS
                if k != finish.REGION and k not in issues
            ]

        choices = supported(default_base)
        self.filters = gr.CheckboxGroup(
            choices,
            value=[k for _, k in choices],
            label="Run in the order shown",
            interactive=True,
        )
        self.disabled = gr.State([])

        def update_filters(disabled, *models):
            last = last_model(*models)
            choices = supported(last)
            return gr.update(
                choices=choices, value=[k for _, k in choices if k not in disabled]
            )

        def remember(enabled, disabled, *models):
            keys = {k for _, k in supported(last_model(*models))}
            return sorted((set(disabled) | keys) - set(enabled or []))

        self.filters.input(
            remember, [self.filters, self.disabled, *self.models], self.disabled
        )
        for comp in self.models:
            comp.change(
                update_filters,
                [self.disabled, *self.models],
                self.filters,
                show_progress="hidden",
            )
        self.control = gr.Dropdown(
            ["Off"],
            value="Off",
            visible=False,
            interactive=True,
            label="SDXL tile ControlNet · optional, strength 0.5",
        )
        self.region = gr.Checkbox(
            label="Adult anatomy · detected external female mask only",
            value=False,
            visible=False,
        )
        self.avail = gr.Markdown(
            finish.describe(ui, default_base, self.filters.value),
            elem_classes=["finish-report"],
        )
        self.confirm = gr.Checkbox(label="Confirm generation (GPU)", value=False)
        with gr.Row():
            generate_btn = gr.Button("Generate image", variant="primary")
            cancel_btn = gr.Button("Cancel generation")
        self.pid = gr.State("")
        self.runid = gr.State("")
        self.progress = gr.Textbox(label="Worker status / ETA", interactive=False)
        self.report = gr.Textbox(
            label="Stage log", visible=False, interactive=False, lines=5
        )
        with gr.Column(visible=False) as self.results:
            self.player = player.component()
            self.final = gr.Image(
                label="Final image",
                type="filepath",
                interactive=False,
                elem_classes=["preview-result"],
            )
            self.gallery = gr.Gallery(
                label="Intermediate images",
                type="filepath",
                columns=4,
                interactive=False,
                object_fit="contain",
                height="auto",
            )
            self.rating = gr.Radio(
                ["good", "bad"], label="Rate this result", interactive=True
            )
            with gr.Row():
                self.good = gr.Textbox(label="What worked?", lines=2, interactive=True)
                self.bad = gr.Textbox(
                    label="What should change?", lines=2, interactive=True
                )
            save = gr.Button("Save feedback")
            self.receipt = gr.Markdown("")

        def save_rating(runid, rating, good, bad):
            try:
                return brain.record(ui, runid, rating, good, bad)
            except ValueError as e:
                raise gr.Error(str(e)) from e

        save.click(
            save_rating, [self.runid, self.rating, self.good, self.bad], self.receipt
        )
        self.opts = [
            self.style,
            self.variant,
            self.adult,
            self.bdsm,
            self.level,
            self.show,
        ]
        self.improve = improve
        self.add2 = add2
        add.click(self.append, [self.base, self.available, self.loras], self.loras)
        add2.click(self.append, [self.more, self.available2, self.loras2], self.loras2)
        self.base.input(
            self.base_changed,
            self.base,
            [
                self.available,
                self.loras,
                self.steps,
                self.cfg,
                self.sampler,
                self.scheduler,
            ],
        )
        self.more.input(
            self.second_changed,
            self.more,
            [self.available2, add2, self.loras2, self.more_note],
        )

        def describe(filters, region, *models):
            return finish.describe(
                ui,
                last_model(*models),
                list(filters or []) + ([finish.REGION] if region else []),
            )

        for comp in (self.filters, *self.models, self.region):
            comp.change(
                describe,
                [self.filters, self.region, *self.models],
                self.avail,
                show_progress="hidden",
            )

        def control_choices(filters, *models):
            options = (
                finish.controls(ui, last_model(*models))
                if finish.TILE in filters
                else []
            )
            return gr.update(
                choices=["Off"] + options, value="Off", visible=bool(options)
            )

        for comp in (self.filters, *self.models):
            comp.change(
                control_choices,
                [self.filters, *self.models],
                self.control,
                show_progress="hidden",
            )

        def submit(*args):
            yield from self.generate(*args, live=True)

        generate_event = generate_btn.click(
            submit,
            [
                self.prompt,
                self.positive,
                self.negative,
                self.picked,
                *self.opts,
                self.base,
                self.loras,
                self.more,
                self.loras2,
                self.width,
                self.height,
                self.steps,
                self.cfg,
                self.sampler,
                self.scheduler,
                self.seed,
                self.filters,
                self.region,
                self.control,
                self.confirm,
                self.idea,
                *[widget for row in self.extra for widget in (row[0], row[3])],
            ],
            [
                self.progress,
                self.pid,
                self.runid,
                self.results,
                self.final,
                self.gallery,
                self.report,
                self.rating,
                self.good,
                self.bad,
                self.receipt,
                self.player,
            ],
            concurrency_id="studio_image_gpu",
            concurrency_limit=1,
            show_progress="minimal",
        )
        cancel_btn.click(
            lambda pid: ui.worker_cancel_current("image.generate", pid),
            self.pid,
            self.progress,
            cancels=[generate_event],
            queue=False,
        )
        return self.prompt

    def refiners(self, adult):
        return [
            b for b in self.cat.names(adult) if self.cat.models[b]["family"] in REFINE
        ]

    def tags_panel(self):
        gr.Markdown(
            "The selection is shared with Prompt. Search across categories without losing checked tags."
        )
        self.browser()
        self.repeat = gr.Dropdown(
            brain.enabled_tags(self.ui, self.ui.load_explicit_default(), False, False),
            value=[],
            label="Selected tags",
            multiselect=True,
            interactive=True,
        )
        characters = gr.CheckboxGroup(
            ["Noor", "Veya Turkish", "Iran", "Turkey", "Japan", "Asian", "Ebony"],
            label="Character selection",
        )
        details = gr.Code(label="Package details", language="json", visible=False)
        gr.Button("Build package").click(
            lambda tags: self.ui.show_result(
                self.ui.as_json(self.ui.plan("tags.build_package", {"tags": tags}))
            ),
            self.picked,
            details,
        )

        def build(tags, chars, text, seed):
            core = self.ui.MODULES["suite-core"]
            return self.ui.show_result(
                self.ui.as_json(
                    core.tag_package_plan(
                        tags=tags, characters=chars, prompt=text or ""
                    )
                )
            )

        gr.Button("Inspect chain and conflicts").click(
            build, [self.picked, characters, self.prompt, self.seed], details
        )

    def append(self, base, choice, raw):
        if not choice:
            return raw
        strength = self.cat.rows[choice]["strength"]
        try:
            items = self.cat.validate(base, (raw or "") + f",{choice}:{strength}")
        except ValueError as e:
            raise gr.Error(str(e)) from e
        return ", ".join(f"{n}:{v}" for n, v in items)

    def base_changed(self, base):
        cfg = brain.defaults(self.cat, base)
        return (
            gr.update(choices=self.cat.allowed(base), value=None),
            TURBO + ":1.0" if base == "qwen-2.1-omni" else "",
            *cfg.values(),
        )

    def second_changed(self, base, raw=""):
        on = base != "Off"
        cfg = brain.defaults(self.cat, base) if on else {}
        return (
            gr.update(choices=self.cat.allowed(base), value=None, visible=on),
            gr.update(visible=on),
            gr.update(
                value=raw or (TURBO + ":1.0" if base == "qwen-2.1-omni" else ""),
                visible=on,
            ),
            " · ".join(f"{k} {v}" for k, v in cfg.items()),
        )

    def select(self, key, idea):
        stages = idea["chains"][key]
        first = stages[0]
        second = stages[1] if len(stages) > 1 else {"base": "Off", "loras": ""}
        extra = []
        for i in (2, 3):
            stage = stages[i] if len(stages) > i else {"base": "Off", "loras": ""}
            extra.extend(
                [stage["base"], *self.second_changed(stage["base"], stage["loras"])]
            )
        return (
            first["base"],
            gr.update(choices=self.cat.allowed(first["base"]), value=None),
            first["loras"],
            first["steps"],
            first["cfg"],
            first["sampler"],
            first["scheduler"],
            second["base"],
            *self.second_changed(second["base"], second["loras"]),
            *extra,
        )

    def bind(self, setting):
        selection = [self.picked, self.repeat] + [v[2] for v in self.browsers]
        queries = [field for v in self.browsers for field in v[:2]]
        inputs = [self.show, self.adult, self.bdsm, *queries]

        def all_lists(tags, show, adult, bdsm, *filters):
            allowed = brain.enabled_tags(self.ui, show, adult, bdsm)
            keep = [t for t in tags or [] if t in allowed]
            ret = [gr.update(choices=allowed, value=keep) for _ in range(2)]
            for i in range(2):
                choices = brain.tags_for(self.ui, allowed, *filters[2 * i : 2 * i + 2])
                ret.append(
                    gr.update(
                        choices=choices,
                        value=[v for v in keep if v in choices],
                        label=f"{len(choices)} matches · {len(keep)} selected",
                    )
                )
            return ret

        for i, (_search, _category, box, insert, clear) in enumerate(self.browsers):

            def check(selected, old, show, adult, bdsm, *filters, idx=i):
                allowed = brain.enabled_tags(self.ui, show, adult, bdsm)
                visible = set(
                    brain.tags_for(self.ui, allowed, *filters[2 * idx : 2 * idx + 2])
                )
                return all_lists(
                    brain.unique([v for v in old if v not in visible] + selected),
                    show,
                    adult,
                    bdsm,
                    *filters,
                )

            box.input(
                check,
                [box, self.picked, *inputs],
                selection,
                show_progress="hidden",
                trigger_mode="always_last",
                concurrency_id="studio_tags",
            )
            clear.click(
                lambda *args: all_lists([], *args),
                inputs,
                selection,
                show_progress="hidden",
            )
            insert.click(
                self.ui.append_tags_to_prompt, [self.prompt, self.picked], self.prompt
            )
        for field in [*queries, self.picked, self.repeat]:
            trigger = field.change if field in queries else field.input
            trigger(
                all_lists,
                [
                    field if field in [self.picked, self.repeat] else self.picked,
                    *inputs,
                ],
                selection,
                show_progress="hidden",
                trigger_mode="always_last",
                concurrency_id="studio_tags",
            )
        stage_widgets = [
            self.base,
            self.available,
            self.loras,
            self.steps,
            self.cfg,
            self.sampler,
            self.scheduler,
            self.more,
            self.available2,
            self.add2,
            self.loras2,
            self.more_note,
            *[w for row in self.extra for w in row],
        ]
        self.chosen.input(self.select, [self.chosen, self.idea], stage_widgets)

        def fill_tags(text, pos, tags, show, adult, bdsm, *filters):
            allowed = brain.enabled_tags(self.ui, show, adult, bdsm)
            detected = brain.grounded_tags(" ".join([text or "", pos or ""]), allowed)
            return all_lists(
                brain.unique(list(tags or []) + detected), show, adult, bdsm, *filters
            )

        for field in (self.prompt, self.positive):
            field.blur(
                fill_tags,
                [self.prompt, self.positive, self.picked, *inputs],
                selection,
                show_progress="hidden",
                trigger_mode="always_last",
                concurrency_id="studio_tags",
            )

        def improve(
            text,
            pos,
            neg,
            previous,
            picked,
            style,
            variant,
            adult,
            bdsm,
            level,
            show,
            model,
            *filters,
        ):
            try:
                idea = brain.draft(
                    self.ui,
                    self.cat,
                    text,
                    picked,
                    style,
                    variant,
                    adult,
                    bdsm,
                    level,
                    show,
                    model,
                    pos,
                    neg,
                    previous,
                )
            except ValueError as e:
                raise gr.Error(str(e)) from e
            keys = list(idea["chains"])
            overview = "\n\n".join(
                line + "\n" + brain.describe_plan(self.cat, stages)
                for line, stages in idea["chains"].items()
            )
            return (
                idea,
                idea["positive"],
                idea["negative"],
                idea["status"],
                gr.update(choices=keys, value=keys[0], visible=True),
                gr.update(value=overview, visible=True),
                *self.select(keys[0], idea),
                *all_lists(idea["tags"], show, adult, bdsm, *filters),
                False,
            )

        self.improve.click(
            improve,
            [
                self.prompt,
                self.positive,
                self.negative,
                self.idea,
                self.picked,
                *self.opts,
                self.ai,
                *queries,
            ],
            [
                self.idea,
                self.positive,
                self.negative,
                self.ai_note,
                self.chosen,
                self.summary,
                *stage_widgets,
                *selection,
                self.confirm,
            ],
            concurrency_id="studio_image_gpu",
            concurrency_limit=1,
        )

        def modes(
            style,
            variant,
            adult,
            bdsm,
            level,
            show,
            tags,
            base,
            second,
            idea,
            pos,
            neg,
            *filters,
        ):
            adult = bool(show and adult)
            bdsm = bool(adult and bdsm)
            original_base, original_second = base, second
            names = self.cat.names(adult)
            if base not in names:
                base = names[0]
            refiners = self.refiners(adult)
            if second not in refiners:
                second = "Off"
            return (
                gr.update(visible=style == "Animated"),
                gr.update(value=adult, interactive=show),
                gr.update(value=bdsm, visible=adult),
                gr.update(visible=bdsm),
                gr.update(visible=adult, value=False),
                "**" + brain.look(style, variant, adult) + "**",
                gr.update(choices=names, value=base),
                gr.update(choices=["Off"] + refiners, value=second),
                *(
                    self.base_changed(base)
                    if base != original_base or idea
                    else [gr.skip()] * 6
                ),
                *(
                    self.second_changed(second)
                    if second != original_second or idea
                    else [gr.skip()] * 4
                ),
                *[
                    w
                    for _ in self.extra
                    for w in (
                        gr.update(choices=["Off"] + refiners, value="Off"),
                        *self.second_changed("Off"),
                    )
                ],
                *all_lists(tags, show, adult, bdsm, *filters),
                {},
                gr.update(visible=False, value=None, choices=[]),
                gr.update(visible=False, value=""),
                idea.get("manual_positive", "") if pos == idea.get("positive") else pos,
                brain.negatives(self.ui.MODULES["suite-core"], style)
                if (
                    idea.get("manual_negative", neg)
                    if neg == idea.get("negative")
                    else neg
                )
                in [
                    brain.negatives(self.ui.MODULES["suite-core"], v)
                    for v in brain.STYLES
                ]
                else (
                    idea.get("manual_negative", neg)
                    if neg == idea.get("negative")
                    else neg
                ),
                "Review the new style and improve the prompt again.",
                False,
            )

        for control in [*self.opts, setting]:
            control.input(
                modes,
                [
                    *self.opts[:-1],
                    setting if control is setting else self.show,
                    self.picked,
                    self.base,
                    self.more,
                    self.idea,
                    self.positive,
                    self.negative,
                    *queries,
                ],
                [
                    self.variant,
                    self.adult,
                    self.bdsm,
                    self.level,
                    self.region,
                    self.look,
                    self.base,
                    self.more,
                    self.available,
                    self.loras,
                    self.steps,
                    self.cfg,
                    self.sampler,
                    self.scheduler,
                    self.available2,
                    self.add2,
                    self.loras2,
                    self.more_note,
                    *[w for row in self.extra for w in row],
                    *selection,
                    self.idea,
                    self.chosen,
                    self.summary,
                    self.positive,
                    self.negative,
                    self.ai_note,
                    self.confirm,
                ],
                show_progress="hidden",
            )

        def refresh():
            show = self.ui.load_explicit_default()
            return gr.update(interactive=show), *all_lists(
                [], show, False, False, "", "All", "", "All"
            )

        self.ui_demo.load(
            fn=refresh,
            inputs=None,
            outputs=[self.adult, *selection],
            show_progress="hidden",
        )

    def generate(
        self,
        text,
        positive,
        negative,
        tags,
        style,
        variant,
        adult,
        bdsm,
        level,
        show,
        base,
        raw,
        second,
        raw2,
        w,
        h,
        steps,
        cfg,
        sampler,
        scheduler,
        seed,
        filters,
        region,
        control,
        confirm,
        idea,
        third="Off",
        raw3="",
        fourth="Off",
        raw4="",
        live=False,
    ):
        def render(status, pid="", data=None):
            images = (
                [
                    (row["image"], finish.LABELS.get(row["name"], row["base"]))
                    for row in data["stages"]
                    if row.get("image")
                ]
                if data
                else []
            )
            log = (
                "\n".join(
                    f"{finish.LABELS.get(r['name'], r['base'])} · {r['status']} · "
                    + (
                        r.get("reason")
                        or " × ".join(map(str, r.get("output_size", [])))
                    )
                    for r in data["stages"]
                )
                if data
                else ""
            )
            return (
                status,
                pid,
                data["run_id"] if data else "",
                gr.update(visible=bool(data)),
                data["final"] if data else None,
                images[:-1],
                gr.update(value=log, visible=bool(log)),
                None,
                "",
                "",
                "",
                player.payload(data),
            )

        if not confirm:
            yield (
                "Confirm generation first. Nothing was submitted.",
                *([gr.skip()] * 11),
            )
            return
        if not (positive or text or "").strip():
            yield render("Enter a prompt first.")
            return
        adult = bool(adult and show)
        bdsm = bool(bdsm and adult)
        if (
            base not in self.cat.names(adult)
            or second != "Off"
            and second not in self.refiners(adult)
        ):
            yield render("Update the selected models for this mode.")
            return
        stages = [
            dict(
                base=base,
                loras=raw,
                steps=int(steps),
                cfg=float(cfg),
                sampler=sampler,
                scheduler=scheduler,
            )
        ]
        for number, (refiner, loras) in enumerate(
            ((second, raw2), (third, raw3), (fourth, raw4)), 2
        ):
            if not refiner or refiner == "Off":
                continue
            if refiner not in self.refiners(adult):
                yield render(
                    f"Model {number} is not a supported refiner for this mode."
                )
                return
            stages.append(
                dict(base=refiner, loras=loras, **brain.defaults(self.cat, refiner))
            )
        try:
            for s in stages:
                pairs = self.cat.validate(s["base"], s["loras"])
                s["loras"] = ", ".join(f"{k}:{v}" for k, v in pairs)
        except ValueError as e:
            yield render(str(e))
            return
        effective = (positive or text).strip()
        medium = brain.visual(style, variant, adult)
        hints = [v for v in tags if v.casefold() not in effective.casefold()]
        scene = self.ui.MODULES["suite-core"].scene_plan(
            bdsm=bdsm, bdsm_intensity=int(level)
        )
        effective = brain.extend_field(effective, medium, *hints, scene["prompt_add"])
        anchor = idea.get("anchor") if positive == idea.get("positive") else ""
        payload = dict(
            original=text,
            prompt=effective,
            negative=negative or "",
            seed=int(seed if seed is not None else self.ui.SEED_DEFAULT),
            width=int(w),
            height=int(h),
            style_key=brain.memory_key(style, variant, adult, bdsm, level),
            tags=tags,
            adult=adult,
            bdsm=bdsm,
            bdsm_intensity=int(level) if bdsm else 0,
            anchor=brain.merge(anchor or (positive or text)[:240], medium),
            prompt_source=idea.get("status", "Manual"),
        )
        if control and control != "Off" and finish.TILE in filters:
            if control not in finish.controls(self.ui, stages[-1]["base"]):
                yield render("Update the tile control for the final model.")
                return
            payload["tile_control"] = control
        issues = finish.availability(self.ui, stages[-1]["base"])
        passes = [
            k
            for k in finish.FILTERS
            if k != finish.REGION and (k in (filters or []) or k in issues)
        ]
        if adult and region:
            passes.append(finish.REGION)
        try:
            if live:
                context = modes.exclusive("Image Studio")
                worker = copy.copy(self.ui)
                worker._run_comfy = worker._run_comfy_stage
            else:
                context = contextlib.nullcontext()
                worker = self.ui
            with context:
                for line, pid, data in finish.process(
                    worker, payload, stages, passes, confirm
                ):
                    yield render(line, pid, data)
        except Exception as e:
            yield render(f"Generation stopped · {e}")
