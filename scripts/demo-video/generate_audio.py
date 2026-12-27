"""Synthesize a clean, restrained editorial soundtrack and tactile UI click SFX synced to the demo timeline."""

import math
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 44100
DURATION = 32.0

# Exact click timestamps (seconds) matching cursor actions in studio.html
CLICK_TIMES = [6.2, 7.6, 8.9, 10.1, 21.4, 24.6]
# Subtle stage transition whoosh/chime timestamps
TRANSITION_TIMES = [0.4, 4.5, 11.0, 19.5, 27.5]


def generate_soundtrack(output_path: Path) -> None:
    n_samples = int(SAMPLE_RATE * DURATION)
    t = np.linspace(0.0, DURATION, n_samples, endpoint=False)

    # Warm minimal editorial chord progression (Cmin9 -> Abmaj7 -> Fm9 -> Gsus4)
    chords = [
        (0.0, 8.0, [130.81, 196.00, 233.08, 293.66]),   # Cm9
        (8.0, 16.0, [103.83, 155.56, 196.00, 261.63]),  # Abmaj7
        (16.0, 24.0, [87.31, 130.81, 174.61, 207.65]),  # Fm7
        (24.0, 32.0, [98.00, 146.83, 196.00, 261.63]),  # Gsus4
    ]

    pad = np.zeros(n_samples, dtype=np.float64)
    for start, end, freqs in chords:
        mask = (t >= start) & (t < end)
        local_t = t[mask] - start
        env = np.sin(np.pi * np.clip(local_t / (end - start), 0.0, 1.0)) ** 0.45
        chord_wave = np.zeros_like(local_t)
        for f in freqs:
            chord_wave += 0.25 * np.sin(2.0 * np.pi * f * local_t)
            chord_wave += 0.08 * np.sin(2.0 * np.pi * (f * 2.0) * local_t)
        pad[mask] += chord_wave * env * 0.14

    # Subtle rhythmic 120 BPM editorial pulse (soft muted pluck every 0.5s)
    pulse = np.zeros(n_samples, dtype=np.float64)
    arp_notes = [261.63, 311.13, 392.00, 466.16]
    beat_idx = 0
    for bt in np.arange(1.0, DURATION - 1.5, 0.5):
        i0 = int(bt * SAMPLE_RATE)
        dur = int(0.32 * SAMPLE_RATE)
        i1 = min(n_samples, i0 + dur)
        lt = np.arange(i1 - i0) / SAMPLE_RATE
        freq = arp_notes[beat_idx % len(arp_notes)]
        beat_idx += 1
        env = np.exp(-lt * 11.0)
        tone = (np.sin(2.0 * np.pi * freq * lt) + 0.3 * np.sin(4.0 * np.pi * freq * lt)) * env
        pulse[i0:i1] += tone * 0.055

    # Crisp tactile UI click SFX at exact cursor click moments
    sfx = np.zeros(n_samples, dtype=np.float64)
    for ct in CLICK_TIMES:
        i0 = int(ct * SAMPLE_RATE)
        dur = int(0.045 * SAMPLE_RATE)
        i1 = min(n_samples, i0 + dur)
        lt = np.arange(i1 - i0) / SAMPLE_RATE
        click = np.sin(2.0 * np.pi * 1350.0 * lt) * np.exp(-lt * 140.0)
        sfx[i0:i1] += click * 0.22

    # Soft harmonic chime on scene transitions
    for tt in TRANSITION_TIMES:
        i0 = int(tt * SAMPLE_RATE)
        dur = int(0.6 * SAMPLE_RATE)
        i1 = min(n_samples, i0 + dur)
        lt = np.arange(i1 - i0) / SAMPLE_RATE
        chime = np.sin(2.0 * np.pi * 523.25 * lt) * np.exp(-lt * 6.5)
        sfx[i0:i1] += chime * 0.06

    mix = pad + pulse + sfx

    # Global fade in (0.6s) and fade out (2.0s)
    fade_in = np.minimum(t / 0.6, 1.0)
    fade_out = np.minimum(np.maximum((DURATION - t) / 2.0, 0.0), 1.0)
    mix *= fade_in * fade_out

    # Soft clip & convert to 16-bit stereo PCM
    mix = np.tanh(mix * 1.15) * 0.75
    pcm = (mix * 32767.0).astype(np.int16)
    stereo = np.column_stack([pcm, pcm]).ravel()

    with wave.open(str(output_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(stereo.tobytes())


if __name__ == "__main__":
    out = Path(__file__).parent / "soundtrack.wav"
    generate_soundtrack(out)
    print(f"Generated soundtrack at {out}")
