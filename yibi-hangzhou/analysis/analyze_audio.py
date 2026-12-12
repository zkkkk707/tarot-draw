"""音轨分析：波形能量、瞬态(onset)、节拍、频段变化、乐句/段落边界 → analysis/music_events.json"""
import json, sys, numpy as np, librosa
FPS = 60
y, sr = librosa.load(sys.argv[1] if len(sys.argv) > 1 else "audio/source.wav", sr=44100, mono=True)
dur = len(y) / sr
hop = 441  # 10ms
rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
def band(lo, hi): return S[(freqs >= lo) & (freqs < hi)].mean(axis=0)
low, mid, high = band(20, 200), band(200, 2000), band(2000, 16000)
onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
onsets = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=hop, units="time", backtrack=False)
tempo, beats = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=hop, units="time")
t = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
# 段落边界：基于 chroma+mfcc 的自相似新颖度
feat = np.vstack([librosa.feature.mfcc(y=y, sr=sr, hop_length=hop, n_mfcc=13), librosa.feature.chroma_stft(S=S**2, sr=sr)])
feat = librosa.util.normalize(feat, axis=1)
# 平滑到 ~0.25s 
k = 25
featS = np.array([np.convolve(f, np.ones(k)/k, mode="same") for f in feat])
nov = np.zeros(featS.shape[1]); w = 100  # ±1s 窗
for i in range(w, featS.shape[1]-w):
    a = featS[:, i-w:i].mean(1); b = featS[:, i:i+w].mean(1)
    nov[i] = np.linalg.norm(a-b)
peaks = librosa.util.peak_pick(nov, pre_max=80, post_max=80, pre_avg=100, post_avg=100, delta=0.02, wait=150)
def smooth(x, n=50): return np.convolve(x, np.ones(n)/n, mode="same")
rmsS = smooth(rms)
strong = sorted([(float(onset_env[librosa.time_to_frames(o, sr=sr, hop_length=hop)]), float(o)) for o in onsets], reverse=True)[:25]
out = {
  "duration_s": dur, "samples": len(y), "sr": sr, "fps": FPS, "total_frames_60fps": int(round(dur*FPS)),
  "tempo_bpm": float(np.atleast_1d(tempo)[0]),
  "beats_s": [round(float(b), 3) for b in beats],
  "onsets_s": [round(float(o), 3) for o in onsets],
  "strongest_onsets": [{"t": round(o, 3), "frame": int(round(o*FPS)), "strength": round(s, 2)} for s, o in sorted(strong, key=lambda x: x[1])],
  "section_boundaries_s": [round(float(t[p]), 3) for p in peaks],
  "energy_per_half_second": [{"t": round(i*0.5, 1), "rms": round(float(rms[int(i*50):int(i*50)+50].mean()), 4),
      "low": round(float(low[int(i*50):int(i*50)+50].mean()), 3), "mid": round(float(mid[int(i*50):int(i*50)+50].mean()), 3),
      "high": round(float(high[int(i*50):int(i*50)+50].mean()), 3)} for i in range(int(dur*2))],
}
json.dump(out, open("analysis/music_events.json", "w"), ensure_ascii=False, indent=1)
# 波形/频谱图
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
fig, ax = plt.subplots(4, 1, figsize=(18, 10), sharex=True)
ax[0].plot(np.linspace(0, dur, len(y)), y, lw=.3); ax[0].set_title("waveform")
librosa.display.specshow(librosa.amplitude_to_db(S, ref=np.max), sr=sr, hop_length=hop, x_axis="time", y_axis="log", ax=ax[1])
ax[2].plot(t, rmsS/rmsS.max(), label="rms"); ax[2].plot(t, smooth(low)/smooth(low).max(), label="low"); ax[2].plot(t, smooth(high)/smooth(high).max(), label="high"); ax[2].legend()
ax[3].plot(t[:len(onset_env)], onset_env, lw=.6); ax[3].plot(t, nov/nov.max()*onset_env.max(), "r", lw=1)
for p in peaks: 
    for a in ax: a.axvline(t[p], color="r", ls="--", lw=.8)
for b in beats: ax[3].axvline(b, color="g", lw=.3)
ax[3].set_xticks(np.arange(0, dur, 1))
plt.tight_layout(); plt.savefig("analysis/audio_analysis.png", dpi=80)
print(json.dumps({k: out[k] for k in ["duration_s", "samples", "tempo_bpm", "section_boundaries_s", "strongest_onsets"]}, indent=0))
print("beats", out["beats_s"])
for e in out["energy_per_half_second"]: print(e["t"], e["rms"], e["low"], e["mid"], e["high"])
