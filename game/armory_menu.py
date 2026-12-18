"""Redesigned Armory Wardrobe, Mode Selector & Dual-Cam Readiness Menu for Tam Giang Hung Phong."""

import math
from pathlib import Path

import numpy as np
import pygame

from game.campaign import DIFFICULTIES, GEAR
from game.campaign_data import SCENES
from game.wardrobe import BOOTS, COATS, HATS, PANTS, STEEL

SIZE = (1280, 720)
MODES = (
    ("story", "Cốt truyện", "5 màn · Từ An Nghĩa Đường đến phá Tam Giang"),
    ("training", "Tập luyện", "Mở khóa 100% chiêu thức · Sân tập tự do"),
    ("versus_1v1", "Đấu 1 vs 1", "2 người đấu đối kháng · Chia đôi webcam Trái | Phải"),
    ("versus_2v2", "Đấu 2 vs 2", "2 người + 2 sư huynh AI · Hỗn chiến chia đôi webcam"),
)


def _load_font(size, bold=True, serif=False):
    fonts_dir = Path(pygame.font.match_font("arial") or "").parent
    names = (
        ("palab.ttf", "timesbd.ttf", "seguisb.ttf") if serif
        else ("seguisb.ttf", "arialbd.ttf") if bold
        else ("segoeui.ttf", "arial.ttf")
    )
    for n in names:
        p = fonts_dir / n
        if p.is_file():
            return pygame.font.Font(str(p), size)
    return pygame.font.SysFont("arial", size, bold=bold)


def story_actions(checkpoint):
    """Primary launch action and optional alternate for the save in the armory."""
    if checkpoint is None:
        return "story_new", None
    if checkpoint.get("finale_completed") or "reward_rank" not in checkpoint:
        return "story_new", "story_resume"
    return "story_resume", "story_new"


class ArmoryMenuUI:
    """Interactive Dressing Room, Mode Selector & Dual/Split-Webcam Readiness Menu."""

    def __init__(self):
        self.mode_idx = 0           # 0:story, 1:training, 2:1v1, 3:2v2
        self.cam_control_mode = "2hand"  # '2hand' or '1hand' for 1P modes
        self.showcase_until = -1.0
        self.showcase_pose = "paint_light_2"
        self.hovered_key = None

        self.fonts = {
            "title": _load_font(24, True, serif=True),
            "sub": _load_font(11, True),
            "seal": _load_font(11, True),
            "tab": _load_font(14, True),
            "hdr": _load_font(13, True),
            "label": _load_font(15, True),
            "val": _load_font(15, True),
            "small": _load_font(12, False),
            "badge": _load_font(12, True),
            "cta": _load_font(19, True),
            "hint": _load_font(13, False),
        }

        rng = np.random.default_rng(77)
        self._motes = [
            (
                float(rng.uniform(40, 720)),
                float(rng.uniform(120, 640)),
                float(rng.uniform(6.0, 16.0)),
                float(rng.uniform(0.0, 6.28)),
                int(rng.integers(5, 10)),
            )
            for _ in range(18)
        ]
        self._bokeh = self._make_bokeh()
        self._title_gold, self._title_sh = self._make_gold_title("TAM GIANG HÙNG PHONG")
        self.hitboxes = {}

    @staticmethod
    def _make_bokeh():
        d = 20
        s = pygame.Surface((d, d), pygame.SRCALPHA)
        yy, xx = np.mgrid[0:d, 0:d].astype(np.float32) - 9.5
        r = np.hypot(xx, yy) / 10.0
        a = np.clip((1.0 - r), 0.0, 1.0) ** 2.1
        s.fill((255, 224, 150, 255))
        arr = pygame.surfarray.pixels_alpha(s)
        arr[:] = np.transpose((a * 210).astype(np.uint8), (1, 0))
        del arr
        return s

    def _make_gold_title(self, txt):
        base = self.fonts["title"].render(txt, True, (255, 255, 255)).convert_alpha()
        tw, th = base.get_size()
        grad = pygame.Surface((tw, th), pygame.SRCALPHA)
        alpha = pygame.surfarray.array_alpha(base)
        ys = np.linspace(0.0, 1.0, th, dtype=np.float32)[None, :, None]
        col = (1.0 - ys) * np.array((255, 244, 210)) + ys * np.array((214, 166, 86))
        rgb = np.broadcast_to(col, (tw, th, 3)).astype(np.uint8).copy()
        p_rgb = pygame.surfarray.pixels3d(grad)
        p_a = pygame.surfarray.pixels_alpha(grad)
        p_rgb[:] = rgb
        p_a[:] = alpha
        del p_rgb, p_a
        return grad, self.fonts["title"].render(txt, True, (8, 10, 14))

    @property
    def selected_mode(self):
        return MODES[self.mode_idx][0]

    @property
    def desired_cam_pipeline_mode(self):
        if self.selected_mode in ("versus_1v1", "versus_2v2"):
            return "split"
        return self.cam_control_mode

    def trigger_showcase(self, now_sec, game):
        self.showcase_until = now_sec + 0.72
        self.showcase_pose = "dao_guard" if game.uses_dao else "boxing_jab_2"

    def cycle_gear(self, game, delta, now_sec):
        attr, _, items = GEAR[game.gear_slot]
        val = (getattr(game, attr) + delta) % len(items)
        setattr(game, attr, val)
        self.trigger_showcase(now_sec, game)

    def handle_mouse(self, pos, click, game, checkpoint, now_sec):
        """Handle hover & clicks across mode tabs, wardrobe arrows, toggles, and start button. Returns action string or None."""
        self.hovered_key = None
        for key, rect in self.hitboxes.items():
            if rect.collidepoint(pos):
                self.hovered_key = key
                break
        if not click:
            return None

        for idx in range(len(MODES)):
            r = self.hitboxes.get(f"mode_{idx}")
            if r and r.collidepoint(pos):
                self.mode_idx = idx
                self.trigger_showcase(now_sec, game)
                return "ui_click"

        for i in range(len(GEAR)):
            rp = self.hitboxes.get(f"gear_prev_{i}")
            rn = self.hitboxes.get(f"gear_next_{i}")
            rr = self.hitboxes.get(f"gear_row_{i}")
            if rp and rp.collidepoint(pos):
                game.gear_slot = i
                self.cycle_gear(game, -1, now_sec)
                return "ui_tick"
            if rn and rn.collidepoint(pos):
                game.gear_slot = i
                self.cycle_gear(game, +1, now_sec)
                return "ui_tick"
            if rr and rr.collidepoint(pos):
                game.gear_slot = i
                return "ui_tick"

        rcam = self.hitboxes.get("cam_toggle")
        if rcam and rcam.collidepoint(pos) and self.selected_mode not in ("versus_1v1", "versus_2v2"):
            self.cam_control_mode = "1hand" if self.cam_control_mode == "2hand" else "2hand"
            return "ui_tick"

        rdiff = self.hitboxes.get("diff_toggle")
        if rdiff and rdiff.collidepoint(pos):
            game.difficulty = (game.difficulty + 1) % len(DIFFICULTIES)
            return "ui_tick"

        rnew = self.hitboxes.get("story_alternate")
        if rnew and rnew.collidepoint(pos) and checkpoint and self.selected_mode == "story":
            return f"launch:{story_actions(checkpoint)[1]}"

        rstart = self.hitboxes.get("start_btn")
        if rstart and rstart.collidepoint(pos):
            return f"launch:{self.selected_mode}"

        rquit = self.hitboxes.get("quit_btn")
        if rquit and rquit.collidepoint(pos):
            return "quit"

        return None

    def _draw_ornate_box(self, surf, rect, bg_rgba=(12, 15, 21, 214), border_col=(214, 178, 108, 130), radius=10):
        box = pygame.Surface((rect.w, rect.h), pygame.SRCALPHA)
        pygame.draw.rect(box, bg_rgba, (0, 0, rect.w, rect.h), border_radius=radius)
        pygame.draw.rect(box, border_col, (0, 0, rect.w, rect.h), width=1, border_radius=radius)
        # Brass corner flourishes
        c_col = (242, 206, 134, 185)
        ck = 10
        for cx, cy, sx, sy in ((4, 4, 1, 1), (rect.w - 5, 4, -1, 1), (4, rect.h - 5, 1, -1), (rect.w - 5, rect.h - 5, -1, -1)):
            pygame.draw.line(box, c_col, (cx, cy), (cx + ck * sx, cy), 2)
            pygame.draw.line(box, c_col, (cx, cy), (cx, cy + ck * sy), 2)
        surf.blit(box, rect.topleft)

    def _swatch_color(self, attr, idx):
        return {
            "outfit": COATS[idx % len(COATS)],
            "trousers": PANTS[idx % len(PANTS)],
            "shoes": BOOTS[idx % len(BOOTS)],
            "hat": HATS[idx % len(HATS)],
            "weapon": STEEL[idx % len(STEEL)],
        }[attr]

    def draw(self, view, game, target_frame, *, checkpoint=None, cam=None,
             confirmation=0.0, t_sec=0.0, mouse_pos=(0, 0)):
        self.hitboxes.clear()

        # 1. Backdrop: sunlit An Nghĩa Đường wooden pavilion + drifting warm dust motes
        target_frame.blit(view.prep_art, (0, 0))
        floor_vig = pygame.Surface(SIZE, pygame.SRCALPHA)
        pygame.draw.rect(floor_vig, (8, 10, 14, 75), (0, 0, SIZE[0], 96))
        pygame.draw.rect(floor_vig, (8, 10, 14, 115), (0, 610, SIZE[0], 110))
        target_frame.blit(floor_vig, (0, 0))

        for bx, by, rise, ph, sz in self._motes:
            dy = (t_sec * rise + ph * 16.0) % 95.0
            life = math.sin((dy / 95.0) * math.pi)
            mx = bx + math.sin(t_sec * 1.2 + ph) * 14.0
            my = by - dy
            a = round(140 * life)
            if a > 8:
                spr = pygame.transform.smoothscale(self._bokeh, (sz, sz))
                spr.set_alpha(a)
                target_frame.blit(spr, spr.get_rect(center=(round(mx), round(my))))

        # 2. Top Header + 4 Sleek Mode Tabs
        target_frame.blit(self._title_sh, (38, 22))
        target_frame.blit(self._title_gold, (36, 20))
        seal_x = 36 + self._title_gold.get_width() + 10
        seal_r = pygame.Rect(seal_x, 24, 20, 20)
        pygame.draw.rect(target_frame, (176, 38, 30), seal_r, border_radius=3)
        pygame.draw.rect(target_frame, (244, 214, 174), seal_r, width=1, border_radius=3)
        st = self.fonts["seal"].render("Ấn", True, (254, 248, 236))
        target_frame.blit(st, st.get_rect(center=seal_r.center))
        sub = self.fonts["sub"].render("VÕ ĐƯỜNG AN NGHĨA ĐƯỜNG  ·  PHÒNG TRANG BỊ & XUẤT CHIẾN", True, (238, 212, 154))
        target_frame.blit(sub, (36, 52))

        tab_w, tab_h, tab_gap = 166, 48, 10
        tab_x0, tab_y = 556, 20
        for idx, (m_key, m_title, _) in enumerate(MODES):
            tr = pygame.Rect(tab_x0 + idx * (tab_w + tab_gap), tab_y, tab_w, tab_h)
            self.hitboxes[f"mode_{idx}"] = tr
            sel = idx == self.mode_idx
            hov = self.hovered_key == f"mode_{idx}"
            bg = (52, 42, 26, 232) if sel else (24, 28, 36, 212) if hov else (14, 18, 24, 198)
            ec = (246, 212, 134, 245) if sel else (180, 162, 120, 145) if hov else (106, 118, 134, 95)
            self._draw_ornate_box(target_frame, tr, bg, ec, radius=8)
            if sel:
                pygame.draw.rect(target_frame, (248, 216, 140), (tr.x + 12, tr.y + 3, tr.w - 24, 3), border_radius=2)
            tt = self.fonts["tab"].render(m_title, True, (252, 234, 180) if sel else (228, 230, 234))
            target_frame.blit(tt, tt.get_rect(center=tr.center))

        # 3. Live Hero Showcase Stage (Left Half)
        saved_frame = view.frame
        view.frame = target_frame
        mode_key = self.selected_mode
        if mode_key in ("versus_1v1", "versus_2v2"):
            # Show P1 vs P2 matchup directly on the courtyard flagstones
            p1_pose = self.showcase_pose if t_sec < self.showcase_until else ("bac_guard" if game.uses_dao else "bac_ready")
            if mode_key == "versus_2v2":
                # Subtle background allies flanking P1 & P2 at balanced scale
                view.actor(f"school_lam_{int(t_sec * 2.5) % 12}", 135, 590, 275, 1, (218, 234, 248))
                view.actor(f"school_master_{int(t_sec * 2.2) % 12}", 595, 590, 275, -1, (244, 222, 218))
            view.actor(view.equipped_pose(game, p1_pose), 258, 620 + 2 * math.sin(t_sec * 2.2), 455, 1, (252, 248, 240))
            # Opponent in crimson-toned sparring stance
            p2_pose = f"school_hai_{int(t_sec * 3.0) % 12}"
            view.actor(p2_pose, 492, 620 + 2 * math.sin(t_sec * 2.2 + 1.0), 315, -1, (252, 224, 220))
        else:
            hero_pose = self.showcase_pose if t_sec < self.showcase_until else ("bac_guard" if game.uses_dao else "bac_ready")
            view.actor(view.equipped_pose(game, hero_pose), 355, 626 + 2 * math.sin(t_sec * 2.0), 500, 1, (252, 248, 240))
        view.frame = saved_frame

        # Mode description ribbon cleanly anchored below the character showcase (x=36..706, y=622..694)
        ribbon = pygame.Rect(36, 622, 672, 72)
        self._draw_ornate_box(target_frame, ribbon, (11, 14, 20, 208), (214, 178, 108, 105), radius=9)
        m_name, m_desc = MODES[self.mode_idx][1], MODES[self.mode_idx][2]
        rt1 = self.fonts["hdr"].render(f"CHẾ ĐỘ: {m_name.upper()}", True, (248, 218, 146))
        target_frame.blit(rt1, (54, 634))
        if mode_key == "training":
            rt2 = self.fonts["small"].render("Tập tự do: Jab · Cross · Hook · Uppercut · Đá xoay · Bật nhảy · Lộn vai · 5 Kiếm Thức · Liên Hoàn Cước", True, (220, 224, 230))
        elif mode_key in ("versus_1v1", "versus_2v2"):
            extra = " + Mỗi phe 1 sư huynh AI hỗ trợ" if mode_key == "versus_2v2" else ""
            rt2 = self.fonts["small"].render(f"Webcam tự chia đôi Trái (P1) | Phải (P2){extra} · Có thể đánh bằng phím (A/D/J/K/L & Mũi tên/1/2/3)", True, (220, 224, 230))
        else:
            cp_desc = f"Bản lưu tại {SCENES[checkpoint['scene']].name}" if checkpoint else "Bắt đầu ở võ đường"
            rt2 = self.fonts["small"].render(f"{m_desc}  ·  {cp_desc}", True, (220, 224, 230))
        target_frame.blit(rt2, (54, 660))

        # 4. Right Interactive Wardrobe, Webcam & Ready Dock (x=736..1248, y=84..694)
        dock = pygame.Rect(736, 84, 512, 610)
        self._draw_ornate_box(target_frame, dock, (12, 16, 24, 222), (222, 186, 118, 128), radius=11)

        wh = self.fonts["hdr"].render("TỦ ĐỒ VÕ KHỐ  ·  THAY TRANG BỊ TRỰC TIẾP", True, (244, 216, 152))
        target_frame.blit(wh, (756, 98))

        # 5 compact wardrobe gear slots
        for i, (attr, label, items) in enumerate(GEAR):
            ry = 122 + i * 44
            rr = pygame.Rect(754, ry, 476, 38)
            self.hitboxes[f"gear_row_{i}"] = rr
            active = i == game.gear_slot
            hov = self.hovered_key == f"gear_row_{i}"
            row_col = (56, 46, 30, 225) if active else (30, 35, 44, 210) if hov else (20, 25, 34, 195)
            pygame.draw.rect(target_frame, row_col, rr, border_radius=7)
            pygame.draw.rect(target_frame, (244, 208, 134) if active else (96, 110, 128), rr, width=1, border_radius=7)

            icon = view.gear_icons[i]
            target_frame.blit(icon, icon.get_rect(center=(776, ry + 19)))
            tl = self.fonts["label"].render(label, True, (248, 228, 178) if active else (228, 230, 236))
            target_frame.blit(tl, tl.get_rect(midleft=(800, ry + 19)))

            cur_idx = getattr(game, attr)
            pygame.draw.circle(target_frame, self._swatch_color(attr, cur_idx), (904, ry + 19), 7)
            pygame.draw.circle(target_frame, (220, 216, 204), (904, ry + 19), 7, 1)

            # < Value > selector
            rp = pygame.Rect(928, ry + 6, 28, 26)
            rn = pygame.Rect(1194, ry + 6, 28, 26)
            self.hitboxes[f"gear_prev_{i}"] = rp
            self.hitboxes[f"gear_next_{i}"] = rn
            for btn, ch, k_btn in ((rp, "<", f"gear_prev_{i}"), (rn, ">", f"gear_next_{i}")):
                bhov = self.hovered_key == k_btn
                pygame.draw.rect(target_frame, (74, 62, 40) if bhov else (34, 40, 50), btn, border_radius=5)
                pygame.draw.rect(target_frame, (216, 186, 124) if bhov else (112, 126, 144), btn, width=1, border_radius=5)
                bt = self.fonts["badge"].render(ch, True, (248, 232, 186))
                target_frame.blit(bt, bt.get_rect(center=btn.center))

            tv = self.fonts["val"].render(items[cur_idx], True, (252, 232, 176) if active else (238, 236, 228))
            target_frame.blit(tv, tv.get_rect(center=(1075, ry + 19)))

        # Control mode pill & Difficulty pill (y=350..388)
        rcam = pygame.Rect(754, 348, 256, 36)
        rdiff = pygame.Rect(1020, 348, 210, 36)
        self.hitboxes["cam_toggle"] = rcam
        self.hitboxes["diff_toggle"] = rdiff
        is_2p = mode_key in ("versus_1v1", "versus_2v2")

        cam_lbl = "Cam: Chia đôi P1 | P2" if is_2p else ("Tay cầm: 2 Tay Kết Hợp" if self.cam_control_mode == "2hand" else "Tay cầm: 1 Tay Cơ Bản")
        pygame.draw.rect(target_frame, (36, 52, 62) if (is_2p or self.cam_control_mode == "2hand") else (28, 34, 44), rcam, border_radius=7)
        pygame.draw.rect(target_frame, (124, 218, 234) if self.hovered_key == "cam_toggle" else (114, 152, 172), rcam, width=1, border_radius=7)
        ct = self.fonts["badge"].render(cam_lbl, True, (232, 246, 252))
        target_frame.blit(ct, ct.get_rect(center=rcam.center))

        diff_lbl = f"Độ khó: {DIFFICULTIES[game.difficulty]}"
        pygame.draw.rect(target_frame, (44, 38, 30), rdiff, border_radius=7)
        pygame.draw.rect(target_frame, (242, 208, 138) if self.hovered_key == "diff_toggle" else (154, 134, 96), rdiff, width=1, border_radius=7)
        dt_s = self.fonts["badge"].render(diff_lbl, True, (248, 230, 184))
        target_frame.blit(dt_s, dt_s.get_rect(center=rdiff.center))

        # Live Webcam Readiness Panel (y=394..544)
        cam_panel = pygame.Rect(754, 394, 476, 152)
        pygame.draw.rect(target_frame, (14, 18, 26), cam_panel, border_radius=8)
        pygame.draw.rect(target_frame, (108, 124, 146), cam_panel, width=1, border_radius=8)

        cam_box = pygame.Rect(764, 404, 234, 132)
        pygame.draw.rect(target_frame, (20, 26, 38), cam_box, border_radius=6)
        cam_ok = cam is not None and not cam.failures and cam.frame is not None
        if cam_ok:
            scaled_cam = pygame.transform.smoothscale(cam.frame, (cam_box.w, cam_box.h))
            target_frame.blit(scaled_cam, cam_box)
        else:
            wt = self.fonts["small"].render("Đang kết nối webcam…", True, (186, 198, 214))
            target_frame.blit(wt, wt.get_rect(center=cam_box.center))
        pygame.draw.rect(target_frame, (124, 224, 178) if cam_ok else (130, 144, 164), cam_box, width=1, border_radius=6)

        # Readiness status badges next to camera
        sx0 = 1012
        sh = self.fonts["hdr"].render("KIỂM TRA SẴN SÀNG", True, (242, 216, 154))
        target_frame.blit(sh, (sx0, 406))

        if is_2p:
            p1_ok = cam_ok and cam.p1.tracking
            p2_ok = cam_ok and cam.p2.tracking
            badges = (
                ("P1 (Nửa trái)", cam.p1.status if cam_ok else "Chờ tay / Phím", p1_ok, (126, 218, 246)),
                ("P2 (Nửa phải)", cam.p2.status if cam_ok else "Chờ tay / Phím", p2_ok, (246, 164, 144)),
            )
        elif self.cam_control_mode == "2hand":
            l_ok = cam_ok and cam.left.tracking
            r_ok = cam_ok and cam.right.tracking
            badges = (
                ("Tay Trái (Di chuyển)", cam.left.status if cam_ok else "Giơ tay trái", l_ok, (126, 218, 246)),
                ("Tay Phải (Chiêu thức)", cam.right.status if cam_ok else "Giơ tay phải", r_ok, (248, 218, 138)),
            )
        else:
            s_ok = cam_ok and cam.single.tracking
            badges = (
                ("1 Tay Chính", cam.single.status if cam_ok else "Đưa tay vào khung", s_ok, (130, 232, 180)),
                ("Phím tắt", "Click / Enter / Space", True, (198, 206, 218)),
            )

        for bi, (b_head, b_val, b_ready, b_col) in enumerate(badges):
            by = 432 + bi * 50
            br = pygame.Rect(sx0, by, 208, 42)
            pygame.draw.rect(target_frame, (24, 34, 44) if b_ready else (20, 24, 32), br, border_radius=6)
            pygame.draw.rect(target_frame, b_col if b_ready else (88, 100, 118), br, width=1, border_radius=6)
            pygame.draw.circle(target_frame, b_col if b_ready else (112, 120, 136), (sx0 + 12, by + 13), 4)
            t_bh = self.fonts["badge"].render(b_head, True, (238, 242, 246))
            t_bv = self.fonts["small"].render(b_val, True, b_col if b_ready else (172, 180, 194))
            target_frame.blit(t_bh, (sx0 + 22, by + 5))
            target_frame.blit(t_bv, (sx0 + 22, by + 22))

        # Prominent Gold Launch Button ("KHỞI ĐỘNG · VÀO TRẬN") at y=558..630
        start_btn = pygame.Rect(754, 558, 476, 68)
        self.hitboxes["start_btn"] = start_btn
        s_hov = self.hovered_key == "start_btn"
        pygame.draw.rect(target_frame, (86, 64, 32) if s_hov else (62, 48, 26), start_btn, border_radius=9)
        pygame.draw.rect(target_frame, (252, 222, 148), start_btn, width=2, border_radius=9)
        cta_map = {
            "story": f"TIẾP TỤC · {SCENES[checkpoint['scene']].name.upper()}" if story_actions(checkpoint)[0] == "story_resume" else "BẮT ĐẦU MÀN 1 · AN NGHĨA ĐƯỜNG",
            "training": "KHỞI ĐỘNG · VÀO SÂN TẬP TỰ DO",
            "versus_1v1": "KHỞI ĐỘNG · ĐẤU 1 VS 1",
            "versus_2v2": "KHỞI ĐỘNG · KHAI CHIẾN 2 VS 2",
        }
        cta_txt = cta_map[mode_key]
        ct_main = self.fonts["cta"].render(cta_txt, True, (255, 240, 196))
        target_frame.blit(ct_main, ct_main.get_rect(center=(start_btn.centerx, start_btn.y + 24)))
        sub_cta = "Bấm để vào ngay  ·  Hoặc giữ 1 ngón ở giữa khung webcam"
        sc_t = self.fonts["small"].render(sub_cta, True, (226, 214, 188))
        target_frame.blit(sc_t, sc_t.get_rect(center=(start_btn.centerx, start_btn.y + 46)))
        if confirmation > 0.02:
            fw = max(8, round((start_btn.w - 16) * min(1.0, confirmation)))
            pygame.draw.rect(target_frame, (252, 222, 136), (start_btn.x + 8, start_btn.bottom - 7, fw, 4), border_radius=2)

        # Bottom utility links: [Chơi lại từ đầu] (when checkpoint in story) + [Thoát game]
        if checkpoint and mode_key == "story":
            rnew = pygame.Rect(754, 638, 226, 38)
            self.hitboxes["story_alternate"] = rnew
            pygame.draw.rect(target_frame, (24, 28, 36), rnew, border_radius=7)
            pygame.draw.rect(target_frame, (155, 139, 110), rnew, width=1, border_radius=7)
            label = "Tiếp tục bản lưu" if story_actions(checkpoint)[1] == "story_resume" else "Chơi lại từ màn 1"
            nt = self.fonts["badge"].render(f"{label} · Giữ tay xòe", True, (236, 218, 180))
            target_frame.blit(nt, nt.get_rect(center=rnew.center))

        rquit = pygame.Rect(1010 if (checkpoint and mode_key == "story") else 754, 638, 220 if (checkpoint and mode_key == "story") else 476, 38)
        self.hitboxes["quit_btn"] = rquit
        pygame.draw.rect(target_frame, (36, 24, 26) if self.hovered_key == "quit_btn" else (22, 25, 32), rquit, border_radius=7)
        pygame.draw.rect(target_frame, (176, 108, 108) if self.hovered_key == "quit_btn" else (88, 96, 112), rquit, width=1, border_radius=7)
        qt = self.fonts["badge"].render("Thoát game (Esc)", True, (226, 214, 214))
        target_frame.blit(qt, qt.get_rect(center=rquit.center))
