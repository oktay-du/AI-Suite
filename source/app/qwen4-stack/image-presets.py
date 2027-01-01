# Presets verified 2026-12-21. Usage: image-presets.py <preset> "prompt" [seed]
PRESETS = {
    "moss-best": (
        "Jib_Mix_Moss_V4_E_00001-int8_convrot.safetensors",
        "qwen3.5_9b_w4a8_gptq.safetensors",
        "moss_image",
        "flux2-vae.safetensors",
        8,
        1.0,
        1024,
        1536,
        [
            ("Moss-RealismEnhancer-V1.safetensors", 0.8),
            ("moss_pussy_lora_v3.0.safetensors", 1.0),
            ("casual-snapshot-realism-moss.safetensors", 0.6),
        ],
        "EmptyFlux2LatentImage",
    ),
    "krea-anatomy": (
        "moodyAmateurMixKrea2_4RawStudioShot_int4.safetensors",
        "qwen3vl_4b_int8_convrot.safetensors",
        "krea2",
        "qwen_image_vae.safetensors",
        8,
        1.0,
        896,
        1344,
        [
            ("refusal_reduction_v2_krea2_64_bf16.safetensors", 1.0),
            ("krea2_innie_r16_step704.safetensors", 1.0),
            ("RealisticSnapshotKrea2.safetensors", 0.4),
        ],
        "EmptyLatentImage",
    ),
    "flux3-fast": (
        "flux3_image_klein_sd_int8_convrot.safetensors",
        "qwen3vl_4b_int8_convrot.safetensors",
        "flux3",
        "flux2-vae.safetensors",
        16,
        1.0,
        1024,
        1536,
        [("kera2_Unlocked_V4.safetensors", 1.0)],
        "EmptyFlux2LatentImage",
    ),
}
if __name__ == "__main__":
    print(list(PRESETS))
