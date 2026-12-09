# Layers with Nano Banana 3

`scripts/layers.py` splits an image into a background and 2 to 5 element layers, then lets you change one layer at a time. Every layer is a full-canvas PNG at its original position, so the layers stack back into the scene.

All commands run as:

```bash
uv run "${SKILL_DIR}/scripts/layers.py" <command> [options]
```

## Workflow

1. **Look at the image first.** Read the image and decide which elements to separate. Name each element precisely ("the sleeping red fox", not "animal"). Listing the elements gives much cleaner layers than a vague "split into layers".
2. **Split** it into a layers folder.
3. **Show the user** `composite.png` (and the layer files if they want to check the cutouts).
4. **Change single layers** with `edit`, `add`, `hide`, `show`, `move`, `remove` and `revert`. Each command rebuilds `composite.png`.
5. **Export** the result with `composite --output`.

If the image does not exist yet, generate it first with `image.py`, then split it.

## split

```bash
uv run "${SKILL_DIR}/scripts/layers.py" split \
  --image poster.png --out poster-layers \
  --layers "fox=the sleeping red fox" "tree=the tree with the hanging lantern" "title=the 'FOX HILL' title lettering"
```

- `--layers`: 2 to 5 elements, from bottom to top. `name=description` sets a short name; a plain description is also accepted. The background is always layer 0 and holds everything not listed, with the listed elements removed and the space behind them filled in.
- `--prompt`: Extra split instructions, e.g. "Keep the stars in the background".
- `--aspect` / `--size`: Default to the closest match to the source image. Bigger sizes cost more per layer.
- `--thinking`: Default `high`, for tight alignment. `medium` is faster for simple scenes.
- `--force`: Replace an existing layers folder.

The folder then holds one PNG per layer, `layers.json` (the layer list), and `composite.png`. If the model returns a different number of layers than asked, the script says so; check the files and re-split with clearer names if needed.

## list

```bash
uv run "${SKILL_DIR}/scripts/layers.py" list --dir poster-layers
```

Shows index, id, visible or hidden, current file and version count. Layers can be given to other commands by index (`2`), id or name.

## edit: re-prompt one layer

```bash
uv run "${SKILL_DIR}/scripts/layers.py" edit --dir poster-layers --layer fox \
  --prompt "Make it an arctic fox with fluffy white fur, same pose"
uv run "${SKILL_DIR}/scripts/layers.py" edit --dir poster-layers --layer background \
  --prompt "Change the night sky to a warm sunset; keep the hills and plants"
```

- Only the target layer is sent to the model; the other layers do not change.
- An element layer stays transparent outside the element and keeps its position unless the prompt asks to move or resize it.
- The background stays opaque, and the model is told not to paint in the elements above it.
- `--scene`: Also send the full composite so the edit matches the scene's style and lighting. Use it when an edited element looks out of place.
- `--reference IMAGE` (repeatable): An extra image, such as a style, a logo or a photo of a person. Say in the prompt what to take from it. An edit keeps the old pose and face shape, so to swap one person for another, use `add` (see below).
- Each edit saves a new version (`fox.v2.png`, `fox.v3.png`); old versions stay on disk.

## add: a new element layer

```bash
uv run "${SKILL_DIR}/scripts/layers.py" add --dir poster-layers --name owl \
  --prompt "a small brown owl perched on the left branch of the tree, next to the lantern" --above tree
```

The model sees the current composite and draws only the new element, placed in the scene, on a transparent layer. Position with `--above LAYER`, `--below LAYER` or `--at INDEX` (default: top). `--reference` works as with `edit`, e.g. to add a real person to the scene.

### Putting a Real Person into an Image

To replace a person with the user (or anyone with a photo), hide the old person and draw a new one. This gives a much better likeness than editing the old person's layer:

```bash
uv run "${SKILL_DIR}/scripts/layers.py" hide --dir thumb-layers --layer presenter
uv run "${SKILL_DIR}/scripts/layers.py" add --dir thumb-layers --name me --at 1 \
  --reference portrait.jpg --thinking high \
  --prompt "The person from the reference photo as the presenter on the right side, from the waist up, head near the top right, one hand raised palm-up toward the title. Black hoodie, excited open smile. The person must be clearly recognizable as the person in the reference photo: short spiky blond hair, blue eyes, black rectangular glasses."
```

- `--at 1` puts the person just above the background, so the title and other overlays stay on top of them.
- Name the person's main features in the prompt, and ask for a view close to the photo. Side angles and big expressions make the face drift.
- The old layer stays hidden in the stack. `remove` it when you are happy with the result.

## hide, show, remove, move

```bash
uv run "${SKILL_DIR}/scripts/layers.py" hide --dir poster-layers --layer title
uv run "${SKILL_DIR}/scripts/layers.py" show --dir poster-layers --layer title
uv run "${SKILL_DIR}/scripts/layers.py" remove --dir poster-layers --layer owl
uv run "${SKILL_DIR}/scripts/layers.py" move --dir poster-layers --layer fox --to 3
uv run "${SKILL_DIR}/scripts/layers.py" move --dir poster-layers --layer fox --up
```

These make no API calls. The background stays at layer 0 and cannot be moved or removed (hide it for a transparent composite). `remove` keeps the layer's files on disk.

## revert

```bash
uv run "${SKILL_DIR}/scripts/layers.py" revert --dir poster-layers --layer fox
uv run "${SKILL_DIR}/scripts/layers.py" revert --dir poster-layers --layer fox --steps 2
```

## mask: exact edits on the flat image

```bash
uv run "${SKILL_DIR}/scripts/layers.py" mask --dir poster-layers --layer fox --output fox-mask.png --grow 6
uv run "${SKILL_DIR}/scripts/image.py" --edit poster-layers/composite.png --mask fox-mask.png \
  --prompt "Replace the fox with a sleeping raccoon" --output poster-raccoon
```

Makes a binary mask from a layer's shape (grown by `--grow` pixels). With `image.py --mask`, every pixel outside the mask stays exactly as it is. The result is a flat image, not a layer.

## composite

```bash
uv run "${SKILL_DIR}/scripts/layers.py" composite --dir poster-layers --output final.png
```

Rebuilds `composite.png` from the visible layers and saves a copy. A `.jpg` output is flattened onto white.

## Tips

- The background is regenerated as a whole, so pixels far from the removed elements can shift slightly. If the user needs those pixels byte-exact, use the `mask` method instead.
- Layer images are raster PNGs. For editable text, use `image.py --svg`, or render the text in HTML/CSS over the layers.
- For parallax or animation, use the layer PNGs directly: they share one canvas size, so they line up.
- Prototype at 1K with `--thinking medium`, then re-split at 2K or higher for the final asset.
