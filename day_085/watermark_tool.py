"""Image Watermarking Tool

Watermark one image, or a whole folder, with Arabic text in Thuluth
or with your own watermark picture.
"""
import re
import sys
import tkinter as tk
from functools import lru_cache
from pathlib import Path
from tkinter import messagebox, ttk
from tkinter.filedialog import askdirectory, askopenfilename, asksaveasfilename

import arabic_reshaper
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps, ImageTk

try:                                   # python-bidi: name of the import changed between versions
    from bidi import get_display
except ImportError:
    try:
        from bidi.algorithm import get_display
    except ImportError:
        get_display = None

# When packaged with PyInstaller, bundled files are unpacked to sys._MEIPASS
HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
FONT_PATH = HERE / "LaylaThuluth.ttf"

DEFAULT_TEXT = "وليد"
LAYOUTS = ["Tiled (whole image)", "Centre", "Top left", "Top right", "Bottom left", "Bottom right"]
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")
PREVIEW_SIZE = (520, 360)
TILE_ANGLE = 30


# =====================================================================
#  Image logic (no GUI code in this section, so it is easy to test)
# =====================================================================
_ARABIC = re.compile("[؀-ۿݐ-ݿﭐ-﷿ﹰ-﻿]")


def shape_text(text):
    """Join Arabic letters and put them in visual order so Pillow draws them correctly."""
    if not _ARABIC.search(text):
        return text
    shaped = arabic_reshaper.reshape(text)
    return get_display(shaped) if get_display else shaped[::-1]


@lru_cache(maxsize=8)
def text_layer(text, px=400):
    """White text on a transparent background, cropped tight."""
    font = ImageFont.truetype(str(FONT_PATH), px, layout_engine=ImageFont.Layout.BASIC)
    shaped = shape_text(text)
    left, top, right, bottom = font.getbbox(shaped)
    if right <= left or bottom <= top:
        raise ValueError("The text produced no visible letters.")
    pad = int(px * 0.05)
    mask = Image.new("L", (right - left + 2 * pad, bottom - top + 2 * pad), 0)
    ImageDraw.Draw(mask).text((pad - left, pad - top), shaped, font=font, fill=255)
    layer = Image.new("RGBA", mask.size, (255, 255, 255, 0))
    layer.putalpha(mask)
    return layer


@lru_cache(maxsize=4)
def _image_layer(path, mtime):
    """Load a user-supplied watermark picture, cropped to its visible part."""
    im = Image.open(path)
    im = ImageOps.exif_transpose(im).convert("RGBA")
    im.thumbnail((1600, 1600), Image.LANCZOS)
    alpha = im.getchannel("A")
    if alpha.getextrema()[0] == 255:
        # No transparency: treat the colour of the top-left pixel as the background
        rgb = im.convert("RGB")
        background = Image.new("RGB", rgb.size, rgb.getpixel((0, 0)))
        diff = ImageChops.difference(rgb, background).convert("L")
        im.putalpha(diff.point([min(255, i * 4) for i in range(256)]))
    box = im.getchannel("A").point([255 if i > 8 else 0 for i in range(256)]).getbbox()
    if box is None:
        raise ValueError("That picture has no visible content to use as a watermark.")
    return im.crop(box)


def image_layer(path):
    p = Path(path)
    return _image_layer(str(p), p.stat().st_mtime)


def recolor(layer, color):
    """White / Black replace the colours; 'Original' keeps them."""
    if color == "Original":
        return layer.copy()
    rgb = (255, 255, 255) if color == "White" else (0, 0, 0)
    out = Image.new("RGBA", layer.size, rgb + (0,))
    out.putalpha(layer.getchannel("A"))
    return out


def with_opacity(layer, opacity):
    """Scale transparency so the strongest part of the mark has the chosen opacity (0-1)."""
    alpha = layer.getchannel("A")
    peak = alpha.getextrema()[1] or 1
    factor = opacity * 255 / peak
    layer = layer.copy()
    layer.putalpha(alpha.point([min(255, int(i * factor)) for i in range(256)]))
    return layer


def scale_to_width(layer, width):
    width = max(8, int(width))
    height = max(1, int(layer.height * width / layer.width))
    return layer.resize((width, height), Image.LANCZOS)


def build_tiled(layer, size, size_pct):
    """A canvas of `size` covered with the mark, rotated, in staggered rows."""
    bw, bh = size
    mark = scale_to_width(layer, bw * size_pct / 100)
    mark = mark.rotate(TILE_ANGLE, expand=True, resample=Image.BICUBIC)
    step_x, step_y = int(mark.width * 1.35), int(mark.height * 1.25)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    row = 0
    for y in range(-step_y, bh + step_y, step_y):
        shift = step_x // 2 if row % 2 else 0
        for x in range(-step_x + shift, bw + step_x, step_x):
            canvas.paste(mark, (x, y))      # cells never overlap, so no mask is needed
        row += 1
    return canvas


def apply_watermark(base, layer, layout, size_pct, opacity):
    """Return a new RGBA image: `base` with the (already coloured) `layer` on top."""
    base = base.convert("RGBA")
    layer = with_opacity(layer, opacity)
    bw, bh = base.size

    if layout.startswith("Tiled"):
        mark, pos = build_tiled(layer, base.size, size_pct), (0, 0)
    else:
        mark = scale_to_width(layer, bw * size_pct / 100)
        if mark.height > bh * 0.9:                      # never taller than the image
            mark = scale_to_width(mark, mark.width * bh * 0.9 / mark.height)
        margin = int(min(bw, bh) * 0.04)
        x, y = (bw - mark.width) // 2, (bh - mark.height) // 2      # Centre
        if "left" in layout:
            x = margin
        elif "right" in layout:
            x = bw - mark.width - margin
        if layout.startswith("Top"):
            y = margin
        elif layout.startswith("Bottom"):
            y = bh - mark.height - margin
        pos = (max(0, x), max(0, y))

    out = base.copy()
    out.alpha_composite(mark, dest=pos)
    return out


def make_layer(s):
    """Build the coloured watermark layer from the settings dictionary."""
    if s["source"] == "image":
        if not s["image_path"]:
            raise ValueError("Choose a watermark picture first.")
        return recolor(image_layer(s["image_path"]), s["color"])
    text = s["text"].strip()
    if not text:
        raise ValueError("Type the text you want as a watermark.")
    return recolor(text_layer(text), "White" if s["color"] == "Original" else s["color"])


def render(base, settings):
    return apply_watermark(base, make_layer(settings), settings["layout"],
                           settings["size"], settings["opacity"] / 100)


def save_image(img, path):
    if str(path).lower().endswith((".jpg", ".jpeg")):
        img.convert("RGB").save(path, quality=95)       # JPEG has no transparency
    else:
        img.save(path)


def watermark_file(src, dst, settings):
    """Open `src`, watermark it, save to `dst` (used by the batch mode)."""
    with Image.open(src) as im:
        im = ImageOps.exif_transpose(im)
        save_image(render(im, settings), dst)


# =====================================================================
#  GUI
# =====================================================================
class App(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=16)
        self.pack(fill="both", expand=True)
        self.original = None          # full-size image that was opened
        self.preview_src = None       # small copy for the live preview
        self.photo = None             # keep a reference or Tk drops the picture
        self.after_id = None
        self.batch = None

        self.source_var = tk.StringVar(value="text")
        self.text_var = tk.StringVar(value=DEFAULT_TEXT)
        self.image_path = ""
        self.layout_var = tk.StringVar(value=LAYOUTS[0])
        self.color_var = tk.StringVar(value="White")
        self.size_var = tk.DoubleVar(value=18)
        self.opacity_var = tk.DoubleVar(value=35)
        self.status_var = tk.StringVar(value="Open an image to get started.")

        self._build()
        self._update_source_state()

    # ----- layout -----
    def _build(self):
        ttk.Label(self, text="Image Watermarking Tool",
                  font=("Segoe UI", 16, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(self, text="Watermark one image or a whole folder",
                  foreground="#666").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 12))

        frame = tk.Frame(self, width=PREVIEW_SIZE[0], height=PREVIEW_SIZE[1], bg="#2b2b2b")
        frame.grid(row=2, column=0, rowspan=2, padx=(0, 16), sticky="n")
        frame.grid_propagate(False)
        frame.pack_propagate(False)
        self.preview = tk.Label(frame, text="No image loaded", bg="#2b2b2b", fg="#aaa")
        self.preview.pack(expand=True)

        controls = ttk.LabelFrame(self, text="Watermark", padding=12)
        controls.grid(row=2, column=1, sticky="new")
        controls.columnconfigure(0, weight=1)

        ttk.Radiobutton(controls, text="Text (Thuluth)", value="text", variable=self.source_var,
                        command=self._on_source).grid(row=0, column=0, sticky="w")
        self.text_entry = ttk.Entry(controls, textvariable=self.text_var, font=("Segoe UI", 14),
                                    justify="center")
        self.text_entry.grid(row=1, column=0, sticky="ew", pady=(2, 8))
        self.text_var.trace_add("write", lambda *_: self.schedule_refresh())

        ttk.Radiobutton(controls, text="My own picture", value="image", variable=self.source_var,
                        command=self._on_source).grid(row=2, column=0, sticky="w")
        pick = ttk.Frame(controls)
        pick.grid(row=3, column=0, sticky="ew", pady=(2, 10))
        pick.columnconfigure(1, weight=1)
        self.pick_btn = ttk.Button(pick, text="Choose…", command=self.choose_watermark)
        self.pick_btn.grid(row=0, column=0)
        self.pick_label = ttk.Label(pick, text="none chosen", foreground="#666")
        self.pick_label.grid(row=0, column=1, sticky="w", padx=8)

        ttk.Label(controls, text="Layout").grid(row=4, column=0, sticky="w")
        box = ttk.Combobox(controls, textvariable=self.layout_var, values=LAYOUTS,
                           state="readonly")
        box.grid(row=5, column=0, sticky="ew", pady=(0, 10))
        box.bind("<<ComboboxSelected>>", self._on_layout)

        ttk.Label(controls, text="Colour").grid(row=6, column=0, sticky="w")
        colours = ttk.Frame(controls)
        colours.grid(row=7, column=0, sticky="w", pady=(0, 10))
        self.color_buttons = {}
        for c in ("White", "Black", "Original"):
            b = ttk.Radiobutton(colours, text=c, value=c, variable=self.color_var,
                                command=self.schedule_refresh)
            b.pack(side="left", padx=(0, 10))
            self.color_buttons[c] = b

        self.size_label = ttk.Label(controls, text="Size: 18%")
        self.size_label.grid(row=8, column=0, sticky="w")
        ttk.Scale(controls, from_=5, to=100, variable=self.size_var,
                  command=lambda v: self.schedule_refresh()).grid(row=9, column=0, sticky="ew",
                                                                  pady=(0, 10))
        self.opacity_label = ttk.Label(controls, text="Opacity: 35%")
        self.opacity_label.grid(row=10, column=0, sticky="w")
        ttk.Scale(controls, from_=5, to=100, variable=self.opacity_var,
                  command=lambda v: self.schedule_refresh()).grid(row=11, column=0, sticky="ew")

        buttons = ttk.Frame(self)
        buttons.grid(row=3, column=1, sticky="sew", pady=(14, 0))
        self.open_btn = ttk.Button(buttons, text="Open image…", command=self.open_image)
        self.open_btn.pack(fill="x", pady=2)
        self.save_btn = ttk.Button(buttons, text="Save watermarked image…",
                                   command=self.save_one, state="disabled")
        self.save_btn.pack(fill="x", pady=2)
        self.batch_btn = ttk.Button(buttons, text="Watermark a whole folder…",
                                    command=self.start_batch)
        self.batch_btn.pack(fill="x", pady=2)

        self.progress = ttk.Progressbar(self, mode="determinate")
        self.progress.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(14, 0))
        ttk.Label(self, textvariable=self.status_var, foreground="#555").grid(
            row=9, column=0, columnspan=2, sticky="w", pady=(6, 0))

    # ----- settings / small events -----
    def settings(self):
        return {
            "source": self.source_var.get(), "text": self.text_var.get(),
            "image_path": self.image_path, "layout": self.layout_var.get(),
            "color": self.color_var.get(), "size": self.size_var.get(),
            "opacity": self.opacity_var.get(),
        }

    def _on_source(self):
        self._update_source_state()
        self.schedule_refresh()

    def _update_source_state(self):
        is_text = self.source_var.get() == "text"
        self.text_entry.config(state="normal" if is_text else "disabled")
        self.pick_btn.config(state="disabled" if is_text else "normal")
        self.color_buttons["Original"].config(state="disabled" if is_text else "normal")
        if is_text and self.color_var.get() == "Original":
            self.color_var.set("White")

    def _on_layout(self, _event=None):
        self.size_var.set(18 if self.layout_var.get().startswith("Tiled") else 40)
        self.schedule_refresh()

    def choose_watermark(self):
        path = askopenfilename(title="Choose your watermark picture",
                               filetypes=[("Images", ("*.png", "*.jpg", "*.jpeg")),
                                          ("All files", "*.*")])
        if path:
            self.image_path = path
            self.pick_label.config(text=Path(path).name)
            self.source_var.set("image")
            self._update_source_state()
            self.schedule_refresh()

    # ----- preview -----
    def schedule_refresh(self):
        self.size_label.config(text=f"Size: {int(self.size_var.get())}%")
        self.opacity_label.config(text=f"Opacity: {int(self.opacity_var.get())}%")
        if self.after_id:
            self.after_cancel(self.after_id)
        self.after_id = self.after(150, self.refresh)     # wait until typing/dragging pauses

    def refresh(self):
        self.after_id = None
        if self.preview_src is None:
            return
        try:
            small = render(self.preview_src, self.settings())
        except Exception as e:
            self.status_var.set(str(e))
            return
        self.photo = ImageTk.PhotoImage(small)
        self.preview.config(image=self.photo, text="")

    # ----- single image -----
    def open_image(self):
        path = askopenfilename(title="Choose an image",
                               filetypes=[("Images", ("*.png", "*.jpg", "*.jpeg")),
                                          ("All files", "*.*")])
        if not path:
            return
        try:
            with Image.open(path) as im:
                self.original = ImageOps.exif_transpose(im).copy()
        except Exception as e:
            messagebox.showerror("Could not open image", str(e))
            return
        self.preview_src = self.original.copy()
        self.preview_src.thumbnail(PREVIEW_SIZE, Image.LANCZOS)
        self.save_btn.config(state="normal")
        self.status_var.set(f"Loaded {Path(path).name}  ({self.original.width}×{self.original.height})")
        self.refresh()

    def save_one(self):
        try:
            result = render(self.original, self.settings())
        except Exception as e:
            messagebox.showerror("Cannot create the watermark", str(e))
            return
        path = asksaveasfilename(defaultextension=".png", initialfile="watermarked.png",
                                 filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg")])
        if not path:
            return
        save_image(result, path)
        self.status_var.set(f"Saved to {path}")

    # ----- whole folder -----
    def start_batch(self):
        settings = self.settings()
        try:
            make_layer(settings)                      # fail early if the watermark is not ready
        except Exception as e:
            messagebox.showerror("Cannot create the watermark", str(e))
            return
        src = askdirectory(title="Choose the folder that contains your images")
        if not src:
            return
        files = sorted(p for p in Path(src).iterdir()
                       if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES
                       and not p.stem.endswith("_watermarked"))
        if not files:
            messagebox.showinfo("No images", "That folder has no PNG or JPG images.")
            return
        out = askdirectory(title="Choose where to save the watermarked copies",
                           initialdir=src)
        if not out:
            return
        self.batch = {"files": files, "out": Path(out), "i": 0, "errors": [], "settings": settings}
        self.progress.config(maximum=len(files), value=0)
        for b in (self.open_btn, self.save_btn, self.batch_btn):
            b.config(state="disabled")
        self.after(10, self._batch_step)

    def _batch_step(self):
        b = self.batch
        if b["i"] < len(b["files"]):
            src = b["files"][b["i"]]
            dst = b["out"] / f"{src.stem}_watermarked{src.suffix}"
            try:
                watermark_file(src, dst, b["settings"])
            except Exception as e:
                b["errors"].append(f"{src.name}: {e}")
            b["i"] += 1
            self.progress.config(value=b["i"])
            self.status_var.set(f"Watermarking {b['i']} of {len(b['files'])}…")
            self.after(1, self._batch_step)          # one file at a time keeps the window responsive
            return
        done = len(b["files"]) - len(b["errors"])
        self.status_var.set(f"Done: {done} image(s) saved to {b['out']}")
        self.open_btn.config(state="normal")
        self.batch_btn.config(state="normal")
        self.save_btn.config(state="normal" if self.original is not None else "disabled")
        if b["errors"]:
            messagebox.showwarning("Finished with problems", "\n".join(b["errors"][:10]))
        else:
            messagebox.showinfo("Finished", f"{done} image(s) saved to:\n{b['out']}")
        self.batch = None


def main():
    window = tk.Tk()
    window.title("Image Watermarking Tool")
    window.minsize(820, 540)
    ttk.Style().theme_use("clam")
    App(window)
    window.mainloop()


if __name__ == "__main__":
    main()
