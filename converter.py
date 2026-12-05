import json
import os
import re
import shutil
import sys
import tempfile
import uuid
import zipfile
from PIL import Image

ROOT = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_DIR = os.path.join(ROOT, "template")
STRIP_REL = os.path.join("textures", "ui", "inventory_flipbook.png")
LINES_REL = os.path.join("textures", "ui", "inventory_lines.png")
COMMON_REL = os.path.join("ui", "chouiui", "chouiui_common.json")
FRAME_W, FRAME_H = 352, 332
# Bedrock's UI flipbook is a horizontal atlas. Keep a margin below the
# widely supported 8192px texture limit: 23 * 352 = 8096px.
MAX_TEXTURE_WIDTH = 8192
MAX_FRAMES = max(1, MAX_TEXTURE_WIDTH // FRAME_W)
# Train trick: the GIF is split into EQUAL-LENGTH carriages (at most
# MAX_FRAMES frames each) and the converter builds as many carriages as the
# GIF needs, so no frame is ever dropped. Equal lengths keep every carriage
# in phase with its flipbook forever: carriage i starts at i * L / fps, so
# it is always on its own frame 0 exactly when the relay reveals it.
# MAX_SEGMENTS is only a sanity guard (4096 carriages), far beyond any real GIF.
MAX_SEGMENTS = 4096
MAX_PACK_FRAMES = MAX_FRAMES * MAX_SEGMENTS
DEFAULT_DELAY = 100
MIN_FPS, MAX_FPS = 2, 120

class GifInfo:
    def __init__(self, path, frame_count, fps, width, height, resampled, original_count=None):
        self.path, self.frame_count, self.fps = path, frame_count, fps
        self.width, self.height, self.resampled = width, height, resampled
        self.original_count = original_count if original_count is not None else frame_count

def read_frames(path):
    im = Image.open(path)
    im.load()
    canvas = Image.new("RGBA", im.size, (0, 0, 0, 0))
    frames, delays = [], []
    for idx in range(getattr(im, "n_frames", 1)):
        im.seek(idx)
        delays.append(im.info.get("duration", DEFAULT_DELAY) or DEFAULT_DELAY)
        canvas.alpha_composite(im.convert("RGBA"))
        frames.append(canvas.copy())
        if getattr(im, "disposal_method", 0) == 2:
            canvas = Image.new("RGBA", im.size, (0, 0, 0, 0))
    return frames, delays

def resample_indices(total, target=MAX_PACK_FRAMES):
    """Safety net only: keep every frame unless it exceeds the huge
    multi-atlas budget (4096 carriages), which no real GIF reaches."""
    total = max(0, total)
    if total <= target:
        return list(range(total))
    step = (total - 1) / float(target - 1)
    return list(dict.fromkeys(int(round(i * step)) for i in range(target)))

def split_carriages(total):
    """Split total frames into n equal carriages of L frames each.

    n is the smallest carriage count that fits the atlas width budget and
    L = ceil(total / n), so the last carriage is padded in the ATLAS only
    (never in timing) when the division is not exact.
    """
    n = max(1, min(MAX_SEGMENTS, -(-total // MAX_FRAMES)))
    l_len = max(1, -(-total // n))
    return n, l_len

def fps_for_duration(delays, frame_count):
    total_ms = sum(d if d > 0 else DEFAULT_DELAY for d in delays)
    return max(MIN_FPS, min(MAX_FPS, int(round(frame_count * 1000.0 / max(total_ms, 1)))))

def probe(path):
    frames, delays = read_frames(path)
    selected = resample_indices(len(frames))
    return GifInfo(path, len(selected), fps_for_duration(delays, len(selected)), frames[0].width, frames[0].height, len(selected) < len(frames), len(frames))

def load_lines_overlay():
    return Image.open(os.path.join(TEMPLATE_DIR, LINES_REL)).convert("RGBA")

def compose_frame(frame, lines):
    # Aspect-true fit: scale the GIF frame to fill the inventory canvas as
    # much as possible without stretching, squashing or cropping a single
    # pixel, then center it. The GIF's own pixels are only ever uniformly
    # scaled, never distorted.
    scale = min(FRAME_W / frame.width, FRAME_H / frame.height)
    new_w = max(1, int(round(frame.width * scale)))
    new_h = max(1, int(round(frame.height * scale)))
    base = Image.new("RGBA", (FRAME_W, FRAME_H), (0, 0, 0, 0))
    base.alpha_composite(frame.resize((new_w, new_h), Image.LANCZOS).convert("RGBA"),
                         ((FRAME_W - new_w) // 2, (FRAME_H - new_h) // 2))
    base.alpha_composite(lines)
    return base

def build_strip(frames, progress=None):
    strip = Image.new("RGBA", (FRAME_W * len(frames), FRAME_H), (0, 0, 0, 0))
    lines = load_lines_overlay()
    for i, frame in enumerate(frames):
        strip.paste(compose_frame(frame, lines), (i * FRAME_W, 0))
        if progress: progress(i + 1, len(frames))
    return strip

def sanitize_pack_name(stem):
    name = re.sub(r"[^A-Za-z0-9 _-]", "", stem)
    return re.sub(r"\s+", " ", name).strip()[:48] or "Animated Inventory"

def patch_common(pack_dir, carriages, fps):
    """Rewrite chouiui_common.json with a self-timed carriage relay.

    Each carriage is a metronome anchored to the moment the inventory screen
    opens (disable_anim_fast_forward): carriage i is revealed at
    T_i = i * L / fps and hidden L / fps later, on every loop of
    P = carriages * L / fps. Every carriage runs its OWN self-contained
    chain (wait_first -> show -> hold -> hide -> rest -> show ...), the
    same looping pattern vanilla test_anims_screen.json uses, so nothing fires
    out of order at load: carriage 0 starts visible, every other carriage
    starts hidden and simply waits for its slot. Because every chain
    repeats for exactly P and all carriages share ONE flip_book
    animation, the frames always advance in the original GIF order and
    the carriages never drift apart.

    The handoff between two carriages is an INSTANT alpha step, never a
    crossfade, and it uses the only pattern vanilla itself ever uses for
    instant steps (see hud_screen.json anim_item_name_text_alpha_in/out):
    a REAL from->to alpha anim with duration 0. Holds are `wait` anims
    (vanilla's ..._alpha_stay). Constant-value anims (from == to with a
    long duration) are never used anywhere in vanilla and empirically
    stall the chain on device: the GIF then plays a single window, the
    carriages flicker, and the inventory goes blank until the screen is
    reopened.

    All carriages share one flip_book whose frame index is
    floor(t * fps) mod L, which wraps back to its column 0 exactly at
    every rail change T_i = i * L / fps; during any overlap a carriage
    that is past its own window therefore displays a frame from a whole
    segment earlier, so even a 10 ms crossfade paints that wrong ghost
    frame over the correct incoming one (and the two partial alphas let
    the background bleed through). A zero-duration handoff has no such
    window: up to T_i the outgoing carriage still shows the last real
    column of its own segment, from T_i the incoming carriage shows its
    column 0, and both 0-duration steps land within the same render
    sample. No ghost, no alpha dip, no blank frame, at any frame rate.
    """
    path = os.path.join(pack_dir, COMMON_REL)
    with open(path, encoding="utf-8") as f: data = json.load(f)
    for key in list(data):
        if key.startswith("inventory_flipbook") or key.startswith("segment_"):
            del data[key]
    controls = data["java_bg_animated"]["controls"]
    lines = next(item for item in controls if "lines_image" in item)
    controls[:] = []
    n = len(carriages)
    fps = max(fps, 1)
    frame_count = carriages[0]  # equal-length carriages
    window = frame_count / float(fps)
    period = window * n
    data["inventory_flipbook"] = {
        "anim_type": "flip_book", "initial_uv": [0, 0],
        "frame_count": frame_count, "frame_step": FRAME_W, "fps": fps,
    }
    for index in range(n):
        anim = f"segment_{index:02d}"
        image = {
            "type": "image", "texture": f"textures/ui/inventory_flipbook_{index:02d}", "size": [176, 166],
            "offset": [0, 0], "anchor_from": "top_left", "anchor_to": "top_left",
            "layer": 0, "alpha": 1 if index == 0 else 0,
            "uv": "@chouiui.inventory_flipbook", "uv_size": [FRAME_W, FRAME_H],
            "disable_anim_fast_forward": True,
        }
        if n > 1:
            # Instant handoff, vanilla-proven pattern (hud_screen.json
            # anim_item_name_text_alpha_in/out/stay): the step is a REAL
            # from->to alpha anim with duration 0; the hold is a `wait`.
            # Constant anims (from == to) stall the chain in-game: the GIF
            # plays one window and then every carriage blanks.
            data[f"{anim}_show"] = {"anim_type": "alpha", "from": 0, "to": 1, "duration": 0, "next": f"@chouiui.{anim}_hold"}
            data[f"{anim}_hold"] = {"anim_type": "wait", "duration": window, "next": f"@chouiui.{anim}_hide"}
            data[f"{anim}_hide"] = {"anim_type": "alpha", "from": 1, "to": 0, "duration": 0, "next": f"@chouiui.{anim}_rest"}
            data[f"{anim}_rest"] = {"anim_type": "wait", "duration": period - window, "next": f"@chouiui.{anim}_show"}
            # Carriage 0 is already visible (static alpha 1): its first pass
            # goes straight to hide. The others wait for their slot.
            data[f"{anim}_wait_first"] = {
                "anim_type": "wait",
                "duration": window if index == 0 else window * index,
                "next": f"@chouiui.{anim}_hide" if index == 0 else f"@chouiui.{anim}_show",
            }
            image["anims"] = [f"@chouiui.{anim}_wait_first"]
        controls.append({f"sheet_image_{index:02d}": image})
    controls.append(lines)
    with open(path, "w", encoding="utf-8") as f: json.dump(data, f, indent=2, ensure_ascii=False)

def patch_manifest(pack_dir, frame_count, fps, gif_stem):
    path = os.path.join(pack_dir, "manifest.json")
    with open(path, encoding="utf-8") as f: data = json.load(f)
    name = sanitize_pack_name(gif_stem)
    data["header"].update(name=name, description=f"Animated inventory: {gif_stem} | {frame_count} frames @ {fps} fps", uuid=str(uuid.uuid4()), version=[1, 0, 0])
    data["modules"][0].update(uuid=str(uuid.uuid4()), version=[1, 0, 0])
    with open(path, "w", encoding="utf-8") as f: json.dump(data, f, indent=2, ensure_ascii=False)
    return name

def convert(gif_path, out_path, progress=None, status=None):
    if not os.path.isfile(gif_path): raise FileNotFoundError(gif_path)
    with Image.open(gif_path) as im: im.verify()
    if status: status("Reading GIF...")
    frames, delays = read_frames(gif_path)
    if not frames: raise ValueError("No frames found in GIF")
    indices = resample_indices(len(frames))
    selected = [frames[i] for i in indices]
    fps = fps_for_duration(delays, len(selected))
    if status: status(f"Rendering {len(selected)} frames @ {fps} fps...")
    _, l_len = split_carriages(len(selected))
    grouped = [selected[i:i + l_len] for i in range(0, len(selected), l_len)]
    strips = []
    for group in grouped:
        padded = group
        if len(group) < l_len:
            # Pad the atlas (never the timing) with copies of the last real
            # frame so every carriage feeds the shared flipbook exactly
            # frame_count frames. Pad columns only show at the tail of the
            # last carriage's window, so the loop seam reads as a short
            # hold on the GIF's final frame.
            padded = group + [group[-1]] * (l_len - len(group))
        strips.append(build_strip(padded, progress))
    tmp = tempfile.mkdtemp(prefix="choui_gif_")
    try:
        pack_dir = os.path.join(tmp, "pack")
        shutil.copytree(TEMPLATE_DIR, pack_dir)
        for index, strip in enumerate(strips):
            strip.save(os.path.join(pack_dir, "textures", "ui", f"inventory_flipbook_{index:02d}.png"), optimize=True)
        selected[0].convert("RGBA").resize((256, 256), Image.LANCZOS).save(os.path.join(pack_dir, "pack_icon.png"), optimize=True)
        patch_common(pack_dir, [l_len] * len(grouped), fps)
        patch_manifest(pack_dir, len(selected), fps, os.path.splitext(os.path.basename(gif_path))[0])
        os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for root, _, files in os.walk(pack_dir):
                for name in files:
                    full = os.path.join(root, name)
                    z.write(full, os.path.relpath(full, pack_dir).replace(os.sep, "/"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if status: status("Done")
    return GifInfo(gif_path, len(selected), fps, frames[0].width, frames[0].height, len(selected) < len(frames), len(frames))

def default_output(gif_path, folder=None):
    name = sanitize_pack_name(os.path.splitext(os.path.basename(gif_path))[0]) + ".mcpack"
    return os.path.join(folder or os.path.dirname(os.path.abspath(gif_path)), name)

def preview_first_frame(gif_path):
    frames, _ = read_frames(gif_path)
    composed = compose_frame(frames[0], load_lines_overlay())
    bg = Image.new("RGBA", (FRAME_W, FRAME_H), (24, 24, 24, 255))
    bg.alpha_composite(composed)
    return bg.convert("RGB")

def preview_animation(gif_path):
    """Return every original GIF frame with its native delay.

    The desktop preview and the pack export both use every frame: the
    converter builds as many equal-length atlas carriages as the GIF needs,
    so nothing is ever sampled away.
    """
    frames, delays = read_frames(gif_path)
    selected = [compose_frame(frame, load_lines_overlay()).convert("RGB") for frame in frames]
    return selected, [max(20, int(d if d > 0 else DEFAULT_DELAY)) for d in delays]
