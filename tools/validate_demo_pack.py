from pathlib import Path
import json
import sys
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import converter

root = Path(__file__).resolve().parents[1]
gif = root / 'docs' / 'media' / 'AalyaCorriendo-original.gif'
out = Path('/tmp/aalya-segmented.mcpack')
info = converter.convert(str(gif), str(out))
assert info.original_count == 151
assert info.frame_count == 151
with zipfile.ZipFile(out) as pack:
    names = set(pack.namelist())
    atlas = sorted(n for n in names if n.startswith('textures/ui/inventory_flipbook_') and n.endswith('.png'))
    assert len(atlas) == 7, atlas
    common = json.loads(pack.read('ui/chouiui/chouiui_common.json'))
    assert common['inventory_flipbook']['frame_count'] == 22
    # Vanilla instant-step relay: wait_first -> show(0) -> hold -> hide(0)
    # -> rest -> show ... (hud_screen.json anim_item_name_text_alpha pattern).
    assert common['segment_06_wait_first']['next'] == '@chouiui.segment_06_show'
    assert common['segment_06_show'] == {'anim_type': 'alpha', 'from': 0, 'to': 1, 'duration': 0, 'next': '@chouiui.segment_06_hold'}
    assert common['segment_06_hold'] == {'anim_type': 'wait', 'duration': 22 / 25.0, 'next': '@chouiui.segment_06_hide'}
    assert common['segment_06_hide'] == {'anim_type': 'alpha', 'from': 1, 'to': 0, 'duration': 0, 'next': '@chouiui.segment_06_rest'}
    assert common['segment_06_rest'] == {'anim_type': 'wait', 'duration': (22 / 25.0) * 6, 'next': '@chouiui.segment_06_show'}
    assert 'crafting_screen' not in pack.read('ui/inventory_screen.json').decode()
    assert 'crafting_screen_pocket' not in pack.read('ui/inventory_screen_pocket.json').decode()
print(f'PASS: {info.original_count} GIF frames -> {len(atlas)} atlas carriages, {info.fps} fps average')
