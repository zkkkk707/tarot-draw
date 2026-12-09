#!/usr/bin/env python3
"""Objective checks on a rendered film: frame count, motion-energy profile against the music event table,
frame-to-frame luminance steps (flicker / pops), frozen or black frames, and audio stream identity with the source.
usage: python3 tools/qc.py <film.mp4> [<reference.mov>]"""
import subprocess, sys, json, hashlib
import numpy as np
film = sys.argv[1]; ref = sys.argv[2] if len(sys.argv) > 2 else None
EV = {'START': 0.10, 'OPEN': 3.45, 'MID': 5.82, 'HIT': 7.12, 'PRE': 7.25, 'DROP': 7.72, 'REVEAL': 9.62, 'FINAL': 11.53, 'END': 13.43}
def probe(f): return json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', f], capture_output=True, text=True).stdout)
P = probe(film); v = [s for s in P['streams'] if s['codec_type'] == 'video'][0]; a = [s for s in P['streams'] if s['codec_type'] == 'audio'][0]
print(f"video: {v['codec_name']} {v['profile']} {v['width']}x{v['height']} {v['r_frame_rate']} fps, {v['nb_frames']} frames, {float(v['duration']):.3f} s, {v['pix_fmt']}, {int(v.get('bit_rate', 0)) / 1e6:.1f} Mb/s")
print(f"audio: {a['codec_name']} {a['sample_rate']} Hz {a['channels']} ch, {float(a['duration']):.3f} s, {int(a.get('bit_rate', 0)) / 1e3:.0f} kb/s")
def audio_md5(f): return hashlib.md5(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-map', '0:a:0', '-c', 'copy', '-f', 'adts', '-'], capture_output=True).stdout).hexdigest()
if ref: m1, m2 = audio_md5(film), audio_md5(ref); print('audio packets identical to reference:', m1 == m2, m1[:12], m2[:12])
W, H = 192, 108
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', film, '-vf', f'scale={W}:{H}:flags=area', '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
A = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.float32); n = len(A); fps = 60.0
d = np.abs(A[1:] - A[:-1]).mean(axis=(1, 2)); lum = A.mean(axis=(1, 2)); dl = np.abs(np.diff(lum))
print(f'decoded frames: {n}; mean luma {lum.min():.1f}..{lum.max():.1f}; first frame {lum[0]:.1f}, last frame {lum[-1]:.1f}')
print(f'frozen pairs (diff < 0.02): {(d < 0.02).sum()};  black frames (luma < 3): {(lum < 3).sum()}')
print(f'largest luma step between frames: {dl.max():.2f} at f{int(dl.argmax()) + 1} (t={(dl.argmax() + 1) / fps:.2f}s)')
# pops: a frame whose motion energy is far above both neighbours
r = d[1:-1] / (np.maximum(d[:-2], d[2:]) + 0.25); k = np.argsort(r)[::-1][:5]
print('single-frame motion spikes (ratio to neighbours):', ', '.join(f'f{i + 2} t={(i + 2) / fps:.2f} x{r[i]:.2f}' for i in k))
print('motion energy around the music events (mean of 0.3 s before -> 0.3 s after):')
for name, t in EV.items(): f = int(round(t * fps)); b = d[max(f - 18, 0):f].mean(); c = d[f:min(f + 18, n - 1)].mean(); print(f'  {name:7s} {t:5.2f}s  {b:5.2f} -> {c:5.2f}')
print('motion energy, 0.5 s bins:')
for k in range(0, n - 1, 30): print(f'  {k / fps:5.2f}s {d[k:k + 30].mean():5.2f} ' + '#' * int(d[k:k + 30].mean() * 4))
print(f'last 0.5 s motion energy: {d[-30:].mean():.2f} (rest position), final 5 frames: {d[-5:].round(2).tolist()}')
