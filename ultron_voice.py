import asyncio, edge_tts, miniaudio, numpy as np, sounddevice as sd
VOICE = "en-US-ChristopherNeural"
RATE = "+15%"
PITCH = "-18Hz"

def apply_ultron_voice_warp(audio, sr=24000, intensity=0.50):
    if audio.size == 0: return audio
    dry = audio.astype(np.float32)
    d1 = int(0.0085 * sr); comb1 = np.zeros_like(dry)
    if len(dry) > d1: comb1[d1:] = dry[:-d1] * 0.38
    d2 = int(0.0132 * sr); comb2 = np.zeros_like(dry)
    if len(dry) > d2: comb2[d2:] = -dry[:-d2] * 0.24
    hw = np.clip(dry, 0, None); step = max(2, int(sr / 350))
    se = np.convolve(hw, np.ones(step)/step, mode="same") if len(hw) > step else hw
    so = np.sin(np.pi * np.cumsum(se) / sr * 90.0) * 0.16
    wet = dry + comb1 + comb2 + so
    sat = np.tanh(wet * 1.30) / 1.30
    res = (1.0 - intensity) * dry + intensity * sat
    pk = np.max(np.abs(res))
    if pk > 1e-4: res = res / pk * 0.90
    return res.astype(np.float32)

async def _synthesize(text):
    data = bytearray()
    async for chunk in edge_tts.Communicate(text, VOICE, rate=RATE, pitch=PITCH).stream():
        if chunk["type"] == "audio": data.extend(chunk["data"])
    return bytes(data)

def speak(text, on_level=None):
    audio = miniaudio.decode(asyncio.run(_synthesize(text)), output_format=miniaudio.SampleFormat.FLOAT32, nchannels=1)
    sr = audio.sample_rate
    samples = apply_ultron_voice_warp(np.array(audio.samples, dtype=np.float32), sr)
    pad = np.zeros(int(0.25 * sr), dtype=np.float32)
    samples = np.concatenate([pad, samples, pad])
    with sd.OutputStream(samplerate=sr, channels=1, dtype="float32") as out:
        for i in range(0, len(samples), 1024):
            chunk = samples[i:i+1024]
            if on_level: on_level(min(1.0, float(np.sqrt(np.mean(chunk**2))) * 4.0))
            out.write(chunk.reshape(-1, 1))
    if on_level: on_level(0.0)
