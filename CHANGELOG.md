# Changelog

All notable changes to this project are documented in this file.

## 1.7.1 - 2026-12-15

### BuildAtScale Core

- Fixed `bash-guard`'s network rule blocking ordinary commands. It matched `nc` inside words such as `launch` and `rsync`, and `-d` inside flags such as `--db`, so `fly launch --db=mpg ... $NAME` was blocked. It now matches `curl`, `wget`, `nc`, `ncat` and `netcat` only as whole commands, and a data flag (`-d`, `--data*`, `--post-data`, `--post-file`) or `<` only as its own argument in the same command

## 1.7.0 - 2026-12-08

### Nano Banana

- Added Nano Banana 3 (`gemini-nano-banana-3`) via `--model nano-banana-3` (alias `3`). It is the new default model
- Added Nano Banana 2.1 (`gemini-nano-banana-2.1`) via `--model nano-banana-2.1` (alias `2.1`)
- Added layers: `scripts/layers.py` splits an image into a background and 2 to 5 element layers, then edits one layer with a new prompt, adds layers, hides, shows, moves, removes and reverts layers, makes masks from layers, and re-composites
- Added Nano Banana 3 options: `--background transparent|opaque|auto`, `--format png|jpeg`, `--mask` (hard mask edits), `--upscale` (2K, 4K, 8K), `--svg` (layered, editable SVG), and `--size 8K`
- `layers.py edit` and `add` take `--reference` images. The prompt now tells the model which input image is which, in place of the fixed "style, composition, or content" sentence
- Added `--with-text` to ask for text and images together; they are saved in order to a `.md` file (Nano Banana Pro returns text, Nano Banana 3 returns images only)
- `--upscale --size 8K` now stops before the request, with a clear message, when an input is smaller than 2K
- Added `--edit` for images to change, `--continue` for multi-turn edits, `--search` and `--image-search` for Google Search grounding, and `--video` for YouTube or local video context
- Added `medium` thinking for Nano Banana 3 and 2.1
- Changed the scripts to the Gemini Interactions API, and all returned images are now saved (`-1`, `-2`, ...)
- Changed the default aspect ratio for edits: the output keeps the input image's shape unless `--aspect` is set
- Fixed `--size 512` for Nano Banana 2

## 1.6.0 - 2026-11-29

### Nano Banana

- Fixed the default model: the `-preview` model ids no longer exist, so every request failed with 404. Nano Banana 2 now uses `gemini-3.1-flash-image` and Pro uses `gemini-3-pro-image`
- Added Nano Banana 2 Lite (`gemini-3.1-flash-lite-image`) via `--model nano-banana-2-lite` (alias `2-lite`)
- Added full model names for `--model`: `nano-banana-2` (default), `nano-banana-2-lite`, `nano-banana-pro`, `nano-banana`. The old aliases `2`, `pro` and `flash` still work
- Added `--thinking minimal|high` for Nano Banana 2 and 2 Lite
- Added per-model size validation and the aspect shortcuts `ultrawide` (21:9), `banner` (4:1) and `skyscraper` (1:4)
- API errors now print one readable line that names the model, instead of a traceback

## 1.5.3 - 2026-05-01

### Nano Banana

- Fixed output filename to use the extension matching the format the API returns (Nano Banana 2 and Pro return JPEG; previous behavior wrote JPEG bytes to a `.png` file)

## 1.5.2 - 2026-03-16

### Nano Banana

- Added automatic `GEMINI_API_KEY` loading from project `.env` file before image generation
- Added safety rules to prevent accidental secret exposure in command output

## 1.5.1 - 2026-03-11

### Nano Banana

- Changed default model from Flash to Nano Banana 2 (`--model 2`) for faster high-res output out of the box

## 1.5.0 - 2026-03-11

### Nano Banana

- Renamed plugin from `nano-banana-pro` to `nano-banana` to house all Nano Banana models
- Added Nano Banana 2 model (`gemini-3.1-flash-image-preview`) via `--model 2` flag
- Added all 14 aspect ratios supported by Nano Banana 2: 1:1, 1:4, 1:8, 2:3, 3:2, 3:4, 4:1, 4:3, 4:5, 5:4, 8:1, 9:16, 16:9, 21:9
- Added direct ratio syntax for `--aspect` flag (e.g. `--aspect 4:3`) alongside named shortcuts
- Added `512` resolution option for Nano Banana 2 model
- Added per-model aspect ratio validation

## 1.4.2 - 2026-02-17

### Nano Banana Pro

- Added support for multiple reference images via repeated `--reference` flags
- Prompt text adapts to single vs. multiple references for better Gemini results

## 1.4.1 - 2026-02-10

### BuildAtScale Core

- Enforced 70-character hard max on commit messages in `/buildatscale:commit` (GitHub truncates beyond 72)
- Refined bullet points in CEO summary for clarity

## 1.4.0 - 2026-02-02

### BuildAtScale Core

- Added `statusline.sh` - Enhanced status line hook with context runway gauge
  - Shows remaining context percentage instead of used (runway gauge mode)
  - Color-coded warnings with `--color-usage` flag (green/yellow/red) or `--color-usage warnings` (yellow/red only)
  - Configurable thresholds: `--usage-warning <pct>` and `--usage-critical <pct>` (defaults: 25/10)
  - Full bar turns red at critical level
  - Git branch display with relative path when in subdirectories
  - Configurable cost display for API users
  - Uses `remaining_percentage` from Claude Code JSON when available for accuracy
  - CLI flags: `--cost`, `--display`, `--detail`, `--color-usage`, `--usage-warning`, `--usage-critical`, `--no-color`
  - Handles null context data gracefully

## 1.3.2 - 2026-02-01

### Safety Hooks

- Added `jq` dependency check to all safety hooks to prevent silent failures when `jq` is not installed

## 1.3.1 - 2026-02-01

### Bug Fixes

- Fixed missing execute permissions on `git-block-force-push.sh`, `bash-guard.sh`, and `file-guard.sh` hook scripts

## 1.3.0 - 2026-02-01

### Safety Hooks

- Added `bash-guard` hook to validate bash commands before execution
- Added `file-guard` hook to protect sensitive files from modifications
- Renamed `block-force-git` to `git-block-force-push`

## 1.2.0 - 2026-01-27

### Promo Video

- Added promo-video plugin for creating promotional videos using Remotion with AI voiceover and background music

## 1.1.0 - 2026-01-14

### Nano Banana Pro

- Added `--model` flag to select between Gemini models: `flash` (default, fast) or `pro` (high-quality)
- Added `--size` flag for pro model resolution: `1K` (default), `2K`, `4K`
- Added CLAUDE.md with plugin documentation

Thanks to [@gscalzo](https://github.com/gscalzo) for contributing model selection support!

## 2026-01-04

### Bug Fixes

- Fixed force-push hook to only match actual git commands (not strings containing "git")
- Fixed file permissions on block-force-push hook script

## 2025-12-27

### Nano Banana Pro

- Added optional `--reference` flag for style/composition guidance from existing images
- Improved skill description with more keywords for better discoverability

## 2025-12-19

### Project Structure

- Reorganized plugins into dedicated directories (`plugins/buildatscale`, `plugins/nano-banana-pro`)
- Moved commands (ceo, commit, pr) and hooks into buildatscale plugin
- Updated marketplace.json structure for individual skill installation

## 2025-12-11

### Documentation

- Added video links demonstrating plugin usage
- Improved README with clearer terminology and prerequisites
- Updated to use "slash commands" terminology

## 2025-12-09

### Nano Banana Pro

- Added nano-banana-pro skill for AI image generation using Google's Gemini models
- Supports prompt-based image generation with configurable aspect ratios (square, landscape, portrait)
- Integrates with frontend-design workflows

### Project Setup

- Added README with installation instructions
- Added .gitignore for local Claude settings and Python cache
- Restructured marketplace.json for individual skill installation

## 1.0.0 - 2025-10-13

### Initial Release

- Added `/commit` command for creating well-formatted git commits
- Added `/pr` command for creating pull requests with GitHub CLI
- Added `/ceo` command for generating executive summaries
- Added `block-force-git` hook to prevent accidental force pushes
- Added `file-write-cleanup` hook for post-write file cleanup
