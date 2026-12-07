#!/usr/bin/env python3
"""Build the Astral Age Sprint video: 60 s vertical 1080x1920 MP4.

Everything is original: 8 AI-generated stills (assets/shot-N.webp, made for
this entry), slow Ken Burns motion + crossfades via ffmpeg, and a fully
synthesized 80s New Age pad + bell arpeggio soundtrack (numpy, fixed
frequencies, seeded noise -- no borrowed audio, no randomness at runtime).

Run:  python3 build_video.py
Writes: audio.wav, video.mp4 (next to this script).
Requires: ffmpeg + ffprobe on PATH, numpy.
"""
import os
import subprocess
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "work")
FPS = 30
SHOT_LEN = 8.2          # seconds per shot
XFADE = 0.8             # crossfade seconds
N_SHOTS = 8
TOTAL = SHOT_LEN + (N_SHOTS - 1) * (SHOT_LEN - XFADE)  # 60.0 s
SR = 44100

SHOTS = [
    ("shot-1.webp", "in"),    # opening: traveller + golden sigil
    ("shot-2.webp", "out"),   # chrome geometry
    ("shot-3.webp", "in"),    # sigil mandala
    ("shot-4.webp", "out"),   # crystal bridge
    ("shot-5.webp", "in"),    # climax light burst
    ("shot-6.webp", "out"),   # light portal
    ("shot-7.webp", "in"),    # ringed planet
    ("shot-8.webp", "out"),   # closing: traveller remembered, star orb
]


def build_audio(path):
    """Synthesize a 60 s New Age pad + bell arpeggio, stereo 16-bit WAV."""
    t = np.arange(int(SR * TOTAL)) / SR
    stereo = np.zeros((2, len(t)))

    # Chord pads: Am9 - Fmaj7 - Cmaj7 - Em7, one per 15 s, crossfaded.
    chords = [
        [110.00, 130.81, 164.81, 196.00, 246.94],   # Am9
        [87.31, 110.00, 130.81, 164.81, 220.00],   # Fmaj7
        [65.41, 98.00, 123.47, 164.81, 246.94],    # Cmaj7
        [82.41, 98.00, 123.47, 146.83, 246.94],    # Em7
    ]
    seg = TOTAL / len(chords)
    for ci, freqs in enumerate(chords):
        start = ci * seg - 2.5
        end = (ci + 1) * seg + 2.5
        i0 = max(0, int(start * SR))
        i1 = min(len(t), int(end * SR))
        tt = t[i0:i1]
        # raised-cosine fade in/out over 2.5 s at each edge
        env = np.ones(i1 - i0)
        fade = int(2.5 * SR)
        env[:fade] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(fade) / fade)
        env[-fade:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(fade) / fade)
        # slow swell inside the chord
        env *= 0.85 + 0.15 * np.sin(2 * np.pi * (tt - tt[0]) / seg)
        for fi, f in enumerate(freqs):
            amp = 0.055 if fi < 3 else 0.035
            for ch, det in ((0, 1.0015), (1, 0.9985)):
                stereo[ch, i0:i1] += amp * env * np.sin(
                    2 * np.pi * f * det * tt + fi * 0.7)

    # Bell arpeggio: A minor pentatonic, fixed melody, 1.875 s apart.
    melody = [440.00, 523.25, 587.33, 659.25, 523.25, 783.99, 659.25, 587.33,
              440.00, 659.25, 880.00, 783.99, 659.25, 587.33, 523.25, 440.00,
              523.25, 659.25, 783.99, 880.00, 783.99, 659.25, 587.33, 523.25,
              659.25, 523.25, 440.00, 587.33, 659.25, 523.25, 440.00, 523.25]
    for ni, f in enumerate(melody):
        t0 = 1.0 + ni * 1.875
        i0 = int(t0 * SR)
        i1 = min(len(t), i0 + int(2.5 * SR))
        tt = t[i0:i1] - t0
        decay = np.exp(-tt / 1.1)
        ch = ni % 2
        stereo[ch, i0:i1] += 0.16 * decay * np.sin(2 * np.pi * f * tt)
        stereo[ch, i0:i1] += 0.05 * decay * np.sin(2 * np.pi * f * 2.76 * tt)

    # Soft shimmer: seeded noise, one-pole lowpass, very quiet.
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(len(t))
    lp = np.zeros(len(t))
    a = 0.06
    for i in range(1, len(t)):
        lp[i] = lp[i - 1] + a * (noise[i] - lp[i - 1])
    shimmer = lp * (0.6 + 0.4 * np.sin(2 * np.pi * 0.05 * t))
    stereo[0] += 0.012 * shimmer
    stereo[1] += 0.012 * shimmer

    # Master fade in/out + normalize.
    env = np.ones(len(t))
    fi = int(2.0 * SR)
    env[:fi] = 0.5 - 0.5 * np.cos(np.pi * np.arange(fi) / fi)
    fo = int(3.0 * SR)
    env[-fo:] = 0.5 + 0.5 * np.cos(np.pi * np.arange(fo) / fo)
    stereo *= env
    peak = np.max(np.abs(stereo))
    stereo *= 0.85 / peak
    pcm = np.clip(stereo.T * 32767, -32768, 32767).astype('<i2')

    import wave
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("wrote", path)


def run(cmd):
    print("+", " ".join(cmd))
    subprocess.run(cmd, check=True)


def build_video(audio_path, out_path):
    os.makedirs(WORK, exist_ok=True)
    shot_files = []
    for i, (name, direction) in enumerate(SHOTS):
        src = os.path.join(HERE, "assets", name)
        dst = os.path.join(WORK, "shot-%d.mp4" % (i + 1))
        if direction == "in":
            z = "min(1+0.00045*on,1.11)"
        else:
            z = "max(1.11-0.00045*on,1.0)"
        vf = ("scale=1296:2304,zoompan=z='%s':x='iw/2-(iw/zoom/2)':"
              "y='ih/2-(ih/zoom/2)':d=%d:s=1080x1920:fps=%d,"
              "format=yuv420p,setsar=1" % (z, int(SHOT_LEN * FPS), FPS))
        run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", vf,
             "-frames:v", str(int(SHOT_LEN * FPS)),
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-an", dst])
        shot_files.append(dst)

    # Crossfade chain: offsets 7.4, 14.8, ... 51.8
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f in shot_files:
        cmd += ["-i", f]
    cmd += ["-i", audio_path]
    filt = []
    cur = "[0:v]"
    for k in range(1, N_SHOTS):
        off = k * (SHOT_LEN - XFADE)
        filt.append("%s[%d:v]xfade=transition=fade:duration=%.1f:offset=%.1f[x%d]"
                    % (cur, k, XFADE, off, k))
        cur = "[x%d]" % k
    filt.append("%sformat=yuv420p[vout]" % cur)
    cmd += ["-filter_complex", ";".join(filt),
            "-map", "[vout]", "-map", "%d:a" % N_SHOTS,
            "-c:v", "libx264", "-preset", "medium", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-r", str(FPS),
            "-t", str(TOTAL), "-movflags", "+faststart", out_path]
    run(cmd)
    print("wrote", out_path)


def main():
    audio = os.path.join(HERE, "audio.wav")
    out = os.path.join(HERE, "video.mp4")
    build_audio(audio)
    build_video(audio, out)
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration,size:stream=codec_name,width,height,r_frame_rate",
         "-of", "default=noprint_wrappers=1", out],
        capture_output=True, text=True, check=True)
    print(probe.stdout)


if __name__ == "__main__":
    main()
