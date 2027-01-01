# AI Suite

**1.5.0 · Private release candidate** &nbsp; / &nbsp; Windows x64 first · Linux x86-64

**Local model chat, Markdown search and desktop tools in one workspace.**

[Desktop setup and updates](DESKTOP.md) · [Walkthroughs](#walkthroughs) · [CPU setup](#cpu-setup) · [Security](SECURITY.md) · [Release checklist](RELEASE.md) · [License](LICENSE)

> **For isolated testing only.** No public installer, signed update channel or release is available. The dependency audit, Windows acceptance and legacy interface review remain open. See [security guidance](SECURITY.md) before testing.

![AI Suite desktop overview with a sidebar and workspace grid](site/media/home.png)

## What runs where

| Profile | Scope | Verification in this preview |
| --- | --- | --- |
| Portable CPU | Granite and Qwen chat via llama.cpp, hybrid Markdown search, embedding and reranking | Local Linux x86-64 inference and Chromium |
| Full desktop | Jarvis, image and media tools, model routing, companion applications, settings and diagnostics | Linux interface checks. Windows x64 is the primary desktop target. Full GPU and companion acceptance pending |
| Automation | CLI, MCP and optional loopback HTTP API | 103 shared action IDs. Availability depends on installed runtimes and operator consent |

The interface uses English source strings with German, Turkish and Arabic translations. Arabic uses right-to-left layout. Utility scripts and companion apps may have their own language support.

## Desktop and automation

Extract a verified desktop package in a new folder. On Windows run `.\Setup-Windows.cmd --check` in PowerShell. On Linux run `./Setup-Linux.sh --check`. See [setup and migration](DESKTOP.md) before installing or importing old settings. Both systems use Python 3.14.11 x64 and the same dependency lock. A source checkout uses the separate workflow below.

| Interface | Daily audit counts |
| --- | --- |
| Windows CLI | `.\AI-Suite-CLI.exe --cli report.daily` |
| Linux CLI | `./AI-Suite --cli report.daily` |
| MCP over stdio | Start with `--mcp` and call `report.daily` with an empty argument object |
| Local HTTP | Start with `--http` and send an authenticated `POST /actions/report.daily` with `{}` |

Use `--contract` to inspect input schemas and availability. Training requires a separate environment. Review [local actions and training](LOCAL-ACTIONS.md) before granting any program control.

## Walkthroughs

| Chat and archive search | Settings and languages |
| --- | --- |
| [![Search results from sample notes](site/media/archive.png)](site/media/archive.gif) | [![Accessibility settings](site/media/accessibility.png)](site/media/languages.gif) |
| [Play the CPU demo (GIF)](site/media/archive.gif) | [Play the language tour (GIF)](site/media/languages.gif) |

[![Select a training backend in Programs](site/media/training.png)](site/media/training.gif)

[Watch the training form](site/media/training.gif) to see how to choose Unsloth or Locally Uncensored before confirming a job. The recordings use example data. Open [the local website](site/index.html) from an extracted copy to switch the preview language and play the three tours.

## CPU setup

For reviewers in an isolated test environment. Start in the source directory with Python 3.14.11 on Windows x64 or Linux x86-64. Use a fresh parent directory. The preparation step downloads llama.cpp and four GGUF files into a sibling AI-Suite-runtime directory. Allow several gigabytes of free space. No model weights are included. Existing runtime binaries are reused, so only use a trusted directory.

### Windows PowerShell

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --require-hashes -r requirements.lock
.\.venv\Scripts\python.exe prepare_cpu.py
.\.venv\Scripts\python.exe Start-Portable.py
```

If Python 3.14.11 is registered under a vendor, run `py -0p` and use its exact selector or interpreter path for the first command.

### Linux

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install --require-hashes -r requirements.lock
.venv/bin/python prepare_cpu.py
.venv/bin/python Start-Portable.py
```

Open `http://127.0.0.1:7862` and stop with Ctrl+C. The default archive uses example notes. Only supply `--vault` for content you intend to index. The optional companion and GPU environments require separate setup.

## Desktop and automation

See [desktop setup and shared commands](DESKTOP.md) for the Windows and Linux application packages.

Use the environment's Python for these commands. The example settings in qwen4-stack are intended for a fresh installation. Never overwrite existing settings. Real paths, keys, device choices and program locations belong in local configuration. The Windows model presets use example paths under the conventional AI folder. Adjust for your environment.

- `python Start-AI-Suite.py --check` verifies launcher files without starting services.
- `python Start-AI-Suite.py --desktop` opens the full interface on a configured installation.
- `python suite.py --help` lists CLI options. The MCP entry point is [suite-mcp.py](qwen4-stack/suite-mcp.py).
- The optional API uses a separate loopback port. Configure SUITE_API_TOKEN privately and pass `--api --api-port 7863` to the full launcher. [OpenAPI](qwen4-stack/suite-openapi.json) describes the contract.

See [local actions](LOCAL-ACTIONS.md) for companion controls, required confirmations and training prerequisites.

## Development checks

Run `python -B scripts/check_public.py` on a clean export before creating the environment. Use `python -B run_tests.py --browser --strict` for isolated tests with installed Chromium. Set CHROMIUM_PATH if needed. Strict mode reports missing local profiles and unresolved historical interface assertions. After CPU setup, `python -B Start-Portable.py --smoke --browser-test` tests actual inference with sample data.

For updater tests, build the Windows launcher with Go as shown in the [quality workflow](.github/workflows/quality.yml), then run `python -B -m unittest test_update test_updater test_windows_menu test_matrix` from update/. See [updater policy](update/UPDATER.md). The source export deliberately contains no approved private base hashes, keys or laptop adapter.

## License

Original contributions are offered under [PolyForm Noncommercial 1.0.0](LICENSE). See [required notices](NOTICE.md) and [third-party terms](THIRD_PARTY.md). Review all separate application and model licenses before use or redistribution.
