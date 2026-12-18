"""Build a 10-second seamless living-poster animated menu (1280x720 @ 30fps, H.264 MP4)
and modern compact UI preview PNG from the clean Tam Giang Hung Phong key art:
- Animated Tran Bach (heroic breathing, saber raise & steel glint test, wind-whipped coat/tassel/hat ribbons)
- Animated brown horse (breathing, gentle head nod & ear twitch, tail swish)
- Drifting clouds, flapping flying birds, shimmering river reflection, gliding sampan boat
- Swaying bamboo/banyan foliage, drifting bamboo leaves & morning sunlit motes
- Modern, compact, unobstructed menu UI tucked cleanly in the upper-right sky
"""

import math
import os
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROJ_ROOT = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\vo-lam-truyen-ky")
ART_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\brain\410e5dc6-c3a1-4db0-a46e-580d1e65a130")
KEY_ART = ART_DIR / "huyet_lo_tam_giang_key_art_v2_1797318541493.jpg"
CLEAN_PLATE_ART = ART_DIR / "huyet_lo_tam_giang_clean_plate_v1_1797322511203.jpg"
SCRATCH = ART_DIR / "scratch"
SCRATCH.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJ_ROOT))
from tools.trailer_audio import SR, _dan_tranh_note, _mix

W, H = 1280, 720
FPS = 30
DURATION = 10.0
TOTAL_FRAMES = int(FPS * DURATION)  # 300 frames seamless loop


def load_font(size, bold=True):
    paths = (
        [r"C:\Windows\Fonts\seguisb.ttf", r"C:\Windows\Fonts\arialbd.ttf"]
        if bold
        else [r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    )
    for p in paths:
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def build_modern_ui_layer():
    """Create a sleek, modern, compact menu UI tucked neatly in the upper-right sky
    leaving Tran Bach, the horse, Thien Mu Pagoda, and the river 100% unobstructed."""
    ui = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ui, "RGBA")

    # Subtle radial dark-ink vignette behind upper-right text ONLY (very light, keeps sky natural)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow, "RGBA")
    gd.ellipse((890, 20, 1290, 340), fill=(14, 18, 24, 92))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=34))
    ui.alpha_composite(glow)

    rx = 1228  # crisp right alignment
    f_tag = load_font(12, bold=True)
    f_title = load_font(34, bold=True)
    f_item = load_font(19, bold=True)
    f_item_sub = load_font(18, bold=False)
    f_hint = load_font(13, bold=False)
    f_seal = load_font(12, bold=True)

    # Small location tag
    d.text((rx + 1, 51), "CỐ ĐÔ HUẾ  ·  AN NGHĨA ĐƯỜNG", fill=(10, 12, 16, 195), font=f_tag, anchor="rm")
    d.text((rx, 50), "CỐ ĐÔ HUẾ  ·  AN NGHĨA ĐƯỜNG", fill=(238, 218, 174, 240), font=f_tag, anchor="rm")

    # Compact modern title + tiny vermilion seal
    title_str = "TAM GIANG HÙNG PHONG"
    for ox, oy in ((-1, 1), (1, 1), (0, 2)):
        d.text((rx - 28 + ox, 84 + oy), title_str, fill=(10, 12, 16, 225), font=f_title, anchor="rm")
    d.text((rx - 28, 84), title_str, fill=(252, 248, 238, 255), font=f_title, anchor="rm")

    # Vermilion seal square
    sx, sy = rx - 20, 73
    d.rounded_rectangle((sx, sy, sx + 20, sy + 20), radius=2, fill=(182, 46, 36, 235), outline=(242, 214, 178, 190), width=1)
    d.text((sx + 10, sy + 10), "Ấn", fill=(252, 246, 236, 255), font=f_seal, anchor="mm")

    # Clean hairline divider
    d.line([(968, 114), (rx, 114)], fill=(236, 210, 152, 175), width=1)

    # Ultra-clean borderless modern menu options
    items = [
        ("Nhập môn", True),
        ("Tiếp tục", False),
        ("Võ khố · Luyện công", False),
        ("Thoát", False),
    ]
    for i, (label, active) in enumerate(items):
        iy = 142 + i * 36
        if active:
            # Minimal modern glass highlight strip + vertical accent bar on right
            strip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd = ImageDraw.Draw(strip, "RGBA")
            sd.rounded_rectangle((1008, iy - 15, rx + 6, iy + 15), radius=4, fill=(18, 24, 30, 125))
            strip.putalpha(strip.getchannel("A"))
            ui.alpha_composite(strip)
            d = ImageDraw.Draw(ui, "RGBA")
            d.line([(rx + 4, iy - 10), (rx + 4, iy + 10)], fill=(242, 206, 134, 245), width=3)
            d.text((rx - 8, iy + 1), label, fill=(10, 12, 16, 210), font=f_item, anchor="rm")
            d.text((rx - 9, iy), label, fill=(248, 224, 164, 255), font=f_item, anchor="rm")
        else:
            d.text((rx - 8, iy + 1), label, fill=(10, 12, 16, 185), font=f_item_sub, anchor="rm")
            d.text((rx - 9, iy), label, fill=(238, 234, 222, 220), font=f_item_sub, anchor="rm")

    # Subtle gesture hint
    d.text((rx + 1, 293), "Giữ 1 ngón giữa khung", fill=(10, 12, 16, 195), font=f_hint, anchor="rm")
    d.text((rx, 292), "Giữ 1 ngón giữa khung", fill=(224, 212, 182, 215), font=f_hint, anchor="rm")
    return ui


def soft_region_mask(shape_hw, cx, cy, rx, ry, power=2.0):
    h, w = shape_hw
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dist = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    m = np.clip(1.0 - dist, 0.0, 1.0) ** power
    return m


def apply_local_warp(img_rgb, masks_and_vecs):
    """Apply smooth localized displacement fields (zero seams!) to animate cloth, saber arm, horse, foliage."""
    h, w, _ = img_rgb.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dx_total = np.zeros((h, w), dtype=np.float32)
    dy_total = np.zeros((h, w), dtype=np.float32)

    for mask, vx, vy in masks_and_vecs:
        dx_total += mask * vx
        dy_total += mask * vy

    map_x = xx - dx_total
    map_y = yy - dy_total
    return cv2.remap(img_rgb, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)


def _grabcut_polygon_part(base_rgb, poly_pts, joint_rect, tight_inpaint_poly=None, force_fg_mask=None, pad=22):
    """Extract an articulated RGBA sprite from base_rgb using tight polygon + GrabCut edge snapping,
    plus a clean inpaint mask covering the mobile distal region while keeping the joint cuff feathered."""
    pts = np.array(poly_pts, dtype=np.int32)
    x, y, w, h = cv2.boundingRect(pts)
    x0 = max(0, x - pad)
    y0 = max(0, y - pad)
    x1 = min(base_rgb.shape[1], x + w + pad)
    y1 = min(base_rgb.shape[0], y + h + pad)
    cw, ch = x1 - x0, y1 - y0

    roi = base_rgb[y0:y1, x0:x1]
    pts_loc = pts - np.array([x0, y0])

    poly_mask = np.zeros((ch, cw), dtype=np.uint8)
    cv2.fillPoly(poly_mask, [pts_loc], 255)

    gc_mask = np.full((ch, cw), cv2.GC_BGD, dtype=np.uint8)
    dil = cv2.dilate(poly_mask, np.ones((7, 7), np.uint8), iterations=1)
    ero = cv2.erode(poly_mask, np.ones((5, 5), np.uint8), iterations=1)
    gc_mask[dil > 0] = cv2.GC_PR_BGD
    gc_mask[poly_mask > 0] = cv2.GC_PR_FGD
    gc_mask[ero > 0] = cv2.GC_FGD

    if force_fg_mask is not None:
        f_sub = force_fg_mask[y0:y1, x0:x1]
        gc_mask[f_sub > 0] = cv2.GC_FGD

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    cv2.grabCut(roi, gc_mask, None, bgd_model, fgd_model, 6, cv2.GC_INIT_WITH_MASK)

    fg_bin = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    if force_fg_mask is not None:
        fg_bin = cv2.bitwise_or(fg_bin, force_fg_mask[y0:y1, x0:x1])
    fg_bin = cv2.bitwise_and(fg_bin, dil)

    alpha = cv2.GaussianBlur(fg_bin.astype(np.float32), (3, 3), 0.65)
    jx0, jy0, jx1, jy1 = joint_rect
    part_rgba = np.zeros((ch, cw, 4), dtype=np.uint8)
    part_rgba[:, :, :3] = roi
    part_rgba[:, :, 3] = np.clip(alpha, 0, 255).astype(np.uint8)

    full_mask = np.zeros((base_rgb.shape[0], base_rgb.shape[1]), dtype=np.uint8)
    if tight_inpaint_poly is not None:
        t_pts = np.array(tight_inpaint_poly, dtype=np.int32)
        cv2.fillPoly(full_mask, [t_pts], 255)
        full_mask = cv2.dilate(full_mask, np.ones((7, 7), np.uint8), iterations=1)
    else:
        full_mask[y0:y1, x0:x1] = cv2.dilate(fg_bin, np.ones((7, 7), np.uint8), iterations=1)
    full_mask[max(0, jy0):min(base_rgb.shape[0], jy1), max(0, jx0):min(base_rgb.shape[1], jx1)] = 0

    return Image.fromarray(part_rgba, "RGBA"), (x0, y0), full_mask


def extract_articulated_parts(base_rgb):
    """Build clean background plate (splicing reconstructed robes from CLEAN_PLATE_ART under sword +
    inpainting sky behind left hand/horse ears) + crisp articulated RGBA parts."""
    # Force-preserve crimson red saber tassel pixels + steel blade core so no tassel strand is lost
    tassel_force = np.zeros((base_rgb.shape[0], base_rgb.shape[1]), dtype=np.uint8)
    r_ch, g_ch, b_ch = base_rgb[:, :, 0].astype(int), base_rgb[:, :, 1].astype(int), base_rgb[:, :, 2].astype(int)
    red_px = (r_ch > g_ch + 22) & (r_ch > b_ch + 22) & (r_ch > 90)
    tassel_box = np.zeros_like(tassel_force)
    tassel_box[370:468, 266:336] = 255
    tassel_force[(red_px) & (tassel_box > 0)] = 255

    # 1. Right forearm + curved saber + red tassel (pivot around elbow ~(346, 308))
    saber_poly = [
        (326, 292), (368, 290), (374, 362), (382, 394), (388, 416),
        (444, 474), (502, 518), (562, 552), (512, 552), (452, 516),
        (392, 468), (354, 434), (336, 426), (324, 450), (294, 464),
        (268, 444), (278, 386), (294, 362), (324, 352),
    ]
    saber_inpaint = [
        (326, 358), (370, 358), (392, 412), (450, 468), (514, 518), (568, 556),
        (510, 554), (450, 518), (392, 468), (352, 434), (336, 426),
        (324, 452), (294, 464), (266, 446), (276, 388), (292, 362),
    ]
    part_saber, off_saber, mask_saber = _grabcut_polygon_part(
        base_rgb, saber_poly, (324, 286, 374, 340), tight_inpaint_poly=saber_inpaint, force_fg_mask=tassel_force
    )
    # Strip any stray dark/saturated indigo robe or brown stone pixels clinging to the blade area (x > 382)
    ps_arr = np.array(part_saber)
    ox_s, oy_s = off_saber
    yy_s, xx_s = np.mgrid[oy_s:oy_s + ps_arr.shape[0], ox_s:ox_s + ps_arr.shape[1]]
    blade_zone = (xx_s > 382) & (yy_s > 410)
    r_p, g_p, b_p = ps_arr[:, :, 0].astype(int), ps_arr[:, :, 1].astype(int), ps_arr[:, :, 2].astype(int)
    chroma_max = np.maximum(np.maximum(r_p, g_p), b_p)
    chroma_min = np.minimum(np.minimum(r_p, g_p), b_p)
    sat = chroma_max - chroma_min
    luma = (r_p + g_p + b_p) / 3.0
    # Neutral steel blade is silvery-grey (low saturation OR bright highlight); robe/pants have saturated blue or dark brown
    not_steel = ((b_p > r_p + 9) & (sat > 16)) | (luma < 65)
    ps_arr[blade_zone & not_steel, 3] = 0
    # Soften blade cutout edge 1px so there is zero jagged fringe
    ps_arr[:, :, 3] = cv2.GaussianBlur(ps_arr[:, :, 3], (3, 3), 0.5)
    part_saber = Image.fromarray(ps_arr, "RGBA")

    # 2. Left forearm + two-finger Kiem Quyet hand (pivot around elbow ~(604, 286))
    hand_poly = [
        (590, 272), (636, 236), (656, 194), (686, 176), (706, 196),
        (692, 246), (660, 280), (634, 306), (596, 304),
    ]
    part_hand, off_hand, mask_hand = _grabcut_polygon_part(base_rgb, hand_poly, (588, 265, 622, 308))

    # 3. Horse head & neck (pivot around chest/withers ~(222, 298))
    horse_poly = [
        (210, 260), (252, 180), (292, 182), (298, 242), (320, 298),
        (312, 336), (272, 364), (222, 328),
    ]
    part_horse, off_horse, mask_horse = _grabcut_polygon_part(base_rgb, horse_poly, (204, 258, 248, 338))

    # Splice hand-painted clean robe/pants/rock texture from CLEAN_PLATE_ART inside dilated saber mask
    clean_plate = base_rgb.copy()
    if CLEAN_PLATE_ART.exists():
        cp_rgb = np.array(Image.open(CLEAN_PLATE_ART).convert("RGB").resize((W, H), Image.Resampling.LANCZOS))
        splice_mask = cv2.dilate(mask_saber, np.ones((21, 21), np.uint8), iterations=1)
        splice_mask[:342, :] = 0  # preserve exact resting forearm cuff above y=342
        alpha_sp = (cv2.GaussianBlur(splice_mask.astype(np.float32), (25, 25), 7.0) / 255.0)[:, :, None]
        clean_plate = np.clip(cp_rgb * alpha_sp + base_rgb * (1.0 - alpha_sp), 0, 255).astype(np.uint8)
    else:
        clean_plate = cv2.inpaint(clean_plate, mask_saber, 5, cv2.INPAINT_NS)

    sky_mask = cv2.bitwise_or(mask_hand, mask_horse)
    clean_plate = cv2.inpaint(clean_plate, sky_mask, 7, cv2.INPAINT_TELEA)

    # Apply unified AAA filmic color grade & micro-contrast to background plate AND extracted limb sprites
    clean_plate = grade_cinematic_wuxia(clean_plate)

    def _grade_rgba(part):
        arr = np.array(part)
        arr[:, :, :3] = grade_cinematic_wuxia(arr[:, :, :3])
        return Image.fromarray(arr, "RGBA")

    return clean_plate, (_grade_rgba(part_saber), off_saber), (_grade_rgba(part_hand), off_hand), (_grade_rgba(part_horse), off_horse)


def composite_pivoted_part(canvas_rgba, part_rgba, orig_off, pivot_xy, dst_pivot_xy, angle_deg, scale=1.0):
    """Rotate an RGBA limb/head sprite cleanly around its anatomical pivot and paste onto canvas_rgba."""
    ox, oy = orig_off
    px, py = pivot_xy
    # Pivot relative to part image top-left
    rel_x = px - ox
    rel_y = py - oy
    pw, ph = part_rgba.size
    # Pad part inside a symmetric canvas centered on pivot so Pillow rotate(center=...) never clips!
    rad = int(math.ceil(max(rel_x, pw - rel_x, rel_y, ph - rel_y) * scale)) + 16
    box = Image.new("RGBA", (rad * 2, rad * 2), (0, 0, 0, 0))
    if abs(scale - 1.0) > 1e-3:
        sp = part_rgba.resize((int(round(pw * scale)), int(round(ph * scale))), Image.Resampling.BICUBIC)
        box.paste(sp, (rad - int(round(rel_x * scale)), rad - int(round(rel_y * scale))))
    else:
        box.paste(part_rgba, (rad - int(round(rel_x)), rad - int(round(rel_y))))
    rot = box.rotate(angle_deg, resample=Image.Resampling.BICUBIC, expand=False)
    dx = int(round(dst_pivot_xy[0] - rad))
    dy = int(round(dst_pivot_xy[1] - rad))
    sx0 = max(0, -dx)
    sy0 = max(0, -dy)
    tx0 = max(0, dx)
    ty0 = max(0, dy)
    if tx0 < canvas_rgba.width and ty0 < canvas_rgba.height and sx0 < rot.width and sy0 < rot.height:
        cw = min(rot.width - sx0, canvas_rgba.width - tx0)
        ch = min(rot.height - sy0, canvas_rgba.height - ty0)
        if cw > 0 and ch > 0:
            crop_rot = rot.crop((sx0, sy0, sx0 + cw, sy0 + ch))
            canvas_rgba.alpha_composite(crop_rot, (tx0, ty0))


def create_cloud_layer(seed=5):
    """Generate a seamless horizontal-looping soft cloud & sunbeam veil."""
    cw, ch = 1280, 310
    rng = np.random.default_rng(seed)
    c = np.zeros((ch, cw), dtype=np.float32)
    for _ in range(36):
        cx = rng.uniform(0, cw)
        cy = rng.uniform(20, ch - 40)
        rx = rng.uniform(90, 230)
        ry = rng.uniform(22, 54)
        amp = rng.uniform(12, 28)
        yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
        # Wrap horizontally for seamless loop!
        dx = np.minimum(np.abs(xx - cx), cw - np.abs(xx - cx))
        d2 = (dx / rx) ** 2 + ((yy - cy) / ry) ** 2
        c += amp * np.exp(-d2 * 1.8)
    # Fade vertically at bottom
    vy = np.clip((ch - np.arange(ch, dtype=np.float32)) / 90.0, 0.0, 1.0)[:, None]
    c *= vy
    rgba = np.zeros((ch, cw, 4), dtype=np.uint8)
    rgba[:, :, 0] = 252
    rgba[:, :, 1] = 242
    rgba[:, :, 2] = 220
    rgba[:, :, 3] = np.clip(c, 0, 58).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def create_mist_layer(seed=29):
    """Generate a seamless horizontal-looping river mist veil hovering gently above the water."""
    mw, mh = 1280, 190
    rng = np.random.default_rng(seed)
    c = np.zeros((mh, mw), dtype=np.float32)
    yy, xx = np.mgrid[0:mh, 0:mw].astype(np.float32)
    for _ in range(28):
        cx = rng.uniform(0, mw)
        cy = rng.uniform(35, mh - 35)
        rx = rng.uniform(110, 260)
        ry = rng.uniform(18, 42)
        amp = rng.uniform(10, 22)
        dx = np.minimum(np.abs(xx - cx), mw - np.abs(xx - cx))
        d2 = (dx / rx) ** 2 + ((yy - cy) / ry) ** 2
        c += amp * np.exp(-d2 * 1.9)
    vy = np.sin(np.linspace(0, math.pi, mh, dtype=np.float32))[:, None]
    c *= vy
    rgba = np.zeros((mh, mw, 4), dtype=np.uint8)
    rgba[:, :, 0] = 240
    rgba[:, :, 1] = 238
    rgba[:, :, 2] = 224
    rgba[:, :, 3] = np.clip(c, 0, 42).astype(np.uint8)
    return Image.fromarray(rgba, "RGBA")


def make_bamboo_leaf_sprite(fg=False):
    """Create a curved Vietnamese bamboo leaf RGBA sprite (soft edges, natural olive-bamboo green)."""
    lw, lh = (48, 18) if fg else (36, 14)
    spr = Image.new("RGBA", (lw, lh), (0, 0, 0, 0))
    d = ImageDraw.Draw(spr, "RGBA")
    if fg:
        pts = [(2, 9), (12, 3), (26, 2), (39, 5), (46, 9), (37, 14), (24, 15), (10, 13)]
        d.polygon(pts, fill=(58, 86, 40, 210))
        d.line([(5, 9), (42, 9)], fill=(96, 126, 68, 155), width=1)
        return spr.filter(ImageFilter.GaussianBlur(radius=1.15))
    pts = [
        (2, 7), (9, 3), (19, 2), (29, 4), (34, 7),
        (28, 10), (18, 11), (8, 10),
    ]
    d.polygon(pts, fill=(76, 106, 52, 228))
    d.line([(4, 7), (31, 7)], fill=(122, 150, 88, 185), width=1)
    return spr.filter(ImageFilter.GaussianBlur(radius=0.45))


def draw_flying_birds(canvas, phase, rng_seed=33):
    """Draw graceful flocks of distant swallows gliding across the misty valley without crossing the menu UI."""
    d = ImageDraw.Draw(canvas, "RGBA")
    birds = [
        # High distant flock over mountain & pagoda left sky
        (0.00, 175, 0.95, 1.0, 520.0, 885.0),
        (0.06, 190, 0.82, 1.3, 520.0, 885.0),
        (0.11, 162, 0.88, 0.9, 520.0, 885.0),
        (0.16, 200, 0.72, 1.5, 520.0, 885.0),
        # Lower pair skimming gently above the river mist below menu text
        (0.42, 338, 0.74, 1.4, 835.0, 1185.0),
        (0.49, 352, 0.65, 1.8, 835.0, 1185.0),
        # Far distant silhouette trio near mountain ridge
        (0.68, 222, 0.60, 1.2, 560.0, 860.0),
        (0.75, 210, 0.56, 1.6, 560.0, 860.0),
    ]
    for off, base_y, sc, flap_rate, x_start, x_end in birds:
        u = (phase + off) % 1.0
        bx = x_start + u * (x_end - x_start)
        by = base_y - math.sin(u * math.pi) * 20.0 + math.sin(u * math.tau * 2.0 + off * 9.0) * 3.5
        fade = math.sin(u * math.pi) ** 0.65
        alpha = int(round(175 * fade))
        if alpha < 8:
            continue
        flap = math.sin((u * 13.0 * flap_rate + off * 6.0) * math.tau)
        wing_span = 10.5 * sc
        wing_tip_y = by - flap * 4.8 * sc
        col = (44, 48, 52, alpha)
        pts = [
            (bx - wing_span, wing_tip_y),
            (bx - wing_span * 0.42, by - flap * 2.0 * sc - 1.1),
            (bx, by),
            (bx + wing_span * 0.42, by - flap * 2.0 * sc - 1.1),
            (bx + wing_span, wing_tip_y),
        ]
        d.line(pts, fill=col, width=max(1, int(round(1.9 * sc))), joint="curve")


def _rot_pt(px, py, pivot_xy, dst_pivot_xy, angle_deg):
    rad = math.radians(-angle_deg)  # Pillow rotate CCW == negative screen-y-down angle
    vx, vy = px - pivot_xy[0], py - pivot_xy[1]
    ca, sa = math.cos(rad), math.sin(rad)
    return dst_pivot_xy[0] + vx * ca - vy * sa, dst_pivot_xy[1] + vx * sa + vy * ca


def grade_cinematic_wuxia(img_rgb):
    """Apply AAA filmic contrast curve, cool-shadow / warm-highlight split tone, and crisp micro-sharpening."""
    f = img_rgb.astype(np.float32) / 255.0
    # Filmic S-curve contrast while preserving shadow detail and golden highlights
    luma = 0.299 * f[:, :, 0] + 0.587 * f[:, :, 1] + 0.114 * f[:, :, 2]
    # Soft S-curve around 0.48
    curved = np.clip(f + (f - 0.46) * (f * (1.0 - f)) * 0.48, 0.0, 1.0)
    # Split-tone: cool obsidian-slate in deep shadows, warm imperial sunset amber in sunlit highlights
    shadow_w = np.clip((0.36 - luma) / 0.36, 0.0, 1.0)[:, :, None] ** 1.4
    high_w = np.clip((luma - 0.52) / 0.48, 0.0, 1.0)[:, :, None] ** 1.2
    curved[:, :, 0] += high_w[:, :, 0] * 0.042 - shadow_w[:, :, 0] * 0.022
    curved[:, :, 1] += high_w[:, :, 0] * 0.018 - shadow_w[:, :, 0] * 0.004
    curved[:, :, 2] += -high_w[:, :, 0] * 0.032 + shadow_w[:, :, 0] * 0.032
    # Gentle saturation boost (+10%) so crimson tassel, teal robe & golden sunset pop naturally
    mean_c = curved.mean(axis=2, keepdims=True)
    graded = np.clip(mean_c + (curved - mean_c) * 1.12, 0.0, 1.0)
    out = (graded * 255.0).astype(np.uint8)
    # Crisp micro-contrast unsharp mask
    blur = cv2.GaussianBlur(out, (0, 0), 1.1)
    sharp = cv2.addWeighted(out, 1.26, blur, -0.26, 0)
    return sharp


def create_vignette_layer():
    """Create a subtle cinematic corner vignette (keeps top-right menu open & bright)."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W * 0.50) / (W * 0.56)
    ny = (yy - H * 0.47) / (H * 0.56)
    r2 = nx * nx + ny * ny
    alpha = np.clip((r2 - 0.48) * 115.0, 0.0, 108.0).astype(np.uint8)
    # Keep upper-right sky/menu text extra open
    ui_open = np.clip((xx - 860.0) / 220.0, 0.0, 1.0) * np.clip((350.0 - yy) / 150.0, 0.0, 1.0)
    alpha = (alpha * (1.0 - 0.55 * ui_open)).astype(np.uint8)
    rgba = np.zeros((H, W, 4), dtype=np.uint8)
    rgba[:, :, 0] = 8
    rgba[:, :, 1] = 11
    rgba[:, :, 2] = 16
    rgba[:, :, 3] = alpha
    return Image.fromarray(rgba, "RGBA")


def create_god_rays_layer():
    """Create diagonal volumetric sunrise light shafts sweeping softly from Tam Giang sunset."""
    ray = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ray, "RGBA")
    sx, sy = 1095, 185
    beams = [
        ([(sx - 20, sy), (sx + 30, sy + 20), (540, 720), (350, 720)], (255, 224, 156, 22)),
        ([(sx - 10, sy - 10), (sx + 25, sy + 15), (780, 720), (635, 720)], (255, 230, 168, 26)),
        ([(sx - 30, sy - 15), (sx + 5, sy + 10), (310, 620), (195, 540)], (255, 220, 148, 18)),
        ([(sx + 10, sy + 5), (sx + 45, sy + 25), (1020, 720), (885, 720)], (255, 226, 160, 20)),
    ]
    for poly, col in beams:
        d.polygon(poly, fill=col)
    return ray.filter(ImageFilter.GaussianBlur(radius=28))


def draw_water_sparkles(canvas, phase, sparkles):
    """Draw tiny golden sun sparkles twinkling gently on sunlit Pha Tam Giang ripples."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")
    th = phase * math.tau
    for sx, sy, ph0, rate in sparkles:
        v = math.sin(th * rate + ph0)
        if v <= 0.25:
            continue
        k = ((v - 0.25) / 0.75) ** 1.4
        al = int(round(195 * k))
        rad = 3.2 * k + 1.0
        d.line([(sx - rad, sy), (sx + rad, sy)], fill=(255, 244, 204, al), width=1)
        d.line([(sx, sy - rad * 0.7), (sx, sy + rad * 0.7)], fill=(255, 244, 204, al), width=1)
    canvas.alpha_composite(layer)


def _smoothstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3.0 - 2.0 * t)


def hero_choreography(phase):
    """Compute realistic asymmetric martial breathing + commanding 2-stage saber guard choreography."""
    # 1. Realistic 3-cycle martial breath (slow proud inhale 0->0.42, brief hold ->0.56, strong exhale ->1.0)
    bu = (phase * 3.0) % 1.0
    if bu < 0.42:
        breath_n = _smoothstep(bu / 0.42)
    elif bu < 0.56:
        breath_n = 1.0
    else:
        breath_n = 1.0 - _smoothstep((bu - 0.56) / 0.44)
    # Center around -0.5..+0.5
    breath_signed = breath_n - 0.45

    # 2. Saber guard showcase curve with moving hold (0.14..0.34 draw -> 0.34..0.66 hold -> 0.66..0.88 sheath/rest)
    if phase < 0.14:
        guard = 0.0
        swing_vel = 0.0
    elif phase < 0.34:
        u = (phase - 0.14) / 0.20
        guard = _smoothstep(u)
        swing_vel = math.sin(u * math.pi)
    elif phase < 0.66:
        guard = 1.0
        swing_vel = 0.0
    elif phase < 0.88:
        u = (phase - 0.66) / 0.22
        guard = 1.0 - _smoothstep(u)
        swing_vel = -math.sin(u * math.pi) * 0.85
    else:
        guard = 0.0
        swing_vel = 0.0

    return breath_signed, guard, swing_vel


def draw_blade_glint(canvas, phase, pivot_xy=(346, 308), dst_pivot_xy=(346, 308), angle_deg=0.0):
    """Draw dual sleek sunlit glints + subtle refined wuxia wind-qi trail along the raised steel blade."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer, "RGBA")

    # Subtle wind-qi mist curve trailing gracefully from blade tip during active lift & hold (0.20..0.72)
    if 0.20 <= phase <= 0.72:
        au = (phase - 0.20) / 0.52
        aura_i = math.sin(au * math.pi) ** 0.7
        for offset_y, width, al_mul in ((6.0, 6, 46), (14.0, 4, 28)):
            qi_pts = []
            for k in range(12):
                s = k / 11.0
                bx = 425.0 + (565.0 - 425.0) * s
                by = 468.0 + (544.0 - 468.0) * s + math.sin(s * math.pi) * 14.0 + offset_y + math.sin(s * 6.0 - phase * 18.0) * 3.0
                qi_pts.append(_rot_pt(bx, by, pivot_xy, dst_pivot_xy, angle_deg))
            d.line(qi_pts, fill=(255, 232, 178, int(round(al_mul * aura_i))), width=width, joint="curve")

    # Two crisp metallic specular sweeps during draw-hold (sweep 1: 0.26..0.46, sweep 2: 0.50..0.68)
    for t0, t1 in ((0.26, 0.46), (0.50, 0.68)):
        if not (t0 <= phase <= t1):
            continue
        u = (phase - t0) / (t1 - t0)
        intensity = math.sin(u * math.pi) ** 0.85
        pts = []
        for k in range(11):
            s = max(0.0, min(1.0, u - 0.14 + k * 0.028))
            bx = 376.0 + (554.0 - 376.0) * s
            by = 428.0 + (538.0 - 428.0) * s + math.sin(s * math.pi) * 14.0
            pts.append(_rot_pt(bx, by, pivot_xy, dst_pivot_xy, angle_deg))
        d.line(pts, fill=(255, 250, 230, int(round(215 * intensity))), width=4, joint="curve")
        bx_c = 376.0 + (554.0 - 376.0) * u
        by_c = 428.0 + (538.0 - 428.0) * u + math.sin(u * math.pi) * 14.0
        cx, cy = _rot_pt(bx_c, by_c, pivot_xy, dst_pivot_xy, angle_deg)
        r = 14.0 * intensity + 3.0
        d.line([(cx - r, cy), (cx + r, cy)], fill=(255, 252, 240, int(round(220 * intensity))), width=2)
        d.line([(cx, cy - r * 0.85), (cx, cy + r * 0.85)], fill=(255, 252, 240, int(round(205 * intensity))), width=2)

    layer = layer.filter(ImageFilter.GaussianBlur(radius=1.5))
    canvas.alpha_composite(layer)


def main():
    test_only = "--test-frame" in sys.argv
    bg_only = "--bg-only" in sys.argv
    base_pil = Image.open(KEY_ART).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    base_rgb = np.array(base_pil)
    ui_layer = build_modern_ui_layer()

    # Save static modern UI preview PNG with matching cinematic color grade + god rays + vignette
    graded_base = grade_cinematic_wuxia(base_rgb)
    god_rays = create_god_rays_layer()
    vignette = create_vignette_layer()

    if bg_only:
        menu_dir = PROJ_ROOT / "assets" / "menu"
        menu_dir.mkdir(parents=True, exist_ok=True)
        fb = Image.fromarray(graded_base, "RGB").convert("RGBA")
        fb.alpha_composite(god_rays)
        fb.alpha_composite(vignette)
        fb.convert("RGB").save(menu_dir / "tam_giang_bg_fallback.jpg", "JPEG", quality=92)
    else:
        preview_img = Image.fromarray(graded_base, "RGB").convert("RGBA")
        preview_img.alpha_composite(god_rays)
        preview_img.alpha_composite(vignette)
        preview_img.alpha_composite(ui_layer)
        static_out = PROJ_ROOT / "Poster_Tam_Giang_Hung_Phong_Modern_UI.png"
        preview_img.convert("RGB").save(static_out, "PNG")
        preview_img.convert("RGB").save(ART_DIR / "Poster_Tam_Giang_Hung_Phong_Modern_UI.png", "PNG")
        print(f"Saved modern compact UI preview -> {static_out}")

    # Extract clean articulated RGBA parts (GrabCut + inpaint background plate + unified cinematic grade)
    clean_plate_rgb, (part_saber, off_saber), (part_hand, off_hand), (part_horse, off_horse) = extract_articulated_parts(base_rgb)

    # Anatomical pivot coordinates measured directly on 1280x720 grid
    PIVOT_SABER = (346.0, 308.0)   # right elbow cuff
    PIVOT_HAND = (604.0, 286.0)    # left elbow cuff
    PIVOT_HORSE = (222.0, 298.0)   # horse withers / chest

    # Precompute smooth localized deformation masks using EXACT 1280x720 coordinates
    hw = (H, W)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    m_head_hat = soft_region_mask(hw, 495, 130, 120, 88, 1.7)       # head & non la
    m_hat_ribbons = soft_region_mask(hw, 418, 162, 44, 34, 1.5)     # fluttering hat ribbons
    m_torso = soft_region_mask(hw, 475, 285, 135, 145, 1.7)         # upper torso & shoulders (zero at boots y>590!)
    # Radial chest-expansion field so his ribcage & martial coat subtly expand/contract on deep martial breathing
    m_chest = soft_region_mask(hw, 470, 265, 95, 78, 1.8)
    chest_vec_x = m_chest * ((xx - 470.0) / 95.0)
    chest_vec_y = m_chest * ((yy - 265.0) / 78.0)

    m_cloak_hem = soft_region_mask(hw, 315, 495, 82, 100, 1.5)      # left flowing teal coat flap
    m_sash_tails = soft_region_mask(hw, 478, 455, 48, 78, 1.6)      # waist sash hanging tails

    # Brown Horse body & tail:
    m_horse_body = soft_region_mask(hw, 185, 345, 88, 65, 1.7)      # horse chest/barrel breathing
    m_horse_tail = soft_region_mask(hw, 94, 395, 38, 80, 1.5)       # horse tail swish

    # Foliage & Foreground bamboo:
    m_bamboo_top = soft_region_mask(hw, 150, 110, 220, 140, 1.4)    # upper-left bamboo & banyan leaves
    m_pagoda_trees = soft_region_mask(hw, 735, 360, 110, 80, 1.6)   # trees beside Thien Mu pagoda
    m_grass_bot = soft_region_mask(hw, 760, 665, 145, 75, 1.5)      # bottom bamboo grass

    # River & sampan boat region:
    m_river = np.clip((yy - 460.0) / 55.0, 0.0, 1.0) * np.clip((xx - 640.0) / 90.0, 0.0, 1.0) * np.clip((680.0 - yy) / 40.0, 0.0, 1.0)
    m_boat = soft_region_mask(hw, 1055, 540, 120, 48, 1.6)          # front sampan gentle bobbing
    m_boat_far = soft_region_mask(hw, 785, 505, 85, 35, 1.6)        # mid sampan gentle bobbing

    clouds = create_cloud_layer(seed=17)
    mist = create_mist_layer(seed=29)
    leaf_mid = make_bamboo_leaf_sprite(fg=False)
    leaf_fg = make_bamboo_leaf_sprite(fg=True)

    # Precompute drifting bamboo leaves, golden sunlit motes & river sun sparkles (100% seamless loop!)
    rng = np.random.default_rng(108)
    leaves = [
        (rng.uniform(-40, W * 0.92), rng.uniform(-40, H), int(rng.choice([1, 1, 2])), int(rng.choice([1, 2])), rng.uniform(0, math.tau), rng.uniform(0.55, 1.05), False)
        for _ in range(30)
    ] + [
        (rng.uniform(-60, W * 0.85), rng.uniform(-50, H), int(rng.choice([1, 2])), int(rng.choice([1, 2])), rng.uniform(0, math.tau), rng.uniform(0.95, 1.38), True)
        for _ in range(10)
    ]
    motes = [
        (rng.uniform(50, W - 120), rng.uniform(45, H - 55), rng.uniform(0, math.tau), rng.uniform(2.0, 4.2))
        for _ in range(28)
    ]
    sparkles = [
        (sx, sy, rng.uniform(0, math.tau), int(rng.choice([2, 3, 4])))
        for sx, sy in (
            (rng.uniform(860, 1245), rng.uniform(465, 515)) if i % 2 == 0 else (rng.uniform(835, 1020), rng.uniform(575, 625))
            for i in range(22)
        )
    ]

    # Build calm ambient audio (gentle pentatonic dan tranh + dawn wind loop)
    wav_path = SCRATCH / "living_poster_audio.wav"
    n_samp = int(SR * DURATION)
    abuf = np.zeros(n_samp, dtype=np.float32)
    # Soft filtered morning breeze
    wind_n = np.random.default_rng(88).normal(0, 1, n_samp).astype(np.float32)
    wind_n = np.convolve(wind_n, np.ones(65, np.float32) / 65, mode="same")
    abuf += wind_n * (0.045 + 0.02 * np.sin(np.linspace(0, math.tau * 2, n_samp)))
    # Gentle Vietnamese pentatonic notes
    for t_note, freq, g in ((0.4, 293.66, 0.16), (1.8, 329.63, 0.14), (3.1, 440.0, 0.18), (5.0, 392.0, 0.15), (6.8, 329.63, 0.14), (8.2, 293.66, 0.16)):
        _mix(abuf, t_note, _dan_tranh_note(freq, 1.6), g)
    # Seamless fade in/out
    abuf[:int(SR * 0.4)] *= np.linspace(0, 1, int(SR * 0.4))
    abuf[-int(SR * 0.4):] *= np.linspace(1, 0, int(SR * 0.4))
    pcm = np.clip(abuf * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.column_stack([pcm, pcm]).tobytes())

    raw_mp4 = (PROJ_ROOT / "assets" / "menu" / "tam_giang_living_bg.mp4") if bg_only else (SCRATCH / "living_poster_raw.mp4")
    final_mp4 = PROJ_ROOT / "Tam_Giang_Hung_Phong_Living_Menu_10s.mp4"
    cmd_vid = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-an", "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium",
        str(raw_mp4),
    ]
    if not test_only:
        proc = subprocess.Popen(cmd_vid, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
    else:
        proc = None

    frame_indices = [int(TOTAL_FRAMES * 0.45)] if test_only else range(TOTAL_FRAMES)

    for f in frame_indices:
        phase = f / float(TOTAL_FRAMES)  # 0.0 .. <1.0 (periodic!)
        th = phase * math.tau

        # Martial breathing (3 cycles/10s) + decisive saber guard showcase with moving hold
        breath_signed, sword_lift, swing_vel = hero_choreography(phase)
        breath_y = -breath_signed * 5.2          # inhale lifts chest up (-), exhale settles (+)
        chest_swell = max(0.0, breath_signed + 0.45) * 3.8  # visible ribcage expansion on inhale!
        stance_x = math.sin(th) * 4.5
        stance_dip = sword_lift * 9.0            # sinks firmly into lower martial horse stance on saber raise
        torso_dx = stance_x + sword_lift * 5.5
        torso_dy = breath_y + stance_dip
        wind_pulse = math.sin(th * 2.0) * 0.95 + math.sin(th * 3.0 + 0.8) * 0.6

        # Traveling cloth-flutter wave along vertical fabric folds
        cloth_wave_x = -6.5 - np.sin(yy * 0.045 - th * 3.0 + xx * 0.015) * 8.2 - wind_pulse * 4.8
        cloth_wave_y = np.cos(yy * 0.040 - th * 3.0) * 3.0

        # Limb pivot angles with natural breathing micro-follow & tassel inertia lag
        saber_angle = sword_lift * 30.0 - breath_signed * 2.6 - swing_vel * 1.4
        hand_angle = sword_lift * 15.5 - breath_signed * 3.2
        horse_angle = math.sin(th + 0.3) * 7.8 + math.sin(th * 2.0) * 1.8

        # Track anatomical pivot offsets so elbows & horse neck stay locked cleanly to body warp!
        def mask_val(m, pt):
            return float(m[int(round(pt[1])), int(round(pt[0]))])

        dx_saber_piv = torso_dx * mask_val(m_torso, PIVOT_SABER)
        dy_saber_piv = torso_dy * mask_val(m_torso, PIVOT_SABER)
        dx_hand_piv = torso_dx * mask_val(m_torso, PIVOT_HAND)
        dy_hand_piv = torso_dy * mask_val(m_torso, PIVOT_HAND)
        dx_horse_piv = 0.0
        dy_horse_piv = (math.sin(th * 2.0 + 0.4) * 3.0) * mask_val(m_horse_body, PIVOT_HORSE)

        dst_saber_piv = (PIVOT_SABER[0] + dx_saber_piv, PIVOT_SABER[1] + dy_saber_piv)
        dst_hand_piv = (PIVOT_HAND[0] + dx_hand_piv, PIVOT_HAND[1] + dy_hand_piv)
        dst_horse_piv = (PIVOT_HORSE[0] + dx_horse_piv, PIVOT_HORSE[1] + dy_horse_piv)

        # Horse calm breathing & tail swish
        tail_sway = math.sin(th * 2.0 + 1.2) * 6.8

        # Smooth multi-harmonic river shimmer ripple
        river_dx = (np.sin(yy * 0.12 + th * 3.0) * 2.3 + np.sin(yy * 0.06 - th * 2.0 + xx * 0.02) * 1.1) * m_river
        river_dy = np.cos(xx * 0.07 + th * 2.0) * 0.9 * m_river

        warped = apply_local_warp(
            clean_plate_rgb,
            [
                (m_torso, torso_dx, torso_dy),
                (chest_vec_x, chest_swell, 0.0),
                (chest_vec_y, 0.0, chest_swell * 0.65),
                (m_head_hat, torso_dx * 0.8 + math.sin(th) * 4.2, torso_dy * 0.82 - sword_lift * 2.5 - breath_signed * 1.4),
                (m_hat_ribbons, torso_dx + cloth_wave_x * 1.0, torso_dy + cloth_wave_y * 0.95),
                (m_cloak_hem, cloth_wave_x * 1.1, cloth_wave_y),
                (m_sash_tails, torso_dx * 0.6 + cloth_wave_x * 0.8, torso_dy * 0.5 + cloth_wave_y * 0.85),
                (m_horse_body, 0.0, math.sin(th * 2.0 + 0.4) * 3.0),
                (m_horse_tail, -tail_sway, abs(tail_sway) * 0.35),
                (m_bamboo_top, wind_pulse * 5.0 + np.sin(yy * 0.03 - th * 2.0) * 2.0, wind_pulse * 1.6),
                (m_pagoda_trees, wind_pulse * 2.4, wind_pulse * 0.8),
                (m_grass_bot, wind_pulse * 5.4, 0.0),
                (m_boat, math.sin(th) * 4.5, math.sin(th * 2.0) * 2.2),
                (m_boat_far, math.sin(th + 1.1) * 2.8, math.sin(th * 2.0 + 0.7) * 1.3),
            ],
        )

        # Apply river ripple displacement
        map_x = (xx - river_dx).astype(np.float32)
        map_y = (yy - river_dy).astype(np.float32)
        warped = cv2.remap(warped, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

        frame = Image.fromarray(warped, "RGB").convert("RGBA")

        # Composite articulated limbs & horse head cleanly on top of the inpainted warped background
        composite_pivoted_part(frame, part_horse, off_horse, PIVOT_HORSE, dst_horse_piv, horse_angle)
        composite_pivoted_part(frame, part_hand, off_hand, PIVOT_HAND, dst_hand_piv, hand_angle)
        composite_pivoted_part(frame, part_saber, off_saber, PIVOT_SABER, dst_saber_piv, saber_angle)

        # Drifting clouds & rolling river mist wrapping seamlessly across the locked frame
        cx_off = int(round(phase * W)) % W
        frame.alpha_composite(clouds, (-cx_off, 0))
        frame.alpha_composite(clouds, (W - cx_off, 0))

        mx_off = int(round((1.0 - phase) * W)) % W
        frame.alpha_composite(mist, (-mx_off, 385))
        frame.alpha_composite(mist, (W - mx_off, 385))

        # Soft breathing volumetric sunrise god-rays
        ray_a = 0.78 + 0.22 * math.sin(th * 2.0)
        ray_layer = god_rays.copy()
        r_arr = np.array(ray_layer)
        r_arr[:, :, 3] = (r_arr[:, :, 3].astype(np.float32) * ray_a).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(r_arr, "RGBA"))

        # Birds + sunlit water sparkles + sword qi/glint + golden motes + multi-depth bamboo leaves
        fx_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw_flying_birds(fx_layer, phase)
        draw_water_sparkles(fx_layer, phase, sparkles)
        draw_blade_glint(fx_layer, phase, PIVOT_SABER, dst_saber_piv, saber_angle)

        mote_layer = Image.new("RGBA", (W, H), (255, 240, 192, 0))
        md = ImageDraw.Draw(mote_layer, "RGBA")
        for mx0, my0, ph0, rad in motes:
            mx = (mx0 + math.sin(th + ph0) * 24.0 + math.cos(th * 2.0 + ph0) * 8.0) % W
            my = (my0 + math.cos(th + ph0 * 1.3) * 16.0) % H
            if mx > 930 and my < 320:
                continue
            al = int(round(58 + 46 * math.sin(th * 2.0 + ph0)))
            md.ellipse((mx - rad, my - rad, mx + rad, my + rad), fill=(255, 240, 192, al))
        mote_layer = mote_layer.filter(ImageFilter.GaussianBlur(radius=1.8))
        fx_layer.alpha_composite(mote_layer)

        span_w = W + 60
        span_h = H + 60
        for x0, y0, sx_mul, sy_mul, ph0, sc, is_fg in leaves:
            lx = int(round((x0 + phase * span_w * sx_mul * 0.5 + math.sin(th * 2.0 + ph0) * 26.0) % span_w - 30))
            ly = int(round((y0 + phase * span_h * sy_mul) % span_h - 30))
            if lx > 915 and ly < 320:
                continue
            ang_deg = math.degrees(ph0 + math.sin(th * 2.0 + ph0) * 0.95 + phase * math.tau * (1 if is_fg else -1))
            base_spr = leaf_fg if is_fg else leaf_mid
            lw = max(8, int(round(base_spr.width * sc)))
            lh = max(4, int(round(base_spr.height * sc)))
            rot = base_spr.resize((lw, lh), Image.Resampling.BILINEAR).rotate(ang_deg, expand=True, resample=Image.Resampling.BICUBIC)
            px, py = lx - rot.width // 2, ly - rot.height // 2
            if -rot.width < px < W and -rot.height < py < H:
                fx_layer.alpha_composite(rot, (max(0, px), max(0, py)), (max(0, -px), max(0, -py)))

        frame.alpha_composite(fx_layer)

        # Tasteful cinematic edge vignette (keeps center sunset & top-right UI luminous)
        frame.alpha_composite(vignette)

        if not bg_only:
            # Composite crisp modern compact menu UI on top + subtle breathing hover glow on "Nhập môn"
            frame.alpha_composite(ui_layer)
            pulse = 0.5 + 0.5 * math.sin(th * 3.0)
            glow_ui = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            gd = ImageDraw.Draw(glow_ui, "RGBA")
            gd.rectangle((1230, 131, 1235, 153), fill=(255, 224, 152, int(round(75 + 120 * pulse))))
            glow_ui = glow_ui.filter(ImageFilter.GaussianBlur(radius=2.0))
            frame.alpha_composite(glow_ui)

        if test_only:
            Image.fromarray(clean_plate_rgb, "RGB").save(SCRATCH / "rig_clean_plate.png", "PNG")
            frame.convert("RGB").save(SCRATCH / "rig_peak_check.png", "PNG")
            print("Saved rig QA check images -> scratch/rig_clean_plate.png & scratch/rig_peak_check.png")
            return

        proc.stdin.write(frame.convert("RGB").tobytes())

    proc.stdin.close()
    proc.wait()

    if bg_only:
        print(f"EXPORTED CLEAN GAME BG LOOP -> {raw_mp4} ({raw_mp4.stat().st_size / 1024 / 1024:.2f} MB)")
        return

    cmd_mux = [
        "ffmpeg", "-y", "-i", str(raw_mp4), "-i", str(wav_path),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(final_mp4),
    ]
    subprocess.run(cmd_mux, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"EXPORTED LIVING POSTER MP4 -> {final_mp4} ({final_mp4.stat().st_size / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
