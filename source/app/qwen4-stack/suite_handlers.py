"""One implementation per shared action. The adapter supplies the originating interface."""


def handlers(core, interface):
    import suite_loopback
    import suite_operations as operations
    from suite_apps import installed

    return {
        "chat.ask": lambda args: suite_loopback.chat(core, args, interface),
        "comfy.free": lambda args: suite_loopback.free(core, args, interface),
        **{
            key: (
                lambda args, action=key: operations.run(core, action, args, interface)
            )
            for key in operations.TOOLS
        },
        "health.static": lambda args: {
            **core.shared_status(),
            "gpu_lock": {"active": bool(core.gpu_lock().get("active", True))},
            "registry_exists": core.REGISTRY_PATH.exists(),
            "portable_apps": installed(),
        },
        "gpu.lock.read": lambda args: core.gpu_lock(),
        "programs.tree": lambda args: core.program_tree_text(),
        "llama.profiles.read": lambda args: core.llama_profiles_text(
            args.get("profile", "omp")
        ),
        "actions.list": lambda args: core.load_actions(),
        "actions.describe": lambda args: core.describe_action(args.get("id", "")),
        "settings.read": lambda args: core.load_settings(),
        "settings.update": lambda args: core.update_settings(
            args.get("changes") or {}, confirm=args.get("confirm", False)
        ),
        "capabilities.read": lambda args: core.load_capabilities(),
        "translations.read": lambda args: core.load_i18n(),
        "openapi.read": lambda args: core.load_openapi(),
        "image.models.list": lambda args: core.CORE_IMAGE_MODELS,
        "tags.catalog": lambda args: core.tag_catalog(),
        "tags.build": lambda args: core.build_tag_config(
            args.get("tags") or [], args.get("characters") or [], args.get("prompt", "")
        ),
        "self_config.plan": lambda args: core.self_config_plan(args.get("url", "")),
        "trainer.dataset.check": lambda args: core.trainer_dataset_check(
            args.get("folder", "")
        ),
        "programs.control.plan": lambda args: core.program_control_plan(
            args.get("program", ""), args.get("action", "status")
        ),
        "runtime.acceptance.plan": lambda args: core.runtime_acceptance_plan(),
        "audit.read": lambda args: core.audit_read(args.get("limit", 50)),
        "maintenance.plan": lambda args: core.maintenance_plan(),
        "lustify.bench.plan": lambda args: core.lustify_bench_plan(),
        "backup.plan": lambda args: core.backup_plan(),
        "diagnostics.read": lambda args: core.diagnostics_read(),
        "settings.export": lambda args: core.export_settings(
            args.get("filename", "suite-settings-export.json")
        ),
        "settings.import": lambda args: core.import_settings(
            args.get("filename", "suite-settings-export.json"),
            confirm=args.get("confirm", False),
        ),
        "version.read": lambda args: core.version_info(),
        "system.summary": lambda args: core.system_summary(),
        "changelog.read": lambda args: core.changelog_read(),
        "open.items.read": lambda args: core.open_items_read(),
        "acceptance.checklist": lambda args: core.acceptance_checklist(),
        "mode.switch.plan": lambda args: core.mode_switch_plan(
            args.get("mode", "omp"), trigger=args.get("trigger", "manual")
        ),
        "mode.switch": lambda args: core.mode_switch(
            args.get("mode", "omp"),
            trigger=args.get("trigger", "manual"),
            confirm=args.get("confirm", False),
        ),
        "router.check": lambda args: core.router_model_check(args.get("mode", "omp")),
        "processes.check": lambda args: core.open_process_check(),
        "mode.auto.recommend": lambda args: core.auto_mode_recommendation(
            args.get("task", ""), args.get("app", "")
        ),
        "scheduled.tasks.check": lambda args: core.scheduled_tasks_check(),
        "notification.plan": lambda args: core.notification_plan(
            args.get("event", "mode_switch_warning"), args.get("detail", "")
        ),
        "mode.state.read": lambda args: core.mode_state_read(),
        "mode.history.read": lambda args: core.mode_history_read(args.get("limit", 20)),
        "mode.health.gate": lambda args: core.mode_health_gate(args.get("mode", "omp")),
        "mode.rollback.plan": lambda args: core.mode_rollback_plan(
            args.get("previous_mode", "omp"), args.get("failed_mode", "lu")
        ),
        "mode.preflight": lambda args: core.mode_preflight(
            args.get("mode", "omp"), args.get("trigger", "manual")
        ),
        "tags.package.plan": lambda args: core.tag_package_plan(
            args.get("tags"),
            args.get("characters"),
            args.get("prompt", ""),
            args.get("selected_modules"),
            args.get("deselected_modules"),
            args.get("override_conflicts", False),
            args.get("country", ""),
            args.get("country_mix", ""),
            args.get("sliders"),
        ),
        "tags.obsidian.discover": lambda args: core.obsidian_tag_discovery(),
        "tags.learning.plan": lambda args: core.tag_learning_plan(args.get("tags")),
        "tags.memory.read": lambda args: core.tag_chain_memory_read(),
        "tags.interactions": lambda args: core.interaction_graph(
            args.get("tags"), args.get("modules")
        ),
        "tags.publisher.notes": lambda args: core.obsidian_interaction_discovery(),
        "characters.list": lambda args: core.character_cards(args.get("country", "")),
        "image.presets.import": lambda args: core.import_presets(
            args.get("filename", "chain-presets.json")
        ),
        "automation.page.read": lambda args: core.automation_page_data(),
        "automation.categories.list": lambda args: core.automation_categories(),
        "automation.console.read": lambda args: core.automation_console_read(
            args.get("limit", 200), args.get("category") or None
        ),
        "automation.changelog.read": lambda args: core.automation_changelog_read(
            args.get("limit", 100), args.get("category") or None
        ),
        "automation.notifications.read": lambda args: (
            core.automation_notifications_read(
                args.get("limit", 100), bool(args.get("mark_read"))
            )
        ),
        "automation.bots.read": lambda args: core.automation_bots_read(),
        "automation.queue.read": lambda args: core.automation_queue_read(),
        "automation.eta.read": lambda args: core.automation_eta(
            args.get("category") or None
        ),
        "automation.badge.read": lambda args: core.automation_notification_badge(),
        "automation.policy.read": lambda args: core.automation_manual_only_policy(),
        "automation.load.read": lambda args: core.automation_load_distribution(),
        "automation.enqueue": lambda args: core.automation_enqueue(
            args.get("category", ""),
            confirm=args.get("confirm", False),
            priority=args.get("priority"),
            note=args.get("note", ""),
            interface=interface,
        ),
        "automation.category.start": lambda args: core.automation_start_category(
            args.get("category", ""),
            confirm=args.get("confirm", False),
            interface=interface,
            note=args.get("note", ""),
        ),
        "automation.queue.dispatch": lambda args: core.automation_queue_dispatch(
            confirm=args.get("confirm", False), interface=interface
        ),
        "automation.category.stop": lambda args: core.automation_stop_category(
            args.get("category", ""),
            confirm=args.get("confirm", False),
            interface=interface,
        ),
        "automation.bot.update": lambda args: core.automation_bot_update(
            args.get("category", ""),
            status=args.get("status"),
            progress_percent=args.get("progress_percent"),
            eta_remaining_minutes=args.get("eta_remaining_minutes"),
            text=args.get("text", ""),
            image=args.get("image", ""),
            interface=interface,
        ),
        "automation.start": lambda args: core.automation_start(
            args.get("task_name", ""),
            confirm=args.get("confirm", False),
            interface=interface,
        ),
        "pipeline.plan.read": lambda args: core.pipeline_plan(),
        "pipeline.bench.plan": lambda args: core.pipeline_bench_plan(
            args.get("prompt_spec") or {},
            args.get("tags") or [],
            args.get("config") or {},
            bool(args.get("include_combinations")),
        ),
        "pipeline.combinations.list": lambda args: core.pipeline_combinations(
            args.get("config") or {}, bool(args.get("include_combinations"))
        ),
        "pipeline.prompt.build": lambda args: core.pipeline_prompt_build(
            args.get("prompt_spec") or {}, args.get("tags") or []
        ),
        "pipeline.stage.plan": lambda args: core.pipeline_stage_plan(
            args.get("enabled"), args.get("config") or {}
        ),
        "pipeline.experiment.plan": lambda args: core.pipeline_experiment_plan(
            args.get("preset_name", "current"),
            args.get("variable", ""),
            args.get("candidate", ""),
        ),
        "pipeline.feedback.analyze": lambda args: core.pipeline_feedback_analyze(
            args.get("limit", 500)
        ),
        "pipeline.score": lambda args: core.pipeline_score(
            args.get("scores") or {}, args.get("user_verdict", "")
        ),
        "pipeline.rank": lambda args: core.pipeline_rank(
            args.get("combinations") or []
        ),
        "pipeline.bench.read": lambda args: core.pipeline_bench_read(
            args.get("bench", "")
        ),
        "pipeline.install": lambda args: core.pipeline_install(
            confirm=args.get("confirm", False)
        ),
        "pipeline.run.create": lambda args: core.pipeline_run_create(
            args.get("run_id", ""),
            args.get("prompt", ""),
            args.get("tags") or [],
            args.get("config") or {},
            confirm=args.get("confirm", False),
        ),
        "pipeline.stage.record": lambda args: core.pipeline_stage_record(
            args.get("run", ""),
            args.get("stage_name", ""),
            args.get("image", ""),
            args.get("seconds"),
            args.get("notes", ""),
            confirm=args.get("confirm", False),
        ),
        "pipeline.feedback.bundle": lambda args: core.pipeline_feedback_bundle(
            args.get("run", ""),
            args.get("rating", ""),
            args.get("good_text", ""),
            args.get("bad_text", ""),
            confirm=args.get("confirm", False),
        ),
        "pipeline.preset.promote": lambda args: core.pipeline_preset_promote(
            args.get("name", ""),
            args.get("config") or {},
            args.get("evidence", ""),
            confirm=args.get("confirm", False),
        ),
        "pipeline.preset.rollback": lambda args: core.pipeline_preset_rollback(
            args.get("name", ""), confirm=args.get("confirm", False)
        ),
        "pipeline.bench.write": lambda args: core.pipeline_bench_write(
            args.get("prompt_spec") or {},
            args.get("tags") or [],
            args.get("config") or {},
            confirm=args.get("confirm", False),
        ),
        "pipeline.bench.mark": lambda args: core.pipeline_bench_mark(
            args.get("bench", ""),
            args.get("combination_id", ""),
            args.get("stage_seconds"),
            args.get("scores"),
            args.get("user_verdict", ""),
            args.get("learning_bundle", ""),
            bool(args.get("failed")),
            confirm=args.get("confirm", False),
        ),
        "pipeline.bench.bundle": lambda args: core.pipeline_bench_bundle(
            args.get("bench", ""), confirm=args.get("confirm", False)
        ),
        "image.feedback.record": lambda args: core.image_feedback_record(
            args.get("rating", ""),
            args.get("good_text", ""),
            args.get("bad_text", ""),
            args.get("image", ""),
            args.get("stage_images") or [],
            args.get("tags") or [],
            args.get("prompt_story") or {},
            args.get("stage_prompts") or {},
            args.get("config") or {},
            confirm=args.get("confirm", False),
        ),
        "image.feedback.read": lambda args: core.image_feedback_read(
            args.get("limit", 100)
        ),
        "prompt.learning.plan": lambda args: core.prompt_learning_plan(
            args.get("limit", 100)
        ),
        "prompt.story.plan": lambda args: core.prompt_story_plan(
            args.get("tags") or [],
            args.get("prompt", ""),
            args.get("country", ""),
            args.get("country_mix", ""),
            args.get("characters") or [],
        ),
        "prompt.stage.plan": lambda args: core.stage_prompt_plan(
            args.get("tags") or [],
            args.get("prompt", ""),
            args.get("country", ""),
            args.get("country_mix", ""),
            args.get("characters") or [],
        ),
        "image.presets.list": lambda args: core.chain_presets(),
        "image.presets.export": lambda args: core.export_presets(
            args.get("presets") or {}, args.get("filename", "chain-presets.json")
        ),
    }
