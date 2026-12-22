"""PDFKit Studio — 100% Offline PDF Toolkit by Valyriancipher.

Merge, split/extract pages, compress, rotate, and convert images to PDF
completely offline on your PC. Requires `pypdf` and `Pillow`.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image
from pypdf import PdfReader, PdfWriter

APP_TITLE = "PDFKit Studio — Offline PDF Toolkit"


def parse_page_ranges(spec: str, max_pages: int) -> list[int]:
    """Parse '1-3, 5, 8-10' into sorted unique 0-based page indices."""
    spec = spec.strip()
    if not spec:
        return list(range(max_pages))
    indices: list[int] = []
    seen: set[int] = set()
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_s, end_s = part.split("-", 1)
            start = max(1, int(start_s.strip()))
            end = min(max_pages, int(end_s.strip()))
            for p in range(start, end + 1):
                if (p - 1) not in seen:
                    seen.add(p - 1)
                    indices.append(p - 1)
        else:
            p = int(part)
            if 1 <= p <= max_pages and (p - 1) not in seen:
                seen.add(p - 1)
                indices.append(p - 1)
    return indices


def merge_pdfs(input_paths: list[Path], output_path: Path) -> int:
    writer = PdfWriter()
    total_pages = 0
    for path in input_paths:
        reader = PdfReader(str(path))
        for page in reader.pages:
            writer.add_page(page)
            total_pages += 1
    with output_path.open("wb") as out:
        writer.write(out)
    return total_pages


def extract_pages(input_path: Path, page_spec: str, output_path: Path) -> int:
    reader = PdfReader(str(input_path))
    indices = parse_page_ranges(page_spec, len(reader.pages))
    if not indices:
        raise ValueError("No valid pages selected.")
    writer = PdfWriter()
    for idx in indices:
        writer.add_page(reader.pages[idx])
    with output_path.open("wb") as out:
        writer.write(out)
    return len(indices)


def split_all_pages(input_path: Path, output_dir: Path) -> int:
    reader = PdfReader(str(input_path))
    output_dir.mkdir(parents=True, exist_ok=True)
    for i, page in enumerate(reader.pages, start=1):
        writer = PdfWriter()
        writer.add_page(page)
        out_file = output_dir / f"{input_path.stem}_page_{i:03d}.pdf"
        with out_file.open("wb") as out:
            writer.write(out)
    return len(reader.pages)


def compress_pdf(input_path: Path, output_path: Path) -> tuple[int, int]:
    before = input_path.stat().st_size
    reader = PdfReader(str(input_path))
    writer = PdfWriter()
    for page in reader.pages:
        writer.add_page(page)
    for page in writer.pages:
        page.compress_content_streams()
    writer.compress_identical_objects()
    with output_path.open("wb") as out:
        writer.write(out)
    after = output_path.stat().st_size
    return before, after


def rotate_pdf(input_path: Path, angle: int, page_spec: str, output_path: Path) -> int:
    reader = PdfReader(str(input_path))
    targets = set(parse_page_ranges(page_spec, len(reader.pages)))
    writer = PdfWriter()
    rotated = 0
    for idx, page in enumerate(reader.pages):
        if idx in targets:
            page.rotate(angle)
            rotated += 1
        writer.add_page(page)
    with output_path.open("wb") as out:
        writer.write(out)
    return rotated


def images_to_pdf(image_paths: list[Path], output_path: Path) -> int:
    if not image_paths:
        raise ValueError("No images selected.")
    rgb_images: list[Image.Image] = []
    for p in image_paths:
        img = Image.open(p)
        if img.mode in ("RGBA", "LA", "P"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            converted = img.convert("RGBA")
            bg.paste(converted, mask=converted.split()[-1])
            rgb_images.append(bg)
        else:
            rgb_images.append(img.convert("RGB"))
    first, rest = rgb_images[0], rgb_images[1:]
    first.save(str(output_path), "PDF", resolution=150.0, save_all=True, append_images=rest)
    for img in rgb_images:
        img.close()
    return len(image_paths)


def fmt_bytes(size: int) -> str:
    val = float(size)
    for u in ("B", "KB", "MB", "GB"):
        if val < 1024.0 or u == "GB":
            return f"{val:.1f} {u}" if u != "B" else f"{int(val)} B"
        val /= 1024.0
    return f"{size} B"


class PDFKitApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(APP_TITLE)
        self.root.geometry("820x560")
        self.root.configure(bg="#0f1117")
        self.merge_files: list[Path] = []
        self.img_files: list[Path] = []
        self._build_ui()

    def _build_ui(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#0f1117")
        style.configure("TLabel", background="#0f1117", foreground="#f1f5f9", font=("Segoe UI", 10))
        style.configure("Title.TLabel", background="#0f1117", foreground="#f8fafc", font=("Segoe UI", 16, "bold"))
        style.configure("TNotebook", background="#0f1117", borderwidth=0)
        style.configure("TNotebook.Tab", background="#181c26", foreground="#cbd5e1", padding=(14, 8), font=("Segoe UI", 9, "bold"))
        style.map("TNotebook.Tab", background=[("selected", "#6366f1")], foreground=[("selected", "#ffffff")])
        style.configure("Accent.TButton", background="#6366f1", foreground="#ffffff", font=("Segoe UI", 10, "bold"), padding=6)
        style.map("Accent.TButton", background=[("active", "#818cf8")])

        hdr = ttk.Frame(self.root, padding=(18, 14))
        hdr.pack(fill="x")
        ttk.Label(hdr, text="PDFKit Studio", style="Title.TLabel").pack(side="left")
        ttk.Label(hdr, text="100% Offline PDF Toolkit · by Valyriancipher", foreground="#94a3b8").pack(side="left", padx=12)

        nb = ttk.Notebook(self.root)
        nb.pack(fill="both", expand=True, padx=18, pady=(0, 10))

        self._build_merge_tab(nb)
        self._build_split_tab(nb)
        self._build_compress_tab(nb)
        self._build_rotate_tab(nb)
        self._build_img2pdf_tab(nb)

        self.status_var = tk.StringVar(value="Ready — all files stay 100% offline on your PC.")
        ttk.Label(self.root, textvariable=self.status_var, foreground="#94a3b8", padding=(18, 0, 18, 10)).pack(anchor="w")

    def _build_merge_tab(self, nb: ttk.Notebook) -> None:
        tab = ttk.Frame(nb, padding=14)
        nb.add(tab, text="Merge PDFs")
        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(0, 8))
        ttk.Button(top, text="+ Add PDFs", style="Accent.TButton", command=self._add_merge_pdfs).pack(side="left")
        ttk.Button(top, text="Move Up", command=lambda: self._move_item(self.merge_lb, self.merge_files, -1)).pack(side="left", padx=6)
        ttk.Button(top, text="Move Down", command=lambda: self._move_item(self.merge_lb, self.merge_files, 1)).pack(side="left")
        ttk.Button(top, text="Remove", command=lambda: self._remove_item(self.merge_lb, self.merge_files)).pack(side="left", padx=6)
        ttk.Button(top, text="Clear", command=lambda: self._clear_items(self.merge_lb, self.merge_files)).pack(side="left")

        self.merge_lb = tk.Listbox(tab, bg="#181c26", fg="#f1f5f9", selectbackground="#4f46e5", relief="flat", font=("Segoe UI", 9))
        self.merge_lb.pack(fill="both", expand=True, pady=(0, 10))
        ttk.Button(tab, text="Merge & Save PDF", style="Accent.TButton", command=self._do_merge).pack(anchor="e")

    def _build_split_tab(self, nb: ttk.Notebook) -> None:
        tab = ttk.Frame(nb, padding=14)
        nb.add(tab, text="Split / Extract")
        self.split_path = tk.StringVar()
        row1 = ttk.Frame(tab)
        row1.pack(fill="x", pady=6)
        ttk.Label(row1, text="Source PDF:").pack(side="left")
        tk.Entry(row1, textvariable=self.split_path, bg="#181c26", fg="#f1f5f9", relief="flat").pack(side="left", fill="x", expand=True, padx=8, ipady=4)
        ttk.Button(row1, text="Browse", command=lambda: self._pick_single_pdf(self.split_path)).pack(side="left")

        row2 = ttk.Frame(tab)
        row2.pack(fill="x", pady=10)
        ttk.Label(row2, text="Page Range (e.g. 1-3, 5, 8-10):").pack(side="left")
        self.split_range = tk.Entry(row2, bg="#181c26", fg="#f1f5f9", relief="flat", width=26)
        self.split_range.pack(side="left", padx=8, ipady=4)

        row3 = ttk.Frame(tab)
        row3.pack(fill="x", pady=14)
        ttk.Button(row3, text="Extract Selected Pages to PDF", style="Accent.TButton", command=self._do_extract).pack(side="left")
        ttk.Button(row3, text="Split Every Page into Folder", command=self._do_split_all).pack(side="left", padx=10)

    def _build_compress_tab(self, nb: ttk.Notebook) -> None:
        tab = ttk.Frame(nb, padding=14)
        nb.add(tab, text="Compress")
        self.comp_path = tk.StringVar()
        row = ttk.Frame(tab)
        row.pack(fill="x", pady=10)
        ttk.Label(row, text="Source PDF:").pack(side="left")
        tk.Entry(row, textvariable=self.comp_path, bg="#181c26", fg="#f1f5f9", relief="flat").pack(side="left", fill="x", expand=True, padx=8, ipady=4)
        ttk.Button(row, text="Browse", command=lambda: self._pick_single_pdf(self.comp_path)).pack(side="left")
        ttk.Label(tab, text="Applies lossless content stream compression and removes duplicate/orphan PDF objects.", foreground="#94a3b8").pack(anchor="w", pady=6)
        ttk.Button(tab, text="Compress & Save PDF", style="Accent.TButton", command=self._do_compress).pack(anchor="w", pady=10)

    def _build_rotate_tab(self, nb: ttk.Notebook) -> None:
        tab = ttk.Frame(nb, padding=14)
        nb.add(tab, text="Rotate")
        self.rot_path = tk.StringVar()
        row1 = ttk.Frame(tab)
        row1.pack(fill="x", pady=6)
        ttk.Label(row1, text="Source PDF:").pack(side="left")
        tk.Entry(row1, textvariable=self.rot_path, bg="#181c26", fg="#f1f5f9", relief="flat").pack(side="left", fill="x", expand=True, padx=8, ipady=4)
        ttk.Button(row1, text="Browse", command=lambda: self._pick_single_pdf(self.rot_path)).pack(side="left")

        row2 = ttk.Frame(tab)
        row2.pack(fill="x", pady=10)
        ttk.Label(row2, text="Angle:").pack(side="left")
        self.rot_angle = tk.IntVar(value=90)
        for deg in (90, 180, 270):
            tk.Radiobutton(row2, text=f"{deg}° CW", variable=self.rot_angle, value=deg, bg="#0f1117", fg="#f1f5f9", selectcolor="#181c26", activebackground="#0f1117").pack(side="left", padx=8)

        row3 = ttk.Frame(tab)
        row3.pack(fill="x", pady=8)
        ttk.Label(row3, text="Pages (blank = all, e.g. 1-2, 4):").pack(side="left")
        self.rot_pages = tk.Entry(row3, bg="#181c26", fg="#f1f5f9", relief="flat", width=26)
        self.rot_pages.pack(side="left", padx=8, ipady=4)

        ttk.Button(tab, text="Rotate & Save PDF", style="Accent.TButton", command=self._do_rotate).pack(anchor="w", pady=12)

    def _build_img2pdf_tab(self, nb: ttk.Notebook) -> None:
        tab = ttk.Frame(nb, padding=14)
        nb.add(tab, text="Images → PDF")
        top = ttk.Frame(tab)
        top.pack(fill="x", pady=(0, 8))
        ttk.Button(top, text="+ Add Images", style="Accent.TButton", command=self._add_images).pack(side="left")
        ttk.Button(top, text="Move Up", command=lambda: self._move_item(self.img_lb, self.img_files, -1)).pack(side="left", padx=6)
        ttk.Button(top, text="Move Down", command=lambda: self._move_item(self.img_lb, self.img_files, 1)).pack(side="left")
        ttk.Button(top, text="Remove", command=lambda: self._remove_item(self.img_lb, self.img_files)).pack(side="left", padx=6)
        ttk.Button(top, text="Clear", command=lambda: self._clear_items(self.img_lb, self.img_files)).pack(side="left")

        self.img_lb = tk.Listbox(tab, bg="#181c26", fg="#f1f5f9", selectbackground="#4f46e5", relief="flat", font=("Segoe UI", 9))
        self.img_lb.pack(fill="both", expand=True, pady=(0, 10))
        ttk.Button(tab, text="Convert Images to PDF", style="Accent.TButton", command=self._do_img2pdf).pack(anchor="e")

    def _pick_single_pdf(self, var: tk.StringVar) -> None:
        path = filedialog.askopenfilename(filetypes=[("PDF Files", "*.pdf")])
        if path:
            var.set(path)

    def _add_merge_pdfs(self) -> None:
        for p in filedialog.askopenfilenames(filetypes=[("PDF Files", "*.pdf")]):
            path = Path(p)
            self.merge_files.append(path)
            self.merge_lb.insert("end", f"{path.name}  —  {path.parent}")

    def _add_images(self) -> None:
        for p in filedialog.askopenfilenames(filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp")]):
            path = Path(p)
            self.img_files.append(path)
            self.img_lb.insert("end", f"{path.name}  —  {path.parent}")

    def _move_item(self, lb: tk.Listbox, items: list[Path], delta: int) -> None:
        sel = lb.curselection()
        if not sel:
            return
        i = sel[0]
        j = i + delta
        if 0 <= j < len(items):
            items[i], items[j] = items[j], items[i]
            txt = lb.get(i)
            lb.delete(i)
            lb.insert(j, txt)
            lb.selection_set(j)

    def _remove_item(self, lb: tk.Listbox, items: list[Path]) -> None:
        sel = lb.curselection()
        if sel:
            idx = sel[0]
            items.pop(idx)
            lb.delete(idx)

    def _clear_items(self, lb: tk.Listbox, items: list[Path]) -> None:
        items.clear()
        lb.delete(0, "end")

    def _do_merge(self) -> None:
        if len(self.merge_files) < 2:
            messagebox.showwarning("PDFKit Studio", "Add at least 2 PDF files to merge.")
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not out:
            return
        try:
            pages = merge_pdfs(self.merge_files, Path(out))
            self.status_var.set(f"Merged {len(self.merge_files)} PDFs ({pages} pages) → {out}")
            messagebox.showinfo("Done", f"Merged {pages} pages successfully!")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _do_extract(self) -> None:
        src = Path(self.split_path.get().strip())
        if not src.is_file():
            messagebox.showwarning("PDFKit Studio", "Choose a source PDF first.")
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not out:
            return
        try:
            count = extract_pages(src, self.split_range.get(), Path(out))
            self.status_var.set(f"Extracted {count} page(s) → {out}")
            messagebox.showinfo("Done", f"Extracted {count} page(s) successfully!")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _do_split_all(self) -> None:
        src = Path(self.split_path.get().strip())
        if not src.is_file():
            messagebox.showwarning("PDFKit Studio", "Choose a source PDF first.")
            return
        out_dir = filedialog.askdirectory(title="Select output folder for split pages")
        if not out_dir:
            return
        try:
            count = split_all_pages(src, Path(out_dir))
            self.status_var.set(f"Split into {count} individual PDFs in {out_dir}")
            messagebox.showinfo("Done", f"Split into {count} files successfully!")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _do_compress(self) -> None:
        src = Path(self.comp_path.get().strip())
        if not src.is_file():
            messagebox.showwarning("PDFKit Studio", "Choose a source PDF first.")
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not out:
            return
        try:
            before, after = compress_pdf(src, Path(out))
            saved_pct = max(0.0, (1 - after / max(before, 1)) * 100)
            msg = f"Compressed: {fmt_bytes(before)} → {fmt_bytes(after)} ({saved_pct:.1f}% smaller)"
            self.status_var.set(msg)
            messagebox.showinfo("Done", msg)
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _do_rotate(self) -> None:
        src = Path(self.rot_path.get().strip())
        if not src.is_file():
            messagebox.showwarning("PDFKit Studio", "Choose a source PDF first.")
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not out:
            return
        try:
            count = rotate_pdf(src, self.rot_angle.get(), self.rot_pages.get(), Path(out))
            self.status_var.set(f"Rotated {count} page(s) by {self.rot_angle.get()}° → {out}")
            messagebox.showinfo("Done", f"Rotated {count} page(s) successfully!")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))

    def _do_img2pdf(self) -> None:
        if not self.img_files:
            messagebox.showwarning("PDFKit Studio", "Add at least one image first.")
            return
        out = filedialog.asksaveasfilename(defaultextension=".pdf", filetypes=[("PDF", "*.pdf")])
        if not out:
            return
        try:
            count = images_to_pdf(self.img_files, Path(out))
            self.status_var.set(f"Converted {count} image(s) → {out}")
            messagebox.showinfo("Done", f"Created PDF from {count} image(s)!")
        except Exception as exc:
            messagebox.showerror("Error", str(exc))


def main() -> None:
    root = tk.Tk()
    PDFKitApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
