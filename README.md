# BuildAtScale Claude Code Plugins

Claude Code plugins from BuildAtScale - slash commands, hooks, and skills for enhanced productivity.

## Quick Start

### Add the Marketplace

```bash
/plugin marketplace add https://github.com/buildatscale-tv/claude-code-plugins
```

### Install Plugins

**Core features (slash commands and hooks):**
```bash
/plugin install buildatscale@buildatscale-claude-code
```

**Image generation skill:**
```bash
/plugin install nano-banana@buildatscale-claude-code
```

**Promo video creation skill:**
```bash
/plugin install promo-video@buildatscale-claude-code
```

## Available Plugins

### buildatscale (Core Tools)

```bash
/plugin marketplace add https://github.com/buildatscale-tv/claude-code-plugins
/plugin install buildatscale@buildatscale-claude-code
```

Core slash commands and hooks for git workflow automation.

**Slash Commands:**
- `/buildatscale:commit` - Create commit message(s) for staged/unstaged changes, breaking into logical units
- `/buildatscale:pr` - Create pull request with GitHub CLI, auto-branching from main/master
- `/buildatscale:ceo` - Create executive summary of work in progress, recent work, or recently deployed changes

**Hooks:**
- `bash-guard.sh` - Blocks dangerous bash commands (sudo, credential access, disk ops, exfiltration, etc.)
- `file-guard.sh` - Blocks writes to system directories, config files, and credential files
- `file-write-cleanup.sh` - Cleans up files after write/edit operations
- `git-block-force-push.sh` - Prevents dangerous git operations like force push

**Scripts:**
- `statusline.sh` - Enhanced status line with context runway gauge (see below)

#### Statusline Setup

The statusline script provides an enhanced status display with:
- **Context runway gauge** - Shows remaining context (not used), so you know how much runway you have left
- **Color-coded warnings** - Optional coloring: Green (OK) → Yellow (low) → Red (critical, compaction needed)
- **Configurable thresholds** - Set custom warning/critical percentages
- **Git branch display** - Current branch in green
- **Relative path display** - Shows `./project/subdir` when in subdirectories
- **Configurable cost display** - Toggle on/off for API users

**Example output:**
```
[./website/src][main]              +156/-23 | ████████████░░░░░░░░ 58% | Opus
```

**To enable**, add to your `~/.claude/settings.json`:

```json
{
  "statusLine": {
    "type": "command",
    "command": "bash ~/.claude/plugins/marketplaces/buildatscale-claude-code/plugins/buildatscale/scripts/statusline.sh"
  }
}
```

> **Note:** Status line is configured as a top-level setting, not through the plugin system. This must be added manually after installing the plugin.

**Flags** (append to the command string):

| Flag | Description | Default |
|------|-------------|---------|
| `--display <free\|used>` | What to show: `free` (runway left) or `used` (consumed) | `free` |
| `--detail <full\|minimal>` | `full` (progress bar + %) or `minimal` (just %) | `minimal` |
| `--color-usage` | Colorize context gauge (green/yellow/red) | off (gray) |
| `--color-usage warnings` | Only color at warning/critical levels (gray when OK) | — |
| `--usage-warning <pct>` | Free % threshold for warning color | `25` |
| `--usage-critical <pct>` | Free % threshold for critical color | `10` |
| `--no-color` | Disable all ANSI colors/formatting | off |
| `--cost` | Show session cost (useful for API users) | off |

**Example with flags:**
```json
{
  "statusLine": {
    "type": "command",
    "command": "bash ~/.claude/plugins/marketplaces/buildatscale-claude-code/plugins/buildatscale/scripts/statusline.sh --detail full --color-usage warnings --cost"
  }
}
```

### nano-banana (Skill)

```bash
/plugin marketplace add https://github.com/buildatscale-tv/claude-code-plugins
/plugin install nano-banana@buildatscale-claude-code
```

Generate and edit images using Google's Gemini models (Nano Banana). See the [demo video](https://youtu.be/MNqUedk79IY).

**Available Models:**
| Model | `--model` (alias) | Best For | Sizes |
|-------|-------------------|----------|-------|
| **Nano Banana 3** (default) | `nano-banana-3` (`3`) | Layers, transparency, mask edits, upscaling, layered SVG | 1K, 2K, 4K, 8K |
| **Nano Banana 2.1** | `nano-banana-2.1` (`2.1`) | Fast generation and conversational edits | 1K, 2K, 4K |
| **Nano Banana 2** | `nano-banana-2` (`2`) | Previous generation, 512px output | 512, 1K, 2K, 4K |
| **Nano Banana 2 Lite** | `nano-banana-2-lite` (`2-lite`) | Cheapest and fastest, drafts and high volume | 1K |
| **Nano Banana Pro** | `nano-banana-pro` (`pro`) | Professional quality, complex scenes, text rendering | 1K, 2K, 4K |
| **Nano Banana** (legacy) | `nano-banana` (`flash`) | Legacy only | ~1024px |

Nano Banana 3 has no free API tier. With a free-tier key, use `--model nano-banana-2`.

**Prerequisites:**
- [uv](https://docs.astral.sh/uv/) - Python package manager (required to run the image generation script). See the [uv installation walkthrough](https://youtu.be/DRdd4V1G4-k?t=80)
- `GEMINI_API_KEY` environment variable with your Google AI API key

**Usage:**
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --prompt "Your image description" \
  --output "/path/to/output.png"
```

**Options:**
- `--prompt`: Image description, or the change to make. Required except with `--upscale`.
- `--output` (required): Output file path. The extension is replaced with the format the model returns.
- `--aspect`: Named shortcut (`square`, `landscape`, `portrait`, `ultrawide`, `banner`, `skyscraper`) or direct ratio (e.g. `4:3`, `16:9`, `21:9`, `8:1`). `1:4`, `4:1`, `1:8` and `8:1` need Nano Banana 3, 2.1, 2 or 2 Lite.
- `--model`: `nano-banana-3` (default), `nano-banana-2.1`, `nano-banana-2`, `nano-banana-2-lite`, `nano-banana-pro`, or `nano-banana`. Aliases `3`, `2.1`, `2`, `2-lite`, `pro` and `flash` also work.
- `--size`: `512` (Nano Banana 2 only), `1K` (default), `2K`, `4K`, `8K` (Nano Banana 3 only). Ignored by the legacy model.
- `--thinking`: `minimal`, `medium` or `high` (Nano Banana 3 and 2.1); `minimal` or `high` (Nano Banana 2 and 2 Lite)
- `--reference`: Extra input image, such as a style, logo, object or person; say in the prompt what to use it for (repeatable)
- `--edit`: Image to change (repeatable)
- `--continue`: Interaction ID of an earlier run, to re-prompt a change
- `--search` / `--image-search`: Ground the image in Google Web Search or Image Search
- `--video`: YouTube URL or local video as context (repeatable)
- `--with-text`: Also return text (a story, captions), saved with the images to a `.md` file (Nano Banana Pro)
- Nano Banana 3 only: `--background transparent|opaque|auto`, `--format png|jpeg`, `--mask` (hard mask edit), `--upscale` (to 2K, 4K or 8K), `--svg` (layered, editable SVG)

**Layers (Nano Banana 3):** `scripts/layers.py` splits an image into a background and 2 to 5 element layers, then lets you re-prompt one layer, add a layer, hide, reorder, revert, and re-composite:
```bash
uv run "${SKILL_DIR}/scripts/layers.py" split --image poster.png --out poster-layers \
  --layers "fox=the sleeping red fox" "tree=the tree and lantern" "title=the FOX HILL title"
uv run "${SKILL_DIR}/scripts/layers.py" edit --dir poster-layers --layer fox --prompt "Make it an arctic fox"
```
See [layers.md](plugins/nano-banana/skills/generate/layers.md) for all layer commands.

Nano Banana 3 also makes object cutouts, depth maps, surface normals and instance segmentation from a prompt. See the prompt recipes in [SKILL.md](plugins/nano-banana/skills/generate/SKILL.md).

### promo-video (Skill)

```bash
/plugin marketplace add https://github.com/buildatscale-tv/claude-code-plugins
/plugin install promo-video@buildatscale-claude-code
```

Create professional promotional videos using Remotion with AI voiceover and background music. Invoke with `/promo-video`. See the [demo video](https://www.youtube.com/watch?v=wi1Ys-6gr48). Guides you through a 5-phase workflow: product analysis, theme selection, Remotion build, voiceover generation, and final render with music.

**Prerequisites:**
- [Node.js](https://nodejs.org/) (18+) - Required for Remotion video creation
- [Python 3.x](https://www.python.org/) - Required for voiceover generation script
- [ffmpeg](https://ffmpeg.org/) - Required for audio/video processing (`brew install ffmpeg`)
- `ELEVEN_LABS_API_KEY` environment variable with your [ElevenLabs](https://elevenlabs.io/) API key
- [Whisper](https://github.com/openai/whisper) (optional but recommended) - For voiceover timing verification (`pip install openai-whisper`)
- `remotion-best-practices` skill installed (`npx skills add remotion-dev/skills`)

**What it creates:**
- 1920x1080 full HD promotional videos
- AI-generated voiceover synced to on-screen visuals
- Background music mixing with fade in/out
- Professional transitions (metallic swoosh, zoom through, fade, slide)

**Included resources:**
- 3 royalty-free background music tracks (Pixabay)
- ElevenLabs voiceover generation script with Whisper timing verification
- Metallic swoosh transition implementation
- Visual design patterns and animation techniques

## Repository Structure

```
.
├── .claude-plugin/
│   └── marketplace.json        # Plugin registry
└── plugins/
    ├── buildatscale/
    │   ├── commands/
    │   │   ├── ceo.md          # /buildatscale:ceo command
    │   │   ├── commit.md       # /buildatscale:commit command
    │   │   └── pr.md           # /buildatscale:pr command
    │   ├── hooks/
    │   │   ├── bash-guard.sh
    │   │   ├── file-guard.sh
    │   │   ├── file-write-cleanup.sh
    │   │   └── git-block-force-push.sh
    │   └── scripts/
    │       └── statusline.sh
    ├── nano-banana/
    │   └── skills/
    │       └── generate/
    │           ├── SKILL.md    # Skill documentation
    │           ├── layers.md   # Layer workflow guide
    │           └── scripts/
    │               ├── image.py
    │               └── layers.py
    └── promo-video/
        ├── CLAUDE.md           # Plugin documentation
        └── skills/
            └── promo-video/
                ├── SKILL.md              # 5-phase workflow guide
                ├── promo-patterns.md     # Visual inspiration
                ├── voiceover.md          # Voiceover generation guide
                ├── metallic-swoosh.md    # Transition implementation
                ├── scripts/
                │   └── generate_voiceover.py
                └── music/
                    ├── inspired-ambient-141686.mp3
                    ├── motivational-day-112790.mp3
                    └── the-upbeat-inspiring-corporate-142313.mp3
```

## License

MIT
