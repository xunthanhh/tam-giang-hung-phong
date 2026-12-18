"""
Tron am thanh cho Phim Trailer day du 'Huyet Lo Tam Giang' (105.0s, 44.1kHz stereo WAV):
  - 9 doan dan chuyen tieng Viet (vo_1..9.wav)
  - Nhac nen ngu cung (sao truc, dan tranh, trong tran) + SFX (sam, dao chem, go vo, mua gio, chieng)
  - Sidechain ducking tu dong khi nguoi dan chuyen dang noi.
"""
import os
import wave
import numpy as np

SR = 44100
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VO_DIR = os.path.join(ROOT, "assets", "audio", "vo")

VO_SCHEDULE = [
    ("vo_1", 0.5),
    ("vo_2", 10.1),
    ("vo_3", 20.9),
    ("vo_4", 32.5),
    ("vo_5", 43.3),
    ("vo_6", 54.1),
    ("vo_7", 64.1),
    ("vo_8", 77.5),
    ("vo_9", 92.7),
]


def _load_wav_mono(path):
    with wave.open(path, "rb") as w:
        ch = w.getnchannels()
        raw = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32767.0
        if ch > 1:
            raw = raw.reshape(-1, ch).mean(axis=1)
        return raw


def _mix(buf, t_sec, sig, gain=1.0):
    i0 = int(round(t_sec * SR))
    if i0 >= len(buf) or i0 + len(sig) <= 0:
        return
    if i0 < 0:
        sig = sig[-i0:]
        i0 = 0
    n = min(len(sig), len(buf) - i0)
    buf[i0:i0 + n] += sig[:n] * gain


def _thunder(dur=2.4):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    noise = np.random.default_rng(1).normal(0, 1, n).astype(np.float32)
    rumble = np.convolve(noise, np.ones(180, np.float32) / 180, mode="same")
    boom = np.sin(2 * np.pi * (55 * np.exp(-t * 1.2) + 28) * t) * np.exp(-t * 2.5) * 0.8
    return (rumble * 3.0 * np.exp(-t * 1.6) + noise * np.exp(-t * 14.0) * 0.6 + boom).astype(np.float32)


def _slash(dur=0.28):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    noise = np.random.default_rng(2).normal(0, 1, n).astype(np.float32)
    sw = np.sin(2 * np.pi * (2400 * np.exp(-t * 9.0) + 260) * t) * 0.45
    return (sw + noise * np.exp(-t * 11.0) * 0.5) * np.minimum(1.0, t / 0.015)


def _wood_break(dur=0.45):
    n = int(SR * dur)
    rng = np.random.default_rng(3)
    out = np.zeros(n, np.float32)
    for k in range(5):
        off = int(k * 0.045 * SR)
        m = min(int(0.12 * SR), n - off)
        if m > 0:
            tt = np.linspace(0, m / SR, m, dtype=np.float32)
            out[off:off + m] += rng.normal(0, 1, m) * np.exp(-tt * 28) * 0.65
            out[off:off + m] += np.sin(2 * np.pi * (190 - k * 20) * tt) * np.exp(-tt * 22) * 0.55
    return out


def _dan_tranh_note(freq, dur=1.6):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    vib = 1.0 + 0.004 * np.sin(2 * np.pi * 5.2 * t)
    sig = (0.65 * np.sin(2 * np.pi * freq * vib * t)
           + 0.28 * np.sin(2 * np.pi * freq * 2 * vib * t) * np.exp(-t * 2.5))
    return sig * np.minimum(1.0, t / 0.012) * np.exp(-t * 2.2)


def _drum(dur=0.45, pitch=72.0):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    f = pitch * (1.0 + 1.4 * np.exp(-t * 32.0))
    return (np.sin(2 * np.pi * f * t) * np.exp(-t * 7.5)
            + np.random.default_rng(7).normal(0, 0.3, n).astype(np.float32) * np.exp(-t * 35.0))


def _gong(dur=4.5):
    n = int(SR * dur)
    t = np.linspace(0, dur, n, dtype=np.float32)
    sig = 0.6 * np.sin(2 * np.pi * 65 * t) + 0.35 * np.sin(2 * np.pi * 98 * t) + 0.2 * np.sin(2 * np.pi * 147 * t)
    return sig * np.minimum(1.0, t / 0.03) * np.exp(-t * 0.78)


def build_trailer_audio(out_wav: str, total_sec: float = 105.0):
    n = int(SR * total_sec)
    bgm = np.zeros(n, dtype=np.float32)
    voice = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(42)

    rain = np.convolve(rng.normal(0, 1, n).astype(np.float32), np.ones(18, np.float32) / 18, mode="same") * 0.22
    env_r = np.zeros(n, dtype=np.float32)
    env_r[int(20.4 * SR):int(42.8 * SR)] = 0.25
    env_r[int(63.6 * SR):int(97.0 * SR)] = 0.55
    env_r[int(97.0 * SR):] = np.linspace(0.55, 0.0, n - int(97.0 * SR))
    bgm += rain * env_r

    # Canh 1 & 2 (0 - 20.4s): Dan tranh mo man
    for i, fq in enumerate([293.66, 349.23, 392.00, 440.00, 523.25, 440.00, 392.00, 349.23] * 2):
        _mix(bgm, 0.4 + i * 1.25, _dan_tranh_note(fq, 1.9), 0.38)

    # Canh 3 & 4 (20.4 - 42.8s): Sam + dao chem xe lua + go vo + trong chay rung
    _mix(bgm, 20.6, _thunder(2.2), 0.72)
    _mix(bgm, 25.0, _slash(0.30), 0.85)
    _mix(bgm, 25.2, _wood_break(0.48), 0.85)
    _mix(bgm, 32.0, _drum(0.6, 54.0), 0.85)

    # Canh 5 & 6 (42.8 - 63.6s): Dan tranh & trong tram
    for i, fq in enumerate([293.66, 349.23, 392.00, 440.00, 392.00, 349.23, 293.66, 440.00] * 2):
        _mix(bgm, 43.0 + i * 1.2, _dan_tranh_note(fq, 1.8), 0.38)

    # Canh 7 & 8 (63.6 - 92.2s): Trong tran don dap
    t_d = 63.6
    while t_d < 91.5:
        step = 0.55 if t_d < 77.0 else 0.36
        _mix(bgm, t_d, _drum(0.38, 68.0 if int(t_d * 2) % 2 == 0 else 84.0), 0.65)
        if int(t_d * 2) % 3 == 0:
            _mix(bgm, t_d + 0.14, _slash(0.24), 0.45)
        t_d += step
    _mix(bgm, 79.0, _thunder(2.2), 0.58)

    # Canh 9 (92.2 - 105.0s): Chieng dong & vet dao cuoi
    _mix(bgm, 97.6, _slash(0.35), 0.90)
    _mix(bgm, 97.8, _gong(6.0), 0.88)

    duck = np.ones(n, dtype=np.float32)
    for name, start_s in VO_SCHEDULE:
        vp = os.path.join(VO_DIR, f"{name}.wav")
        if os.path.exists(vp):
            vsig = _load_wav_mono(vp)
            _mix(voice, start_s, vsig, 1.0)
            i0 = max(0, int((start_s - 0.12) * SR))
            i1 = min(n, int((start_s + len(vsig) / SR + 0.15) * SR))
            duck[i0:i1] = 0.30
    duck = np.convolve(duck, np.ones(2205, np.float32) / 2205, mode="same")

    buf = bgm * duck + voice * 1.05
    peak = float(np.max(np.abs(buf)))
    if peak > 0.92:
        buf = buf * (0.92 / peak)
    pcm = (buf * 32767.0).astype(np.int16)
    stereo = np.column_stack([pcm, pcm]).tobytes()
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(stereo)
