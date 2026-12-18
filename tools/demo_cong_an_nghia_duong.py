"""Standalone 24-second demo generator for the new opening screen: "Cổng An Nghĩa Đường".
Does NOT alter main game startup or overwrite save/den_cuoi_canh_ba.json.

Produces:
- Cong_An_Nghia_Duong_Demo_720p.mp4 (1280x720, 30 fps, H.264 + AAC audio)
- Cong_An_Nghia_Duong_Menu_Nhap_Mon.png (Menu screenshot during gesture hold)
- Cong_An_Nghia_Duong_Menu_Tiep_Tuc.png (Saved-game "Tiếp tục" menu screenshot)

Run with project venv:
    "C:\\Users\\Admin\\.gemini\\antigravity\\scratch\\mediapipe-hand\\.venv\\Scripts\\python.exe" tools/demo_cong_an_nghia_duong.py
"""

import json
import math
import os
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np
import pygame

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from game.campaign import Campaign, Input, PRACTICE_LINE, PRACTICE_POST
from game.campaign_data import SCENES
from game.campaign_save import load_checkpoint
from game.campaign_view import CampaignView, SIZE, GOLD, IVORY, MUTED
from game.sound_fx import SoundFX
from game.wardrobe import dye
from tools.demo_campaign import demo_music
from tools.trailer_audio import SR, _dan_tranh_note, _drum, _mix, _slash

GATE_ASSETS = Path(r"C:\Users\Admin\.gemini\antigravity\brain\410e5dc6-c3a1-4db0-a46e-580d1e65a130\scratch\gate_assets")
SCRATCH_OUT = Path(r"C:\Users\Admin\.gemini\antigravity\brain\410e5dc6-c3a1-4db0-a46e-580d1e65a130\scratch")

FPS = 30
DURATION = 24.0
TOTAL_FRAMES = int(DURATION * FPS)  # 720 frames

# Palette for "Cổng An Nghĩa Đường" menu:
# Trắng ngà, xanh mực, gỗ sẫm, dấu son nhỏ
C_IVORY = (249, 243, 229)
C_INK_BLUE = (21, 37, 48)
C_DARK_WOOD = (42, 28, 19)
C_WOOD_BORDER = (118, 92, 62)
C_VERMILION = (178, 52, 38)
C_LIGHT_STROKE = (242, 214, 152)

# Doorway inner pixel polygon (from gate_foreground.png 1280x720)
DOOR_TL = (772, 314)
DOOR_BL = (775, 554)
DOOR_TR = (940, 306)
DOOR_BR = (940, 562)


def smoothstep(t):
    u = max(0.0, min(1.0, t))
    return u * u * (3.0 - 2.0 * u)


def warp_door_leaf_rgba(door_arr, hinge_side, open_angle_deg):
    """Project a vertical wooden door leaf rotating in 3D perspective around its hinge."""
    dh, dw, _ = door_arr.shape
    rad = math.radians(open_angle_deg)
    if hinge_side == "left":
        hx_t, hy_t = float(DOOR_TL[0]), float(DOOR_TL[1])
        hx_b, hy_b = float(DOOR_BL[0]), float(DOOR_BL[1])
        full_w = float(DOOR_TR[0] - DOOR_TL[0]) * 0.56  # single or double panel width
        # Swings inward (+z into courtyard) around left hinge: x shrinks by cos(rad), foreshortens slightly
        fx = hx_t + full_w * math.cos(rad)
        bx = hx_b + full_w * math.cos(rad)
        depth_shift = math.sin(rad) * 26.0
        ty = hy_t + depth_shift * 0.52
        by = hy_b - depth_shift * 0.42
        dst = np.array([[hx_t, hy_t], [fx, ty], [bx, by], [hx_b, hy_b]], dtype=np.float32)
    else:
        # Right hinge door leaf
        hx_t, hy_t = float(DOOR_TR[0]), float(DOOR_TR[1])
        hx_b, hy_b = float(DOOR_BR[0]), float(DOOR_BR[1])
        full_w = float(DOOR_TR[0] - DOOR_TL[0]) * 0.56
        fx = hx_t - full_w * math.cos(rad)
        bx = hx_b - full_w * math.cos(rad)
        depth_shift = math.sin(rad) * 26.0
        ty = hy_t + depth_shift * 0.52
        by = hy_b - depth_shift * 0.42
        dst = np.array([[fx, ty], [hx_t, hy_t], [hx_b, hy_b], [bx, by]], dtype=np.float32)

    src = np.array([[0, 0], [dw - 1, 0], [dw - 1, dh - 1], [0, dh - 1]], dtype=np.float32)
    mat = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(
        door_arr, mat, SIZE, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0)
    )
    # Darken slightly as door turns away from sky light
    shade = 0.72 + 0.28 * max(0.0, math.cos(rad * 0.75))
    warped = warped.copy()
    warped[:, :, :3] = np.clip(warped[:, :, :3].astype(np.float32) * shade, 0, 255).astype(np.uint8)
    return pygame.image.frombuffer(warped.tobytes(), SIZE, "RGBA").copy(), dst


def draw_simulated_hand_cam(finger_count=1, lane_x=0.50, t=0.0):
    """Draw a clean 200x112 simulated webcam hand landmark frame (no real webcam needed)."""
    surf = pygame.Surface((200, 112))
    surf.fill((28, 34, 38))
    # Subtle warm desk/room gradient
    pygame.draw.rect(surf, (36, 44, 48), (0, 56, 200, 56))
    cx = int(round(lane_x * 200)) + int(round(math.sin(t * 2.2) * 1.5))
    cy = 72 + int(round(math.cos(t * 1.9) * 1.2))

    # Wrist & palm 21-landmark style clean skeleton
    wrist = (cx, cy + 20)
    palm_c = (cx, cy)
    knuckles = [(cx - 14, cy - 6), (cx - 7, cy - 12), (cx, cy - 14), (cx + 7, cy - 12), (cx + 13, cy - 8)]
    tips_up = [(cx - 21, cy - 18), (cx - 8, cy - 42), (cx, cy - 44), (cx + 9, cy - 40), (cx + 18, cy - 30)]
    tips_folded = [(cx - 8, cy - 4), (cx - 6, cy - 2), (cx, cy - 2), (cx + 6, cy - 2), (cx + 12, cy - 2)]

    extended = {1: (1,), 2: (1, 2), 3: (1, 2, 3), 5: (0, 1, 2, 3, 4)}.get(finger_count, (1,))

    for k in knuckles:
        pygame.draw.line(surf, (130, 185, 175), wrist, k, 2)
    pygame.draw.line(surf, (130, 185, 175), knuckles[1], knuckles[4], 2)

    for idx in range(5):
        tip = tips_up[idx] if idx in extended else tips_folded[idx]
        mid = ((knuckles[idx][0] + tip[0]) // 2, (knuckles[idx][1] + tip[1]) // 2)
        col = (242, 214, 152) if idx in extended else (142, 162, 165)
        pygame.draw.line(surf, col, knuckles[idx], mid, 2)
        pygame.draw.line(surf, col, mid, tip, 2)
        pygame.draw.circle(surf, (250, 245, 233), mid, 2)
        pygame.draw.circle(surf, (238, 199, 133) if idx in extended else (180, 190, 192), tip, 3)

    pygame.draw.circle(surf, (238, 199, 133), wrist, 3)
    return surf


def draw_vermilion_seal(surface, x, y, size=24, font=None):
    """Draw a traditional small vermilion red seal stamp (dấu son nhỏ)."""
    rect = pygame.Rect(x, y, size, size)
    pygame.draw.rect(surface, C_VERMILION, rect, border_radius=3)
    pygame.draw.rect(surface, (230, 190, 160), rect.inflate(-4, -4), 1, border_radius=2)
    if font is not None:
        glyph = font.render("Ấn", True, C_IVORY)
        surface.blit(glyph, glyph.get_rect(center=rect.center))


def render_menu_overlay(frame, view, t, mode="nhap_mon", hold_progress=0.0, checkpoint=None, cam_surf=None, lane=0, status_txt="1 ngón · Giữa khung"):
    """Draw the refined 'Cổng An Nghĩa Đường' menu typography on the dark left negative space."""
    alpha_mul = 1.0
    if mode == "fade_out":
        alpha_mul = max(0.0, 1.0 - hold_progress)
    ui = pygame.Surface(SIZE, pygame.SRCALPHA)

    # Subtle left-side ink-blue atmospheric wash to ensure crisp legibility over shadowed wall
    for x in range(0, 620):
        a = int(138 * (1.0 - (x / 620.0) ** 1.4))
        pygame.draw.line(ui, (*C_INK_BLUE, a), (x, 0), (x, SIZE[1]))

    # Sub-header + Vermilion seal + Main Title
    sub = view.fonts[16].render("ĐÈN CUỐI CANH BA  ·  CỔNG AN NGHĨA ĐƯỜNG", True, (226, 206, 168))
    ui.blit(sub, (64, 118))

    # Title with soft shadow + small vermilion seal
    title_str = "Huyết Lộ Tam Giang"
    title_sh = view.title_font.render(title_str, True, (14, 16, 20))
    title_fg = view.title_font.render(title_str, True, C_IVORY)
    ui.blit(title_sh, (64, 152))
    ui.blit(title_fg, (62, 150))
    draw_vermilion_seal(ui, 62 + title_fg.get_width() + 14, 166, size=26, font=view.fonts[16])

    # Decorative dark-wood / gold hairline divider
    pygame.draw.line(ui, C_WOOD_BORDER, (64, 224), (210, 224), 2)
    pygame.draw.line(ui, C_LIGHT_STROKE, (64, 224), (118, 224), 3)

    # Menu Panel (dark wood + ink blue)
    panel_rect = pygame.Rect(62, 266, 470, 212 if checkpoint is None else 258)
    panel_bg = pygame.Surface(panel_rect.size, pygame.SRCALPHA)
    panel_bg.fill((*C_INK_BLUE, 206))
    pygame.draw.rect(panel_bg, (*C_DARK_WOOD, 230), (0, 0, panel_rect.w, panel_rect.h), 3, border_radius=6)
    pygame.draw.rect(panel_bg, (*C_WOOD_BORDER, 190), (3, 3, panel_rect.w - 6, panel_rect.h - 6), 1, border_radius=4)
    ui.blit(panel_bg, panel_rect.topleft)

    if checkpoint is None:
        # New Game Menu: "Nhập môn"
        opt_sh = view.fonts[36].render("Nhập môn", True, (12, 14, 18))
        opt_fg = view.fonts[36].render("Nhập môn", True, C_IVORY)
        ui.blit(opt_sh, (90, 290))
        ui.blit(opt_fg, (88, 288))

        desc = view.fonts[19].render("Bước vào võ đường · Tập quyền cước và kiếm pháp", True, MUTED)
        ui.blit(desc, (88, 338))

        hint = view.fonts[22].render("Giữ 1 ngón giữa khung", True, C_LIGHT_STROKE)
        ui.blit(hint, (88, 378))

        # Luminous brushstroke progress line running under "Nhập môn"
        bar_x, bar_y, bar_w = 88, 422, 412
        pygame.draw.rect(ui, (38, 46, 54, 220), (bar_x, bar_y, bar_w, 6), border_radius=3)
        if hold_progress > 0.0:
            fill_w = max(8, int(round(bar_w * min(1.0, hold_progress))))
            # Outer soft glow + crisp luminous core stroke
            glow = pygame.Surface((fill_w + 18, 22), pygame.SRCALPHA)
            pygame.draw.rect(glow, (*C_LIGHT_STROKE, 75), (0, 3, fill_w + 14, 16), border_radius=8)
            ui.blit(glow, (bar_x - 6, bar_y - 8))
            pygame.draw.rect(ui, C_LIGHT_STROKE, (bar_x, bar_y, fill_w, 6), border_radius=3)
            # Tip spark
            if hold_progress < 0.99:
                pygame.draw.circle(ui, (255, 250, 232), (bar_x + fill_w, bar_y + 3), 5)
    else:
        # Saved Game Menu: "Tiếp tục" primary + "Chơi lại từ đầu" secondary
        opt_fg = view.fonts[36].render("Tiếp tục", True, C_IVORY)
        ui.blit(opt_fg, (88, 286))
        scene_name = SCENES[checkpoint["scene"]].name
        from game.campaign import OUTFITS, WEAPONS
        gear_str = f"{OUTFITS[checkpoint.get('outfit', 0)]}  ·  {WEAPONS[checkpoint.get('weapon', 0)]}"
        loc_txt = view.fonts[19].render(f"{scene_name}  ·  {gear_str}", True, (226, 206, 168))
        ui.blit(loc_txt, (88, 336))

        hint = view.fonts[22].render("Giữ 1 ngón giữa khung", True, C_LIGHT_STROKE)
        ui.blit(hint, (88, 374))
        bar_x, bar_y, bar_w = 88, 414, 412
        pygame.draw.rect(ui, (38, 46, 54, 220), (bar_x, bar_y, bar_w, 6), border_radius=3)
        pygame.draw.rect(ui, C_LIGHT_STROKE, (bar_x, bar_y, int(bar_w * hold_progress), 6), border_radius=3)

        sec = view.fonts[19].render("2 ngón  ·  Chơi lại từ đầu", True, MUTED)
        ui.blit(sec, (88, 444))
        draw_vermilion_seal(ui, 88, 480, size=18)
        ui.blit(view.fonts[16].render("Hành trang đã lưu sẽ được giữ nguyên", True, MUTED), (114, 480))

    # Compact simulated gesture recognition tile in bottom-left below menu panel
    if cam_surf is not None:
        tile_rect = pygame.Rect(62, 548, 296, 114)
        tile_bg = pygame.Surface(tile_rect.size, pygame.SRCALPHA)
        tile_bg.fill((*C_INK_BLUE, 214))
        pygame.draw.rect(tile_bg, (*C_WOOD_BORDER, 195), (0, 0, tile_rect.w, tile_rect.h), 1, border_radius=5)
        ui.blit(tile_bg, tile_rect.topleft)
        cam_rect = pygame.Rect(tile_rect.x + 10, tile_rect.y + 10, 152, 86)
        ui.blit(pygame.transform.smoothscale(cam_surf, cam_rect.size), cam_rect.topleft)
        # 3-zone guides inside gesture box
        z1 = cam_rect.x + round(cam_rect.w * 0.36)
        z2 = cam_rect.x + round(cam_rect.w * 0.64)
        pygame.draw.line(ui, (200, 186, 154, 160), (z1, cam_rect.top), (z1, cam_rect.bottom))
        pygame.draw.line(ui, (200, 186, 154, 160), (z2, cam_rect.top), (z2, cam_rect.bottom))
        pygame.draw.rect(ui, C_LIGHT_STROKE, (z1, cam_rect.top, z2 - z1, cam_rect.h), 2)
        ui.blit(view.fonts[16].render("Tín hiệu tay", True, MUTED), (cam_rect.right + 14, tile_rect.y + 20))
        ui.blit(view.fonts[19].render(status_txt, True, C_IVORY), (cam_rect.right + 14, tile_rect.y + 46))
        if hold_progress > 0.0:
            pct = int(min(100, round(hold_progress * 100)))
            ui.blit(view.fonts[16].render(f"Đang giữ · {pct}%", True, C_LIGHT_STROKE), (cam_rect.right + 14, tile_rect.y + 74))

    if alpha_mul < 1.0:
        ui.set_alpha(int(255 * alpha_mul))
    frame.blit(ui, (0, 0))


def compose_gate_scene(
    view,
    inner_bg,
    gate_fg_surf,
    door_arr,
    bach_rear_frames,
    t,
    inner_time,
    door_open_frac=0.0,
    master_turn=False,
    master_caption=None,
    bach_pose_idx=0,
    bach_pos=(955.0, 662.0),
    bach_scale=0.88,
    cam_zoom=1.0,
    cam_focus=(640.0, 360.0),
    dust_events=(),
):
    """Compose one 1280x720 frame of the outside An Nghia Duong gate looking into the live courtyard."""
    canvas = pygame.Surface(SIZE)
    canvas.fill((24, 28, 26))

    # 1. Inner courtyard layer visible through the doorway opening (scaled & placed inside doorway)
    # inner_bg is full 2172x724 vo_duong_mo_rong.png; crop the central hall + bright courtyard floor!
    inner_crop = pygame.Surface((740, 560))
    inner_crop.blit(inner_bg, (0, 0), (620, 145, 740, 560))

    # Draw 2 out-of-phase disciples + punching bag inside the live courtyard!
    # Disciple 1 & 2 practicing out of phase (positioned cleanly in doorway opening x=280..480)
    for wx, fy, ph, face in ((315, 422, 0.0, 1), (455, 416, 0.48, -1)):
        cyc = (inner_time * 0.56 + ph) % 1.0
        fidx = min(11, int(cyc * 12))
        spr = view.sprites[f"school_pupil_fist_{fidx}"]
        if face < 0:
            spr = pygame.transform.flip(spr, True, False)
        sh = 165
        sw = max(1, int(round(spr.get_width() * (sh / spr.get_height()))))
        ss = pygame.transform.smoothscale(spr, (sw, sh))
        sh_surf = pygame.Surface((76, 16), pygame.SRCALPHA)
        pygame.draw.ellipse(sh_surf, (20, 22, 18, 76), (0, 0, 76, 16))
        inner_crop.blit(sh_surf, (wx - 38, fy - 8))
        inner_crop.blit(ss, (wx - sw // 2, fy - sh))

    # Punching bag between disciples
    bag_age = (inner_time * 0.56 - 0.38) % 1.0 / 0.56
    bag_sway = math.sin(11 * bag_age) * math.exp(-4 * bag_age) if 0 <= bag_age < 1.5 else 0.0
    post_sp = view.sprites["vo_tru_bao_0"]
    sack_sp = view.sprites["vo_tru_bao_1"]
    ps_h = 162
    ps_s = pygame.transform.smoothscale(post_sp, (int(post_sp.get_width() * ps_h / post_sp.get_height()), ps_h))
    inner_crop.blit(ps_s, (382 - ps_s.get_width() // 2, 426 - ps_h))
    sk_h = 92
    sk_s = pygame.transform.smoothscale(sack_sp, (int(sack_sp.get_width() * sk_h / sack_sp.get_height()), sk_h))
    if abs(bag_sway) > 0.01:
        sk_s = pygame.transform.rotate(sk_s, 7.0 * bag_sway)
    inner_crop.blit(sk_s, (366 + int(bag_sway * 8) - sk_s.get_width() // 2, 294))

    # Thầy Đặng Hổ observing inside courtyard; turns toward the gate at Beat 3!
    dh_frame = 0 if master_turn else (0, 0, 1, 2, 3, 2, 1, 0)[int(inner_time * 2.2) % 8]
    dh_sp = view.sprites[f"school_master_{dh_frame}"]
    if master_turn:
        dh_sp = pygame.transform.flip(dh_sp, True, False)
    dh_h = 176
    dh_s = pygame.transform.smoothscale(dh_sp, (int(dh_sp.get_width() * dh_h / dh_sp.get_height()), dh_h))
    sh_dh = pygame.Surface((84, 18), pygame.SRCALPHA)
    pygame.draw.ellipse(sh_dh, (20, 22, 18, 82), (0, 0, 84, 18))
    inner_crop.blit(sh_dh, (226 - 42, 444 - 9))
    inner_crop.blit(dh_s, (226 - dh_s.get_width() // 2, 444 - dh_h))

    # Map inner courtyard cleanly into full doorway rectangle [735..990, 294..576]
    inner_scaled = pygame.transform.smoothscale(inner_crop, (265, 282))
    atm = pygame.Surface((265, 282), pygame.SRCALPHA)
    atm.fill((228, 234, 228, 18))
    inner_scaled.blit(atm, (0, 0))
    canvas.blit(inner_scaled, (735, 294))

    # 2. Hinged double wooden doors rotating around left & right door jambs
    # Ajar at 56 deg / 62 deg (wide gap showing Master & 2 disciples!) -> opens inward to 84 deg / 86 deg
    ang_l = 56.0 + 28.0 * door_open_frac
    ang_r = 62.0 + 24.0 * door_open_frac
    door_l_surf, _ = warp_door_leaf_rgba(door_arr, "left", ang_l)
    door_r_surf, dst_r = warp_door_leaf_rgba(door_arr, "right", ang_r)

    # Draw left & right doors (behind outer gate frame)
    canvas.blit(door_l_surf, (0, 0))
    canvas.blit(door_r_surf, (0, 0))

    # Determine depth occlusion:
    # If Bách is inside the doorway threshold (feet_y <= 576), draw Bách BEHIND gate_fg_surf and BEHIND open right door edge!
    bx, by = bach_pos
    bach_sp = bach_rear_frames[bach_pose_idx]
    bw = max(1, int(round(bach_sp.get_width() * bach_scale)))
    bh = max(1, int(round(bach_sp.get_height() * bach_scale)))
    bach_scaled = pygame.transform.smoothscale(bach_sp, (bw, bh))
    # Anchor at bottom-center foot line (y = 416 / 440)
    foot_off_y = int(round(416.0 / 440.0 * bh))

    def draw_bach_and_shadow(target_surf):
        # Soft grounded shadow under Bách's feet
        sh_w = int(round(135 * bach_scale))
        sh_h = max(8, int(round(28 * bach_scale)))
        sh = pygame.Surface((sh_w, sh_h), pygame.SRCALPHA)
        pygame.draw.ellipse(sh, (22, 20, 18, 92), (0, 0, sh_w, sh_h))
        target_surf.blit(sh, (int(round(bx - sh_w / 2)), int(round(by - sh_h / 2))))
        # Ground dust puffs on footsteps
        for born_t, dx, dy in dust_events:
            age = t - born_t
            if 0.0 <= age < 0.48:
                ph = age / 0.48
                d_surf = pygame.Surface((96, 40), pygame.SRCALPHA)
                for j in range(5):
                    px = 48 + (j - 2) * ph * 14
                    py = 28 - math.sin(ph * math.pi) * (4 + j % 2 * 3)
                    rad = 2 + ph * 5
                    al = int(round(58 * math.sin(math.pi * ph) * (1.0 - ph)))
                    pygame.draw.ellipse(d_surf, (156, 140, 114, al), (int(px - rad), int(py - rad * 0.5), int(rad * 2), max(2, int(rad))))
                target_surf.blit(d_surf, (int(round(dx - 48)), int(round(dy - 28))))
        target_surf.blit(bach_scaled, (int(round(bx - bw / 2)), int(round(by - foot_off_y))))

    inside_threshold = by <= 582.0
    if inside_threshold:
        # Bách has crossed onto/into the doorway -> outer stone pillar & door frame occlude him!
        draw_bach_and_shadow(canvas)
        # Re-blit right door edge on top when Bách passes right beside it for convincing door-edge occlusion
        if door_open_frac > 0.35:
            canvas.blit(door_r_surf, (0, 0))
        canvas.blit(gate_fg_surf, (0, 0))
    else:
        # Outside the gate -> Bách stands in front of the outer wall & threshold
        canvas.blit(gate_fg_surf, (0, 0))
        draw_bach_and_shadow(canvas)

    # 3. Gentle swaying bamboo leaf shadow on the plaster wall + subtle morning motes
    sway_dx = math.sin(t * 1.45) * 4.5 + math.sin(t * 0.72) * 2.5
    sh_layer = pygame.Surface((420, 260), pygame.SRCALPHA)
    for lx, ly, ang, llen in ((120, 80, 28, 70), (165, 110, 34, 82), (240, 95, 22, 65), (310, 140, 30, 75), (200, 165, 38, 60)):
        rad = math.radians(ang + math.sin(t * 1.6 + lx * 0.02) * 3.5)
        p1 = (lx + sway_dx, ly)
        p2 = (p1[0] + math.cos(rad) * llen, p1[1] + math.sin(rad) * llen)
        pygame.draw.line(sh_layer, (34, 42, 32, 18), p1, p2, 6)
    canvas.blit(sh_layer, (110, 260))

    # Subtle morning dust motes in sunlight
    mote_layer = pygame.Surface(SIZE, pygame.SRCALPHA)
    for m in range(10):
        mx = (180 + m * 112 + t * (10 + m % 3 * 4)) % 1280
        my = (120 + m * 57 + math.sin(t * 0.8 + m) * 16) % 620
        pygame.draw.circle(mote_layer, (245, 238, 214, 42), (int(mx), int(my)), 2)
    canvas.blit(mote_layer, (0, 0))

    # 4. Short speech caption inside the gate ("Bách, vào tấn.")
    if master_caption:
        cap_txt = view.fonts[19].render(master_caption, True, C_IVORY)
        pad_w = cap_txt.get_width() + 26
        cap_box = pygame.Surface((pad_w, 34), pygame.SRCALPHA)
        cap_box.fill((*C_INK_BLUE, 218))
        pygame.draw.rect(cap_box, (*C_LIGHT_STROKE, 210), (0, 0, pad_w, 34), 1, border_radius=4)
        cap_box.blit(cap_txt, (13, 6))
        canvas.blit(cap_box, (815 - pad_w // 2, 262))

    # 5. Camera push / zoom (centered cleanly around focus point)
    if cam_zoom > 1.002:
        cw = max(2, int(round(SIZE[0] / cam_zoom)))
        ch = max(2, int(round(SIZE[1] / cam_zoom)))
        rx = int(round(cam_focus[0] - cw / 2))
        ry = int(round(cam_focus[1] - ch / 2))
        rx = max(0, min(SIZE[0] - cw, rx))
        ry = max(0, min(SIZE[1] - ch, ry))
        sub = canvas.subsurface((rx, ry, cw, ch))
        return pygame.transform.smoothscale(sub, SIZE)

    return canvas


def build_demo_audio(out_wav):
    """Mix the guild theme with courtyard, gate and training sounds."""
    n_samples = int(SR * DURATION)
    buf = demo_music(n_samples, .26)
    fade = int(SR * .6)
    buf[:fade] *= np.linspace(0.,1.,fade)
    buf[-fade:] *= np.linspace(1.,0.,fade)

    # Muffled punching bag thuds & distant footsteps inside the courtyard (Beat 1 & 2)
    def muffled_thud(freq=95, dur=0.14):
        t = np.linspace(0, dur, int(SR * dur), False)
        w = np.sin(2 * np.pi * np.linspace(freq, 42, len(t)) * t) * np.exp(-t * 24)
        noise = np.random.default_rng(19).normal(0, 0.08, len(t)) * np.exp(-t * 32)
        return (w * 0.55 + noise) * 0.22

    for ts in (0.9, 2.3, 3.6, 4.7, 6.1, 7.5):
        _mix(buf, ts, muffled_thud(100, 0.14), 0.55)
    for ts in (0.5, 1.3, 2.0, 2.9, 3.9, 5.4, 6.8):
        _mix(buf, ts, muffled_thud(145, 0.07), 0.22)

    # 8.7s: Crisp gesture confirmation chime
    t_ch = np.linspace(0, 0.42, int(SR * 0.42), False)
    chime = (0.28 * np.sin(2 * np.pi * 587.33 * t_ch) + 0.22 * np.sin(2 * np.pi * 880.0 * t_ch)) * np.exp(-t_ch * 6.5)
    _mix(buf, 8.7, chime, 0.55)

    # 9.0s: Resonant war drum ("Một nhịp trống")
    _mix(buf, 9.0, _drum(1.2, 66.0), 0.85)
    _mix(buf, 9.05, _dan_tranh_note(293.66, 1.3), 0.28)

    # 9.3s: Subtle wooden gate hinge creak
    t_cr = np.linspace(0, 1.35, int(SR * 1.35), False)
    f_cr = 148 + 38 * np.sin(2 * np.pi * 2.4 * t_cr) + 14 * np.sin(2 * np.pi * 17 * t_cr)
    creak = (0.14 * np.sin(2 * np.pi * np.cumsum(f_cr) / SR) + 0.06 * np.sin(4 * np.pi * np.cumsum(f_cr) / SR))
    creak *= np.sin(np.pi * t_cr / 1.35) ** 1.4
    _mix(buf, 9.35, creak, 0.48)

    # 9.8..13.2s: Tran Bach footsteps walking through the gate
    for step_t in (9.85, 10.50, 11.15, 11.80, 12.45, 13.10):
        _mix(buf, step_t, muffled_thud(125, 0.09), 0.42)

    # 16.0..18.5s: Practice footsteps on courtyard
    for step_t in (16.15, 16.60, 17.05, 17.50, 17.95):
        _mix(buf, step_t, muffled_thud(135, 0.08), 0.36)

    # 19.2s & 21.0s: Jab & Cross swings + punching bag hits + chime
    _mix(buf, 19.12, _slash(), 0.32)
    _mix(buf, 19.24, muffled_thud(112, 0.16), 0.72)
    _mix(buf, 20.95, _slash(), 0.36)
    _mix(buf, 21.10, muffled_thud(96, 0.18), 0.82)
    _mix(buf, 21.45, chime, 0.48)

    pcm = np.clip(buf * 32767.0, -32767, 32767).astype(np.int16)
    stereo = np.column_stack([pcm, pcm])
    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo.tobytes())


def render_saved_menu_capture(view, inner_bg, gate_fg_surf, door_arr, bach_rear_frames, out_path):
    """Render a separate screenshot illustrating the 'Tiếp tục' saved-game menu
    strictly reading save/den_cuoi_canh_ba.json without modifying it."""
    saved = load_checkpoint()
    if saved is None:
        return
    # Prepare saved-gear Bách using the real game's equipped_pose!
    saved_game = Campaign()
    saved_game.resume(saved)

    base = compose_gate_scene(
        view, inner_bg, gate_fg_surf, door_arr, bach_rear_frames,
        t=2.5, inner_time=2.5, door_open_frac=0.0,
        master_turn=False, bach_pose_idx=0, bach_pos=(955.0, 662.0), bach_scale=0.0  # hide rear bare-torso Bách
    )
    # Composite Bách wearing his saved outfit & weapon from save/den_cuoi_canh_ba.json
    pose_key = "dao_ready" if saved_game.uses_dao else "bac_ready"
    signature = (saved_game.outfit, saved_game.trousers, saved_game.shoes, saved_game.hat, saved_game.weapon)
    raw_sp = view.sprites[pose_key].copy()
    view.grade_skin(raw_sp, pose_key)
    dye(raw_sp, pose_key, signature)
    sp = pygame.transform.flip(raw_sp, True, False)  # facing left-front toward gate
    bh = 258
    bw = max(1, int(round(sp.get_width() * bh / sp.get_height())))
    bs = pygame.transform.smoothscale(sp, (bw, bh))
    sh = pygame.Surface((120, 24), pygame.SRCALPHA)
    pygame.draw.ellipse(sh, (22, 20, 18, 92), (0, 0, 120, 24))
    base.blit(sh, (955 - 60, 662 - 12))
    base.blit(bs, (955 - bw // 2, 662 - bh))

    cam_s = draw_simulated_hand_cam(finger_count=1, lane_x=0.50, t=2.5)
    render_menu_overlay(base, view, t=2.5, mode="tiep_tuc", hold_progress=0.55, checkpoint=saved, cam_surf=cam_s, status_txt="1 ngón · Tiếp tục")
    pygame.image.save(base, str(out_path))
    print(f"Saved 'Tiếp tục' menu preview -> {out_path}")


def main():
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    pygame.mixer.pre_init(SR, -16, 2, 512)
    pygame.init()
    screen = pygame.display.set_mode(SIZE)

    view = CampaignView()
    inner_bg = pygame.image.load(str(ROOT / "assets" / "bg" / "vo_duong_mo_rong.png")).convert()
    gate_fg_surf = pygame.image.load(str(GATE_ASSETS / "gate_foreground.png")).convert_alpha()
    from PIL import Image
    door_arr = np.array(Image.open(GATE_ASSETS / "wooden_door_leaf.png").convert("RGBA"))
    bach_rear_frames = [pygame.image.load(str(GATE_ASSETS / f"bach_rear_{i}.png")).convert_alpha() for i in range(8)]

    # Export saved-game "Tiếp tục" menu screenshot first (read-only on save file!)
    tiep_tuc_png = ROOT / "Cong_An_Nghia_Duong_Menu_Tiep_Tuc.png"
    render_saved_menu_capture(view, inner_bg, gate_fg_surf, door_arr, bach_rear_frames, tiep_tuc_png)

    # Fresh in-memory Campaign for Beat 4 (starts cleanly at An Nghĩa Đường practice=0, without touching save!)
    game = Campaign()
    game.dialogue = -1
    game.mode = "play"
    game.practice = 0
    game.practice_hits = 0

    # Prepare video & audio outputs
    SCRATCH_OUT.mkdir(parents=True, exist_ok=True)
    raw_mp4 = SCRATCH_OUT / "cong_raw_video.mp4"
    wav_path = SCRATCH_OUT / "cong_audio.wav"
    final_mp4 = ROOT / "Cong_An_Nghia_Duong_Demo_720p.mp4"
    nhap_mon_png = ROOT / "Cong_An_Nghia_Duong_Menu_Nhap_Mon.png"

    build_demo_audio(wav_path)

    cmd_vid = [
        "ffmpeg", "-y", "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", "1280x720", "-pix_fmt", "rgb24", "-r", str(FPS), "-i", "-",
        "-an", "-vcodec", "libx264", "-pix_fmt", "yuv420p", "-crf", "17", "-preset", "medium",
        str(raw_mp4),
    ]
    proc = subprocess.Popen(cmd_vid, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)

    dust_events = []
    last_step_idx = -1
    nhap_mon_saved = False
    first_gp_saved = False

    # Beat 4 scripted controller steps (driving real Campaign.step!)
    step_dt = 1.0 / FPS
    jab_sent = False
    cross_sent = False

    for f in range(TOTAL_FRAMES):
        t = f / float(FPS)

        if t < 15.0:
            # --- BEATS 1, 2, 3: OUTSIDE GATE -> MENU -> WALK THROUGH GATE ---
            door_open_frac = 0.0
            master_turn = False
            master_cap = None
            bach_pose_idx = 0
            bach_pos = (958.0, 662.0)
            bach_scale = 0.88
            cam_zoom = 1.0 + 0.02 * smoothstep(t / 9.0)
            cam_focus = (820.0, 445.0)

            if t < 5.0:
                # Beat 1: Wrist-wrap tightening outside the gate
                if t < 1.1:
                    bach_pose_idx = 0
                elif t < 1.7:
                    bach_pose_idx = 1
                elif t < 2.6:
                    bach_pose_idx = 2
                elif t < 3.4:
                    bach_pose_idx = 1
                elif t < 4.2:
                    bach_pose_idx = 2
                else:
                    bach_pose_idx = 3

            elif t < 9.0:
                # Beat 2: Menu "Nhập môn" + gesture hold
                bach_pose_idx = 3 if t < 5.6 else 0

            else:
                # Beat 3 (9.0s .. 15.0s): Drum beat -> Master turns ("Bách, vào tấn.") -> Door hinges open -> Bach walks through
                master_turn = True
                if t < 11.8:
                    master_cap = "Bách, vào tấn."

                door_open_frac = smoothstep((t - 9.25) / 2.1)

                if t < 9.55:
                    bach_pose_idx = 3 if t < 9.25 else 0
                else:
                    # Walk from (958, 662) -> (852, 558) over 9.55s..13.7s
                    walk_u = min(1.0, (t - 9.55) / 4.0)
                    # Gentle ease-in start + steady grounded stepping
                    wu = smoothstep(walk_u * 0.35) * 0.25 + walk_u * 0.75 if walk_u < 0.3 else walk_u
                    wu = min(1.0, wu)
                    # Perspective path across flagstones into the open doorway
                    bx = 958.0 + (852.0 - 958.0) * wu
                    by = 662.0 + (558.0 - 662.0) * wu
                    bach_pos = (bx, by)
                    bach_scale = 0.88 + (0.44 - 0.88) * wu

                    # 4-frame stride cycle synced with real footstep plants
                    step_phase = (t - 9.55) / 0.65  # ~1.54 steps/sec
                    s_idx = int(step_phase * 2) % 4
                    bach_pose_idx = 4 + s_idx
                    plant_n = int(step_phase)
                    if plant_n != last_step_idx and walk_u < 0.96:
                        last_step_idx = plant_n
                        dust_events.append((t, bx, by))

                # Camera follows Bach forward into doorway & courtyard
                if t >= 11.8:
                    zu = smoothstep((t - 11.8) / 3.1)
                    cam_zoom = 1.02 + (2.38 - 1.02) * zu
                    cam_focus = (862.0 - 12.0 * zu, 448.0 - 14.0 * zu)

            gate_frame = compose_gate_scene(
                view, inner_bg, gate_fg_surf, door_arr, bach_rear_frames,
                t=t, inner_time=t, door_open_frac=door_open_frac,
                master_turn=master_turn, master_caption=master_cap,
                bach_pose_idx=bach_pose_idx, bach_pos=bach_pos, bach_scale=bach_scale,
                cam_zoom=cam_zoom, cam_focus=cam_focus, dust_events=dust_events,
            )

            # Menu overlay during Beat 2 (5.0..9.0) + quick fade out (9.0..9.45)
            if 5.0 <= t < 9.45:
                if t < 5.55:
                    hp = 0.0
                    st_txt = "Đưa tay vào khung"
                    fc = 1
                elif t < 8.75:
                    hp = (t - 5.55) / 3.20
                    st_txt = "1 ngón · Giữa khung"
                    fc = 1
                else:
                    hp = 1.0
                    st_txt = "Đã nhận · Nhập môn"
                    fc = 1
                cam_s = draw_simulated_hand_cam(finger_count=fc, lane_x=0.50, t=t)
                mode = "fade_out" if t >= 9.0 else "nhap_mon"
                fade_u = (t - 9.0) / 0.45 if t >= 9.0 else hp
                render_menu_overlay(gate_frame, view, t=t, mode=mode, hold_progress=fade_u, cam_surf=cam_s, status_txt=st_txt)
                if not nhap_mon_saved and t >= 7.60:
                    pygame.image.save(gate_frame, str(nhap_mon_png))
                    nhap_mon_saved = True

            # Smooth transition blend (14.0s .. 15.0s) into the real CampaignView courtyard
            if t >= 14.0:
                blend_u = smoothstep((t - 14.0) / 1.0)
                # Step real game silently by 1 tick so idle animations are warm
                view.draw(game, screen, camera=None, menu=False, camera_status="", confirmation=0.0, lane=0)
                gp_copy = screen.copy()
                gp_copy.set_alpha(int(255 * blend_u))
                gate_frame.blit(gp_copy, (0, 0))

            out_surf = gate_frame

        else:
            # --- BEAT 4 (15.0s .. 24.0s): REAL CAMPAIGN GAMEPLAY TAKEOVER ---
            gp_t = t - 15.0
            lane = 0
            fc = 1
            conf = 0.0
            status = "Một ngón · Giữ yên"
            cmd = Input()

            if gp_t < 0.9:
                # Let player & viewer read HUD + "01 / 07 · Đi tới vạch tập"
                fc = 1
                lane = 0
                status = "Một ngón"
            elif gp_t < 3.6 and game.practice == 0:
                # Player moves index finger right -> Bách walks to Vạch tập
                fc = 1
                lane = 1
                status = "Một ngón"
                cmd = Input(move=1)
            elif gp_t < 4.1:
                fc = 2
                lane = 0
                status = "Hai ngón"
            elif gp_t < 5.6:
                fc = 2
                lane = 0
                status = "Hai ngón"
                if not jab_sent and game.practice == 1 and not game.action:
                    cmd = Input(light=True, face=1)
                    jab_sent = True
            elif gp_t < 7.2:
                fc = 2
                lane = 0
                status = "Hai ngón"
                if not cross_sent and game.practice == 1 and not game.action:
                    cmd = Input(light=True, face=1)
                    cross_sent = True
            else:
                fc = 3
                lane = 0
                status = "Ba ngón"

            # Advance real Campaign simulation at 60Hz sub-steps for crisp physics
            for _ in range(2):
                game.step(step_dt / 2.0, cmd)
                cmd = Input() if (cmd.light or cmd.heavy) else cmd

            cam_x = 0.78 if lane == 1 else 0.50
            cam_s = draw_simulated_hand_cam(finger_count=fc, lane_x=cam_x, t=t)
            view.draw(game, screen, camera=cam_s, menu=False, camera_status=status, confirmation=conf, lane=lane)
            out_surf = screen

            if not first_gp_saved and f == 450:
                pygame.image.save(out_surf, str(SCRATCH_OUT / "first_gameplay_frame.png"))
                first_gp_saved = True

        raw_rgb = pygame.image.tostring(out_surf, "RGB")
        proc.stdin.write(raw_rgb)

    proc.stdin.close()
    proc.wait()
    pygame.quit()

    # Mux H.264 video + 44.1kHz AAC audio
    cmd_mux = [
        "ffmpeg", "-y", "-i", str(raw_mp4), "-i", str(wav_path),
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(final_mp4),
    ]
    subprocess.run(cmd_mux, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"EXPORTED DEMO MP4 -> {final_mp4} ({final_mp4.stat().st_size / 1024 / 1024:.2f} MB)")
    print(f"EXPORTED NHAP MON PNG -> {nhap_mon_png}")
    print(f"EXPORTED TIEP TUC PNG -> {tiep_tuc_png}")


if __name__ == "__main__":
    main()
