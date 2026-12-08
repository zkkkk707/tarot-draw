"""江南十二境 · BGM 分析：时长、分段能量、节拍、强起音、结构分段。

    ffmpeg -i audio/bgm.m4a -ac 1 -ar 22050 /tmp/bgm_mono.wav
    python3 tools/analyze_music.py /tmp/bgm_mono.wav

打印的结果经人工核对后固化为 jn/timeline.py 顶部的事件常量（HIT0 … END）。
需要 librosa、matplotlib（仅分析用，渲染不依赖）。
"""
import numpy as np, librosa, json, sys
y, sr = librosa.load(sys.argv[1], sr=22050, mono=True)
dur = len(y)/sr
print("dur", round(dur,3))
hop=256
rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=hop)[0]
t = librosa.frames_to_time(np.arange(len(rms)), sr=sr, hop_length=hop)
db = 20*np.log10(rms+1e-6)
# effective start/end
thr = db.max()-45
act = np.where(db>thr)[0]
print("effective", round(t[act[0]],3), round(t[act[-1]],3))
S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))**2
f = librosa.fft_frequencies(sr=sr, n_fft=2048)
bands = {"sub(20-80)":(20,80),"bass(80-250)":(80,250),"lowmid(250-1k)":(250,1000),"mid(1k-4k)":(1000,4000),"high(4k-11k)":(4000,11025)}
be = {k: 10*np.log10(S[(f>=a)&(f<b)].sum(0)+1e-9) for k,(a,b) in bands.items()}
print("\n-- per 0.5s: rms dB | band energies dB")
for s in np.arange(0, dur, 0.5):
    m=(t>=s)&(t<s+0.5)
    if m.sum()==0: continue
    print(f"{s:5.1f}  rms {db[m].mean():6.1f} pk {db[m].max():6.1f} | " + " ".join(f"{k.split('(')[0]} {v[m].mean():6.1f}" for k,v in be.items()))
oenv = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop)
tempo, beats = librosa.beat.beat_track(onset_envelope=oenv, sr=sr, hop_length=hop)
bt = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
print("\ntempo", tempo, "beats", np.round(bt,3).tolist())
on = librosa.onset.onset_detect(onset_envelope=oenv, sr=sr, hop_length=hop, backtrack=False)
ot = librosa.frames_to_time(on, sr=sr, hop_length=hop)
strength = oenv[on]
order = np.argsort(-strength)
print("\ntop onsets (time, strength):")
for i in sorted(order[:30], key=lambda i: ot[i]):
    print(f"  {ot[i]:6.3f}  {strength[i]:6.2f}")
# low-band onsets (kick)
Sl = librosa.feature.melspectrogram(y=y, sr=sr, n_fft=2048, hop_length=hop, fmax=150, n_mels=8)
ol = librosa.onset.onset_strength(S=librosa.power_to_db(Sl), sr=sr, hop_length=hop)
onl = librosa.onset.onset_detect(onset_envelope=ol, sr=sr, hop_length=hop)
print("\nlow-band onsets:", np.round(librosa.frames_to_time(onl, sr=sr, hop_length=hop),3).tolist())
# structural segmentation
mf = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=13, hop_length=hop)
ch = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
feat = np.vstack([librosa.util.normalize(mf,axis=1), librosa.util.normalize(ch,axis=1)])
for k in (4,5,6,7):
    b = librosa.segment.agglomerative(feat, k)
    print(f"segments k={k}:", np.round(librosa.frames_to_time(b, sr=sr, hop_length=hop),2).tolist())
# novelty via spectral flux smoothed over 1s
flux = np.convolve(oenv, np.ones(int(sr/hop*0.25))/int(sr/hop*0.25), mode='same')
cent = librosa.feature.spectral_centroid(y=y, sr=sr, hop_length=hop)[0]
# （中间特征可按需 np.savez 存盘）
