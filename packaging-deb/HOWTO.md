# AI Suite on Debian

Install the downloaded package from its containing directory. APT resolves the listed runtime dependencies.

```sh
sudo apt install ./ai-suite_1.5.5-4_all.deb
ai-suite commands
```

For an MCP client, configure `/usr/bin/ai-suite` as the command and `mcp` as the only argument. This launches the server over standard input and output. No daemon runs at boot.

Run `ai-suite health.static` to inspect settings and `ai-suite llama.profiles.read` to inspect the local profiles. The registry is installed under `/usr/lib/ai-suite`. Per-account configuration and generated logs use `~/.local/share/ai-suite`. No model weights or GPU engines are included. Actions that require an external worker still need that worker to be installed and enabled.

## Build from this checkout

Use a clean Git checkout on Linux with Python 3.11 or newer, Git and dpkg-dev. Run as an ordinary user. Use an empty destination and install the listed package dependencies before running the isolated CLI and MCP check.

```sh
python3 -IB packaging-deb/build.py dist
python3 -IB packaging-deb/check.py dist/ai-suite_1.5.5-4_all.deb
```

Use `sudo apt remove ai-suite` to remove the package. Your account's settings and data remain on disk.
