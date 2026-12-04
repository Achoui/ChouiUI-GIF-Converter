from pathlib import Path
import json
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import converter

root = Path(__file__).resolve().parents[1]
gif = root / 'docs' / 'media' / 'clean-inventory-overlay-demo.gif'
out = Path('/tmp/clean-overlay-demo.mcpack')
info = converter.convert(str(gif), str(out))
assert info.original_count == 3
assert info.frame_count == 3
with zipfile.ZipFile(out) as pack:
    names = set(pack.namelist())
    atlas = sorted(n for n in names if n.startswith('textures/ui/inventory_flipbook_') and n.endswith('.png'))
    assert len(atlas) == 1, atlas
    common = json.loads(pack.read('ui/chouiui/chouiui_common.json'))
    assert common['inventory_flipbook']['frame_count'] == 3
    assert 'crafting_screen' not in pack.read('ui/inventory_screen.json').decode()
    assert 'crafting_screen_pocket' not in pack.read('ui/inventory_screen_pocket.json').decode()
print(f'PASS: {info.original_count} GIF frames -> {len(atlas)} atlas carriages, {info.fps} fps average')
