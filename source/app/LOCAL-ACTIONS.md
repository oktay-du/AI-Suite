# Local actions

Use **Programs → Local actions** on the loopback desktop, or the same action ID in the CLI, MCP or the authenticated loopback API. The desktop resets confirmation after submission and when inputs change. The separate planning command remains a dry run. The command below lists prerequisites without launching a companion.

```console
python suite.py --contract
python suite.py report.daily
```

Registration means a handler is installed. It does not prove GPU capacity, a running server or compatible weights. The GPU lock applies to these operations. Keep all environment overrides, workflows, datasets and process state outside the source tree. Use trusted private directories and binaries. Do not expose the UI or control token through a proxy. A boolean confirmation from an agent is a request from that client, not proof of a human click.

| Action | Local behavior and prerequisites |
| --- | --- |
| `chat.ask` | Send a nonempty prompt to the local orchestrator on port 8091. The client cannot select a worker, host or model. |
| `comfy.free` | Ask ComfyUI on 8188 to release memory. Busy and unknown queues are refused. HTTP also requires SUITE_LOCAL_CONTROL. The returned status acknowledges the request. |
| `report.daily` | Counts today's UTC audit statuses and malformed records. A missing log is reported explicitly. No prompt text. |
| `lora.classify` | Reads bounded safetensors headers in `SUITE_LORA_DIR` or `models/comfyui/loras`. Returns basenames and heuristic families. Unknown files require review. No weights are loaded. |
| `archive.search` | Supply `query`. Set `OBSIDIAN_VAULT` and `SUITE_ARCHIVE_INDEX` for an existing approved index. The local embedding and reranking gateway uses 8091. The current Python with NumPy is sufficient. An absolute `SUITE_ARCHIVE_PYTHON` overrides it. Without NumPy the legacy archive environment is tried. The portable CPU profile keeps its own search. Results can contain note text. |
| `unsloth.api.verify` | Requires confirmation. Checks the health response on loopback 8888 and reports chat-only mode. Health alone cannot certify training. |
| `program.start`, `program.stop` | Require confirmation and local control. Choose `program_id` from `omp-studio`, `locally-uncensored`, `comfyui`, `unsloth-studio`. The sibling AI-Suite-runtime/apps layout is used by default. The owner may set absolute paths in SUITE_PROGRAM_OMP_STUDIO, SUITE_PROGRAM_LU, SUITE_PROGRAM_COMFY (Python), SUITE_COMFY_MAIN and SUITE_PROGRAM_UNSLOTH. Stop requests target only an owned process with matching identity. A detached launcher or changed identity requires manual review. No forced retry. |
| `image.chain.run` | Requires confirmation, local control and ComfyUI on 8188. The built-in `color-check` preset requests a small solid preview. For other presets, place a trusted ComfyUI API graph named `<preset>.json` in SUITE_CHAIN_DIR. Review all nodes and paths before approval. The old benchmark is never imported or run automatically. A queue ID indicates acceptance only. |
| `character.train` | Requires confirmation, local control, an approved dataset and a configured training backend. See below. |

Set `SUITE_LOCAL_CONTROL=1` only in a trusted process that may administer these applications. It enables control for its authorized clients too. The API also requires SUITE_API_TOKEN. The CLI uses `--confirm` and MCP/HTTP require the boolean field `confirm` set to true. Custom workflows and training additionally require a positive measured free VRAM threshold in GiB in `SUITE_CHAIN_GIB` or `SUITE_TRAINING_GIB`. Choose a threshold based on the actual workload. The portable CPU chat profile blocks the five confirmation-based operations and ComfyUI memory release. Use the standard launcher for training, including the explicit Unsloth CPU mode.

## Image LoRA training

The caller supplies the backend, dataset ID, selected image basenames and explicit confirmation. Keep executable and model paths in operator-controlled environment variables. Only use locally reviewed training material and models you have permission to use. Store datasets outside the installation, on a local volume supporting hard links. Use unlinked directories.

- Set SUITE_TRAINING_DIR to the dataset parent and SUITE_LOCAL_CONTROL to 1. Create a subdirectory named after the dataset. Use 10–512 distinct, simple image basenames. The built-in runners copy only selected images and matching .txt captions into a private job folder. With no caption, the dataset ID becomes the prompt.
- Set SUITE_TRAINING_GIB to the required minimum free NVIDIA memory in GiB for GPU jobs. A passing budget does not guarantee that a particular checkpoint will fit. SUITE_TRAIN_STEPS defaults to 500. For a small verification run select 2 steps explicitly.
- No model or trainer is downloaded automatically. Success requires a new adapter.safetensors file with a recognizable LoRA header. Existing output blocks another run. A recognized header does not establish image quality or likeness. Never retry blindly after a connection failure.
- Use the Programs panel, the canonical MCP tool or `POST /actions/character.train` with the same fields. This call waits for the result. A client timeout does not cancel a trainer.

```json
{"backend":"unsloth","name":"sample","images":["c0.png","c1.png","c2.png","c3.png","c4.png","c5.png","c6.png","c7.png","c8.png","c9.png"],"confirm":true}
```

### Unsloth Studio

Use backend `unsloth`. Configure SUITE_UNSLOTH_BASE as a trusted, complete local SDXL Diffusers pipeline directory with model_index.json. SUITE_TRAIN_RESOLUTION defaults to 512. Both modes use rank 16.

1. The default `studio` mode talks to the local Studio installation on port 8888. Set SUITE_UNSLOTH_TOKEN privately and SUITE_UNSLOTH_OUTPUTS to that installation's outputs root. The service must have access to the local dataset and model paths. The adapter checks health and the authenticated diffusion info endpoint before starting. It follows the job ID until completion. An uncertain start or interrupted polling keeps a .studio-job marker and the staged input. Verify the job in Studio before manually archiving the marker and inputs. Do not share the token with clients.
2. Explicit `SUITE_UNSLOTH_MODE=cpu` uses SUITE_UNSLOTH_PYTHON, an absolute path to the environment containing Studio's Python package, CPU PyTorch, Diffusers, PEFT and their dependencies. It runs the installed Studio SDXL training engine directly, with CUDA hidden and offline loading. No Studio server, GPU budget or API token is required in this mode. Keep the GPU lock clear. This mode is for CPU-capable setups with sufficient RAM. The ordinary desktop dependencies alone cannot train models.

### Locally Uncensored

Use backend `locally_uncensored`. Install the local trainer in LU first. Set SUITE_LU_TRAINER_ROOT to the trusted directory containing venv and musubi-tuner. Supported here is Musubi Tuner 0.3.4 with the Z-Image low-memory recipe. Use an appropriate CUDA device with BF16 support. Configure SUITE_LU_DIT, SUITE_LU_VAE and SUITE_LU_TEXT_ENCODER as absolute local safetensors files from a matching Z-Image base. The Suite invokes the same trainer installation independently of LU's desktop process. Avoid starting concurrent training from LU. It builds the latent cache and caption embeddings, runs network training and converts the adapter. The result stays in the dataset directory. No automatic import into an LU library takes place.

### Compatibility

A previously configured SUITE_UNSLOTH_TRAINER or SUITE_LOCALLY_UNCENSORED_TRAINER override still takes precedence. The matching variable ending in _SHA256 is mandatory for this legacy external adapter protocol. It receives the original JSON job over stdin. Remove that override from the current process to use the integrated pathways. Never point the legacy variable to the desktop executable.
