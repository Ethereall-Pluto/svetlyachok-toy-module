"""Animation of the button -> lights + melody -> standby scenario.

Light is additive, so every frame is the dark render plus each LED's own contribution
scaled by its brightness:  frame = dark + sum(level_i * (led_i - dark)).
Brightness and tones come from the same timeline the firmware (svetlyachok.c) produces.
"""
import json
import subprocess
import sys
import wave

import numpy as np
import OpenEXR
from PIL import Image, ImageDraw, ImageFont

SRC, OUT = sys.argv[1], sys.argv[2]
FPS = 25
PWM_LEVELS = 32
# melody[] from firmware/ch32v003/svetlyachok.c
MELODY = [(1319, 180), (1568, 180), (2093, 360), (1568, 180), (1760, 180), (2093, 360),
          (2637, 500), (0, 120), (2093, 600)]
NOTE_NAMES = {1319: 'E6', 1568: 'G6', 1760: 'A6', 2093: 'C7', 2637: 'E7'}
IDLE_BEFORE, DEBOUNCE, FADE, IDLE_AFTER = 900, 20, 1000, 1100


def firmware_timeline():
    """Per-millisecond (levels[3], hz) exactly as play_show() drives them."""
    levels, tones = [], []
    for _ in range(IDLE_BEFORE + DEBOUNCE):
        levels.append((0, 0, 0))
        tones.append(0)
    for i, (hz, ms) in enumerate(MELODY):       # play_note_with_lights(&melody[i], i % 3)
        active, half = i % 3, ms // 2
        for t in range(ms):
            pos = t if t < half else ms - t
            peak = pos * (PWM_LEVELS - 1) // (half or 1)
            l = [2, 2, 2]
            l[active] = 2 if hz == 0 else peak
            levels.append(tuple(l))
            tones.append(hz)
    for t in range(FADE):                       # fade_out_all(1000)
        lvl = (FADE - t) * (PWM_LEVELS - 1) // FADE
        levels.append((lvl, lvl, lvl))
        tones.append(0)
    for _ in range(IDLE_AFTER):
        levels.append((0, 0, 0))
        tones.append(0)
    return np.array(levels, float) / (PWM_LEVELS - 1), np.array(tones)


def load(path):
    return OpenEXR.File(path).parts[0].channels['RGBA'].pixels[..., :3].astype(np.float32)


def tonemap(x):
    y = x / (1.0 + 0.55 * x)
    y = np.clip(y, 0, 1)
    return (np.where(y <= 0.0031308, 12.92 * y, 1.055 * y ** (1 / 2.4) - 0.055) * 255 + 0.5).astype(np.uint8)


def synth(tones, rate=44100):
    """Square wave at 1/4 duty (BUZ_DUTY_DIV = 4), softened like a small piezo."""
    out = np.zeros(len(tones) * rate // 1000, np.float32)
    gate = np.zeros_like(out)
    phase = 0.0
    for ms, hz in enumerate(tones):
        s = slice(ms * rate // 1000, (ms + 1) * rate // 1000)
        n = s.stop - s.start
        if hz == 0:
            continue
        gate[s] = 1.0
        ph = phase + np.arange(n) * hz / rate
        out[s] = np.where((ph % 1.0) < 0.25, 1.0, -0.33)
        phase = (ph[-1] + hz / rate) % 1.0
    # 3 ms attack/release on every tone edge to avoid clicks, then a gentle low-pass
    out *= np.convolve(gate, np.ones(132) / 132, mode='same')
    lp = np.empty_like(out)
    acc, a = 0.0, 0.45
    for i, v in enumerate(out):
        acc += a * (v - acc)
        lp[i] = acc
    return (lp * 0.28 * 32767).astype(np.int16)


def main():
    levels_ms, tones_ms = firmware_timeline()
    dark = load(f'{SRC}/anim_dark.exr')
    leds = [load(f'{SRC}/anim_led{i}.exr') - dark for i in range(3)]
    btn_u, btn_v = json.load(open(f'{SRC}/anim_dark.exr.json'))['button_uv']
    h, w = dark.shape[:2]

    font = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-SemiBold.otf', int(h * 0.034))
    small = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Medium.otf', int(h * 0.026))
    mono = ImageFont.truetype('/usr/share/fonts/opentype/inter/Inter-Regular.otf', int(h * 0.024))

    total_ms = len(levels_ms)
    press_ms = IDLE_BEFORE
    show_end = IDLE_BEFORE + DEBOUNCE + sum(ms for _, ms in MELODY)
    fade_end = show_end + FADE
    frames_dir = f'{OUT}/frames'
    subprocess.run(['mkdir', '-p', frames_dir], check=True)

    n_frames = total_ms * FPS // 1000
    for f in range(n_frames):
        a, b = f * 1000 // FPS, (f + 1) * 1000 // FPS
        lv = levels_ms[a:b].mean(axis=0)       # the eye averages the PWM over a frame
        img = dark + sum(lv[i] * leds[i] for i in range(3))
        im = Image.fromarray(tonemap(img)).convert('RGBA')
        ov = Image.new('RGBA', im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(ov)

        # button press ripple
        if press_ms <= a < press_ms + 450:
            k = (a - press_ms) / 450
            r = h * (0.02 + 0.06 * k)
            cx, cy = btn_u * w, btn_v * h
            d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 255, 255, int(230 * (1 - k))),
                      width=max(2, int(h * 0.006)))

        # bottom status panel
        ph = int(h * 0.17)
        d.rectangle([0, h - ph, w, h], fill=(12, 12, 14, 175))
        if a < press_ms:
            state = 'сон · standby ≈ 9 мкА'
        elif a < press_ms + DEBOUNCE + 40:
            state = 'натискання кнопки → пробудження'
        elif a < show_end:
            state = 'мелодія + світлячки'
        elif a < fade_end:
            state = 'плавне згасання'
        else:
            state = 'знову сон · чекаємо кнопку'
        pad = int(w * 0.025)
        d.text((pad, h - ph + ph * 0.14), state, font=font, fill=(255, 255, 255, 255))
        hz = int(np.bincount(tones_ms[a:b]).argmax()) if b <= total_ms else 0
        note = f'нота {NOTE_NAMES[hz]} · {hz} Гц' if hz else 'тиша'
        d.text((pad, h - ph + ph * 0.55), note, font=small, fill=(255, 214, 120, 255))

        # LED bars
        bx = int(w * 0.62)
        bw, bh = int(w * 0.09), int(ph * 0.16)
        for i in range(3):
            y = h - ph + ph * (0.14 + 0.27 * i)
            d.text((bx, y - bh * 0.35), f'LED{i + 1}', font=mono, fill=(210, 210, 210, 255))
            x0 = bx + int(w * 0.06)
            d.rounded_rectangle([x0, y, x0 + bw * 2.4, y + bh], radius=bh // 2, fill=(60, 60, 64, 255))
            if lv[i] > 0.005:
                d.rounded_rectangle([x0, y, x0 + max(bh, bw * 2.4 * lv[i]), y + bh], radius=bh // 2,
                                    fill=(255, 190, 40, 255))

        # progress line
        d.rectangle([0, h - 4, w * a / total_ms, h], fill=(255, 190, 40, 255))
        d.text((pad, pad * 0.6), '«Світлячок» · сценарій за логікою прошивки',
               font=small, fill=(255, 255, 255, 200))

        Image.alpha_composite(im, ov).convert('RGB').save(f'{frames_dir}/{f:04d}.png')

    pcm = synth(tones_ms)
    with wave.open(f'{OUT}/melody.wav', 'wb') as wv:
        wv.setnchannels(1)
        wv.setsampwidth(2)
        wv.setframerate(44100)
        wv.writeframes(pcm.tobytes())

    ff = ['ffmpeg', '-y', '-loglevel', 'error']
    subprocess.run(ff + ['-framerate', str(FPS), '-i', f'{frames_dir}/%04d.png', '-i', f'{OUT}/melody.wav',
                         '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-preset', 'slow',
                         '-c:a', 'aac', '-b:a', '128k', '-shortest', '-movflags', '+faststart',
                         f'{OUT}/svetlyachok_demo.mp4'], check=True)
    gif_filter = ('fps=12.5,scale=720:-1:flags=lanczos,split[a][b];'
                  '[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=sierra2_4a')
    subprocess.run(ff + ['-framerate', str(FPS), '-i', f'{frames_dir}/%04d.png', '-vf', gif_filter,
                         f'{OUT}/svetlyachok_demo.gif'], check=True)
    print('frames', n_frames, 'duration_ms', total_ms)


main()
