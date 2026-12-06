"""8D audio engine: moves a song in a circle around the listener's head.

Works block by block so settings can change while the song plays.
Each block goes through:
  1. mono mix of the input
  2. muffling when the sound is behind you (simple low-pass)
  3. per-ear gain + interaural time delay (the far ear hears it later and quieter)
  4. distance attenuation
  5. stereo reverb (FFT convolution with a generated room impulse)
"""
import numpy as np

MAX_ITD = 0.00066  # seconds: the extra time sound takes to reach the far ear
HIST = 64          # samples of history kept between blocks (covers the ITD delay)
LP_TAPS = 6        # length of the box low-pass used for the "behind you" muffle


def make_impulse(sr, seconds=1.8, predelay=0.015, seed=7):
    """Stereo room impulse: decorrelated noise with an exponential decay (about -60 dB at the end)."""
    rng = np.random.default_rng(seed)
    n = int(sr * seconds)
    t = np.arange(n) / sr
    env = np.exp(-6.9 * t / seconds)
    ir = rng.standard_normal((n, 2)).astype(np.float32) * env[:, None].astype(np.float32)
    ir = np.concatenate([np.zeros((int(sr * predelay), 2), np.float32), ir])
    ir /= np.sqrt((ir ** 2).sum(axis=0, keepdims=True))  # unit energy per ear
    return ir


class Orbit8D:
    def __init__(self, sr, lap=8.0, distance=2.0, reverb=0.3, volume=1.0):
        self.sr = sr
        self.lap = lap            # seconds per full circle
        self.distance = distance  # metres from the head (0.5 - 5)
        self.reverb = reverb      # 0 - 1
        self.volume = volume      # output gain, 0 - 2
        self.bypass = False
        self.ir = make_impulse(sr)
        self._ir_fft = {}
        self.reset(0.0)

    def reset(self, phase=None):
        if phase is not None:
            self.phase = phase % (2 * np.pi)
        self.hist_raw = np.zeros(LP_TAPS, np.float32)
        self.hist_src = np.zeros(HIST, np.float32)
        self.tail = np.zeros((0, 2), np.float32)

    def _reverb(self, dry):
        n, m = len(dry), len(self.ir)
        size = 1 << int(np.ceil(np.log2(n + m - 1)))
        if size not in self._ir_fft:
            self._ir_fft[size] = np.fft.rfft(self.ir, size, axis=0)
        y = np.fft.irfft(np.fft.rfft(dry, size, axis=0) * self._ir_fft[size], size, axis=0)[: n + m - 1]
        y[: len(self.tail)] += self.tail
        self.tail = y[n:].astype(np.float32)
        return y[:n]

    def process(self, block):
        """block: float32 array (n, 2) in [-1, 1]. Returns the processed (n, 2) block."""
        n = len(block)
        theta = self.phase + 2 * np.pi * np.arange(n) / self.sr / self.lap
        self.phase = (self.phase + 2 * np.pi * n / self.sr / self.lap) % (2 * np.pi)
        if self.bypass or n == 0:
            self.reset()
            return np.clip(block * self.volume, -1, 1).astype(np.float32)

        x = np.sin(theta)   # +1 = right ear side
        z = np.cos(theta)   # +1 = in front, -1 = behind

        mono = block.mean(axis=1).astype(np.float32)

        # 2. muffle when behind
        raw = np.concatenate([self.hist_raw, mono])
        cs = np.cumsum(np.concatenate([[0.0], raw]))
        lp = ((cs[LP_TAPS:] - cs[:-LP_TAPS]) / LP_TAPS)[1:]  # aligned to mono
        self.hist_raw = raw[-LP_TAPS:]
        back = np.clip(-z, 0, 1) * 0.7
        src = mono * (1 - back) + lp * back

        # 3. per-ear delay (fractional) and gain
        ext = np.concatenate([self.hist_src, src.astype(np.float32)])
        self.hist_src = ext[-HIST:]
        idx = HIST + np.arange(n)
        maxd = MAX_ITD * self.sr

        def delayed(d):
            pos = idx - d
            i0 = np.minimum(np.floor(pos).astype(int), len(ext) - 2)
            f = pos - i0
            return ext[i0] * (1 - f) + ext[i0 + 1] * f

        left = delayed(np.clip(x, 0, 1) * maxd)    # source on the right -> left ear is late
        right = delayed(np.clip(-x, 0, 1) * maxd)
        gl = 0.25 + 0.75 * np.sqrt((1 - x) / 2)
        gr = 0.25 + 0.75 * np.sqrt((1 + x) / 2)
        # far ear is also duller (head shadow)
        lp_ext = (ext[HIST:] + ext[HIST - 1:-1]) * 0.5
        left = left * (1 - 0.4 * np.clip(x, 0, 1)) + lp_ext * 0.4 * np.clip(x, 0, 1)
        right = right * (1 - 0.4 * np.clip(-x, 0, 1)) + lp_ext * 0.4 * np.clip(-x, 0, 1)

        # 4. distance
        g = 1.0 / (0.4 + 0.3 * self.distance)
        dry = np.stack([left * gl, right * gr], axis=1).astype(np.float32) * g

        # 5. reverb (further away = more room sound)
        wet_gain = self.reverb * (0.5 + 0.12 * self.distance)
        wet = self._reverb(dry)
        out = dry * (1 - 0.35 * self.reverb) + wet * wet_gain
        # 8D processing loses some loudness (mono fold + split between ears); make it back up
        return np.tanh(out * 1.35 * self.volume).astype(np.float32)


def render(audio, sr, lap, distance, reverb, volume=1.0, block_sec=0.5, progress=None):
    """Process a whole song (float32 (n, 2)) and return the 8D version, including the reverb tail."""
    eng = Orbit8D(sr, lap, distance, reverb, volume)
    step = int(sr * block_sec)
    padded = np.concatenate([audio, np.zeros((int(sr * 2), 2), np.float32)])
    out = np.empty_like(padded)
    for i in range(0, len(padded), step):
        out[i:i + step] = eng.process(padded[i:i + step])
        if progress:
            progress(min(1.0, (i + step) / len(padded)))
    return out


def make_demo(sr=44100, seconds=16):
    """A short synth loop so the app has something to play before you load a song."""
    t = np.arange(sr * seconds) / sr
    beat = 60 / 96
    chords = np.array([[220, 261.63, 329.63], [174.61, 220, 261.63], [196, 246.94, 293.66], [164.81, 207.65, 246.94]])
    ch = chords[(t // (beat * 4)).astype(int) % 4]
    s = (np.sin(2 * np.pi * ch * t[:, None]) * 0.07 + np.sin(2 * np.pi * ch * 2.003 * t[:, None]) * 0.02).sum(axis=1)
    bt = t % beat
    s += np.sin(2 * np.pi * (50 + 90 * np.exp(-bt * 30)) * bt) * np.exp(-bt * 9) * 0.5
    ht = (t + beat / 2) % beat
    s += np.random.default_rng(1).uniform(-1, 1, len(t)) * np.exp(-ht * 60) * 0.12
    mel = np.array([440, 523.25, 659.25, 587.33, 523.25, 440, 392, 329.63])[(t // (beat / 2)).astype(int) % 8]
    s += np.sin(2 * np.pi * mel * t) * np.exp(-(t % (beat / 2)) * 6) * 0.12
    s = (s * 0.8).astype(np.float32)
    return np.stack([s, s], axis=1)
