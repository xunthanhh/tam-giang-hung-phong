"""Local 1v1 and 2v2 (with AI allies) Versus Arena driven by split-webcam or keyboard controls."""

from dataclasses import dataclass, field
import math
import random

import pygame

from game.campaign import Input

ARENA_LEFT = 120.0
ARENA_RIGHT = 1160.0
FLOOR_Y = 582.0
GOLD = (244, 214, 146)
IVORY = (248, 244, 232)
P1_COL = (118, 214, 246)
P2_COL = (246, 134, 120)

# Pre-defined attack specs per style (100% consistent character rigs; zero morphing)
ATTACKS = {
    "bach_light":  {"dur": 0.44, "hit": 0.19, "dmg": 15, "reach": 118, "cost": 10, "push": 26, "pose": "school_cut", "frames": 12},
    "bach_heavy":  {"dur": 0.56, "hit": 0.27, "dmg": 25, "reach": 128, "cost": 20, "push": 42, "pose": "school_chop", "frames": 12},
    "bach_jab":    {"dur": 0.36, "hit": 0.14, "dmg": 12, "reach": 96,  "cost": 8,  "push": 18, "pose": "school_jab", "frames": 12},
    "bach_hook":   {"dur": 0.48, "hit": 0.23, "dmg": 22, "reach": 102, "cost": 18, "push": 34, "pose": "school_hook", "frames": 12},
    "bach_spin":   {"dur": 0.68, "hit": 0.36, "dmg": 28, "reach": 124, "cost": 26, "push": 52, "pose": "kungfu_back_kick", "frames": 24},
    "hai_light":   {"dur": 0.42, "hit": 0.18, "dmg": 14, "reach": 114, "cost": 10, "push": 24, "pose": "veteran_hai_blade", "frames": 8},
    "hai_heavy":   {"dur": 0.54, "hit": 0.26, "dmg": 24, "reach": 122, "cost": 20, "push": 40, "pose": "veteran_hai_blade", "frames": 8},
    "hai_jab":     {"dur": 0.38, "hit": 0.16, "dmg": 13, "reach": 98,  "cost": 8,  "push": 20, "pose": "veteran_hai_kick", "frames": 8},
    "hai_hook":    {"dur": 0.46, "hit": 0.22, "dmg": 21, "reach": 104, "cost": 17, "push": 32, "pose": "veteran_hai_kick", "frames": 8},
    "hai_spin":    {"dur": 0.56, "hit": 0.28, "dmg": 26, "reach": 118, "cost": 24, "push": 46, "pose": "veteran_hai_kick", "frames": 8},
    "lam_light":   {"dur": 0.42, "hit": 0.18, "dmg": 14, "reach": 114, "cost": 10, "push": 24, "pose": "veteran_lam_blade", "frames": 8},
    "lam_heavy":   {"dur": 0.54, "hit": 0.26, "dmg": 24, "reach": 122, "cost": 20, "push": 40, "pose": "veteran_lam_blade", "frames": 8},
    "lam_jab":     {"dur": 0.38, "hit": 0.16, "dmg": 13, "reach": 98,  "cost": 8,  "push": 20, "pose": "veteran_lam_kick", "frames": 8},
    "lam_hook":    {"dur": 0.46, "hit": 0.22, "dmg": 21, "reach": 104, "cost": 17, "push": 32, "pose": "veteran_lam_kick", "frames": 8},
    "lam_spin":    {"dur": 0.56, "hit": 0.28, "dmg": 26, "reach": 118, "cost": 24, "push": 46, "pose": "veteran_lam_kick", "frames": 8},
}


@dataclass
class Spark:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    color: tuple[int, int, int]
    size: int = 3


@dataclass
class FloatTag:
    x: float
    y: float
    text: str
    color: tuple[int, int, int]
    life: float = 0.75


@dataclass
class VersusFighter:
    name: str
    team: int              # 0=Blue(P1 side), 1=Red(P2 side)
    is_human: bool
    rig: str = "bach"        # 'bach' (dau troc Tran Bach), 'hai' (Hai Nganh), 'lam' (Lam)
    x: float = 340.0
    facing: int = 1
    height: int = 172
    depth: float = 0.0
    tint: tuple[int, int, int] = (250, 248, 244)
    idle_base: str = "school_cut_0"
    hp: int = 120
    max_hp: int = 120
    stamina: float = 100.0
    boxing: bool = False
    guarding: bool = False
    action: str = ""
    atk_key: str = ""
    act_time: float = 0.0
    act_hit_done: bool = False
    walk_cycle: float = 0.0
    vx: float = 0.0
    dodge_cd: float = 0.0
    hurt_time: float = 0.0
    ai_cd: float = 0.6
    combo_step: int = 0
    step_events: list[str] = field(default_factory=list)

    def reset_for_round(self, x, facing):
        self.x = x
        self.facing = facing
        self.hp = self.max_hp
        self.stamina = 100.0
        self.guarding = False
        self.action = ""
        self.atk_key = ""
        self.act_time = 0.0
        self.act_hit_done = False
        self.vx = 0.0
        self.dodge_cd = 0.0
        self.hurt_time = 0.0
        self.ai_cd = 0.45

    @property
    def alive(self):
        return self.hp > 0

    def pose_key(self, view, game, t_sec):
        """Return a 100% rig-consistent pose at fixed adult height so fighters never morph or pop."""
        r = self.rig
        if not self.alive:
            return "school_roll_5" if r == "bach" else f"veteran_sneak_{r}_4"
        if self.hurt_time > 0:
            return "school_roll_1" if r == "bach" else f"veteran_sneak_{r}_2"
        if self.action == "dodge":
            u = min(0.999, self.act_time / 0.46)
            if r == "bach":
                return f"school_roll_{int(u * 12)}"
            return f"veteran_sneak_{r}_{int(u * 8)}"
        if self.action == "attack" and self.atk_key:
            spec = ATTACKS[self.atk_key]
            u = min(0.999, self.act_time / max(0.05, spec["dur"]))
            return f"{spec['pose']}_{int(u * spec['frames'])}"
        if self.guarding:
            if r == "bach":
                return "school_jab_11" if self.boxing else "school_cut_3"
            return f"veteran_{r}_blade_2"
        if abs(self.vx) > 18.0:
            idx = int(self.walk_cycle * 1.6) % 12
            return f"school_walk_{idx}" if r == "bach" else f"veteran_{r}_walk_{idx}"
        if r == "bach":
            return "school_jab_0" if self.boxing else "school_cut_0"
        return f"veteran_{r}_kick_0" if self.boxing else f"veteran_{r}_blade_0"


class VersusArena:
    """Manages 1v1 and 2v2 matches (2 human players via split-cam/keys + AI allies)."""

    def __init__(self, team_size=1, difficulty=1):
        self.team_size = 2 if team_size == 2 else 1
        self.difficulty = difficulty
        self.time = 0.0
        self.round_num = 1
        self.scores = [0, 0]
        self.round_state = "intro"   # 'intro', 'fight', 'round_end', 'match_end'
        self.state_timer = 1.2
        self.winner_team = -1
        self.hit_stop = 0.0
        self.events = []
        self.sparks: list[Spark] = []
        self.tags: list[FloatTag] = []
        self.rng = random.Random(2026)

        self.fighters: list[VersusFighter] = [
            VersusFighter("Trần Bách (P1)", 0, True, "bach", 340.0, 1, 172, 0.0, (252, 248, 242)),
            VersusFighter("Sư Đệ Lâm (P2)", 1, True, "lam", 920.0, -1, 172, 0.0, (248, 232, 226)),
        ]
        if self.team_size == 2:
            self.fighters.append(
                VersusFighter("Sư Huynh Hai (AI 1)", 0, False, "hai", 190.0, 1, 170, -24.0, (240, 248, 246))
            )
            self.fighters.append(
                VersusFighter("Môn Sinh (AI 2)", 1, False, "bach", 1085.0, -1, 170, 22.0, (226, 228, 238))
            )
            self.fighters[2].hp = self.fighters[2].max_hp = 105
            self.fighters[3].hp = self.fighters[3].max_hp = 105

    @property
    def p1(self):
        return self.fighters[0]

    @property
    def p2(self):
        return self.fighters[1]

    def start_round(self):
        self.round_state = "intro"
        self.state_timer = 1.1
        starts = ((330.0, 1), (950.0, -1), (200.0, 1), (1080.0, -1))
        for f, (sx, sf) in zip(self.fighters, starts):
            f.reset_for_round(sx, sf)
        self.sparks.clear()
        self.tags.clear()

    def _spawn_sparks(self, x, y, color, count=10):
        for _ in range(count):
            ang = self.rng.uniform(0, math.tau)
            spd = self.rng.uniform(95, 290)
            self.sparks.append(Spark(x, y, math.cos(ang) * spd, math.sin(ang) * spd - 45, 0.28, 0.28, color, self.rng.randint(2, 4)))

    def _ai_command(self, fighter: VersusFighter, dt):
        fighter.ai_cd = max(0.0, fighter.ai_cd - dt)
        enemies = [o for o in self.fighters if o.team != fighter.team and o.alive]
        if not enemies:
            return Input()
        target = min(enemies, key=lambda o: abs(o.x - fighter.x))
        dist = target.x - fighter.x
        ad = abs(dist)
        face = 1 if dist >= 0 else -1

        # Block or dodge when enemy swings right in range
        if target.action == "attack" and ad < 135 and fighter.ai_cd <= 0.15:
            if fighter.stamina > 28 and self.rng.random() < 0.35 + 0.15 * self.difficulty:
                fighter.ai_cd = 0.55
                return Input(move=-face, dodge=True, face=face)
            return Input(guard=True, face=face)

        if ad > 106:
            return Input(move=face, face=face)
        if ad < 62:
            return Input(move=-face, face=face)

        if fighter.ai_cd <= 0.0:
            aggro = (0.72, 0.50, 0.34)[self.difficulty]
            fighter.ai_cd = aggro + self.rng.uniform(0.0, 0.28)
            roll = self.rng.random()
            if roll < 0.52:
                return Input(light=True, face=face)
            if roll < 0.88:
                return Input(heavy=True, face=face)
            return Input(guard=True, face=face)
        return Input(face=face)

    def _step_fighter(self, f: VersusFighter, cmd: Input, dt):
        if not f.alive:
            f.vx = 0.0
            return
        f.dodge_cd = max(0.0, f.dodge_cd - dt)
        f.stamina = min(100.0, f.stamina + (24.0 if not f.guarding else 9.0) * dt)

        if f.hurt_time > 0:
            f.hurt_time = max(0.0, f.hurt_time - dt)
            f.x = max(ARENA_LEFT, min(ARENA_RIGHT, f.x + f.vx * dt))
            f.vx *= math.exp(-dt * 9.0)
            return

        if cmd.switch_style and not f.action:
            f.boxing = not f.boxing
            self.events.append("parry")
            self.tags.append(FloatTag(f.x, FLOOR_Y - 175, "QUYỀN" if f.boxing else "BINH KHÍ", GOLD))

        if f.action == "dodge":
            f.act_time += dt
            f.x = max(ARENA_LEFT, min(ARENA_RIGHT, f.x + f.vx * dt))
            if f.act_time >= 0.46:
                f.action = ""
                f.vx = 0.0
            return

        if f.action == "attack":
            spec = ATTACKS[f.atk_key]
            f.act_time += dt
            f.x = max(ARENA_LEFT, min(ARENA_RIGHT, f.x + f.facing * 55.0 * dt))
            if not f.act_hit_done and f.act_time >= spec["hit"]:
                f.act_hit_done = True
                self._resolve_strike(f, spec)
            if f.act_time >= spec["dur"]:
                f.action = ""
                f.atk_key = ""
            return

        # Auto-face nearest enemy during idle/fight
        enemies = [o for o in self.fighters if o.team != f.team and o.alive]
        if enemies and not cmd.move:
            nearest = min(enemies, key=lambda o: abs(o.x - f.x))
            if abs(nearest.x - f.x) > 14:
                f.facing = 1 if nearest.x > f.x else -1
        elif cmd.face:
            f.facing = cmd.face

        if cmd.dodge and f.dodge_cd <= 0.0 and f.stamina >= 18:
            f.stamina -= 18
            f.dodge_cd = 0.85
            f.action = "dodge"
            f.act_time = 0.0
            dir_x = cmd.move if cmd.move else -f.facing
            f.vx = dir_x * 410.0
            self.events.append("dodge")
            return

        f.guarding = bool(cmd.guard and not cmd.light and not cmd.heavy)
        if not f.guarding and (cmd.light or cmd.heavy):
            prefix = f.rig
            if f.boxing:
                key = f"{prefix}_hook" if cmd.heavy else f"{prefix}_jab"
            elif cmd.heavy and f.combo_step % 3 == 2:
                key = f"{prefix}_spin"
            else:
                key = f"{prefix}_heavy" if cmd.heavy else f"{prefix}_light"
            spec = ATTACKS[key]
            if f.stamina >= spec["cost"]:
                f.stamina -= spec["cost"]
                f.combo_step += 1
                f.action = "attack"
                f.atk_key = key
                f.act_time = 0.0
                f.act_hit_done = False
                f.vx = 0.0
                self.events.append("fist_swing" if f.boxing else "heavy_swing" if cmd.heavy else "swing")
                return

        target_vx = (0.0 if f.guarding else cmd.move * 245.0)
        f.vx += (target_vx - f.vx) * (1.0 - math.exp(-dt * 14.0))
        previous_x = f.x
        f.x = max(ARENA_LEFT, min(ARENA_RIGHT, f.x + f.vx * dt))
        if abs(f.vx) > 12:
            f.facing = 1 if f.vx > 0 else -1
            old_phase = f.walk_cycle
            f.walk_cycle += abs(f.x - previous_x) * 0.036
            if int(old_phase / 3.75) != int(f.walk_cycle / 3.75):
                self.events.append("run" if abs(f.vx) > 178 else "step")

    def _resolve_strike(self, attacker: VersusFighter, spec: dict):
        hit_any = False
        for target in self.fighters:
            if target.team == attacker.team or not target.alive:
                continue
            if target.action == "dodge" and 0.06 <= target.act_time <= 0.36:
                continue
            dx = (target.x - attacker.x) * attacker.facing
            if -24 <= dx <= spec["reach"]:
                hit_any = True
                if target.guarding and target.facing != attacker.facing:
                    # Blocked!
                    chip = max(2, spec["dmg"] // 5)
                    target.hp = max(0, target.hp - chip)
                    target.vx = attacker.facing * spec["push"] * 3.2
                    self._spawn_sparks((attacker.x + target.x) * 0.5, FLOOR_Y - 102, (255, 224, 148), 9)
                    self.tags.append(FloatTag(target.x, FLOOR_Y - 165, "ĐỠ!", GOLD))
                    self.events.append("parry")
                else:
                    target.hp = max(0, target.hp - spec["dmg"])
                    target.hurt_time = 0.24
                    target.action = ""
                    target.vx = attacker.facing * spec["push"] * 5.0
                    self.hit_stop = 0.045
                    self._spawn_sparks(target.x, FLOOR_Y - 100, (240, 90, 74), 13)
                    self.tags.append(FloatTag(target.x, FLOOR_Y - 172, f"-{spec['dmg']}", (255, 130, 118)))
                    if not attacker.boxing:
                        self.events.append("blade_contact")
                    self.events.append("punch" if attacker.boxing else "hit")
        if hit_any:
            attacker.stamina = min(100.0, attacker.stamina + 6.0)

    def step(self, dt, p1_cmd: Input, p2_cmd: Input):
        self.time += dt
        self.events.clear()

        for sp in self.sparks[:]:
            sp.life -= dt
            sp.x += sp.vx * dt
            sp.y += sp.vy * dt
            sp.vy += 420.0 * dt
            if sp.life <= 0:
                self.sparks.remove(sp)
        for tg in self.tags[:]:
            tg.life -= dt
            tg.y -= 36.0 * dt
            if tg.life <= 0:
                self.tags.remove(tg)

        if self.hit_stop > 0:
            self.hit_stop = max(0.0, self.hit_stop - dt)
            return

        if self.round_state == "intro":
            self.state_timer -= dt
            if self.state_timer <= 0:
                self.round_state = "fight"
                self.events.append("interact")
            return

        if self.round_state in ("round_end", "match_end"):
            self.state_timer -= dt
            if self.round_state == "round_end" and self.state_timer <= 0:
                self.round_num += 1
                self.start_round()
            return

        for f in self.fighters:
            if f is self.p1:
                cmd = p1_cmd
            elif f is self.p2:
                cmd = p2_cmd
            else:
                cmd = self._ai_command(f, dt)
            self._step_fighter(f, cmd, dt)

        t0_alive = any(f.alive for f in self.fighters if f.team == 0)
        t1_alive = any(f.alive for f in self.fighters if f.team == 1)
        if not t0_alive or not t1_alive:
            win = 1 if not t0_alive else 0
            self.scores[win] += 1
            self.winner_team = win
            self.events.append("win")
            if self.scores[win] >= 2:
                self.round_state = "match_end"
                self.state_timer = 999.0
            else:
                self.round_state = "round_end"
                self.state_timer = 2.0


def render_versus_arena(arena: VersusArena, view, game, target, cam=None):
    """Render the An Nghia Duong 1v1 / 2v2 arena using CampaignView sprites & sunlit dojo backdrop."""
    if not hasattr(view, "_versus_bg"):
        view._versus_bg = pygame.transform.smoothscale(view.meeting_art, (1280, 720))
    view.frame.blit(view._versus_bg, (0, 0))

    # Sort fighters back-to-front by depth + draw team foot rings & sprites
    saved_depth = view.depth_queue
    view.depth_queue = None
    for f in sorted(arena.fighters, key=lambda unit: unit.depth):
        fy = FLOOR_Y + f.depth * 0.9
        ring_col = P1_COL if f.team == 0 else P2_COL
        ring = pygame.Surface((92, 24), pygame.SRCALPHA)
        pygame.draw.ellipse(ring, (*ring_col, 105 if f.is_human else 72), (0, 0, 92, 24), width=2)
        view.frame.blit(ring, (round(f.x - 46), round(fy - 12)))

        pose = f.pose_key(view, game, arena.time)
        lift = 16.0 * math.sin(math.pi * min(1.0, f.act_time / 0.46)) if (f.action == "dodge" and f.rig != "bach") else 0.0
        view.actor(pose, f.x, fy, f.height, f.facing, f.tint, alpha=255 if f.alive else 115, lift=lift)

        # Compact overhead tag above head
        tag_lbl = "P1" if f is arena.p1 else "P2" if f is arena.p2 else ("AI 1" if f.team == 0 else "AI 2")
        view.text(tag_lbl, round(f.x), round(fy - 188), 16, ring_col, "center")

    view.depth_queue = saved_depth

    for sp in arena.sparks:
        pygame.draw.circle(view.frame, sp.color, (round(sp.x), round(sp.y)), sp.size)
    for tg in arena.tags:
        view.text(tg.text, round(tg.x), round(tg.y), 19, tg.color, "center")

    # Top Team Versus HUD
    view.panel(pygame.Rect(28, 16, 470, 78), 220)
    view.panel(pygame.Rect(782, 16, 470, 78), 220)
    view.panel(pygame.Rect(516, 16, 248, 78), 225)

    # Left: P1 (+ Ally 1 if 2v2)
    view.text(f"PHE XANH · {arena.p1.name}", 46, 22, 16, P1_COL)
    view.bar(46, 48, 434, 12, arena.p1.hp / arena.p1.max_hp, P1_COL)
    view.bar(46, 68, 286, 5, arena.p1.stamina / 100.0, GOLD)
    if arena.team_size == 2:
        ally1 = arena.fighters[2]
        view.text("AI 1", 342, 61, 16, IVORY)
        view.bar(386, 68, 94, 5, ally1.hp / ally1.max_hp, (140, 224, 192))

    # Right: P2 (+ Ally 2 if 2v2)
    view.text(f"{arena.p2.name} · PHE ĐỎ", 1234, 22, 16, P2_COL, "topright")
    view.bar(800, 48, 434, 12, arena.p2.hp / arena.p2.max_hp, P2_COL)
    view.bar(948, 68, 286, 5, arena.p2.stamina / 100.0, GOLD)
    if arena.team_size == 2:
        ally2 = arena.fighters[3]
        view.bar(800, 68, 94, 5, ally2.hp / ally2.max_hp, (238, 164, 120))
        view.text("AI 2", 902, 61, 16, IVORY)

    # Center round score
    mode_lbl = "ĐẤU 2 VS 2 · ĐỒNG ĐỘI AI" if arena.team_size == 2 else "ĐẤU 1 VS 1"
    view.text(mode_lbl, 640, 20, 16, GOLD, "midtop")
    view.text(f"{arena.scores[0]}  -  {arena.scores[1]}", 640, 42, 27, IVORY, "midtop")
    view.text(f"Hiệp {arena.round_num} (Chạm 2 thắng)", 640, 72, 16, (190, 198, 210), "midtop")

    # Bottom Split-Webcam monitor strip (if connected) + compact controls hint
    if cam is not None and not cam.failures and cam.frame is not None:
        cam_rect = pygame.Rect(520, 578, 240, 135)
        view.panel(cam_rect.inflate(8, 8), 220)
        scaled = pygame.transform.smoothscale(cam.frame, (cam_rect.w, cam_rect.h))
        view.frame.blit(scaled, cam_rect)
        view.text("P1", 528, 582, 16, P1_COL)
        view.text("P2", 752, 582, 16, P2_COL, "topright")

    view.text("P1: A/D + J/K/L/U/E (Cam Trái)   |   P2: ←/→ + 1/2/3/0/Enter (Cam Phải)   |   Esc: Về Phòng Võ Đường",
              640, 102, 16, (226, 224, 212), "midtop")

    # Round banners
    if arena.round_state == "intro":
        view.panel(pygame.Rect(420, 250, 440, 110), 238)
        view.text(f"HIỆP {arena.round_num}", 640, 272, 36, GOLD, "midtop")
        view.text("THỦ THẾ · KHAI CHIẾN!", 640, 322, 19, IVORY, "midtop")
    elif arena.round_state == "round_end":
        view.panel(pygame.Rect(410, 250, 460, 110), 238)
        w_txt = "PHE XANH THẮNG HIỆP!" if arena.winner_team == 0 else "PHE ĐỎ THẮNG HIỆP!"
        view.text(w_txt, 640, 286, 27, P1_COL if arena.winner_team == 0 else P2_COL, "midtop")
    elif arena.round_state == "match_end":
        view.panel(pygame.Rect(360, 220, 560, 178), 245)
        w_txt = "PHE XANH ĐOẠT THẮNG LỢI!" if arena.winner_team == 0 else "PHE ĐỎ ĐOẠT THẮNG LỢI!"
        view.text(w_txt, 640, 248, 27, GOLD, "midtop")
        view.text(f"Tỉ số chung cuộc: {arena.scores[0]} - {arena.scores[1]}", 640, 294, 22, IVORY, "midtop")
        view.text("Space / Enter: Tái đấu   ·   Esc: Về Phòng Võ Đường", 640, 344, 16, (216, 222, 232), "midtop")

    target.blit(view.frame, (0, 0))
