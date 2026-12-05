# ChouiUI GIF Converter 1.0

Convert any GIF into an animated `.mcpack` resource pack for Minecraft Bedrock using the ChouiUI v2.3 template.

## Scope of the generated pack
This release changes only the player's inventory screen in **Survival and Creative**. Crafting tables, furnaces, smokers, blast furnaces, brewing stands, anvils, enchanting tables, chests and other workstation screens are left to Bedrock's vanilla UI. Creative keeps the vanilla block/item browser, with a Creative-only hamburger control mapped to the next inventory section.

## Features

- Clean inventory overlay: only the inventory frame, slot lines and controls are bundled; no character artwork is baked into the UI.
- Windows UI built with PySide6 in a frameless window with no maximize control.
- One main action button and a compact gear dialog for choosing the `.mcpack` export folder.
- Animated GIF preview using the same selected frames and overall timing as the generated pack.
- The converter uses a train of safe flipbook atlases with no frame limit: the GIF is split into equal-length carriages of up to 23 frames (`23 × 352 = 8096px`, below the common 8192px texture limit) and the converter creates as many carriages as the GIF needs, so every frame of the GIF is kept. Long GIFs are never sampled or cut. Every carriage runs its own self-timed JSON UI loop anchored to the moment the inventory opens: carriage i is revealed exactly at `i × L / fps` and hidden `L / fps` later on every loop, so carriages relay with an instant handoff and never blank, never overlap and never fire out of order. Equal carriage lengths plus one shared `flip_book` animation keep the frames in the GIF's original order on every loop. Flipbook playback runs at the GIF's own speed, up to 120 fps.
- The relay handoff uses the only instant-step pattern vanilla Bedrock itself ever uses (see `hud_screen.json` `anim_item_name_text_alpha_in/out/stay` in the vanilla resource pack): a REAL `from -> to` alpha animation with `duration: 0` for the switch and a `wait` for the hold. Constant-value animations (`from == to`) are never used anywhere in vanilla and stall the relay on device: the GIF then plays a single window and every carriage blanks until the screen is reopened.
- Aspect-true composition: GIF frames are scaled uniformly to fit the 352×332 inventory canvas and centered — never stretched, squashed or cropped — so any source aspect ratio (from 220×124 phone GIFs to 374×211 clips) keeps its original proportions inside the inventory art.
- `tools/test_relay_timing.py` replays the relay against a Bedrock JSON-UI timing simulator for 30 simulated minutes: the vanilla instant-step pattern is sample-exact (0 blank ticks, 0 ghost ticks, 0 order violations), while the old constant-animation pattern reproduces the on-device regression it caused.
- `pack_icon.png` generated from the first frame of the selected GIF.
- The selected GIF is the only animated content layer; the inventory overlay itself stays independent from the GIF.
- A new UUID is generated for every conversion.

## Windows

Install Python 3.8+ and the dependencies:

```bash
pip install -r requirements.txt
python main.py
```

The portable Windows executable is published as `ChouiGIFConverter.exe`.

## Android
The native Android project is located in `android/` and uses the same visual layout, gear dialog, dark colors and animated preview.

```bash
cd android
./gradlew assembleRelease
```

The Android package is published as `ChouiGIFConverter.apk` with version name `1.0`.
The Android app is named **Animated Inventory Minecraft Bedrock by Choui**. It keeps the original GIF filename when creating the `.mcpack`; for example, `my_animation.gif` produces `my_animation.mcpack`. Folder export uses Android's Storage Access Framework and falls back to a direct save dialog when a file provider cannot create a child document in the selected folder.

## Usage

Select a GIF and press the main button. The preview animates at the same overall speed as the generated pack. Press the gear icon in the top-right corner to choose an output folder. If no custom folder is selected, Windows saves the `.mcpack` next to the GIF and Android opens the system save dialog.

## Preview and drag & drop

The Windows preview uses Qt's native `QMovie` decoder, so it displays every original GIF frame with the GIF's own timing. Drop a `.gif` file anywhere on the application window to load it immediately; the normal file picker remains available through **SELECT GIF**.

## Real preview with AalyaCorriendo

The following evidence uses the supplied `AalyaCorriendo.gif`. The PNG is captured from the running Windows application. The animated GIF is generated from the same frame compositor used by the Android conversion path, so it shows the real inventory overlay and the original GIF motion without claiming to be an emulator recording.

![ChouiUI GIF Converter running on Windows with AalyaCorriendo.gif](docs/screenshots/windows-app-aalya.png)

![Animated Android preview compositor using AalyaCorriendo.gif](docs/media/android-preview-aalya.gif)

[Download the original AalyaCorriendo demo GIF](docs/media/AalyaCorriendo-original.gif)

The original frame delays are retained when the desktop preview is played. Pack export uses the average timing required by Bedrock's integer `fps` flipbook format and preserves the complete loop duration across all atlas carriages.
