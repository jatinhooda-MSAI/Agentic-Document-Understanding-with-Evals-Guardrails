"""PDF pages -> PNG images sized for the vision model, plus crop-and-zoom."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pymupdf

from ..config import MAX_IMAGE_EDGE_PX, ZOOM_MAX_DPI


@dataclass
class PageImage:
    page: int  # 1-based
    png: bytes
    width_px: int
    height_px: int
    dpi: float
    width_pt: float
    height_pt: float


def _dpi_for(rect: pymupdf.Rect, max_edge: int = MAX_IMAGE_EDGE_PX) -> int:
    return int(max_edge / (max(rect.width, rect.height) / 72.0))  # floor keeps the long edge <= max_edge


@lru_cache(maxsize=64)
def page_images(pdf_path: str | Path) -> tuple[PageImage, ...]:
    doc = pymupdf.open(str(pdf_path))
    out = []
    for i, page in enumerate(doc):
        dpi = _dpi_for(page.rect)
        pix = page.get_pixmap(dpi=dpi)
        out.append(PageImage(i + 1, pix.tobytes("png"), pix.width, pix.height, dpi, page.rect.width,
                             page.rect.height))
    doc.close()
    return tuple(out)


def zoom(pdf_path: str | Path, page: int, x0: float, y0: float, x1: float, y1: float) -> tuple[bytes, dict]:
    """Crop a region given in *page-image pixel* coordinates and re-render it at high resolution.

    Vector pages re-render crisply; scanned pages are limited by the scan resolution,
    exactly like a real scanned drawing.
    """
    imgs = page_images(str(pdf_path))
    if not 1 <= page <= len(imgs):
        raise ValueError(f"page {page} out of range 1..{len(imgs)}")
    im = imgs[page - 1]
    x0, x1 = sorted((max(0.0, x0), min(float(im.width_px), x1)))
    y0, y1 = sorted((max(0.0, y0), min(float(im.height_px), y1)))
    if x1 - x0 < 8 or y1 - y0 < 8:
        raise ValueError("zoom region too small (need at least 8x8 px)")
    scale = 72.0 / im.dpi
    clip = pymupdf.Rect(x0 * scale, y0 * scale, x1 * scale, y1 * scale)
    dpi = int(min(ZOOM_MAX_DPI, _dpi_for(clip)))
    doc = pymupdf.open(str(pdf_path))
    pix = doc[page - 1].get_pixmap(dpi=dpi, clip=clip)
    png = pix.tobytes("png")
    doc.close()
    return png, {"page": page, "region_px": [round(x0), round(y0), round(x1), round(y1)],
                 "zoom_factor": round(dpi / im.dpi, 2), "out_px": [pix.width, pix.height]}
