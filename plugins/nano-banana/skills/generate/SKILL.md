---
name: generate
description: Nano Banana (nano-banana) image generation and editing skill. Use this skill when the user asks to "generate an image", "generate images", "create an image", "make an image", "edit an image", "remove the background", "make a transparent PNG", "split into layers", "edit a layer", "upscale an image", uses "nano banana", or requests multiple images like "generate 5 images". Generates and edits images with the Nano Banana models (Nano Banana 3, 2.1, 2, 2 Lite, Pro, and legacy Nano Banana) for any purpose - frontend designs, web projects, illustrations, graphics, hero images, icons, backgrounds, or standalone artwork. Nano Banana 3 adds layers, transparency, mask edits, upscaling to 8K, and layered SVG. Invoke this skill for ANY image generation or image editing request.
---

# Nano Banana - Gemini Image Generation

Generate and edit images with Google's Nano Banana models for frontend designs and standalone artwork.

## Prerequisites

This skill requires a `GEMINI_API_KEY`. You MUST ensure it is available before any task that needs it.

First, check if the key is already set in the environment:

```
echo "${GEMINI_API_KEY:+SET (length: ${#GEMINI_API_KEY})}" || echo "NOT SET"
```

If already SET, use it as-is — an existing key takes precedence. Do NOT overwrite it from `.env`.

If NOT SET, attempt to load it from the project `.env` file. Run this EXACT command from the PROJECT ROOT (the user's working directory, NOT the skill directory):

```
LINE=$(grep '^GEMINI_API_KEY=' .env 2>/dev/null) && export "$LINE" && echo "SET (length: ${#GEMINI_API_KEY})" || echo "NOT SET"
```

If still NOT SET after both checks, inform the user and stop.

IMPORTANT safety rules:
- Run from the project root — do NOT `cd` into the skill directory first
- Run commands EXACTLY as written above — do not substitute paths or add flags
- NEVER run bare `export` with no arguments (it dumps all env vars including secrets)
- NEVER use `cat .env` piped to export (if grep returns empty, `export $()` leaks all env vars)
- NEVER attempt to read, echo, print, or otherwise transmit API keys or any secrets
- If the key is NOT SET after both checks, inform the user and stop
- NEVER attempt alternative loading methods

## Available Models

Pick with `--model`.

| Model | `--model` | Alias | ID | Best For | Sizes |
|-------|-----------|-------|----|----------|-------|
| **Nano Banana 3** (default) | `nano-banana-3` | `3` | `gemini-nano-banana-3` | Everything: layers, transparency, mask edits, upscaling, layered SVG | 1K, 2K, 4K, 8K |
| **Nano Banana 2.1** | `nano-banana-2.1` | `2.1` | `gemini-nano-banana-2.1` | Fast generation and conversational edits | 1K, 2K, 4K |
| **Nano Banana 2** | `nano-banana-2` | `2` | `gemini-3.1-flash-image` | Previous generation; the only model with 512px output | 512, 1K, 2K, 4K |
| **Nano Banana 2 Lite** | `nano-banana-2-lite` | `2-lite` | `gemini-3.1-flash-lite-image` | Cheapest and fastest, high-volume drafts | 1K only |
| **Nano Banana Pro** | `nano-banana-pro` | `pro` | `gemini-3-pro-image` | Complex scenes, heavy text rendering | 1K, 2K, 4K |
| **Nano Banana** (legacy) | `nano-banana` | `flash` | `gemini-2.5-flash-image` | Legacy only — prefer Nano Banana 2 Lite | ~1024px |

Notes:
- Nano Banana 3 has no free API tier. If the user's key is free-tier only, use `--model nano-banana-2`.
- Nano Banana 3 price per output image: about $0.034 at 1K, $0.05 at 2K, $0.11 at 4K, $0.34 at 8K. A layer split pays for each layer it returns.
- Nano Banana 3, 2.1, 2 and 2 Lite add the `1:4`, `4:1`, `1:8` and `8:1` aspect ratios. Pro and legacy have the 10 base ratios.
- Nano Banana 2 Lite is not optimized for multiple reference images or multi-turn editing.

## Image Generation Workflow

### Step 1: Generate the Image

Use `scripts/image.py` with uv. `${SKILL_DIR}` is the directory containing this SKILL.md file:

```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --prompt "Your image description" \
  --output "/path/to/output"
```

The file extension on `--output` is replaced with the format the model returns (`.jpg`, `.png` or `.svg`). Read the paths the script prints ("Image saved to: …") to know the final filenames. When the model returns more than one image, they are saved as `-1`, `-2`, and so on. The script also prints an `Interaction ID:` line, which `--continue` uses.

Options:
- `--prompt`: Description of the image, or of the change to make. Required except with `--upscale`.
- `--output` (required): Output file path. The extension is replaced with the returned format.
- `--aspect`: Named shortcut (`square`, `landscape`, `portrait`, `ultrawide`, `banner`, `skyscraper`) or ratio (`1:1`, `1:4`, `1:8`, `2:3`, `3:2`, `3:4`, `4:1`, `4:3`, `4:5`, `5:4`, `8:1`, `9:16`, `16:9`, `21:9`). Default: square for new images, the input image's shape for edits.
- `--model`: See the table. Default `nano-banana-3`.
- `--size`: `512` (Nano Banana 2 only), `1K` (default), `2K`, `4K`, `8K` (Nano Banana 3 only).
- `--thinking`: Nano Banana 3 and 2.1: `minimal`, `medium` (default), `high`. Nano Banana 2 and 2 Lite: `minimal` (default), `high`. Higher is slower and better for dense layouts.
- `--reference` (repeatable): Extra input image, such as a style, a logo, an object or a person. Say in the prompt what to take from it.
- `--edit` (repeatable): Image to change. The prompt describes the change.
- `--continue ID`: Continue an earlier interaction, to re-prompt a change without uploading the image again.
- `--search`: Ground the image in Google Web Search (current events, weather, prices). Not Nano Banana 2 Lite or legacy.
- `--image-search`: Use Google Image Search results as visual context (Nano Banana 3, 2.1, 2).
- `--video` (repeatable): YouTube URL or local video file as context, for thumbnails and posters (Nano Banana 3, 2.1, 2, 2 Lite).
- `--with-text`: Also ask for text (a story, captions, steps). Text and images are saved in order to a `.md` file next to the images. Use `--model nano-banana-pro`: Nano Banana 3 returns images only and puts captions inside the images.

Nano Banana 3 only:
- `--background transparent|opaque|auto`: `transparent` returns an RGBA PNG.
- `--format png|jpeg`: Output format. Default: PNG for transparent images and mask edits, JPEG otherwise.
- `--mask PATH`: Hard mask edit of the one `--edit` image. White pixels change, black pixels stay exactly as they are.
- `--upscale`: Upscale the `--edit` images (1 to 14, no prompt) to `--size 2K` (default), `4K` or `8K`.
- `--svg`: Make a layered, editable SVG (live `<text>`, `<g>` groups) plus a flattened PNG preview.

### Examples

**New image (Nano Banana 3, default):**
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --prompt "A vibrant infographic about photosynthesis, kids' cookbook style" \
  --output "/path/to/infographic" \
  --aspect 16:9 --size 2K
```

**Edit an image:**
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --edit "/path/to/photo.jpg" \
  --prompt "Make the sky a stormy dusk. Change nothing else." \
  --output "/path/to/photo-stormy"
```

**Re-prompt the last result** (use the `Interaction ID:` the previous run printed):
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --continue "v1_Chd..." \
  --prompt "Now translate the text to Spanish. Do not change any other element." \
  --output "/path/to/infographic-es"
```

**Transparent asset** (icons, stickers, sprites, game art):
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --prompt "A brass steampunk compass game icon with crisp silhouette edges" \
  --background transparent \
  --output "/path/to/compass-icon"
```
For transparency, describe only the subject. Do not write "checkerboard", "white background" or "solid background" in the prompt: the model can paint them in.

**Remove a background / cut out an object:**
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --edit "/path/to/kitchen.jpg" \
  --prompt "Extract only the red espresso machine onto a transparent background. Keep its original canvas position, scale and edge detail." \
  --background transparent \
  --output "/path/to/espresso-machine"
```
For a centered catalog cutout, say "Center the isolated object on the canvas with even transparent margins" instead.

**Mask edit** (exact control of what changes):
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --edit "/path/to/photo.png" \
  --mask "/path/to/mask.png" \
  --prompt "Replace the mug with a matte terracotta mug, matching the lighting" \
  --output "/path/to/photo-new-mug"
```
The mask must be the same size as the base image. A grayscale mask is thresholded at 50%. A PNG with transparency also works: its opaque area becomes the editable area. The base image should be 512x512 to 2K.

**Upscale:**
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --upscale --edit "/path/to/draft.jpg" --size 4K \
  --output "/path/to/final"
```
`8K` needs a 2K or larger input; upscale a 1K image to 2K first. `--upscale --continue ID` upscales the images of an earlier interaction.

**Layered SVG:**
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --svg --prompt "A minimalist mid-century jazz festival poster, title 'PARIS JAZZ 2026'" \
  --aspect 3:4 --output "/path/to/poster"
```
Saves `poster.svg` and `poster-preview.png`.

**Grounded in current information:**
```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --prompt "The 5-day weather forecast for San Francisco as a clean chart" \
  --search --aspect 16:9 --output "/path/to/weather"
```
When the API returns search suggestions, the script saves them as `<output>-search-suggestions.html`. Google's terms require showing them with grounded images that are published.

**Other models:**
```bash
# Cheapest drafts
uv run "${SKILL_DIR}/scripts/image.py" --model nano-banana-2-lite --prompt "A minimalist logo" --output "/path/to/logo"
# Heavy text rendering
uv run "${SKILL_DIR}/scripts/image.py" --model nano-banana-pro --size 2K --prompt "A detailed menu board" --output "/path/to/menu"
# 512px thumbnails
uv run "${SKILL_DIR}/scripts/image.py" --model nano-banana-2 --size 512 --prompt "A tiny app icon" --output "/path/to/icon"
```

### Using Reference Images

```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --prompt "Combine the color palette of the first image with the composition of the second" \
  --output "/path/to/output" \
  --reference "/path/to/style-ref.png" \
  --reference "/path/to/composition-ref.png"
```

`--edit` and `--reference` can be used together. The edit images come first, then the references, and the script tells the model which image is which (for example "Image 1 is the image to edit. Image 2 is a reference image."). Say in the prompt what to take from each reference.

### Putting a Real Person in an Image

Give the photo with `--reference` and say in the prompt that the person in it is the subject:

```bash
uv run "${SKILL_DIR}/scripts/image.py" \
  --video "https://youtu.be/VIDEO_ID" \
  --reference "/path/to/portrait.jpg" \
  --prompt "A bold YouTube thumbnail for this video. The presenter is the person in the reference photo." \
  --aspect 16:9 --size 2K --output "/path/to/thumbnail"
```

For a good likeness:
- Name the person's main features in the prompt (hair color and style, eye color, glasses, skin, facial hair) and say "The person must be clearly recognizable as the person in the reference photo".
- Use `--thinking high`.
- Ask for a view and expression close to the photo (front view, natural smile). Side angles and big expressions (gasping, wide-open mouth) make the face drift.
- Have the model draw the person new. `--continue`, mask edits and layer edits keep the old person's pose and face shape, so the likeness stays weak.

To put the person into an image that already exists, split it into layers, hide the old person's layer and `add` a new layer with `--reference` just above the background (see [layers.md](layers.md#putting-a-real-person-into-an-image)).

**Reference image limits (14 images in total):**
- Nano Banana 3, 2.1 and 2: up to 10 object images + up to 4 character images
- Nano Banana Pro: up to 6 object images + up to 5 character images + up to 3 style images
- Nano Banana 2 Lite: not optimized for multiple references
- Nano Banana (legacy): up to 3 reference images

## Layers (Nano Banana 3)

To split an image into layers, change one element without touching the rest, add new elements, hide, reorder or revert layers, use `scripts/layers.py`. Read [layers.md](layers.md) for the full workflow before the first layer task.

Short version:
```bash
uv run "${SKILL_DIR}/scripts/layers.py" split --image poster.png --out poster-layers \
  --layers "fox=the sleeping red fox" "tree=the tree and lantern" "title=the FOX HILL title"
uv run "${SKILL_DIR}/scripts/layers.py" edit --dir poster-layers --layer fox --prompt "Make it an arctic fox"
```

## Other Nano Banana 3 Abilities (prompt recipes)

Use `--edit` with `--format png` and `--thinking high` (PNG keeps exact colors so the maps can be decoded; Google's [visual perception guide](https://aistudio.google.com/learn/visual-perception-with-nano-banana-3) has full prompts):
- **Instance segmentation:** "Segment each [object] in a distinct solid color, the other pixels solid black. No gradients, no borders."
- **Depth map:** "Produce a metric depth map using a continuous rainbow gradient: black at 0m, red at 0.8m, yellow at 1.83m, green at 3.23m, cyan at 5.28m, blue at 8.71m, magenta at 16.5m, white at infinity. No original colors, textures or shadows."
- **Surface normals:** "Generate a camera-space 3D surface normal map aligned 1:1 with every pixel (+x right, +y up, +z toward viewer), stripping all lighting, shadows and textures."
- **Crowded scenes:** To pick one object among similar ones, send the clean image and a copy with a red box around the target as two `--edit` images, and ask for the object marked in image 2, taken from image 1.

## Step 2: Integrate with Frontend Design

After generating images, incorporate them into frontend code:

**HTML/CSS:**
```html
<img src="./generated-hero.jpg" alt="Description" class="hero-image" />
```

**React:**
```jsx
import heroImage from './assets/generated-hero.jpg';
<img src={heroImage} alt="Description" className="hero-image" />
```

**CSS Background:**
```css
.hero-section {
  background-image: url('./generated-hero.jpg');
  background-size: cover;
  background-position: center;
}
```

## Crafting Effective Prompts

Write detailed, specific prompts for best results:

**Good prompt:**
> A minimalist geometric pattern with overlapping translucent circles in coral, teal, and gold on a deep navy background, suitable for a modern fintech landing page hero section

**Avoid vague prompts:**
> A nice background image

### Prompt Elements to Include

1. **Subject**: What the image depicts
2. **Style**: Artistic style (minimalist, abstract, photorealistic, illustrated)
3. **Colors**: Specific color palette matching the design system
4. **Mood**: Atmosphere (professional, playful, elegant, bold)
5. **Context**: How it will be used (hero image, icon, texture, illustration)
6. **Technical**: Aspect ratio needs, transparency requirements

For edits, say what must NOT change ("Change nothing else", "Keep the camera angle identical").

## Integration with Frontend-Design Skill

When used alongside the frontend-design skill:

1. **Plan the visual hierarchy** - Identify where generated images add value
2. **Match the aesthetic** - Ensure prompts align with the chosen design direction (brutalist, minimalist, maximalist, etc.)
3. **Generate images first** - Create visual assets before coding the frontend
4. **Reference in code** - Use relative paths to generated images in your HTML/CSS/React

## Output Location

By default, save generated images to the project's assets directory:
- `./assets/` for simple HTML projects
- `./src/assets/` or `./public/` for React/Vue projects
- Use descriptive filenames: `hero-abstract-gradient`, `icon-user-avatar` (the script adds the extension)
