#!/usr/bin/env python3
# Speed ramp in post: re-times the rendered frames around one music accent without touching the audio.
# The picture eases into slow motion before the accent, snaps into a fast rush at the accent and is back
# on the original timeline at REJOIN, so every other sync point stays where it was.
# usage: python3 tools/ramp.py <segDir> <audioSource> <out4k.mp4> <out1080.mp4>
import sys, subprocess, numpy as np
D, AUD, O4, O2 = sys.argv[1:5]
W, H, FPS, N = 3840, 2160, 60, 823
NA, NH, NB = 378, 431, 463          # start of slow-down (6.30 s), accent (7.18 s), rejoin (7.72 s, the kick)
VMIN, POW = 0.40, 2.5
def speeds(A):
    v = np.ones(N)
    for n in range(NA, NH):
        u = (n + 0.5 - NA) / (NH - NA); v[n] = 1 - (1 - VMIN) * u * u * (3 - 2 * u)
    for n in range(NH, NB):
        u = (n + 0.5 - NH) / (NB - NH); v[n] = 1 + A * (1 - u) ** POW
    return v
lag = (1 - speeds(0)[NA:NH]).sum()
A = lag / ((1 - (np.arange(NH, NB) + 0.5 - NH) / (NB - NH)) ** POW).sum()
v = speeds(A); s = np.concatenate([[0], np.cumsum(v)[:-1]]); s[NB:] = np.arange(NB, N); s[:NA + 1] = np.arange(NA + 1)
if '--print' in sys.argv:
    print(f'lag {lag:.2f} frames, burst peak speed {1 + A:.2f}x')
    for n in range(NA - 1, NB + 2, 3): print(n, round(n / FPS, 3), round(float(s[n]), 2), round(float(v[n]), 2))
    sys.exit()
FS = W * H * 3
dec = subprocess.Popen(['ffmpeg', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', f'{D}/list.txt', '-f', 'rawvideo', '-pix_fmt', 'gbrp', '-'], stdout=subprocess.PIPE, bufsize=FS)
col = ['-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv', '-profile:v', 'high', '-bf', '2', '-g', '60', '-r', str(FPS), '-c:a', 'copy', '-movflags', '+faststart']
cs = 'in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p'
enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'gbrp', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-', '-i', AUD,
    '-filter_complex', f'[0:v]split=2[a][b];[a]scale={cs}[v4];[b]scale=1920:1080:flags=lanczos:{cs}[v2]',
    '-map', '[v4]', '-map', '1:a:0', '-c:v', 'libx264', '-preset', 'medium', '-b:v', '50M', *col, O4,
    '-map', '[v2]', '-map', '1:a:0', '-c:v', 'libx264', '-preset', 'medium', '-crf', '16', *col, O2], stdin=subprocess.PIPE, bufsize=FS)
buf = {}; nxt = 0
def get(i):
    global nxt
    while nxt <= i:
        b = dec.stdout.read(FS); assert len(b) == FS, f'short read at source frame {nxt}'
        buf[nxt] = b; nxt += 1
    return buf[i]
for n in range(N):
    p = float(s[n]); h = max(1.0, 0.7 * float(v[n]))
    if abs(p - round(p)) < 1e-6 and h <= 1.0:
        enc.stdin.write(get(int(round(p))))
    else:
        idx = [i for i in range(int(np.floor(p - h)), int(np.ceil(p + h)) + 1) if 0 <= i < N and 1 - abs(i - p) / h > 1e-3]
        w = np.array([1 - abs(i - p) / h for i in idx]); w = np.round(w / w.sum() * 256).astype(np.int64); w[np.argmax(w)] += 256 - w.sum()
        acc = np.zeros(FS, np.uint16)
        for i, wi in zip(idx, w): acc += np.frombuffer(get(i), np.uint8).astype(np.uint16) * np.uint16(wi)
        enc.stdin.write(((acc + 128) >> 8).astype(np.uint8).tobytes())
    for k in [k for k in buf if k < int(p) - 6]: del buf[k]
    if n % 60 == 0: print('frame', n, flush=True)
enc.stdin.close(); print('encode exit', enc.wait(), flush=True); dec.kill()
