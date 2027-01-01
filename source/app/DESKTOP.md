# Private desktop builds

Windows x64 is the default. Linux x86-64 uses the same Python modules, action IDs and schemas. Both launchers open the Matrix interface in a local browser. Extract into a new, private directory. Never unpack over a configured installation. These unsigned builds require an existing Python environment or the setup below. They do not contain a Python runtime, third-party apps, models, tokens or personal settings.

## Windows x64

Run the following commands in PowerShell from an extracted, trusted desktop package. Verify the archive SHA-256 value against a separately supplied digest first. Use a normal user account. Python 3.14.11 x64 with venv and pip is required. Setup checks the Python launcher, then the offline uv interpreter inventory, then the default interpreter. Only the second command installs packages.

```powershell
.\Setup-Windows.cmd --check
.\Setup-Windows.cmd
.\AI-Suite-CLI.exe --check
.\AI-Suite.exe
```

If automatic discovery fails, use the full path from `py -0p` with `-I -B .\desktop_setup.py --check`, then repeat without `--check`.

AI-Suite.exe is the desktop shortcut target. Use AI-Suite-CLI.exe for terminal commands and for MCP clients. Both look for the adjacent .venv. SUITE_PYTHON takes precedence.

## Linux x86-64

```sh
./Setup-Linux.sh --check
./Setup-Linux.sh
./AI-Suite --check
./AI-Suite
```

The application binary also accepts automation arguments. Use the same absolute executable path with `--mcp` in any stdio client. The tar archive preserves its executable bit.

## Upgrade a local copy

Close the old Suite and its services. Extract a fresh desktop package in a separate folder on the same machine. Run these commands **instead of** the initial setup above. Use the full absolute path to your previous folder without parent traversal.

```powershell
.\Setup-Windows.cmd --check --from-install "D:\Previous Suite"
.\Setup-Windows.cmd --from-install "D:\Previous Suite"
```

```sh
./Setup-Linux.sh --check --from-install "$HOME/Previous Suite"
./Setup-Linux.sh --from-install "$HOME/Previous Suite"
```

The check reads the distribution manifest and computes a migration plan without writing user data. Setup installs hash-checked wheels in a fresh .venv using pip, then rechecks the input files. Local import covers suite-settings.json (schemas 0 and 1), device pins, runtime mode and three model INI profiles when available. Existing model paths remain exact. Bundled defaults follow the new root. Unsupported schema versions, conflicting fields and unsafe links stop setup. The manifest detects corruption and does not authenticate the publisher.

No executable, model, log, database, browser preference or extra app configuration is migrated. Browser preferences use the original browser and origin. Review paths to external resources before use. Leave the old folder intact. After any setup failure discard only the unused new copy and retry with a fresh extraction. For rollback close the new Suite and start the old copy. External data shared by both copies needs its own backup. The GitHub update channel stays disabled.

## Shared commands

| Purpose | Windows | Linux |
| --- | --- | --- |
| Check launcher files only | `.\AI-Suite-CLI.exe --check` | `./AI-Suite --check` |
| List capabilities | `.\AI-Suite-CLI.exe --contract` | `./AI-Suite --contract` |
| Run a CLI action | `.\AI-Suite-CLI.exe --cli report` | `./AI-Suite --cli report` |
| Serve MCP over stdio | `.\AI-Suite-CLI.exe --mcp` | `./AI-Suite --mcp` |
| Serve loopback HTTP only | `.\AI-Suite-CLI.exe --http` | `./AI-Suite --http` |

Set a strong SUITE_API_TOKEN privately in the server process before using the HTTP action routes. Use `Authorization: Bearer <token>`. The default address is 127.0.0.1 on port 7863. The Suite does not forward this token to other services. The separate SUITE_GATEWAY_TOKEN applies only to an authenticated local chat orchestrator. An API client with a token can authorize changes within the privileges of the Suite process. Never expose the server outside loopback.

See [local actions](LOCAL-ACTIONS.md), [security review](SECURITY.md) and [third-party notices](THIRD_PARTY.md). Review dependency advisories before installation. Keep local training and runtime directories outside the distribution. Configure settings using local copies of the examples. Skip the portable CPU model setup if you only need the desktop or automation.

## Rebuild

Use a clean reviewed source tree, Go and Python 3.14.11. Run `python -B scripts/check_public.py` and `python -B scripts/build_desktop.py ../builds --platform both`. Omitting the platform builds Windows only. Output contains the explicit source manifest plus launchers. Keep build output and test credentials outside the tree. No publishing step runs.

## Interpreter policy
Use regular CPython 3.14.11 x64 with the GIL. The Suite launchers set
`PYTHON_JIT=1` only for their own children. Set `SUITE_RUNTIME_TRACE=1`
for per-process status on stderr. Direct Python calls need PYTHON_JIT
set before startup. Use a clean process environment, -s and a trusted
absolute script path. The setup bootstrap starts isolated, then uses
-s -P with inherited Python variables removed. pip stays isolated.
Updates leave existing environments and optional tools intact.

For shared environments first use a trusted interpreter and an independent,
reviewed, complete list of name==version lines for the target platform.
Run `scripts/shared_runtime.py POLICY` with -B -s -P and PYTHON_JIT=1
from a clean environment, followed by uv pip check for that interpreter.
Only after both pass, select its absolute path with SUITE_PYTHON in
the launcher process. The explicit inventory format is provisional.
Unknown formats or mismatches require a separate environment. The
inventory never selects a program automatically. No shared packages are
installed or changed. Clear SUITE_PYTHON to revert to the local environment.
