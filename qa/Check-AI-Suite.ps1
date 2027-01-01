#requires -Version 7.0
# Read-only local comparison. No application code is loaded or executed.
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Root,
    [Parameter(Mandatory)][ValidateSet('1.5.1','1.5.2','1.5.3','1.5.4','1.5.5')][string]$InstalledVersion
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
if (-not [IO.Path]::IsPathFullyQualified($Root) -or $Root -match '^[\\/]{2}') {
    throw 'Choose an absolute local installation directory.'
}
$dir = [IO.DirectoryInfo]::new($Root)
while ($null -ne $dir) {
    if (-not $dir.Exists -or ($dir.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Missing folder or linked directory. Inspect manually.'
    }
    $dir = $dir.Parent
}
$known = @'
{
 "1.5.1": {
  "AI-Suite-AnimateDiff-Starting-Image.json": [
   "72afbe6c92ff3c6792f63091970d894e6cb62195f457553d91f370df11feb751",
   true
  ],
  "AI-Suite-CLI.exe": [
   "edc80935cee11f76424aeaaec3314cc27a25a4fb5d0af65bc50f154efbc049e8",
   false
  ],
  "AI-Suite-Original-7861.py": [
   "1f038e233bae8e86bf2e0ba11dea01a7ca0f2600b61b927e2fa62a4e767c0a25",
   false
  ],
  "AI-Suite-WebUI.py": [
   "13bdd615b911430da2e27d1f6aa54b75d6eebb0506d3dffc15f80e1f4b195cf6",
   false
  ],
  "AI-Suite.exe": [
   "f1486be608587810af2ef7776905ebbec44f7c5d829d5758decf910bed106084",
   false
  ],
  "DESKTOP.md": [
   "dab7ada9ea69fa1aa092115d86db381a095cb684d82c00d1f52cfa73cb8b5c2a",
   false
  ],
  "LICENSE": [
   "bf84ac619bf18cae2f0dc914cb4f306aa4c5b7d9fd65b57fdd143d87f9f98f92",
   false
  ],
  "LOCAL-ACTIONS.md": [
   "20d764fb095bab171b7caec92619d4e84d45a67a63a503b1ecbb4bf969d21c69",
   false
  ],
  "NOTICE.md": [
   "6b76fef638b14255ffd964a064ab8ea43e196700cc06feff42de380b72631372",
   false
  ],
  "SECURITY.md": [
   "6b619c3cfdfa889628e195ad4bd40f1eda150bb5e33f7c4418ce487a7f232551",
   false
  ],
  "Start-AI-Suite.ps1": [
   "c67b82462e82a6a26d385dd1ac751527dff1632ddc3907d1334c52d4f05dda4a",
   false
  ],
  "Start-AI-Suite.py": [
   "bb827f6bfe9f660c1cbe1efb0612689c60a6569a1cd7146956d98bd59c33bbe1",
   false
  ],
  "Start-Portable.py": [
   "d031ce8968edcf4dc620e64cfa74fe8d7032db25707c33ef5c128b4e4796bfa3",
   false
  ],
  "Stop-AI-Suite.ps1": [
   "d9c9f9a3244872e44ae5d110080d5d79bbb2546666db754b25e1c43fadfe56ed",
   false
  ],
  "THIRD_PARTY.md": [
   "97b2957924ed1a2a98aba5a4538ef65d9ba4fbd76d4f5dc18f0613532bb1e6b1",
   false
  ],
  "config/pair-models.ini": [
   "660dc0f008d3800ec73f61a91e2540a18670d050682fe106df7f1a99fc7cec56",
   true
  ],
  "model-router/model_router.py": [
   "701a9c5aec46077e5638d1fefdef1b28db2c0f7163ce0efea88f5882661108b5",
   false
  ],
  "model-router/start_router.py": [
   "26c9a98fe480d5aa5312b8da7f56507ed343c20958b59617c8c916349f4c27fb",
   false
  ],
  "models/llm/qwen4-35b-a3b/models-lu.ini": [
   "d88e2a43ce509499542d39761d2fff389c2bfa4b3e636c15d75fe2d81be7b83c",
   true
  ],
  "models/llm/qwen4-35b-a3b/models-omp.ini": [
   "b3ae361e53a5e3dd34d16c49134860678aa1b0d18c24c14921254fe1ef6d8ae9",
   true
  ],
  "models/llm/qwen4-35b-a3b/models.ini": [
   "a0d22a8c4fca558f5c2bef42b159b2049188bea6a82f6b5236c440f0c59149d3",
   true
  ],
  "prepare_cpu.py": [
   "7faf4f30271c5297912b640b864e15d27c7ea8eb990888e424dff2e6d3bfb451",
   false
  ],
  "qwen4-stack/Qwen4Stack.ps1": [
   "caccf144d3f8e0aeb63663b23e21e227dfd6f3090e31980fba160922c14c50d9",
   false
  ],
  "qwen4-stack/anime-character-2026-12-22.py": [
   "d593df745866a84d5de9817e978f31b43102b5c1f56f8cb075a297091e1521c4",
   false
  ],
  "qwen4-stack/archive-search.py": [
   "6bcba06764d6dc1b7eb5ce70da4615ecef0fbc3038b096962b6c540ed4ff89ee",
   false
  ],
  "qwen4-stack/artcraft-integration-2026-12-22.json": [
   "d7d48a17187d4b31f2c0b04fa3c2cbf81173d26453520395009c9a2ce7b7ef1b",
   true
  ],
  "qwen4-stack/asr.py": [
   "7bd71cbf573282e425c1db9cb01f30ed8861bf1ef737c854f0a262bb7d2caf12",
   false
  ],
  "qwen4-stack/blender-integration-2026-12-22.json": [
   "302b5905ce4284abf0b08c4abed8953fc3dcfa3ad8a921de63f4b52775484eac",
   true
  ],
  "qwen4-stack/character-creator-2026-12-22.py": [
   "d4fa7c59bb20dcbefcb223b98d8c07db400edbad129868afcad74d0b2a646cae",
   false
  ],
  "qwen4-stack/character-training-2026-12-22.py": [
   "7e55913a75d2d716c40ed6b0e615ccbb8fc2a3dbafc5e4500641c7b53f2d592f",
   false
  ],
  "qwen4-stack/classify-loras.py": [
   "2e19d241c5508e7137d7fb12799264eee8d02dba5665cfe428e512b7bf4e6f40",
   true
  ],
  "qwen4-stack/code-session-2026-12-22.py": [
   "bf269314dfc7cf24f083002a1fd0c619e6a14a7cabc0e8edece9512d930379c6",
   false
  ],
  "qwen4-stack/comfy-auto-free.py": [
   "9fef1be528b5cf9556045eb9ec7bde8057cdebe19497140fdbaa51fae7094ca5",
   false
  ],
  "qwen4-stack/comfy.py": [
   "3db37422a6800acb1ffa10eb6bb659b5e39fd838a568118d22efe2113f8b73cc",
   false
  ],
  "qwen4-stack/comfyui-improvements-2026-12-22.json": [
   "667f38a0fb13dd389e103b357ca76fe5c2db47466ddce9ebf36c8233f44ac1b5",
   true
  ],
  "qwen4-stack/comfyui-screen-setup-2026-12-22.py": [
   "5a31ce75dbc9117c5185ba959194e95105205daf30439942386b17b372102301",
   false
  ],
  "qwen4-stack/create-suite-shortcuts-2026-12-22.py": [
   "f4b3655b17c87c53cbf1a551d24de75952f9b533756961ee3cab943e35f872e5",
   false
  ],
  "qwen4-stack/daily-report.py": [
   "04e3fc2ae32f2e57a17b45ce2a3b51ec9fed65df0c81974e692e38ca4106c293",
   true
  ],
  "qwen4-stack/feed-prep-2026-12-22.py": [
   "a3957f3c967d4015b46eae8a32e8226eea65ca03b7f2b7a1734b393c15c2b832",
   false
  ],
  "qwen4-stack/feed-presets-2026-12-22.json": [
   "f1caa026e7c412f32fd3db362849ce06b6925ccc66ea4e1943e477332ec6bde0",
   true
  ],
  "qwen4-stack/image-cutout-compose-2026-12-22.py": [
   "063852803fd0c23712dae552c6b430579ab4f8d45f1768276514022f2fecdc24",
   false
  ],
  "qwen4-stack/image-presets.py": [
   "9a7c129e2035b38ca8a6f8210a4114e53ac29be549476ef17ae08b53cc0a85fe",
   false
  ],
  "qwen4-stack/jarvis-automation-workers-2026-12-22.py": [
   "a78221d66d0d94cc4dbfa9c5a134cd7de913838687b415a2a0fc2953df5b4867",
   false
  ],
  "qwen4-stack/jarvis-system-2026-12-22.json": [
   "dc817062d7e7e2077084b1c50f94263024d5b0ba83b2e3d0988da66b965d2210",
   true
  ],
  "qwen4-stack/jarvis-system-2026-12-22.py": [
   "2465279476551461db3cce87aa402ddf91a9b4d080f0a239ee1159b624b538d8",
   false
  ],
  "qwen4-stack/lfm3_router.py": [
   "4c7d5ca8e80cd2938cba989db3deed609560e7f0d78d52015d75b2d0328e9c9c",
   false
  ],
  "qwen4-stack/media-studio-2026-12-22.py": [
   "dd9dd286418e008babae90c7ee015a1119e83407a2bf6d9c079d281931640eaf",
   false
  ],
  "qwen4-stack/model-knowledge.py": [
   "5737482a29545079c60df73b515994f858a050b88cd9c6bbdf94ff29714a0139",
   false
  ],
  "qwen4-stack/model-loader.py": [
   "b70fc21a39fd3eff524cafb3ecb37ee7b1b19dc4b04e1ac3ba797c11cb4c63be",
   false
  ],
  "qwen4-stack/model-maintenance.py": [
   "ff6cff8788a46d1d6c525385ef446bf1565000e241e25b5070d9197136cb041d",
   false
  ],
  "qwen4-stack/model-registry.py": [
   "959674a2ea380da672b7ecd5c80f99315473f0b2e08b6ece96c9cc87bfc3a6bc",
   false
  ],
  "qwen4-stack/objects-catalog-2026-12-22.py": [
   "e508cad160e11abb9f866cc950b861eb2ff35bd5451bf90aafac8f693d15b295",
   false
  ],
  "qwen4-stack/orchestrator-spec.yml": [
   "021e097e3e88c7904e96814900fa7b4c269d522c671596ee0897491d14c81f28",
   true
  ],
  "qwen4-stack/orchestrator.py": [
   "3505c916a44092e2f22dff54fd10ab6fd40fcb15e00b2c8a5c6c0ea4c5463026",
   false
  ],
  "qwen4-stack/planned-workers-2026-12-22.py": [
   "8cc26f137240c48981f3f0332376d3d4da379a5df185fbc7649e474482a1fb22",
   false
  ],
  "qwen4-stack/prefill-modules-2026-12-22.py": [
   "434ded2fcba12826a143091a8d978b4843271936c6a6d7d1ca4b453b885a6697",
   false
  ],
  "qwen4-stack/prefill-objects-2026-12-22.py": [
   "544099865c442e3a55ca4b7a5da79094942ca0897b69eb78fefb36925aeffa28",
   false
  ],
  "qwen4-stack/preset-registry-2026-12-22.json": [
   "2a82b747315054f3e63f7d6d75cdd4dc188736b744dc6ca8c43cdf2c2ed268c1",
   true
  ],
  "qwen4-stack/preset-system-2026-12-22.py": [
   "f974638d55b46749686b61d87161389ee98d32aa26ef1e15552a924d675bebbe",
   false
  ],
  "qwen4-stack/program-registry.json": [
   "75f8ffbac430741870506ba086db616d25bbb6763993987536358429378c797a",
   true
  ],
  "qwen4-stack/prompt-age-rules-2026-12-22.py": [
   "78fd723bafe7096d8400df54c03fa06b7342caef1163333aa324dc473a74304e",
   false
  ],
  "qwen4-stack/prompt-language-complex-2026-12-22.py": [
   "b73a44d881bd1d70cc2c1a76bc88b52d5539fc55999eef40105ecc7e167bf991",
   false
  ],
  "qwen4-stack/prompt-synonym-reinforcement-2026-12-22.py": [
   "0a53c38edb35bc49c6bd440a46e100ee6aeb95613f217a1c154dcfec12195a25",
   false
  ],
  "qwen4-stack/prompt-synonyms-expanded-2026-12-22.py": [
   "97eda09ff4f21da5d10fedf96527dd55dbafc8f8fc270d779fd66bd80118b46d",
   false
  ],
  "qwen4-stack/slider-anatomy-details-2026-12-22.py": [
   "af0db73e6e90238282be4dff3af3c914acec383d5ce9bed8daad16cbe456f55b",
   false
  ],
  "qwen4-stack/slider-body-fat-2026-12-22.py": [
   "0200f21c4297b2c7f0dc53890e1f9711f6b0f44348b05201549dd3ea6b201dc1",
   false
  ],
  "qwen4-stack/slider-character-editor-2026-12-22.py": [
   "ca908aad3d598c0de325d14ab4fedb94dd245ca5766d9d4f3c1fbc76fd2c9cae",
   false
  ],
  "qwen4-stack/slider-character-presets-2026-12-22.py": [
   "f5b59ff5d0718a9e592ca05c610abf368bc4f42fe92de98b574718c360c8fc30",
   false
  ],
  "qwen4-stack/slider-character-state-2026-12-22.py": [
   "cc03cacefe030452935c21bf0ae6220a61a566f3e5dcc0a292f2c41a36b25ad4",
   false
  ],
  "qwen4-stack/slider-expanded-2026-12-22.py": [
   "c8019da2fd01294054678ea8f1ebd7acd369487929b30d827c95dffebede1e74",
   false
  ],
  "qwen4-stack/slider-face-2026-12-22.py": [
   "34ff24c9ee22f1bcbe9650405bb64915dc3773e3e2d8893aa8d0aec4d9cccbc2",
   false
  ],
  "qwen4-stack/slider-face-details-2026-12-22.py": [
   "a9009b093dff5fc3196748a8a823ada301745d7efbe21eeacc753e4fb92ceaea",
   false
  ],
  "qwen4-stack/slider-gape-states-2026-12-22.py": [
   "e67a386f040e8043872ecb42ef2d09147f5262ca1daa06820015f86aec23d8af",
   false
  ],
  "qwen4-stack/slider-health-effects-2026-12-22.py": [
   "1e95ad194a54157e4b13f06bf8e19482c83905bdbc746145204e4addaa78696b",
   false
  ],
  "qwen4-stack/slider-orgasm-state-2026-12-22.py": [
   "183b4eadd1e820c00c1e0f552fa220485a0ac58378466f2aa7920739d5550d12",
   false
  ],
  "qwen4-stack/slider-practice-hands-2026-12-22.py": [
   "5a4c4feb44b9d11ebee8b6e6348ed56b952afe7700391dac27f9c77007a0aedc",
   false
  ],
  "qwen4-stack/slider-pussy-muscle-2026-12-22.py": [
   "111af79b3d18657fc69681296caca3cfafca5227b949909804bbd881a6ca12cd",
   false
  ],
  "qwen4-stack/slider-reference-sequence-2026-12-22.py": [
   "6c880e3dd01c37e7653f6298d70a8e18da5166fbf8369f7d55f63662c0b19675",
   false
  ],
  "qwen4-stack/slider-skin-hair-2026-12-22.py": [
   "ab3bc81d2486de71119995864a6aaaee8a01c94c2ebd0323d491fd6491c1ad59",
   false
  ],
  "qwen4-stack/slider-tag-prefill-2026-12-22.py": [
   "823253e2c60b4fd0662b5e7ccd4e3a575dafd75ea461abfb1b9b1183f3afb485",
   false
  ],
  "qwen4-stack/slider-youth-skin-2026-12-22.py": [
   "edf35174fecec1d6501fd9071469f14b179886f6ac6ff47ca0df2f6a691c6f70",
   false
  ],
  "qwen4-stack/suite-actions.json": [
   "10c5629e6e0268bf49a58e8e6cb755f40446075e80b0d0660b463434c763b96c",
   false
  ],
  "qwen4-stack/suite-api.py": [
   "0e1cb66fa7d48a03fb2f44fbd4d4dff4b7d47507a86e370005e6401c6997ff45",
   false
  ],
  "qwen4-stack/suite-capabilities.json": [
   "b37d0399b4530a94d4dbacbcf40fa16d17f231ade2fd6fae6677524b87d1aa6a",
   false
  ],
  "qwen4-stack/suite-cases.json": [
   "35497d644c321db29d7a023d4478be1e2ecf5397a6079855ba177d45ace00df7",
   false
  ],
  "qwen4-stack/suite-core.py": [
   "db17b5ef28312c9559d0087d7b0d78982450b110b01f8f17864bfb906512a2ad",
   false
  ],
  "qwen4-stack/suite-i18n.json": [
   "999f431016a6d9951c14d27ad252be0ec0f7a5dcb2f5e19f33c8dcd9fffb7b29",
   false
  ],
  "qwen4-stack/suite-integration-next-2026-12-22.py": [
   "2885afe1f94fa28c8ba0c2977411c99a0a2e13109ff5a4517eb38debd7a49225",
   false
  ],
  "qwen4-stack/suite-manager-2026-12-22.json": [
   "bd4f51e2793afbdce905749336085414314d38081d79d82cc13a4f7acd6ac700",
   true
  ],
  "qwen4-stack/suite-manager-2026-12-22.py": [
   "0be89e84ca00aa4da822044fd774b67fc3e13eac6e9e55066f455dacda8f549e",
   false
  ],
  "qwen4-stack/suite-mcp.py": [
   "3ead0e6b52621f127b616049d8707d5583362ef3db6cbfc75ef72c74a6bc47ca",
   false
  ],
  "qwen4-stack/suite-openapi.json": [
   "190f413afaab3930825c6cf06ec26b22f6379f8fdbd1a322834f530ad08434e5",
   false
  ],
  "qwen4-stack/suite-portable-installer-2026-12-22.py": [
   "778860ae605019324a39f358b0075600fd13bada547b45dbe7926f19fd708445",
   false
  ],
  "qwen4-stack/suite-runtime-actions-2026-12-22.json": [
   "a4af044b6a427b6c08fdf9b0c21e3205d3b0aac0c70d5206d7008e309381b9aa",
   true
  ],
  "qwen4-stack/suite-runtime-integrate-2026-12-22.py": [
   "11a489a84e6eadd4629846f9c478a7b2ddbc8269deee4ed758db31a986b41604",
   false
  ],
  "qwen4-stack/suite-self-maintenance-2026-12-22.py": [
   "10d9ac9bc9e259512366ecef528543a208e7e80d529dcdacf5c19f6385866819",
   false
  ],
  "qwen4-stack/suite-settings.example.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   false
  ],
  "qwen4-stack/suite-settings.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   true
  ],
  "qwen4-stack/suite-structure-2026-12-22.py": [
   "88a30c3c6c1f1aec91584ebbdafaaa5c16d74a43a02ae53b3968b4a134e2bb1e",
   false
  ],
  "qwen4-stack/suite-tree-strategy-2026-12-22.json": [
   "a8064bcc06eb34b5cdbd0e999445d452c4478205c7927c3a770c6f4d3d983197",
   true
  ],
  "qwen4-stack/suite-ui-menus-2026-12-22.py": [
   "f268f86db22ca77c9aeba153c3387e24736911b42f9d8b1955e3c3741cc5e408",
   false
  ],
  "qwen4-stack/suite-ui-next-2026-12-22.py": [
   "b4f22178d6427cf4eae3b32d982d372c28e4fa6f6a1b05e23ea998cfda7a086b",
   false
  ],
  "qwen4-stack/suite_apps.py": [
   "02c06404ac2d368548f61159b38f2aa6f477ccb7a92b56dcc3b176e746664d85",
   false
  ],
  "qwen4-stack/suite_astra.py": [
   "a170dbaa1b9aee17cd36f1d33d1be265cd0cb9141c4e3b99952b56dd1262a3f8",
   false
  ],
  "qwen4-stack/suite_astra_controls.py": [
   "949cd422f3d7d362cd52879a7b63bb4c2e3131c56560793cd471c1b6de0598d9",
   false
  ],
  "qwen4-stack/suite_astra_support.py": [
   "8a7f411e6fc3f32f62b311a669983d3170b036f9d9eb9e70f32bc41c59a58f1c",
   false
  ],
  "qwen4-stack/suite_batch.py": [
   "f163d1ae8cf37275b8195d2584846389d9b43b47364e5bf8cac6b98a52beed0f",
   false
  ],
  "qwen4-stack/suite_bench.py": [
   "bbfa39c66a77562d4962d4d94678b8ac81f4dbdaf85923e63c0595fc8c2178aa",
   false
  ],
  "qwen4-stack/suite_commands.py": [
   "6842d6df01556dce8ebe732519569167dda3a9626f8bd88767ef947fda3f53b3",
   false
  ],
  "qwen4-stack/suite_cpu.py": [
   "018de3302ddf4cccc1e08f37cc51455e70808955fffabfe316cce8c2fef1eed5",
   false
  ],
  "qwen4-stack/suite_daily_report.py": [
   "a5be2209942886d19ec29b67e614113642d01becc5fa15e8a7365e86eacd8105",
   false
  ],
  "qwen4-stack/suite_guard.py": [
   "3911f5c778cb662f4664a2f5193bb04637c5969d15de2474ee836b0caba4616a",
   false
  ],
  "qwen4-stack/suite_handlers.py": [
   "3c9a6daa51b281bead94e5bbe1c2bb52b9892c73cea0d5fa11f4bb563324688f",
   false
  ],
  "qwen4-stack/suite_image_brain.py": [
   "1ae3ba9b35c38ee21f0ddbf6b9f274e8deb43cf424951d17b47e4796176c043a",
   false
  ],
  "qwen4-stack/suite_image_catalog.py": [
   "cf5db1715afdcd08ddacdd155efce2887831f164d91307af9f55059ef53a06f9",
   false
  ],
  "qwen4-stack/suite_image_finish.py": [
   "3d45d911e33e80ae69e067dfb9e9b7ac5ee7f1c2218ec998b33011a033f6e1e0",
   false
  ],
  "qwen4-stack/suite_image_player.py": [
   "2ef6a1106389c79f42d6a69d073b7ce86a31595c1301bd2d22c4bf63a5d6d55c",
   false
  ],
  "qwen4-stack/suite_image_studio.py": [
   "564b31fad64fa57861b294b5ff0e6eca88cd41968e35e48b28c3f09c34c605c4",
   false
  ],
  "qwen4-stack/suite_image_tail.py": [
   "13c7f84d3aa617acfa85ef6bbbef09e7ef65481bc9b8ebf716bdee30e5d7263d",
   false
  ],
  "qwen4-stack/suite_loopback.py": [
   "d8c595d656a84396f42ee2abd644a73d903f26eae58b61efd75875cc68e36b3e",
   false
  ],
  "qwen4-stack/suite_lora_classifier.py": [
   "75764e768c898cca53f6cba4e3638ba66b20319bfa3cec5928c7aba7530591d0",
   false
  ],
  "qwen4-stack/suite_modes.py": [
   "d83805eaa3c1c47fea471e3dca9eec130a4e6288ac0b18010635f01849b280bb",
   false
  ],
  "qwen4-stack/suite_neuralsplice.py": [
   "d5196f6c17f14df3c3b5d83e852bb2a06288eb00686527c83752699d1fd3298a",
   false
  ],
  "qwen4-stack/suite_operations.py": [
   "9e82422ed126cd87f3807eb839e14022f3a384ec933d7e152242cca6409c51f1",
   false
  ],
  "qwen4-stack/suite_profiles.py": [
   "b48810c527700c13779e3809b6d39f2fec123a7ecc71a5d0155004dd2c5369cd",
   false
  ],
  "qwen4-stack/suite_prompt_router.py": [
   "864e821ee86e538d4048243dd0f110b4e42c09d506be4d841ca64725d71819ab",
   false
  ],
  "qwen4-stack/suite_qwen_tasks.py": [
   "5d8e86e57a169999fa93289440170ab9d9773c5816a6df60a71d53071b889188",
   false
  ],
  "qwen4-stack/suite_resources.py": [
   "32435b1115b032032c5eedb746cd3f90b836d773d0c118c6d1216c4c22bcf814",
   false
  ],
  "qwen4-stack/suite_review.py": [
   "17e474d0aa37646b8ab1144452a7c05d89ec5306f3e1aeef3df46a17a47f0400",
   false
  ],
  "qwen4-stack/suite_training.py": [
   "4336f76dba2fd0d2a07b128d46fbeebd15e78da97ef64d70b5107cc7c42e09cf",
   false
  ],
  "qwen4-stack/suite_transport.py": [
   "94f536b926e732ce9d1bb278cc893751bae1eff6bb5c5b1876e6a396b7d38182",
   false
  ],
  "qwen4-stack/suite_unsloth_worker.py": [
   "1dfd967bb54ca50cf398fdcdc0b906570b17371a128c434ed11fb5fd6ef15c97",
   false
  ],
  "qwen4-stack/system-assistant-2026-12-22.py": [
   "58c4942f7300bd603e234abeec424f4765bfaec55fa5908b3111bd3418128041",
   false
  ],
  "qwen4-stack/unified-image-pipeline.py": [
   "6636b77a411bc335af9511d23011ea176141110f27ece8f00ccdb361ffb6b291",
   false
  ],
  "qwen4-stack/unsloth-integration-2026-12-22.json": [
   "e5e5cd2a4e7982b999e9cd6a3aed3fa6d6bc94d9c3db73e68b462cdce0c85a4c",
   true
  ],
  "requirements.lock": [
   "b869ca7af54f2c5d14c6b2ff01775cabdab2b9fd715e42f5b72d9b3c3d03d0be",
   false
  ],
  "scripts/runtime_select.py": [
   "d49eaccc6cf557d9e6682c8eec4a39a639869c548991ae60efa9c40c4e33ae97",
   false
  ],
  "suite.py": [
   "3b7e5d76ddcb6fb659ed8d5ea7392b8587788af9dc632b9a7224dbf29336eee7",
   false
  ],
  "suite_locales.json": [
   "cbc8d1c79f62aefbe3c74e5e4972f2c384efceefa83e483a3bbf3d55db8629d5",
   false
  ],
  "suite_matrix.css": [
   "0c59ab3ee38661427bc213b85a97c4fe091a13774e29d2f202f57037d7884499",
   false
  ],
  "suite_matrix.js": [
   "7aba511dcd0745dd60e7653871aef7fff9ae30941c85a8bf08d74101fd15de2a",
   false
  ],
  "suite_matrix.py": [
   "a455cf02405225f837056fd793d5bc1bfedad8bb482db9c772cd4d378527a466",
   false
  ],
  "suite_updates.py": [
   "cc6a86b5438b929de95f225f6224daf93b0215d00a09f069137fb96bc2fab072",
   false
  ]
 },
 "1.5.2": {
  "AI-Suite-AnimateDiff-Starting-Image.json": [
   "72afbe6c92ff3c6792f63091970d894e6cb62195f457553d91f370df11feb751",
   true
  ],
  "AI-Suite-CLI.exe": [
   "2e9474764ef5b7c3937ffe63ba78e5d5a0d251f186d59c94a2becfeebbbdb7c1",
   false
  ],
  "AI-Suite-Original-7861.py": [
   "1f038e233bae8e86bf2e0ba11dea01a7ca0f2600b61b927e2fa62a4e767c0a25",
   false
  ],
  "AI-Suite-WebUI.py": [
   "13bdd615b911430da2e27d1f6aa54b75d6eebb0506d3dffc15f80e1f4b195cf6",
   false
  ],
  "AI-Suite.exe": [
   "a461179f4d660ece27235328266ff4164e714464df68d5e12283219c60150836",
   false
  ],
  "DESKTOP.md": [
   "dab7ada9ea69fa1aa092115d86db381a095cb684d82c00d1f52cfa73cb8b5c2a",
   false
  ],
  "LICENSE": [
   "bf84ac619bf18cae2f0dc914cb4f306aa4c5b7d9fd65b57fdd143d87f9f98f92",
   false
  ],
  "LOCAL-ACTIONS.md": [
   "20d764fb095bab171b7caec92619d4e84d45a67a63a503b1ecbb4bf969d21c69",
   false
  ],
  "NOTICE.md": [
   "6b76fef638b14255ffd964a064ab8ea43e196700cc06feff42de380b72631372",
   false
  ],
  "SECURITY.md": [
   "6b619c3cfdfa889628e195ad4bd40f1eda150bb5e33f7c4418ce487a7f232551",
   false
  ],
  "Start-AI-Suite.ps1": [
   "c67b82462e82a6a26d385dd1ac751527dff1632ddc3907d1334c52d4f05dda4a",
   false
  ],
  "Start-AI-Suite.py": [
   "bb827f6bfe9f660c1cbe1efb0612689c60a6569a1cd7146956d98bd59c33bbe1",
   false
  ],
  "Start-Portable.py": [
   "d031ce8968edcf4dc620e64cfa74fe8d7032db25707c33ef5c128b4e4796bfa3",
   false
  ],
  "Stop-AI-Suite.ps1": [
   "d9c9f9a3244872e44ae5d110080d5d79bbb2546666db754b25e1c43fadfe56ed",
   false
  ],
  "THIRD_PARTY.md": [
   "97b2957924ed1a2a98aba5a4538ef65d9ba4fbd76d4f5dc18f0613532bb1e6b1",
   false
  ],
  "config/pair-models.ini": [
   "660dc0f008d3800ec73f61a91e2540a18670d050682fe106df7f1a99fc7cec56",
   true
  ],
  "model-router/model_router.py": [
   "701a9c5aec46077e5638d1fefdef1b28db2c0f7163ce0efea88f5882661108b5",
   false
  ],
  "model-router/start_router.py": [
   "26c9a98fe480d5aa5312b8da7f56507ed343c20958b59617c8c916349f4c27fb",
   false
  ],
  "models/llm/qwen4-35b-a3b/models-lu.ini": [
   "d88e2a43ce509499542d39761d2fff389c2bfa4b3e636c15d75fe2d81be7b83c",
   true
  ],
  "models/llm/qwen4-35b-a3b/models-omp.ini": [
   "b3ae361e53a5e3dd34d16c49134860678aa1b0d18c24c14921254fe1ef6d8ae9",
   true
  ],
  "models/llm/qwen4-35b-a3b/models.ini": [
   "a0d22a8c4fca558f5c2bef42b159b2049188bea6a82f6b5236c440f0c59149d3",
   true
  ],
  "prepare_cpu.py": [
   "7faf4f30271c5297912b640b864e15d27c7ea8eb990888e424dff2e6d3bfb451",
   false
  ],
  "qwen4-stack/Qwen4Stack.ps1": [
   "caccf144d3f8e0aeb63663b23e21e227dfd6f3090e31980fba160922c14c50d9",
   false
  ],
  "qwen4-stack/anime-character-2026-12-22.py": [
   "d593df745866a84d5de9817e978f31b43102b5c1f56f8cb075a297091e1521c4",
   false
  ],
  "qwen4-stack/archive-search.py": [
   "6bcba06764d6dc1b7eb5ce70da4615ecef0fbc3038b096962b6c540ed4ff89ee",
   false
  ],
  "qwen4-stack/artcraft-integration-2026-12-22.json": [
   "d7d48a17187d4b31f2c0b04fa3c2cbf81173d26453520395009c9a2ce7b7ef1b",
   true
  ],
  "qwen4-stack/asr.py": [
   "7bd71cbf573282e425c1db9cb01f30ed8861bf1ef737c854f0a262bb7d2caf12",
   false
  ],
  "qwen4-stack/blender-integration-2026-12-22.json": [
   "302b5905ce4284abf0b08c4abed8953fc3dcfa3ad8a921de63f4b52775484eac",
   true
  ],
  "qwen4-stack/character-creator-2026-12-22.py": [
   "d4fa7c59bb20dcbefcb223b98d8c07db400edbad129868afcad74d0b2a646cae",
   false
  ],
  "qwen4-stack/character-training-2026-12-22.py": [
   "7e55913a75d2d716c40ed6b0e615ccbb8fc2a3dbafc5e4500641c7b53f2d592f",
   false
  ],
  "qwen4-stack/classify-loras.py": [
   "2e19d241c5508e7137d7fb12799264eee8d02dba5665cfe428e512b7bf4e6f40",
   true
  ],
  "qwen4-stack/code-session-2026-12-22.py": [
   "bf269314dfc7cf24f083002a1fd0c619e6a14a7cabc0e8edece9512d930379c6",
   false
  ],
  "qwen4-stack/comfy-auto-free.py": [
   "9fef1be528b5cf9556045eb9ec7bde8057cdebe19497140fdbaa51fae7094ca5",
   false
  ],
  "qwen4-stack/comfy.py": [
   "3db37422a6800acb1ffa10eb6bb659b5e39fd838a568118d22efe2113f8b73cc",
   false
  ],
  "qwen4-stack/comfyui-improvements-2026-12-22.json": [
   "667f38a0fb13dd389e103b357ca76fe5c2db47466ddce9ebf36c8233f44ac1b5",
   true
  ],
  "qwen4-stack/comfyui-screen-setup-2026-12-22.py": [
   "5a31ce75dbc9117c5185ba959194e95105205daf30439942386b17b372102301",
   false
  ],
  "qwen4-stack/create-suite-shortcuts-2026-12-22.py": [
   "f4b3655b17c87c53cbf1a551d24de75952f9b533756961ee3cab943e35f872e5",
   false
  ],
  "qwen4-stack/daily-report.py": [
   "04e3fc2ae32f2e57a17b45ce2a3b51ec9fed65df0c81974e692e38ca4106c293",
   true
  ],
  "qwen4-stack/feed-prep-2026-12-22.py": [
   "a3957f3c967d4015b46eae8a32e8226eea65ca03b7f2b7a1734b393c15c2b832",
   false
  ],
  "qwen4-stack/feed-presets-2026-12-22.json": [
   "f1caa026e7c412f32fd3db362849ce06b6925ccc66ea4e1943e477332ec6bde0",
   true
  ],
  "qwen4-stack/image-cutout-compose-2026-12-22.py": [
   "063852803fd0c23712dae552c6b430579ab4f8d45f1768276514022f2fecdc24",
   false
  ],
  "qwen4-stack/image-presets.py": [
   "9a7c129e2035b38ca8a6f8210a4114e53ac29be549476ef17ae08b53cc0a85fe",
   false
  ],
  "qwen4-stack/jarvis-automation-workers-2026-12-22.py": [
   "a78221d66d0d94cc4dbfa9c5a134cd7de913838687b415a2a0fc2953df5b4867",
   false
  ],
  "qwen4-stack/jarvis-system-2026-12-22.json": [
   "dc817062d7e7e2077084b1c50f94263024d5b0ba83b2e3d0988da66b965d2210",
   true
  ],
  "qwen4-stack/jarvis-system-2026-12-22.py": [
   "2465279476551461db3cce87aa402ddf91a9b4d080f0a239ee1159b624b538d8",
   false
  ],
  "qwen4-stack/lfm3_router.py": [
   "4c7d5ca8e80cd2938cba989db3deed609560e7f0d78d52015d75b2d0328e9c9c",
   false
  ],
  "qwen4-stack/media-studio-2026-12-22.py": [
   "dd9dd286418e008babae90c7ee015a1119e83407a2bf6d9c079d281931640eaf",
   false
  ],
  "qwen4-stack/model-knowledge.py": [
   "5737482a29545079c60df73b515994f858a050b88cd9c6bbdf94ff29714a0139",
   false
  ],
  "qwen4-stack/model-loader.py": [
   "b70fc21a39fd3eff524cafb3ecb37ee7b1b19dc4b04e1ac3ba797c11cb4c63be",
   false
  ],
  "qwen4-stack/model-maintenance.py": [
   "ff6cff8788a46d1d6c525385ef446bf1565000e241e25b5070d9197136cb041d",
   false
  ],
  "qwen4-stack/model-registry.py": [
   "959674a2ea380da672b7ecd5c80f99315473f0b2e08b6ece96c9cc87bfc3a6bc",
   false
  ],
  "qwen4-stack/objects-catalog-2026-12-22.py": [
   "e508cad160e11abb9f866cc950b861eb2ff35bd5451bf90aafac8f693d15b295",
   false
  ],
  "qwen4-stack/orchestrator-spec.yml": [
   "021e097e3e88c7904e96814900fa7b4c269d522c671596ee0897491d14c81f28",
   true
  ],
  "qwen4-stack/orchestrator.py": [
   "3505c916a44092e2f22dff54fd10ab6fd40fcb15e00b2c8a5c6c0ea4c5463026",
   false
  ],
  "qwen4-stack/planned-workers-2026-12-22.py": [
   "8cc26f137240c48981f3f0332376d3d4da379a5df185fbc7649e474482a1fb22",
   false
  ],
  "qwen4-stack/prefill-modules-2026-12-22.py": [
   "434ded2fcba12826a143091a8d978b4843271936c6a6d7d1ca4b453b885a6697",
   false
  ],
  "qwen4-stack/prefill-objects-2026-12-22.py": [
   "544099865c442e3a55ca4b7a5da79094942ca0897b69eb78fefb36925aeffa28",
   false
  ],
  "qwen4-stack/preset-registry-2026-12-22.json": [
   "2a82b747315054f3e63f7d6d75cdd4dc188736b744dc6ca8c43cdf2c2ed268c1",
   true
  ],
  "qwen4-stack/preset-system-2026-12-22.py": [
   "f974638d55b46749686b61d87161389ee98d32aa26ef1e15552a924d675bebbe",
   false
  ],
  "qwen4-stack/program-registry.json": [
   "75f8ffbac430741870506ba086db616d25bbb6763993987536358429378c797a",
   true
  ],
  "qwen4-stack/prompt-age-rules-2026-12-22.py": [
   "78fd723bafe7096d8400df54c03fa06b7342caef1163333aa324dc473a74304e",
   false
  ],
  "qwen4-stack/prompt-language-complex-2026-12-22.py": [
   "b73a44d881bd1d70cc2c1a76bc88b52d5539fc55999eef40105ecc7e167bf991",
   false
  ],
  "qwen4-stack/prompt-synonym-reinforcement-2026-12-22.py": [
   "0a53c38edb35bc49c6bd440a46e100ee6aeb95613f217a1c154dcfec12195a25",
   false
  ],
  "qwen4-stack/prompt-synonyms-expanded-2026-12-22.py": [
   "97eda09ff4f21da5d10fedf96527dd55dbafc8f8fc270d779fd66bd80118b46d",
   false
  ],
  "qwen4-stack/slider-anatomy-details-2026-12-22.py": [
   "af0db73e6e90238282be4dff3af3c914acec383d5ce9bed8daad16cbe456f55b",
   false
  ],
  "qwen4-stack/slider-body-fat-2026-12-22.py": [
   "0200f21c4297b2c7f0dc53890e1f9711f6b0f44348b05201549dd3ea6b201dc1",
   false
  ],
  "qwen4-stack/slider-character-editor-2026-12-22.py": [
   "ca908aad3d598c0de325d14ab4fedb94dd245ca5766d9d4f3c1fbc76fd2c9cae",
   false
  ],
  "qwen4-stack/slider-character-presets-2026-12-22.py": [
   "f5b59ff5d0718a9e592ca05c610abf368bc4f42fe92de98b574718c360c8fc30",
   false
  ],
  "qwen4-stack/slider-character-state-2026-12-22.py": [
   "cc03cacefe030452935c21bf0ae6220a61a566f3e5dcc0a292f2c41a36b25ad4",
   false
  ],
  "qwen4-stack/slider-expanded-2026-12-22.py": [
   "c8019da2fd01294054678ea8f1ebd7acd369487929b30d827c95dffebede1e74",
   false
  ],
  "qwen4-stack/slider-face-2026-12-22.py": [
   "34ff24c9ee22f1bcbe9650405bb64915dc3773e3e2d8893aa8d0aec4d9cccbc2",
   false
  ],
  "qwen4-stack/slider-face-details-2026-12-22.py": [
   "a9009b093dff5fc3196748a8a823ada301745d7efbe21eeacc753e4fb92ceaea",
   false
  ],
  "qwen4-stack/slider-gape-states-2026-12-22.py": [
   "e67a386f040e8043872ecb42ef2d09147f5262ca1daa06820015f86aec23d8af",
   false
  ],
  "qwen4-stack/slider-health-effects-2026-12-22.py": [
   "1e95ad194a54157e4b13f06bf8e19482c83905bdbc746145204e4addaa78696b",
   false
  ],
  "qwen4-stack/slider-orgasm-state-2026-12-22.py": [
   "183b4eadd1e820c00c1e0f552fa220485a0ac58378466f2aa7920739d5550d12",
   false
  ],
  "qwen4-stack/slider-practice-hands-2026-12-22.py": [
   "5a4c4feb44b9d11ebee8b6e6348ed56b952afe7700391dac27f9c77007a0aedc",
   false
  ],
  "qwen4-stack/slider-pussy-muscle-2026-12-22.py": [
   "111af79b3d18657fc69681296caca3cfafca5227b949909804bbd881a6ca12cd",
   false
  ],
  "qwen4-stack/slider-reference-sequence-2026-12-22.py": [
   "6c880e3dd01c37e7653f6298d70a8e18da5166fbf8369f7d55f63662c0b19675",
   false
  ],
  "qwen4-stack/slider-skin-hair-2026-12-22.py": [
   "ab3bc81d2486de71119995864a6aaaee8a01c94c2ebd0323d491fd6491c1ad59",
   false
  ],
  "qwen4-stack/slider-tag-prefill-2026-12-22.py": [
   "823253e2c60b4fd0662b5e7ccd4e3a575dafd75ea461abfb1b9b1183f3afb485",
   false
  ],
  "qwen4-stack/slider-youth-skin-2026-12-22.py": [
   "edf35174fecec1d6501fd9071469f14b179886f6ac6ff47ca0df2f6a691c6f70",
   false
  ],
  "qwen4-stack/suite-actions.json": [
   "10c5629e6e0268bf49a58e8e6cb755f40446075e80b0d0660b463434c763b96c",
   false
  ],
  "qwen4-stack/suite-api.py": [
   "0e1cb66fa7d48a03fb2f44fbd4d4dff4b7d47507a86e370005e6401c6997ff45",
   false
  ],
  "qwen4-stack/suite-capabilities.json": [
   "b37d0399b4530a94d4dbacbcf40fa16d17f231ade2fd6fae6677524b87d1aa6a",
   false
  ],
  "qwen4-stack/suite-cases.json": [
   "35497d644c321db29d7a023d4478be1e2ecf5397a6079855ba177d45ace00df7",
   false
  ],
  "qwen4-stack/suite-core.py": [
   "71bf351a48e529e28220398506b6961c47e474167d33d4331cd67b79d2676f14",
   false
  ],
  "qwen4-stack/suite-i18n.json": [
   "999f431016a6d9951c14d27ad252be0ec0f7a5dcb2f5e19f33c8dcd9fffb7b29",
   false
  ],
  "qwen4-stack/suite-integration-next-2026-12-22.py": [
   "2885afe1f94fa28c8ba0c2977411c99a0a2e13109ff5a4517eb38debd7a49225",
   false
  ],
  "qwen4-stack/suite-manager-2026-12-22.json": [
   "bd4f51e2793afbdce905749336085414314d38081d79d82cc13a4f7acd6ac700",
   true
  ],
  "qwen4-stack/suite-manager-2026-12-22.py": [
   "0be89e84ca00aa4da822044fd774b67fc3e13eac6e9e55066f455dacda8f549e",
   false
  ],
  "qwen4-stack/suite-mcp.py": [
   "3ead0e6b52621f127b616049d8707d5583362ef3db6cbfc75ef72c74a6bc47ca",
   false
  ],
  "qwen4-stack/suite-openapi.json": [
   "57cb92662e103ed79c93e1e505732ddbf907d13da44d894f64f5dfde840fac05",
   false
  ],
  "qwen4-stack/suite-portable-installer-2026-12-22.py": [
   "778860ae605019324a39f358b0075600fd13bada547b45dbe7926f19fd708445",
   false
  ],
  "qwen4-stack/suite-runtime-actions-2026-12-22.json": [
   "a4af044b6a427b6c08fdf9b0c21e3205d3b0aac0c70d5206d7008e309381b9aa",
   true
  ],
  "qwen4-stack/suite-runtime-integrate-2026-12-22.py": [
   "11a489a84e6eadd4629846f9c478a7b2ddbc8269deee4ed758db31a986b41604",
   false
  ],
  "qwen4-stack/suite-self-maintenance-2026-12-22.py": [
   "10d9ac9bc9e259512366ecef528543a208e7e80d529dcdacf5c19f6385866819",
   false
  ],
  "qwen4-stack/suite-settings.example.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   false
  ],
  "qwen4-stack/suite-settings.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   true
  ],
  "qwen4-stack/suite-structure-2026-12-22.py": [
   "88a30c3c6c1f1aec91584ebbdafaaa5c16d74a43a02ae53b3968b4a134e2bb1e",
   false
  ],
  "qwen4-stack/suite-tree-strategy-2026-12-22.json": [
   "a8064bcc06eb34b5cdbd0e999445d452c4478205c7927c3a770c6f4d3d983197",
   true
  ],
  "qwen4-stack/suite-ui-menus-2026-12-22.py": [
   "f268f86db22ca77c9aeba153c3387e24736911b42f9d8b1955e3c3741cc5e408",
   false
  ],
  "qwen4-stack/suite-ui-next-2026-12-22.py": [
   "b4f22178d6427cf4eae3b32d982d372c28e4fa6f6a1b05e23ea998cfda7a086b",
   false
  ],
  "qwen4-stack/suite_apps.py": [
   "02c06404ac2d368548f61159b38f2aa6f477ccb7a92b56dcc3b176e746664d85",
   false
  ],
  "qwen4-stack/suite_astra.py": [
   "a170dbaa1b9aee17cd36f1d33d1be265cd0cb9141c4e3b99952b56dd1262a3f8",
   false
  ],
  "qwen4-stack/suite_astra_controls.py": [
   "949cd422f3d7d362cd52879a7b63bb4c2e3131c56560793cd471c1b6de0598d9",
   false
  ],
  "qwen4-stack/suite_astra_support.py": [
   "8a7f411e6fc3f32f62b311a669983d3170b036f9d9eb9e70f32bc41c59a58f1c",
   false
  ],
  "qwen4-stack/suite_batch.py": [
   "f163d1ae8cf37275b8195d2584846389d9b43b47364e5bf8cac6b98a52beed0f",
   false
  ],
  "qwen4-stack/suite_bench.py": [
   "bbfa39c66a77562d4962d4d94678b8ac81f4dbdaf85923e63c0595fc8c2178aa",
   false
  ],
  "qwen4-stack/suite_commands.py": [
   "6842d6df01556dce8ebe732519569167dda3a9626f8bd88767ef947fda3f53b3",
   false
  ],
  "qwen4-stack/suite_cpu.py": [
   "018de3302ddf4cccc1e08f37cc51455e70808955fffabfe316cce8c2fef1eed5",
   false
  ],
  "qwen4-stack/suite_daily_report.py": [
   "a5be2209942886d19ec29b67e614113642d01becc5fa15e8a7365e86eacd8105",
   false
  ],
  "qwen4-stack/suite_guard.py": [
   "3911f5c778cb662f4664a2f5193bb04637c5969d15de2474ee836b0caba4616a",
   false
  ],
  "qwen4-stack/suite_handlers.py": [
   "3c9a6daa51b281bead94e5bbe1c2bb52b9892c73cea0d5fa11f4bb563324688f",
   false
  ],
  "qwen4-stack/suite_image_brain.py": [
   "1ae3ba9b35c38ee21f0ddbf6b9f274e8deb43cf424951d17b47e4796176c043a",
   false
  ],
  "qwen4-stack/suite_image_catalog.py": [
   "cf5db1715afdcd08ddacdd155efce2887831f164d91307af9f55059ef53a06f9",
   false
  ],
  "qwen4-stack/suite_image_finish.py": [
   "3d45d911e33e80ae69e067dfb9e9b7ac5ee7f1c2218ec998b33011a033f6e1e0",
   false
  ],
  "qwen4-stack/suite_image_player.py": [
   "2ef6a1106389c79f42d6a69d073b7ce86a31595c1301bd2d22c4bf63a5d6d55c",
   false
  ],
  "qwen4-stack/suite_image_studio.py": [
   "564b31fad64fa57861b294b5ff0e6eca88cd41968e35e48b28c3f09c34c605c4",
   false
  ],
  "qwen4-stack/suite_image_tail.py": [
   "13c7f84d3aa617acfa85ef6bbbef09e7ef65481bc9b8ebf716bdee30e5d7263d",
   false
  ],
  "qwen4-stack/suite_loopback.py": [
   "d8c595d656a84396f42ee2abd644a73d903f26eae58b61efd75875cc68e36b3e",
   false
  ],
  "qwen4-stack/suite_lora_classifier.py": [
   "75764e768c898cca53f6cba4e3638ba66b20319bfa3cec5928c7aba7530591d0",
   false
  ],
  "qwen4-stack/suite_modes.py": [
   "d83805eaa3c1c47fea471e3dca9eec130a4e6288ac0b18010635f01849b280bb",
   false
  ],
  "qwen4-stack/suite_neuralsplice.py": [
   "d5196f6c17f14df3c3b5d83e852bb2a06288eb00686527c83752699d1fd3298a",
   false
  ],
  "qwen4-stack/suite_operations.py": [
   "9e82422ed126cd87f3807eb839e14022f3a384ec933d7e152242cca6409c51f1",
   false
  ],
  "qwen4-stack/suite_profiles.py": [
   "b48810c527700c13779e3809b6d39f2fec123a7ecc71a5d0155004dd2c5369cd",
   false
  ],
  "qwen4-stack/suite_prompt_router.py": [
   "864e821ee86e538d4048243dd0f110b4e42c09d506be4d841ca64725d71819ab",
   false
  ],
  "qwen4-stack/suite_qwen_tasks.py": [
   "7a60778bfe0fc74120b804031980966703ea06f464b4710291ba9cc70c915265",
   false
  ],
  "qwen4-stack/suite_resources.py": [
   "32435b1115b032032c5eedb746cd3f90b836d773d0c118c6d1216c4c22bcf814",
   false
  ],
  "qwen4-stack/suite_review.py": [
   "17e474d0aa37646b8ab1144452a7c05d89ec5306f3e1aeef3df46a17a47f0400",
   false
  ],
  "qwen4-stack/suite_training.py": [
   "4336f76dba2fd0d2a07b128d46fbeebd15e78da97ef64d70b5107cc7c42e09cf",
   false
  ],
  "qwen4-stack/suite_transport.py": [
   "94f536b926e732ce9d1bb278cc893751bae1eff6bb5c5b1876e6a396b7d38182",
   false
  ],
  "qwen4-stack/suite_unsloth_worker.py": [
   "1dfd967bb54ca50cf398fdcdc0b906570b17371a128c434ed11fb5fd6ef15c97",
   false
  ],
  "qwen4-stack/system-assistant-2026-12-22.py": [
   "58c4942f7300bd603e234abeec424f4765bfaec55fa5908b3111bd3418128041",
   false
  ],
  "qwen4-stack/unified-image-pipeline.py": [
   "6636b77a411bc335af9511d23011ea176141110f27ece8f00ccdb361ffb6b291",
   false
  ],
  "qwen4-stack/unsloth-integration-2026-12-22.json": [
   "e5e5cd2a4e7982b999e9cd6a3aed3fa6d6bc94d9c3db73e68b462cdce0c85a4c",
   true
  ],
  "requirements.lock": [
   "b869ca7af54f2c5d14c6b2ff01775cabdab2b9fd715e42f5b72d9b3c3d03d0be",
   false
  ],
  "scripts/runtime_select.py": [
   "f9c6937cb6665aeb0d8b42fe4ca36802417941c99c73ecfc34a13b0815d8cb74",
   false
  ],
  "scripts/ui-lock.json": [
   "6ce8dc5692f459c2cf47e22a4b7fdf2961eb832d69aec8695c241048b11630d2",
   false
  ],
  "suite.py": [
   "3b7e5d76ddcb6fb659ed8d5ea7392b8587788af9dc632b9a7224dbf29336eee7",
   false
  ],
  "suite_locales.json": [
   "cbc8d1c79f62aefbe3c74e5e4972f2c384efceefa83e483a3bbf3d55db8629d5",
   false
  ],
  "suite_matrix.css": [
   "0c59ab3ee38661427bc213b85a97c4fe091a13774e29d2f202f57037d7884499",
   false
  ],
  "suite_matrix.js": [
   "7aba511dcd0745dd60e7653871aef7fff9ae30941c85a8bf08d74101fd15de2a",
   false
  ],
  "suite_matrix.py": [
   "a455cf02405225f837056fd793d5bc1bfedad8bb482db9c772cd4d378527a466",
   false
  ],
  "suite_updates.py": [
   "47689df62fe184e69b5caa52a50991190671f64979133d840ec4f32eb6096a4f",
   false
  ]
 },
 "1.5.3": {
  "AI-Suite-AnimateDiff-Starting-Image.json": [
   "72afbe6c92ff3c6792f63091970d894e6cb62195f457553d91f370df11feb751",
   true
  ],
  "AI-Suite-CLI.exe": [
   "85a9289d0232a8546590e1c41a49626aab520dd3a5e200926e25e8a587c7c5e8",
   false
  ],
  "AI-Suite-Original-7861.py": [
   "7c08664d13218c48c79e128d26bbd831ec46e24b6f5e1b2378706b4d928b75a5",
   false
  ],
  "AI-Suite-WebUI.py": [
   "d81e330acf4688ab9af41915fbcbe35ff665af56380b5784b95bd948c41f3271",
   false
  ],
  "AI-Suite.exe": [
   "b2ef9e5b43c971bb42c0db16aa127abb317bc3dff6b25354c7e892b71cfd132a",
   false
  ],
  "DESKTOP.md": [
   "dab7ada9ea69fa1aa092115d86db381a095cb684d82c00d1f52cfa73cb8b5c2a",
   false
  ],
  "LICENSE": [
   "bf84ac619bf18cae2f0dc914cb4f306aa4c5b7d9fd65b57fdd143d87f9f98f92",
   false
  ],
  "LOCAL-ACTIONS.md": [
   "20d764fb095bab171b7caec92619d4e84d45a67a63a503b1ecbb4bf969d21c69",
   false
  ],
  "NOTICE.md": [
   "6b76fef638b14255ffd964a064ab8ea43e196700cc06feff42de380b72631372",
   false
  ],
  "SECURITY.md": [
   "6b619c3cfdfa889628e195ad4bd40f1eda150bb5e33f7c4418ce487a7f232551",
   false
  ],
  "Start-AI-Suite.ps1": [
   "c67b82462e82a6a26d385dd1ac751527dff1632ddc3907d1334c52d4f05dda4a",
   false
  ],
  "Start-AI-Suite.py": [
   "bb827f6bfe9f660c1cbe1efb0612689c60a6569a1cd7146956d98bd59c33bbe1",
   false
  ],
  "Start-Portable.py": [
   "d031ce8968edcf4dc620e64cfa74fe8d7032db25707c33ef5c128b4e4796bfa3",
   false
  ],
  "Stop-AI-Suite.ps1": [
   "d9c9f9a3244872e44ae5d110080d5d79bbb2546666db754b25e1c43fadfe56ed",
   false
  ],
  "THIRD_PARTY.md": [
   "97b2957924ed1a2a98aba5a4538ef65d9ba4fbd76d4f5dc18f0613532bb1e6b1",
   false
  ],
  "config/pair-models.ini": [
   "660dc0f008d3800ec73f61a91e2540a18670d050682fe106df7f1a99fc7cec56",
   true
  ],
  "model-router/model_router.py": [
   "701a9c5aec46077e5638d1fefdef1b28db2c0f7163ce0efea88f5882661108b5",
   false
  ],
  "model-router/start_router.py": [
   "26c9a98fe480d5aa5312b8da7f56507ed343c20958b59617c8c916349f4c27fb",
   false
  ],
  "models/llm/qwen4-35b-a3b/models-lu.ini": [
   "d88e2a43ce509499542d39761d2fff389c2bfa4b3e636c15d75fe2d81be7b83c",
   true
  ],
  "models/llm/qwen4-35b-a3b/models-omp.ini": [
   "b3ae361e53a5e3dd34d16c49134860678aa1b0d18c24c14921254fe1ef6d8ae9",
   true
  ],
  "models/llm/qwen4-35b-a3b/models.ini": [
   "a0d22a8c4fca558f5c2bef42b159b2049188bea6a82f6b5236c440f0c59149d3",
   true
  ],
  "prepare_cpu.py": [
   "7faf4f30271c5297912b640b864e15d27c7ea8eb990888e424dff2e6d3bfb451",
   false
  ],
  "qwen4-stack/Qwen4Stack.ps1": [
   "caccf144d3f8e0aeb63663b23e21e227dfd6f3090e31980fba160922c14c50d9",
   false
  ],
  "qwen4-stack/anime-character-2026-12-22.py": [
   "d593df745866a84d5de9817e978f31b43102b5c1f56f8cb075a297091e1521c4",
   false
  ],
  "qwen4-stack/archive-search.py": [
   "6bcba06764d6dc1b7eb5ce70da4615ecef0fbc3038b096962b6c540ed4ff89ee",
   false
  ],
  "qwen4-stack/artcraft-integration-2026-12-22.json": [
   "d7d48a17187d4b31f2c0b04fa3c2cbf81173d26453520395009c9a2ce7b7ef1b",
   true
  ],
  "qwen4-stack/asr.py": [
   "7bd71cbf573282e425c1db9cb01f30ed8861bf1ef737c854f0a262bb7d2caf12",
   false
  ],
  "qwen4-stack/blender-integration-2026-12-22.json": [
   "302b5905ce4284abf0b08c4abed8953fc3dcfa3ad8a921de63f4b52775484eac",
   true
  ],
  "qwen4-stack/character-creator-2026-12-22.py": [
   "d4fa7c59bb20dcbefcb223b98d8c07db400edbad129868afcad74d0b2a646cae",
   false
  ],
  "qwen4-stack/character-training-2026-12-22.py": [
   "7e55913a75d2d716c40ed6b0e615ccbb8fc2a3dbafc5e4500641c7b53f2d592f",
   false
  ],
  "qwen4-stack/classify-loras.py": [
   "2e19d241c5508e7137d7fb12799264eee8d02dba5665cfe428e512b7bf4e6f40",
   true
  ],
  "qwen4-stack/code-session-2026-12-22.py": [
   "bf269314dfc7cf24f083002a1fd0c619e6a14a7cabc0e8edece9512d930379c6",
   false
  ],
  "qwen4-stack/comfy-auto-free.py": [
   "9fef1be528b5cf9556045eb9ec7bde8057cdebe19497140fdbaa51fae7094ca5",
   false
  ],
  "qwen4-stack/comfy.py": [
   "3db37422a6800acb1ffa10eb6bb659b5e39fd838a568118d22efe2113f8b73cc",
   false
  ],
  "qwen4-stack/comfyui-improvements-2026-12-22.json": [
   "667f38a0fb13dd389e103b357ca76fe5c2db47466ddce9ebf36c8233f44ac1b5",
   true
  ],
  "qwen4-stack/comfyui-screen-setup-2026-12-22.py": [
   "5a31ce75dbc9117c5185ba959194e95105205daf30439942386b17b372102301",
   false
  ],
  "qwen4-stack/create-suite-shortcuts-2026-12-22.py": [
   "f4b3655b17c87c53cbf1a551d24de75952f9b533756961ee3cab943e35f872e5",
   false
  ],
  "qwen4-stack/daily-report.py": [
   "04e3fc2ae32f2e57a17b45ce2a3b51ec9fed65df0c81974e692e38ca4106c293",
   true
  ],
  "qwen4-stack/feed-prep-2026-12-22.py": [
   "a3957f3c967d4015b46eae8a32e8226eea65ca03b7f2b7a1734b393c15c2b832",
   false
  ],
  "qwen4-stack/feed-presets-2026-12-22.json": [
   "f1caa026e7c412f32fd3db362849ce06b6925ccc66ea4e1943e477332ec6bde0",
   true
  ],
  "qwen4-stack/image-cutout-compose-2026-12-22.py": [
   "063852803fd0c23712dae552c6b430579ab4f8d45f1768276514022f2fecdc24",
   false
  ],
  "qwen4-stack/image-presets.py": [
   "9a7c129e2035b38ca8a6f8210a4114e53ac29be549476ef17ae08b53cc0a85fe",
   false
  ],
  "qwen4-stack/jarvis-automation-workers-2026-12-22.py": [
   "a78221d66d0d94cc4dbfa9c5a134cd7de913838687b415a2a0fc2953df5b4867",
   false
  ],
  "qwen4-stack/jarvis-system-2026-12-22.json": [
   "dc817062d7e7e2077084b1c50f94263024d5b0ba83b2e3d0988da66b965d2210",
   true
  ],
  "qwen4-stack/jarvis-system-2026-12-22.py": [
   "2465279476551461db3cce87aa402ddf91a9b4d080f0a239ee1159b624b538d8",
   false
  ],
  "qwen4-stack/lfm3_router.py": [
   "4c7d5ca8e80cd2938cba989db3deed609560e7f0d78d52015d75b2d0328e9c9c",
   false
  ],
  "qwen4-stack/media-studio-2026-12-22.py": [
   "dd9dd286418e008babae90c7ee015a1119e83407a2bf6d9c079d281931640eaf",
   false
  ],
  "qwen4-stack/model-knowledge.py": [
   "5737482a29545079c60df73b515994f858a050b88cd9c6bbdf94ff29714a0139",
   false
  ],
  "qwen4-stack/model-loader.py": [
   "b70fc21a39fd3eff524cafb3ecb37ee7b1b19dc4b04e1ac3ba797c11cb4c63be",
   false
  ],
  "qwen4-stack/model-maintenance.py": [
   "ff6cff8788a46d1d6c525385ef446bf1565000e241e25b5070d9197136cb041d",
   false
  ],
  "qwen4-stack/model-registry.py": [
   "959674a2ea380da672b7ecd5c80f99315473f0b2e08b6ece96c9cc87bfc3a6bc",
   false
  ],
  "qwen4-stack/objects-catalog-2026-12-22.py": [
   "e508cad160e11abb9f866cc950b861eb2ff35bd5451bf90aafac8f693d15b295",
   false
  ],
  "qwen4-stack/orchestrator-spec.yml": [
   "021e097e3e88c7904e96814900fa7b4c269d522c671596ee0897491d14c81f28",
   true
  ],
  "qwen4-stack/orchestrator.py": [
   "3505c916a44092e2f22dff54fd10ab6fd40fcb15e00b2c8a5c6c0ea4c5463026",
   false
  ],
  "qwen4-stack/planned-workers-2026-12-22.py": [
   "8cc26f137240c48981f3f0332376d3d4da379a5df185fbc7649e474482a1fb22",
   false
  ],
  "qwen4-stack/prefill-modules-2026-12-22.py": [
   "434ded2fcba12826a143091a8d978b4843271936c6a6d7d1ca4b453b885a6697",
   false
  ],
  "qwen4-stack/prefill-objects-2026-12-22.py": [
   "544099865c442e3a55ca4b7a5da79094942ca0897b69eb78fefb36925aeffa28",
   false
  ],
  "qwen4-stack/preset-registry-2026-12-22.json": [
   "2a82b747315054f3e63f7d6d75cdd4dc188736b744dc6ca8c43cdf2c2ed268c1",
   true
  ],
  "qwen4-stack/preset-system-2026-12-22.py": [
   "f974638d55b46749686b61d87161389ee98d32aa26ef1e15552a924d675bebbe",
   false
  ],
  "qwen4-stack/program-registry.json": [
   "75f8ffbac430741870506ba086db616d25bbb6763993987536358429378c797a",
   true
  ],
  "qwen4-stack/prompt-age-rules-2026-12-22.py": [
   "78fd723bafe7096d8400df54c03fa06b7342caef1163333aa324dc473a74304e",
   false
  ],
  "qwen4-stack/prompt-language-complex-2026-12-22.py": [
   "b73a44d881bd1d70cc2c1a76bc88b52d5539fc55999eef40105ecc7e167bf991",
   false
  ],
  "qwen4-stack/prompt-synonym-reinforcement-2026-12-22.py": [
   "0a53c38edb35bc49c6bd440a46e100ee6aeb95613f217a1c154dcfec12195a25",
   false
  ],
  "qwen4-stack/prompt-synonyms-expanded-2026-12-22.py": [
   "97eda09ff4f21da5d10fedf96527dd55dbafc8f8fc270d779fd66bd80118b46d",
   false
  ],
  "qwen4-stack/slider-anatomy-details-2026-12-22.py": [
   "af0db73e6e90238282be4dff3af3c914acec383d5ce9bed8daad16cbe456f55b",
   false
  ],
  "qwen4-stack/slider-body-fat-2026-12-22.py": [
   "0200f21c4297b2c7f0dc53890e1f9711f6b0f44348b05201549dd3ea6b201dc1",
   false
  ],
  "qwen4-stack/slider-character-editor-2026-12-22.py": [
   "ca908aad3d598c0de325d14ab4fedb94dd245ca5766d9d4f3c1fbc76fd2c9cae",
   false
  ],
  "qwen4-stack/slider-character-presets-2026-12-22.py": [
   "f5b59ff5d0718a9e592ca05c610abf368bc4f42fe92de98b574718c360c8fc30",
   false
  ],
  "qwen4-stack/slider-character-state-2026-12-22.py": [
   "cc03cacefe030452935c21bf0ae6220a61a566f3e5dcc0a292f2c41a36b25ad4",
   false
  ],
  "qwen4-stack/slider-expanded-2026-12-22.py": [
   "c8019da2fd01294054678ea8f1ebd7acd369487929b30d827c95dffebede1e74",
   false
  ],
  "qwen4-stack/slider-face-2026-12-22.py": [
   "34ff24c9ee22f1bcbe9650405bb64915dc3773e3e2d8893aa8d0aec4d9cccbc2",
   false
  ],
  "qwen4-stack/slider-face-details-2026-12-22.py": [
   "a9009b093dff5fc3196748a8a823ada301745d7efbe21eeacc753e4fb92ceaea",
   false
  ],
  "qwen4-stack/slider-gape-states-2026-12-22.py": [
   "e67a386f040e8043872ecb42ef2d09147f5262ca1daa06820015f86aec23d8af",
   false
  ],
  "qwen4-stack/slider-health-effects-2026-12-22.py": [
   "1e95ad194a54157e4b13f06bf8e19482c83905bdbc746145204e4addaa78696b",
   false
  ],
  "qwen4-stack/slider-orgasm-state-2026-12-22.py": [
   "183b4eadd1e820c00c1e0f552fa220485a0ac58378466f2aa7920739d5550d12",
   false
  ],
  "qwen4-stack/slider-practice-hands-2026-12-22.py": [
   "5a4c4feb44b9d11ebee8b6e6348ed56b952afe7700391dac27f9c77007a0aedc",
   false
  ],
  "qwen4-stack/slider-pussy-muscle-2026-12-22.py": [
   "111af79b3d18657fc69681296caca3cfafca5227b949909804bbd881a6ca12cd",
   false
  ],
  "qwen4-stack/slider-reference-sequence-2026-12-22.py": [
   "6c880e3dd01c37e7653f6298d70a8e18da5166fbf8369f7d55f63662c0b19675",
   false
  ],
  "qwen4-stack/slider-skin-hair-2026-12-22.py": [
   "ab3bc81d2486de71119995864a6aaaee8a01c94c2ebd0323d491fd6491c1ad59",
   false
  ],
  "qwen4-stack/slider-tag-prefill-2026-12-22.py": [
   "823253e2c60b4fd0662b5e7ccd4e3a575dafd75ea461abfb1b9b1183f3afb485",
   false
  ],
  "qwen4-stack/slider-youth-skin-2026-12-22.py": [
   "edf35174fecec1d6501fd9071469f14b179886f6ac6ff47ca0df2f6a691c6f70",
   false
  ],
  "qwen4-stack/suite-actions.json": [
   "10c5629e6e0268bf49a58e8e6cb755f40446075e80b0d0660b463434c763b96c",
   false
  ],
  "qwen4-stack/suite-api.py": [
   "0e1cb66fa7d48a03fb2f44fbd4d4dff4b7d47507a86e370005e6401c6997ff45",
   false
  ],
  "qwen4-stack/suite-capabilities.json": [
   "b37d0399b4530a94d4dbacbcf40fa16d17f231ade2fd6fae6677524b87d1aa6a",
   false
  ],
  "qwen4-stack/suite-cases.json": [
   "35497d644c321db29d7a023d4478be1e2ecf5397a6079855ba177d45ace00df7",
   false
  ],
  "qwen4-stack/suite-core.py": [
   "bf72f365aea129d5bb86a85aa4f9a106b5e73e9386a1dc5948ca572e92966546",
   false
  ],
  "qwen4-stack/suite-i18n.json": [
   "999f431016a6d9951c14d27ad252be0ec0f7a5dcb2f5e19f33c8dcd9fffb7b29",
   false
  ],
  "qwen4-stack/suite-integration-next-2026-12-22.py": [
   "2885afe1f94fa28c8ba0c2977411c99a0a2e13109ff5a4517eb38debd7a49225",
   false
  ],
  "qwen4-stack/suite-manager-2026-12-22.json": [
   "bd4f51e2793afbdce905749336085414314d38081d79d82cc13a4f7acd6ac700",
   true
  ],
  "qwen4-stack/suite-manager-2026-12-22.py": [
   "0be89e84ca00aa4da822044fd774b67fc3e13eac6e9e55066f455dacda8f549e",
   false
  ],
  "qwen4-stack/suite-mcp.py": [
   "0bdd1ef68c387ad5976ee2d10b639fc805ebf4d61c9b97e670f8d6e395606272",
   false
  ],
  "qwen4-stack/suite-openapi.json": [
   "bc5bf805fa34f27e559c9223a1a61487650ed0d88ce4f1e4c7e1b22c2f4fc750",
   false
  ],
  "qwen4-stack/suite-portable-installer-2026-12-22.py": [
   "778860ae605019324a39f358b0075600fd13bada547b45dbe7926f19fd708445",
   false
  ],
  "qwen4-stack/suite-runtime-actions-2026-12-22.json": [
   "a4af044b6a427b6c08fdf9b0c21e3205d3b0aac0c70d5206d7008e309381b9aa",
   true
  ],
  "qwen4-stack/suite-runtime-integrate-2026-12-22.py": [
   "11a489a84e6eadd4629846f9c478a7b2ddbc8269deee4ed758db31a986b41604",
   false
  ],
  "qwen4-stack/suite-self-maintenance-2026-12-22.py": [
   "10d9ac9bc9e259512366ecef528543a208e7e80d529dcdacf5c19f6385866819",
   false
  ],
  "qwen4-stack/suite-settings.example.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   false
  ],
  "qwen4-stack/suite-settings.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   true
  ],
  "qwen4-stack/suite-structure-2026-12-22.py": [
   "88a30c3c6c1f1aec91584ebbdafaaa5c16d74a43a02ae53b3968b4a134e2bb1e",
   false
  ],
  "qwen4-stack/suite-tree-strategy-2026-12-22.json": [
   "a8064bcc06eb34b5cdbd0e999445d452c4478205c7927c3a770c6f4d3d983197",
   true
  ],
  "qwen4-stack/suite-ui-menus-2026-12-22.py": [
   "f268f86db22ca77c9aeba153c3387e24736911b42f9d8b1955e3c3741cc5e408",
   false
  ],
  "qwen4-stack/suite-ui-next-2026-12-22.py": [
   "b4f22178d6427cf4eae3b32d982d372c28e4fa6f6a1b05e23ea998cfda7a086b",
   false
  ],
  "qwen4-stack/suite_apps.py": [
   "02c06404ac2d368548f61159b38f2aa6f477ccb7a92b56dcc3b176e746664d85",
   false
  ],
  "qwen4-stack/suite_astra.py": [
   "a170dbaa1b9aee17cd36f1d33d1be265cd0cb9141c4e3b99952b56dd1262a3f8",
   false
  ],
  "qwen4-stack/suite_astra_controls.py": [
   "949cd422f3d7d362cd52879a7b63bb4c2e3131c56560793cd471c1b6de0598d9",
   false
  ],
  "qwen4-stack/suite_astra_support.py": [
   "8a7f411e6fc3f32f62b311a669983d3170b036f9d9eb9e70f32bc41c59a58f1c",
   false
  ],
  "qwen4-stack/suite_batch.py": [
   "f163d1ae8cf37275b8195d2584846389d9b43b47364e5bf8cac6b98a52beed0f",
   false
  ],
  "qwen4-stack/suite_bench.py": [
   "bbfa39c66a77562d4962d4d94678b8ac81f4dbdaf85923e63c0595fc8c2178aa",
   false
  ],
  "qwen4-stack/suite_commands.py": [
   "6842d6df01556dce8ebe732519569167dda3a9626f8bd88767ef947fda3f53b3",
   false
  ],
  "qwen4-stack/suite_cpu.py": [
   "018de3302ddf4cccc1e08f37cc51455e70808955fffabfe316cce8c2fef1eed5",
   false
  ],
  "qwen4-stack/suite_daily_report.py": [
   "a5be2209942886d19ec29b67e614113642d01becc5fa15e8a7365e86eacd8105",
   false
  ],
  "qwen4-stack/suite_guard.py": [
   "0e04d63b93a360c2770b46da4f8155aa731ad68947ba693f71e637f6ba54b4e1",
   false
  ],
  "qwen4-stack/suite_handlers.py": [
   "3c9a6daa51b281bead94e5bbe1c2bb52b9892c73cea0d5fa11f4bb563324688f",
   false
  ],
  "qwen4-stack/suite_image_brain.py": [
   "1ae3ba9b35c38ee21f0ddbf6b9f274e8deb43cf424951d17b47e4796176c043a",
   false
  ],
  "qwen4-stack/suite_image_catalog.py": [
   "cf5db1715afdcd08ddacdd155efce2887831f164d91307af9f55059ef53a06f9",
   false
  ],
  "qwen4-stack/suite_image_finish.py": [
   "3d45d911e33e80ae69e067dfb9e9b7ac5ee7f1c2218ec998b33011a033f6e1e0",
   false
  ],
  "qwen4-stack/suite_image_player.py": [
   "2ef6a1106389c79f42d6a69d073b7ce86a31595c1301bd2d22c4bf63a5d6d55c",
   false
  ],
  "qwen4-stack/suite_image_studio.py": [
   "564b31fad64fa57861b294b5ff0e6eca88cd41968e35e48b28c3f09c34c605c4",
   false
  ],
  "qwen4-stack/suite_image_tail.py": [
   "13c7f84d3aa617acfa85ef6bbbef09e7ef65481bc9b8ebf716bdee30e5d7263d",
   false
  ],
  "qwen4-stack/suite_loopback.py": [
   "d8c595d656a84396f42ee2abd644a73d903f26eae58b61efd75875cc68e36b3e",
   false
  ],
  "qwen4-stack/suite_lora_classifier.py": [
   "75764e768c898cca53f6cba4e3638ba66b20319bfa3cec5928c7aba7530591d0",
   false
  ],
  "qwen4-stack/suite_modes.py": [
   "02f5b5129fa394e79b7868991915aa18c4154b80667dff3ac61f87ada1880267",
   false
  ],
  "qwen4-stack/suite_neuralsplice.py": [
   "d5196f6c17f14df3c3b5d83e852bb2a06288eb00686527c83752699d1fd3298a",
   false
  ],
  "qwen4-stack/suite_operations.py": [
   "9e82422ed126cd87f3807eb839e14022f3a384ec933d7e152242cca6409c51f1",
   false
  ],
  "qwen4-stack/suite_profiles.py": [
   "b48810c527700c13779e3809b6d39f2fec123a7ecc71a5d0155004dd2c5369cd",
   false
  ],
  "qwen4-stack/suite_prompt_router.py": [
   "864e821ee86e538d4048243dd0f110b4e42c09d506be4d841ca64725d71819ab",
   false
  ],
  "qwen4-stack/suite_qwen_tasks.py": [
   "7a60778bfe0fc74120b804031980966703ea06f464b4710291ba9cc70c915265",
   false
  ],
  "qwen4-stack/suite_resources.py": [
   "32435b1115b032032c5eedb746cd3f90b836d773d0c118c6d1216c4c22bcf814",
   false
  ],
  "qwen4-stack/suite_review.py": [
   "17e474d0aa37646b8ab1144452a7c05d89ec5306f3e1aeef3df46a17a47f0400",
   false
  ],
  "qwen4-stack/suite_training.py": [
   "4336f76dba2fd0d2a07b128d46fbeebd15e78da97ef64d70b5107cc7c42e09cf",
   false
  ],
  "qwen4-stack/suite_transport.py": [
   "94f536b926e732ce9d1bb278cc893751bae1eff6bb5c5b1876e6a396b7d38182",
   false
  ],
  "qwen4-stack/suite_unsloth_worker.py": [
   "1dfd967bb54ca50cf398fdcdc0b906570b17371a128c434ed11fb5fd6ef15c97",
   false
  ],
  "qwen4-stack/system-assistant-2026-12-22.py": [
   "58c4942f7300bd603e234abeec424f4765bfaec55fa5908b3111bd3418128041",
   false
  ],
  "qwen4-stack/unified-image-pipeline.py": [
   "6636b77a411bc335af9511d23011ea176141110f27ece8f00ccdb361ffb6b291",
   false
  ],
  "qwen4-stack/unsloth-integration-2026-12-22.json": [
   "e5e5cd2a4e7982b999e9cd6a3aed3fa6d6bc94d9c3db73e68b462cdce0c85a4c",
   true
  ],
  "requirements.lock": [
   "b869ca7af54f2c5d14c6b2ff01775cabdab2b9fd715e42f5b72d9b3c3d03d0be",
   false
  ],
  "scripts/runtime_select.py": [
   "f9c6937cb6665aeb0d8b42fe4ca36802417941c99c73ecfc34a13b0815d8cb74",
   false
  ],
  "scripts/ui-lock.json": [
   "6ce8dc5692f459c2cf47e22a4b7fdf2961eb832d69aec8695c241048b11630d2",
   false
  ],
  "suite.py": [
   "3b7e5d76ddcb6fb659ed8d5ea7392b8587788af9dc632b9a7224dbf29336eee7",
   false
  ],
  "suite_locales.json": [
   "cbc8d1c79f62aefbe3c74e5e4972f2c384efceefa83e483a3bbf3d55db8629d5",
   false
  ],
  "suite_matrix.css": [
   "0c59ab3ee38661427bc213b85a97c4fe091a13774e29d2f202f57037d7884499",
   false
  ],
  "suite_matrix.js": [
   "7aba511dcd0745dd60e7653871aef7fff9ae30941c85a8bf08d74101fd15de2a",
   false
  ],
  "suite_matrix.py": [
   "a455cf02405225f837056fd793d5bc1bfedad8bb482db9c772cd4d378527a466",
   false
  ],
  "suite_updates.py": [
   "3eaa661824d4c3692911b1b9d286b06a3a3f6ab0907bd07f6d32547ecffe681b",
   false
  ]
 },
 "1.5.4": {
  "AI-Suite-AnimateDiff-Starting-Image.json": [
   "72afbe6c92ff3c6792f63091970d894e6cb62195f457553d91f370df11feb751",
   true
  ],
  "AI-Suite-CLI.exe": [
   "35bd51da9201a9c32ad6b7b4903e89757de19ceef640b9f7e7ff86ea69657f96",
   false
  ],
  "AI-Suite-Original-7861.py": [
   "7c08664d13218c48c79e128d26bbd831ec46e24b6f5e1b2378706b4d928b75a5",
   false
  ],
  "AI-Suite-WebUI.py": [
   "d81e330acf4688ab9af41915fbcbe35ff665af56380b5784b95bd948c41f3271",
   false
  ],
  "AI-Suite.exe": [
   "e771e058c29d3696843659fd2591eb4a5b55ff3c4e185949fb8695caf44cdc87",
   false
  ],
  "DESKTOP.md": [
   "dab7ada9ea69fa1aa092115d86db381a095cb684d82c00d1f52cfa73cb8b5c2a",
   false
  ],
  "LICENSE": [
   "bf84ac619bf18cae2f0dc914cb4f306aa4c5b7d9fd65b57fdd143d87f9f98f92",
   false
  ],
  "LOCAL-ACTIONS.md": [
   "20d764fb095bab171b7caec92619d4e84d45a67a63a503b1ecbb4bf969d21c69",
   false
  ],
  "NOTICE.md": [
   "6b76fef638b14255ffd964a064ab8ea43e196700cc06feff42de380b72631372",
   false
  ],
  "SECURITY.md": [
   "6b619c3cfdfa889628e195ad4bd40f1eda150bb5e33f7c4418ce487a7f232551",
   false
  ],
  "Start-AI-Suite.ps1": [
   "f2967bc35b8e50ffe1367610e701784c617efcf2cf057f0d7bcf5865acc59cd1",
   false
  ],
  "Start-AI-Suite.py": [
   "972265808526c09e6fac63ddcddeee87174fba1d9664425fcc1c8db56b3f0dc7",
   false
  ],
  "Start-Portable.py": [
   "d031ce8968edcf4dc620e64cfa74fe8d7032db25707c33ef5c128b4e4796bfa3",
   false
  ],
  "Stop-AI-Suite.ps1": [
   "d9c9f9a3244872e44ae5d110080d5d79bbb2546666db754b25e1c43fadfe56ed",
   false
  ],
  "THIRD_PARTY.md": [
   "97b2957924ed1a2a98aba5a4538ef65d9ba4fbd76d4f5dc18f0613532bb1e6b1",
   false
  ],
  "config/pair-models.ini": [
   "660dc0f008d3800ec73f61a91e2540a18670d050682fe106df7f1a99fc7cec56",
   true
  ],
  "model-router/model_router.py": [
   "701a9c5aec46077e5638d1fefdef1b28db2c0f7163ce0efea88f5882661108b5",
   false
  ],
  "model-router/start_router.py": [
   "26c9a98fe480d5aa5312b8da7f56507ed343c20958b59617c8c916349f4c27fb",
   false
  ],
  "models/llm/qwen4-35b-a3b/models-lu.ini": [
   "d88e2a43ce509499542d39761d2fff389c2bfa4b3e636c15d75fe2d81be7b83c",
   true
  ],
  "models/llm/qwen4-35b-a3b/models-omp.ini": [
   "b3ae361e53a5e3dd34d16c49134860678aa1b0d18c24c14921254fe1ef6d8ae9",
   true
  ],
  "models/llm/qwen4-35b-a3b/models.ini": [
   "a0d22a8c4fca558f5c2bef42b159b2049188bea6a82f6b5236c440f0c59149d3",
   true
  ],
  "prepare_cpu.py": [
   "7faf4f30271c5297912b640b864e15d27c7ea8eb990888e424dff2e6d3bfb451",
   false
  ],
  "qwen4-stack/Qwen4Stack.ps1": [
   "56126ee859d3305247d1331fb0726a34e4555beeb057bffed8530d7bce55edf8",
   false
  ],
  "qwen4-stack/anime-character-2026-12-22.py": [
   "d593df745866a84d5de9817e978f31b43102b5c1f56f8cb075a297091e1521c4",
   false
  ],
  "qwen4-stack/archive-search.py": [
   "6bcba06764d6dc1b7eb5ce70da4615ecef0fbc3038b096962b6c540ed4ff89ee",
   false
  ],
  "qwen4-stack/artcraft-integration-2026-12-22.json": [
   "d7d48a17187d4b31f2c0b04fa3c2cbf81173d26453520395009c9a2ce7b7ef1b",
   true
  ],
  "qwen4-stack/asr.py": [
   "7bd71cbf573282e425c1db9cb01f30ed8861bf1ef737c854f0a262bb7d2caf12",
   false
  ],
  "qwen4-stack/blender-integration-2026-12-22.json": [
   "302b5905ce4284abf0b08c4abed8953fc3dcfa3ad8a921de63f4b52775484eac",
   true
  ],
  "qwen4-stack/character-creator-2026-12-22.py": [
   "d4fa7c59bb20dcbefcb223b98d8c07db400edbad129868afcad74d0b2a646cae",
   false
  ],
  "qwen4-stack/character-training-2026-12-22.py": [
   "7e55913a75d2d716c40ed6b0e615ccbb8fc2a3dbafc5e4500641c7b53f2d592f",
   false
  ],
  "qwen4-stack/classify-loras.py": [
   "2e19d241c5508e7137d7fb12799264eee8d02dba5665cfe428e512b7bf4e6f40",
   true
  ],
  "qwen4-stack/code-session-2026-12-22.py": [
   "bf269314dfc7cf24f083002a1fd0c619e6a14a7cabc0e8edece9512d930379c6",
   false
  ],
  "qwen4-stack/comfy-auto-free.py": [
   "9fef1be528b5cf9556045eb9ec7bde8057cdebe19497140fdbaa51fae7094ca5",
   false
  ],
  "qwen4-stack/comfy.py": [
   "3db37422a6800acb1ffa10eb6bb659b5e39fd838a568118d22efe2113f8b73cc",
   false
  ],
  "qwen4-stack/comfyui-improvements-2026-12-22.json": [
   "667f38a0fb13dd389e103b357ca76fe5c2db47466ddce9ebf36c8233f44ac1b5",
   true
  ],
  "qwen4-stack/comfyui-screen-setup-2026-12-22.py": [
   "5a31ce75dbc9117c5185ba959194e95105205daf30439942386b17b372102301",
   false
  ],
  "qwen4-stack/create-suite-shortcuts-2026-12-22.py": [
   "f4b3655b17c87c53cbf1a551d24de75952f9b533756961ee3cab943e35f872e5",
   false
  ],
  "qwen4-stack/daily-report.py": [
   "04e3fc2ae32f2e57a17b45ce2a3b51ec9fed65df0c81974e692e38ca4106c293",
   true
  ],
  "qwen4-stack/feed-prep-2026-12-22.py": [
   "a3957f3c967d4015b46eae8a32e8226eea65ca03b7f2b7a1734b393c15c2b832",
   false
  ],
  "qwen4-stack/feed-presets-2026-12-22.json": [
   "f1caa026e7c412f32fd3db362849ce06b6925ccc66ea4e1943e477332ec6bde0",
   true
  ],
  "qwen4-stack/image-cutout-compose-2026-12-22.py": [
   "063852803fd0c23712dae552c6b430579ab4f8d45f1768276514022f2fecdc24",
   false
  ],
  "qwen4-stack/image-presets.py": [
   "9a7c129e2035b38ca8a6f8210a4114e53ac29be549476ef17ae08b53cc0a85fe",
   false
  ],
  "qwen4-stack/jarvis-automation-workers-2026-12-22.py": [
   "a78221d66d0d94cc4dbfa9c5a134cd7de913838687b415a2a0fc2953df5b4867",
   false
  ],
  "qwen4-stack/jarvis-system-2026-12-22.json": [
   "dc817062d7e7e2077084b1c50f94263024d5b0ba83b2e3d0988da66b965d2210",
   true
  ],
  "qwen4-stack/jarvis-system-2026-12-22.py": [
   "2465279476551461db3cce87aa402ddf91a9b4d080f0a239ee1159b624b538d8",
   false
  ],
  "qwen4-stack/lfm3_router.py": [
   "4c7d5ca8e80cd2938cba989db3deed609560e7f0d78d52015d75b2d0328e9c9c",
   false
  ],
  "qwen4-stack/media-studio-2026-12-22.py": [
   "dd9dd286418e008babae90c7ee015a1119e83407a2bf6d9c079d281931640eaf",
   false
  ],
  "qwen4-stack/model-knowledge.py": [
   "5737482a29545079c60df73b515994f858a050b88cd9c6bbdf94ff29714a0139",
   false
  ],
  "qwen4-stack/model-loader.py": [
   "b70fc21a39fd3eff524cafb3ecb37ee7b1b19dc4b04e1ac3ba797c11cb4c63be",
   false
  ],
  "qwen4-stack/model-maintenance.py": [
   "ff6cff8788a46d1d6c525385ef446bf1565000e241e25b5070d9197136cb041d",
   false
  ],
  "qwen4-stack/model-registry.py": [
   "959674a2ea380da672b7ecd5c80f99315473f0b2e08b6ece96c9cc87bfc3a6bc",
   false
  ],
  "qwen4-stack/objects-catalog-2026-12-22.py": [
   "e508cad160e11abb9f866cc950b861eb2ff35bd5451bf90aafac8f693d15b295",
   false
  ],
  "qwen4-stack/orchestrator-spec.yml": [
   "021e097e3e88c7904e96814900fa7b4c269d522c671596ee0897491d14c81f28",
   true
  ],
  "qwen4-stack/orchestrator.py": [
   "3505c916a44092e2f22dff54fd10ab6fd40fcb15e00b2c8a5c6c0ea4c5463026",
   false
  ],
  "qwen4-stack/planned-workers-2026-12-22.py": [
   "8cc26f137240c48981f3f0332376d3d4da379a5df185fbc7649e474482a1fb22",
   false
  ],
  "qwen4-stack/prefill-modules-2026-12-22.py": [
   "434ded2fcba12826a143091a8d978b4843271936c6a6d7d1ca4b453b885a6697",
   false
  ],
  "qwen4-stack/prefill-objects-2026-12-22.py": [
   "544099865c442e3a55ca4b7a5da79094942ca0897b69eb78fefb36925aeffa28",
   false
  ],
  "qwen4-stack/preset-registry-2026-12-22.json": [
   "2a82b747315054f3e63f7d6d75cdd4dc188736b744dc6ca8c43cdf2c2ed268c1",
   true
  ],
  "qwen4-stack/preset-system-2026-12-22.py": [
   "f974638d55b46749686b61d87161389ee98d32aa26ef1e15552a924d675bebbe",
   false
  ],
  "qwen4-stack/program-registry.json": [
   "75f8ffbac430741870506ba086db616d25bbb6763993987536358429378c797a",
   true
  ],
  "qwen4-stack/prompt-age-rules-2026-12-22.py": [
   "78fd723bafe7096d8400df54c03fa06b7342caef1163333aa324dc473a74304e",
   false
  ],
  "qwen4-stack/prompt-language-complex-2026-12-22.py": [
   "b73a44d881bd1d70cc2c1a76bc88b52d5539fc55999eef40105ecc7e167bf991",
   false
  ],
  "qwen4-stack/prompt-synonym-reinforcement-2026-12-22.py": [
   "0a53c38edb35bc49c6bd440a46e100ee6aeb95613f217a1c154dcfec12195a25",
   false
  ],
  "qwen4-stack/prompt-synonyms-expanded-2026-12-22.py": [
   "97eda09ff4f21da5d10fedf96527dd55dbafc8f8fc270d779fd66bd80118b46d",
   false
  ],
  "qwen4-stack/slider-anatomy-details-2026-12-22.py": [
   "af0db73e6e90238282be4dff3af3c914acec383d5ce9bed8daad16cbe456f55b",
   false
  ],
  "qwen4-stack/slider-body-fat-2026-12-22.py": [
   "0200f21c4297b2c7f0dc53890e1f9711f6b0f44348b05201549dd3ea6b201dc1",
   false
  ],
  "qwen4-stack/slider-character-editor-2026-12-22.py": [
   "ca908aad3d598c0de325d14ab4fedb94dd245ca5766d9d4f3c1fbc76fd2c9cae",
   false
  ],
  "qwen4-stack/slider-character-presets-2026-12-22.py": [
   "f5b59ff5d0718a9e592ca05c610abf368bc4f42fe92de98b574718c360c8fc30",
   false
  ],
  "qwen4-stack/slider-character-state-2026-12-22.py": [
   "cc03cacefe030452935c21bf0ae6220a61a566f3e5dcc0a292f2c41a36b25ad4",
   false
  ],
  "qwen4-stack/slider-expanded-2026-12-22.py": [
   "c8019da2fd01294054678ea8f1ebd7acd369487929b30d827c95dffebede1e74",
   false
  ],
  "qwen4-stack/slider-face-2026-12-22.py": [
   "34ff24c9ee22f1bcbe9650405bb64915dc3773e3e2d8893aa8d0aec4d9cccbc2",
   false
  ],
  "qwen4-stack/slider-face-details-2026-12-22.py": [
   "a9009b093dff5fc3196748a8a823ada301745d7efbe21eeacc753e4fb92ceaea",
   false
  ],
  "qwen4-stack/slider-gape-states-2026-12-22.py": [
   "e67a386f040e8043872ecb42ef2d09147f5262ca1daa06820015f86aec23d8af",
   false
  ],
  "qwen4-stack/slider-health-effects-2026-12-22.py": [
   "1e95ad194a54157e4b13f06bf8e19482c83905bdbc746145204e4addaa78696b",
   false
  ],
  "qwen4-stack/slider-orgasm-state-2026-12-22.py": [
   "183b4eadd1e820c00c1e0f552fa220485a0ac58378466f2aa7920739d5550d12",
   false
  ],
  "qwen4-stack/slider-practice-hands-2026-12-22.py": [
   "5a4c4feb44b9d11ebee8b6e6348ed56b952afe7700391dac27f9c77007a0aedc",
   false
  ],
  "qwen4-stack/slider-pussy-muscle-2026-12-22.py": [
   "111af79b3d18657fc69681296caca3cfafca5227b949909804bbd881a6ca12cd",
   false
  ],
  "qwen4-stack/slider-reference-sequence-2026-12-22.py": [
   "6c880e3dd01c37e7653f6298d70a8e18da5166fbf8369f7d55f63662c0b19675",
   false
  ],
  "qwen4-stack/slider-skin-hair-2026-12-22.py": [
   "ab3bc81d2486de71119995864a6aaaee8a01c94c2ebd0323d491fd6491c1ad59",
   false
  ],
  "qwen4-stack/slider-tag-prefill-2026-12-22.py": [
   "823253e2c60b4fd0662b5e7ccd4e3a575dafd75ea461abfb1b9b1183f3afb485",
   false
  ],
  "qwen4-stack/slider-youth-skin-2026-12-22.py": [
   "edf35174fecec1d6501fd9071469f14b179886f6ac6ff47ca0df2f6a691c6f70",
   false
  ],
  "qwen4-stack/suite-actions.json": [
   "10c5629e6e0268bf49a58e8e6cb755f40446075e80b0d0660b463434c763b96c",
   false
  ],
  "qwen4-stack/suite-api.py": [
   "0e1cb66fa7d48a03fb2f44fbd4d4dff4b7d47507a86e370005e6401c6997ff45",
   false
  ],
  "qwen4-stack/suite-capabilities.json": [
   "9a01ccf4a25259048a2d7db6f65131c0bc3feba7c8af9fe0eb41c75be5a2fc35",
   false
  ],
  "qwen4-stack/suite-cases.json": [
   "35497d644c321db29d7a023d4478be1e2ecf5397a6079855ba177d45ace00df7",
   false
  ],
  "qwen4-stack/suite-core.py": [
   "0493e4b5bc9f6b1c42e7dbf2a83601049e000ff508c804455c05bf5a97a9575c",
   false
  ],
  "qwen4-stack/suite-i18n.json": [
   "999f431016a6d9951c14d27ad252be0ec0f7a5dcb2f5e19f33c8dcd9fffb7b29",
   false
  ],
  "qwen4-stack/suite-integration-next-2026-12-22.py": [
   "2885afe1f94fa28c8ba0c2977411c99a0a2e13109ff5a4517eb38debd7a49225",
   false
  ],
  "qwen4-stack/suite-manager-2026-12-22.json": [
   "bd4f51e2793afbdce905749336085414314d38081d79d82cc13a4f7acd6ac700",
   true
  ],
  "qwen4-stack/suite-manager-2026-12-22.py": [
   "0be89e84ca00aa4da822044fd774b67fc3e13eac6e9e55066f455dacda8f549e",
   false
  ],
  "qwen4-stack/suite-mcp.py": [
   "0bdd1ef68c387ad5976ee2d10b639fc805ebf4d61c9b97e670f8d6e395606272",
   false
  ],
  "qwen4-stack/suite-openapi.json": [
   "6a02fa2eeccea790e45f36aa58e2e3bc6a495ad49988cd3e414e1549f49a53d5",
   false
  ],
  "qwen4-stack/suite-portable-installer-2026-12-22.py": [
   "778860ae605019324a39f358b0075600fd13bada547b45dbe7926f19fd708445",
   false
  ],
  "qwen4-stack/suite-runtime-actions-2026-12-22.json": [
   "a4af044b6a427b6c08fdf9b0c21e3205d3b0aac0c70d5206d7008e309381b9aa",
   true
  ],
  "qwen4-stack/suite-runtime-integrate-2026-12-22.py": [
   "11a489a84e6eadd4629846f9c478a7b2ddbc8269deee4ed758db31a986b41604",
   false
  ],
  "qwen4-stack/suite-self-maintenance-2026-12-22.py": [
   "10d9ac9bc9e259512366ecef528543a208e7e80d529dcdacf5c19f6385866819",
   false
  ],
  "qwen4-stack/suite-settings.example.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   false
  ],
  "qwen4-stack/suite-settings.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   true
  ],
  "qwen4-stack/suite-structure-2026-12-22.py": [
   "88a30c3c6c1f1aec91584ebbdafaaa5c16d74a43a02ae53b3968b4a134e2bb1e",
   false
  ],
  "qwen4-stack/suite-tree-strategy-2026-12-22.json": [
   "a8064bcc06eb34b5cdbd0e999445d452c4478205c7927c3a770c6f4d3d983197",
   true
  ],
  "qwen4-stack/suite-ui-menus-2026-12-22.py": [
   "f268f86db22ca77c9aeba153c3387e24736911b42f9d8b1955e3c3741cc5e408",
   false
  ],
  "qwen4-stack/suite-ui-next-2026-12-22.py": [
   "b4f22178d6427cf4eae3b32d982d372c28e4fa6f6a1b05e23ea998cfda7a086b",
   false
  ],
  "qwen4-stack/suite_apps.py": [
   "e923dc900c0178a23799537f5f16b578c9bd24af6300f8a0532974631f0f34c6",
   false
  ],
  "qwen4-stack/suite_astra.py": [
   "a170dbaa1b9aee17cd36f1d33d1be265cd0cb9141c4e3b99952b56dd1262a3f8",
   false
  ],
  "qwen4-stack/suite_astra_controls.py": [
   "949cd422f3d7d362cd52879a7b63bb4c2e3131c56560793cd471c1b6de0598d9",
   false
  ],
  "qwen4-stack/suite_astra_support.py": [
   "8a7f411e6fc3f32f62b311a669983d3170b036f9d9eb9e70f32bc41c59a58f1c",
   false
  ],
  "qwen4-stack/suite_batch.py": [
   "f163d1ae8cf37275b8195d2584846389d9b43b47364e5bf8cac6b98a52beed0f",
   false
  ],
  "qwen4-stack/suite_bench.py": [
   "bbfa39c66a77562d4962d4d94678b8ac81f4dbdaf85923e63c0595fc8c2178aa",
   false
  ],
  "qwen4-stack/suite_commands.py": [
   "6842d6df01556dce8ebe732519569167dda3a9626f8bd88767ef947fda3f53b3",
   false
  ],
  "qwen4-stack/suite_cpu.py": [
   "018de3302ddf4cccc1e08f37cc51455e70808955fffabfe316cce8c2fef1eed5",
   false
  ],
  "qwen4-stack/suite_daily_report.py": [
   "a5be2209942886d19ec29b67e614113642d01becc5fa15e8a7365e86eacd8105",
   false
  ],
  "qwen4-stack/suite_guard.py": [
   "0e04d63b93a360c2770b46da4f8155aa731ad68947ba693f71e637f6ba54b4e1",
   false
  ],
  "qwen4-stack/suite_handlers.py": [
   "3c9a6daa51b281bead94e5bbe1c2bb52b9892c73cea0d5fa11f4bb563324688f",
   false
  ],
  "qwen4-stack/suite_image_brain.py": [
   "1ae3ba9b35c38ee21f0ddbf6b9f274e8deb43cf424951d17b47e4796176c043a",
   false
  ],
  "qwen4-stack/suite_image_catalog.py": [
   "cf5db1715afdcd08ddacdd155efce2887831f164d91307af9f55059ef53a06f9",
   false
  ],
  "qwen4-stack/suite_image_finish.py": [
   "3d45d911e33e80ae69e067dfb9e9b7ac5ee7f1c2218ec998b33011a033f6e1e0",
   false
  ],
  "qwen4-stack/suite_image_player.py": [
   "2ef6a1106389c79f42d6a69d073b7ce86a31595c1301bd2d22c4bf63a5d6d55c",
   false
  ],
  "qwen4-stack/suite_image_studio.py": [
   "564b31fad64fa57861b294b5ff0e6eca88cd41968e35e48b28c3f09c34c605c4",
   false
  ],
  "qwen4-stack/suite_image_tail.py": [
   "13c7f84d3aa617acfa85ef6bbbef09e7ef65481bc9b8ebf716bdee30e5d7263d",
   false
  ],
  "qwen4-stack/suite_loopback.py": [
   "d8c595d656a84396f42ee2abd644a73d903f26eae58b61efd75875cc68e36b3e",
   false
  ],
  "qwen4-stack/suite_lora_classifier.py": [
   "75764e768c898cca53f6cba4e3638ba66b20319bfa3cec5928c7aba7530591d0",
   false
  ],
  "qwen4-stack/suite_modes.py": [
   "02f5b5129fa394e79b7868991915aa18c4154b80667dff3ac61f87ada1880267",
   false
  ],
  "qwen4-stack/suite_neuralsplice.py": [
   "d5196f6c17f14df3c3b5d83e852bb2a06288eb00686527c83752699d1fd3298a",
   false
  ],
  "qwen4-stack/suite_operations.py": [
   "9e82422ed126cd87f3807eb839e14022f3a384ec933d7e152242cca6409c51f1",
   false
  ],
  "qwen4-stack/suite_profiles.py": [
   "b48810c527700c13779e3809b6d39f2fec123a7ecc71a5d0155004dd2c5369cd",
   false
  ],
  "qwen4-stack/suite_prompt_router.py": [
   "864e821ee86e538d4048243dd0f110b4e42c09d506be4d841ca64725d71819ab",
   false
  ],
  "qwen4-stack/suite_qwen_tasks.py": [
   "7a60778bfe0fc74120b804031980966703ea06f464b4710291ba9cc70c915265",
   false
  ],
  "qwen4-stack/suite_resources.py": [
   "32435b1115b032032c5eedb746cd3f90b836d773d0c118c6d1216c4c22bcf814",
   false
  ],
  "qwen4-stack/suite_review.py": [
   "17e474d0aa37646b8ab1144452a7c05d89ec5306f3e1aeef3df46a17a47f0400",
   false
  ],
  "qwen4-stack/suite_training.py": [
   "9206dc6677b2d088c6935ec7f16754424f93fd19c4655f8254b53240cec12ea4",
   false
  ],
  "qwen4-stack/suite_transport.py": [
   "94f536b926e732ce9d1bb278cc893751bae1eff6bb5c5b1876e6a396b7d38182",
   false
  ],
  "qwen4-stack/suite_unsloth_worker.py": [
   "1dfd967bb54ca50cf398fdcdc0b906570b17371a128c434ed11fb5fd6ef15c97",
   false
  ],
  "qwen4-stack/system-assistant-2026-12-22.py": [
   "58c4942f7300bd603e234abeec424f4765bfaec55fa5908b3111bd3418128041",
   false
  ],
  "qwen4-stack/unified-image-pipeline.py": [
   "6636b77a411bc335af9511d23011ea176141110f27ece8f00ccdb361ffb6b291",
   false
  ],
  "qwen4-stack/unsloth-integration-2026-12-22.json": [
   "e5e5cd2a4e7982b999e9cd6a3aed3fa6d6bc94d9c3db73e68b462cdce0c85a4c",
   true
  ],
  "requirements.lock": [
   "b869ca7af54f2c5d14c6b2ff01775cabdab2b9fd715e42f5b72d9b3c3d03d0be",
   false
  ],
  "scripts/role_guard.py": [
   "70d16ed359bc2b21a00dc30dbe7c6616cf5abb14ad6567be8eda89c84fd943f8",
   false
  ],
  "scripts/runtime_select.py": [
   "9c6b7a1cca3781aba51f3a0fecfa0a965706b208c503070f0dbb565e3fb3244d",
   false
  ],
  "scripts/ui-lock.json": [
   "6ce8dc5692f459c2cf47e22a4b7fdf2961eb832d69aec8695c241048b11630d2",
   false
  ],
  "suite.py": [
   "3b7e5d76ddcb6fb659ed8d5ea7392b8587788af9dc632b9a7224dbf29336eee7",
   false
  ],
  "suite_locales.json": [
   "cbc8d1c79f62aefbe3c74e5e4972f2c384efceefa83e483a3bbf3d55db8629d5",
   false
  ],
  "suite_matrix.css": [
   "0c59ab3ee38661427bc213b85a97c4fe091a13774e29d2f202f57037d7884499",
   false
  ],
  "suite_matrix.js": [
   "7aba511dcd0745dd60e7653871aef7fff9ae30941c85a8bf08d74101fd15de2a",
   false
  ],
  "suite_matrix.py": [
   "a455cf02405225f837056fd793d5bc1bfedad8bb482db9c772cd4d378527a466",
   false
  ],
  "suite_updates.py": [
   "39aa591cb8ad7dee95440a3e5dc743a4090d500df18f9dfd44f9b0058be6b83b",
   false
  ]
 },
 "1.5.5": {
  "AI-Suite-AnimateDiff-Starting-Image.json": [
   "72afbe6c92ff3c6792f63091970d894e6cb62195f457553d91f370df11feb751",
   true
  ],
  "AI-Suite-CLI.exe": [
   "60d1184793f1d748ac8e5bd445cca7a16a28e6c80422d5c7672e9050ff41d95f",
   false
  ],
  "AI-Suite-Original-7861.py": [
   "b183f5e415df1d37db8a7eb3642f5f601afaa85c3f4c459a0d60280067ecd7ac",
   false
  ],
  "AI-Suite-WebUI.py": [
   "d81e330acf4688ab9af41915fbcbe35ff665af56380b5784b95bd948c41f3271",
   false
  ],
  "AI-Suite.exe": [
   "a53d818dc93a1a5a53b5710622b955f582e75770a4feb3897a718edb0cef8ba7",
   false
  ],
  "DESKTOP.md": [
   "dab7ada9ea69fa1aa092115d86db381a095cb684d82c00d1f52cfa73cb8b5c2a",
   false
  ],
  "LICENSE": [
   "bf84ac619bf18cae2f0dc914cb4f306aa4c5b7d9fd65b57fdd143d87f9f98f92",
   false
  ],
  "LOCAL-ACTIONS.md": [
   "20d764fb095bab171b7caec92619d4e84d45a67a63a503b1ecbb4bf969d21c69",
   false
  ],
  "NOTICE.md": [
   "6b76fef638b14255ffd964a064ab8ea43e196700cc06feff42de380b72631372",
   false
  ],
  "SECURITY.md": [
   "6b619c3cfdfa889628e195ad4bd40f1eda150bb5e33f7c4418ce487a7f232551",
   false
  ],
  "Start-AI-Suite.ps1": [
   "f2967bc35b8e50ffe1367610e701784c617efcf2cf057f0d7bcf5865acc59cd1",
   false
  ],
  "Start-AI-Suite.py": [
   "972265808526c09e6fac63ddcddeee87174fba1d9664425fcc1c8db56b3f0dc7",
   false
  ],
  "Start-Portable.py": [
   "d031ce8968edcf4dc620e64cfa74fe8d7032db25707c33ef5c128b4e4796bfa3",
   false
  ],
  "Stop-AI-Suite.ps1": [
   "d9c9f9a3244872e44ae5d110080d5d79bbb2546666db754b25e1c43fadfe56ed",
   false
  ],
  "THIRD_PARTY.md": [
   "97b2957924ed1a2a98aba5a4538ef65d9ba4fbd76d4f5dc18f0613532bb1e6b1",
   false
  ],
  "config/pair-models.ini": [
   "660dc0f008d3800ec73f61a91e2540a18670d050682fe106df7f1a99fc7cec56",
   true
  ],
  "model-router/model_router.py": [
   "701a9c5aec46077e5638d1fefdef1b28db2c0f7163ce0efea88f5882661108b5",
   false
  ],
  "model-router/start_router.py": [
   "26c9a98fe480d5aa5312b8da7f56507ed343c20958b59617c8c916349f4c27fb",
   false
  ],
  "models/llm/qwen4-35b-a3b/models-lu.ini": [
   "d88e2a43ce509499542d39761d2fff389c2bfa4b3e636c15d75fe2d81be7b83c",
   true
  ],
  "models/llm/qwen4-35b-a3b/models-omp.ini": [
   "b3ae361e53a5e3dd34d16c49134860678aa1b0d18c24c14921254fe1ef6d8ae9",
   true
  ],
  "models/llm/qwen4-35b-a3b/models.ini": [
   "a0d22a8c4fca558f5c2bef42b159b2049188bea6a82f6b5236c440f0c59149d3",
   true
  ],
  "prepare_cpu.py": [
   "7faf4f30271c5297912b640b864e15d27c7ea8eb990888e424dff2e6d3bfb451",
   false
  ],
  "qwen4-stack/Qwen4Stack.ps1": [
   "56126ee859d3305247d1331fb0726a34e4555beeb057bffed8530d7bce55edf8",
   false
  ],
  "qwen4-stack/anime-character-2026-12-22.py": [
   "d593df745866a84d5de9817e978f31b43102b5c1f56f8cb075a297091e1521c4",
   false
  ],
  "qwen4-stack/archive-search.py": [
   "6bcba06764d6dc1b7eb5ce70da4615ecef0fbc3038b096962b6c540ed4ff89ee",
   false
  ],
  "qwen4-stack/artcraft-integration-2026-12-22.json": [
   "d7d48a17187d4b31f2c0b04fa3c2cbf81173d26453520395009c9a2ce7b7ef1b",
   true
  ],
  "qwen4-stack/asr.py": [
   "7bd71cbf573282e425c1db9cb01f30ed8861bf1ef737c854f0a262bb7d2caf12",
   false
  ],
  "qwen4-stack/blender-integration-2026-12-22.json": [
   "302b5905ce4284abf0b08c4abed8953fc3dcfa3ad8a921de63f4b52775484eac",
   true
  ],
  "qwen4-stack/character-creator-2026-12-22.py": [
   "d4fa7c59bb20dcbefcb223b98d8c07db400edbad129868afcad74d0b2a646cae",
   false
  ],
  "qwen4-stack/character-training-2026-12-22.py": [
   "7e55913a75d2d716c40ed6b0e615ccbb8fc2a3dbafc5e4500641c7b53f2d592f",
   false
  ],
  "qwen4-stack/classify-loras.py": [
   "2e19d241c5508e7137d7fb12799264eee8d02dba5665cfe428e512b7bf4e6f40",
   true
  ],
  "qwen4-stack/code-session-2026-12-22.py": [
   "bf269314dfc7cf24f083002a1fd0c619e6a14a7cabc0e8edece9512d930379c6",
   false
  ],
  "qwen4-stack/comfy-auto-free.py": [
   "9fef1be528b5cf9556045eb9ec7bde8057cdebe19497140fdbaa51fae7094ca5",
   false
  ],
  "qwen4-stack/comfy.py": [
   "3db37422a6800acb1ffa10eb6bb659b5e39fd838a568118d22efe2113f8b73cc",
   false
  ],
  "qwen4-stack/comfyui-improvements-2026-12-22.json": [
   "667f38a0fb13dd389e103b357ca76fe5c2db47466ddce9ebf36c8233f44ac1b5",
   true
  ],
  "qwen4-stack/comfyui-screen-setup-2026-12-22.py": [
   "5a31ce75dbc9117c5185ba959194e95105205daf30439942386b17b372102301",
   false
  ],
  "qwen4-stack/create-suite-shortcuts-2026-12-22.py": [
   "a10e6a71f479b445050ee2e3768b6b40e8a2b8665cd8731cc267fcc88bdaade4",
   false
  ],
  "qwen4-stack/daily-report.py": [
   "04e3fc2ae32f2e57a17b45ce2a3b51ec9fed65df0c81974e692e38ca4106c293",
   true
  ],
  "qwen4-stack/feed-prep-2026-12-22.py": [
   "a3957f3c967d4015b46eae8a32e8226eea65ca03b7f2b7a1734b393c15c2b832",
   false
  ],
  "qwen4-stack/feed-presets-2026-12-22.json": [
   "f1caa026e7c412f32fd3db362849ce06b6925ccc66ea4e1943e477332ec6bde0",
   true
  ],
  "qwen4-stack/image-cutout-compose-2026-12-22.py": [
   "063852803fd0c23712dae552c6b430579ab4f8d45f1768276514022f2fecdc24",
   false
  ],
  "qwen4-stack/image-presets.py": [
   "9a7c129e2035b38ca8a6f8210a4114e53ac29be549476ef17ae08b53cc0a85fe",
   false
  ],
  "qwen4-stack/jarvis-automation-workers-2026-12-22.py": [
   "a78221d66d0d94cc4dbfa9c5a134cd7de913838687b415a2a0fc2953df5b4867",
   false
  ],
  "qwen4-stack/jarvis-system-2026-12-22.json": [
   "dc817062d7e7e2077084b1c50f94263024d5b0ba83b2e3d0988da66b965d2210",
   true
  ],
  "qwen4-stack/jarvis-system-2026-12-22.py": [
   "2465279476551461db3cce87aa402ddf91a9b4d080f0a239ee1159b624b538d8",
   false
  ],
  "qwen4-stack/lfm3_router.py": [
   "4c7d5ca8e80cd2938cba989db3deed609560e7f0d78d52015d75b2d0328e9c9c",
   false
  ],
  "qwen4-stack/media-studio-2026-12-22.py": [
   "dd9dd286418e008babae90c7ee015a1119e83407a2bf6d9c079d281931640eaf",
   false
  ],
  "qwen4-stack/model-knowledge.py": [
   "5737482a29545079c60df73b515994f858a050b88cd9c6bbdf94ff29714a0139",
   false
  ],
  "qwen4-stack/model-loader.py": [
   "b70fc21a39fd3eff524cafb3ecb37ee7b1b19dc4b04e1ac3ba797c11cb4c63be",
   false
  ],
  "qwen4-stack/model-maintenance.py": [
   "ff6cff8788a46d1d6c525385ef446bf1565000e241e25b5070d9197136cb041d",
   false
  ],
  "qwen4-stack/model-registry.py": [
   "959674a2ea380da672b7ecd5c80f99315473f0b2e08b6ece96c9cc87bfc3a6bc",
   false
  ],
  "qwen4-stack/objects-catalog-2026-12-22.py": [
   "e508cad160e11abb9f866cc950b861eb2ff35bd5451bf90aafac8f693d15b295",
   false
  ],
  "qwen4-stack/orchestrator-spec.yml": [
   "021e097e3e88c7904e96814900fa7b4c269d522c671596ee0897491d14c81f28",
   true
  ],
  "qwen4-stack/orchestrator.py": [
   "3505c916a44092e2f22dff54fd10ab6fd40fcb15e00b2c8a5c6c0ea4c5463026",
   false
  ],
  "qwen4-stack/planned-workers-2026-12-22.py": [
   "8cc26f137240c48981f3f0332376d3d4da379a5df185fbc7649e474482a1fb22",
   false
  ],
  "qwen4-stack/prefill-modules-2026-12-22.py": [
   "434ded2fcba12826a143091a8d978b4843271936c6a6d7d1ca4b453b885a6697",
   false
  ],
  "qwen4-stack/prefill-objects-2026-12-22.py": [
   "544099865c442e3a55ca4b7a5da79094942ca0897b69eb78fefb36925aeffa28",
   false
  ],
  "qwen4-stack/preset-registry-2026-12-22.json": [
   "2a82b747315054f3e63f7d6d75cdd4dc188736b744dc6ca8c43cdf2c2ed268c1",
   true
  ],
  "qwen4-stack/preset-system-2026-12-22.py": [
   "f974638d55b46749686b61d87161389ee98d32aa26ef1e15552a924d675bebbe",
   false
  ],
  "qwen4-stack/program-registry.json": [
   "75f8ffbac430741870506ba086db616d25bbb6763993987536358429378c797a",
   true
  ],
  "qwen4-stack/prompt-age-rules-2026-12-22.py": [
   "78fd723bafe7096d8400df54c03fa06b7342caef1163333aa324dc473a74304e",
   false
  ],
  "qwen4-stack/prompt-language-complex-2026-12-22.py": [
   "b73a44d881bd1d70cc2c1a76bc88b52d5539fc55999eef40105ecc7e167bf991",
   false
  ],
  "qwen4-stack/prompt-synonym-reinforcement-2026-12-22.py": [
   "0a53c38edb35bc49c6bd440a46e100ee6aeb95613f217a1c154dcfec12195a25",
   false
  ],
  "qwen4-stack/prompt-synonyms-expanded-2026-12-22.py": [
   "97eda09ff4f21da5d10fedf96527dd55dbafc8f8fc270d779fd66bd80118b46d",
   false
  ],
  "qwen4-stack/slider-anatomy-details-2026-12-22.py": [
   "af0db73e6e90238282be4dff3af3c914acec383d5ce9bed8daad16cbe456f55b",
   false
  ],
  "qwen4-stack/slider-body-fat-2026-12-22.py": [
   "0200f21c4297b2c7f0dc53890e1f9711f6b0f44348b05201549dd3ea6b201dc1",
   false
  ],
  "qwen4-stack/slider-character-editor-2026-12-22.py": [
   "ca908aad3d598c0de325d14ab4fedb94dd245ca5766d9d4f3c1fbc76fd2c9cae",
   false
  ],
  "qwen4-stack/slider-character-presets-2026-12-22.py": [
   "f5b59ff5d0718a9e592ca05c610abf368bc4f42fe92de98b574718c360c8fc30",
   false
  ],
  "qwen4-stack/slider-character-state-2026-12-22.py": [
   "cc03cacefe030452935c21bf0ae6220a61a566f3e5dcc0a292f2c41a36b25ad4",
   false
  ],
  "qwen4-stack/slider-expanded-2026-12-22.py": [
   "c8019da2fd01294054678ea8f1ebd7acd369487929b30d827c95dffebede1e74",
   false
  ],
  "qwen4-stack/slider-face-2026-12-22.py": [
   "34ff24c9ee22f1bcbe9650405bb64915dc3773e3e2d8893aa8d0aec4d9cccbc2",
   false
  ],
  "qwen4-stack/slider-face-details-2026-12-22.py": [
   "a9009b093dff5fc3196748a8a823ada301745d7efbe21eeacc753e4fb92ceaea",
   false
  ],
  "qwen4-stack/slider-gape-states-2026-12-22.py": [
   "e67a386f040e8043872ecb42ef2d09147f5262ca1daa06820015f86aec23d8af",
   false
  ],
  "qwen4-stack/slider-health-effects-2026-12-22.py": [
   "1e95ad194a54157e4b13f06bf8e19482c83905bdbc746145204e4addaa78696b",
   false
  ],
  "qwen4-stack/slider-orgasm-state-2026-12-22.py": [
   "183b4eadd1e820c00c1e0f552fa220485a0ac58378466f2aa7920739d5550d12",
   false
  ],
  "qwen4-stack/slider-practice-hands-2026-12-22.py": [
   "5a4c4feb44b9d11ebee8b6e6348ed56b952afe7700391dac27f9c77007a0aedc",
   false
  ],
  "qwen4-stack/slider-pussy-muscle-2026-12-22.py": [
   "111af79b3d18657fc69681296caca3cfafca5227b949909804bbd881a6ca12cd",
   false
  ],
  "qwen4-stack/slider-reference-sequence-2026-12-22.py": [
   "6c880e3dd01c37e7653f6298d70a8e18da5166fbf8369f7d55f63662c0b19675",
   false
  ],
  "qwen4-stack/slider-skin-hair-2026-12-22.py": [
   "ab3bc81d2486de71119995864a6aaaee8a01c94c2ebd0323d491fd6491c1ad59",
   false
  ],
  "qwen4-stack/slider-tag-prefill-2026-12-22.py": [
   "823253e2c60b4fd0662b5e7ccd4e3a575dafd75ea461abfb1b9b1183f3afb485",
   false
  ],
  "qwen4-stack/slider-youth-skin-2026-12-22.py": [
   "edf35174fecec1d6501fd9071469f14b179886f6ac6ff47ca0df2f6a691c6f70",
   false
  ],
  "qwen4-stack/suite-actions.json": [
   "10c5629e6e0268bf49a58e8e6cb755f40446075e80b0d0660b463434c763b96c",
   false
  ],
  "qwen4-stack/suite-api.py": [
   "0e1cb66fa7d48a03fb2f44fbd4d4dff4b7d47507a86e370005e6401c6997ff45",
   false
  ],
  "qwen4-stack/suite-capabilities.json": [
   "706224b633ad1b8fc5c18e8090161840be97d26a0b449d999fb4ec8e9c82de16",
   false
  ],
  "qwen4-stack/suite-cases.json": [
   "35497d644c321db29d7a023d4478be1e2ecf5397a6079855ba177d45ace00df7",
   false
  ],
  "qwen4-stack/suite-core.py": [
   "9c0f570a593c37e253f1b0109b6c53c854dd0db410a36d699998d94c82108194",
   false
  ],
  "qwen4-stack/suite-i18n.json": [
   "999f431016a6d9951c14d27ad252be0ec0f7a5dcb2f5e19f33c8dcd9fffb7b29",
   false
  ],
  "qwen4-stack/suite-integration-next-2026-12-22.py": [
   "2885afe1f94fa28c8ba0c2977411c99a0a2e13109ff5a4517eb38debd7a49225",
   false
  ],
  "qwen4-stack/suite-manager-2026-12-22.json": [
   "bd4f51e2793afbdce905749336085414314d38081d79d82cc13a4f7acd6ac700",
   true
  ],
  "qwen4-stack/suite-manager-2026-12-22.py": [
   "0be89e84ca00aa4da822044fd774b67fc3e13eac6e9e55066f455dacda8f549e",
   false
  ],
  "qwen4-stack/suite-mcp.py": [
   "0bdd1ef68c387ad5976ee2d10b639fc805ebf4d61c9b97e670f8d6e395606272",
   false
  ],
  "qwen4-stack/suite-openapi.json": [
   "f45af55245518210329f4881808824024d9db145126fd3ec2318ec9ce59f8cc6",
   false
  ],
  "qwen4-stack/suite-portable-installer-2026-12-22.py": [
   "778860ae605019324a39f358b0075600fd13bada547b45dbe7926f19fd708445",
   false
  ],
  "qwen4-stack/suite-runtime-actions-2026-12-22.json": [
   "a4af044b6a427b6c08fdf9b0c21e3205d3b0aac0c70d5206d7008e309381b9aa",
   true
  ],
  "qwen4-stack/suite-runtime-integrate-2026-12-22.py": [
   "11a489a84e6eadd4629846f9c478a7b2ddbc8269deee4ed758db31a986b41604",
   false
  ],
  "qwen4-stack/suite-self-maintenance-2026-12-22.py": [
   "10d9ac9bc9e259512366ecef528543a208e7e80d529dcdacf5c19f6385866819",
   false
  ],
  "qwen4-stack/suite-settings.example.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   false
  ],
  "qwen4-stack/suite-settings.json": [
   "0387cae7686bd2cd798731aca21e0a3cee2919ad46261a69c7b68a81664007cf",
   true
  ],
  "qwen4-stack/suite-structure-2026-12-22.py": [
   "88a30c3c6c1f1aec91584ebbdafaaa5c16d74a43a02ae53b3968b4a134e2bb1e",
   false
  ],
  "qwen4-stack/suite-tree-strategy-2026-12-22.json": [
   "a8064bcc06eb34b5cdbd0e999445d452c4478205c7927c3a770c6f4d3d983197",
   true
  ],
  "qwen4-stack/suite-ui-menus-2026-12-22.py": [
   "f268f86db22ca77c9aeba153c3387e24736911b42f9d8b1955e3c3741cc5e408",
   false
  ],
  "qwen4-stack/suite-ui-next-2026-12-22.py": [
   "b4f22178d6427cf4eae3b32d982d372c28e4fa6f6a1b05e23ea998cfda7a086b",
   false
  ],
  "qwen4-stack/suite_apps.py": [
   "e923dc900c0178a23799537f5f16b578c9bd24af6300f8a0532974631f0f34c6",
   false
  ],
  "qwen4-stack/suite_astra.py": [
   "a170dbaa1b9aee17cd36f1d33d1be265cd0cb9141c4e3b99952b56dd1262a3f8",
   false
  ],
  "qwen4-stack/suite_astra_controls.py": [
   "1d8d4e8f59696eec26c7b8dc94ed5b228e8c3ff98bf03bbb3b2e18b0093ef0a4",
   false
  ],
  "qwen4-stack/suite_astra_support.py": [
   "8a7f411e6fc3f32f62b311a669983d3170b036f9d9eb9e70f32bc41c59a58f1c",
   false
  ],
  "qwen4-stack/suite_batch.py": [
   "f163d1ae8cf37275b8195d2584846389d9b43b47364e5bf8cac6b98a52beed0f",
   false
  ],
  "qwen4-stack/suite_bench.py": [
   "bbfa39c66a77562d4962d4d94678b8ac81f4dbdaf85923e63c0595fc8c2178aa",
   false
  ],
  "qwen4-stack/suite_commands.py": [
   "6842d6df01556dce8ebe732519569167dda3a9626f8bd88767ef947fda3f53b3",
   false
  ],
  "qwen4-stack/suite_cpu.py": [
   "018de3302ddf4cccc1e08f37cc51455e70808955fffabfe316cce8c2fef1eed5",
   false
  ],
  "qwen4-stack/suite_daily_report.py": [
   "a5be2209942886d19ec29b67e614113642d01becc5fa15e8a7365e86eacd8105",
   false
  ],
  "qwen4-stack/suite_guard.py": [
   "0e04d63b93a360c2770b46da4f8155aa731ad68947ba693f71e637f6ba54b4e1",
   false
  ],
  "qwen4-stack/suite_handlers.py": [
   "3c9a6daa51b281bead94e5bbe1c2bb52b9892c73cea0d5fa11f4bb563324688f",
   false
  ],
  "qwen4-stack/suite_image_brain.py": [
   "1ae3ba9b35c38ee21f0ddbf6b9f274e8deb43cf424951d17b47e4796176c043a",
   false
  ],
  "qwen4-stack/suite_image_catalog.py": [
   "cf5db1715afdcd08ddacdd155efce2887831f164d91307af9f55059ef53a06f9",
   false
  ],
  "qwen4-stack/suite_image_finish.py": [
   "3d45d911e33e80ae69e067dfb9e9b7ac5ee7f1c2218ec998b33011a033f6e1e0",
   false
  ],
  "qwen4-stack/suite_image_player.py": [
   "2ef6a1106389c79f42d6a69d073b7ce86a31595c1301bd2d22c4bf63a5d6d55c",
   false
  ],
  "qwen4-stack/suite_image_studio.py": [
   "564b31fad64fa57861b294b5ff0e6eca88cd41968e35e48b28c3f09c34c605c4",
   false
  ],
  "qwen4-stack/suite_image_tail.py": [
   "13c7f84d3aa617acfa85ef6bbbef09e7ef65481bc9b8ebf716bdee30e5d7263d",
   false
  ],
  "qwen4-stack/suite_loopback.py": [
   "d8c595d656a84396f42ee2abd644a73d903f26eae58b61efd75875cc68e36b3e",
   false
  ],
  "qwen4-stack/suite_lora_classifier.py": [
   "75764e768c898cca53f6cba4e3638ba66b20319bfa3cec5928c7aba7530591d0",
   false
  ],
  "qwen4-stack/suite_model_trust.py": [
   "99df8c7e5f42e7c9f498828031424280134c40c77552677f51de879c3f2eee08",
   false
  ],
  "qwen4-stack/suite_modes.py": [
   "8448c085b4fa7f48166a7460e8ea2f2e8640c4f9979717f8caa7f5843f7f33cc",
   false
  ],
  "qwen4-stack/suite_neuralsplice.py": [
   "d01e11a9a18c8f1c61f4f55c570f47112e85d46f15dc8e66e1bc5c0b1052c783",
   false
  ],
  "qwen4-stack/suite_operations.py": [
   "9e82422ed126cd87f3807eb839e14022f3a384ec933d7e152242cca6409c51f1",
   false
  ],
  "qwen4-stack/suite_profiles.py": [
   "b48810c527700c13779e3809b6d39f2fec123a7ecc71a5d0155004dd2c5369cd",
   false
  ],
  "qwen4-stack/suite_prompt_router.py": [
   "864e821ee86e538d4048243dd0f110b4e42c09d506be4d841ca64725d71819ab",
   false
  ],
  "qwen4-stack/suite_qwen_tasks.py": [
   "7a60778bfe0fc74120b804031980966703ea06f464b4710291ba9cc70c915265",
   false
  ],
  "qwen4-stack/suite_resources.py": [
   "32435b1115b032032c5eedb746cd3f90b836d773d0c118c6d1216c4c22bcf814",
   false
  ],
  "qwen4-stack/suite_review.py": [
   "17e474d0aa37646b8ab1144452a7c05d89ec5306f3e1aeef3df46a17a47f0400",
   false
  ],
  "qwen4-stack/suite_training.py": [
   "9206dc6677b2d088c6935ec7f16754424f93fd19c4655f8254b53240cec12ea4",
   false
  ],
  "qwen4-stack/suite_transport.py": [
   "cc8eedcfd71a616ff7bd154859bda30bb7b76f798be2be7ebd50464410047591",
   false
  ],
  "qwen4-stack/suite_unsloth_worker.py": [
   "2472b1e1f9a8fa0310fe0b5028a4c2f5515560231be4ea036e12513ba363ef0b",
   false
  ],
  "qwen4-stack/system-assistant-2026-12-22.py": [
   "58c4942f7300bd603e234abeec424f4765bfaec55fa5908b3111bd3418128041",
   false
  ],
  "qwen4-stack/unified-image-pipeline.py": [
   "6636b77a411bc335af9511d23011ea176141110f27ece8f00ccdb361ffb6b291",
   false
  ],
  "qwen4-stack/unsloth-integration-2026-12-22.json": [
   "e5e5cd2a4e7982b999e9cd6a3aed3fa6d6bc94d9c3db73e68b462cdce0c85a4c",
   true
  ],
  "requirements.lock": [
   "b869ca7af54f2c5d14c6b2ff01775cabdab2b9fd715e42f5b72d9b3c3d03d0be",
   false
  ],
  "scripts/role_guard.py": [
   "70d16ed359bc2b21a00dc30dbe7c6616cf5abb14ad6567be8eda89c84fd943f8",
   false
  ],
  "scripts/runtime_select.py": [
   "9d974ad1e998e5e9bd8334802c5fbeda78f1c810a52d49f18e7dc66fc99fd39c",
   false
  ],
  "scripts/ui-lock.json": [
   "6ce8dc5692f459c2cf47e22a4b7fdf2961eb832d69aec8695c241048b11630d2",
   false
  ],
  "suite.py": [
   "d550f22fb7e2dc55e196b4304af25e5f61cdc17dc44d126841229dc9b9a9ff96",
   false
  ],
  "suite_locales.json": [
   "cbc8d1c79f62aefbe3c74e5e4972f2c384efceefa83e483a3bbf3d55db8629d5",
   false
  ],
  "suite_matrix.css": [
   "0c59ab3ee38661427bc213b85a97c4fe091a13774e29d2f202f57037d7884499",
   false
  ],
  "suite_matrix.js": [
   "7aba511dcd0745dd60e7653871aef7fff9ae30941c85a8bf08d74101fd15de2a",
   false
  ],
  "suite_matrix.py": [
   "a455cf02405225f837056fd793d5bc1bfedad8bb482db9c772cd4d378527a466",
   false
  ],
  "suite_updates.py": [
   "c0b80ffe1ca8d4796b3367812304fe3d878b17ddcee4f21a0b98df94f52d7375",
   false
  ]
 }
}
'@ | ConvertFrom-Json -AsHashtable
$files = $known[$InstalledVersion]
$blocking = 0
$changed = 0
foreach ($relative in $files.Keys) {
    $expected = $files[$relative]
    $path = $Root
    $state = 'UNCHANGED'
    try {
        foreach ($segment in $relative.Split('/')) {
            $path = [IO.Path]::Combine($path, $segment)
            if ([IO.File]::GetAttributes($path) -band [IO.FileAttributes]::ReparsePoint) {
                $state = 'LINK'
                break
            }
        }
        if ($state -eq 'UNCHANGED') {
            $stream = [IO.File]::OpenRead($path)
            try {
                $sha = [Security.Cryptography.SHA256]::Create()
                try {
                    $actual = [BitConverter]::ToString($sha.ComputeHash($stream)).Replace('-','')
                } finally { $sha.Dispose() }
            } finally { $stream.Dispose() }
            if ($actual -ne $expected[0]) { $state = 'DIFFERENT' }
        }
    } catch [IO.FileNotFoundException] {
        $state = 'MISSING'
    } catch [IO.DirectoryNotFoundException] {
        $state = 'MISSING'
    } catch {
        $state = 'UNREADABLE'
    }
    if ($state -ne 'UNCHANGED') {
        $changed++
        $kind = 'REVIEW'
        if ($expected[1] -and $state -eq 'DIFFERENT') {
            $kind = 'PRESERVED'
        } else {
            $blocking++
        }
        "$kind $state $relative"
    }
}
"Compared $($files.Count) application files. Differences $changed. Review $blocking."
'Excludes Python, added files and installer state. Always verify the installer preview.'
if ($blocking -gt 0) { exit 2 }
exit 0
