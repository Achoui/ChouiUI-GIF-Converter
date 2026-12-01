from pathlib import Path
from PIL import Image, ImageDraw
import sys
import json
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

def check_chain(common, segments):
    # Crossfade handoff: wait(i) -> show(i+1) -> hide(i) -> wait(i+1).
    # The next carriage fades in over the current one before it fades out.
    for i in range(segments):
        anim = f'segment_{i:02d}'
        nxt = f'segment_{(i + 1) % segments:02d}'
        if segments == 1:
            assert common[f'{anim}_wait']['next'] == f'@chouiui.{anim}_hide'
            assert common[f'{anim}_hide']['next'] == f'@chouiui.{anim}_show'
            assert common[f'{anim}_show']['next'] == f'@chouiui.{anim}_wait'
        else:
            assert common[f'{anim}_wait']['next'] == f'@chouiui.{nxt}_show'
            assert common[f'{nxt}_show']['next'] == f'@chouiui.{anim}_hide'
            assert common[f'{anim}_hide']['next'] == f'@chouiui.{nxt}_wait'

# Case 1: 24 frames -> 2 carriages (23 + 1), nothing dropped.
gif = make_gif('twenty-four.gif', 24)
out = root / 'twenty-four.mcpack'
info = converter.probe(str(gif))
assert info.original_count == 24
assert info.frame_count == 24
result = converter.convert(str(gif), str(out))
assert result.frame_count == 24
assert out.exists() and out.stat().st_size > 0
with zipfile.ZipFile(out) as pack:
    names = set(pack.namelist())
    assert 'textures/ui/inventory_flipbook_00.png' in names
    assert 'textures/ui/inventory_flipbook_01.png' in names
    common = json.loads(pack.read('ui/chouiui/chouiui_common.json'))
    assert common['inventory_flipbook_00']['frame_count'] == 23
    assert common['inventory_flipbook_01']['frame_count'] == 1
    check_chain(common, 2)
print(f'PASS: {result.original_count} original frames -> {result.frame_count} segmented flipbook frames')

# Case 2: 200 frames -> 9 carriages, every frame kept (no resampling).
gif200 = make_gif('two-hundred.gif', 200)
out200 = root / 'two-hundred.mcpack'
info200 = converter.probe(str(gif200))
assert info200.original_count == 200
assert info200.frame_count == 200
result200 = converter.convert(str(gif200), str(out200))
assert result200.frame_count == 200, f'frames dropped: {result200.frame_count}'
with zipfile.ZipFile(out200) as pack:
    flipbooks = sorted(n for n in pack.namelist() if n.startswith('textures/ui/inventory_flipbook_'))
    assert len(flipbooks) == 9, flipbooks
    common = json.loads(pack.read('ui/chouiui/chouiui_common.json'))
    counts = [common[f'inventory_flipbook_{i:02d}']['frame_count'] for i in range(9)]
    assert sum(counts) == 200, counts
    assert counts[-1] == 200 - 8 * 23, counts
    check_chain(common, 9)
    # Quality: every carriage stays inside the safe atlas width.
    from PIL import Image
    import io
    for name in flipbooks:
        with Image.open(io.BytesIO(pack.read(name))) as im:
            assert im.size[0] <= converter.MAX_TEXTURE_WIDTH, (name, im.size)
print(f'PASS: 200 frames kept in {len(flipbooks)} carriages {counts}')

# Case 3: single carriage keeps the original v1.0 loop.
gif10 = make_gif('ten.gif', 10)
out10 = root / 'ten.mcpack'
result10 = converter.convert(str(gif10), str(out10))
assert result10.frame_count == 10
with zipfile.ZipFile(out10) as pack:
    common = json.loads(pack.read('ui/chouiui/chouiui_common.json'))
    check_chain(common, 1)
print('PASS: single-carriage loop intact')
