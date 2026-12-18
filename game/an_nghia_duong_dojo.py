"""Playable interactive Võ Đường An Nghĩa Đường training dojo for Huyết Lộ Tam Giang.
Loads all backgrounds, props, contact shadows, VFX, and hand-painted character
animations directly from assets/incoming/an_nghia_duong/production_v2/manifest.json.

Run directly:
    python game/an_nghia_duong_dojo.py
Smoke test (headless):
    python game/an_nghia_duong_dojo.py --smoke-test
"""

import argparse
import json
import os
import sys
from pathlib import Path
import pygame

ROOT = Path(__file__).resolve().parents[1]
PROD_DIR = ROOT / "assets" / "incoming" / "an_nghia_duong" / "production_v2"
MANIFEST_PATH = PROD_DIR / "manifest.json"

SCREEN_W, SCREEN_H = 1280, 720
GROUND_Y = 618


def load_font(size):
    for name in ("segoeui", "tahoma", "arial"):
        p = pygame.font.match_font(name)
        if p:
            return pygame.font.Font(p, size)
    return pygame.font.SysFont(None, size)


class DojoAssets:
    def __init__(self, manifest):
        self.manifest = manifest
        bg_raw = pygame.image.load(str(PROD_DIR / manifest["background"])).convert()
        scale_h = SCREEN_H / bg_raw.get_height()
        self.world_w = int(round(bg_raw.get_width() * scale_h))
        self.bg = pygame.transform.smoothscale(bg_raw, (self.world_w, SCREEN_H))

        self.sequences = {}
        self.props = {}

        for grp, anims in manifest["characters"].items():
            for name, meta in anims.items():
                self.sequences[f"{grp}/{name}"] = self._load_seq(meta)

        for name, meta in manifest["props"].items():
            if "frames_dir" in meta:
                self.sequences[f"props/{name}"] = self._load_seq(meta)
            elif "file" in meta:
                self.props[name] = pygame.image.load(str(PROD_DIR / meta["file"])).convert_alpha()

        for name, meta in manifest["effects"].items():
            self.sequences[f"effects/{name}"] = self._load_seq(meta)

    def _load_seq(self, meta):
        d = PROD_DIR / meta["frames_dir"]
        frames = [
            pygame.image.load(str(d / f"frame_{i:02d}.png")).convert_alpha()
            for i in range(meta["frame_count"])
        ]
        return {
            "frames": frames,
            "durations": meta.get("durations_ms", [75] * len(frames)),
            "hit_frame": meta.get("hit_frame", -1),
            "loop": meta.get("loop", False),
            "anchor": tuple(meta.get("anchor", [256, 448])),
        }


class AnimPlayer:
    def __init__(self, assets, key):
        self.assets = assets
        self.key = key
        self.index = 0
        self.elapsed_ms = 0.0
        self.finished = False
        self.hit_triggered = False

    def play(self, key, restart=False):
        if key != self.key or restart:
            self.key = key
            self.index = 0
            self.elapsed_ms = 0.0
            self.finished = False
            self.hit_triggered = False

    def update(self, dt_ms):
        seq = self.assets.sequences[self.key]
        durs = seq["durations"]
        self.elapsed_ms += dt_ms
        while self.elapsed_ms >= durs[self.index]:
            self.elapsed_ms -= durs[self.index]
            if self.index + 1 < len(durs):
                self.index += 1
            elif seq["loop"]:
                self.index = 0
                self.hit_triggered = False
            else:
                self.finished = True
                break

        hit_f = seq["hit_frame"]
        just_hit = False
        if hit_f >= 0 and not self.hit_triggered and self.index >= hit_f:
            self.hit_triggered = True
            just_hit = True
        return just_hit

    def current_surface(self, scale=1.0, flip_x=False):
        seq = self.assets.sequences[self.key]
        surf = seq["frames"][self.index]
        if flip_x:
            surf = pygame.transform.flip(surf, True, False)
        if abs(scale - 1.0) > 1e-3:
            nw = max(1, int(round(surf.get_width() * scale)))
            nh = max(1, int(round(surf.get_height() * scale)))
            surf = pygame.transform.smoothscale(surf, (nw, nh))
        ax, ay = seq["anchor"]
        if flip_x:
            ax = seq["frames"][self.index].get_width() - ax
        return surf, int(round(ax * scale)), int(round(ay * scale))


def blit_anchored(screen, surf, x, y, ax, ay):
    screen.blit(surf, (int(round(x - ax)), int(round(y - ay))))


def blit_prop_scaled(screen, prop_surf, x, y, scale, flip_x=False):
    s = prop_surf
    if flip_x:
        s = pygame.transform.flip(s, True, False)
    if abs(scale - 1.0) > 1e-3:
        s = pygame.transform.smoothscale(s, (max(1, int(s.get_width() * scale)), max(1, int(s.get_height() * scale))))
    screen.blit(s, (int(round(x - s.get_width() / 2)), int(round(y - s.get_height()))))


class AnNghiaDojoGame:
    def __init__(self, headless=False):
        self.headless = headless
        with open(MANIFEST_PATH, encoding="utf-8") as f:
            manifest = json.load(f)
        self.assets = DojoAssets(manifest)
        self.sfx = None
        if not headless:
            try:
                sys.path.insert(0, str(ROOT))
                from game.sound_fx import SoundFX
                self.sfx = SoundFX()
            except Exception:
                self.sfx = None

        self.font_sm = load_font(16)
        self.font_md = load_font(20)
        self.font_lg = load_font(26)

        # Player state (Tran Bach)
        self.bach_x = 500.0
        self.bach_y = float(GROUND_Y)
        self.bach_facing = 1  # 1=right, -1=left
        self.armed = False
        self.attacking = False
        self.bach_anim = AnimPlayer(self.assets, "tran_bach/dung_thu_tay_khong")
        self.cam_x = 0.0
        self.shake_timer = 0.0

        # Punching bag & props
        self.bag_x = 655.0
        self.bag_stand_y = float(GROUND_Y - 6)
        self.bag_anim = AnimPlayer(self.assets, "props/bao_tap_rung")
        self.bag_anim.index = 15
        self.bag_anim.finished = True
        self.flag_anim = AnimPlayer(self.assets, "props/co_vai")

        # Dang Ho autonomous cycle + quest dialogue
        self.dang_ho_x = 775.0
        self.dang_ho_anim = AnimPlayer(self.assets, "dang_ho/dung_quan_sat")
        self.dh_timer = 0.0
        self.dh_cycle = ["dung_quan_sat", "chi_vi_tri", "thi_pham_phat_quyen", "thi_pham_gat_don"]
        self.dh_idx = 0
        self.quest_open = False
        self.quest_accepted = False
        self.quest_step = 0
        self.quest_lines = (
            "Thầy Đặng Hổ: Bách, quan quân vừa chiếm chuyến lương của dân chài ở Đèo Thiên Lý.",
            "Thầy Đặng Hổ: Con cùng Hai Ngạnh và Lâm chuẩn bị lên đường đoạt lại lương cho bà con!",
            "Trần Bách: Đệ tử đã luyện xong quyền cước và kiếm pháp. Xin tuân lệnh thầy!",
        )

        # Disciples (4 autonomous disciples out of phase)
        self.disciples = [
            {"x": 1340.0, "y": GROUND_Y - 56, "scale": 0.58, "flip": False, "anim": AnimPlayer(self.assets, "mon_sinh/chuoi_quyen_can_ban"), "delay": 0.0},
            {"x": 1500.0, "y": GROUND_Y - 56, "scale": 0.58, "flip": True, "anim": AnimPlayer(self.assets, "mon_sinh/do_phan_quyen"), "delay": 0.4},
            {"x": 1750.0, "y": GROUND_Y - 24, "scale": 0.65, "flip": False, "anim": AnimPlayer(self.assets, "mon_sinh/chem_ngang_bo_kiem_thu_kiem"), "delay": 0.2},
            {"x": 1930.0, "y": GROUND_Y - 24, "scale": 0.65, "flip": True, "anim": AnimPlayer(self.assets, "mon_sinh/rut_kiem_dung_thu"), "delay": 0.7},
        ]
        for d in self.disciples:
            d["anim"].index = int(d["delay"] * 6) % len(self.assets.sequences[d["anim"].key]["frames"])

        # Horse + Stablehand
        self.horse_anim = AnimPlayer(self.assets, "props/cham_ngua_thuc_te")
        self.leaf_anim = AnimPlayer(self.assets, "effects/la_roi")

        # Active dust bursts: list of [AnimPlayer, x, y, scale]
        self.vfx_list = []
        self.walk_dust_cd = 0.0
        self.last_move_name = "Thủ thế"

    def play_sfx(self, name):
        if self.sfx is not None:
            try:
                self.sfx.play(name)
            except Exception:
                pass

    def spawn_dust(self, effect_name, x, y, scale=0.75):
        ap = AnimPlayer(self.assets, f"effects/{effect_name}")
        self.vfx_list.append([ap, x, y, scale])

    def trigger_move(self, seq_name, label, dust=None):
        self.attacking = True
        self.last_move_name = label
        self.bach_anim.play(f"tran_bach/{seq_name}", restart=True)
        if dust:
            self.spawn_dust(dust, self.bach_x, self.bach_y, 0.78)
        self.play_sfx("shoot" if "kiem" in seq_name or "phong" in seq_name else "fist_swing")

    def handle_key(self, key, mods=0):
        shift = bool(mods & pygame.KMOD_SHIFT)
        if key == pygame.K_e:
            if abs(self.bach_x - self.dang_ho_x) < 170:
                if not self.quest_open:
                    self.quest_open = True
                    self.quest_step = 0
                    self.dang_ho_anim.play("dang_ho/giao_nhiem_vu", restart=True)
                else:
                    self.quest_step += 1
                    if self.quest_step >= len(self.quest_lines):
                        self.quest_open = False
                        self.quest_accepted = True
                return

        if self.quest_open or self.attacking:
            return

        if key == pygame.K_r:
            self.armed = not self.armed
            if self.armed:
                self.trigger_move("rut_kiem", "Rút Kiếm")
            else:
                self.trigger_move("do_kiem_thu_kiem", "Thu Kiếm")
        elif key == pygame.K_j:
            if self.armed:
                self.trigger_move("chem_ngang", "Chém Ngang")
            else:
                self.trigger_move("jab_trai", "Jab Trái")
        elif key == pygame.K_k:
            if self.armed:
                self.trigger_move("bo_kiem", "Bổ Kiếm")
            else:
                self.trigger_move("cross_phai", "Cross Phải")
        elif key == pygame.K_u:
            if self.armed:
                self.trigger_move("hoi_phong", "Hồi Phong", dust="bui_xoay_tru")
            else:
                self.trigger_move("hook_trai", "Hook Trái")
        elif key == pygame.K_i:
            if self.armed:
                self.trigger_move("phi_than_bo_kiem", "Phi Thân Bổ Kiếm", dust="bui_tiep_dat")
            else:
                self.trigger_move("uppercut_phai", "Uppercut Phải")
        elif key == pygame.K_l:
            if shift:
                self.trigger_move("toan_phong_cuoc", "Toàn Phong Cước", dust="bui_xoay_tru")
            else:
                self.trigger_move("da_xoay", "Đá Xoay", dust="bui_xoay_tru")
        elif key == pygame.K_c:
            self.armed = False
            self.trigger_move("lien_hoan_quyen", "Liên Hoàn Quyền", dust="bui_xoay_tru")
        elif key == pygame.K_SPACE:
            if shift:
                self.trigger_move("dang_khong_cuoc", "Đằng Không Cước", dust="bui_tiep_dat")
            else:
                self.trigger_move("lon_vai", "Lộn Vai", dust="bui_tiep_dat")
        elif key == pygame.K_s:
            if shift:
                self.trigger_move("tao_dia_cuoc", "Tảo Địa Cước", dust="bui_xoay_tru")
            else:
                self.trigger_move("lach_tranh_don", "Lách Tránh Đòn")

    def update(self, dt_sec, keys_pressed=None):
        dt_ms = dt_sec * 1000.0
        self.shake_timer = max(0.0, self.shake_timer - dt_sec)
        self.walk_dust_cd = max(0.0, self.walk_dust_cd - dt_sec)

        # Player movement when not locked in attack/dialog
        moving = 0
        if keys_pressed is not None and not self.attacking and not self.quest_open:
            if keys_pressed[pygame.K_a] or keys_pressed[pygame.K_LEFT]:
                moving -= 1
            if keys_pressed[pygame.K_d] or keys_pressed[pygame.K_RIGHT]:
                moving += 1

        if moving != 0:
            self.bach_facing = moving
            self.bach_x = max(140.0, min(self.assets.world_w - 140.0, self.bach_x + moving * 240.0 * dt_sec))
            self.bach_anim.play("tran_bach/di_bo")
            if self.walk_dust_cd <= 0.0:
                self.spawn_dust("bui_buoc_chan", self.bach_x, self.bach_y, 0.55)
                self.walk_dust_cd = 0.28
        elif not self.attacking:
            idle_key = "tran_bach/chem_ngang" if False else ("tran_bach/rut_kiem" if False else "tran_bach/dung_thu_tay_khong")
            if self.armed:
                # Hold final guard frame of rut_kiem
                self.bach_anim.play("tran_bach/rut_kiem")
                self.bach_anim.index = len(self.assets.sequences["tran_bach/rut_kiem"]["frames"]) - 1
            else:
                self.bach_anim.play("tran_bach/dung_thu_tay_khong")

        just_hit = self.bach_anim.update(dt_ms)
        if self.attacking:
            # Subtle forward momentum on strikes/rolls
            if "lon_vai" in self.bach_anim.key or "phi_than" in self.bach_anim.key or "dang_khong" in self.bach_anim.key:
                self.bach_x = max(140.0, min(self.assets.world_w - 140.0, self.bach_x + self.bach_facing * 120.0 * dt_sec))
            if just_hit:
                # Check punching bag collision
                if abs((self.bach_x + self.bach_facing * 85.0) - self.bag_x) < 95.0:
                    self.bag_anim.play("props/bao_tap_rung", restart=True)
                    self.shake_timer = 0.14
                    self.spawn_dust("bui_xoay_tru", self.bag_x, self.bach_y, 0.65)
                    self.play_sfx("hit")
            if self.bach_anim.finished:
                self.attacking = False

        # Camera smoothly tracks Tran Bach
        target_cam = max(0.0, min(float(self.assets.world_w - SCREEN_W), self.bach_x - SCREEN_W * 0.42))
        self.cam_x += (target_cam - self.cam_x) * min(1.0, dt_sec * 6.5)

        # Update props & NPCs
        self.bag_anim.update(dt_ms)
        self.flag_anim.update(dt_ms)
        self.horse_anim.update(dt_ms)
        self.leaf_anim.update(dt_ms)

        self.dang_ho_anim.update(dt_ms)
        if not self.quest_open:
            self.dh_timer += dt_sec
            if self.dh_timer > 3.2 and (self.dang_ho_anim.finished or self.assets.sequences[self.dang_ho_anim.key]["loop"]):
                self.dh_timer = 0.0
                self.dh_idx = (self.dh_idx + 1) % len(self.dh_cycle)
                self.dang_ho_anim.play(f"dang_ho/{self.dh_cycle[self.dh_idx]}", restart=True)

        for d in self.disciples:
            d["anim"].update(dt_ms)
            if d["anim"].finished:
                d["anim"].play(d["anim"].key, restart=True)

        alive_vfx = []
        for item in self.vfx_list:
            item[0].update(dt_ms)
            if not item[0].finished:
                alive_vfx.append(item)
        self.vfx_list = alive_vfx

    def draw(self, screen):
        sx_shake = 4 if (self.shake_timer > 0 and int(self.shake_timer * 60) % 2 == 0) else 0
        cx = int(round(self.cam_x)) + sx_shake
        cx = max(0, min(self.assets.world_w - SCREEN_W, cx))
        screen.blit(self.assets.bg, (0, 0), (cx, 0, SCREEN_W, SCREEN_H))

        sh_person = self.assets.props["bong_tiep_xuc_nguoi"]
        sh_prop = self.assets.props["bong_tiep_xuc_vat"]
        sh_horse = self.assets.props["bong_tiep_xuc_ngua"]

        def world_to_screen(wx):
            return wx - cx

        # Static/animated props across the 3 zones
        # Left zone: Flag, Water Jar, Punching bag stand + bag
        flag_s, fax, fay = self.flag_anim.current_surface(0.62)
        blit_anchored(screen, flag_s, world_to_screen(175), GROUND_Y - 96, fax, fay)

        blit_prop_scaled(screen, self.assets.props["chum_nuoc"], world_to_screen(415), GROUND_Y - 68, 0.34)
        blit_prop_scaled(screen, self.assets.props["gao_nuoc"], world_to_screen(455), GROUND_Y - 65, 0.28)

        blit_prop_scaled(screen, sh_prop, world_to_screen(self.bag_x - 20), self.bag_stand_y + 18, 0.36)
        blit_prop_scaled(screen, self.assets.props["khung_bao_tap"], world_to_screen(self.bag_x - 24), self.bag_stand_y, 0.45)
        bag_s, bax, bay = self.bag_anim.current_surface(0.45)
        blit_anchored(screen, bag_s, world_to_screen(self.bag_x), self.bag_stand_y - 144, bax, bay)

        # Center/Right static props
        blit_prop_scaled(screen, self.assets.props["gia_binh_khi"], world_to_screen(1640), GROUND_Y - 72, 0.42)
        blit_prop_scaled(screen, self.assets.props["ban_go"], world_to_screen(2355), GROUND_Y - 68, 0.38)
        blit_prop_scaled(screen, self.assets.props["ghe_go"], world_to_screen(2445), GROUND_Y - 66, 0.36)

        # Right zone: Horse + Stablehand (hand-painted 4-frame sequence)
        blit_prop_scaled(screen, sh_horse, world_to_screen(2745), GROUND_Y - 64, 0.50)
        hs, hax, hay = self.horse_anim.current_surface(0.55)
        blit_anchored(screen, hs, world_to_screen(2745), GROUND_Y - 74, hax, hay)

        # Disciples (sorted back-to-front by Y)
        for d in self.disciples:
            sx = world_to_screen(d["x"])
            if -200 <= sx <= SCREEN_W + 200:
                sh_s = pygame.transform.smoothscale(sh_person, (int(512 * d["scale"]), int(512 * d["scale"])))
                blit_anchored(screen, sh_s, sx, d["y"], int(256 * d["scale"]), int(448 * d["scale"]))
                sp, ax, ay = d["anim"].current_surface(d["scale"], flip_x=d["flip"])
                blit_anchored(screen, sp, sx, d["y"], ax, ay)

        # Dang Ho
        dh_sx = world_to_screen(self.dang_ho_x)
        dh_flip = self.bach_x < self.dang_ho_x
        sh_dh = pygame.transform.smoothscale(sh_person, (int(512 * 0.72), int(512 * 0.72)))
        blit_anchored(screen, sh_dh, dh_sx, GROUND_Y - 4, int(256 * 0.72), int(448 * 0.72))
        dh_s, dh_ax, dh_ay = self.dang_ho_anim.current_surface(0.72, flip_x=dh_flip)
        blit_anchored(screen, dh_s, dh_sx, GROUND_Y - 4, dh_ax, dh_ay)

        # Tran Bach
        tb_sx = world_to_screen(self.bach_x)
        sh_tb = pygame.transform.smoothscale(sh_person, (int(512 * 0.72), int(512 * 0.72)))
        blit_anchored(screen, sh_tb, tb_sx, self.bach_y, int(256 * 0.72), int(448 * 0.72))
        tb_s, tb_ax, tb_ay = self.bach_anim.current_surface(0.72, flip_x=(self.bach_facing < 0))
        blit_anchored(screen, tb_s, tb_sx, self.bach_y, tb_ax, tb_ay)

        # Ground dust & falling leaves
        for ap, vx, vy, vsc in self.vfx_list:
            vs, vax, vay = ap.current_surface(vsc)
            blit_anchored(screen, vs, world_to_screen(vx), vy, vax, vay)
        lf_s, _, _ = self.leaf_anim.current_surface(1.0)
        screen.blit(lf_s, (160, 20))
        screen.blit(lf_s, (780, 40))

        # Minimalist HUD
        self._draw_hud(screen)

    def _draw_hud(self, screen):
        # Top-left status bar
        bar = pygame.Surface((530, 62), pygame.SRCALPHA)
        bar.fill((22, 20, 18, 178))
        pygame.draw.rect(bar, (186, 152, 92, 200), (0, 0, 530, 62), 1)
        screen.blit(bar, (16, 14))
        t1 = self.font_md.render("AN NGHĨA ĐƯỜNG — Trần Bách", True, (242, 232, 210))
        stance = "Kiếm Pháp" if self.armed else "Quyền Cước"
        q_txt = "Đã nhận lệnh Đèo Thiên Lý" if self.quest_accepted else "Gặp Thầy Đặng Hổ (nhấn E)"
        t2 = self.font_sm.render(f"Thế: {stance}  |  Chiêu: {self.last_move_name}  |  {q_txt}", True, (214, 198, 165))
        screen.blit(t1, (28, 20))
        screen.blit(t2, (28, 46))

        # Prompt near Dang Ho
        if not self.quest_open and abs(self.bach_x - self.dang_ho_x) < 170:
            p_box = pygame.Surface((290, 32), pygame.SRCALPHA)
            p_box.fill((20, 18, 16, 195))
            screen.blit(p_box, (SCREEN_W // 2 - 145, 92))
            pt = self.font_sm.render("[E] Thưa chuyện với Thầy Đặng Hổ", True, (248, 224, 148))
            screen.blit(pt, (SCREEN_W // 2 - pt.get_width() // 2, 98))

        # Quest dialogue box
        if self.quest_open:
            dlg = pygame.Surface((880, 112), pygame.SRCALPHA)
            dlg.fill((20, 18, 16, 222))
            pygame.draw.rect(dlg, (198, 162, 98, 230), (0, 0, 880, 112), 2)
            screen.blit(dlg, (200, 115))
            line = self.quest_lines[self.quest_step]
            lt = self.font_md.render(line, True, (245, 238, 220))
            ht = self.font_sm.render("Nhấn [E] để tiếp tục...", True, (198, 178, 134))
            screen.blit(lt, (224, 136))
            screen.blit(ht, (900, 194))

        # Bottom controls bar
        ctrl = pygame.Surface((1248, 36), pygame.SRCALPHA)
        ctrl.fill((20, 18, 16, 175))
        screen.blit(ctrl, (16, SCREEN_H - 46))
        c_txt = self.font_sm.render(
            "A/D: Đi  |  J/K: Đánh/Kiếm  |  U/I: Tuyệt chiêu  |  L / Shift+L: Đá xoay / Toàn phong  |  Space: Lộn vai  |  C: Liên hoàn  |  R: Rút/Thu kiếm  |  E: Nói chuyện",
            True, (232, 224, 206)
        )
        screen.blit(c_txt, (28, SCREEN_H - 38))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke-test", action="store_true", help="Run headless verification and save preview screenshot")
    args = parser.parse_args()

    if args.smoke_test:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
        pygame.init()
        screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
        game = AnNghiaDojoGame(headless=True)
        # Simulate walking toward bag, punching it, drawing sword, and walking right
        for step in range(90):
            if step == 10:
                game.handle_key(pygame.K_j)  # Jab punching bag
            if step == 32:
                game.handle_key(pygame.K_r)  # Draw sword
            if step == 46:
                game.handle_key(pygame.K_k)  # Overhead cleave
            if step == 68:
                game.handle_key(pygame.K_e)  # Talk to Dang Ho
            game.update(1.0 / 30.0)
        game.draw(screen)
        out_img = PROD_DIR / "previews" / "dojo_playable_verification.png"
        pygame.image.save(screen, str(out_img))
        pygame.quit()
        print(f"SMOKE TEST OK -> {out_img}")
        return

    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("Huyết Lộ Tam Giang — Võ Đường An Nghĩa Đường")
    clock = pygame.time.Clock()
    game = AnNghiaDojoGame(headless=False)

    running = True
    while running:
        dt = min(0.05, clock.tick(60) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                else:
                    game.handle_key(ev.key, ev.mod)
        keys = pygame.key.get_pressed()
        game.update(dt, keys)
        game.draw(screen)
        pygame.display.flip()

    pygame.quit()


if __name__ == "__main__":
    main()
