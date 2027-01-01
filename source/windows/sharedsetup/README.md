# AI Suite 1.5.5 Windows x64 private build

Use CPython 3.14.11 x64 GIL, Go, uv and the public SharedSetup v2 ZIP
from tag 2ce5d23e504c9190ec48e50c86ad1e6c1f499169. Keep the official
Python embedded x64 ZIP and the reviewed three-record inventory outside
the payload. The build checks both SharedSetup digests and the Python ZIP.

    python -B windows/sharedsetup/build.py build SharedSetup-win-x64.zip python-3.14.11-embed-amd64.zip NEW_OUTPUT --baseline suite-inventory.json --baseline-sha256 5959ed2bb475b683b6e225a851a488747d7d72a5bda685bb12a36bff670d124b
    python -B qa/check_version.py NEW_OUTPUT
    python -B windows/sharedsetup/build.py check NEW_OUTPUT/AI-Suite-v1.5.5-SharedSetup-v2-win-x64.exe.lock.json

For a private Wine job add --runner with the x64 loader, --wine-drive-root
with the directory mapped to the selected Windows drive, and
--wine-drive-letter with that drive letter. Use a disposable prefix.
The check compares the stable public release with the last private lock.
Exit 2 requests review of a changed release before the next rebuild.

The three records came from --inventory on private, SHA-256 verified
setup.zip files extracted from official project test builds. Their EXE
hashes, in inventory order, are

- 0.2.7  8d1278e6d5af0fceb412b794764bbabaf6c6d56ebedc20d9259698d96e2a3903
- 1.5.0  cdd919766b2f259692387f5cbdadd5d4e73d67523ffef57a05a6feaae6f211da
- 1.5.0 optimized  041947a2cf1e859c375ddbda185f2689eb985e4dcc7c44b4396a0e9a84582d48

The pinned packer is SharedSetup v2. See ../../BUILD.md for a persistent
app directory and for the private SharedSetup v3 runtime integration.
The GUI delegates to the CLI runtime selector. The default Windows path
uses the bundled runtime. An invalid or unreadable v3 approval refuses
external Suite interpreters. Only a missing value permits an explicit
legacy selection with its separate approval and matching pin. Inventory
entries and PATH never grant approval. Run --system for discovery and
--runtime-check ai or --runtime-check training to test the machine-approved
role. JIT is mandatory for these roles. The desktop validates the UI lock
before loading the bundled UI layer into the isolated external process.
Keep local settings and runtime approvals outside the source package.

The diagnostic --neuralsplice-check reads only /v1/models on localhost
port 18092, without redirects or authorization headers. It reports
LayerSplice or TensorFold only when the endpoint advertises those
capabilities as true. --compute-profile ai and --compute-profile training
read package metadata from the selected environment. The AI target uses
cu135 Nightly. The separate training target checks for Unsloth, Zoo and
Torch 2.14.1+cu132. External apps keep their own interpreters and drivers.
No package manager runs on launch.
