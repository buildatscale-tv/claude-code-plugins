# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Nano Banana is a Claude Code plugin/skill for generating and editing images with Google's Nano Banana models. The whole family lives in this one skill:

| Model | `--model` | ID | Aspect ratios | Sizes |
|-------|-----------|----|---------------|-------|
| Nano Banana 3 (default) | `nano-banana-3` / `3` | `gemini-nano-banana-3` | 14 | 1K, 2K, 4K, 8K |
| Nano Banana 2.1 | `nano-banana-2.1` / `2.1` | `gemini-nano-banana-2.1` | 14 | 1K, 2K, 4K |
| Nano Banana 2 | `nano-banana-2` / `2` | `gemini-3.1-flash-image` | 14 | 512, 1K, 2K, 4K |
| Nano Banana 2 Lite | `nano-banana-2-lite` / `2-lite` | `gemini-3.1-flash-lite-image` | 14 | 1K |
| Nano Banana Pro | `nano-banana-pro` / `pro` | `gemini-3-pro-image` | 10 | 1K, 2K, 4K |
| Nano Banana (legacy) | `nano-banana` / `flash` | `gemini-2.5-flash-image` | 10 | fixed ~1024px |

The 14-ratio set is the 10 shared ones (`1:1`, `2:3`, `3:2`, `3:4`, `4:3`, `4:5`, `5:4`, `9:16`, `16:9`, `21:9`) plus `1:4`, `4:1`, `1:8`, `8:1`.

Nano Banana 3 only: transparent RGBA output, layer decomposition, hard mask edits, upscaling to 8K and layered SVG. It has no free API tier.

It integrates as a skill that can be invoked via `/generate` or triggered by image generation requests.

## Running the Image Generation Script

```bash
uv run skills/generate/scripts/image.py \
  --prompt "Your image description" \
  --output "/path/to/output"
```

The extension on `--output` is replaced with whatever format the model returns (`.jpg`, `.png` or `.svg`). The final paths and the interaction ID are printed on stdout.

Options:
- `--prompt`: Image description, or the change to make. Required except with `--upscale`.
- `--output` (required): Output file path. Extension is replaced with the format the model returns.
- `--aspect` (optional): Named shortcut (`square`, `landscape`, `portrait`, `ultrawide`, `banner`, `skyscraper`) or direct ratio (e.g. `4:3`, `16:9`, `21:9`, `8:1`). Default: square for new images, the input's shape for edits.
- `--reference` (optional, repeatable): Reference image for style guidance.
- `--edit` (optional, repeatable): Image to change.
- `--model` (optional): `nano-banana-3` (default), `nano-banana-2.1`, `nano-banana-2`, `nano-banana-2-lite`, `nano-banana-pro`, `nano-banana`. Aliases `3`, `2.1`, `2`, `2-lite`, `pro`, `flash` still work.
- `--size` (optional): `512` (Nano Banana 2 only), `1K` (default), `2K`, `4K`, `8K` (Nano Banana 3 only). Ignored by the legacy model.
- `--thinking` (optional): `minimal`, `medium`, `high` (Nano Banana 3 and 2.1); `minimal`, `high` (Nano Banana 2 and 2 Lite).
- `--continue` (optional): Interaction ID of an earlier run, for multi-turn edits.
- `--search` / `--image-search` (optional): Google Web Search / Image Search grounding.
- `--video` (optional, repeatable): YouTube URL or local video file (uploaded with the Files API).
- `--with-text` (optional): Also ask for text; text and images are saved in order to a `.md` file. Nano Banana Pro returns text; Nano Banana 3 returns images only.
- Nano Banana 3 only: `--background transparent|opaque|auto`, `--format png|jpeg`, `--mask`, `--upscale`, `--svg`.

## Layers

```bash
uv run skills/generate/scripts/layers.py split --image poster.png --out poster-layers --layers "fox=the red fox" "title=the title text"
uv run skills/generate/scripts/layers.py edit --dir poster-layers --layer fox --prompt "Make it an arctic fox"
```

Commands: `split`, `list`, `edit`, `add`, `hide`, `show`, `remove`, `move`, `revert`, `mask`, `composite`. The layers folder holds one PNG per layer version, `layers.json` (z-order, visibility, history) and `composite.png`. See `skills/generate/layers.md`.

## Prerequisites

- `GEMINI_API_KEY` environment variable must be set with a Google AI API key
- Python 3.10+ with `uv` package manager
- Dependencies (`google-genai`, `pillow`) are managed via inline script metadata

## Architecture

```
nano-banana/
└── skills/
    └── generate/
        ├── SKILL.md          # Skill definition and usage docs
        ├── layers.md         # Layer workflow guide
        └── scripts/
            ├── image.py      # Generate and edit images
            └── layers.py     # Layer split, edit and composite (imports image.py)
```

The plugin follows Claude Code's skill structure where `SKILL.md` defines the skill metadata (name, description, triggers) and provides usage instructions. The Python scripts use the Interactions API of Google's GenAI SDK (`client.interactions.create`, API version `v1beta`) with inline PEP 723 dependencies for zero-config execution via `uv run`.
