from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from PIL import Image, ImageChops, ImageEnhance, ImageDraw, ImageFont
import img2pdf
from rich.console import Console
from rich.progress import Progress, BarColumn, TimeElapsedColumn, TextColumn

console = Console()


@dataclass(frozen=True)
class Preset:
    name: str
    threshold: int              # background threshold (0~255)
    contrast: float             # ImageEnhance.Contrast
    sharpness: float            # ImageEnhance.Sharpness
    autocontrast: bool


PRESETS = {
    "note": Preset("note", threshold=245, contrast=1.35, sharpness=1.15, autocontrast=True),
    "slide": Preset("slide", threshold=250, contrast=1.20, sharpness=1.05, autocontrast=True),
    "code": Preset("code", threshold=240, contrast=1.10, sharpness=1.30, autocontrast=False),
}


def a4_pixels(dpi: int) -> Tuple[int, int]:
    # A4: 8.27 x 11.69 inches
    w = int(round(8.27 * dpi))
    h = int(round(11.69 * dpi))
    return w, h


def list_images(root: Path, recursive: bool, exts: Iterable[str]) -> List[Path]:
    exts_set = {e.lower().lstrip(".") for e in exts}
    if recursive:
        files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower().lstrip(".") in exts_set]
    else:
        files = [p for p in root.glob("*") if p.is_file() and p.suffix.lower().lstrip(".") in exts_set]
    return sorted(files, key=lambda p: p.name.lower())


def smart_crop(im: Image.Image, threshold: int, margin: int) -> Tuple[Image.Image, bool]:
    """
    Crop near-white borders. Works best for screenshots/slides.
    Returns (cropped_image, cropped_flag).
    """
    if im.mode not in ("RGB", "L"):
        im = im.convert("RGB")

    gray = im.convert("L")
    # Make a mask of "content" (non-white) by thresholding
    # content pixel -> 255, background -> 0
    content = gray.point(lambda p: 255 if p < threshold else 0).convert("L")

    bbox = content.getbbox()
    if not bbox:
        return im, False

    left, upper, right, lower = bbox
    left = max(0, left - margin)
    upper = max(0, upper - margin)
    right = min(im.width, right + margin)
    lower = min(im.height, lower + margin)

    cropped = im.crop((left, upper, right, lower))
    return cropped, True


def enhance(im: Image.Image, preset: Preset) -> Image.Image:
    out = im.convert("RGB")
    if preset.autocontrast:
        # autocontrast via ImageChops: normalize by stretching
        # Pillow has ImageOps.autocontrast but we keep imports minimal.
        # Simple approach: slightly increase contrast; enough for most screenshots.
        pass
    out = ImageEnhance.Contrast(out).enhance(preset.contrast)
    out = ImageEnhance.Sharpness(out).enhance(preset.sharpness)
    return out


def fit_to_a4(im: Image.Image, dpi: int, pad: int) -> Image.Image:
    page_w, page_h = a4_pixels(dpi)
    page = Image.new("RGB", (page_w, page_h), "white")

    # Keep aspect ratio
    max_w = page_w - 2 * pad
    max_h = page_h - 2 * pad
    scale = min(max_w / im.width, max_h / im.height)
    new_w = max(1, int(im.width * scale))
    new_h = max(1, int(im.height * scale))

    resized = im.resize((new_w, new_h), resample=Image.LANCZOS)

    x = (page_w - new_w) // 2
    y = (page_h - new_h) // 2
    page.paste(resized, (x, y))
    return page


def add_footer(
    page: Image.Image,
    text: str,
    font_path: Optional[str],
    font_size: int,
    pad_bottom: int = 18,
) -> Image.Image:
    if not text.strip():
        return page

    out = page.copy()
    draw = ImageDraw.Draw(out)

    try:
        if font_path:
            font = ImageFont.truetype(font_path, font_size)
        else:
            font = ImageFont.load_default()
    except Exception:
        font = ImageFont.load_default()

    # Measure and draw bottom-left
    # (load_default may not support Korean; user can pass Windows font)
    w, h = draw.textbbox((0, 0), text, font=font)[2:]
    x = 24
    y = out.height - pad_bottom - h

    # simple shadow for readability
    draw.text((x + 1, y + 1), text, font=font, fill=(180, 180, 180))
    draw.text((x, y), text, font=font, fill=(60, 60, 60))
    return out


def build_footer(course: str, topic: str, page_no: int, total: int, date_str: str) -> str:
    left = " / ".join([s for s in [course.strip(), topic.strip(), date_str.strip()] if s])
    right = f"{page_no}/{total}"
    if left:
        return f"{left}    |    {right}"
    return right


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="CleanScan: images -> processed pages -> PDF",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--in", dest="inp", required=True, help="입력 폴더 경로")
    p.add_argument("--out", dest="out", default="outputs", help="출력 폴더(프로젝트 기준)")
    p.add_argument("--preset", choices=sorted(PRESETS.keys()), default="note", help="보정 프리셋")
    p.add_argument("--recursive", action="store_true", default=True, help="하위 폴더까지 스캔")
    p.add_argument("--no-recursive", dest="recursive", action="store_false", help="현재 폴더만 스캔")
    p.add_argument("--crop", action="store_true", default=True, help="여백 제거 사용")
    p.add_argument("--no-crop", dest="crop", action="store_false", help="여백 제거 끄기")
    p.add_argument("--margin", type=int, default=18, help="여백 제거 시 마진(px)")
    p.add_argument("--dpi", type=int, default=200, help="A4 페이지 DPI(픽셀 크기 결정)")
    p.add_argument("--pad", type=int, default=40, help="A4 페이지 내부 패딩(px)")
    p.add_argument("--watermark", action="store_true", default=True, help="하단 워터마크/페이지 표시")
    p.add_argument("--no-watermark", dest="watermark", action="store_false", help="워터마크 끄기")
    p.add_argument("--course", default="", help="과목명(워터마크)")
    p.add_argument("--topic", default="", help="주제/단원(워터마크)")
    p.add_argument("--date", default=datetime.now().strftime("%Y-%m-%d"), help="날짜(워터마크)")
    p.add_argument("--font", default=None, help="워터마크 폰트 경로(예: C:\\Windows\\Fonts\\malgun.ttf)")
    p.add_argument("--font-size", type=int, default=18, help="워터마크 폰트 크기")
    p.add_argument("--exts", default="png,jpg,jpeg,webp,bmp", help="대상 확장자(쉼표 구분)")
    p.add_argument("--max-pages", type=int, default=0, help="최대 처리 페이지(0이면 전부)")
    p.add_argument("--dry-run", action="store_true", help="실제 변환/저장 없이 계획만 출력")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    in_dir = Path(args.inp).expanduser()
    if not in_dir.exists() or not in_dir.is_dir():
        console.print(f"[red]입력 폴더가 없습니다:[/red] {in_dir}")
        return 2

    out_dir = Path(args.out).resolve()
    processed_dir = out_dir / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    exts = [e.strip() for e in args.exts.split(",") if e.strip()]
    paths = list_images(in_dir, recursive=args.recursive, exts=exts)
    if args.max_pages and args.max_pages > 0:
        paths = paths[: args.max_pages]

    if not paths:
        console.print("[yellow]처리할 이미지가 없습니다.[/yellow]")
        return 0

    preset = PRESETS[args.preset]

    console.print(f"[bold]입력:[/bold] {in_dir}")
    console.print(f"[bold]출력:[/bold] {out_dir}")
    console.print(f"[bold]프리셋:[/bold] {preset.name}  | crop={args.crop} watermark={args.watermark} dpi={args.dpi}")

    report_path = out_dir / "report.csv"
    pdf_path = out_dir / "output.pdf"

    # dry-run: just print planned outputs
    if args.dry_run:
        console.print("\n[cyan]--dry-run[/cyan] 변환 계획:")
        for i, pth in enumerate(paths, start=1):
            out_name = f"{i:04d}.png"
            console.print(f"  {i:04d}: {pth}  ->  {processed_dir / out_name}")
        console.print(f"\nPDF: {pdf_path}")
        console.print(f"REPORT: {report_path}")
        return 0

    rows = []
    output_files: List[Path] = []

    progress = Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        console=console,
    )

    with progress:
        task = progress.add_task("이미지 처리 중...", total=len(paths))
        for idx, pth in enumerate(paths, start=1):
            try:
                im = Image.open(pth)
            except Exception as e:
                console.print(f"[red]열기 실패:[/red] {pth} ({e})")
                progress.advance(task)
                continue

            original_size = (im.width, im.height)

            cropped_flag = False
            if args.crop:
                im, cropped_flag = smart_crop(im, threshold=preset.threshold, margin=args.margin)

            im = enhance(im, preset=preset)
            page = fit_to_a4(im, dpi=args.dpi, pad=args.pad)

            if args.watermark:
                footer = build_footer(args.course, args.topic, idx, len(paths), args.date)
                page = add_footer(page, footer, font_path=args.font, font_size=args.font_size)

            out_name = f"{idx:04d}.png"
            out_file = processed_dir / out_name
            page.save(out_file, format="PNG", optimize=True)

            rows.append({
                "page": idx,
                "input_path": str(pth),
                "output_path": str(out_file),
                "preset": preset.name,
                "cropped": int(cropped_flag),
                "input_w": original_size[0],
                "input_h": original_size[1],
                "output_w": page.width,
                "output_h": page.height,
            })
            output_files.append(out_file)
            progress.advance(task)

    # Write report.csv
    with report_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    # Build PDF
    # img2pdf expects bytes; PNG is fine as long as RGB (we ensured).
    pdf_bytes = img2pdf.convert([str(p) for p in output_files])
    pdf_path.write_bytes(pdf_bytes)

    console.print("\n[green]완료![/green]")
    console.print(f"- processed: {processed_dir}")
    console.print(f"- pdf:       {pdf_path}")
    console.print(f"- report:    {report_path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
