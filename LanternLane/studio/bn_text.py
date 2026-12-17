"""Native macOS CoreText Bengali/UTF-8 text rendering helper for Lantern Lane.

Guarantees proper Bangla conjuncts (যুক্তাক্ষর) and vowel signs (কার/ফলা) via CoreText,
outputting transparent RGBA PNGs or compositing onto PIL Images without broken glyphs.
"""
from __future__ import annotations

import math
from pathlib import Path
from typing import Optional, Sequence, Tuple

from PIL import Image

import CoreText
import Quartz
from Foundation import NSAttributedString, NSMutableParagraphStyle


DEFAULT_BN_FONT = "KohinoorBangla-Bold"
FALLBACK_BN_FONT = "KohinoorBangla-Semibold"


def _make_cg_color(rgba: Tuple[float, float, float, float]):
    cs = Quartz.CGColorSpaceCreateDeviceRGB()
    return Quartz.CGColorCreate(cs, rgba)


def _load_font(font_name: str, size: float):
    font = CoreText.CTFontCreateWithName(font_name, float(size), None)
    if font is None:
        font = CoreText.CTFontCreateWithName(FALLBACK_BN_FONT, float(size), None)
    return font


def _attr_string(
    text: str,
    font_name: str,
    font_size: float,
    fill_rgba: Tuple[float, float, float, float],
    stroke_rgba: Optional[Tuple[float, float, float, float]] = None,
    stroke_width: float = 0.0,
    align: str = "center",
    line_spacing: float = 6.0,
):
    font = _load_font(font_name, font_size)
    para = NSMutableParagraphStyle.alloc().init()
    align_map = {"left": 0, "center": 1, "right": 2}
    para.setAlignment_(align_map.get(align, 1))
    para.setLineSpacing_(float(line_spacing))

    attrs = {
        CoreText.kCTFontAttributeName: font,
        CoreText.kCTForegroundColorAttributeName: _make_cg_color(fill_rgba),
        "NSParagraphStyle": para,
    }
    if stroke_rgba is not None and stroke_width != 0.0:
        # Negative stroke width draws both stroke and fill in CoreText, or positive draws stroke only.
        attrs[CoreText.kCTStrokeColorAttributeName] = _make_cg_color(stroke_rgba)
        attrs[CoreText.kCTStrokeWidthAttributeName] = float(stroke_width)

    return NSAttributedString.alloc().initWithString_attributes_(text, attrs)


def render_text_layer(
    text: str,
    width: int,
    height: int,
    box: Tuple[int, int, int, int],
    font_name: str = DEFAULT_BN_FONT,
    font_size: float = 44.0,
    fill_rgba: Tuple[float, float, float, float] = (1.0, 0.98, 0.92, 1.0),
    outline_rgba: Optional[Tuple[float, float, float, float]] = (0.08, 0.06, 0.09, 0.95),
    outline_px: float = 5.0,
    shadow_rgba: Optional[Tuple[float, float, float, float]] = (0.0, 0.0, 0.0, 0.65),
    shadow_offset: Tuple[float, float] = (0.0, -3.0),
    shadow_blur: float = 8.0,
    pill_rgba: Optional[Tuple[float, float, float, float]] = None,
    pill_pad: Tuple[int, int] = (28, 14),
    pill_radius: float = 18.0,
    align: str = "center",
    line_spacing: float = 8.0,
    valign: str = "center",
) -> Image.Image:
    """Render shaped UTF-8 / Bangla text onto a transparent RGBA PIL Image.

    box = (x, y_from_top, w, h) in pixel coordinates.
    """
    cs = Quartz.CGColorSpaceCreateDeviceRGB()
    ctx = Quartz.CGBitmapContextCreate(
        None,
        width,
        height,
        8,
        width * 4,
        cs,
        Quartz.kCGImageAlphaPremultipliedLast,
    )
    Quartz.CGContextSetAllowsAntialiasing(ctx, True)
    Quartz.CGContextSetShouldAntialias(ctx, True)
    Quartz.CGContextSetAllowsFontSmoothing(ctx, True)
    Quartz.CGContextSetShouldSmoothFonts(ctx, True)

    bx, by_top, bw, bh = box
    # Measure exact text size using CTFramesetter
    base_attr = _attr_string(text, font_name, font_size, fill_rgba, align=align, line_spacing=line_spacing)
    fs = CoreText.CTFramesetterCreateWithAttributedString(base_attr)
    fit_size, _ = CoreText.CTFramesetterSuggestFrameSizeWithConstraints(
        fs, (0, len(text)), None, (float(bw), float(bh)), None
    )
    tw = math.ceil(fit_size.width)
    th = math.ceil(fit_size.height)

    # CoreGraphics origin is bottom-left
    by_bottom = height - (by_top + bh)
    if valign == "bottom":
        ty_bottom = by_bottom
    elif valign == "top":
        ty_bottom = by_bottom + max(0, bh - th)
    else:
        ty_bottom = by_bottom + max(0, (bh - th) / 2.0)

    if pill_rgba is not None:
        px_pad, py_pad = pill_pad
        if align == "center":
            rx = bx + (bw - tw) / 2.0 - px_pad
        elif align == "right":
            rx = bx + bw - tw - px_pad
        else:
            rx = bx - px_pad
        ry = ty_bottom - py_pad
        rw = tw + 2 * px_pad
        rh = th + 2 * py_pad
        path = Quartz.CGPathCreateWithRoundedRect(
            Quartz.CGRectMake(rx, ry, rw, rh), pill_radius, pill_radius, None
        )
        Quartz.CGContextSaveGState(ctx)
        Quartz.CGContextSetRGBFillColor(ctx, *pill_rgba)
        Quartz.CGContextAddPath(ctx, path)
        Quartz.CGContextFillPath(ctx)
        Quartz.CGContextRestoreGState(ctx)

    rect = Quartz.CGRectMake(float(bx), float(ty_bottom - 4.0), float(bw), float(th + 12.0))
    frame_path = Quartz.CGPathCreateWithRect(rect, None)

    # 1. Optional drop shadow + thick outer stroke pass (drawn behind fill so inner counters stay crisp)
    if outline_rgba is not None and outline_px > 0:
        Quartz.CGContextSaveGState(ctx)
        if shadow_rgba is not None:
            Quartz.CGContextSetShadowWithColor(
                ctx, shadow_offset, float(shadow_blur), _make_cg_color(shadow_rgba)
            )
        # Positive stroke width = stroke only; scale as percentage of font size for CoreText
        pct = max(2.0, (outline_px / max(10.0, font_size)) * 100.0 * 2.0)
        stroke_attr = _attr_string(
            text,
            font_name,
            font_size,
            fill_rgba=outline_rgba,
            stroke_rgba=outline_rgba,
            stroke_width=pct,
            align=align,
            line_spacing=line_spacing,
        )
        sfs = CoreText.CTFramesetterCreateWithAttributedString(stroke_attr)
        sframe = CoreText.CTFramesetterCreateFrame(sfs, (0, 0), frame_path, None)
        Quartz.CGContextSetLineJoin(ctx, Quartz.kCGLineJoinRound)
        Quartz.CGContextSetLineCap(ctx, Quartz.kCGLineCapRound)
        CoreText.CTFrameDraw(sframe, ctx)
        Quartz.CGContextRestoreGState(ctx)

    # 2. Clean foreground fill pass on top
    Quartz.CGContextSaveGState(ctx)
    if outline_rgba is None and shadow_rgba is not None:
        Quartz.CGContextSetShadowWithColor(
            ctx, shadow_offset, float(shadow_blur), _make_cg_color(shadow_rgba)
        )
    fframe = CoreText.CTFramesetterCreateFrame(fs, (0, 0), frame_path, None)
    CoreText.CTFrameDraw(fframe, ctx)
    Quartz.CGContextRestoreGState(ctx)

    cg_img = Quartz.CGBitmapContextCreateImage(ctx)
    data_provider = Quartz.CGImageGetDataProvider(cg_img)
    raw = Quartz.CGDataProviderCopyData(data_provider)
    import numpy as np
    arr = np.frombuffer(bytes(raw), dtype=np.uint8).reshape((height, width, 4)).copy()
    alpha = arr[..., 3:4].astype(np.float32) / 255.0
    nz = alpha > 1e-4
    rgb = arr[..., :3].astype(np.float32)
    rgb = np.where(nz, np.clip(rgb / np.maximum(alpha, 1e-4), 0, 255), 0)
    arr[..., :3] = rgb.astype(np.uint8)
    return Image.fromarray(arr, mode="RGBA")


def wrap_bangla_two_lines(text: str, max_chars_per_line: int = 38) -> str:
    """Wrap Bangla subtitle cleanly onto at most two balanced lines."""
    text = " ".join(text.strip().split())
    if len(text) <= max_chars_per_line:
        return text
    words = text.split(" ")
    if len(words) < 2:
        return text
    best_split = len(words) // 2
    best_diff = 10**9
    for idx in range(1, len(words)):
        l1 = " ".join(words[:idx])
        l2 = " ".join(words[idx:])
        diff = abs(len(l1) - len(l2))
        if diff < best_diff:
            best_diff = diff
            best_split = idx
    return " ".join(words[:best_split]) + "\n" + " ".join(words[best_split:])


def render_subtitle_overlay(
    text: str,
    width: int = 1920,
    height: int = 1080,
    font_size: Optional[float] = None,
) -> Image.Image:
    """Render a clean, phone-readable, 2-line Bangla subtitle overlay in the lower safe margin."""
    wrapped = wrap_bangla_two_lines(text, max_chars_per_line=40)
    if font_size is None:
        font_size = round(height * 0.044)  # ~48px at 1080p, ~24px at 540p
    margin_x = int(width * 0.08)
    box_h = int(height * 0.20)
    margin_bottom = int(height * 0.045)
    box_y = height - box_h - margin_bottom
    return render_text_layer(
        wrapped,
        width=width,
        height=height,
        box=(margin_x, box_y, width - 2 * margin_x, box_h),
        font_name=DEFAULT_BN_FONT,
        font_size=font_size,
        fill_rgba=(1.0, 0.99, 0.94, 1.0),
        outline_rgba=(0.07, 0.05, 0.09, 0.95),
        outline_px=max(2.5, font_size * 0.11),
        shadow_rgba=(0.0, 0.0, 0.0, 0.55),
        shadow_offset=(0.0, -2.0),
        shadow_blur=6.0,
        pill_rgba=(0.07, 0.12, 0.14, 0.72),
        pill_pad=(int(font_size * 0.65), int(font_size * 0.28)),
        pill_radius=int(font_size * 0.36),
        align="center",
        valign="bottom",
    )


def render_card_image(
    main_text: str,
    sub_text: Optional[str] = None,
    width: int = 1920,
    height: int = 1080,
    bg_rgb: Tuple[int, int, int] = (20, 42, 54),
) -> Image.Image:
    """Render a warm twilight Ramadan-lantern title/intertitle/end card."""
    import numpy as np

    # Warm radial gradient backdrop matching Lantern Lane twilight palette
    yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
    nx = (xx / width - 0.5) * 2.0
    ny = (yy / height - 0.48) * 2.0
    rad2 = np.clip(nx * nx * 0.85 + ny * ny * 1.15, 0.0, 2.5)
    glow = np.exp(-rad2 * 1.35)

    r = np.clip(bg_rgb[0] + glow * 62.0, 0, 255).astype(np.uint8)
    g = np.clip(bg_rgb[1] + glow * 48.0, 0, 255).astype(np.uint8)
    b = np.clip(bg_rgb[2] + glow * 20.0, 0, 255).astype(np.uint8)
    a = np.full((height, width), 255, dtype=np.uint8)
    base = Image.fromarray(np.stack([r, g, b, a], axis=-1), mode="RGBA")

    ref_dim = min(width, height)
    main_size = round(ref_dim * 0.088)
    main_y = int(height * (0.37 if sub_text else 0.42))
    main_layer = render_text_layer(
        main_text,
        width=width,
        height=height,
        box=(int(width * 0.08), main_y, int(width * 0.84), int(height * 0.24)),
        font_name=DEFAULT_BN_FONT,
        font_size=main_size,
        fill_rgba=(1.0, 0.88, 0.52, 1.0),
        outline_rgba=(0.14, 0.08, 0.05, 0.92),
        outline_px=max(3.5, main_size * 0.08),
        shadow_rgba=(0.0, 0.0, 0.0, 0.65),
        shadow_offset=(0.0, -4.0),
        shadow_blur=14.0,
        align="center",
        valign="center",
    )
    base = Image.alpha_composite(base, main_layer)

    if sub_text:
        sub_size = round(ref_dim * 0.052)
        sub_layer = render_text_layer(
            sub_text,
            width=width,
            height=height,
            box=(int(width * 0.08), int(height * 0.56), int(width * 0.84), int(height * 0.16)),
            font_name=FALLBACK_BN_FONT,
            font_size=sub_size,
            fill_rgba=(0.98, 0.95, 0.88, 1.0),
            outline_rgba=(0.08, 0.06, 0.10, 0.85),
            outline_px=max(2.0, sub_size * 0.07),
            shadow_rgba=(0.0, 0.0, 0.0, 0.50),
            shadow_offset=(0.0, -2.0),
            shadow_blur=8.0,
            align="center",
            valign="center",
        )
        base = Image.alpha_composite(base, sub_layer)

    return base.convert("RGB")


if __name__ == "__main__":
    # Quick visual self-test
    out = Path("/tmp/bn_text_test.png")
    img = render_card_image("লণ্ঠন গলি", "ইফতারের বাক্সটা হাঁটছে কেন?", width=1280, height=720)
    sub = render_subtitle_overlay("রায়ান… তুই বাক্সটাকে হাঁটতে শিখিয়েছিস?", width=1280, height=720)
    combined = Image.alpha_composite(img.convert("RGBA"), sub).convert("RGB")
    combined.save(out)
    print("Saved test image:", out)
