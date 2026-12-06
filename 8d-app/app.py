"""8D Orbit — turn any song into 8D audio.

Run:   python app.py            (starts with a demo loop)
       python app.py song.mp3   (opens a song straight away)

Keys:  Space play/pause · O open · B compare original · E export WAV · M export MP3
       Left/Right seek 5 s
You can also drag a song file onto the window.
"""
import math
import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave

import numpy as np
import pygame

from engine import Orbit8D, make_demo, render

W, H = 1040, 660
VIEW = pygame.Rect(16, 60, 620, 448)      # orbit display
WAVE = pygame.Rect(16, 522, W - 32, 92)   # waveform / seek
PANEL_X = 664                             # left edge of the control column

# graphite body, recessed displays, amber indicator light
BG = (30, 31, 33)
WELL = (19, 20, 21)
RAISED = (45, 46, 50)
RAISED_HI = (56, 57, 62)
LINE = (62, 64, 68)
FG = (234, 231, 226)
MUTED = (146, 143, 137)
DIM = (92, 90, 86)
AMBER = (240, 164, 50)
AMBER_DARK = (40, 26, 8)

CHUNK_SEC = 0.2


# ---------------------------------------------------------------- helpers
FROZEN = getattr(sys, "frozen", False)          # True when running as the built .exe
HERE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
# keep ffmpeg from flashing a console window on Windows
NO_WINDOW = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def find_ffmpeg():
    """ffmpeg on PATH, or the copy bundled with the imageio-ffmpeg package (included in the .exe)."""
    ff = shutil.which("ffmpeg")
    if ff:
        return ff
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


# ---------------------------------------------------------------- audio I/O
def load_song(path, sr):
    """Decode any audio file to float32 stereo at the mixer's sample rate."""
    try:
        snd = pygame.mixer.Sound(path)
        arr = pygame.sndarray.array(snd)
        if arr.ndim == 1:
            arr = np.stack([arr, arr], axis=1)
        return (arr[:, :2].astype(np.float32) / 32768.0)
    except Exception:
        ff = find_ffmpeg()
        if not ff:
            raise
        raw = subprocess.run([ff, "-v", "error", "-i", path, "-f", "s16le", "-ac", "2", "-ar", str(sr), "-"],
                             capture_output=True, check=True, **NO_WINDOW).stdout
        return np.frombuffer(raw, np.int16).reshape(-1, 2).astype(np.float32) / 32768.0


def waveform_peaks(audio, columns):
    """Loudest sample in each screen column, for the seek bar."""
    mono = np.abs(audio).max(axis=1)
    edges = np.linspace(0, len(mono), columns + 1).astype(int)
    peaks = np.maximum.reduceat(mono, edges[:-1]) if len(mono) else np.zeros(columns)
    return peaks / max(peaks.max(), 1e-6)


def free_path(base, ext):
    """'song (8D).wav', or 'song (8D 2).wav' if that already exists, and so on."""
    path, n = f"{base} (8D).{ext}", 2
    while os.path.exists(path):
        path, n = f"{base} (8D {n}).{ext}", n + 1
    return path


def write_wav(path, audio, sr):
    data = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(data.tobytes())


AUDIO_TYPES = [("Audio", "*.mp3 *.wav *.ogg *.flac *.m4a *.aac"), ("All files", "*.*")]


def ask_open_file():
    """Native file picker. From source it runs in a separate process (keeps Tk away from pygame's
    window on macOS); the Windows .exe can't relaunch Python, so it opens the picker in-process."""
    if FROZEN:
        try:
            import tkinter
            from tkinter import filedialog
            root = tkinter.Tk()
            root.withdraw()
            root.attributes("-topmost", True)
            path = filedialog.askopenfilename(title="Choose a song", filetypes=AUDIO_TYPES, parent=root)
            root.destroy()
            return path or None
        except Exception:
            return None
    code = ("import tkinter as t, tkinter.filedialog as f; r=t.Tk(); r.withdraw(); "
            "print(f.askopenfilename(title='Choose a song', filetypes=[('Audio','*.mp3 *.wav *.ogg *.flac *.m4a *.aac'),('All files','*.*')]))")
    try:
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=600)
        return out.stdout.strip() or None
    except Exception:
        return None


# ---------------------------------------------------------------- player
class Player:
    """Streams the song through the 8D engine in small blocks, so slider changes are heard within ~0.4 s."""

    def __init__(self, sr):
        self.sr = sr
        self.engine = Orbit8D(sr)
        self.channel = pygame.mixer.Channel(0)
        self.audio = None
        self.pos = 0            # next sample to process
        self.playing = False
        self.current = None     # info about the block being heard
        self.queued = None
        self.cur_t = 0.0

    def load(self, audio):
        self.stop()
        self.audio = audio
        self.pos = 0
        self.engine.reset(0.0)

    @property
    def duration(self):
        return len(self.audio) / self.sr if self.audio is not None else 0

    def _next_block(self):
        n = int(self.sr * CHUNK_SEC)
        block = self.audio[self.pos:self.pos + n]
        if len(block) == 0:
            return None
        info = {"start": self.pos, "len": len(block), "phase": self.engine.phase, "lap": self.engine.lap,
                "level": float(np.sqrt(np.mean(block ** 2)))}
        out = self.engine.process(block)
        self.pos += len(block)
        snd = pygame.sndarray.make_sound(np.ascontiguousarray((out * 32767).astype(np.int16)))
        return snd, info

    def play(self):
        if self.audio is None:
            return
        if self.pos >= len(self.audio):
            self.pos = 0
        nxt = self._next_block()
        if not nxt:
            return
        self.channel.play(nxt[0])
        self.current, self.cur_t, self.playing = nxt[1], time.perf_counter(), True
        self.update()

    def stop(self):
        if self.playing:
            self.pos = int(self.position() * self.sr)
            self.engine.reset(self.phase())
        self.playing = False
        self.current = self.queued = None
        self.channel.stop()

    def toggle(self):
        self.stop() if self.playing else self.play()

    def seek(self, seconds):
        if self.audio is None:
            return
        was = self.playing
        self.stop()
        self.pos = int(max(0, min(seconds, self.duration)) * self.sr)
        self.engine.reset()
        if was:
            self.play()

    def update(self):
        """Call every frame: keeps one block queued behind the one playing."""
        if not self.playing:
            return
        if self.queued and self.channel.get_queue() is None:
            # the queued block has started
            self.cur_t += self.current["len"] / self.sr
            self.current, self.queued = self.queued, None
        if self.queued is None:
            nxt = self._next_block()
            if nxt:
                self.channel.queue(nxt[0])
                self.queued = nxt[1]
            elif not self.channel.get_busy():
                self.playing, self.current, self.pos = False, None, 0
                self.engine.reset(0.0)

    def _elapsed(self):
        return min(time.perf_counter() - self.cur_t, self.current["len"] / self.sr)

    def position(self):
        if self.current:
            return self.current["start"] / self.sr + self._elapsed()
        return self.pos / self.sr

    def phase(self):
        if self.current:
            return self.current["phase"] + 2 * math.pi * self._elapsed() / self.current["lap"]
        return self.engine.phase

    def level(self):
        return self.current["level"] if self.current else 0.0


# ---------------------------------------------------------------- drawing helpers
def font(size, bold=False, mono=False):
    names = ("consolas,menlo,sfmono,dejavusansmono,couriernew" if mono
             else "segoeui,segoeuisemibold,helveticaneue,helvetica,ubuntu,dejavusans,arial")
    return pygame.font.SysFont(names, size, bold=bold)


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def thick_arc(surf, color, center, radius, a0, a1, width):
    """Smooth arc from angle a0 to a1 (degrees, counter-clockwise, 0 = right)."""
    steps = max(2, int(abs(a1 - a0) / 3))
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        pygame.draw.circle(surf, color, (center[0] + radius * math.cos(a), center[1] - radius * math.sin(a)), width / 2)


def blit_text(surf, f, text, color, pos, anchor="topleft"):
    img = f.render(text, True, color)
    r = img.get_rect(**{anchor: pos})
    surf.blit(img, r)
    return r


# ---------------------------------------------------------------- controls
class Button:
    def __init__(self, rect, label, action):
        self.rect, self.label, self.action = pygame.Rect(rect), label, action
        self.enabled = True

    def draw(self, surf, f, mouse):
        hover = self.enabled and self.rect.collidepoint(mouse)
        pygame.draw.rect(surf, RAISED_HI if hover else RAISED, self.rect, border_radius=4)
        pygame.draw.rect(surf, LINE, self.rect, 1, border_radius=4)
        blit_text(surf, f, self.label, FG if self.enabled else DIM, self.rect.center, "center")

    def click(self, pos):
        if self.enabled and self.rect.collidepoint(pos):
            self.action()
            return True
        return False


class PlayButton(Button):
    def __init__(self, rect, player):
        super().__init__(rect, "", player.toggle)
        self.player = player

    def draw(self, surf, f, mouse):
        hover = self.rect.collidepoint(mouse)
        pygame.draw.rect(surf, mix(AMBER, FG, 0.2) if hover else AMBER, self.rect, border_radius=6)
        cx, cy = self.rect.center
        if self.player.playing:
            for dx in (-9, 4):
                pygame.draw.rect(surf, AMBER_DARK, (cx + dx, cy - 12, 6, 24), border_radius=1)
        else:
            pygame.draw.polygon(surf, AMBER_DARK, [(cx - 8, cy - 13), (cx - 8, cy + 13), (cx + 13, cy)])


class ModeSwitch:
    """Two-position switch: Original | 8D. The lamp is lit while 8D is on."""

    def __init__(self, rect, engine):
        self.rect, self.engine = pygame.Rect(rect), engine

    def draw(self, surf, f, mouse):
        pygame.draw.rect(surf, WELL, self.rect, border_radius=5)
        half = self.rect.w // 2
        on_8d = not self.engine.bypass
        seg = pygame.Rect(self.rect.x + (half if on_8d else 0) + 3, self.rect.y + 3, half - 6, self.rect.h - 6)
        pygame.draw.rect(surf, RAISED_HI, seg, border_radius=3)
        left = pygame.Rect(self.rect.x, self.rect.y, half, self.rect.h)
        right = pygame.Rect(self.rect.x + half, self.rect.y, half, self.rect.h)
        blit_text(surf, f, "Original", FG if not on_8d else MUTED, left.center, "center")
        r = blit_text(surf, f, "8D", FG if on_8d else MUTED, (right.centerx + 8, right.centery), "center")
        pygame.draw.circle(surf, AMBER if on_8d else DIM, (r.left - 12, right.centery), 4)

    def click(self, pos):
        if self.rect.collidepoint(pos):
            self.engine.bypass = not self.engine.bypass
            return True
        return False


class Knob:
    """Rotary control. Drag up/down (hold Shift for fine), scroll, or double-click to reset."""
    SWEEP = (225, -45)

    def __init__(self, center, label, lo, hi, value, fmt, on_change, step):
        self.c, self.label, self.lo, self.hi = center, label, lo, hi
        self.value = self.default = value
        self.fmt, self.on_change, self.step = fmt, on_change, step
        self.drag = None
        self.last_click = 0.0
        self.r = 30

    def _set(self, v):
        self.value = min(self.hi, max(self.lo, v))
        self.on_change(self.value)

    def hit(self, pos):
        return math.dist(pos, self.c) <= self.r + 10

    def handle(self, ev):
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and self.hit(ev.pos):
            now = time.perf_counter()
            if now - self.last_click < 0.35:
                self._set(self.default)
            self.last_click = now
            self.drag = (ev.pos[1], self.value)
            return True
        if ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and self.drag:
            self.drag = None
            return True
        if ev.type == pygame.MOUSEMOTION and self.drag:
            y0, v0 = self.drag
            fine = pygame.key.get_mods() & pygame.KMOD_SHIFT
            self._set(v0 + (y0 - ev.pos[1]) / (900 if fine else 180) * (self.hi - self.lo))
            return True
        if ev.type == pygame.MOUSEWHEEL and self.hit(pygame.mouse.get_pos()):
            self._set(self.value + ev.y * self.step)
            return True
        return False

    def draw(self, surf, f_label, f_value, mouse):
        cx, cy = self.c
        t = (self.value - self.lo) / (self.hi - self.lo)
        a0, a1 = self.SWEEP
        ang = a0 + (a1 - a0) * t
        thick_arc(surf, WELL, self.c, self.r + 9, a0, a1, 5)
        thick_arc(surf, AMBER, self.c, self.r + 9, a0, ang, 5)
        active = self.drag or self.hit(mouse)
        pygame.draw.circle(surf, RAISED_HI if active else RAISED, self.c, self.r)
        pygame.draw.circle(surf, LINE, self.c, self.r, 1)
        a = math.radians(ang)
        pygame.draw.line(surf, FG, (cx + 8 * math.cos(a), cy - 8 * math.sin(a)),
                         (cx + (self.r - 6) * math.cos(a), cy - (self.r - 6) * math.sin(a)), 3)
        blit_text(surf, f_value, self.fmt(self.value), AMBER if active else FG, (cx, cy + self.r + 18), "midtop")
        blit_text(surf, f_label, self.label, MUTED, (cx, cy + self.r + 38), "midtop")


# ---------------------------------------------------------------- bouncing balls
class Particle:
    def __init__(self, x, y, angle):
        speed = random.uniform(160, 340)
        a = angle + random.uniform(-0.7, 0.7)
        self.x, self.y = x, y
        self.vx, self.vy = math.sin(a) * speed, -math.cos(a) * speed
        self.r = random.uniform(2.5, 5)
        self.life = random.uniform(1.4, 2.2)
        self.age = 0.0

    def step(self, dt):
        self.vy += 520 * dt                       # gravity
        self.x += self.vx * dt
        self.y += self.vy * dt
        box = VIEW.inflate(-6, -6)
        if not box.left + self.r <= self.x <= box.right - self.r:
            self.vx *= -0.8
            self.x = min(max(self.x, box.left + self.r), box.right - self.r)
        if self.y + self.r > box.bottom:
            self.vy *= -0.7                       # bounce, losing some energy
            self.vx *= 0.95
            self.y = box.bottom - self.r
        if self.y - self.r < box.top:
            self.vy = abs(self.vy) * 0.8
            self.y = box.top + self.r
        self.age += dt
        return self.age < self.life


# ---------------------------------------------------------------- app
class App:
    def __init__(self, path=None):
        pygame.mixer.pre_init(44100, -16, 2, 1024)
        pygame.init()
        pygame.display.set_caption("8D Orbit")
        try:
            pygame.display.set_icon(pygame.image.load(os.path.join(HERE, "icon.png")))
        except Exception:
            pass
        self.screen = pygame.display.set_mode((W, H))
        self.sr = pygame.mixer.get_init()[0]
        self.clock = pygame.time.Clock()
        self.f_title = font(19, bold=True)
        self.f = font(15)
        self.f_small = font(13)
        self.f_mono = font(14, mono=True)
        self.f_mono_small = font(12, mono=True)

        self.player = Player(self.sr)
        self.ffmpeg = find_ffmpeg()
        self.name, self.src_path = "Demo loop", None
        self.status = "Headphones on, then press Space."
        self.loading = None          # name of the file being opened
        self.pending = None          # result handed back by the loading thread
        self.exporting = None        # 0..1 while an export runs
        self.trail, self.particles = [], []
        self.ball_r, self.level_avg, self.last_block = 11.0, 0.0, None
        self.ball = (VIEW.centerx, VIEW.centery, 0.0)
        self.seeking = False
        self._set_audio(make_demo(self.sr))

        eng = self.player.engine
        x = PANEL_X
        self.btn_open = Button((W - 16 - 116, 12, 116, 34), "Open song…", self.open_dialog)
        self.btn_play = PlayButton((x, 76, 64, 64), self.player)
        self.switch = ModeSwitch((x + 80, 88, 280, 40), eng)
        self.btn_wav = Button((x, 452, 172, 40), "Export WAV", lambda: self.export("wav"))
        self.btn_mp3 = Button((x + 188, 452, 172, 40), "Export MP3", lambda: self.export("mp3"))
        self.btn_mp3.enabled = bool(self.ffmpeg)
        self.buttons = [self.btn_open, self.btn_play, self.switch, self.btn_wav, self.btn_mp3]

        k1, k2, ky1, ky2 = x + 88, x + 272, 228, 356
        self.knobs = [
            Knob((k1, ky1), "Lap time", 2, 20, eng.lap, lambda v: f"{v:4.1f} s",
                 lambda v: setattr(eng, "lap", v), 0.5),
            Knob((k2, ky1), "Distance", 0.5, 5, eng.distance, lambda v: f"{v:3.1f} m",
                 lambda v: setattr(eng, "distance", v), 0.1),
            Knob((k1, ky2), "Reverb", 0, 0.8, eng.reverb, lambda v: f"{v * 100:3.0f} %",
                 lambda v: setattr(eng, "reverb", v), 0.02),
            Knob((k2, ky2), "Volume", 0, 2, eng.volume, lambda v: f"{v * 100:3.0f} %",
                 lambda v: setattr(eng, "volume", v), 0.05),
        ]
        if path:
            self.load(path)

    # ---- songs
    def _set_audio(self, audio, peaks=None):
        self.player.load(audio)
        if peaks is None:
            peaks = waveform_peaks(audio, WAVE.w - 16)
        h = WAVE.h - 20
        self.wave_dim = pygame.Surface((WAVE.w - 16, h))
        self.wave_lit = pygame.Surface((WAVE.w - 16, h))
        self.wave_dim.fill(WELL)
        self.wave_lit.fill(WELL)
        mid = h / 2
        for i, p in enumerate(peaks):
            a = max(1.0, float(p) * (mid - 2))
            pygame.draw.line(self.wave_dim, DIM, (i, mid - a), (i, mid + a))
            pygame.draw.line(self.wave_lit, AMBER, (i, mid - a), (i, mid + a))

    def load(self, path):
        if self.loading:
            return
        self.loading = os.path.basename(path)
        self.status = f"Opening {self.loading}…"

        def work():
            try:
                audio = load_song(path, self.sr)
                self.pending = ("ok", path, audio, waveform_peaks(audio, WAVE.w - 16))
            except Exception:
                self.pending = ("error", path, None, None)

        threading.Thread(target=work, daemon=True).start()

    def _finish_load(self):
        kind, path, audio, peaks = self.pending
        self.pending, self.loading = None, None
        if kind == "error" or audio is None or len(audio) == 0:
            self.status = f"Couldn't open {os.path.basename(path)}. Try an MP3, WAV, M4A, OGG or FLAC file."
            return
        self._set_audio(audio, peaks)
        self.name, self.src_path = os.path.basename(path), path
        self.status = "Ready. Press Space to play."

    def open_dialog(self):
        path = ask_open_file()
        if path:
            self.load(path)

    def export(self, fmt):
        if self.exporting is not None or self.loading:
            return
        if fmt == "mp3" and not self.ffmpeg:
            return
        eng = self.player.engine
        if self.src_path:
            base = os.path.splitext(self.src_path)[0]
        else:
            music = os.path.join(os.path.expanduser("~"), "Music")
            base = os.path.join(music if os.path.isdir(music) else os.path.expanduser("~"), "8D Orbit demo")
        out_path = free_path(base, fmt)
        audio, sr = self.player.audio, self.sr
        settings = (eng.lap, eng.distance, eng.reverb, eng.volume)
        self.exporting = 0.0

        def work():
            try:
                result = render(audio, sr, *settings, progress=lambda p: setattr(self, "exporting", p))
                if fmt == "wav":
                    write_wav(out_path, result, sr)
                else:
                    with tempfile.TemporaryDirectory() as d:
                        tmp = os.path.join(d, "out.wav")
                        write_wav(tmp, result, sr)
                        subprocess.run([self.ffmpeg, "-y", "-v", "error", "-i", tmp, "-b:a", "256k", out_path],
                                       check=True, **NO_WINDOW)
                self.status = f"Saved {out_path}"
            except Exception as e:
                self.status = f"Export failed: {e}"
            finally:
                self.exporting = None

        threading.Thread(target=work, daemon=True).start()

    # ---- main loop
    def run(self):
        while True:
            dt = self.clock.tick(60) / 1000
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit()
                    return
                self.handle(ev)
            if self.pending:
                self._finish_load()
            self.player.update()
            self.step(dt)
            self.draw()
            pygame.display.flip()

    def handle(self, ev):
        p = self.player
        if ev.type == pygame.DROPFILE:
            self.load(ev.file)
            return
        if ev.type == pygame.KEYDOWN:
            keys = {pygame.K_SPACE: p.toggle, pygame.K_o: self.open_dialog,
                    pygame.K_b: lambda: setattr(p.engine, "bypass", not p.engine.bypass),
                    pygame.K_e: lambda: self.export("wav"), pygame.K_m: lambda: self.export("mp3"),
                    pygame.K_LEFT: lambda: p.seek(p.position() - 5),
                    pygame.K_RIGHT: lambda: p.seek(p.position() + 5)}
            if ev.key in keys:
                keys[ev.key]()
            return
        for k in self.knobs:
            if k.handle(ev):
                return
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if WAVE.collidepoint(ev.pos):
                self.seeking = True
                return
            for b in self.buttons:
                if b.click(ev.pos):
                    return
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and self.seeking:
            self.seeking = False
            p.seek(self._wave_frac(ev.pos[0]) * p.duration)

    def _wave_frac(self, x):
        return min(1, max(0, (x - WAVE.x - 8) / (WAVE.w - 16)))

    def orbit_geometry(self):
        c = (VIEW.centerx, VIEW.centery + 6)
        return c, 92 + (self.player.engine.distance - 0.5) / 4.5 * 88

    def step(self, dt):
        (cx, cy), R = self.orbit_geometry()
        th = self.player.phase()
        bx, by = cx + R * math.sin(th), cy - R * math.cos(th)
        lvl = self.player.level() if self.player.playing else 0.0
        self.ball_r += ((10 + min(lvl, 0.5) * 26) - self.ball_r) * min(1, dt * 12)
        cur = self.player.current
        if cur and cur["start"] != self.last_block:          # once per audio block
            self.last_block = cur["start"]
            # only clear hits (a kick or a drop) throw out balls
            if lvl > 0.06 and lvl > self.level_avg * 1.5 and len(self.particles) < 60:
                self.particles += [Particle(bx, by, th) for _ in range(4)]
            self.level_avg += (lvl - self.level_avg) * 0.3
        self.particles = [q for q in self.particles if q.step(dt)]
        self.trail = (self.trail + [(bx, by)])[-22:]
        self.ball = (bx, by, th)

    # ---- drawing
    def draw(self):
        s, p = self.screen, self.player
        mouse = pygame.mouse.get_pos()
        s.fill(BG)

        # title bar
        blit_text(s, self.f_title, "8D Orbit", FG, (18, 16))
        name = self.loading or self.name
        if len(name) > 70:
            name = name[:67] + "…"
        blit_text(s, self.f, name, MUTED, (118, 19))

        self.draw_orbit(s)
        self.draw_wave(s)

        # controls
        for b in self.buttons:
            b.draw(s, self.f, mouse)
        for k in self.knobs:
            k.draw(s, self.f_small, self.f_mono, mouse)
        blit_text(s, self.f_small, "Space play  ·  B compare  ·  ← → skip 5 s", DIM, (PANEL_X, 150))
        if self.exporting is not None:
            bar = pygame.Rect(PANEL_X, 500, 360, 4)
            pygame.draw.rect(s, WELL, bar)
            pygame.draw.rect(s, AMBER, (bar.x, bar.y, bar.w * self.exporting, bar.h))
        if not self.ffmpeg:
            blit_text(s, self.f_small, "MP3 export needs ffmpeg.", DIM, (PANEL_X + 188, 500))

        # status line
        status = f"Exporting… {self.exporting * 100:.0f}%" if self.exporting is not None else self.status
        while self.f_small.size(status)[0] > W - 220 and len(status) > 4:
            status = "…" + status[4:]
        blit_text(s, self.f_small, status, MUTED, (18, H - 34))

    def draw_orbit(self, s):
        p = self.player
        pygame.draw.rect(s, WELL, VIEW, border_radius=6)
        (cx, cy), R = self.orbit_geometry()
        # ring with a tick every 15°, longer at the four sides
        pygame.draw.circle(s, (44, 45, 48), (cx, cy), R, 1)
        for deg in range(0, 360, 15):
            a = math.radians(deg)
            ln = 10 if deg % 90 == 0 else 5
            c = MUTED if deg % 90 == 0 else LINE
            pygame.draw.line(s, c, (cx + (R - ln) * math.sin(a), cy - (R - ln) * math.cos(a)),
                             (cx + R * math.sin(a), cy - R * math.cos(a)), 1)
        for txt, pos in (("FRONT", (cx, cy - R - 16)), ("BACK", (cx, cy + R + 16)),
                         ("L", (cx - R - 16, cy)), ("R", (cx + R + 16, cy))):
            blit_text(s, self.f_mono_small, txt, DIM, pos, "center")
        # listener, seen from above (nose points to the front)
        for ex in (-33, 33):
            pygame.draw.ellipse(s, RAISED, (cx + ex - 6, cy - 12, 12, 24))
        pygame.draw.polygon(s, RAISED, [(cx - 7, cy - 28), (cx, cy - 39), (cx + 7, cy - 28)])
        pygame.draw.circle(s, RAISED, (cx, cy), 30)
        pygame.draw.circle(s, LINE, (cx, cy), 30, 1)

        lit = AMBER if not p.engine.bypass else MUTED
        for q in self.particles:
            pygame.draw.circle(s, mix(WELL, lit, 1 - q.age / q.life), (q.x, q.y), q.r)
        for i, (tx, ty) in enumerate(self.trail):
            pygame.draw.circle(s, mix(WELL, lit, i / len(self.trail) * 0.4), (tx, ty), 3 + i * 0.15)
        bx, by, th = self.ball
        pygame.draw.circle(s, lit, (bx, by), self.ball_r)

        deg = int(math.degrees(th)) % 360
        sides = ["front", "front right", "right", "back right", "back", "back left", "left", "front left"]
        side = sides[int(((deg + 22.5) % 360) // 45)]
        blit_text(s, self.f_mono_small, f"{deg:03d}°  {side}", MUTED, (VIEW.x + 14, VIEW.y + 12))
        if p.engine.bypass:
            blit_text(s, self.f_mono_small, "ORIGINAL  (8D off)", AMBER, (VIEW.right - 14, VIEW.y + 12), "topright")

    def draw_wave(self, s):
        p = self.player
        pygame.draw.rect(s, WELL, WAVE, border_radius=6)
        dur = max(p.duration, 1e-6)
        pos = self._wave_frac(pygame.mouse.get_pos()[0]) * dur if self.seeking else p.position()
        x0, y0 = WAVE.x + 8, WAVE.y + 10
        px = int((WAVE.w - 16) * min(pos / dur, 1))
        s.blit(self.wave_dim, (x0, y0))
        s.blit(self.wave_lit, (x0, y0), pygame.Rect(0, 0, px, self.wave_lit.get_height()))
        pygame.draw.line(s, FG, (x0 + px, WAVE.y + 6), (x0 + px, WAVE.bottom - 6), 2)
        if WAVE.collidepoint(pygame.mouse.get_pos()) and not self.seeking:
            hx = pygame.mouse.get_pos()[0]
            pygame.draw.line(s, LINE, (hx, WAVE.y + 6), (hx, WAVE.bottom - 6), 1)
        fmt = lambda t: f"{int(t // 60)}:{int(t % 60):02d}"
        blit_text(s, self.f_mono, f"{fmt(pos)} / {fmt(dur)}", MUTED, (W - 18, H - 34), "topright")


if __name__ == "__main__":
    App(sys.argv[1] if len(sys.argv) > 1 else None).run()
