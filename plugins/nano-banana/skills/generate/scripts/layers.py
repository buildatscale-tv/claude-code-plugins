#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "google-genai>=3.8",
#     "pillow",
# ]
# ///
"""
Split an image into layers with Nano Banana 3, then change one layer at a time
and re-composite.

Usage:
    uv run layers.py split --image poster.png --out poster-layers \\
        --layers "fox=the sleeping red fox" "tree=the tree and lantern" "title=the FOX HILL title"
    uv run layers.py list --dir poster-layers
    uv run layers.py edit --dir poster-layers --layer fox --prompt "Make it an arctic fox with white fur"
    uv run layers.py edit --dir poster-layers --layer background --prompt "Make the sky a warm sunset"
    uv run layers.py add --dir thumb-layers --name me --at 1 --reference me.jpg --prompt "The person in image 2 as the presenter, on the right"
    uv run layers.py add --dir poster-layers --name moon --prompt "A big full moon in the upper left sky" --below title
    uv run layers.py hide --dir poster-layers --layer title
    uv run layers.py show --dir poster-layers --layer title
    uv run layers.py remove --dir poster-layers --layer moon
    uv run layers.py move --dir poster-layers --layer fox --to 3
    uv run layers.py revert --dir poster-layers --layer fox
    uv run layers.py mask --dir poster-layers --layer fox --output fox-mask.png
    uv run layers.py composite --dir poster-layers --output final.png

Layer 0 is always the background. Every command that changes a layer writes a new
composite.png in the layers folder. Edits never overwrite a file: each version is
kept, so revert can go back.
"""

import argparse
import json
import math
import os
import re
import sys
from io import BytesIO

from PIL import Image, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import image as nb  # noqa: E402

MANIFEST = "layers.json"
COMPOSITE = "composite.png"
MIN_LAYERS = 3  # background + 2 elements
MAX_LAYERS = 6  # background + 5 elements


# ---------- manifest ----------

def manifest_path(folder: str) -> str:
    return os.path.join(folder, MANIFEST)


def load_manifest(folder: str) -> dict:
    path = manifest_path(folder)
    if not os.path.exists(path):
        nb.fail(f"No {MANIFEST} in {folder}. Run 'layers.py split' first.")
    with open(path) as f:
        return json.load(f)


def save_manifest(folder: str, manifest: dict) -> None:
    with open(manifest_path(folder), "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-")
    return slug or "layer"


def unique_id(manifest: dict, wanted: str) -> str:
    taken = {layer["id"] for layer in manifest["layers"]}
    candidate, n = wanted, 2
    while candidate in taken:
        candidate = f"{wanted}-{n}"
        n += 1
    return candidate


def find_layer(manifest: dict, ref: str) -> int:
    """Find a layer by index, id or name (case-insensitive)."""
    layers = manifest["layers"]
    if ref.isdigit():
        index = int(ref)
        if index >= len(layers):
            nb.fail(f"No layer {index}. Layers are 0 to {len(layers) - 1}.")
        return index
    wanted = ref.strip().lower()
    for index, layer in enumerate(layers):
        if wanted in (layer["id"].lower(), layer["name"].lower()):
            return index
    names = ", ".join(f"{i}={layer['id']}" for i, layer in enumerate(layers))
    nb.fail(f"No layer named '{ref}'. Layers: {names}")


def parse_layer_arg(value: str) -> tuple[str, str]:
    """'fox=the sleeping red fox' -> ('fox', 'the sleeping red fox'); 'the moon' -> ('the moon', 'the moon')."""
    if "=" in value:
        name, description = value.split("=", 1)
        name, description = name.strip(), description.strip()
        if name and description:
            return name, description
    return value.strip(), value.strip()


# ---------- images ----------

def layer_image(folder: str, layer: dict) -> Image.Image:
    with Image.open(os.path.join(folder, layer["file"])) as img:
        return img.convert("RGBA")


def fit_canvas(img: Image.Image, canvas: tuple[int, int], label: str) -> Image.Image:
    if img.size != canvas:
        nb.note(f"{label} came back at {img.size[0]}x{img.size[1]}; resized to the {canvas[0]}x{canvas[1]} canvas.")
        img = img.resize(canvas, Image.Resampling.LANCZOS)
    return img


def composite(folder: str, manifest: dict) -> Image.Image:
    canvas = tuple(manifest["canvas"])
    result = Image.new("RGBA", canvas, (0, 0, 0, 0))
    for layer in manifest["layers"]:
        if layer["visible"]:
            img = layer_image(folder, layer)
            if img.size != canvas:
                img = img.resize(canvas, Image.Resampling.LANCZOS)
            result = Image.alpha_composite(result, img)
    return result


def write_composite(folder: str, manifest: dict) -> str:
    path = os.path.join(folder, COMPOSITE)
    composite(folder, manifest).save(path, "PNG")
    return path


def save_layer(folder: str, img: Image.Image, filename: str, opaque: bool) -> None:
    (img.convert("RGB") if opaque else img.convert("RGBA")).save(os.path.join(folder, filename), "PNG")


def closest_aspect(width: int, height: int, ratios: list[str]) -> str:
    target = math.log(width / height)

    def distance(ratio: str) -> float:
        a, b = (int(x) for x in ratio.split(":"))
        return abs(math.log(a / b) - target)

    return min(ratios, key=distance)


def size_tier(width: int, height: int) -> str:
    """Pick the output tier closest to the source's pixel count (1K ~1 MP, 2K ~4 MP, 4K ~16 MP)."""
    area = width * height
    if area <= 2_100_000:
        return "1K"
    if area <= 8_400_000:
        return "2K"
    return "4K"


def single_result(interaction, what: str) -> Image.Image:
    images, texts, _ = nb.collect_outputs(interaction)
    for text in texts:
        print(f"Model response: {text}")
    if not images:
        nb.fail(f"No image came back for {what}.")
    if len(images) > 1:
        nb.note(f"The model returned {len(images)} images for {what}; using the last one.")
    return Image.open(BytesIO(images[-1][1]))


def model_spec(manifest: dict, override: str | None) -> dict:
    _, spec = nb.resolve_model(override or manifest.get("model_key", nb.DEFAULT_MODEL))
    if not spec["nb3"]:
        nb.fail(f"Layer work needs Nano Banana 3. {spec['label']} cannot do it.")
    return spec


def describe(layer: dict) -> str:
    return layer.get("description") or layer["name"]


def extra_images(args, blocks: list) -> str:
    """Add --reference images after the blocks so far; return the sentence that names them."""
    references = args.references or []
    if len(blocks) + len(references) > nb.MAX_INPUT_IMAGES:
        nb.fail(f"Too many images: the model takes at most {nb.MAX_INPUT_IMAGES}.")
    first = len(blocks) + 1
    roles = ["reference"] * len(references)
    for path in references:
        blocks.append(nb.image_block_from_path(path))
    return (" " + nb.describe_inputs(roles, first)) if roles else ""


def print_layers(folder: str, manifest: dict) -> None:
    width, height = manifest["canvas"]
    print(f"Layers in {folder} ({manifest['aspect_ratio']}, {manifest['image_size']}, {width}x{height}), bottom to top:")
    for index, layer in enumerate(manifest["layers"]):
        state = "visible" if layer["visible"] else "hidden "
        versions = len(layer["history"])
        extra = f"  ({versions} versions)" if versions > 1 else ""
        print(f"  {index}  {layer['id']:<16} {state}  {layer['file']}{extra}")


def finish(folder: str, manifest: dict, message: str) -> None:
    save_manifest(folder, manifest)
    path = write_composite(folder, manifest)
    print(message)
    print_layers(folder, manifest)
    print(f"Composite saved to: {path}")


# ---------- commands ----------

def cmd_split(args) -> None:
    model_key, spec = nb.resolve_model(args.model)
    if not spec["nb3"]:
        nb.fail(f"Layer splitting needs Nano Banana 3. {spec['label']} cannot do it.")

    elements = [parse_layer_arg(value) for value in args.layers]
    total = len(elements) + 1
    if not MIN_LAYERS <= total <= MAX_LAYERS:
        nb.fail(
            f"Give 2 to 5 --layers. With the background that makes {MIN_LAYERS} to {MAX_LAYERS} layers, "
            f"the range the model supports. You gave {len(elements)}."
        )

    folder = args.out
    if os.path.exists(manifest_path(folder)) and not args.force:
        nb.fail(f"{folder} already has layers. Use another --out, or --force to replace them.")

    data, mime, (width, height) = nb.load_image_bytes(args.image)
    aspect = nb.resolve_aspect(args.aspect) if args.aspect else closest_aspect(width, height, spec["aspect_ratios"])
    size = args.size or size_tier(width, height)

    lines = [
        f"Decompose this image into {total} separate full-canvas registered layers, keeping every "
        "element at its EXACT original pixel coordinates and scale (do not re-center, enlarge, or crop any layer):",
        "(1) the clean background, with only the elements listed below removed and the area behind them "
        "fully inpainted; everything else stays in the background",
    ]
    for number, (_, description) in enumerate(elements, start=2):
        lines.append(f"({number}) {description}, isolated at its exact original position and size on a transparent background")
    prompt = " ".join([lines[0], "; ".join(lines[1:]) + "."])
    if args.prompt:
        prompt += f" {args.prompt}"

    print(
        f"Splitting {args.image} into {total} layers with {spec['label']} ({aspect}, {size}, "
        f"thinking {args.thinking}). This can take a few minutes...",
        file=sys.stderr,
    )
    client = nb.get_client()
    interaction = nb.create_interaction(
        client,
        spec,
        [nb.image_block(data, mime), nb.text_block(prompt)],
        aspect=aspect,
        size=size,
        thinking=args.thinking,
        mime="image/png",
    )
    images, texts, _ = nb.collect_outputs(interaction)
    for text in texts:
        print(f"Model response: {text}")
    if len(images) < 2:
        nb.fail(f"The model returned {len(images)} image(s), not layers. Try --thinking high or name the elements more clearly.")
    if len(images) != total:
        nb.note(f"Asked for {total} layers, got {len(images)}. Check the layers and rename them if they do not match.")

    os.makedirs(folder, exist_ok=True)
    background = Image.open(BytesIO(images[0][1]))
    canvas = background.size
    manifest = {
        "version": 1,
        "source": os.path.abspath(args.image),
        "model_key": model_key,
        "aspect_ratio": aspect,
        "image_size": size,
        "canvas": list(canvas),
        "layers": [],
    }
    for index, (_, blob) in enumerate(images):
        if index == 0:
            name, description, role = "background", "the background", "background"
        elif index <= len(elements):
            name, description = elements[index - 1]
            role = "element"
        else:
            name, description, role = f"extra-{index}", f"extra element {index}", "element"
        layer_id = unique_id(manifest, slugify(name))
        img = fit_canvas(Image.open(BytesIO(blob)), canvas, f"Layer {index} ({layer_id})")
        filename = f"{layer_id}.png"
        save_layer(folder, img, filename, opaque=(role == "background"))
        manifest["layers"].append(
            {
                "id": layer_id,
                "name": name,
                "description": description,
                "role": role,
                "file": filename,
                "visible": True,
                "history": [filename],
                "prompts": [],
            }
        )

    finish(folder, manifest, f"Split into {len(images)} layers.")
    if getattr(interaction, "id", None):
        print(f"Interaction ID: {interaction.id}")


def cmd_list(args) -> None:
    manifest = load_manifest(args.dir)
    print_layers(args.dir, manifest)


def cmd_edit(args) -> None:
    folder = args.dir
    manifest = load_manifest(folder)
    spec = model_spec(manifest, args.model)
    index = find_layer(manifest, args.layer)
    layer = manifest["layers"][index]
    canvas = tuple(manifest["canvas"])
    width, height = canvas
    current = layer_image(folder, layer)

    if layer["role"] == "background":
        others = [describe(item) for item in manifest["layers"] if item["role"] != "background"]
        prompt = (
            f"This is the background layer of a layered composition, {width}x{height} pixels. "
            + (f"These elements sit on separate layers above it, so do not paint them in: {'; '.join(others)}. " if others else "")
            + f"Change: {args.prompt}. Keep the camera angle, perspective, horizon line and layout the same "
            "unless the change asks otherwise."
        )
        blocks = [nb.image_block_from_pil(current)]
        background = "opaque"
    else:
        prompt = (
            f"Image 1 is one layer of a layered composition: {describe(layer)}, on a full-canvas "
            f"{width}x{height} transparent background. Change only this element: {args.prompt}. "
            "Keep it at the same position and scale on the canvas unless the change says to move or resize it. "
            "Keep every other pixel fully transparent. Do not add a background or any other element."
        )
        blocks = [nb.image_block_from_pil(current)]
        if args.scene:
            blocks.append(nb.image_block_from_pil(composite(folder, manifest)))
            prompt += (
                " Image 2 is the full composed scene, for reference only: match its art style and lighting, "
                "but return only the edited element from image 1 on a transparent background."
            )
        background = "transparent"
    prompt += extra_images(args, blocks)
    blocks.append(nb.text_block(prompt))

    print(f"Editing layer {index} ({layer['id']}) with {spec['label']}...", file=sys.stderr)
    client = nb.get_client()
    interaction = nb.create_interaction(
        client,
        spec,
        blocks,
        aspect=manifest["aspect_ratio"],
        size=manifest["image_size"],
        thinking=args.thinking,
        background=background,
        mime="image/png",
    )
    img = fit_canvas(single_result(interaction, f"layer {layer['id']}"), canvas, f"Layer {layer['id']}")

    version = len(layer["history"]) + 1
    while os.path.exists(os.path.join(folder, f"{layer['id']}.v{version}.png")):
        version += 1  # a reverted version keeps its file
    filename = f"{layer['id']}.v{version}.png"
    save_layer(folder, img, filename, opaque=(layer["role"] == "background"))
    layer["file"] = filename
    layer["history"].append(filename)
    layer["prompts"].append(args.prompt)
    finish(folder, manifest, f"Edited layer {index} ({layer['id']}): saved {filename}.")
    if getattr(interaction, "id", None):
        print(f"Interaction ID: {interaction.id}")


def insert_position(manifest: dict, args) -> int:
    count = len(manifest["layers"])
    if args.below:
        position = find_layer(manifest, args.below)
    elif args.above:
        position = find_layer(manifest, args.above) + 1
    elif args.at is not None:
        position = args.at
    else:
        position = count
    if position < 1:
        nb.fail("A new layer cannot go below the background (layer 0).")
    return min(position, count)


def cmd_add(args) -> None:
    folder = args.dir
    manifest = load_manifest(folder)
    spec = model_spec(manifest, args.model)
    if len(manifest["layers"]) >= 20:
        nb.note("This composition already has many layers; the composite can get crowded.")
    position = insert_position(manifest, args)
    canvas = tuple(manifest["canvas"])
    width, height = canvas

    prompt = (
        f"Image 1 is the current scene, {width}x{height} pixels. Create one new full-canvas layer for it that "
        f"contains only: {args.prompt}. Place it where it belongs in the scene at the right scale, match the "
        "scene's art style, colors and lighting, and keep every other pixel fully transparent. "
        "Do not include anything that is already in the scene."
    )
    blocks = [nb.image_block_from_pil(composite(folder, manifest))]
    prompt += extra_images(args, blocks)
    blocks.append(nb.text_block(prompt))

    print(f"Creating layer '{args.name}' with {spec['label']}...", file=sys.stderr)
    client = nb.get_client()
    interaction = nb.create_interaction(
        client,
        spec,
        blocks,
        aspect=manifest["aspect_ratio"],
        size=manifest["image_size"],
        thinking=args.thinking,
        background="transparent",
        mime="image/png",
    )
    img = fit_canvas(single_result(interaction, f"new layer {args.name}"), canvas, f"Layer {args.name}")

    layer_id = unique_id(manifest, slugify(args.name))
    filename = f"{layer_id}.png"
    save_layer(folder, img, filename, opaque=False)
    manifest["layers"].insert(
        position,
        {
            "id": layer_id,
            "name": args.name,
            "description": args.prompt,
            "role": "element",
            "file": filename,
            "visible": True,
            "history": [filename],
            "prompts": [args.prompt],
        },
    )
    finish(folder, manifest, f"Added layer {position} ({layer_id}).")
    if getattr(interaction, "id", None):
        print(f"Interaction ID: {interaction.id}")


def cmd_visibility(args, visible: bool) -> None:
    manifest = load_manifest(args.dir)
    index = find_layer(manifest, args.layer)
    layer = manifest["layers"][index]
    layer["visible"] = visible
    finish(args.dir, manifest, f"Layer {index} ({layer['id']}) is now {'visible' if visible else 'hidden'}.")


def cmd_remove(args) -> None:
    manifest = load_manifest(args.dir)
    index = find_layer(manifest, args.layer)
    layer = manifest["layers"][index]
    if layer["role"] == "background":
        nb.fail("The background cannot be removed. Use 'hide' to leave it out of the composite.")
    del manifest["layers"][index]
    finish(args.dir, manifest, f"Removed layer {index} ({layer['id']}). Its files stay in the folder.")


def cmd_move(args) -> None:
    manifest = load_manifest(args.dir)
    index = find_layer(manifest, args.layer)
    layer = manifest["layers"][index]
    if layer["role"] == "background":
        nb.fail("The background stays at the bottom (layer 0).")
    last = len(manifest["layers"]) - 1
    if args.to is not None:
        target = args.to
    elif args.up:
        target = index + 1
    elif args.down:
        target = index - 1
    else:
        nb.fail("Give --to N, --up or --down.")
    if not 1 <= target <= last:
        nb.fail(f"Layer {layer['id']} can move to positions 1 to {last} (0 is the background).")
    manifest["layers"].insert(target, manifest["layers"].pop(index))
    finish(args.dir, manifest, f"Moved {layer['id']} from {index} to {target}.")


def cmd_revert(args) -> None:
    manifest = load_manifest(args.dir)
    index = find_layer(manifest, args.layer)
    layer = manifest["layers"][index]
    if len(layer["history"]) <= args.steps:
        nb.fail(f"Layer {layer['id']} has {len(layer['history'])} version(s); cannot go back {args.steps}.")
    for _ in range(args.steps):
        layer["history"].pop()
        if layer["prompts"]:
            layer["prompts"].pop()
    layer["file"] = layer["history"][-1]
    finish(args.dir, manifest, f"Layer {index} ({layer['id']}) is back to {layer['file']}.")


def cmd_mask(args) -> None:
    manifest = load_manifest(args.dir)
    index = find_layer(manifest, args.layer)
    layer = manifest["layers"][index]
    if layer["role"] == "background":
        nb.fail("Make masks from element layers. The background covers the whole canvas.")
    alpha = layer_image(args.dir, layer).getchannel("A")
    mask = alpha.point(lambda v: 255 if v >= 16 else 0, mode="L")
    if args.grow > 0:
        mask = mask.filter(ImageFilter.MaxFilter(args.grow * 2 + 1))
    if mask.getextrema()[1] != 255:
        nb.fail(f"Layer {layer['id']} is empty; no mask to make.")
    output_dir = os.path.dirname(args.output)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    mask.save(args.output, "PNG")
    print(f"Mask saved to: {args.output} (white = {layer['id']}, grown {args.grow}px)")
    print(f"Use it with: image.py --edit {os.path.join(args.dir, COMPOSITE)} --mask {args.output} --prompt \"...\"")


def cmd_composite(args) -> None:
    manifest = load_manifest(args.dir)
    path = write_composite(args.dir, manifest)
    print(f"Composite saved to: {path}")
    if args.output:
        img = composite(args.dir, manifest)
        output_dir = os.path.dirname(args.output)
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
        if os.path.splitext(args.output)[1].lower() in (".jpg", ".jpeg"):
            flat = Image.new("RGB", img.size, (255, 255, 255))
            flat.paste(img, mask=img.getchannel("A"))
            flat.save(args.output, "JPEG", quality=95)
        else:
            img.save(args.output)
        print(f"Composite saved to: {args.output}")


# ---------- CLI ----------

def main() -> None:
    parser = argparse.ArgumentParser(description="Layer editing with Nano Banana 3")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_dir(p):
        p.add_argument("--dir", required=True, help="Layers folder made by 'split'")

    def add_layer(p):
        p.add_argument("--layer", required=True, help="Layer index, id or name (see 'list')")

    def add_extras(p):
        p.add_argument("--reference", action="append", dest="references",
                       help="Reference image for style, composition, or content (repeatable)")

    def add_model(p, default=None):
        p.add_argument("--model", choices=nb.MODEL_CHOICES, default=default, help="Model (must be Nano Banana 3)")

    p = sub.add_parser("split", help="Split an image into a background and 2 to 5 element layers")
    p.add_argument("--image", required=True, help="Image to split")
    p.add_argument("--out", required=True, help="Folder for the layers")
    p.add_argument(
        "--layers",
        required=True,
        nargs="+",
        help="2 to 5 elements, bottom to top. 'name=description' or just a description.",
    )
    p.add_argument("--prompt", help="Extra instructions for the split")
    p.add_argument("--aspect", choices=list(nb.ASPECT_ALIASES.keys()) + nb.ALL_ASPECT_RATIOS, help="Default: closest to the image")
    p.add_argument("--size", choices=["1K", "2K", "4K", "8K"], help="Default: closest to the image's pixel count")
    p.add_argument("--thinking", choices=["minimal", "medium", "high"], default="high", help="Default: high")
    p.add_argument("--force", action="store_true", help="Replace layers already in --out")
    add_model(p, nb.DEFAULT_MODEL)
    p.set_defaults(func=cmd_split)

    p = sub.add_parser("list", help="List the layers")
    add_dir(p)
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("edit", help="Re-prompt one layer; the others stay as they are")
    add_dir(p)
    add_layer(p)
    p.add_argument("--prompt", required=True, help="The change to make to this layer")
    p.add_argument("--scene", action="store_true", help="Also send the full composite so the edit matches the scene")
    p.add_argument("--thinking", choices=["minimal", "medium", "high"], default=None)
    add_extras(p)
    add_model(p)
    p.set_defaults(func=cmd_edit)

    p = sub.add_parser("add", help="Create a new element layer that fits the scene")
    add_dir(p)
    p.add_argument("--name", required=True, help="Short name for the new layer")
    p.add_argument("--prompt", required=True, help="What the layer contains and where it goes")
    where = p.add_mutually_exclusive_group()
    where.add_argument("--below", help="Put it just below this layer")
    where.add_argument("--above", help="Put it just above this layer")
    where.add_argument("--at", type=int, help="Put it at this index (1 = just above the background)")
    p.add_argument("--thinking", choices=["minimal", "medium", "high"], default=None)
    add_extras(p)
    add_model(p)
    p.set_defaults(func=cmd_add)

    for name, visible in (("hide", False), ("show", True)):
        p = sub.add_parser(name, help=f"{name.capitalize()} a layer in the composite")
        add_dir(p)
        add_layer(p)
        p.set_defaults(func=lambda a, v=visible: cmd_visibility(a, v))

    p = sub.add_parser("remove", help="Take a layer out (its files stay on disk)")
    add_dir(p)
    add_layer(p)
    p.set_defaults(func=cmd_remove)

    p = sub.add_parser("move", help="Change a layer's stacking position")
    add_dir(p)
    add_layer(p)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--to", type=int, help="New index (1 = just above the background)")
    group.add_argument("--up", action="store_true", help="One step toward the top")
    group.add_argument("--down", action="store_true", help="One step toward the background")
    p.set_defaults(func=cmd_move)

    p = sub.add_parser("revert", help="Go back to an earlier version of a layer")
    add_dir(p)
    add_layer(p)
    p.add_argument("--steps", type=int, default=1, help="How many versions to go back. Default: 1")
    p.set_defaults(func=cmd_revert)

    p = sub.add_parser("mask", help="Make a binary mask from a layer, for image.py --mask")
    add_dir(p)
    add_layer(p)
    p.add_argument("--output", required=True, help="Mask PNG path")
    p.add_argument("--grow", type=int, default=6, help="Pixels to grow the mask past the layer's edge. Default: 6")
    p.set_defaults(func=cmd_mask)

    p = sub.add_parser("composite", help="Rebuild composite.png, and optionally save a copy")
    add_dir(p)
    p.add_argument("--output", help="Also save the composite here (.png, or .jpg on white)")
    p.set_defaults(func=cmd_composite)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
