"""
Hệ thống hiệu ứng âm thanh võ lâm kiếm hiệp chuẩn (Audio Bank CC0 + NumPy fallback).
Hỗ trợ: kiếm chém đa biến thể, gạt kiếm KENG, trúng đòn + lính kêu/gục, bước chân chạy,
tiếng ngựa hí + vó ngựa thật, đồng thanh võ đường, hỗn chiến chiến trường, và sấm bão Tam Giang.
"""
import os
import random
import time
import numpy as np
import pygame

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_AUDIO_DIR = os.path.join(_ROOT, "assets", "audio")
_SOUNDS_DIR = os.path.join(_ROOT, "assets", "sounds")


class SoundFX:
    def __init__(self):
        self.enabled = True
        self.sounds = {}
        self._pools = {}
        self._volumes = {}
        self._cooldowns = {}
        self._last_played = {}
        self._last_choice = {}
        self._rng = random.Random(18)
        self.cur_bgm = None
        self.bgm_gain = 0.0
        self.bgm_tick = time.monotonic()
        self._amb_ch = None
        self._amb_playing = False
        self._next_dojo_at = 0.0
        self._last_thunder_at = -10.0
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            pygame.mixer.set_num_channels(20)
            self._amb_ch = pygame.mixer.Channel(19)
            self._build_all()
        except Exception:
            self.enabled = False

    @staticmethod
    def _make_sound(wave: np.ndarray) -> pygame.mixer.Sound:
        pcm = np.clip(wave * 32767, -32767, 32767).astype(np.int16)
        stereo = np.column_stack([pcm, pcm])
        return pygame.sndarray.make_sound(stereo)

    def _load_pool(self, key: str, filenames: tuple[str, ...], volume: float, cooldown: float = 0.0):
        loaded = []
        for fn in filenames:
            path = os.path.join(_SOUNDS_DIR, fn)
            if os.path.isfile(path):
                try:
                    snd = pygame.mixer.Sound(path)
                    snd.set_volume(volume)
                    loaded.append(snd)
                except pygame.error:
                    pass
        if loaded:
            self._pools[key] = loaded
            self._volumes[key] = volume
            self._cooldowns[key] = cooldown

    def _build_all(self):
        sr = 22050

        # Fallback NumPy synthesis (chỉ dùng nếu thiếu file .ogg)
        t = np.linspace(0, 0.14, int(sr * 0.14), False)
        freq = np.linspace(900, 320, len(t))
        self.sounds["shoot"] = self._make_sound(0.28 * np.sin(2 * np.pi * freq * t) * np.exp(-t * 18))

        t = np.linspace(0, 0.07, int(sr * 0.07), False)
        wind = np.random.default_rng(711).standard_normal(len(t))
        wind = np.convolve(wind, np.ones(7) / 7, mode="same")
        self.sounds["fist_swing"] = self._make_sound(0.32 * wind * np.sin(np.pi * t / 0.07) ** 2)

        t = np.linspace(0, 0.12, int(sr * 0.12), False)
        noise = np.random.uniform(-0.2, 0.2, len(t)) * np.exp(-t * 25)
        self.sounds["hit"] = self._make_sound(
            0.45 * np.sin(2 * np.pi * np.linspace(180, 55, len(t)) * t) * np.exp(-t * 20) + noise
        )

        t = np.linspace(0, 0.28, int(sr * 0.28), False)
        w = (
            0.25 * np.sin(2 * np.pi * 1320 * t)
            + 0.18 * np.sin(2 * np.pi * 1980 * t)
            + 0.10 * np.sin(2 * np.pi * 2640 * t)
        )
        self.sounds["parry"] = self._make_sound(w * np.exp(-t * 11))

        t = np.linspace(0, 0.18, int(sr * 0.18), False)
        self.sounds["hurt"] = self._make_sound(
            0.35 * np.sin(2 * np.pi * np.linspace(140, 70, len(t)) * t) * np.exp(-t * 12)
        )

        t = np.linspace(0, 0.45, int(sr * 0.45), False)
        w = 0.22 * np.sin(2 * np.pi * 440 * t) + 0.20 * np.sin(2 * np.pi * 660 * t) + 0.20 * np.sin(2 * np.pi * 880 * t)
        self.sounds["ult"] = self._make_sound(w * np.exp(-t * 4.5))

        t = np.linspace(0, 0.32, int(sr * 0.32), False)
        n1 = np.sin(2 * np.pi * 523 * t[: len(t) // 2])
        n2 = np.sin(2 * np.pi * 784 * t[len(t) // 2 :])
        self.sounds["win"] = self._make_sound(0.28 * np.concatenate([n1, n2]) * np.exp(-t * 5))

        rate = pygame.mixer.get_init()[0]
        t = np.arange(round(rate * 0.105)) / rate
        impact = np.convolve(np.random.default_rng(1402).normal(0, 1, len(t)), np.ones(5) / 5, mode="same")
        self.sounds["hoof"] = self._make_sound(0.23 * impact * np.exp(-t * 65) + 0.22 * np.sin(2 * np.pi * 110 * t) * np.exp(-t * 42))

        path = os.path.join(_AUDIO_DIR, "horse_neigh.ogg")
        if os.path.isfile(path):
            self.sounds["horse_neigh"] = pygame.mixer.Sound(path)
            self.sounds["horse_neigh"].set_volume(0.87)

        # Nạp toàn bộ kho âm thanh võ lâm CC0 từ assets/sounds/
        self._load_pool("shoot", ("sword_slash_1.ogg", "sword_slash_2.ogg", "sword_slash_3.ogg"), 0.64, 0.05)
        self._load_pool("heavy_swing", ("sword_heavy_1.ogg", "sword_heavy_2.ogg"), 0.74, 0.08)
        self._load_pool("draw", ("sword_draw_1.ogg", "sword_draw_2.ogg"), 0.52, 0.12)
        self._load_pool("fist_swing", ("fist_whoosh_1.ogg", "fist_whoosh_2.ogg"), 0.46, 0.05)
        self._load_pool("dodge", ("sword_slash_2.ogg", "fist_whoosh_2.ogg"), 0.48, 0.12)
        self._load_pool("hit", ("enemy_hit_1.ogg", "enemy_hit_2.ogg", "enemy_hit_3.ogg"), 0.83, 0.07)
        self._load_pool("punch", ("punch_impact_1.ogg", "punch_impact_2.ogg", "punch_impact_3.ogg"), 0.82, 0.07)
        self._load_pool("knock", ("enemy_grunt_1.ogg", "enemy_grunt_2.ogg", "enemy_grunt_3.ogg", "enemy_grunt_4.ogg"), 0.70, 0.06)
        self._load_pool("defeat", ("enemy_defeat_1.ogg", "enemy_defeat_2.ogg", "enemy_defeat_3.ogg"), 0.76, 0.10)
        self._load_pool("parry", ("parry_clang_1.ogg", "parry_clang_2.ogg", "parry_clang_3.ogg"), 0.89, 0.09)
        self._load_pool("block", ("block_thud_1.ogg",), 0.65, 0.08)
        self._load_pool("hurt", ("hero_hurt_1.ogg", "hero_hurt_2.ogg"), 0.79, 0.18)
        self._load_pool("step", ("step_1.ogg", "step_2.ogg", "step_3.ogg", "step_4.ogg"), 0.40, 0.16)
        self._load_pool("hoof", ("horse_hoof_1.ogg", "horse_hoof_2.ogg", "horse_hoof_3.ogg", "horse_hoof_4.ogg"), 0.54, 0.13)
        self._load_pool("run", tuple(f"run_foot_{i}.wav" for i in range(1, 5)), 0.50, 0.16)
        self._load_pool("blade_contact", tuple(f"blade_contact_{i}.wav" for i in range(1, 4)), 0.58, 0.12)
        self._load_pool("dojo_chant", ("dojo_chant_1.ogg", "dojo_chant_2.ogg"), 0.22, 2.2)
        self._load_pool("ult", ("gong_ult.ogg",), 0.74, 0.25)
        self._load_pool("win", ("gong_win.ogg",), 0.64, 0.25)
        self._load_pool("warning", ("sword_draw_1.ogg",), 0.44, 0.35)
        self._load_pool("interact", ("step_2.ogg",), 0.26, 0.14)
        self._load_pool("thunder", ("thunder_1.ogg",), 0.56, 5.5)
        self._load_pool("splash", ("water_splash.ogg",), 0.48, 0.35)
        self._load_pool("battle_chaos", ("battle_chaos.ogg",), 0.16, 0.0)

    def play(self, name: str):
        if not self.enabled:
            return
        now = time.monotonic()
        cd = self._cooldowns.get(name, 0.0)
        if cd > 0.0 and now - self._last_played.get(name, -10.0) < cd:
            return
        pool = self._pools.get(name)
        if pool:
            if len(pool) > 1:
                prev = self._last_choice.get(name, -1)
                idx = self._rng.randrange(len(pool))
                if idx == prev:
                    idx = (idx + 1) % len(pool)
                self._last_choice[name] = idx
            else:
                idx = 0
            pool[idx].play()
            self._last_played[name] = now
            # Tiếng lính kêu/rên phụ khi dính đòn nặng
            if name in ("hit", "punch") and self._rng.random() < 0.42 and "knock" in self._pools:
                if now - self._last_played.get("knock", -10.0) >= 0.22:
                    self._rng.choice(self._pools["knock"]).play()
                    self._last_played["knock"] = now
            return
        if name in self.sounds:
            self.sounds[name].play()
            self._last_played[name] = now

    def update_ambient(self, game, active: bool = True, versus_active: bool = False):
        """Điều phối âm thanh môi trường sống động theo từng màn chơi."""
        if not self.enabled or self._amb_ch is None:
            return
        now = time.monotonic()
        in_scene = active and (versus_active or (game.mode == "play" and game.dialogue < 0 and not game.travel))

        # 1. Hỗn chiến chiến trường khi đánh đông hoặc đấu trường
        want_chaos = False
        if in_scene:
            if versus_active:
                want_chaos = True
            elif game.index in (3, 6, 7, 8, 10) and len(game.living) >= 2:
                want_chaos = True
            elif len(game.living) >= 3:
                want_chaos = True

        chaos_pool = self._pools.get("battle_chaos")
        if want_chaos and chaos_pool:
            if not self._amb_playing or not self._amb_ch.get_busy():
                self._amb_ch.play(chaos_pool[0], loops=-1, fade_ms=350)
                self._amb_playing = True
        elif self._amb_playing:
            self._amb_ch.fadeout(300)
            self._amb_playing = False

        if not in_scene or versus_active:
            return

        # 2. Tiếng đồng thanh tập võ của các môn sinh trong Võ Đường An Nghĩa Đường
        if game.index == 0 and now >= self._next_dojo_at:
            self.play("dojo_chant")
            self._next_dojo_at = now + self._rng.uniform(3.1, 4.4)

        # 3. Tiếng sấm bão đồng bộ với tia chớp Màn 4 (Soái hạm) & Màn 5 (Chuyến đò cuối)
        if game.index in (8, 10) and (game.time % 6.4) < 0.12 and now - self._last_thunder_at >= 5.5:
            self.play("thunder")
            self._last_thunder_at = now

    def play_bgm(self, track: str, volume: float = 0.38):
        if not self.enabled:
            return
        now = time.monotonic()
        elapsed = min(0.12, now - self.bgm_tick)
        self.bgm_tick = now
        changing = track != self.cur_bgm
        target = 0.0 if changing and self.cur_bgm else volume
        if self.bgm_gain != target:
            step = elapsed * (0.8 if changing else 0.55)
            self.bgm_gain += max(-step, min(step, target - self.bgm_gain))
            pygame.mixer.music.set_volume(self.bgm_gain)
        if not changing or (self.cur_bgm and self.bgm_gain > 0.0):
            return
        for ext in (".ogg", ".wav", ".mp3"):
            path = os.path.join(_AUDIO_DIR, track + ext)
            if os.path.isfile(path):
                try:
                    pygame.mixer.music.load(path)
                    pygame.mixer.music.set_volume(self.bgm_gain)
                    pygame.mixer.music.play(-1)
                    self.cur_bgm = track
                except pygame.error:
                    pass
                return

    def toggle(self):
        self.enabled = not self.enabled
        try:
            if self.enabled:
                pygame.mixer.music.unpause()
            else:
                pygame.mixer.music.pause()
                if self._amb_ch:
                    self._amb_ch.stop()
                    self._amb_playing = False
        except Exception:
            pass
