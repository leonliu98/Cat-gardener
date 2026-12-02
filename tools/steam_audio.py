"""Synthesize a warm cozy indie-game soundtrack & timed SFX WAV for the Steam trailer."""
import math
import wave
import numpy as np

SR = 44100


def _note_freq(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _kalimba(t_arr: np.ndarray, freq: float, dur: float, amp: float = 0.14) -> np.ndarray:
    env = np.exp(-t_arr * 5.2) * (1.0 - np.exp(-t_arr * 220.0))
    env *= np.clip((dur - t_arr) / 0.04, 0.0, 1.0)
    tone = (
        0.74 * np.sin(2 * math.pi * freq * t_arr)
        + 0.19 * np.sin(2 * math.pi * freq * 2.0 * t_arr) * np.exp(-t_arr * 12.0)
        + 0.07 * np.sin(2 * math.pi * freq * 3.0 * t_arr) * np.exp(-t_arr * 24.0)
    )
    return env * tone * amp


def _pad_chord(t_arr: np.ndarray, midis: list[float], dur: float, amp: float = 0.055) -> np.ndarray:
    attack = np.clip(t_arr / 0.35, 0.0, 1.0)
    release = np.clip((dur - t_arr) / 0.45, 0.0, 1.0)
    out = np.zeros_like(t_arr)
    for m in midis:
        f = _note_freq(m)
        out += 0.7 * np.sin(2 * math.pi * f * t_arr) + 0.3 * np.sin(2 * math.pi * (f * 2.0) * t_arr) * 0.25
    return out * attack * release * amp / max(1, len(midis))


def _bell(t_arr: np.ndarray, freq: float, amp: float = 0.11) -> np.ndarray:
    env = np.exp(-t_arr * 7.5) * (1.0 - np.exp(-t_arr * 350.0))
    return env * (
        0.65 * np.sin(2 * math.pi * freq * t_arr)
        + 0.25 * np.sin(2 * math.pi * freq * 2.756 * t_arr) * np.exp(-t_arr * 14.0)
        + 0.10 * np.sin(2 * math.pi * freq * 5.4 * t_arr) * np.exp(-t_arr * 22.0)
    ) * amp


def _pop_sfx(t_arr: np.ndarray, f0: float = 420.0, f1: float = 880.0, dur: float = 0.11, amp: float = 0.22) -> np.ndarray:
    u = np.clip(t_arr / dur, 0.0, 1.0)
    phase = 2 * math.pi * (f0 * t_arr + 0.5 * (f1 - f0) * (t_arr ** 2) / dur)
    env = np.sin(math.pi * u) * np.exp(-t_arr * 16.0)
    return np.sin(phase) * env * amp


def _hiss_sfx(t_arr: np.ndarray, dur: float = 0.45, amp: float = 0.16, rng=None) -> np.ndarray:
    noise = (rng.standard_normal(len(t_arr)) if rng is not None else np.random.standard_normal(len(t_arr)))
    # Band-emphasized sibilant hiss with sharp attack + quick tail
    b = np.diff(noise, prepend=0.0)
    env = np.clip(t_arr / 0.03, 0.0, 1.0) * np.exp(-t_arr * 6.5) * np.clip((dur - t_arr) / 0.08, 0.0, 1.0)
    return b * env * amp * 0.55


def _add_stereo(buf: np.ndarray, start_s: float, mono: np.ndarray, pan: float = 0.0):
    i0 = int(round(start_s * SR))
    if i0 >= len(buf) or i0 + len(mono) <= 0:
        return
    s0 = max(0, -i0)
    d0 = max(0, i0)
    n = min(len(mono) - s0, len(buf) - d0)
    if n <= 0:
        return
    ang = (pan + 1.0) * (math.pi / 4.0)
    buf[d0:d0 + n, 0] += mono[s0:s0 + n] * math.cos(ang)
    buf[d0:d0 + n, 1] += mono[s0:s0 + n] * math.sin(ang)


def generate_trailer_wav(out_path: str, total_secs: float = 40.0):
    n_samples = int(round(total_secs * SR))
    buf = np.zeros((n_samples, 2), dtype=np.float64)
    rng = np.random.default_rng(2026)

    # Cozy 108 BPM progression: Cmaj7 - G6 - Am7 - Fmaj7 (2.222s per chord bar)
    beat = 60.0 / 108.0
    chords = [
        [60, 64, 67, 71],  # Cmaj7
        [55, 62, 67, 71],  # G6
        [57, 64, 67, 72],  # Am7
        [53, 60, 64, 69],  # Fmaj7
    ]
    melody_bars = [
        [(0.0, 72), (0.5, 76), (1.0, 79), (1.5, 76), (2.0, 83), (2.5, 79), (3.0, 76), (3.5, 74)],
        [(0.0, 74), (0.5, 79), (1.0, 83), (1.5, 79), (2.0, 86), (2.5, 83), (3.0, 79), (3.5, 76)],
        [(0.0, 76), (0.5, 79), (1.0, 84), (1.5, 83), (2.0, 79), (2.5, 76), (3.0, 79), (3.5, 81)],
        [(0.0, 77), (0.5, 81), (1.0, 84), (1.5, 81), (2.0, 79), (2.5, 76), (3.0, 74), (3.5, 72)],
    ]

    bar_len = 4.0 * beat
    n_bars = int(total_secs / bar_len) + 1
    for b in range(n_bars):
        t0 = b * bar_len
        if t0 >= total_secs:
            break
        dur = min(bar_len, total_secs - t0)
        ta = np.arange(int(dur * SR)) / SR
        ch = chords[b % len(chords)]
        _add_stereo(buf, t0, _pad_chord(ta, ch, dur, amp=0.11), pan=0.0)

        for b_off, midi in melody_bars[b % len(melody_bars)]:
            nt = t0 + b_off * beat
            if nt >= total_secs - 0.15:
                break
            n_dur = min(0.85, total_secs - nt)
            na = np.arange(int(n_dur * SR)) / SR
            pan = 0.28 * math.sin(b * 1.1 + b_off)
            _add_stereo(buf, nt, _kalimba(na, _note_freq(midi), n_dur, amp=0.13), pan=pan)
            if (b >= 7 and int(b_off * 2) % 2 == 0):  # winter twinkle bells later in trailer
                _add_stereo(buf, nt, _bell(na, _note_freq(midi + 12), amp=0.055), pan=-pan)

    # Synchronized trailer SFX cues matching visual scenes!
    # 1) Hero reveal sparkles (1.2s..4.8s)
    for t_s, m in ((1.2, 84), (1.45, 88), (1.7, 91), (4.6, 86), (4.8, 91)):
        na = np.arange(int(0.55 * SR)) / SR
        _add_stereo(buf, t_s, _bell(na, _note_freq(m), amp=0.085), pan=-0.2)

    # 2) Water droplet plinks during watering scene (~11.4s..13.5s)
    for k in range(7):
        wt = 11.4 + k * 0.28
        na = np.arange(int(0.11 * SR)) / SR
        _add_stereo(buf, wt, _pop_sfx(na, 620 + k * 45, 1180 + k * 60, 0.10, amp=0.11), pan=-0.25)

    # 3) Fertilizing magic sparkle arpeggio (~14.3s..15.5s)
    for k, m in enumerate((79, 83, 86, 88, 91, 95, 96)):
        ft = 14.3 + k * 0.16
        na = np.arange(int(0.5 * SR)) / SR
        _add_stereo(buf, ft, _bell(na, _note_freq(m), amp=0.095), pan=(k - 3) * 0.15)

    # 4) Bouncing fruit pops during harvest scene (~17.2s..19.0s)
    for k in range(6):
        ht = 17.2 + k * 0.24
        na = np.arange(int(0.12 * SR)) / SR
        _add_stereo(buf, ht, _pop_sfx(na, 340 + k * 55, 690 + k * 40, 0.11, amp=0.14), pan=0.25)

    # 5) Pond Splash & Fish Catch bubbles (~20.2s..24.4s)
    for k in range(8):
        pt = 20.1 + k * 0.24
        na = np.arange(int(0.12 * SR)) / SR
        _add_stereo(buf, pt, _pop_sfx(na, 520 + (k % 4) * 140, 1260 + (k % 3) * 180, 0.11, amp=0.12), pan=(k % 2 - 0.5) * 0.5)
    for k, m in enumerate((84, 88, 91, 96)):
        ct = 23.0 + k * 0.14
        na = np.arange(int(0.55 * SR)) / SR
        _add_stereo(buf, ct, _bell(na, _note_freq(m), amp=0.095), pan=0.15)

    # 6) Comedic Swap Hissing Duel pops & hisses (~25.4s..28.8s)
    for ht, pan in ((25.6, -0.35), (26.3, 0.35), (27.1, -0.3), (28.0, 0.3)):
        ha = np.arange(int(0.45 * SR)) / SR
        _add_stereo(buf, ht, _hiss_sfx(ha, 0.42, amp=0.22, rng=rng), pan=pan)
        pa = np.arange(int(0.11 * SR)) / SR
        _add_stereo(buf, ht, _pop_sfx(pa, 500, 920, 0.10, amp=0.12), pan=pan)

    # 7) Festive Winter sleigh sparkle shimmer (~30.2s..33.4s)
    for k, m in enumerate((84, 88, 91, 96, 95, 91, 88, 84)):
        st = 30.1 + k * 0.40
        na = np.arange(int(0.75 * SR)) / SR
        _add_stereo(buf, st, _bell(na, _note_freq(m), amp=0.09), pan=(k % 3 - 1) * 0.3)

    # 8) Warm final CTA chord & chime (~37.0s..40.0s)
    cta_a = np.arange(int(min(3.0, max(0.2, total_secs - 37.0)) * SR)) / SR
    _add_stereo(buf, 37.0, _pad_chord(cta_a, [60, 64, 67, 72, 76], len(cta_a) / SR, amp=0.14), pan=0.0)
    for k, m in enumerate((84, 88, 91, 96)):
        na = np.arange(int(0.9 * SR)) / SR
        _add_stereo(buf, 37.2 + k * 0.14, _bell(na, _note_freq(m), amp=0.10), pan=(k - 1.5) * 0.15)

    # Fade in & gentle fade out + soft limiter
    fade_in = int(0.4 * SR)
    fade_out = int(1.1 * SR)
    buf[:fade_in] *= np.linspace(0.0, 1.0, fade_in)[:, None]
    buf[-fade_out:] *= np.linspace(1.0, 0.0, fade_out)[:, None]
    peak = max(1.0, float(np.max(np.abs(buf)) * 1.12))
    buf = np.tanh(buf / peak * 1.35) * 0.88

    pcm = np.clip(buf * 32767.0, -32768, 32767).astype("<i2")
    with wave.open(out_path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())
    return out_path
