#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = [
#     "google-genai>=3.8",
#     "pillow",
# ]
# ///
"""
Generate and edit images with Google's Nano Banana models (Gemini image generation).

Usage:
    uv run image.py --prompt "A colorful abstract pattern" --output ./hero.png
    uv run image.py --prompt "Minimalist icon" --output ./icon.png --aspect landscape
    uv run image.py --prompt "Similar style image" --output ./new.png --reference ./existing.png
    uv run image.py --prompt "Make the sky stormy" --output ./stormy --edit ./photo.jpg
    uv run image.py --prompt "Replace the mug with a teapot" --output ./teapot --edit ./photo.png --mask ./mask.png
    uv run image.py --prompt "Brass compass game icon" --output ./icon --background transparent
    uv run image.py --upscale --edit ./draft.jpg --size 4K --output ./final
    uv run image.py --svg --prompt "Mid-century jazz poster" --output ./poster --aspect 3:4
    uv run image.py --prompt "Add a red scarf" --output ./v2 --continue <interaction id>
    uv run image.py --prompt "High quality art" --output ./art.png --model pro --size 2K

The output file's extension is set from the format the model returns (.jpg, .png or .svg),
so any extension you pass on --output is replaced.
"""

import argparse
import base64
import io
import mimetypes
import os
import sys
import time

from google import genai
from PIL import Image, ImageOps

TIMEOUT_MS = 600_000  # layer splits, 4K and 8K output can take several minutes

MIME_EXTENSIONS = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
    "image/svg+xml": ".svg",
}

PIL_MIME = {"PNG": "image/png", "JPEG": "image/jpeg", "WEBP": "image/webp"}

# Aspect ratios shared by every Nano Banana model
BASE_ASPECT_RATIOS = [
    "1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9",
]

# Extra ratios supported by Nano Banana 3, 2.1, 2 and 2 Lite
EXTENDED_ASPECT_RATIOS = ["1:4", "4:1", "1:8", "8:1"]

ALL_ASPECT_RATIOS = BASE_ASPECT_RATIOS + EXTENDED_ASPECT_RATIOS

# One entry per Nano Banana model. The key is what --model accepts.
# "nb3" marks the Nano Banana 3 features: alpha, layers, masks, upscale, SVG, PNG output.
MODELS = {
    "nano-banana-3": {
        "id": "gemini-nano-banana-3",
        "label": "Nano Banana 3",
        "aspect_ratios": ALL_ASPECT_RATIOS,
        "sizes": ["1K", "2K", "4K", "8K"],
        "thinking": ["minimal", "medium", "high"],
        "search": ["web_search", "image_search"],
        "video": True,
        "response_format": True,
        "nb3": True,
    },
    "nano-banana-2.1": {
        "id": "gemini-nano-banana-2.1",
        "label": "Nano Banana 2.1",
        "aspect_ratios": ALL_ASPECT_RATIOS,
        "sizes": ["1K", "2K", "4K"],
        "thinking": ["minimal", "medium", "high"],
        "search": ["web_search", "image_search"],
        "video": True,
        "response_format": True,
        "nb3": False,
    },
    "nano-banana-2": {
        "id": "gemini-3.1-flash-image",
        "label": "Nano Banana 2",
        "aspect_ratios": ALL_ASPECT_RATIOS,
        "sizes": ["512", "1K", "2K", "4K"],
        "thinking": ["minimal", "high"],
        "search": ["web_search", "image_search"],
        "video": True,
        "response_format": True,
        "nb3": False,
    },
    "nano-banana-2-lite": {
        "id": "gemini-3.1-flash-lite-image",
        "label": "Nano Banana 2 Lite",
        "aspect_ratios": ALL_ASPECT_RATIOS,
        "sizes": ["1K"],
        "thinking": ["minimal", "high"],
        "search": [],
        "video": True,
        "response_format": True,
        "nb3": False,
    },
    "nano-banana-pro": {
        "id": "gemini-3-pro-image",
        "label": "Nano Banana Pro",
        "aspect_ratios": BASE_ASPECT_RATIOS,
        "sizes": ["1K", "2K", "4K"],
        "thinking": [],  # always thinks, level not configurable
        "search": ["web_search"],
        "video": False,
        "response_format": True,
        "nb3": False,
    },
    "nano-banana": {
        "id": "gemini-2.5-flash-image",
        "label": "Nano Banana (legacy)",
        "aspect_ratios": BASE_ASPECT_RATIOS,
        "sizes": [],  # no image_size control, always ~1024px
        "thinking": [],
        "search": [],
        "video": False,
        "response_format": False,  # aspect ratio is steered through the prompt only
        "nb3": False,
    },
}

DEFAULT_MODEL = "nano-banana-3"

# Short names for --model, including the ones earlier versions of this skill used
MODEL_ALIASES = {
    "3": "nano-banana-3",
    "nb3": "nano-banana-3",
    "2.1": "nano-banana-2.1",
    "flash": "nano-banana",
    "2.5": "nano-banana",
    "pro": "nano-banana-pro",
    "3-pro": "nano-banana-pro",
    "2": "nano-banana-2",
    "3.1": "nano-banana-2",
    "lite": "nano-banana-2-lite",
    "2-lite": "nano-banana-2-lite",
    "3.1-lite": "nano-banana-2-lite",
}

MODEL_CHOICES = list(MODELS.keys()) + list(MODEL_ALIASES.keys())

# Named shortcuts for common aspect ratios
ASPECT_ALIASES = {
    "square": "1:1",
    "landscape": "16:9",
    "portrait": "9:16",
    "ultrawide": "21:9",
    "banner": "4:1",
    "skyscraper": "1:4",
}

# --size accepts these spellings; the value on the right is what we ask the API for
SIZE_ALIASES = {
    "512px": "512",
    "0.5K": "512",
}

SIZE_CHOICES = ["512", "512px", "0.5K", "1K", "2K", "4K", "8K"]

UPSCALE_SIZES = ["2K", "4K", "8K"]

MAX_INPUT_IMAGES = 14

# How the prompt names each kind of input image: (one image, several images)
ROLE_TEXT = {
    "edit": ("is the image to edit", "are the images to edit"),
    "mask": ("is the mask for image 1", "are masks"),
    "reference": ("is a reference image", "are reference images"),
}

ASPECT_DESCRIPTIONS = {
    "1:1": "Generate a square image (1:1 aspect ratio).",
    "1:4": "Generate a tall narrow image (1:4 aspect ratio).",
    "1:8": "Generate a very tall narrow image (1:8 aspect ratio).",
    "2:3": "Generate a tall image (2:3 aspect ratio).",
    "3:2": "Generate a wide image (3:2 aspect ratio).",
    "3:4": "Generate a tall image (3:4 aspect ratio).",
    "4:1": "Generate a wide panoramic image (4:1 aspect ratio).",
    "4:3": "Generate a landscape image (4:3 aspect ratio).",
    "4:5": "Generate a slightly tall image (4:5 aspect ratio).",
    "5:4": "Generate a slightly wide image (5:4 aspect ratio).",
    "8:1": "Generate a very wide panoramic image (8:1 aspect ratio).",
    "9:16": "Generate a portrait/tall image (9:16 aspect ratio).",
    "16:9": "Generate a landscape/wide image (16:9 aspect ratio).",
    "21:9": "Generate an ultrawide image (21:9 aspect ratio).",
}


def fail(message: str) -> None:
    print(f"Error: {message}", file=sys.stderr)
    sys.exit(1)


def note(message: str) -> None:
    print(f"Note: {message}", file=sys.stderr)


def resolve_model(model: str) -> tuple[str, dict]:
    """Resolve a --model value (canonical name or alias) to its spec."""
    key = MODEL_ALIASES.get(model, model)
    if key not in MODELS:
        fail(f"Unknown model '{model}'. Valid values: {', '.join(MODEL_CHOICES)}")
    return key, MODELS[key]


def resolve_aspect(aspect: str) -> str:
    """Resolve a named alias or direct ratio string to a ratio string."""
    return ASPECT_ALIASES.get(aspect, aspect)


def resolve_size(size: str) -> str:
    """Normalize a --size value to the spelling the API expects."""
    return SIZE_ALIASES.get(size, size)


def get_aspect_instruction(aspect_ratio: str) -> str:
    """Return aspect ratio instruction for the prompt."""
    return ASPECT_DESCRIPTIONS.get(
        aspect_ratio, f"Generate an image with {aspect_ratio} aspect ratio."
    )


def get_client():
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        fail("GEMINI_API_KEY environment variable not set")
    return genai.Client(
        api_key=api_key,
        http_options={"api_version": "v1beta", "timeout": TIMEOUT_MS},
    )


def load_image_bytes(path: str) -> tuple[bytes, str, tuple[int, int]]:
    """Read an image for upload. Returns (bytes, mime type, (width, height)).

    Camera images with an EXIF rotation, and formats the API does not take, are
    re-encoded as PNG so the pixels match what the user sees.
    """
    if not os.path.exists(path):
        fail(f"Image not found: {path}")
    try:
        with Image.open(path) as img:
            orientation = img.getexif().get(0x0112, 1)
            if orientation == 1 and img.format in PIL_MIME:
                size = img.size
                mime = PIL_MIME[img.format]
            else:
                fixed = ImageOps.exif_transpose(img)
                if fixed.mode not in ("RGB", "RGBA", "L", "LA", "P"):
                    fixed = fixed.convert("RGBA" if "A" in fixed.mode else "RGB")
                buf = io.BytesIO()
                fixed.save(buf, "PNG")
                return buf.getvalue(), "image/png", fixed.size
    except OSError as exc:
        fail(f"Cannot read image {path}: {exc}")
    with open(path, "rb") as f:
        return f.read(), mime, size


def image_block(data: bytes, mime: str, reference_type: str | None = None) -> dict:
    block = {
        "type": "image",
        "mime_type": mime,
        "data": base64.b64encode(data).decode("utf-8"),
    }
    if reference_type:
        block["annotations"] = [{"type": "image_metadata", "reference_type": reference_type}]
    return block


def image_block_from_path(path: str, reference_type: str | None = None) -> dict:
    data, mime, _ = load_image_bytes(path)
    return image_block(data, mime, reference_type)


def image_block_from_pil(img: Image.Image) -> dict:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return image_block(buf.getvalue(), "image/png")


def text_block(text: str) -> dict:
    return {"type": "text", "text": text}


def mask_block(mask_path: str, base_size: tuple[int, int]) -> dict:
    """Build a binary PNG mask block. White (editable) where the mask is bright,
    or where it is opaque if the mask has transparency (so a layer PNG works too)."""
    if not os.path.exists(mask_path):
        fail(f"Mask not found: {mask_path}")
    with Image.open(mask_path) as raw:
        mask = ImageOps.exif_transpose(raw)
        if mask.mode in ("RGBA", "LA", "PA") or (mask.mode == "P" and "transparency" in mask.info):
            alpha = mask.convert("RGBA").getchannel("A")
            gray = alpha if alpha.getextrema()[0] < 255 else mask.convert("L")
        else:
            gray = mask.convert("L")
    binary = gray.point(lambda v: 255 if v > 127 else 0, mode="L")

    if binary.size != base_size:
        mw, mh = binary.size
        bw, bh = base_size
        if abs(mw / mh - bw / bh) > 0.01:
            fail(
                f"Mask is {mw}x{mh} but the base image is {bw}x{bh}. "
                "The mask must have the same size as the base image."
            )
        note(f"Resizing mask from {mw}x{mh} to {bw}x{bh} to match the base image.")
        binary = binary.resize(base_size, Image.Resampling.NEAREST)

    if binary.getextrema()[1] != 255:
        fail("Mask has no white pixels. White marks the area to edit.")

    buf = io.BytesIO()
    binary.save(buf, "PNG")
    return image_block(buf.getvalue(), "image/png", "mask")


def video_block(client, source: str) -> dict:
    """A YouTube URL is passed as is; a local video is uploaded with the Files API."""
    if source.startswith(("http://", "https://")):
        return {"type": "video", "uri": source, "mime_type": "video/mp4"}
    if not os.path.exists(source):
        fail(f"Video not found: {source}")
    print(f"Uploading video {source} ...", file=sys.stderr)
    uploaded = client.files.upload(file=source)
    deadline = time.time() + 600
    while getattr(uploaded.state, "name", str(uploaded.state)) == "PROCESSING":
        if time.time() > deadline:
            fail(f"Video {source} was still processing after 10 minutes")
        time.sleep(5)
        uploaded = client.files.get(name=uploaded.name)
    if getattr(uploaded.state, "name", str(uploaded.state)) == "FAILED":
        fail(f"Video upload failed for {source}")
    mime = uploaded.mime_type or mimetypes.guess_type(source)[0] or "video/mp4"
    return {"type": "video", "uri": uploaded.uri, "mime_type": mime}


def error_hint(spec: dict, exc: Exception) -> str:
    text = str(exc).lower()
    if spec["nb3"] and any(
        word in text for word in ("free tier", "billing", "permission_denied", "resource_exhausted", "quota")
    ):
        return " (Nano Banana 3 has no free API tier. Use a paid key, or --model nano-banana-2.)"
    return ""


def create_interaction(
    client,
    spec: dict,
    input_blocks: list,
    *,
    aspect: str | None = None,
    size: str | None = None,
    thinking: str | None = None,
    background: str | None = None,
    mime: str | None = None,
    task: str | None = None,
    tools: list | None = None,
    previous_id: str | None = None,
    modalities: list | None = None,
    with_text: bool = False,
):
    """Send one Interactions API request. Exits with a readable error on failure."""
    body: dict = {"model": spec["id"], "input": input_blocks}
    generation_config: dict = {}
    if thinking:
        generation_config["thinking_level"] = thinking
    if task:
        generation_config["image_config"] = {"task": task}
    if generation_config:
        body["generation_config"] = generation_config
    if tools:
        body["tools"] = tools
    if previous_id:
        body["previous_interaction_id"] = previous_id
    if modalities:
        body["response_modalities"] = modalities

    if spec["response_format"]:
        response_format: dict = {"type": "image"}
        if aspect:
            response_format["aspect_ratio"] = aspect
        if size:
            response_format["image_size"] = size
        if background:
            response_format["background"] = background
        if mime:
            response_format["mime_type"] = mime
        # A list of formats asks for text and images in one response
        body["response_format"] = [{"type": "text"}, response_format] if with_text else response_format
    try:
        return client.interactions.create(**body)
    except Exception as exc:
        fail(f"{spec['label']} ({spec['id']}) request failed: {exc}{error_hint(spec, exc)}")


def collect_outputs(interaction) -> tuple[list[tuple[str, bytes]], list[str], list[str]]:
    """Return (images as (mime, bytes), texts, search suggestion HTML) from the final output.

    Thought steps are skipped: their interim images are drafts, not results.
    """
    images: list[tuple[str, bytes]] = []
    texts: list[str] = []
    suggestions: list[str] = []
    for step in interaction.steps or []:
        step_type = getattr(step, "type", None)
        if step_type == "model_output":
            for block in getattr(step, "content", None) or []:
                if block.type == "image" and getattr(block, "data", None):
                    images.append((block.mime_type or "image/png", base64.b64decode(block.data)))
                elif block.type == "text" and getattr(block, "text", None):
                    texts.append(block.text)
        elif step_type == "google_search_result":
            for holder in [step] + list(getattr(step, "result", None) or []):
                html = getattr(holder, "search_suggestions", None)
                if html:
                    suggestions.append(html if isinstance(html, str) else str(html))
    return images, texts, suggestions


def write_text_and_images(interaction, image_paths: list[str], output_path: str) -> str | None:
    """Save the response's text and images in their original order as Markdown. Returns the path, or None if no text."""
    parts: list[str] = []
    index = 0
    for step in interaction.steps or []:
        if getattr(step, "type", None) != "model_output":
            continue
        for block in getattr(step, "content", None) or []:
            if block.type == "text" and getattr(block, "text", None):
                parts.append(block.text.strip())
            elif block.type == "image" and getattr(block, "data", None) and index < len(image_paths):
                parts.append(f"![]({os.path.basename(image_paths[index])})")
                index += 1
    if not any(not part.startswith("![]") for part in parts):
        return None
    path = os.path.splitext(output_path)[0] + ".md"
    with open(path, "w") as f:
        f.write("\n\n".join(parts) + "\n")
    return path


def check_8k_upscale_inputs(paths: list[str]) -> None:
    """8K upscaling has no 1K-to-8K step: each input must already be 2K-size."""
    for path in paths:
        with Image.open(path) as im:
            w, h = im.size
        if w * h <= 2048 * 32 * 32 and max(w, h) < 4096:
            fail(
                f"8K upscaling needs a 2K-size input (more than about 2.1 megapixels, or a long side "
                f"of 4096 px or more). {path} is {w}x{h}. Upscale it to 2K first, then upscale "
                "that result to 8K."
            )


def extension_for(mime: str) -> str:
    return MIME_EXTENSIONS.get(mime) or mimetypes.guess_extension(mime) or ".bin"


def save_outputs(images: list[tuple[str, bytes]], output_path: str) -> list[str]:
    """Save every returned image. One image keeps the --output name; several get -1, -2, ...
    An SVG keeps the name and its flattened PNG preview gets -preview."""
    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    base, _ = os.path.splitext(output_path)

    has_svg = any(mime == "image/svg+xml" for mime, _ in images)
    raster_count = sum(1 for mime, _ in images if mime != "image/svg+xml")
    paths = []
    raster_index = 0
    for mime, data in images:
        if mime == "image/svg+xml":
            path = base + ".svg"
        else:
            raster_index += 1
            if has_svg:
                suffix = "-preview" if raster_count == 1 else f"-preview-{raster_index}"
            else:
                suffix = "" if raster_count == 1 else f"-{raster_index}"
            path = base + suffix + extension_for(mime)
        with open(path, "wb") as f:
            f.write(data)
        paths.append(path)
    return paths


def describe_inputs(roles: list[str], first: int = 1) -> str:
    """Name the input images by number, e.g. 'Image 1 is the image to edit. Images 2-3 are reference images.'"""
    sentences = []
    i = 0
    while i < len(roles):
        j = i
        while j + 1 < len(roles) and roles[j + 1] == roles[i]:
            j += 1
        one, many = ROLE_TEXT[roles[i]]
        if i == j:
            sentences.append(f"Image {first + i} {one}.")
        else:
            sentences.append(f"Images {first + i}-{first + j} {many}.")
        i = j + 1
    return " ".join(sentences)


def build_prompt(prompt: str, spec: dict, aspect: str | None, roles: list[str]) -> str:
    parts = []
    if not spec["response_format"] and aspect:
        parts.append(get_aspect_instruction(aspect))
    parts.append(prompt)
    if "reference" in roles:
        parts.append(describe_inputs(roles))
    return " ".join(parts)


def generate(args) -> None:
    model_key, spec = resolve_model(args.model)
    edits = args.edit or []
    references = args.references or []
    videos = args.video or []

    # Features only Nano Banana 3 has
    nb3_flags = [
        ("--background", args.background),
        ("--format", args.format),
        ("--mask", args.mask),
        ("--upscale", args.upscale),
        ("--svg", args.svg),
    ]
    for flag, value in nb3_flags:
        if value and not spec["nb3"]:
            fail(f"{flag} needs Nano Banana 3 (--model nano-banana-3). {spec['label']} does not support it.")

    if args.upscale and args.svg:
        fail("Use --upscale or --svg, not both.")
    if args.upscale:
        if args.prompt:
            fail("--upscale takes no --prompt. The API rejects text with an upscale request.")
        if not edits and not args.continue_id:
            fail("--upscale needs 1 to 14 --edit images, or --continue with an earlier interaction ID.")
        if references or videos or args.mask:
            fail("--upscale takes only --edit images (no --reference, --video or --mask).")
        if args.aspect:
            fail("--upscale keeps each image's aspect ratio. Remove --aspect.")
        if args.with_text:
            fail("--upscale returns images only. Remove --with-text.")
    elif not args.prompt:
        fail("--prompt is required (except with --upscale).")

    if args.mask and len(edits) != 1:
        fail("--mask needs exactly one --edit image: the base image the mask applies to.")
    if args.svg and args.continue_id:
        fail("--svg is single-turn only. Remove --continue.")
    if (args.search or args.image_search) and (args.upscale or args.svg):
        fail("Search grounding does not work with --upscale or --svg.")
    if len(edits) + len(references) > MAX_INPUT_IMAGES:
        fail(f"Too many images: the models take at most {MAX_INPUT_IMAGES} input images.")
    if videos and not spec["video"]:
        fail(f"--video needs Nano Banana 3, 2.1, 2 or 2 Lite. {spec['label']} does not take video.")

    # Aspect ratio: square by default for new images, the input's own shape for edits
    aspect = None
    if args.aspect:
        aspect = resolve_aspect(args.aspect)
        if aspect not in spec["aspect_ratios"]:
            fail(
                f"Aspect ratio '{aspect}' not supported for model '{model_key}' "
                f"({spec['label']}). Valid ratios: {', '.join(spec['aspect_ratios'])}"
            )
    elif not edits and not args.continue_id and not args.upscale:
        aspect = "1:1"

    # Size
    size = resolve_size(args.size) if args.size else None
    if args.upscale:
        size = size or "2K"
        if size not in UPSCALE_SIZES:
            fail(f"--upscale sizes are {', '.join(UPSCALE_SIZES)}, not '{args.size}'.")
    elif spec["sizes"]:
        size = size or "1K"
        if size not in spec["sizes"]:
            fail(
                f"Size '{args.size}' not supported for model '{model_key}' ({spec['label']}). "
                f"Valid sizes: {', '.join(spec['sizes'])}"
            )
    elif size:
        note(f"{spec['label']} has no image size control; --size {args.size} is ignored.")
        size = None

    # Thinking
    thinking = args.thinking
    if thinking and args.upscale:
        note("--thinking has no effect on --upscale; ignored.")
        thinking = None
    elif thinking and thinking not in spec["thinking"]:
        if spec["thinking"]:
            fail(f"{spec['label']} thinking levels are {', '.join(spec['thinking'])}, not '{thinking}'.")
        note(f"--thinking is not configurable on {spec['label']}; ignored.")
        thinking = None

    # Output format
    mime = {"png": "image/png", "jpeg": "image/jpeg", "jpg": "image/jpeg"}.get(args.format or "")
    if args.mask and not mime:
        mime = "image/png"  # JPEG would change the pixels the mask keeps
    if args.background == "transparent" and mime == "image/jpeg":
        fail("--background transparent needs PNG output. Remove --format jpeg.")

    # Search grounding
    tools = None
    search_types = []
    if args.search:
        search_types.append("web_search")
    if args.image_search:
        search_types.append("image_search")
    if search_types:
        missing = [t for t in search_types if t not in spec["search"]]
        if missing:
            fail(f"{spec['label']} does not support {' and '.join(missing).replace('_', ' ')} grounding.")
        tools = [{"type": "google_search", "search_types": search_types}]

    if args.upscale and size == "8K":
        check_8k_upscale_inputs(edits)

    client = get_client()

    blocks: list = []
    if args.mask:
        data, base_mime, base_size = load_image_bytes(edits[0])
        bw, bh = base_size
        if bw * bh < 512 * 512 or max(bw, bh) / min(bw, bh) > 8:
            note(
                f"Base image is {bw}x{bh}. Mask editing expects at least 512x512, at most 2K, "
                "and an aspect ratio no wider than 8:1."
            )
        blocks.append(image_block(data, base_mime, "base_image"))
        blocks.append(mask_block(args.mask, base_size))
    else:
        for path in edits:
            blocks.append(image_block_from_path(path))
    roles = ["edit", "mask"] if args.mask else ["edit"] * len(edits)
    for path in references:
        blocks.append(image_block_from_path(path))
        roles.append("reference")
    for source in videos:
        blocks.append(video_block(client, source))
    if not args.upscale:
        blocks.append(
            text_block(build_prompt(args.prompt, spec, aspect, roles))
        )

    task = "upscale" if args.upscale else ("svg_layering" if args.svg else None)
    modalities = ["text", "image"] if (args.svg or args.mask) else None

    if size in ("4K", "8K") or args.svg:
        print(f"Generating with {spec['label']} at {size or 'default size'} (this can take a few minutes)...", file=sys.stderr)

    interaction = create_interaction(
        client,
        spec,
        blocks,
        aspect=aspect,
        size=size,
        thinking=thinking,
        background=args.background,
        mime=mime,
        task=task,
        tools=tools,
        previous_id=args.continue_id,
        modalities=modalities,
        with_text=args.with_text,
    )

    images, texts, suggestions = collect_outputs(interaction)
    for text in texts:
        print(f"Model response: {text}")

    status = getattr(interaction, "status", None)
    if status and str(status).split(".")[-1].lower() != "completed":
        note(f"Interaction status: {status}")

    if not images:
        fail("No image data in response")

    image_paths = save_outputs(images, args.output)
    for path in image_paths:
        print(f"Image saved to: {path}")
    if args.with_text:
        text_path = write_text_and_images(interaction, image_paths, args.output)
        if text_path:
            print(f"Text and images saved to: {text_path}")
        else:
            note(f"{spec['label']} returned no text. For text with images, try --model nano-banana-pro.")

    if suggestions:
        base, _ = os.path.splitext(args.output)
        html_path = base + "-search-suggestions.html"
        with open(html_path, "w") as f:
            f.write("\n".join(suggestions))
        print(f"Search suggestions saved to: {html_path} (Google's terms require you to show these with grounded images you publish)")

    if getattr(interaction, "id", None):
        print(f"Interaction ID: {interaction.id}")


def main():
    parser = argparse.ArgumentParser(
        description="Generate and edit images with the Nano Banana models (Gemini image generation)"
    )
    parser.add_argument(
        "--prompt",
        help="Description of the image to generate, or of the change to make. Required except with --upscale.",
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output file path. The extension is set from the format the model returns (.jpg, .png or .svg).",
    )
    parser.add_argument(
        "--aspect",
        choices=list(ASPECT_ALIASES.keys()) + ALL_ASPECT_RATIOS,
        default=None,
        help=(
            "Aspect ratio: named shortcut (square, landscape, portrait, ultrawide, banner, skyscraper) "
            "or direct ratio (e.g. 4:3, 21:9, 8:1). Default: square for new images, the input's shape for edits."
        ),
    )
    parser.add_argument(
        "--reference",
        action="append",
        dest="references",
        help="Reference image for style, composition, or content (repeatable)",
    )
    parser.add_argument(
        "--edit",
        action="append",
        help="Image to edit (repeatable). With --mask, the one base image. With --upscale, the images to upscale.",
    )
    parser.add_argument(
        "--mask",
        help="Nano Banana 3: binary PNG mask for --edit. White is changed, black stays exactly as it is.",
    )
    parser.add_argument(
        "--video",
        action="append",
        help="Video for context (YouTube URL or local file, repeatable). Nano Banana 3, 2.1, 2 and 2 Lite.",
    )
    parser.add_argument(
        "--model",
        choices=MODEL_CHOICES,
        default=DEFAULT_MODEL,
        help=(
            "Model: nano-banana-3 (default: layers, alpha, masks, up to 8K), nano-banana-2.1, "
            "nano-banana-2, nano-banana-2-lite (cheapest), nano-banana-pro, nano-banana (legacy). "
            "Short aliases: 3, 2.1, 2, 2-lite, pro, flash."
        ),
    )
    parser.add_argument(
        "--size",
        choices=SIZE_CHOICES,
        default=None,
        help=(
            "Image resolution: 512 (Nano Banana 2 only), 1K (default), 2K, 4K, 8K (Nano Banana 3 only). "
            "With --upscale: 2K (default), 4K or 8K."
        ),
    )
    parser.add_argument(
        "--thinking",
        choices=["minimal", "medium", "high"],
        default=None,
        help="Thinking level. Nano Banana 3 and 2.1: minimal, medium (default), high. Nano Banana 2 and 2 Lite: minimal (default), high.",
    )
    parser.add_argument(
        "--background",
        choices=["auto", "transparent", "opaque"],
        default=None,
        help="Nano Banana 3: transparent gives an RGBA PNG; opaque forces a solid background. Default: auto.",
    )
    parser.add_argument(
        "--format",
        choices=["png", "jpeg", "jpg"],
        default=None,
        help="Nano Banana 3: output file format. Default: PNG for transparent images, JPEG otherwise.",
    )
    parser.add_argument(
        "--upscale",
        action="store_true",
        help="Nano Banana 3: upscale the --edit images (or the images of --continue) to --size 2K, 4K or 8K.",
    )
    parser.add_argument(
        "--with-text",
        action="store_true",
        help="Also ask for text (captions, steps, a story). Text and images are saved in order to a .md file.",
    )
    parser.add_argument(
        "--svg",
        action="store_true",
        help="Nano Banana 3: make a layered, editable SVG plus a flattened PNG preview.",
    )
    parser.add_argument(
        "--search",
        action="store_true",
        help="Ground the image in Google Web Search results (not Nano Banana 2 Lite or legacy).",
    )
    parser.add_argument(
        "--image-search",
        action="store_true",
        help="Use Google Image Search results as visual context (Nano Banana 3, 2.1 and 2).",
    )
    parser.add_argument(
        "--continue",
        dest="continue_id",
        help="Interaction ID from an earlier run. Continues that conversation, e.g. to re-prompt a change.",
    )

    generate(parser.parse_args())


if __name__ == "__main__":
    main()
