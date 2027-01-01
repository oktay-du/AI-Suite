# AI Suite

[![Latest release](https://img.shields.io/github/v/release/oktay-du/AI-Suite)](https://github.com/oktay-du/AI-Suite/releases/latest) [![Downloads](https://img.shields.io/github/downloads/oktay-du/AI-Suite/total)](https://github.com/oktay-du/AI-Suite/releases) [![Windows installer](https://github.com/oktay-du/AI-Suite/actions/workflows/sharedsetup.yml/badge.svg?branch=main)](https://github.com/oktay-du/AI-Suite/actions/workflows/sharedsetup.yml) [![Security policy](https://img.shields.io/badge/security-policy-475569)](https://github.com/oktay-du/AI-Suite/security/policy)

**Choose a model for each task in Jarvis**

Search your archive, transcribe a recording and generate images from one desktop. Pick local models or configure an external service.

[Windows x64 · EXE](https://github.com/oktay-du/AI-Suite/releases/download/v1.5.5-build.4/AI-Suite-1.5.5-x64.exe) · [Debian · DEB](https://github.com/oktay-du/AI-Suite/releases/download/v1.5.5-build.4/ai-suite_1.5.5-4_all.deb)

[Website](https://oktay-du.github.io/AI-Suite/) · [Release v1.5.5-build.4](https://github.com/oktay-du/AI-Suite/releases/tag/v1.5.5-build.4) · [SHA-256](https://github.com/oktay-du/AI-Suite/releases/download/v1.5.5-build.4/SHA256SUMS.txt) · [Deutsch](https://oktay-du.github.io/AI-Suite/)

[![AI Suite · Windows](docs/images/suite-view-1.png)](https://oktay-du.github.io/AI-Suite/#tour)

## Features · What you can do with Jarvis

<details>
<summary>Ask Jarvis for a second opinion</summary>

Ask a quick question in Jarvis, or choose a review mode to compare responses before using a draft. Assign a local text model to the task and check the selected service before sharing a document.

</details>

<details>
<summary>Find a decision in your notes</summary>

Search an indexed Markdown archive, including a configured Obsidian vault. Open a matching note to check a quote or recover the context of an earlier decision. Search needs an index for the folders you choose.

</details>

<details>
<summary>Transcribe a recording or read a screenshot</summary>

Use Whisper or Parakeet with the corresponding speech model to turn a recording into text. With a compatible vision model, ask for a description of a screenshot or a transcription of its visible text.

</details>

<details>
<summary>Create images and reuse a preset</summary>

Browse installed image models, save a preset and send a reviewed workflow to ComfyUI. To train an image LoRA, check your dataset and configure a separate training environment such as Unsloth. Starting a training job requires confirmation.

</details>

<details>
<summary>Inspect services and automate recurring checks</summary>

Review llama.cpp profiles, check the GPU lock and see the daily count of successful or failed actions. A CLI or MCP client can request the same checks. Starting or stopping a supported companion app also requires local control permission and confirmation.

</details>

<details>
<summary>Use the command line, connect an AI assistant or manage a second PC</summary>

Run the first line in PowerShell from the Windows installation folder to list commands. The second line starts the local MCP server. In your AI client, enter the full executable path as the command and supply each argument separately.

```powershell
& ".\AI-Suite-CLI.exe" --cli actions.list
& ".\AI-Suite-CLI.exe" --mcp
```

Ask your assistant to show today’s action counts from the local audit log with `report.daily`. The assistant uses the app’s local permissions.

The suite aims to let one AI assistant manage several apps across your home network. With [SharedSetup](https://github.com/oktay-du/SharedSetup) Network enabled and the Windows PCs paired, use SharedApps to select the target PC explicitly and request a startup check for `suite`. Only supported management actions work remotely. App-specific MCP tools run locally and required approvals still apply.

</details>

## Windows

Run the EXE and review the destination and licenses in SharedSetup. The installer includes the desktop, CLI and MCP server. To update, back up your settings, close the app and run the new EXE. Clear **SharedSetup Network** if you do not want its optional per-user startup component.

Choose a text model in Jarvis before configuring tools for images or audio. Check which folders and services may receive your data.

### Previous installations

Windows installs the program in `%LOCALAPPDATA%\Programs\AI-Suite`. Select `C:\AI` as the profile source in the wizard. The installer imports compatible settings and matching measured profiles, leaves model files in place and writes exact paths to `%LOCALAPPDATA%\SharedSetup\v1\suite\Manuelle-Pfade.txt`. For CLI migration, put `--from-legacy C:\AI` immediately after the destination argument in both setup steps. The previous test registration switches to the dedicated app directory on install. MCP setup uses the default destination without importing external profiles.

To reuse a trusted existing llama.cpp installation, set `SUITE_LLAMA_SERVER` to `C:\AI\llama.cpp-cuda-vulkan\llama-server.exe` before starting the app. Models can stay under `C:\AI\models`. Keep legacy tasks and tools available until their references have been checked.


Run these separately in PowerShell from the installation folder. The second command starts the app’s stdio MCP server.

```powershell
& ".\AI-Suite-CLI.exe" --cli actions.list
& ".\AI-Suite-CLI.exe" --mcp
```

## Debian

Use the CLI to inspect system requirements and llama.cpp profiles. Supply your own models and runtime tools.

```sh
sudo apt install ./ai-suite_1.5.5-4_all.deb
ai-suite commands
ai-suite mcp
```

[Debian · CLI & MCP](packaging-deb/HOWTO.md)

<details>
<summary>Install or update from the CLI or an MCP client</summary>

From the download folder, review the plan for an empty destination.

```powershell
$setup = ".\AI-Suite-1.5.5-x64.exe"
$ziel = "$env:LOCALAPPDATA\Programs\AI-Suite"
$env:SHAREDSETUP_REPORT = "$env:TEMP\suite-plan.txt"
Start-Process $setup -Wait -ArgumentList "--plan install `"$ziel`" --no-network"
Get-Content $env:SHAREDSETUP_REPORT
```

Run the next command only after reviewing the plan and accepting the licenses shown in the wizard.

```powershell
Start-Process $setup -Wait -PassThru -ArgumentList "--apply install `"$ziel`" --confirm --accept --no-network"
```

To update, use the registered directory and replace `install` with `update` in both commands. For MCP, launch the downloaded installer with `--setup-mcp`. `setup_plan` identifies the operation. `setup_install` / `setup_update` apply it after local review and confirmation.

</details>

<details>
<summary>Source and packaging</summary>

Every Windows release must be an installable SharedSetup EXE. Validate the desktop, CLI, MCP and runtime files against the pinned [SharedSetup catalog](https://github.com/oktay-du/SharedSetup/tree/fa5fb37b516e22ccc8295265cbfc7be0e0c46109/catalog). The Debian builder reads the same repository using `SHAREDSETUP_COMMIT=fa5fb37b516e22ccc8295265cbfc7be0e0c46109`.

[Source build](source/BUILD.md)

</details>

[License](LICENSE) · [Issues](https://github.com/oktay-du/AI-Suite/issues) · [Security](https://github.com/oktay-du/AI-Suite/security/policy)
