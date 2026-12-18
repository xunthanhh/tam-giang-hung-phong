"""Build a 12-second interactive opening demo (1280x720 @ 30fps, H.264 MP4) + two crisp UI mockups
showing the redesigned modern frosted-glass layout with a two-stage flow:
  Phase 1 (0.0s - 6.2s): Live Webcam Hand-Tracking Calibration & Gesture Tutorial (1/2/3 fingers)
  Phase 2 (6.2s - 12.0s): Transition into Modern Main Game Menu with live Webcam PiP monitor
Built directly over the AAA living poster animation (stationary camera, Tran Bach saber poise,
breathing, flowing cloth, volumetric god rays, horse, clouds, birds, water sparkles & 40 leaves).
"""

import math
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PROJ_ROOT = Path(r"C:\Users\Admin\.gemini\antigravity\scratch\vo-lam-truyen-ky")
ART_DIR = Path(r"C:\Users\Admin\.gemini\antigravity\brain\410e5dc6-c3a1-4db0-a46e-580d1e65a130")
SCRATCH = ART_DIR / "scratch"
SCRATCH.mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(PROJ_ROOT))
from perception.hand_tracker import HAND_CONN
from tools.build_living_poster_menu import (
    FPS,
    H,
    KEY_ART,
    W,
    apply_local_warp,
    composite_pivoted_part,
    create_cloud_layer,
    create_god_rays_layer,
    create_mist_layer,
    create_vignette_layer,
    draw_blade_glint,
    draw_flying_birds,
    draw_water_sparkles,
    extract_articulated_parts,
    grade_cinematic_wuxia,
    hero_choreography,
    load_font,
    make_bamboo_leaf_sprite,
    soft_region_mask,
)
from tools.trailer_audio import SR, _dan_tranh_note, _mix

DURATION = 12.0
TOTAL_FRAMES = int(FPS * DURATION)  # 360 frames


def _chime(freq=660.0, dur=0.55):
    t = np.arange(int(SR * dur), dtype=np.float32) / SR
    sig = (np.sin(2 * math.pi * freq * t) * 0.65 + np.sin(2 * math.pi * freq * 1.5 * t) * 0.25)
    env = np.exp(-t * 6.5) * np.minimum(1.0, t / 0.012)
    return sig * env


def _simulated_hand_landmarks(pose, cx, cy, scale=1.0, sway=0.0):
    """Return 21 realistic normalized 2D hand landmarks matching MediaPipe order for 1/2/3/open fingers."""
    pts = [
        (0.0, 0.42),                                                    # 0 wrist
        (-0.18, 0.30), (-0.30, 0.16), (-0.34, 0.03), (-0.28, -0.05),    # 1..4 thumb
        (-0.12, 0.06), (-0.13, -0.14), (-0.13, -0.29), (-0.13, -0.43),  # 5..8 index
        (0.01, 0.04), (0.02, -0.16), (0.02, -0.32), (0.02, -0.46),      # 9..12 middle
        (0.13, 0.07), (0.15, -0.11), (0.15, -0.26), (0.15, -0.40),      # 13..16 ring
        (0.24, 0.12), (0.26, -0.03), (0.26, -0.15), (0.26, -0.26),      # 17..20 pinky
    ]
    # Curl inactive fingers naturally onto palm
    curled = {
        "open": set(),
        "point": {9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20},
        "light": {13, 14, 15, 16, 17, 18, 19, 20},
        "heavy": {17, 18, 19, 20},
    }.get(pose, set())
    curl_y = {
        9: 0.04, 10: 0.16, 11: 0.24, 12: 0.20,
        13: 0.07, 14: 0.18, 15: 0.25, 16: 0.21,
        17: 0.12, 18: 0.20, 19: 0.26, 20: 0.22,
    }
    res = []
    for idx, (px, py) in enumerate(pts):
        if idx in curled:
            py = curl_y[idx]
            px *= 0.85
        res.append((cx + (px + sway * (0.2 if idx > 0 else 0.0)) * scale, cy + py * scale))
    return res


def draw_webcam_feed(canvas, rect, hand_x_norm, pose, tracking, phase, label_text):
    """Draw a sleek mirrored indoor webcam feed with center target brackets and MediaPipe 21-point skeleton."""
    x0, y0, x1, y1 = rect
    rw, rh = x1 - x0, y1 - y0
    feed = Image.new("RGBA", (rw, rh), (16, 22, 32, 255))
    fd = ImageDraw.Draw(feed, "RGBA")

    # Opaque rich studio/indoor camera backdrop gradient (zero transparent alpha holes!)
    for row in range(rh):
        t = row / max(1, rh - 1)
        r = int(20 + 14 * (1.0 - t))
        g = int(26 + 14 * (1.0 - t))
        b = int(38 + 14 * (1.0 - t))
        fd.line([(0, row), (rw, row)], fill=(r, g, b, 255))

    # Overlay soft warm room bokeh & center corridor via alpha_composite (never mutating feed alpha!)
    cam_fx = Image.new("RGBA", (rw, rh), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cam_fx, "RGBA")
    cd.ellipse((int(rw * 0.06), int(rh * 0.12), int(rw * 0.36), int(rh * 0.62)), fill=(68, 56, 42, 55))
    cd.ellipse((int(rw * 0.66), int(rh * 0.18), int(rw * 0.94), int(rh * 0.64)), fill=(48, 62, 82, 55))

    cx_l = int(round(rw * 0.36))
    cx_r = int(round(rw * 0.64))
    in_center = tracking and (0.36 <= hand_x_norm <= 0.64)
    zone_col = (118, 232, 178, 220) if in_center else (242, 208, 138, 165)
    cd.rectangle((cx_l, 8, cx_r, rh - 24), fill=(118, 232, 178, 28) if in_center else (242, 208, 138, 18))
    bk = 11
    for bx, sx in ((cx_l, 1), (cx_r, -1)):
        cd.line([(bx, 8), (bx + bk * sx, 8)], fill=zone_col, width=2)
        cd.line([(bx, 8), (bx, 8 + bk)], fill=zone_col, width=2)
        cd.line([(bx, rh - 24), (bx + bk * sx, rh - 24)], fill=zone_col, width=2)
        cd.line([(bx, rh - 24), (bx, rh - 24 - bk)], fill=zone_col, width=2)

    if tracking:
        hx = rw * hand_x_norm
        hy = rh * 0.52 + math.sin(phase * math.tau * 3.0) * 2.5
        sc = rh * 0.72
        sway = math.sin(phase * math.tau * 2.0) * 0.03
        lms = _simulated_hand_landmarks(pose, hx, hy, scale=sc, sway=sway)
        wrist = lms[0]
        cd.line([(wrist[0], rh + 6), (wrist[0], wrist[1])], fill=(176, 138, 112, 140), width=max(10, int(sc * 0.22)))
        palm_poly = [lms[0], lms[1], lms[5], lms[9], lms[13], lms[17]]
        cd.polygon(palm_poly, fill=(184, 145, 118, 155))
        for chain in ((1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)):
            c_pts = [lms[i] for i in chain]
            cd.line(c_pts, fill=(192, 154, 126, 165), width=max(4, int(sc * 0.08)), joint="curve")
        for a, b in HAND_CONN:
            cd.line([lms[a], lms[b]], fill=(120, 242, 186, 245), width=2)
        for idx, (lx, ly) in enumerate(lms):
            is_tip = idx in (4, 8, 12, 16, 20)
            col = (255, 224, 136, 255) if is_tip else (246, 250, 248, 245)
            r = 3 if is_tip else 2
            cd.ellipse((lx - r, ly - r, lx + r, ly + r), fill=col)

    feed.alpha_composite(cam_fx)

    # Bottom status bar inside webcam frame (opaque dark bar -> sharp text)
    fd = ImageDraw.Draw(feed, "RGBA")
    fd.rectangle((0, rh - 22, rw, rh), fill=(10, 14, 22, 255))
    f_cam = load_font(11, bold=True)
    dot_col = (118, 235, 174, 255) if in_center else (242, 204, 124, 255)
    fd.ellipse((8, rh - 14, 14, rh - 8), fill=dot_col)
    fd.text((20, rh - 11), label_text, fill=(242, 240, 234, 255), font=f_cam, anchor="lm")

    # Rounded mask & crisp border
    mask = Image.new("L", (rw, rh), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, rw - 1, rh - 1), radius=8, fill=255)
    canvas.paste(feed, (x0, y0), mask)
    ImageDraw.Draw(canvas, "RGBA").rounded_rectangle(
        (x0, y0, x1 - 1, y1 - 1), radius=8, outline=(120, 230, 176, 175) if in_center else (140, 154, 176, 120), width=1
    )


def draw_finger_icon(d, cx, cy, count, active=False):
    """Draw a crisp opaque vector 1/2/3 finger badge icon (no alpha punch-through!)."""
    border_col = (248, 220, 146, 255) if active else (156, 168, 188, 255)
    bg = (68, 56, 32, 255) if active else (32, 40, 54, 255)
    fg = (252, 230, 168, 255) if active else (228, 232, 238, 255)
    d.rounded_rectangle((cx - 12, cy - 12, cx + 12, cy + 12), radius=5, fill=bg, outline=border_col, width=1)
    d.rounded_rectangle((cx - 5, cy + 1, cx + 5, cy + 7), radius=2, fill=fg)
    xs = {1: (0,), 2: (-3, 3), 3: (-4, 0, 4)}.get(count, (0,))
    for ox in xs:
        d.line([(cx + ox, cy + 1), (cx + ox, cy - 7)], fill=fg, width=2)


def draw_modern_title_header(canvas):
    """Draw compact, crisp modern header tucked in top-right sky (x=878..1244, y=28..106)."""
    rx = 1242
    f_sub = load_font(11, bold=True)
    f_title = load_font(31, bold=True)
    f_seal = load_font(12, bold=True)

    # Soft dark backdrop pill only behind title letters for crystal readability
    pill = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    pd = ImageDraw.Draw(pill, "RGBA")
    pd.rounded_rectangle((872, 22, 1252, 108), radius=12, fill=(10, 14, 22, 148))
    pill = pill.filter(ImageFilter.GaussianBlur(radius=14))
    canvas.alpha_composite(pill)

    txt = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt, "RGBA")
    d.text((rx + 1, 43), "HUYẾT LỘ TAM GIANG  ·  AN NGHĨA ĐƯỜNG", fill=(10, 12, 16, 200), font=f_sub, anchor="rm")
    d.text((rx, 42), "HUYẾT LỘ TAM GIANG  ·  AN NGHĨA ĐƯỜNG", fill=(244, 218, 160, 255), font=f_sub, anchor="rm")
    for ox, oy in ((-1, 1), (1, 1), (0, 2)):
        d.text((rx - 28 + ox, 76 + oy), "TAM GIANG HÙNG PHONG", fill=(10, 12, 16, 220), font=f_title, anchor="rm")
    d.text((rx - 28, 76), "TAM GIANG HÙNG PHONG", fill=(252, 248, 240, 255), font=f_title, anchor="rm")
    sx, sy = rx - 21, 66
    d.rounded_rectangle((sx, sy, sx + 21, sy + 21), radius=3, fill=(184, 46, 36, 245), outline=(244, 214, 174, 210), width=1)
    d.text((sx + 10.5, sy + 10.5), "Ấn", fill=(252, 248, 240, 255), font=f_seal, anchor="mm")
    d.line([(882, 104), (rx, 104)], fill=(238, 208, 146, 185), width=1)
    canvas.alpha_composite(txt)


def render_step1_card(card_w, card_h, hand_x, pose, tracking, progress, phase):
    """Render Step 1 (Webcam + Gesture Calibration Tutorial) card surface."""
    card = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card, "RGBA")
    d.rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=12, fill=(13, 18, 27, 216), outline=(238, 208, 148, 105), width=1)

    f_hdr = load_font(12, bold=True)
    f_badge = load_font(11, bold=True)
    f_row_t = load_font(14, bold=True)
    f_row_s = load_font(12, bold=False)
    f_foot = load_font(13, bold=True)

    # Header bar
    d.text((18, 20), "BƯỚC 1  ·  THỬ WEBCAM & CỬ CHỈ", fill=(244, 218, 160, 255), font=f_hdr, anchor="lm")
    d.rounded_rectangle((card_w - 108, 10, card_w - 14, 30), radius=10, fill=(32, 86, 62, 200), outline=(114, 224, 168, 165), width=1)
    d.ellipse((card_w - 99, 17, card_w - 93, 23), fill=(124, 244, 180, 255))
    d.text((card_w - 88, 20), "Camera bật", fill=(232, 252, 240, 255), font=f_badge, anchor="lm")

    # Webcam live box
    status_txt = (
        "Nhận diện: 1 ngón · Nhất Dương Chỉ" if (tracking and pose == "point")
        else "Đưa tay vào vùng giữa khung" if tracking
        else "Đưa bàn tay vào trước webcam"
    )
    draw_webcam_feed(card, (16, 40, card_w - 16, 188), hand_x, pose, tracking, phase, status_txt)

    # 3 crisp gesture tutorial rows
    rows = [
        (1, "Nhất Dương Chỉ", "Xác nhận · Vào Menu", pose == "point" and tracking),
        (2, "Kiếm Quyết", "Chọn phụ · Chơi lại", pose == "light" and tracking),
        (3, "Tụ Khí", "Đổi độ khó (Dễ/Vừa/Khó)", pose == "heavy" and tracking),
    ]
    for i, (cnt, name, desc, active) in enumerate(rows):
        ry = 198 + i * 38
        fill = (42, 46, 56, 220) if active else (22, 28, 38, 190)
        outline = (242, 208, 138, 210) if active else (110, 124, 146, 70)
        d.rounded_rectangle((16, ry, card_w - 16, ry + 32), radius=7, fill=fill, outline=outline, width=1)
        draw_finger_icon(d, 36, ry + 16, cnt, active=active)
        d.text((58, ry + 16), name, fill=(248, 226, 168, 255) if active else (238, 236, 228, 245), font=f_row_t, anchor="lm")
        d.text((card_w - 26, ry + 16), desc, fill=(214, 212, 204, 225), font=f_row_s, anchor="rm")

    # Calibration hold bar at bottom
    d.text((18, 328), "Giữ 1 ngón giữa khung để vào Menu Chính", fill=(246, 226, 174, 250), font=f_foot, anchor="lm")
    d.text((card_w - 18, 328), f"{int(round(progress * 100))}%", fill=(124, 240, 182, 255) if progress > 0.05 else (180, 188, 200, 200), font=f_badge, anchor="rm")
    bx0, by0, bx1, by1 = 16, 344, card_w - 16, 354
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=5, fill=(32, 38, 50, 230))
    if progress > 0.01:
        fw = max(10, int(round((bx1 - bx0) * progress)))
        d.rounded_rectangle((bx0, by0, bx0 + fw, by1), radius=5, fill=(240, 202, 122, 255))

    return card


def render_step2_card(card_w, card_h, hand_x, pose, tracking, confirm_prog, phase):
    """Render Step 2 (Clean Modern Main Menu + Compact Live Webcam PiP Monitor) card surface."""
    card = Image.new("RGBA", (card_w, card_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card, "RGBA")
    d.rounded_rectangle((0, 0, card_w - 1, card_h - 1), radius=12, fill=(13, 18, 27, 216), outline=(238, 208, 148, 105), width=1)

    f_hdr = load_font(12, bold=True)
    f_badge = load_font(11, bold=True)
    f_main = load_font(18, bold=True)
    f_sub = load_font(12, bold=False)
    f_item = load_font(15, bold=True)
    f_pip_t = load_font(12, bold=True)

    d.text((18, 20), "MENU CHÍNH  ·  CHỌN HÀNH TRÌNH", fill=(244, 218, 160, 255), font=f_hdr, anchor="lm")
    d.rounded_rectangle((card_w - 102, 10, card_w - 14, 30), radius=10, fill=(32, 86, 62, 200), outline=(114, 224, 168, 165), width=1)
    d.text((card_w - 58, 20), "Đã sẵn sàng", fill=(232, 252, 240, 255), font=f_badge, anchor="mm")

    # Active primary card: Nhập môn
    d.rounded_rectangle((16, 40, card_w - 16, 94), radius=8, fill=(46, 44, 38, 228), outline=(242, 208, 138, 230), width=1)
    d.rounded_rectangle((16, 48, 20, 86), radius=2, fill=(248, 216, 140, 255))
    d.text((32, 57), "Nhập môn", fill=(252, 236, 188, 255), font=f_main, anchor="lm")
    d.text((32, 79), "Màn 1 · Võ đường An Nghĩa Đường", fill=(214, 208, 192, 225), font=f_sub, anchor="lm")
    draw_finger_icon(d, card_w - 36, 67, 1, active=True)

    # Secondary items (clean high-contrast rows)
    menu_rows = [
        ("Tiếp tục", "Đèn cuối canh ba · Cảnh 9", 0),
        ("Võ khố · Luyện công", "Thử binh khí & quyền cước", 0),
        ("Độ khó: Vừa", "3 ngón để chuyển", 3),
        ("Thoát", "", 0),
    ]
    y_cur = 102
    for title, sub, icon_n in menu_rows:
        rh = 40 if sub else 32
        d.rounded_rectangle((16, y_cur, card_w - 16, y_cur + rh), radius=7, fill=(22, 28, 38, 205), outline=(110, 124, 146, 75), width=1)
        if sub:
            d.text((28, y_cur + 13), title, fill=(240, 238, 230, 248), font=f_item, anchor="lm")
            d.text((28, y_cur + 30), sub, fill=(176, 186, 200, 220), font=f_sub, anchor="lm")
        else:
            d.text((28, y_cur + rh // 2), title, fill=(216, 220, 228, 235), font=f_item, anchor="lm")
        if icon_n:
            draw_finger_icon(d, card_w - 34, y_cur + rh // 2, icon_n, active=False)
        y_cur += rh + 6

    # Compact live Webcam PiP monitor strip at bottom of card (y=282..374)
    d.line([(16, 274), (card_w - 16, 274)], fill=(238, 208, 148, 65), width=1)
    draw_webcam_feed(card, (16, 282, 160, 366), hand_x, pose, tracking, phase, "1 ngón" if pose == "point" else "Webcam")
    d.text((172, 296), "Cử chỉ đang nhận", fill=(178, 188, 204, 225), font=f_sub, anchor="lm")
    d.text((172, 316), "1 ngón · Nhất Dương Chỉ" if pose == "point" else "Đang chờ tay…", fill=(248, 226, 168, 255), font=f_pip_t, anchor="lm")
    d.text((172, 336), "Giữ giữa khung để vào", fill=(214, 212, 204, 220), font=f_sub, anchor="lm")
    bx0, by0, bx1, by1 = 172, 352, card_w - 18, 362
    d.rounded_rectangle((bx0, by0, bx1, by1), radius=5, fill=(32, 38, 50, 235))
    if confirm_prog > 0.01:
        fw = max(8, int(round((bx1 - bx0) * confirm_prog)))
        d.rounded_rectangle((bx0, by0, bx0 + fw, by1), radius=5, fill=(118, 235, 174, 255) if confirm_prog > 0.96 else (240, 202, 122, 255))

    return card


def main():
    test_only = "--test-frame" in sys.argv
    base_pil = Image.open(KEY_ART).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
    base_rgb = np.array(base_pil)
    graded_base = grade_cinematic_wuxia(base_rgb)

    god_rays = create_god_rays_layer()
    vignette = create_vignette_layer()

    # Export BOTH modern layout PNG mockups right away (Step 1: Webcam Tutorial, Step 2: Main Menu)
    card_x, card_y, card_w, card_h = 876, 118, 368, 378
    static_bg = Image.fromarray(graded_base, "RGB").convert("RGBA")
    static_bg.alpha_composite(god_rays)
    static_bg.alpha_composite(vignette)
    draw_modern_title_header(static_bg)

    step1_preview = static_bg.copy()
    step1_preview.alpha_composite(render_step1_card(card_w, card_h, 0.50, "point", True, 0.72, 0.35), (card_x, card_y))
    p1_proj = PROJ_ROOT / "Poster_Tam_Giang_Hung_Phong_Buoc1_Webcam.png"
    step1_preview.convert("RGB").save(p1_proj, "PNG")
    step1_preview.convert("RGB").save(ART_DIR / "Poster_Tam_Giang_Hung_Phong_Buoc1_Webcam.png", "PNG")

    step2_preview = static_bg.copy()
    step2_preview.alpha_composite(render_step2_card(card_w, card_h, 0.50, "point", True, 0.65, 0.78), (card_x, card_y))
    p2_proj = PROJ_ROOT / "Poster_Tam_Giang_Hung_Phong_Buoc2_Menu.png"
    step2_preview.convert("RGB").save(p2_proj, "PNG")
    step2_preview.convert("RGB").save(ART_DIR / "Poster_Tam_Giang_Hung_Phong_Buoc2_Menu.png", "PNG")
    print(f"Saved UI mockups -> {p1_proj.name} & {p2_proj.name}")

    if test_only:
        return

    # Extract articulated hero/horse/background plate identically to AAA living poster
    clean_plate_rgb, (part_saber, off_saber), (part_hand, off_hand), (part_horse, off_horse) = extract_articulated_parts(base_rgb)
    PIVOT_SABER = (346.0, 308.0)
    PIVOT_HAND = (604.0, 286.0)
    PIVOT_HORSE = (222.0, 298.0)

    hw = (H, W)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    m_head_hat = soft_region_mask(hw, 495, 130, 120, 88, 1.7)
    m_hat_ribbons = soft_region_mask(hw, 418, 162, 44, 34, 1.5)
    m_torso = soft_region_mask(hw, 475, 285, 135, 145, 1.7)
    m_chest = soft_region_mask(hw, 470, 265, 95, 78, 1.8)
    chest_vec_x = m_chest * ((xx - 470.0) / 95.0)
    chest_vec_y = m_chest * ((yy - 265.0) / 78.0)
    m_cloak_hem = soft_region_mask(hw, 315, 495, 82, 100, 1.5)
    m_sash_tails = soft_region_mask(hw, 478, 455, 48, 78, 1.6)
    m_horse_body = soft_region_mask(hw, 185, 345, 88, 65, 1.7)
    m_horse_tail = soft_region_mask(hw, 94, 395, 38, 80, 1.5)
    m_bamboo_top = soft_region_mask(hw, 150, 110, 220, 140, 1.4)
    m_pagoda_trees = soft_region_mask(hw, 735, 360, 110, 80, 1.6)
    m_grass_bot = soft_region_mask(hw, 760, 665, 145, 75, 1.5)
    m_river = np.clip((yy - 460.0) / 55.0, 0.0, 1.0) * np.clip((xx - 640.0) / 90.0, 0.0, 1.0) * np.clip((680.0 - yy) / 40.0, 0.0, 1.0)
    m_boat = soft_region_mask(hw, 1055, 540, 120, 48, 1.6)
    m_boat_far = soft_region_mask(hw, 785, 505, 85, 35, 1.6)

    clouds = create_cloud_layer(seed=17)
    mist = create_mist_layer(seed=29)
    leaf_mid = make_bamboo_leaf_sprite(fg=False)
    leaf_fg = make_bamboo_leaf_sprite(fg=True)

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
            (rng.uniform(860, 1245), rng.uniform(508, 535)) if i % 2 == 0 else (rng.uniform(835, 995), rng.uniform(575, 625))
            for i in range(20)
        )
    ]

    # Ambient 12s audio + chime when transitioning from Step 1 (Webcam tutorial) -> Step 2 (Main Menu)
    wav_path = SCRATCH / "modern_ui_demo_audio.wav"
    n_samp = int(SR * DURATION)
    abuf = np.zeros(n_samp, dtype=np.float32)
    wind_n = np.random.default_rng(88).normal(0, 1, n_samp).astype(np.float32)
    wind_n = np.convolve(wind_n, np.ones(65, np.float32) / 65, mode="same")
    abuf += wind_n * (0.045 + 0.02 * np.sin(np.linspace(0, math.tau * 2, n_samp)))
    for t_note, freq, g in ((0.4, 293.66, 0.16), (2.2, 329.63, 0.14), (4.0, 440.0, 0.18), (6.0, 587.33, 0.16), (8.0, 440.0, 0.15), (10.2, 329.63, 0.15)):
        _mix(abuf, t_note, _dan_tranh_note(freq, 1.7), g)
    _mix(abuf, 5.9, _chime(660.0, 0.6), 0.24)
    _mix(abuf, 11.2, _chime(784.0, 0.6), 0.22)
    abuf[:int(SR * 0.35)] *= np.linspace(0, 1, int(SR * 0.35))
    abuf[-int(SR * 0.35):] *= np.linspace(1, 0, int(SR * 0.35))
    pcm = np.clip(abuf * 32767.0, -32767, 32767).astype(np.int16)
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(np.column_stack([pcm, pcm]).tobytes())

    raw_mp4 = SCRATCH / "modern_ui_demo_raw.mp4"
    final_mp4 = PROJ_ROOT / "Tam_Giang_Hung_Phong_Webcam_Menu_Demo_12s.mp4"
    cmd_vid = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-an", "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium",
        str(raw_mp4),
    ]
    proc = subprocess.Popen(cmd_vid, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    title_overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_modern_title_header(title_overlay)

    for f in range(TOTAL_FRAMES):
        t_sec = f / float(FPS)
        phase = f / float(TOTAL_FRAMES)  # periodic visual loop for sky/leaves/hero
        th = phase * math.tau

        breath_signed, sword_lift, swing_vel = hero_choreography(phase)
        breath_y = -breath_signed * 5.2
        chest_swell = max(0.0, breath_signed + 0.45) * 3.8
        stance_x = math.sin(th) * 4.5
        stance_dip = sword_lift * 9.0
        torso_dx = stance_x + sword_lift * 5.5
        torso_dy = breath_y + stance_dip
        wind_pulse = math.sin(th * 2.0) * 0.95 + math.sin(th * 3.0 + 0.8) * 0.6

        cloth_wave_x = -6.5 - np.sin(yy * 0.045 - th * 3.0 + xx * 0.015) * 8.2 - wind_pulse * 4.8
        cloth_wave_y = np.cos(yy * 0.040 - th * 3.0) * 3.0

        saber_angle = sword_lift * 30.0 - breath_signed * 2.6 - swing_vel * 1.4
        hand_angle = sword_lift * 15.5 - breath_signed * 3.2
        horse_angle = math.sin(th + 0.3) * 7.8 + math.sin(th * 2.0) * 1.8

        def mask_val(m, pt):
            return float(m[int(round(pt[1])), int(round(pt[0]))])

        dst_saber_piv = (PIVOT_SABER[0] + torso_dx * mask_val(m_torso, PIVOT_SABER), PIVOT_SABER[1] + torso_dy * mask_val(m_torso, PIVOT_SABER))
        dst_hand_piv = (PIVOT_HAND[0] + torso_dx * mask_val(m_torso, PIVOT_HAND), PIVOT_HAND[1] + torso_dy * mask_val(m_torso, PIVOT_HAND))
        dst_horse_piv = (PIVOT_HORSE[0], PIVOT_HORSE[1] + (math.sin(th * 2.0 + 0.4) * 3.0) * mask_val(m_horse_body, PIVOT_HORSE))

        tail_sway = math.sin(th * 2.0 + 1.2) * 6.8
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
        map_x = (xx - river_dx).astype(np.float32)
        map_y = (yy - river_dy).astype(np.float32)
        warped = cv2.remap(warped, map_x, map_y, interpolation=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT_101)

        frame = Image.fromarray(warped, "RGB").convert("RGBA")
        composite_pivoted_part(frame, part_horse, off_horse, PIVOT_HORSE, dst_horse_piv, horse_angle)
        composite_pivoted_part(frame, part_hand, off_hand, PIVOT_HAND, dst_hand_piv, hand_angle)
        composite_pivoted_part(frame, part_saber, off_saber, PIVOT_SABER, dst_saber_piv, saber_angle)

        cx_off = int(round(phase * W)) % W
        frame.alpha_composite(clouds, (-cx_off, 0))
        frame.alpha_composite(clouds, (W - cx_off, 0))
        mx_off = int(round((1.0 - phase) * W)) % W
        frame.alpha_composite(mist, (-mx_off, 385))
        frame.alpha_composite(mist, (W - mx_off, 385))

        ray_a = 0.78 + 0.22 * math.sin(th * 2.0)
        r_arr = np.array(god_rays)
        r_arr[:, :, 3] = (r_arr[:, :, 3].astype(np.float32) * ray_a).astype(np.uint8)
        frame.alpha_composite(Image.fromarray(r_arr, "RGBA"))

        fx_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw_flying_birds(fx_layer, phase)
        draw_water_sparkles(fx_layer, phase, sparkles)
        draw_blade_glint(fx_layer, phase, PIVOT_SABER, dst_saber_piv, saber_angle)

        mote_layer = Image.new("RGBA", (W, H), (255, 240, 192, 0))
        md = ImageDraw.Draw(mote_layer, "RGBA")
        for mx0, my0, ph0, rad in motes:
            mx = (mx0 + math.sin(th + ph0) * 24.0 + math.cos(th * 2.0 + ph0) * 8.0) % W
            my = (my0 + math.cos(th + ph0 * 1.3) * 16.0) % H
            if mx > 860 and my < 515:
                continue
            al = int(round(58 + 46 * math.sin(th * 2.0 + ph0)))
            md.ellipse((mx - rad, my - rad, mx + rad, my + rad), fill=(255, 240, 192, al))
        mote_layer = mote_layer.filter(ImageFilter.GaussianBlur(radius=1.8))
        fx_layer.alpha_composite(mote_layer)

        span_w, span_h = W + 60, H + 60
        for x0, y0, sx_mul, sy_mul, ph0, sc, is_fg in leaves:
            lx = int(round((x0 + phase * span_w * sx_mul * 0.5 + math.sin(th * 2.0 + ph0) * 26.0) % span_w - 30))
            ly = int(round((y0 + phase * span_h * sy_mul) % span_h - 30))
            if lx > 855 and ly < 515:
                continue
            ang_deg = math.degrees(ph0 + math.sin(th * 2.0 + ph0) * 0.95 + phase * math.tau * (1 if is_fg else -1))
            base_spr = leaf_fg if is_fg else leaf_mid
            rot = base_spr.resize((max(8, int(round(base_spr.width * sc))), max(4, int(round(base_spr.height * sc)))), Image.Resampling.BILINEAR).rotate(ang_deg, expand=True, resample=Image.Resampling.BICUBIC)
            px, py = lx - rot.width // 2, ly - rot.height // 2
            if -rot.width < px < W and -rot.height < py < H:
                fx_layer.alpha_composite(rot, (max(0, px), max(0, py)), (max(0, -px), max(0, -py)))

        frame.alpha_composite(fx_layer)
        frame.alpha_composite(vignette)
        frame.alpha_composite(title_overlay)

        # Simulated natural hand trajectory across Phase 1 (0..6.2s) -> Transition -> Phase 2 (6.2..12.0s)
        if t_sec < 1.2:
            # Hand enters from right into center target zone
            u = min(1.0, t_sec / 1.1)
            hand_x = 0.78 - 0.28 * (u * u * (3 - 2 * u))
            pose = "open"
            p1_prog = 0.0
        elif t_sec < 2.4:
            hand_x = 0.50
            pose = "light" if t_sec < 1.8 else "point"
            p1_prog = 0.0
        elif t_sec < 5.9:
            hand_x = 0.50 + math.sin((t_sec - 2.4) * 2.2) * 0.012
            pose = "point"
            p1_prog = min(1.0, (t_sec - 2.6) / 3.2)
        else:
            hand_x = 0.50 + math.sin((t_sec - 5.9) * 1.8) * 0.015
            pose = "point" if t_sec > 7.8 else "open"
            p1_prog = 1.0

        # Smooth cross-fade between Step 1 card & Step 2 Main Menu card around t=5.95s..6.45s
        if t_sec < 5.95:
            c1 = render_step1_card(card_w, card_h, hand_x, pose, True, p1_prog, phase)
            frame.alpha_composite(c1, (card_x, card_y))
        elif t_sec < 6.45:
            u = (t_sec - 5.95) / 0.50
            u_e = u * u * (3 - 2 * u)
            c1 = render_step1_card(card_w, card_h, hand_x, "point", True, 1.0, phase)
            c2 = render_step2_card(card_w, card_h, hand_x, "open", True, 0.0, phase)
            # Crossfade alpha
            a1 = np.array(c1)
            a1[:, :, 3] = (a1[:, :, 3].astype(np.float32) * (1.0 - u_e)).astype(np.uint8)
            a2 = np.array(c2)
            a2[:, :, 3] = (a2[:, :, 3].astype(np.float32) * u_e).astype(np.uint8)
            frame.alpha_composite(Image.fromarray(a1, "RGBA"), (card_x, int(round(card_y - u_e * 12))))
            frame.alpha_composite(Image.fromarray(a2, "RGBA"), (card_x, int(round(card_y + (1.0 - u_e) * 14))))
        else:
            menu_prog = min(1.0, max(0.0, (t_sec - 8.2) / 3.0)) if t_sec >= 8.2 else 0.0
            c2 = render_step2_card(card_w, card_h, hand_x, pose, True, menu_prog, phase)
            frame.alpha_composite(c2, (card_x, card_y))

        proc.stdin.write(frame.convert("RGB").tobytes())

    proc.stdin.close()
    proc.wait()

    cmd_mux = [
        "ffmpeg", "-y", "-i", str(raw_mp4), "-i", str(wav_path),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(final_mp4),
    ]
    subprocess.run(cmd_mux, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"EXPORTED WEBCAM+MENU DEMO MP4 -> {final_mp4} ({final_mp4.stat().st_size / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
