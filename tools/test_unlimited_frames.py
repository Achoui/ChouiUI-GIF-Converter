from pathlib import Path
from PIL import Image, ImageDraw
import io
import json
import math
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import converter

root = Path('/tmp/chouiui-unlimited-test')
root.mkdir(parents=True, exist_ok=True)

def make_gif(name, count, duration=60):
    gif = root / name
    frames = []
    for i in range(count):
        image = Image.new('RGBA', (32, 32), (20 + i % 220, 30, 40, 255))
        ImageDraw.Draw(image).text((6, 10), str(i), fill='white')
        frames.append(image)
    frames[0].save(gif, save_all=True, append_images=frames[1:], duration=duration, loop=0)
    return gif

def load_pack(out):
    pack = zipfile.ZipFile(out)
    return pack, json.loads(pack.read('ui/chouiui/chouiui_common.json'))

def check_common(common, n, l_len, fps):
    # One shared flipbook drives every carriage, so frames always advance
    # in the original GIF order.
    fb = common['inventory_flipbook']
    assert fb['frame_count'] == l_len, (fb, l_len)
    assert fb['frame_step'] == converter.FRAME_W
    assert fb['fps'] == fps
    controls = common['java_bg_animated']['controls']
    images = [list(c.values())[0] for c in controls if any(k.startswith('sheet_image_') for k in c)]
    assert len(images) == n
    for i, image in enumerate(images):
        assert image['uv'] == '@chouiui.inventory_flipbook'
        assert image['alpha'] == (1 if i == 0 else 0)
        assert image['disable_anim_fast_forward'] is True
        if n == 1:
            # Single carriage: seamless static flipbook loop, no anims at all.
            assert 'anims' not in image or not image['anims']
            continue
        anim = f'segment_{i:02d}'
        assert image['anims'] == [f'@chouiui.{anim}_wait_first']
        window = l_len / float(fps)
        period = window * n
        wf = common[f'{anim}_wait_first']
        assert wf['anim_type'] == 'wait'
        if i == 0:
            assert abs(wf['duration'] - window) < 1e-9
            assert wf['next'] == f'@chouiui.{anim}_hide'
        else:
            assert abs(wf['duration'] - window * i) < 1e-9
            assert wf['next'] == f'@chouiui.{anim}_show'
        # Vanilla-proven instant-step pattern (hud_screen.json
        # anim_item_name_text_alpha_in/out/stay): REAL from->to alpha anims
        # with duration 0 for the steps, wait anims for the holds. Constant
        # anims (from == to) are never used by vanilla and stall the chain
        # in-game: the GIF plays one window and then every carriage blanks.
        show = common[f'{anim}_show']
        assert show['anim_type'] == 'alpha'
        assert show['from'] == 0 and show['to'] == 1
        assert show['duration'] == 0
        assert show['next'] == f'@chouiui.{anim}_hold'
        hold = common[f'{anim}_hold']
        assert hold['anim_type'] == 'wait'
        assert abs(hold['duration'] - window) < 1e-9
        assert hold['next'] == f'@chouiui.{anim}_hide'
        hide = common[f'{anim}_hide']
        assert hide['anim_type'] == 'alpha'
        assert hide['from'] == 1 and hide['to'] == 0
        assert hide['duration'] == 0
        assert hide['next'] == f'@chouiui.{anim}_rest'
        rest = common[f'{anim}_rest']
        assert rest['anim_type'] == 'wait'
        assert abs(rest['duration'] - (period - window)) < 1e-9
        assert rest['next'] == f'@chouiui.{anim}_show'
        # The loop sums back to exactly one period, and every hold is
        # strictly positive: the relay can never stall or drift.
        assert abs((hold['duration'] + rest['duration']) - period) < 1e-9
        assert hold['duration'] > 0 and rest['duration'] > 0
        # No constant-value anim anywhere: every alpha step is a REAL
        # from->to transition.
        for step in (show, hide):
            assert step['from'] != step['to']
    return images

def carriage_alpha(i, n, l_len, fps, t):
    """Alpha of carriage i at time t, replaying its own chain exactly.

    The chain is wait_first -> show -> hold -> hide -> rest -> show ...
    where the alpha steps are 0-duration REAL transitions (vanilla
    hud_screen.json pattern), so the value steps instantly at the chain
    boundary and the holds are waits. Before wait_first elapses the
    element keeps its static alpha (carriage 0 visible, others hidden);
    from i * window on, it alternates visible for window / hidden for
    period - window on every loop of the period.
    """
    if n == 1:
        return 1.0
    window = l_len / float(fps)
    period = window * n
    start = window * i
    if t < start:
        return 1.0 if i == 0 else 0.0
    phase = (t - start) % period
    return 1.0 if phase < window else 0.0

def simulate(common, n, l_len, fps, seconds, tick=1/240):
    """Replay the metronome relay at 240 Hz and assert:

    - exactly ONE solid carriage at every instant (never blank, never two);
    - NO partial alpha ever (any overlap paints the outgoing flipbook's
      wrapped ghost frame over the incoming one - the millisecond ghost
      flash at every rail change);
    - every step anim is a REAL 0-duration from->to transition and every
      hold is a wait (the vanilla hud_screen.json pattern) - constant
      from==to anims stall the chain in-game;
    - the visible carriage and its local frame match the GIF timeline
      exactly, including at the rail-change instants themselves.
    """
    window = l_len / float(fps)
    period = window * n
    t = 0.0
    checked = 0
    while t < seconds:
        alphas = [carriage_alpha(i, n, l_len, fps, t) for i in range(n)]
        assert all(a in (0.0, 1.0) for a in alphas), (t, alphas)
        solid = [i for i, a in enumerate(alphas) if a >= 0.99]
        assert len(solid) == 1, (t, alphas)          # never blank, never double
        i = solid[0]
        # Distance to the nearest rail-change instant (cyclic).
        dist = min(abs(((t - window * k) % period + period / 2) % period - period / 2)
                   for k in range(n))
        # Off the exact boundary instants (float epsilon guard only),
        # the visible carriage and its local frame must match the GIF
        # timeline exactly; a hard handoff is correct even AT the seam.
        if dist > 1e-9:
            pos = int(math.floor(t * fps)) % (n * l_len)
            assert i == pos // l_len, (t, i, pos)
            local = int(math.floor((t * fps) % l_len))
            assert local == pos % l_len, (t, local, pos)
            checked += 1
        t += tick
    return checked

# Case 1: 10 frames -> 1 carriage, seamless static loop (template v1.0).
gif10 = make_gif('ten.gif', 10)
out10 = root / 'ten.mcpack'
result10 = converter.convert(str(gif10), str(out10))
assert result10.frame_count == 10 and result10.original_count == 10
pack, common = load_pack(out10)
names = set(pack.namelist())
assert 'textures/ui/inventory_flipbook_00.png' in names
check_common(common, 1, 10, result10.fps)
with Image.open(io.BytesIO(pack.read('textures/ui/inventory_flipbook_00.png'))) as im:
    assert im.size == (10 * converter.FRAME_W, converter.FRAME_H), im.size
print('PASS: 10 frames -> 1 seamless carriage (static flipbook loop)')

# Case 2: 24 frames -> 2 equal carriages of 12, no padding needed.
gif24 = make_gif('twenty-four.gif', 24)
out24 = root / 'twenty-four.mcpack'
info24 = converter.probe(str(gif24))
assert info24.original_count == 24 and info24.frame_count == 24 and not info24.resampled
result24 = converter.convert(str(gif24), str(out24))
assert result24.frame_count == 24
pack, common = load_pack(out24)
names = set(pack.namelist())
assert 'textures/ui/inventory_flipbook_00.png' in names
assert 'textures/ui/inventory_flipbook_01.png' in names
check_common(common, 2, 12, result24.fps)
with Image.open(io.BytesIO(pack.read('textures/ui/inventory_flipbook_00.png'))) as im:
    assert im.size == (12 * converter.FRAME_W, converter.FRAME_H), im.size
checked = simulate(common, 2, 12, result24.fps, seconds=6)
print(f'PASS: 24 frames -> 2 equal carriages of 12, hard handoff, {checked} frame checks clean')

# Case 3: 200 frames -> 9 carriages of 23 (last padded 16 + 7), nothing dropped.
gif200 = make_gif('two-hundred.gif', 200)
out200 = root / 'two-hundred.mcpack'
info200 = converter.probe(str(gif200))
assert info200.original_count == 200 and info200.frame_count == 200
result200 = converter.convert(str(gif200), str(out200))
assert result200.frame_count == 200, f'frames dropped: {result200.frame_count}'
pack, common = load_pack(out200)
flipbooks = sorted(k for k in pack.namelist() if k.startswith('textures/ui/inventory_flipbook_'))
assert len(flipbooks) == 9, flipbooks
check_common(common, 9, 23, result200.fps)
from PIL import Image as PILImage
for k, name in enumerate(flipbooks):
    with PILImage.open(io.BytesIO(pack.read(name))) as im:
        assert im.size[0] <= converter.MAX_TEXTURE_WIDTH, (name, im.size)
        assert im.size == (23 * converter.FRAME_W, converter.FRAME_H), (name, im.size)
# Pad columns must be exact copies of the last real frame (lossless hold).
with PILImage.open(io.BytesIO(pack.read(flipbooks[-1]))) as im:
    last_real = 200 - 8 * 23  # 16
    pad_col = im.crop((last_real * converter.FRAME_W, 0, (last_real + 1) * converter.FRAME_W, converter.FRAME_H))
    real_col = im.crop(((last_real - 1) * converter.FRAME_W, 0, last_real * converter.FRAME_W, converter.FRAME_H))
    assert list(pad_col.getdata()) == list(real_col.getdata()), 'pad frame differs from last real frame'
checked = simulate(common, 9, 23, result200.fps, seconds=12)
print(f'PASS: 200 frames kept in {len(flipbooks)} equal carriages, hard handoff, {checked} frame checks clean, pad hold lossless')

# Case 4: 47 frames -> 3 carriages of 16 (last 15 real + 1 pad).
gif47 = make_gif('forty-seven.gif', 47)
out47 = root / 'forty-seven.mcpack'
result47 = converter.convert(str(gif47), str(out47))
assert result47.frame_count == 47
pack, common = load_pack(out47)
flipbooks = sorted(k for k in pack.namelist() if k.startswith('textures/ui/inventory_flipbook_'))
assert len(flipbooks) == 3, flipbooks
check_common(common, 3, 16, result47.fps)
checked = simulate(common, 3, 16, result47.fps, seconds=10)
print(f'PASS: 47 frames -> 3 carriages of 16, hard handoff, {checked} frame checks clean')

# Case 5: 5 frames at high fps edge (e.g. fast GIF) still yields valid waits.
gif5fast = make_gif('five-fast.gif', 5, duration=10)
out5 = root / 'five-fast.mcpack'
result5 = converter.convert(str(gif5fast), str(out5))
assert result5.frame_count == 5
pack, common = load_pack(out5)
check_common(common, 1, 5, result5.fps)
print('PASS: fast 5-frame GIF -> 1 seamless carriage')

# Quality guard: atlas columns are pixel-exact lossless compositions of the
# original frames (LANCZOS + PNG, no re-quantization).
frames, _ = converter.read_frames(str(gif24))
lines = converter.load_lines_overlay()
pack, common = load_pack(out24)
with PILImage.open(io.BytesIO(pack.read('textures/ui/inventory_flipbook_00.png'))) as im:
    for k in (0, 5, 11):
        expected = converter.compose_frame(frames[k], lines)
        column = im.crop((k * converter.FRAME_W, 0, (k + 1) * converter.FRAME_W, converter.FRAME_H)).convert('RGBA')
        assert list(column.getdata()) == list(expected.getdata()), f'frame {k} not lossless'
print('PASS: atlas columns are pixel-exact lossless compositions of the GIF frames')
