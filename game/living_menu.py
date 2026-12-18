"""Modern VFX-powered landscape menu & 2-step webcam gesture onboarding for Tam Giang Hung Phong."""

import math
from pathlib import Path

import cv2
import numpy as np
import pygame

from game.campaign import DIFFICULTIES
from game.campaign_data import SCENES

ROOT = Path(__file__).resolve().parents[1]
SIZE = (1280, 720)
SUN_POS = (902, 248)
LANTERN_POS = (601, 594)
MENU_X = 934
CARD_W = 330
CARD_H = 388


def _load_font(size, bold=True):
    fonts_dir = Path(pygame.font.match_font("arial") or "").parent
    candidates = (
        ("seguisb.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")
    )
    for name in candidates:
        p = fonts_dir / name
        if p.is_file():
            return pygame.font.Font(str(p), size)
    return pygame.font.SysFont("arial", size, bold=bold)


class WuxiaVFXOverlay:
    """Six-layer real-time atmospheric VFX layered cleanly over the 1280x720 Vietnamese wuxia painting."""

    def __init__(self):
        self._sun_rays = self._build_sun_rays()
        self._sun_core = self._build_add_radial_glow(150, (44, 30, 11))
        self._lantern_halo = self._build_add_radial_glow(115, (52, 28, 7))
        self._bokeh_gold = self._build_bokeh_sprite((255, 232, 168))
        self._bokeh_amber = self._build_bokeh_sprite((255, 202, 104))
        self._mist_far = self._build_mist_band(SIZE[0], 170, seed=11, max_alpha=34, tint=(218, 232, 240))
        self._mist_near = self._build_mist_band(SIZE[0], 150, seed=29, max_alpha=26, tint=(198, 214, 222))
        self._ink_frame_menu = self._build_ink_frame(right_scrim=True)
        self._ink_frame_splash = self._build_ink_frame(right_scrim=False)
        self._fx_surf = pygame.Surface(SIZE, pygame.SRCALPHA)

        # Deterministic sunlit dust motes / soft bokeh embers
        rng = np.random.default_rng(2026)
        self._motes = []
        for i in range(28):
            near_lantern = i < 12
            if near_lantern:
                bx = LANTERN_POS[0] + float(rng.uniform(-76, 76))
                by = LANTERN_POS[1] + float(rng.uniform(-58, 22))
            else:
                bx = float(rng.uniform(540, 1020))
                by = float(rng.uniform(165, 565))
            self._motes.append((
                bx, by,
                float(rng.uniform(7.0, 18.0)),
                int(rng.integers(5, 11)),       # bokeh diameter px
                float(rng.uniform(0.0, 6.28)),
                near_lantern,
            ))

        # Depth-sorted curved bamboo leaf sprites & trajectories
        self._leaf_sprites = self._build_leaf_sprites()
        self._leaves = []
        for i in range(15):
            layer = i % 3
            self._leaves.append((
                float(rng.uniform(0, SIZE[0])),
                float(rng.uniform(-60, SIZE[1] * 0.75)),
                32.0 + layer * 20.0 + float(rng.uniform(0.0, 14.0)),
                13.0 + layer * 8.0 + float(rng.uniform(0.0, 7.0)),
                float(rng.uniform(0.0, 6.28)),
                float(rng.uniform(16.0, 48.0)) * (-1 if i % 2 else 1),
                layer,
                i % len(self._leaf_sprites[layer]),
            ))

        # Horizontal lagoon shimmer bars aligned strictly along the golden sun reflection trail
        self._ripples = []
        for i in range(20):
            u = i / 19.0
            ry = int(406 + (u ** 1.15) * 212)
            spread = 14.0 + u * 44.0
            rx = int(SUN_POS[0] - 8 + rng.uniform(-spread * 0.55, spread * 0.55))
            rw = int((10 + u * 32) * rng.uniform(0.75, 1.2))
            self._ripples.append((rx, ry, rw, 2, float(rng.uniform(0, 6.28)), float(rng.uniform(1.2, 2.5))))

    @staticmethod
    def _build_bokeh_sprite(rgb_col):
        """Smooth Gaussian-soft radial bokeh sprite for optical dust/embers."""
        d = 24
        surf = pygame.Surface((d, d), pygame.SRCALPHA)
        yy, xx = np.mgrid[0:d, 0:d].astype(np.float32) - (d * 0.5 - 0.5)
        r = np.hypot(xx, yy) / (d * 0.5)
        falloff = np.clip(1.0 - r, 0.0, 1.0) ** 2.1
        a = np.clip(falloff * 235.0, 0, 255).astype(np.uint8)
        surf.fill((*rgb_col, 255))
        arr_a = pygame.surfarray.pixels_alpha(surf)
        arr_a[:] = np.transpose(a, (1, 0))
        del arr_a
        return surf

    @staticmethod
    def _build_add_radial_glow(radius, peak_rgb):
        """Pure-RGB pre-multiplied glow on black background for artifact-free BLEND_RGB_ADD."""
        d = radius * 2
        surf = pygame.Surface((d, d))
        yy, xx = np.mgrid[0:d, 0:d].astype(np.float32) - radius
        r = np.hypot(xx, yy) / float(radius)
        falloff = (np.clip(1.0 - r, 0.0, 1.0) ** 2.6)[..., None]
        rgb = np.clip(falloff * np.array(peak_rgb, dtype=np.float32), 0, 255).astype(np.uint8)
        arr = pygame.surfarray.pixels3d(surf)
        arr[:] = np.transpose(rgb, (1, 0, 2))
        del arr
        return surf

    @staticmethod
    def _build_sun_rays():
        """Smooth volumetric angular sunbeams on pure black background for clean BLEND_RGB_ADD."""
        surf = pygame.Surface(SIZE)
        sx, sy = SUN_POS
        yy, xx = np.mgrid[0:SIZE[1], 0:SIZE[0]].astype(np.float32)
        dx, dy = xx - sx, yy - sy
        dist = np.hypot(dx, dy)
        ang = np.arctan2(dy, dx)
        lobe_a = np.clip(np.cos((ang - 2.38) * 3.5), 0.0, 1.0) ** 4.0
        lobe_b = np.clip(np.cos((ang - 1.82) * 5.0), 0.0, 1.0) ** 5.0
        lobe_c = np.clip(np.cos((ang - 0.72) * 4.5), 0.0, 1.0) ** 4.5
        angular = 0.55 * lobe_a + 0.55 * lobe_b + 0.32 * lobe_c
        radial = np.clip(1.0 - dist / 640.0, 0.0, 1.0) ** 1.7
        horizon_fade = np.clip(1.0 - np.clip((dist - 120.0) / 520.0, 0.0, 1.0), 0.0, 1.0)
        intensity = (angular * radial * horizon_fade)[..., None]
        rgb = np.clip(intensity * np.array((26.0, 18.0, 7.0), dtype=np.float32), 0, 255).astype(np.uint8)
        arr = pygame.surfarray.pixels3d(surf)
        arr[:] = np.transpose(rgb, (1, 0, 2))
        del arr
        return surf

    @staticmethod
    def _build_mist_band(width, height, seed, max_alpha, tint):
        xs = np.linspace(0.0, 2.0 * np.pi, width, endpoint=False, dtype=np.float32)
        ys = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
        rng = np.random.default_rng(seed)
        wave = np.zeros((height, width), dtype=np.float32)
        for freq, amp in ((1, 0.45), (2, 0.30), (3, 0.16), (5, 0.09)):
            phx = float(rng.uniform(0, 6.28))
            phy = float(rng.uniform(0, 6.28))
            row_mod = 0.5 + 0.5 * np.sin(ys * (freq * 2.4 + 1.2) + phy)
            col_mod = 0.5 + 0.5 * np.sin(xs[None, :] * freq + phx)
            wave += amp * row_mod * col_mod
        wave = (wave - wave.min()) / max(1e-5, wave.max() - wave.min())
        vert_env = np.clip(np.sin(ys * np.pi), 0.0, 1.0) ** 1.65
        alpha = np.clip((wave ** 1.35) * vert_env * max_alpha, 0, 255).astype(np.uint8)
        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        surf.fill((*tint, 255))
        arr_a = pygame.surfarray.pixels_alpha(surf)
        arr_a[:] = np.transpose(alpha, (1, 0))
        del arr_a
        return surf

    @staticmethod
    def _build_ink_frame(right_scrim=True):
        """Spotless soft elliptical dark vignette & edge framing (zero stray cloud blotches)."""
        surf = pygame.Surface(SIZE, pygame.SRCALPHA)
        yy, xx = np.mgrid[0:SIZE[1], 0:SIZE[0]].astype(np.float32)
        nx = (xx - SIZE[0] * 0.5) / (SIZE[0] * 0.58)
        ny = (yy - SIZE[1] * 0.48) / (SIZE[1] * 0.56)
        radial_vig = np.clip((nx * nx + ny * ny) - 0.68, 0.0, 1.0) ** 1.4
        right_panel_scrim = np.clip((xx - 890.0) / 220.0, 0.0, 1.0) if right_scrim else 0.0
        bottom_rim = np.clip((yy - 625.0) / 95.0, 0.0, 1.0) ** 1.5
        a = np.clip(62.0 * radial_vig + 72.0 * right_panel_scrim + 48.0 * bottom_rim, 0, 128).astype(np.uint8)
        surf.fill((7, 10, 15, 255))
        arr_a = pygame.surfarray.pixels_alpha(surf)
        arr_a[:] = np.transpose(a, (1, 0))
        del arr_a
        return surf

    @staticmethod
    def _build_leaf_sprites():
        """4x supersampled curved lanceolate bamboo leaves for organic hand-painted motion."""
        colors = ((56, 82, 42), (104, 114, 54), (44, 66, 36))
        tiers = {0: (11, 5, 195), 1: (16, 7, 215), 2: (23, 9, 170)}
        out = {}
        u = np.linspace(0.0, 1.0, 32)
        for tier, (lw, lh, alpha) in tiers.items():
            sprites = []
            w4, h4 = (lw + 6) * 4, (lh + 6) * 4
            pad_x = 12.0
            span_x = w4 - 2.0 * pad_x
            xs = pad_x + u * span_x
            cy = h4 * 0.54 - (h4 * 0.14) * np.sin(u * np.pi)
            hw = (h4 * 0.24) * (np.sin(u * np.pi) ** 0.72) * (1.0 - 0.18 * u)
            top_pts = np.stack([xs, cy - hw], axis=1)
            bot_pts = np.stack([xs[::-1], (cy + hw)[::-1]], axis=1)
            poly = np.round(np.vstack([top_pts, bot_pts])).astype(np.int32)
            vein = np.round(np.stack([xs[2:-2], cy[2:-2]], axis=1)).astype(np.int32)

            for c in colors:
                canvas = np.zeros((h4, w4, 4), dtype=np.uint8)
                cv2.fillPoly(canvas, [poly], (c[0], c[1], c[2], alpha), lineType=cv2.LINE_AA)
                vein_col = (min(255, c[0] + 42), min(255, c[1] + 42), min(255, c[2] + 24), alpha)
                cv2.polylines(canvas, [vein], False, vein_col, thickness=2, lineType=cv2.LINE_AA)
                if tier == 2:
                    canvas = cv2.GaussianBlur(canvas, (5, 5), 1.1)
                small = cv2.resize(canvas, (lw + 6, lh + 6), interpolation=cv2.INTER_AREA)
                surf = pygame.image.frombuffer(small.tobytes(), (lw + 6, lh + 6), "RGBA").convert_alpha()
                sprites.append(surf)
            out[tier] = sprites
        return out

    @staticmethod
    def _xform(x, y, zoom, center):
        if zoom == 1.0:
            return x, y
        return center[0] + (x - center[0]) * zoom, center[1] + (y - center[1]) * zoom

    def draw(self, target_frame, t_sec, *, zoom=1.0, zoom_center=(730, 310), show_right_scrim=True):
        # Layer 1 & 2: Subtle volumetric sunbeams & solar corona locked to sun zoom
        sx, sy = self._xform(SUN_POS[0], SUN_POS[1], zoom, zoom_center)
        lx_p, ly_p = self._xform(LANTERN_POS[0], LANTERN_POS[1], zoom, zoom_center)
        ray_ox, ray_oy = round(sx - SUN_POS[0]), round(sy - SUN_POS[1])
        target_frame.blit(self._sun_rays, (ray_ox, ray_oy), special_flags=pygame.BLEND_RGB_ADD)
        target_frame.blit(self._sun_core, (round(sx) - 150, round(sy) - 150), special_flags=pygame.BLEND_RGB_ADD)
        target_frame.blit(self._lantern_halo, (round(lx_p) - 115, round(ly_p) - 115), special_flags=pygame.BLEND_RGB_ADD)

        # Layer 3: Drifting lagoon mist
        off_far = int(t_sec * 11.0) % SIZE[0]
        target_frame.blit(self._mist_far, (off_far, 326))
        target_frame.blit(self._mist_far, (off_far - SIZE[0], 326))

        off_near = int((-t_sec * 15.0) % SIZE[0])
        target_frame.blit(self._mist_near, (off_near, 574))
        target_frame.blit(self._mist_near, (off_near - SIZE[0], 574))

        # Layer 4: Lagoon shimmer + distant swallows (zoom-tracked cleanly)
        self._fx_surf.fill((0, 0, 0, 0))
        for rx, ry, rw, rh, ph, spd in self._ripples:
            p = 0.5 + 0.5 * math.sin(t_sec * spd + ph)
            if p < 0.30:
                continue
            tx, ty = self._xform(rx, ry, zoom, zoom_center)
            dx = round(math.sin(t_sec * 1.1 + ph) * 4.0)
            cur_w = max(6, round(rw * zoom * (0.65 + 0.45 * p)))
            a = round(18 + 38 * (p ** 1.5))
            pygame.draw.ellipse(self._fx_surf, (255, 224, 148, a), (round(tx) + dx - cur_w // 2, round(ty), cur_w, rh))

        for i in range(4):
            u = ((t_sec * 0.042 + i * 0.21) % 1.0)
            bx = 655 + u * 270
            by = 142 + i * 16 + math.sin(u * math.pi * 2.0 + i) * 9.0
            sx_b, sy_b = self._xform(bx, by, zoom, zoom_center)
            sx_r, sy_r = round(sx_b), round(sy_b)
            flap = math.sin(t_sec * 7.2 + i * 1.6) * 2.6
            wing = 4 + (i % 2)
            a_bird = round(155 * math.sin(u * math.pi))
            if a_bird > 12:
                pygame.draw.lines(self._fx_surf, (58, 56, 68, a_bird), False,
                                  ((sx_r - wing, sy_r - round(flap)), (sx_r, sy_r + 1), (sx_r + wing, sy_r - round(flap))), 1)

        target_frame.blit(self._fx_surf, (0, 0))

        # Layer 5: Soft radial golden bokeh sparks & sunlit motes
        for bx, by, rise, b_size, ph, is_lantern in self._motes:
            cycle = 62.0 if is_lantern else 108.0
            dy = (t_sec * rise + ph * 14.0) % cycle
            life = math.sin((dy / cycle) * math.pi)
            mx, my = self._xform(bx + math.sin(t_sec * 1.4 + ph) * (7.0 if is_lantern else 14.0), by - dy, zoom, zoom_center)
            a = round((165 if is_lantern else 112) * (life ** 1.15))
            if a > 8:
                base_b = self._bokeh_amber if is_lantern else self._bokeh_gold
                b_spr = pygame.transform.smoothscale(base_b, (b_size, b_size))
                b_spr.set_alpha(a)
                target_frame.blit(b_spr, b_spr.get_rect(center=(round(mx), round(my))))

        # Depth-sorted curved bamboo leaves gliding gracefully in foreground wind
        for x0, y0, vx, vy, ph, rot_spd, layer, sp_idx in self._leaves:
            lx = (x0 + t_sec * vx + math.sin(t_sec * 1.6 + ph) * 18.0) % (SIZE[0] + 80) - 40
            ly = (y0 + t_sec * vy + math.cos(t_sec * 1.3 + ph) * 10.0) % (SIZE[1] + 60) - 30
            ang = math.degrees(ph) + t_sec * rot_spd
            leaf_img = pygame.transform.rotozoom(self._leaf_sprites[layer][sp_idx], ang, 1.0)
            target_frame.blit(leaf_img, leaf_img.get_rect(center=(round(lx), round(ly))))

        # Layer 6: Spotless edge framing
        target_frame.blit(self._ink_frame_menu if show_right_scrim else self._ink_frame_splash, (0, 0))


class LivingMenuRenderer:
    """Renders the sunlit landscape + real-time 6-layer VFX and 2-step modern UI."""

    def __init__(self):
        candidates = (
            ROOT / "assets" / "menu" / "tam_giang_scenery_bg.jpg",
            ROOT / "Poster_Tam_Giang_Hung_Phong_Phong_Canh_Mat_Troi.jpg",
            ROOT / "assets" / "menu" / "tam_giang_bg_fallback.jpg",
        )
        self._bg_surface = None
        for p in candidates:
            if p.is_file():
                self._bg_surface = pygame.transform.smoothscale(pygame.image.load(str(p)).convert(), SIZE)
                break

        self.vfx = WuxiaVFXOverlay()
        self._cap = None

        self.fonts = {
            "sub": _load_font(11, True),
            "title": _load_font(22, True),
            "seal": _load_font(11, True),
            "hdr": _load_font(12, True),
            "badge": _load_font(11, True),
            "row_t": _load_font(14, True),
            "row_s": _load_font(12, False),
            "main": _load_font(18, True),
            "item": _load_font(15, True),
            "foot": _load_font(13, True),
            "cam": _load_font(11, True),
        }

        self._header_layer = self._build_header_surface()
        self._card_alpha_surf = pygame.Surface((CARD_W, CARD_H), pygame.SRCALPHA)

    def close(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def _build_header_surface(self):
        surf = pygame.Surface((CARD_W, 82), pygame.SRCALPHA)
        pygame.draw.rect(surf, (11, 16, 25, 198), (0, 0, CARD_W, 82), border_radius=12)
        pygame.draw.rect(surf, (238, 208, 148, 112), (0, 0, CARD_W, 82), width=1, border_radius=12)

        rx = CARD_W - 14
        sub = self.fonts["sub"].render("HUYẾT LỘ TAM GIANG · AN NGHĨA ĐƯỜNG", True, (244, 218, 160))
        surf.blit(sub, sub.get_rect(topright=(rx, 13)))

        title_txt = "TAM GIANG HÙNG PHONG"
        title_sh = self.fonts["title"].render(title_txt, True, (8, 10, 14))
        title_fg = self.fonts["title"].render(title_txt, True, (252, 246, 232))
        surf.blit(title_sh, title_sh.get_rect(midright=(rx - 26, 51)))
        surf.blit(title_fg, title_fg.get_rect(midright=(rx - 27, 49)))

        seal_rect = pygame.Rect(rx - 20, 39, 20, 20)
        pygame.draw.rect(surf, (184, 42, 34, 248), seal_rect, border_radius=3)
        pygame.draw.rect(surf, (244, 214, 174, 215), seal_rect, width=1, border_radius=3)
        seal = self.fonts["seal"].render("Ấn", True, (252, 248, 240))
        surf.blit(seal, seal.get_rect(center=seal_rect.center))
        return surf

    @staticmethod
    def _draw_sheen(surf, rect, t_sec, alpha=52):
        # Smooth animated diagonal gold sheen across active glass row
        u = ((t_sec * 0.55) % 1.6) - 0.3
        sx = rect.x + round(u * rect.w)
        sheen = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pts = ((sx - rect.x - 18, 0), (sx - rect.x + 14, 0), (sx - rect.x - 10, rect.h), (sx - rect.x - 42, rect.h))
        pygame.draw.polygon(sheen, (255, 228, 164, alpha), pts)
        surf.blit(sheen, rect.topleft)

    @staticmethod
    def _draw_finger_icon(surf, cx, cy, count, active=False):
        border_col = (248, 220, 146) if active else (156, 168, 188)
        bg = (68, 56, 32) if active else (32, 40, 54)
        fg = (252, 230, 168) if active else (228, 232, 238)
        box = pygame.Rect(cx - 11, cy - 11, 22, 22)
        pygame.draw.rect(surf, bg, box, border_radius=5)
        pygame.draw.rect(surf, border_col, box, width=1, border_radius=5)
        pygame.draw.rect(surf, fg, (cx - 4, cy + 1, 9, 5), border_radius=2)
        xs = {1: (0,), 2: (-3, 3), 3: (-4, 0, 4)}.get(count, (0,))
        for ox in xs:
            pygame.draw.line(surf, fg, (cx + ox, cy + 1), (cx + ox, cy - 6), 2)

    def _draw_webcam_box(self, surf, rect, camera, waiting, lane, status_label, t_sec):
        pygame.draw.rect(surf, (14, 19, 28), rect, border_radius=8)
        cam_inner = pygame.Rect(rect.x + 2, rect.y + 2, rect.w - 4, rect.h - 24)
        if camera is not None and not waiting:
            scaled = pygame.transform.smoothscale(camera, (cam_inner.w, cam_inner.h))
            surf.blit(scaled, cam_inner)
        else:
            pygame.draw.rect(surf, (20, 26, 38), cam_inner, border_radius=6)
            pulse = 0.5 + 0.5 * math.sin(t_sec * 4.0)
            wait_col = (180 + int(45 * pulse), 192, 208)
            wt = self.fonts["cam"].render("Đang kết nối webcam…", True, wait_col)
            surf.blit(wt, wt.get_rect(center=cam_inner.center))

        cx_l = cam_inner.x + round(0.39 * cam_inner.w)
        cx_r = cam_inner.x + round(0.61 * cam_inner.w)
        in_center = (camera is not None and not waiting and lane == 0)
        zone_col = (118, 232, 178) if in_center else (242, 208, 138)
        bk = 9
        for bx, sx in ((cx_l, 1), (cx_r, -1)):
            pygame.draw.line(surf, zone_col, (bx, cam_inner.y + 4), (bx + bk * sx, cam_inner.y + 4), 2)
            pygame.draw.line(surf, zone_col, (bx, cam_inner.y + 4), (bx, cam_inner.y + 4 + bk), 2)
            pygame.draw.line(surf, zone_col, (bx, cam_inner.bottom - 5), (bx + bk * sx, cam_inner.bottom - 5), 2)
            pygame.draw.line(surf, zone_col, (bx, cam_inner.bottom - 5), (bx, cam_inner.bottom - 5 - bk), 2)

        bar = pygame.Rect(rect.x + 1, rect.bottom - 22, rect.w - 2, 21)
        pygame.draw.rect(surf, (10, 14, 22), bar, border_bottom_left_radius=7, border_bottom_right_radius=7)
        dot_col = (118, 235, 174) if in_center else (242, 204, 124) if not waiting else (210, 110, 96)
        pygame.draw.circle(surf, dot_col, (rect.x + 11, bar.centery), 3)
        lbl_surf = self.fonts["cam"].render(status_label, True, (242, 240, 234))
        if lbl_surf.get_width() > rect.w - 26:
            lbl_surf = self.fonts["cam"].render("Đưa tay vào vùng giữa", True, (242, 240, 234))
        surf.blit(lbl_surf, lbl_surf.get_rect(midleft=(rect.x + 19, bar.centery)))

        border_col = (120, 230, 176) if in_center else (140, 154, 176)
        pygame.draw.rect(surf, border_col, rect, width=1, border_radius=8)

    def _draw_step1_card(self, card, camera, status, waiting, confirmation, lane, pose, t_sec):
        w, h = card.get_size()
        card.fill((0, 0, 0, 0))
        pygame.draw.rect(card, (11, 16, 25, 218), (0, 0, w, h), border_radius=12)
        pygame.draw.rect(card, (238, 208, 148, 118), (0, 0, w, h), width=1, border_radius=12)

        hdr = self.fonts["hdr"].render("BƯỚC 1 · THỬ WEBCAM & CỬ CHỈ", True, (244, 218, 160))
        card.blit(hdr, hdr.get_rect(midleft=(16, 22)))

        badge_rect = pygame.Rect(w - 98, 11, 84, 22)
        b_col = (32, 86, 62, 215) if not waiting else (74, 46, 38, 215)
        b_edge = (114, 224, 168, 180) if not waiting else (228, 146, 124, 180)
        pygame.draw.rect(card, b_col, badge_rect, border_radius=10)
        pygame.draw.rect(card, b_edge, badge_rect, width=1, border_radius=10)
        pygame.draw.circle(card, (124, 244, 180) if not waiting else (246, 176, 146), (badge_rect.x + 10, badge_rect.centery), 3)
        bt = self.fonts["badge"].render("Camera bật" if not waiting else "Chờ cam", True, (238, 250, 244))
        card.blit(bt, bt.get_rect(midleft=(badge_rect.x + 17, badge_rect.centery)))

        cam_status = (
            "Đưa tay về vùng giữa khung" if (not waiting and lane != 0)
            else status if status
            else "Đưa bàn tay vào trước webcam"
        )
        self._draw_webcam_box(card, pygame.Rect(14, 42, w - 28, 148), camera, waiting, lane, cam_status, t_sec)

        rows = (
            (1, "Nhất Dương Chỉ", "Vào Menu chính", pose == "point" and not waiting and lane == 0),
            (2, "Kiếm Quyết", "Chọn phụ / Chơi lại", pose == "light" and not waiting and lane == 0),
            (3, "Tụ Khí", "Đổi độ khó game", pose == "heavy" and not waiting and lane == 0),
        )
        for i, (cnt, name, desc, active) in enumerate(rows):
            ry = 200 + i * 38
            r_rect = pygame.Rect(14, ry, w - 28, 32)
            pygame.draw.rect(card, (42, 46, 56, 224) if active else (22, 28, 38, 195), r_rect, border_radius=7)
            if active:
                self._draw_sheen(card, r_rect, t_sec, alpha=44)
            pygame.draw.rect(card, (242, 208, 138, 220) if active else (110, 124, 146, 75), r_rect, width=1, border_radius=7)
            self._draw_finger_icon(card, 32, ry + 16, cnt, active=active)
            t1 = self.fonts["row_t"].render(name, True, (248, 226, 168) if active else (238, 236, 228))
            t2 = self.fonts["row_s"].render(desc, True, (214, 212, 204))
            card.blit(t1, t1.get_rect(midleft=(50, ry + 16)))
            card.blit(t2, t2.get_rect(midright=(w - 22, ry + 16)))

        prompt_txt = "Giữ 1 ngón để vào Menu" if not waiting else "Giữ 1 ngón (hoặc Space)"
        ft = self.fonts["foot"].render(prompt_txt, True, (246, 226, 174))
        card.blit(ft, ft.get_rect(midleft=(16, 334)))
        pct = max(0, min(100, round(confirmation * 100)))
        pt = self.fonts["badge"].render(f"{pct}%", True, (124, 240, 182) if pct > 5 else (180, 188, 200))
        card.blit(pt, pt.get_rect(midright=(w - 16, 334)))

        bar = pygame.Rect(14, 352, w - 28, 10)
        pygame.draw.rect(card, (32, 38, 50, 235), bar, border_radius=5)
        if confirmation > 0.01:
            fw = max(10, round(bar.w * min(1.0, confirmation)))
            pygame.draw.rect(card, (240, 202, 122), (bar.x, bar.y, fw, bar.h), border_radius=5)

    def _draw_step2_card(self, card, checkpoint, camera, status, waiting, confirmation, lane, difficulty, pose, t_sec):
        w, h = card.get_size()
        card.fill((0, 0, 0, 0))
        pygame.draw.rect(card, (11, 16, 25, 220), (0, 0, w, h), border_radius=12)
        pygame.draw.rect(card, (238, 208, 148, 118), (0, 0, w, h), width=1, border_radius=12)

        hdr = self.fonts["hdr"].render("MENU CHÍNH · HÀNH TRÌNH", True, (244, 218, 160))
        card.blit(hdr, hdr.get_rect(midleft=(16, 22)))

        badge_rect = pygame.Rect(w - 94, 11, 80, 22)
        pygame.draw.rect(card, (32, 86, 62, 215), badge_rect, border_radius=10)
        pygame.draw.rect(card, (114, 224, 168, 175), badge_rect, width=1, border_radius=10)
        bt = self.fonts["badge"].render("Sẵn sàng", True, (238, 250, 244))
        card.blit(bt, bt.get_rect(center=badge_rect.center))

        primary_title = "Tiếp tục" if checkpoint else "Nhập môn"
        primary_sub = SCENES[checkpoint["scene"]].name if checkpoint else "Màn 1 · Võ đường An Nghĩa Đường"
        prim_rect = pygame.Rect(14, 42, w - 28, 56)
        pygame.draw.rect(card, (46, 44, 38, 235), prim_rect, border_radius=8)
        self._draw_sheen(card, prim_rect, t_sec, alpha=38)
        pygame.draw.rect(card, (242, 208, 138, 235), prim_rect, width=1, border_radius=8)
        pygame.draw.rect(card, (248, 216, 140), (14, 50, 4, 40), border_radius=2)
        t_p = self.fonts["main"].render(primary_title, True, (252, 236, 188))
        t_ps = self.fonts["row_s"].render(primary_sub, True, (214, 208, 192))
        card.blit(t_p, t_p.get_rect(midleft=(28, 60)))
        card.blit(t_ps, t_ps.get_rect(midleft=(28, 82)))
        self._draw_finger_icon(card, w - 34, 70, 1, active=(pose == "point" and not waiting))

        y_cur = 106
        if checkpoint:
            rows = (
                ("Nhập môn · Chơi lại", "Khởi đầu lại tại An Nghĩa Đường", 2, pose == "light"),
                (f"Độ khó: {DIFFICULTIES[difficulty]}", "Giữ 3 ngón để chuyển", 3, pose == "heavy"),
                ("Thoát (Esc)", "", 0, False),
            )
        else:
            rows = (
                ("Võ khố · Trang bị vào trận", "Mở khi rời An Nghĩa Đường", 0, False),
                (f"Độ khó: {DIFFICULTIES[difficulty]}", "Giữ 3 ngón để chuyển", 3, pose == "heavy"),
                ("Thoát (Esc)", "", 0, False),
            )
        for title, sub, icon_n, is_act in rows:
            rh = 44 if sub else 34
            r_rect = pygame.Rect(14, y_cur, w - 28, rh)
            pygame.draw.rect(card, (38, 42, 52, 222) if is_act else (22, 28, 38, 205), r_rect, border_radius=7)
            if is_act:
                self._draw_sheen(card, r_rect, t_sec, alpha=42)
            pygame.draw.rect(card, (242, 208, 138, 200) if is_act else (110, 124, 146, 75), r_rect, width=1, border_radius=7)
            if sub:
                t1 = self.fonts["item"].render(title, True, (240, 238, 230))
                t2 = self.fonts["row_s"].render(sub, True, (176, 186, 200))
                card.blit(t1, t1.get_rect(midleft=(26, y_cur + 14)))
                card.blit(t2, t2.get_rect(midleft=(26, y_cur + 32)))
            else:
                t1 = self.fonts["item"].render(title, True, (216, 220, 228))
                card.blit(t1, t1.get_rect(midleft=(26, y_cur + rh // 2)))
            if icon_n:
                self._draw_finger_icon(card, w - 32, y_cur + rh // 2, icon_n, active=(is_act and not waiting))
            y_cur += rh + 8

        pygame.draw.line(card, (238, 208, 148, 70), (14, 278), (w - 14, 278), 1)
        mini_label = "Đưa tay vào giữa" if (not waiting and lane) else status if status else "Webcam"
        self._draw_webcam_box(card, pygame.Rect(14, 286, 128, 88), camera, waiting, lane, mini_label, t_sec)

        c_hdr = self.fonts["row_s"].render("Cử chỉ đang nhận", True, (178, 188, 204))
        c_pose = self.fonts["badge"].render(status if status else "Đang chờ tay…", True, (248, 226, 168))
        c_hint = self.fonts["row_s"].render("Giữ giữa khung để chọn", True, (214, 212, 204))
        card.blit(c_hdr, c_hdr.get_rect(midleft=(152, 300)))
        card.blit(c_pose, c_pose.get_rect(midleft=(152, 321)))
        card.blit(c_hint, c_hint.get_rect(midleft=(152, 341)))

        bar = pygame.Rect(152, 358, w - 168, 10)
        pygame.draw.rect(card, (32, 38, 50, 235), bar, border_radius=5)
        if confirmation > 0.01:
            fw = max(8, round(bar.w * min(1.0, confirmation)))
            col = (118, 235, 174) if confirmation > 0.96 else (240, 202, 122)
            pygame.draw.rect(card, col, (bar.x, bar.y, fw, bar.h), border_radius=5)

    def draw(self, target_frame, game_time, *, menu_stage="main", stage_blend=1.0,
             checkpoint=None, camera=None, status="", waiting=False,
             confirmation=0.0, lane=0, difficulty=1, pose=""):
        if self._bg_surface is not None:
            target_frame.blit(self._bg_surface, (0, 0))
        else:
            target_frame.fill((20, 24, 30))

        self.vfx.draw(target_frame, game_time)
        target_frame.blit(self._header_layer, (MENU_X, 20))

        card_y = 110
        if menu_stage == "gesture_guide":
            self._draw_step1_card(self._card_alpha_surf, camera, status, waiting, confirmation, lane, pose, game_time)
            target_frame.blit(self._card_alpha_surf, (MENU_X, card_y))
        else:
            self._draw_step2_card(self._card_alpha_surf, checkpoint, camera, status, waiting, confirmation, lane, difficulty, pose, game_time)
            if stage_blend < 0.99:
                u = max(0.0, min(1.0, stage_blend))
                dy = round((1.0 - u) * 14)
                self._card_alpha_surf.set_alpha(round(255 * u))
                target_frame.blit(self._card_alpha_surf, (MENU_X, card_y + dy))
                self._card_alpha_surf.set_alpha(255)
            else:
                target_frame.blit(self._card_alpha_surf, (MENU_X, card_y))


class LoadingIntroPlayer:
    """Draws the opening video while the game soundtrack continues."""

    def __init__(self):
        self.video_path = ROOT / "assets" / "menu" / "tam_giang_loading_intro.mp4"
        self._cap = None
        self._fps = 30.0
        self._total = 315
        self._elapsed = 0.0
        self._last_idx = -1
        self._surf = None
        self.done = True
        self._font = _load_font(13, True)

        if self.video_path.is_file():
            cap = cv2.VideoCapture(str(self.video_path))
            if cap.isOpened():
                self._cap = cap
                self._fps = max(1.0, float(cap.get(cv2.CAP_PROP_FPS) or 30.0))
                self._total = max(1, int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 315))
                self.done = False
            else:
                cap.release()

    def skip(self):
        self.done = True
        self.close()

    def close(self):
        if self._cap is not None:
            self._cap.release()
            self._cap = None

    def step_and_draw(self, target_frame, dt, skip_prog=0.0):
        if self.done or self._cap is None:
            return
        self._elapsed += dt
        target_idx = int(self._elapsed * self._fps)
        if target_idx >= self._total - 1:
            self.skip()
            return
        while self._last_idx < target_idx:
            ok, bgr = self._cap.read()
            self._last_idx += 1
            if not ok:
                self.skip()
                return
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            surf = pygame.image.frombuffer(rgb.tobytes(), (bgr.shape[1], bgr.shape[0]), "RGB")
            if surf.get_size() != SIZE:
                surf = pygame.transform.smoothscale(surf, SIZE)
            self._surf = surf
        if self._surf is not None:
            target_frame.blit(self._surf, (0, 0))
        # Subtle loading pill + skip hint at bottom-right
        if self._elapsed >= 0.6:
            pill = pygame.Surface((228, 30), pygame.SRCALPHA)
            pygame.draw.rect(pill, (10, 14, 22, 165), (0, 0, 228, 30), border_radius=8)
            pygame.draw.rect(pill, (238, 208, 148, 95), (0, 0, 228, 30), width=1, border_radius=8)
            lbl = self._font.render("Space / Giữ 1 ngón · Bỏ qua", True, (236, 226, 202))
            pill.blit(lbl, lbl.get_rect(center=(114, 15)))
            if skip_prog > 0.02:
                pygame.draw.rect(pill, (240, 202, 122), (8, 25, round(212 * min(1.0, skip_prog)), 3), border_radius=2)
            target_frame.blit(pill, (SIZE[0] - 246, SIZE[1] - 44))


class SplashLoadingScreen:
    """Sunlit landscape + 6-layer live VFX loading screen (Stage 0) with bottom progress bar."""

    def __init__(self, vfx=None):
        candidates = (
            ROOT / "assets" / "menu" / "tam_giang_scenery_bg.jpg",
            ROOT / "Poster_Tam_Giang_Hung_Phong_Phong_Canh_Mat_Troi.jpg",
            ROOT / "assets" / "menu" / "tam_giang_splash.jpg",
        )
        self.bg = None
        self._bg_rgb = None
        for p in candidates:
            if p.is_file():
                raw = cv2.imread(str(p))
                if raw is not None:
                    self._bg_rgb = cv2.cvtColor(cv2.resize(raw, SIZE, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
                    self.bg = pygame.image.frombuffer(self._bg_rgb.tobytes(), SIZE, "RGB").convert()
                else:
                    self.bg = pygame.transform.smoothscale(pygame.image.load(str(p)).convert(), SIZE)
                break
        self.vfx = vfx if vfx is not None else WuxiaVFXOverlay()

        fonts_dir = Path(pygame.font.match_font("arial") or "").parent
        serif = fonts_dir / "palab.ttf"
        if not serif.is_file():
            serif = fonts_dir / "timesbd.ttf"
        self.f_title = pygame.font.Font(str(serif), 36) if serif.is_file() else _load_font(34, True)
        self.f_sub = _load_font(12, True)
        self.f_seal = _load_font(13, True)
        self.f_status = _load_font(14, False)
        self.f_pct = _load_font(13, True)
        self.f_hint = _load_font(12, False)

        # Pre-render metallic gold-gradient title + warm drop shadow once
        self._title_shadow, self._title_gold, self._title_size = self._build_gold_title("TAM GIANG HÙNG PHONG")

        # Smooth dark bottom gradient scrim keeping horse, lantern, sun, and water unobstructed
        self.scrim = pygame.Surface((SIZE[0], 184), pygame.SRCALPHA)
        for row in range(184):
            a = round(224 * ((row / 183.0) ** 1.42))
            pygame.draw.line(self.scrim, (7, 10, 15, a), (0, row), (SIZE[0], row))

        # Horizontal fading antique-gold hairline rule separating artwork and loading HUD
        self._hairline = pygame.Surface((SIZE[0] - 96, 1), pygame.SRCALPHA)
        hw = SIZE[0] - 96
        xs = np.linspace(0.0, 1.0, hw, dtype=np.float32)
        env = np.clip(1.0 - np.abs(xs - 0.35) * 1.4, 0.0, 1.0) ** 1.2
        arr_rgb = pygame.surfarray.pixels3d(self._hairline)
        arr_a = pygame.surfarray.pixels_alpha(self._hairline)
        arr_rgb[:, 0, :] = (242, 206, 128)
        arr_a[:, 0] = np.clip(env * 125.0, 0, 255).astype(np.uint8)
        del arr_rgb, arr_a

    def _build_gold_title(self, text):
        raw_fg = self.f_title.render(text, True, (255, 255, 255)).convert_alpha()
        tw, th = raw_fg.get_size()
        grad = pygame.Surface((tw, th), pygame.SRCALPHA)
        alpha_src = pygame.surfarray.array_alpha(raw_fg)  # (tw, th)
        ys = np.linspace(0.0, 1.0, th, dtype=np.float32)[None, :, None]
        # Top champagne-gold -> mid rich antique gold -> lower warm bronze
        top_c = np.array((255, 246, 214), dtype=np.float32)
        mid_c = np.array((246, 208, 122), dtype=np.float32)
        bot_c = np.array((204, 152, 72), dtype=np.float32)
        upper = (1.0 - ys * 2.0) * top_c + (ys * 2.0) * mid_c
        lower = (2.0 - ys * 2.0) * mid_c + (ys * 2.0 - 1.0) * bot_c
        col = np.where(ys <= 0.5, upper, lower)
        rgb_out = np.broadcast_to(col, (tw, th, 3)).astype(np.uint8).copy()
        arr_rgb = pygame.surfarray.pixels3d(grad)
        arr_a = pygame.surfarray.pixels_alpha(grad)
        arr_rgb[:] = rgb_out
        arr_a[:] = alpha_src
        del arr_rgb, arr_a
        shadow = self.f_title.render(text, True, (7, 9, 13))
        return shadow, grad, (tw, th)

    def draw(self, target_frame, progress=0.0, message="Đang khởi tạo giang hồ…", fade_alpha=0, t_sec=0.0):
        u_zoom = max(0.0, min(1.0, t_sec / 4.2))
        smooth_u = u_zoom * u_zoom * (3.0 - 2.0 * u_zoom)
        zoom = 1.0 + 0.032 * smooth_u
        zc = (730.0, 310.0)

        if self._bg_rgb is not None and zoom > 1.0002:
            m = cv2.getRotationMatrix2D(zc, 0.0, zoom)
            warped = cv2.warpAffine(self._bg_rgb, m, SIZE, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            bg_surf = pygame.image.frombuffer(warped.tobytes(), SIZE, "RGB")
            target_frame.blit(bg_surf, (0, 0))
        elif self.bg is not None:
            target_frame.blit(self.bg, (0, 0))
        else:
            target_frame.fill((12, 15, 22))

        self.vfx.draw(target_frame, t_sec, zoom=zoom, zoom_center=zc, show_right_scrim=False)
        target_frame.blit(self.scrim, (0, SIZE[1] - 184))

        lx = 48
        tag = self.f_sub.render("HUYẾT LỘ TAM GIANG  ·  TRẦN BÁCH KHỞI HÀNH", True, (242, 214, 156))
        target_frame.blit(tag, (lx, SIZE[1] - 128))

        target_frame.blit(self._title_shadow, (lx + 2, SIZE[1] - 103))
        target_frame.blit(self._title_gold, (lx, SIZE[1] - 105))

        seal_x = lx + self._title_size[0] + 14
        seal_rect = pygame.Rect(seal_x, SIZE[1] - 99, 24, 24)
        pygame.draw.rect(target_frame, (176, 36, 28), seal_rect, border_radius=3)
        pygame.draw.rect(target_frame, (248, 222, 174), seal_rect, width=1, border_radius=3)
        seal_t = self.f_seal.render("Ấn", True, (254, 248, 236))
        target_frame.blit(seal_t, seal_t.get_rect(center=seal_rect.center))

        target_frame.blit(self._hairline, (lx, SIZE[1] - 66))

        # Subtle bottom-right skip hint when ready
        hint = self.f_hint.render("Space / Click · Vào nhanh", True, (186, 192, 204))
        target_frame.blit(hint, hint.get_rect(bottomright=(SIZE[0] - lx, SIZE[1] - 74)))

        # Bottom loading bar across width with luminous golden fill & glowing tip
        bx0, by0, bw, bh = lx, SIZE[1] - 42, SIZE[0] - lx * 2, 7
        st_s = self.f_status.render(message, True, (224, 222, 214))
        target_frame.blit(st_s, (bx0, by0 - 23))
        pct_s = self.f_pct.render(f"{max(0, min(100, round(progress * 100)))}%", True, (248, 220, 152))
        target_frame.blit(pct_s, pct_s.get_rect(topright=(bx0 + bw, by0 - 23)))

        pygame.draw.rect(target_frame, (28, 34, 46), (bx0, by0, bw, bh), border_radius=4)
        pygame.draw.rect(target_frame, (110, 122, 144), (bx0, by0, bw, bh), width=1, border_radius=4)
        p = max(0.0, min(1.0, progress))
        if p > 0.01:
            fw = max(8, round(bw * p))
            pygame.draw.rect(target_frame, (238, 194, 108), (bx0, by0, fw, bh), border_radius=4)
            pygame.draw.rect(target_frame, (255, 234, 178), (bx0, by0, fw, 2), border_radius=2)
            # Soft glowing leading spark at progress tip
            tip_x = bx0 + fw
            tip_glow = pygame.Surface((26, 21), pygame.SRCALPHA)
            pygame.draw.ellipse(tip_glow, (255, 224, 148, 95), (0, 0, 26, 21))
            pygame.draw.circle(tip_glow, (255, 248, 224, 210), (13, 10), 4)
            target_frame.blit(tip_glow, (tip_x - 13, by0 + bh // 2 - 10))

        if fade_alpha > 0:
            ov = pygame.Surface(SIZE, pygame.SRCALPHA)
            ov.fill((6, 7, 10, min(255, fade_alpha)))
            target_frame.blit(ov, (0, 0))
