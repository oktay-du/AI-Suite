"""Media Studio categories for AI Suite. English source. No GPU, no deletion."""

from __future__ import annotations

import json

CATEGORIES = {
    "realistic": {
        "adult": False,
        "note": "Realistic, separate from animation, not adult by itself",
    },
    "animation": {
        "adult": False,
        "note": "Animation, separate from realistic, not adult by itself",
    },
    "manga": {"adult": False, "note": "Manga, not adult"},
    "adult": {
        "adult": True,
        "sub": ["hentai", "bdsm"],
        "note": "Adult includes hentai and BDSM",
    },
}

MEDIA = {
    "image": {
        "tools": [
            "ComfyUI MOSS/Jib B2",
            "Krea2 Moody",
            "SDXL",
            "Qwen-Image",
            "Flux3",
            "ArtCraft PhotoCraft/LightCraft/VectorCraft/DesignCraft",
        ],
        "categories": ["realistic", "animation", "manga"],
        "adult_toggle": True,
        "animation_variants": ["Cartoon", "3D"],
        "seed": 42,
        "batch_prompt_encoding": True,
    },
    "video": {
        "tools": [
            "Wan",
            "FramePack",
            "Yue2",
            "ArtCraft FilmCraft/AniCraft/EffectCraft",
        ],
        "categories": list(CATEGORIES),
        "seed": 42,
    },
    "model_3d": {
        "tools": [
            "Blender 5.3 MPFB/MakeHuman GLB morphs",
            "ArtCraft TextureCraft/MaterialCraft/SolidCraft/CADCraft",
        ],
        "categories": list(CATEGORIES),
        "textures": True,
    },
    "audio": {
        "tools": ["ArtCraft SoundCraft", "TTS", "music", "audiobook"],
        "voice_clone": "copy voice / create character from voice material (single function)",
        "categories": ["realistic", "animation", "manga", "adult"],
    },
    "documents": {
        "tools": [
            "ArtCraft WordCraft/DeckCraft/GridCraft/NoteCraft/MailCraft/PdfCraft/FigCraft",
            "book",
            "PDF",
            "EPUB",
        ],
        "categories": ["realistic", "animation", "manga", "adult"],
    },
}

ACTIONS = [
    {
        "id": f"media.{name}_plan",
        "safety": "read",
        "interfaces": ["ui", "cli", "mcp", "api"],
    }
    for name in MEDIA
] + [
    {
        "id": f"media.{name}_run",
        "safety": "confirm+gpu_lock"
        if name in ("image", "video", "model_3d")
        else "confirm",
        "interfaces": ["ui", "cli", "mcp", "api"],
    }
    for name in MEDIA
]


def plan(
    media: str,
    category: str = "realistic",
    *,
    adult=False,
    bdsm=False,
    bdsm_intensity=1,
    variant="Cartoon",
) -> dict:
    if media not in MEDIA:
        raise ValueError(f"unknown media: {media}")
    if media == "image":
        aliases = {
            "animated": "animation",
            "hentai": "manga",
            "adult/hentai": "manga",
            "adult": "realistic",
            "bdsm": "realistic",
            "adult/bdsm": "realistic",
        }
        raw = category.lower()
        category = aliases.get(raw, raw)
        if category not in MEDIA["image"]["categories"]:
            raise ValueError(f"unknown image style {category}")
        adult = bool(
            adult or raw in ("adult", "hentai", "adult/hentai", "bdsm", "adult/bdsm")
        )
        bdsm = bool(adult and (bdsm or raw in ("bdsm", "adult/bdsm")))
        if (
            category == "animation"
            and variant not in MEDIA["image"]["animation_variants"]
        ):
            raise ValueError("Choose Cartoon or 3D")
        label = {
            "realistic": "Realistic",
            "animation": variant,
            "manga": "Hentai" if adult else "Manga",
        }[category]
        return {
            "media": media,
            "category": category,
            "adult": adult,
            "bdsm": bdsm,
            "style": label,
            "bdsm_intensity": max(1, min(3, int(bdsm_intensity))) if bdsm else 0,
            "tools": MEDIA["image"]["tools"],
            "seed": 42,
            "dry_run": True,
            "obsidian_required": True,
            "category_storage": ["Obsidian", "Learning", "Automation", "Reports"],
        }
    if category not in CATEGORIES and category not in ("hentai", "bdsm"):
        raise ValueError(f"unknown category: {category}")
    adult = category in ("adult", "hentai", "bdsm")
    return {
        "media": media,
        "category": category,
        "adult": adult,
        "tools": MEDIA[media]["tools"],
        "seed": MEDIA[media].get("seed", 42),
        "dry_run": True,
        "obsidian_required": True,
        "category_storage": ["Obsidian", "Learning", "Automation", "Reports"],
    }


def self_test() -> dict:
    checks = [
        plan("image", "animated", variant="3D", adult=True, bdsm=True)["bdsm"],
        not plan("image", "animation", bdsm=True)["bdsm"],
        plan("image", "manga", adult=True)["style"] == "Hentai",
        plan("image", "adult/bdsm")["category"] == "realistic",
    ]
    checks.append(CATEGORIES["realistic"]["adult"] is False)
    checks.append(CATEGORIES["animation"]["adult"] is False)
    checks.append(CATEGORIES["manga"]["adult"] is False)
    checks.append(CATEGORIES["adult"]["sub"] == ["hentai", "bdsm"])
    checks.append(plan("image", "hentai")["adult"] is True)
    checks.append("Blender" in " ".join(MEDIA["model_3d"]["tools"]))
    checks.append("ArtCraft" in " ".join(MEDIA["documents"]["tools"]))
    checks.append(MEDIA["audio"]["voice_clone"].count("voice") >= 1)
    checks.append(len(ACTIONS) == 10)
    return {"ok": all(checks), "checks": len(checks), "passed": sum(checks)}


if __name__ == "__main__":
    print(
        json.dumps(
            {"self_test": self_test(), "media": list(MEDIA), "categories": CATEGORIES},
            ensure_ascii=False,
            indent=2,
        )
    )
