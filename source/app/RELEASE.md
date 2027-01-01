# Release checklist

This candidate is on hold. Work in a clean source tree without personal history, never in an installed copy. No deployment or release workflow is enabled.

1. Review the files and their provenance. Confirm rights to every source and asset. Resolve third-party licensing questions before shipping combined products. Keep the notice with the license. Update scripts/source-files.txt manually when adding or removing files. Run the source check before installing dependencies.
2. Review English identifiers, documentation, prompts and embedded UI text. Keep language inputs, translations, multilingual matching and test cases intact. Verify the complete Windows workflow, the CPU profile on both systems and rollback on a disposable copy with an existing configuration. Resolve all skipped tests and review each legacy UI assertion. Document which hardware profiles have measured results.
3. Keep this candidate local. CodeQL is disabled by policy. Use a local secrets scanner before review. Never push to run a check. Leave existing branch settings unchanged.
4. Before any later use of the draft workflows, verify tool licensing, cost, credentials, full action revisions and runner permissions separately. Local checks are independent of hosted services.
5. Inspect all alerts, including medium findings. Resolve the Pillow advisory. Regenerate requirements.lock from requirements-test.txt with uv pip compile --generate-hashes --universal --no-header --no-annotate and review all changes. Verify clean hash-checked installs with pip on Windows and Linux. Recheck licenses, GitHub Actions and dependencies of the separate updater build.
6. Review the updater channel, signing policy, base hashes and key provisioning before any release. Never reuse private base hashes or upload local adapters. Build and test separate clean artifacts, review embedded notices, sign, verify digests, attest provenance and test recovery before distribution.
7. Preview site/index.html locally. Check screenshots for private information. Treat Pages visibility as a separate publication decision even for a private repository. Only the contents of site/ belong in the static website.
