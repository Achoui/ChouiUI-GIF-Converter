package com.choui.animatedinventory;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.database.Cursor;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Color;
import android.graphics.Movie;
import android.graphics.PorterDuff;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.widget.ImageView;
import android.widget.ProgressBar;
import android.widget.TextView;
import android.widget.Toast;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;
import org.json.JSONArray;
import org.json.JSONObject;
public class MainActivity extends Activity {
    static final int MAX_FLIPBOOK_FRAMES = 23;
    // Train trick: the GIF is split into EQUAL-LENGTH carriages of at most
    // MAX_FLIPBOOK_FRAMES frames and the converter builds as many carriages
    // as the GIF needs, so no frame is ever dropped. Equal lengths keep every
    // carriage in phase with its flipbook forever: carriage i starts at
    // i * framesPerSegment / fps, so it is always on its own frame 0 exactly
    // when the relay reveals it. MAX_FLIPBOOK_SEGMENTS is only a sanity guard.
    static final int MAX_FLIPBOOK_SEGMENTS = 4096;

    static final int REQ_PERM = 7;

    File gifFile;
    File pendingOutput;
    Uri outputTree;
    String gifDisplayName = "Animated Inventory";

    ImageView preview;
    TextView info, status, folderValue, placeholderText;
    android.widget.Button selectButton, convertButton, folderButton;
    ProgressBar progress;
    final Handler handler = new Handler(Looper.getMainLooper());
    Movie previewMovie;
    Bitmap firstPreview, inventoryBase, inventoryLines;
    int previewTime=0, previewDuration=100, previewStep=100;

    @Override protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_main);

        try {
            inventoryBase = BitmapFactory.decodeStream(getAssets().open("template/textures/ui/inventory.png"));
            inventoryLines = BitmapFactory.decodeStream(getAssets().open("template/textures/ui/inventory_lines.png"));
        } catch (Exception ignored) {}

        preview = findViewById(R.id.preview);
        info = findViewById(R.id.info);
        status = findViewById(R.id.status);
        folderValue = findViewById(R.id.folderValue);
        placeholderText = findViewById(R.id.placeholderText);
        selectButton = findViewById(R.id.selectButton);
        convertButton = findViewById(R.id.convertButton);
        folderButton = findViewById(R.id.folderButton);
        progress = findViewById(R.id.progress);

        String saved = getPreferences(0).getString("outputTree", "");
        if (!saved.isEmpty()) {
            outputTree = Uri.parse(saved);
            folderValue.setText("Folder selected");
        }

        selectButton.setOnClickListener(v -> pickGif());
        convertButton.setOnClickListener(v -> convert());
        folderButton.setOnClickListener(v -> changeFolder());

    }


    void pickGif() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.setType("image/*");
        i.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"image/gif", "image/*"});
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(i, 1);
    }

    void changeFolder() {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE);
        i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION);
        startActivityForResult(i, 2);
    }

    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (resultCode != RESULT_OK || data == null) return;
        if (requestCode == 1) {
            try {
                Uri u = data.getData();
                try { getContentResolver().takePersistableUriPermission(u, data.getFlags() & Intent.FLAG_GRANT_READ_URI_PERMISSION); } catch (Exception ignored) {}
                gifFile = new File(getCacheDir(), "selected.gif");
                gifDisplayName = displayNameFor(u);
                try (InputStream in = getContentResolver().openInputStream(u); OutputStream out = new FileOutputStream(gifFile)) {
                    byte[] b = new byte[8192]; int n; while ((n = in.read(b)) > 0) out.write(b, 0, n);
                }
                placeholderText.setVisibility(View.GONE);
                info.setText(gifDisplayName);
                status.setText("Loading preview...");
                convertButton.setEnabled(true);
                loadPreview();
            } catch (Exception e) { status.setText("Could not read GIF"); }
        } else if (requestCode == 2) {
            outputTree = data.getData();
            try { getContentResolver().takePersistableUriPermission(outputTree, data.getFlags() & (Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION)); } catch (Exception ignored) {}
            getPreferences(0).edit().putString("outputTree", outputTree.toString()).apply();
            folderValue.setText(outputTree.getLastPathSegment() != null ? outputTree.getLastPathSegment() : "Folder selected");
            Toast.makeText(this, "Folder saved", Toast.LENGTH_SHORT).show();
        } else if (requestCode == 3 && pendingOutput != null) {
            try (InputStream in = new FileInputStream(pendingOutput); OutputStream out = getContentResolver().openOutputStream(data.getData(), "w")) {
                if (out == null) throw new IOException("No writable output stream");
                byte[] b = new byte[8192]; int n; while ((n = in.read(b)) > 0) out.write(b, 0, n);
                status.setText("MCPACK saved");
            } catch (Exception e) { status.setText("Could not save MCPACK"); }
        }
    }

    void loadPreview() {
        try {
            byte[] raw = readAll(gifFile);
            firstPreview = BitmapFactory.decodeByteArray(raw, 0, raw.length);
            previewMovie = Movie.decodeByteArray(raw, 0, raw.length);
            if (firstPreview == null || previewMovie == null) throw new IOException("GIF decode failed");
            previewDuration = Math.max(100, previewMovie.duration());
            previewStep = Math.max(16, previewDuration / Math.max(1, countGifFrames(raw)));
            previewTime = 0;
            int frames = countGifFrames(raw);
            String sizeStr = firstPreview.getWidth() + "x" + firstPreview.getHeight();
            info.setText(gifDisplayName + "  •  " + frames + " frames  •  " + sizeStr);
            status.setText("Ready to convert");
            handler.removeCallbacksAndMessages(null);
            handler.post(previewTick);
        } catch (Exception e) {
            status.setText("Could not read GIF");
        }
    }

    final Runnable previewTick = new Runnable() {
        @Override public void run() {
            if (previewMovie == null || firstPreview == null) return;
            int w = Math.max(1, preview.getWidth()), h = Math.max(1, preview.getHeight());
            Bitmap frame = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            Canvas c = new Canvas(frame); Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
            c.drawColor(Color.rgb(27,27,27));
            if (inventoryBase != null) c.drawBitmap(inventoryBase, null, new Rect(0,0,w,h), p);

            // Render each GIF frame on a fresh transparent layer. Drawing Movie
            // directly onto the previous composition makes Android retain
            // transparent/disposed pixels and produces the repeated-frame bug.
            Bitmap gifLayer = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            Canvas gifCanvas = new Canvas(gifLayer);
            gifCanvas.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR);
            previewMovie.setTime(previewTime);
            drawGifFitted(previewMovie, gifCanvas, p, w, h);
            c.drawBitmap(gifLayer, 0, 0, p);
            if (inventoryLines != null) c.drawBitmap(inventoryLines, null, new Rect(0,0,w,h), p);
            preview.setImageBitmap(frame);
            previewTime = (previewTime + previewStep) % previewDuration;
            handler.postDelayed(this, previewStep);
        }
    };

    void convert() {
        if (gifFile == null) return;
        selectButton.setEnabled(false);
        convertButton.setEnabled(false);
        progress.setVisibility(View.VISIBLE);
        progress.setProgress(0);
        status.setText("Converting...");

        new Thread(() -> {
            try {
                final File out = makePack();
                runOnUiThread(() -> {
                    selectButton.setEnabled(true);
                    convertButton.setEnabled(true);
                    progress.setVisibility(View.GONE);
                    try { saveToSelectedFolder(out); }
                    catch (Exception e) { status.setText("Could not save MCPACK"); }
                });
            } catch (final Exception e) {
                runOnUiThread(() -> {
                    selectButton.setEnabled(true);
                    convertButton.setEnabled(true);
                    progress.setVisibility(View.GONE);
                    status.setText("Error: " + e.getMessage());
                });
            }
        }).start();
    }

    /** Aspect-true fit: scale the GIF frame so it fills the canvas as much
     *  as possible without stretching, squashing or cropping pixels, then
     *  center it. Movie bounds are restored afterwards. */
    void drawGifFitted(Movie m, Canvas canvas, Paint p, int w, int h) {
        int gifW = Math.max(1, m.width());
        int gifH = Math.max(1, m.height());
        float s = Math.min((float) w / gifW, (float) h / gifH);
        int dw = Math.max(1, Math.round(gifW * s));
        int dh = Math.max(1, Math.round(gifH * s));
        int dx = (w - dw) / 2, dy = (h - dh) / 2;
        m.setBounds(dx, dy, dw, dh);
        m.draw(canvas, p);
        m.setBounds(0, 0, gifW, gifH);
    }

    File makePack() throws Exception {
        byte[] raw = readAll(gifFile);
        android.graphics.Movie m = android.graphics.Movie.decodeByteArray(raw, 0, raw.length);
        if (m == null) throw new RuntimeException("Cannot decode GIF");
        int w = 352, h = 332;
        int gifW = Math.max(1, m.width());
        int gifH = Math.max(1, m.height());
        int total = countGifFrames(raw);
        int count = Math.max(1, Math.min(MAX_FLIPBOOK_FRAMES * MAX_FLIPBOOK_SEGMENTS, total));
        int dur = m.duration() > 0 ? m.duration() : count * 100;
        int fps = Math.max(2, Math.min(120, Math.round(1000f * count / dur)));

        Paint p = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
        int segmentCount = (count + MAX_FLIPBOOK_FRAMES - 1) / MAX_FLIPBOOK_FRAMES;
        // Equal-length carriages: carriage i starts at i * framesPerSegment /
        // fps, so it is always on its own frame 0 exactly when the relay
        // reveals it, on every loop.
        int framesPerSegment = (count + segmentCount - 1) / segmentCount;
        Map<String, Bitmap> sheets = new HashMap<>();
        for (int n = 0; n < count; n++) {
            int t = count == 1 ? 0 : (int) (dur * n / (float) (count - 1));
            m.setTime(t);
            int segment = n / framesPerSegment;
            int local = n % framesPerSegment;
            Bitmap sheet = sheets.get("" + segment);
            if (sheet == null) {
                sheet = Bitmap.createBitmap(w * framesPerSegment, h, Bitmap.Config.ARGB_8888);
                sheets.put("" + segment, sheet);
            }
            Bitmap frame = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
            Canvas frameCanvas = new Canvas(frame);
            frameCanvas.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR);
            drawGifFitted(m, frameCanvas, p, w, h);
            new Canvas(sheet).drawBitmap(frame, local * w, 0, p);
            frame.recycle();
            final int dn = n + 1;
            runOnUiThread(() -> {
                progress.setMax(count);
                progress.setProgress(dn);
            });
        }

        m.setTime(0);
        Bitmap packIcon = Bitmap.createBitmap(256, 256, Bitmap.Config.ARGB_8888);
        Canvas ic = new Canvas(packIcon);
        ic.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR);
        drawGifFitted(m, ic, p, 256, 256);
        ByteArrayOutputStream iconOut = new ByteArrayOutputStream();
        packIcon.compress(Bitmap.CompressFormat.PNG, 100, iconOut);

        Map<String, byte[]> files = new HashMap<>();
        loadAssets(files, "template", "");
        int[] segmentFrames = new int[segmentCount];
        for (int segment = 0; segment < segmentCount; segment++) {
            Bitmap sheet = sheets.get("" + segment);
            int realFrames = Math.min(framesPerSegment, count - segment * framesPerSegment);
            // Pad the atlas (never the timing) with copies of the last real
            // frame so every carriage feeds the shared flipbook exactly
            // framesPerSegment frames. Pad columns only show at the tail of
            // the last carriage's window, so the loop seam reads as a short
            // hold on the GIF's final frame.
            if (realFrames < framesPerSegment) {
                int t = count == 1 ? 0 : (int) (dur * (count - 1) / (float) (count - 1));
                m.setTime(t);
                Bitmap frame = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888);
                Canvas frameCanvas = new Canvas(frame);
                frameCanvas.drawColor(Color.TRANSPARENT, PorterDuff.Mode.CLEAR);
                drawGifFitted(m, frameCanvas, p, w, h);
                Canvas padCanvas = new Canvas(sheet);
                for (int pad = realFrames; pad < framesPerSegment; pad++) {
                    padCanvas.drawBitmap(frame, pad * w, 0, p);
                }
                frame.recycle();
            }
            segmentFrames[segment] = framesPerSegment;
            ByteArrayOutputStream sheetOut = new ByteArrayOutputStream();
            sheet.compress(Bitmap.CompressFormat.PNG, 100, sheetOut);
            files.put("textures/ui/inventory_flipbook_" + String.format("%02d", segment) + ".png", sheetOut.toByteArray());
        }
        files.put("pack_icon.png", iconOut.toByteArray());
        String common = patchSegmentedCommon(new String(files.get("ui/chouiui/chouiui_common.json"), "UTF-8"), segmentFrames, fps);
        files.put("ui/chouiui/chouiui_common.json", common.getBytes("UTF-8"));

        String name = sanitize(gifDisplayName.replaceFirst("(?i)\\.gif$", "")) + ".mcpack";
        File outDir = getExternalFilesDir(null);
        if (outDir == null) outDir = getCacheDir();
        //noinspection ResultOfMethodCallIgnored
        outDir.mkdirs();
        File outFile = new File(outDir, name);

        ByteArrayOutputStream zipOut = new ByteArrayOutputStream();
        ZipOutputStream z = new ZipOutputStream(zipOut);
        for (Map.Entry<String, byte[]> e : files.entrySet()) {
            z.putNextEntry(new ZipEntry(e.getKey()));
            z.write(e.getValue());
            z.closeEntry();
        }
        z.close();
        try (OutputStream fos = new FileOutputStream(outFile)) {
            fos.write(zipOut.toByteArray());
        }
        return outFile;
    }

    String patchSegmentedCommon(String raw, int[] segmentFrames, int fps) throws Exception {
        JSONObject root = new JSONObject(raw);
        // Drop every animation and carriage left by previous conversions.
        List<String> stale = new ArrayList<>();
        Iterator<String> keys = root.keys();
        while (keys.hasNext()) {
            String k = keys.next();
            if (k.startsWith("inventory_flipbook") || k.startsWith("segment_")) stale.add(k);
        }
        for (String k : stale) root.remove(k);

        JSONArray oldControls = root.getJSONObject("java_bg_animated").getJSONArray("controls");
        JSONObject lines = oldControls.getJSONObject(oldControls.length() - 1);
        JSONArray controls = new JSONArray();
        int n = segmentFrames.length;
        int framesPerSegment = segmentFrames[0];
        double window = framesPerSegment / (double) Math.max(fps, 1);
        double period = window * n;
        // One shared flip_book drives every carriage, so frames always
        // advance in the original GIF order.
        root.put("inventory_flipbook", new JSONObject()
                .put("anim_type", "flip_book").put("initial_uv", new JSONArray().put(0).put(0))
                .put("frame_count", framesPerSegment).put("frame_step", 352).put("fps", fps));
        for (int i = 0; i < n; i++) {
            String name = String.format("%02d", i);
            String anim = "segment_" + name;
            JSONObject image = new JSONObject().put("type", "image")
                    .put("texture", "textures/ui/inventory_flipbook_" + name)
                    .put("size", new JSONArray().put(176).put(166)).put("offset", new JSONArray().put(0).put(0))
                    .put("anchor_from", "top_left").put("anchor_to", "top_left").put("layer", 0)
                    .put("alpha", i == 0 ? 1 : 0)
                    .put("uv", "@chouiui.inventory_flipbook")
                    .put("uv_size", new JSONArray().put(352).put(332))
                    .put("disable_anim_fast_forward", true);
            if (n > 1) {
                // Self-timed carriage relay: every carriage runs its OWN
                // self-contained chain (wait_first -> show -> hold -> hide ->
                // rest -> show ...), the same looping pattern vanilla
                // test_anims_screen.json uses, so nothing fires out of order
                // at load. Carriage 0 starts visible; the others start hidden
                // and wait for their slot at i * window. Every chain repeats
                // for exactly the same period, so the carriages never drift
                // apart.
                //
                // The handoff is an INSTANT alpha step, never a crossfade:
                // all carriages share one flip_book whose frame index wraps
                // back to its own column 0 exactly at every rail change, so
                // a fading outgoing carriage would paint a frame from a whole
                // segment earlier over the correct incoming one (a ghost
                // flash of a few milliseconds).
                //
                // The instant step itself uses the only pattern vanilla ever
                // uses for instant steps (hud_screen.json
                // anim_item_name_text_alpha_in/out/stay): a REAL from->to
                // alpha anim with duration 0; the holds are `wait` anims.
                // Constant-value anims (from == to) are never used anywhere
                // in vanilla and stall the chain in-game: the GIF plays one
                // window, the carriages flicker, and the inventory goes blank
                // until the screen is reopened.
                double start = window * i;
                root.put(anim + "_show", new JSONObject().put("anim_type", "alpha")
                        .put("from", 0).put("to", 1).put("duration", 0)
                        .put("next", "@chouiui." + anim + "_hold"));
                root.put(anim + "_hold", new JSONObject().put("anim_type", "wait")
                        .put("duration", window).put("next", "@chouiui." + anim + "_hide"));
                root.put(anim + "_hide", new JSONObject().put("anim_type", "alpha")
                        .put("from", 1).put("to", 0).put("duration", 0)
                        .put("next", "@chouiui." + anim + "_rest"));
                root.put(anim + "_rest", new JSONObject().put("anim_type", "wait")
                        .put("duration", period - window).put("next", "@chouiui." + anim + "_show"));
                root.put(anim + "_wait_first", new JSONObject().put("anim_type", "wait")
                        .put("duration", i == 0 ? window : start)
                        .put("next", "@chouiui." + anim + (i == 0 ? "_hide" : "_show")));
                image.put("anims", new JSONArray().put("@chouiui." + anim + "_wait_first"));
            }
            controls.put(new JSONObject().put("sheet_image_" + name, image));
        }
        controls.put(lines);
        root.getJSONObject("java_bg_animated").put("controls", controls);
        return root.toString(2);
    }


    void saveToSelectedFolder(File source) throws Exception {
        if (outputTree == null) {
            pendingOutput = source;
            Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            i.setType("application/octet-stream");
            i.putExtra(Intent.EXTRA_TITLE, source.getName());
            startActivityForResult(i, 3);
            return;
        }
        Uri doc;
        try {
            doc = DocumentsContract.createDocument(getContentResolver(), outputTree, "application/zip", source.getName());
            if (doc == null) throw new IOException("Folder did not return a document");
        } catch (Exception e) {
            // Some file providers do not implement createDocument correctly.
            // Keep the selected folder as the preference but offer a reliable
            // document save fallback instead of silently reporting success.
            pendingOutput = source;
            Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT);
            i.setType("application/zip");
            i.putExtra(Intent.EXTRA_TITLE, source.getName());
            i.addCategory(Intent.CATEGORY_OPENABLE);
            startActivityForResult(i, 3);
            return;
        }
        try (InputStream in = new FileInputStream(source); OutputStream out = getContentResolver().openOutputStream(doc, "w")) {
            if (out == null) throw new IOException("No writable output stream");
            byte[] b = new byte[8192]; int n; while ((n = in.read(b)) > 0) out.write(b, 0, n);
        }
        status.setText("Saved: " + source.getName());
        Toast.makeText(this, "Saved " + source.getName(), Toast.LENGTH_LONG).show();
    }
    String displayNameFor(Uri uri) {
        try (Cursor c = getContentResolver().query(uri, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) {
                String name = c.getString(0);
                if (name != null && !name.trim().isEmpty()) return name.replaceFirst("(?i)\\.gif$", "");
            }
        } catch (Exception ignored) {}
        String fallback = uri.getLastPathSegment();
        return sanitize(fallback == null ? "Animated Inventory" : fallback.replaceFirst("(?i)\\.gif$", ""));
    }

    static String sanitize(String s) {
        String cleaned = s.replaceAll("[^A-Za-z0-9 _-]", "").replaceAll("\\s+", " ").trim();
        if (cleaned.length() > 48) cleaned = cleaned.substring(0, 48);
        return cleaned.isEmpty() ? "Animated Inventory" : cleaned;
    }

    byte[] readAll(File f) throws Exception {
        java.io.InputStream in = new java.io.FileInputStream(f);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] b = new byte[8192];
        int n;
        while ((n = in.read(b)) > 0) out.write(b, 0, n);
        in.close();
        return out.toByteArray();
    }

    int countGifFrames(byte[] raw) {
        // Skip GIF signature + logical screen descriptor + global colour table.
        // Starting at byte 0 makes the old parser stop at the header and return 1.
        if (raw == null || raw.length < 13) return 1;
        int i = 6, n = 0;
        int packed = raw[10] & 255;
        i = 13;
        if ((packed & 128) != 0) i += 3 * (1 << ((packed & 7) + 1));
        while (i < raw.length) {
            int b = raw[i++] & 255;
            if (b == 0x3b) break;
            if (b == 0x2c) {
                if (i + 9 > raw.length) break;
                int imagePacked = raw[i + 8] & 255;
                i += 9;
                if ((imagePacked & 128) != 0) i += 3 * (1 << ((imagePacked & 7) + 1));
                if (i >= raw.length) break;
                i++;
                while (i < raw.length) {
                    int s = raw[i++] & 255;
                    if (s == 0) break;
                    i += s;
                }
                n++;
            } else if (b == 0x21) {
                if (i >= raw.length) break;
                i++;
                while (i < raw.length) {
                    int s = raw[i++] & 255;
                    if (s == 0) break;
                    i += s;
                }
            } else break;
        }
        return Math.max(1, n);
    }

    void loadAssets(Map<String, byte[]> out, String root, String rel) throws Exception {
        String[] list = getAssets().list(root + (rel.isEmpty() ? "" : "/" + rel));
        if (list == null) return;
        for (String s : list) {
            String r = rel.isEmpty() ? s : rel + "/" + s;
            String p = root + "/" + r;
            String[] sub = getAssets().list(p);
            if (sub != null && sub.length > 0) {
                loadAssets(out, root, r);
            } else {
                try (java.io.InputStream in = getAssets().open(p)) {
                    ByteArrayOutputStream o = new ByteArrayOutputStream();
                    byte[] b = new byte[8192];
                    int n;
                    while ((n = in.read(b)) > 0) o.write(b, 0, n);
                    out.put(r, o.toByteArray());
                }
            }
        }
    }


    @Override protected void onDestroy() {
        super.onDestroy();
        handler.removeCallbacksAndMessages(null);
    }
}
