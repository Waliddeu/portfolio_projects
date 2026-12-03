# Image Watermarking Tool

A small desktop app (Python + Tkinter) for adding a watermark to one image or to a whole folder of images. The watermark can be Arabic text in Thuluth calligraphy, or your own logo or picture. A live preview updates as you change the settings.

## Features

- **Two watermark types**
  - **Text (Thuluth):** type your text (default: "وليد") and it is drawn with the bundled Layla Thuluth font. Arabic letters are joined and ordered right-to-left correctly (`arabic-reshaper` + `python-bidi`).
  - **My own picture:** use a PNG/JPG logo. If it has no transparency, the top-left pixel colour is treated as the background and removed.
- **Layouts:** tiled across the whole image (rotated 30°, in staggered rows), centre, or any of the four corners.
- **Colour:** White, Black, or Original (keeps your picture's own colours; picture watermarks only).
- **Size and opacity sliders:** each 5–100%, with a live preview of the result.
- **Single image:** open a PNG/JPG, adjust the settings, and save it as PNG or JPEG.
- **Batch mode:** pick a folder, and every PNG/JPG in it is watermarked with the same settings. Copies are saved as `<name>_watermarked.<ext>` in a folder you choose, with a progress bar. Your originals are never changed, and files already ending in `_watermarked` are skipped.
- **Photo orientation is respected:** EXIF rotation is applied, so phone photos don't come out sideways.

## How to use

1. Run `python watermark_tool.py` (or launch `WalidWatermark.exe`).
2. Click **Open image…** to load a photo.
3. Choose **Text** or **My own picture**, then set the layout, colour, size and opacity.
4. Click **Save watermarked image…**, or **Watermark a whole folder…** to process many images at once.

## Installation

```bash
pip install -r requirements.txt
python watermark_tool.py
```

## Build a Windows executable

```bat
build.bat
```

This uses PyInstaller to create `dist/WalidWatermark/WalidWatermark.exe`, with the font bundled inside.

## Credits

Arabic text uses the **Layla Thuluth** font by Mohammed Isam, under the SIL Open Font License 1.1 (see `OFL.txt`).
