"""江南十二境 · 后期合成：调色、柔光、暗角、颗粒、题字、淡出，并与原始 BGM 封装为 MP4。

    python3 post.py --frames output/frames --audio audio/bgm.m4a --out output/jiangnan_shier_jing_720p24.mp4 [--upscale 1920x1080]
    python3 post.py --frames output/frames --still 640 --out preview/title.png        # 只导出一帧检查
"""
import sys, os, argparse, subprocess, math
import numpy as np
from scipy.ndimage import gaussian_filter
from PIL import Image, ImageDraw, ImageFont, ImageFilter

FPS = 24; DURATION = 27.144
TITLE_IN = (25.25, 26.45)          # 题字淡入（收束段之后、最后一击之前完成）
FADE_OUT = (26.80, 27.10)          # 尾帧渐隐
KAI = '/usr/share/fonts/truetype/arphic/ukai.ttc'
SERIF = '/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'


def sm(x, a, b):
    t = min(max((x - a) / (b - a), 0.0), 1.0); return t * t * (3 - 2 * t)


def make_title(w, h):
    """竖排题字 + 朱文小印 + 极小的英文副题，返回 RGBA float（预乘前）。"""
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    s = h / 720.0
    try: f = ImageFont.truetype(KAI, int(44 * s), index=0)
    except Exception: f = ImageFont.load_default()
    try: fs = ImageFont.truetype(SERIF, int(10.5 * s))
    except Exception: fs = ImageFont.load_default()
    x = int(w * 0.888); y = int(h * 0.235); step = int(61 * s)
    for i, ch in enumerate('江南十二境'):
        bb = d.textbbox((0, 0), ch, font=f); cw = bb[2] - bb[0]
        d.text((x - cw / 2 - bb[0], y + i * step), ch, font=f, fill=(240, 231, 208, 255))
    ys = y + 5 * step + int(12 * s); r = int(15 * s)     # 小印
    d.rounded_rectangle((x - r, ys, x + r, ys + 2 * r), radius=int(3 * s), fill=(168, 44, 34, 235))
    try: fz = ImageFont.truetype(KAI, int(21 * s), index=0)
    except Exception: fz = f
    bb = d.textbbox((0, 0), '境', font=fz)
    d.text((x - (bb[2] - bb[0]) / 2 - bb[0], ys + r - (bb[3] - bb[1]) / 2 - bb[1]), '境', font=fz, fill=(244, 226, 205, 255))
    txt = 'T W E L V E   R E A L M S   O F   J I A N G N A N'
    tw = d.textlength(txt, font=fs)
    tim = Image.new('RGBA', (int(tw) + 8, int(18 * s)), (0, 0, 0, 0)); ImageDraw.Draw(tim).text((4, 2), txt, font=fs, fill=(214, 206, 188, 200))
    tim = tim.rotate(-90, expand=True)
    im.alpha_composite(tim, (x - int(46 * s) - tim.width // 2, y + int(4 * s)))
    arr = np.asarray(im, np.float32) / 255.0
    sh = np.asarray(im.split()[3].filter(ImageFilter.GaussianBlur(5 * s)), np.float32) / 255.0   # 柔和投影，保证云上可读
    return arr[..., :3], arr[..., 3], sh


def grade(img, t, rng, title=None):
    """img: float32 HxWx3（显示空间 0..1）。"""
    h, w = img.shape[:2]
    # 高光柔光（灯笼、烛火、金属高光的晕）
    hi = np.clip(img - 0.72, 0, None)
    glow = gaussian_filter(hi, sigma=(h / 60.0, h / 60.0, 0)) * 0.9 + gaussian_filter(hi, sigma=(h / 16.0, h / 16.0, 0)) * 0.5
    img = 1 - (1 - np.clip(img, 0, 1)) * (1 - np.clip(glow, 0, 1))
    # 轻微 S 曲线 + 暗部略偏青、亮部略偏暖
    img = img + 0.28 * (img * img * (3 - 2 * img) - img)
    lum = img.mean(-1, keepdims=True)
    img = img + (1 - lum) * np.array([-0.006, 0.002, 0.008], np.float32) + lum * np.array([0.012, 0.004, -0.010], np.float32)
    # 暗角
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    r = np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)) / math.sqrt(2)
    img = img * (1 - 0.26 * r ** 2.4)[..., None]
    if title is not None:
        a = sm(t, *TITLE_IN)
        if a > 0:
            rgb, al, sh = title
            img = img * (1 - 0.55 * a * sh[..., None])
            img = img * (1 - a * al[..., None]) + rgb * (a * al[..., None])
    img = img * (1 - sm(t, *FADE_OUT)) * sm(t, -0.02, 0.2)
    # 细颗粒 + 抖动，避免雾色渐变出现色带
    g = rng.normal(0, 0.0045, (h, w, 1)).astype(np.float32)
    img = img + g * (0.6 + 0.8 * (1 - img.mean(-1, keepdims=True)))
    img = img + (rng.random((h, w, 3), dtype=np.float32) - 0.5) / 255.0
    return np.clip(img, 0, 1)


def read_png16(path):
    p = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'rawvideo', '-pix_fmt', 'rgb48le', '-'], capture_output=True, check=True)
    im = Image.open(path); w, h = im.size
    return np.frombuffer(p.stdout, np.uint16).reshape(h, w, 3).astype(np.float32) / 65535.0


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--frames', default='output/frames'); ap.add_argument('--audio', default='audio/bgm.m4a')
    ap.add_argument('--out', default='output/jiangnan_shier_jing_720p24.mp4'); ap.add_argument('--upscale', default='')
    ap.add_argument('--still', type=int, default=-1); ap.add_argument('--no-title', action='store_true'); ap.add_argument('--crf', type=int, default=15)
    ap.add_argument('--n', type=int, default=int(DURATION * FPS))
    a = ap.parse_args()
    files = [f'{a.frames}/f{f:04d}.png' for f in range(a.n)]
    first = next(p for p in files if os.path.exists(p)); w, h = Image.open(first).size
    title = None if a.no_title else make_title(w, h)
    rng = np.random.default_rng(12)
    if a.still >= 0:
        img = grade(read_png16(files[a.still]), a.still / FPS if a.still < 600 else 26.6, rng, title)
        Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(a.out); print('saved', a.out); sys.exit(0)
    missing = [p for p in files if not os.path.exists(p)]
    if missing: print(f'[post] WARNING: {len(missing)} frames missing, e.g. {missing[0]} — they will repeat the previous frame')
    vf = []
    if a.upscale: vf = ['-vf', f'scale={a.upscale.replace("x", ":")}:flags=lanczos,unsharp=5:5:0.35:5:5:0.0']
    cmd = ['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(FPS), '-i', '-', '-i', a.audio,
           '-map', '0:v', '-map', '1:a', *vf, '-c:v', 'libx264', '-preset', 'slow', '-crf', str(a.crf), '-pix_fmt', 'yuv420p',
           '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-c:a', 'copy', '-movflags', '+faststart', a.out]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    last = None
    for f, p in enumerate(files):
        if os.path.exists(p): last = read_png16(p)
        img = grade(last.copy(), f / FPS, rng, title)
        enc.stdin.write((img * 255 + 0.5).astype(np.uint8).tobytes())
        if f % 48 == 0: print(f'[post] {f}/{len(files)}', flush=True)
    enc.stdin.close(); enc.wait()
    print('[post] wrote', a.out, f'{os.path.getsize(a.out) / 1e6:.1f} MB')
