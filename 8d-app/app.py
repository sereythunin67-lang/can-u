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

W, H = 1040, 640
VIEW = pygame.Rect(0, 0, 640, 560)        # orbit view
SEEK = pygame.Rect(30, 585, 580, 10)      # seek bar
PANEL_X = 660

BG = (12, 19, 24)
PANEL = (19, 29, 36)
LINE = (40, 56, 66)
FG = (228, 237, 241)
MUTED = (143, 161, 173)
ACCENT = (63, 208, 198)
ACCENT_DARK = (6, 32, 31)
HEAD = (30, 44, 53)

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


# ---------------------------------------------------------------- widgets
class Button:
    def __init__(self, rect, label, action, primary=False):
        self.rect, self.label, self.action, self.primary = pygame.Rect(rect), label, action, primary
        self.enabled = True

    def draw(self, surf, font, mouse):
        hover = self.rect.collidepoint(mouse) and self.enabled
        if self.primary:
            bg, fg, border = (ACCENT if not hover else (95, 225, 215)), ACCENT_DARK, ACCENT
        else:
            bg, fg, border = ((28, 42, 51) if hover else PANEL), FG, LINE
        if not self.enabled:
            fg = MUTED
        pygame.draw.rect(surf, bg, self.rect, border_radius=10)
        pygame.draw.rect(surf, border, self.rect, 1, border_radius=10)
        t = font.render(self.label, True, fg)
        surf.blit(t, t.get_rect(center=self.rect.center))

    def click(self, pos):
        if self.enabled and self.rect.collidepoint(pos):
            self.action()
            return True
        return False


class Slider:
    def __init__(self, x, y, w, label, lo, hi, value, fmt, on_change):
        self.track = pygame.Rect(x, y + 30, w, 6)
        self.label, self.lo, self.hi, self.value, self.fmt, self.on_change = label, lo, hi, value, fmt, on_change
        self.dragging = False

    def _knob_x(self):
        return self.track.x + (self.value - self.lo) / (self.hi - self.lo) * self.track.w

    def draw(self, surf, font, small):
        surf.blit(font.render(self.label, True, FG), (self.track.x, self.track.y - 30))
        v = small.render(self.fmt(self.value), True, MUTED)
        surf.blit(v, (self.track.right - v.get_width(), self.track.y - 27))
        pygame.draw.rect(surf, LINE, self.track, border_radius=3)
        kx = self._knob_x()
        pygame.draw.rect(surf, ACCENT, (self.track.x, self.track.y, kx - self.track.x, self.track.h), border_radius=3)
        pygame.draw.circle(surf, ACCENT, (int(kx), self.track.centery), 10)
        pygame.draw.circle(surf, BG, (int(kx), self.track.centery), 4)

    def handle(self, ev):
        hit = self.track.inflate(0, 26)
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1 and hit.collidepoint(ev.pos):
            self.dragging = True
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
            self.dragging = False
        if self.dragging and ev.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION):
            f = min(1, max(0, (ev.pos[0] - self.track.x) / self.track.w))
            self.value = self.lo + f * (self.hi - self.lo)
            self.on_change(self.value)
            return True
        return False


# ---------------------------------------------------------------- bouncing particles
class Particle:
    def __init__(self, x, y, angle):
        speed = random.uniform(180, 420)
        a = angle + random.uniform(-0.9, 0.9)
        self.x, self.y = x, y
        self.vx, self.vy = math.sin(a) * speed, -math.cos(a) * speed
        self.r = random.uniform(3, 7)
        self.life = random.uniform(1.6, 2.6)
        self.age = 0.0

    def step(self, dt):
        self.vy += 520 * dt                  # gravity
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x - self.r < VIEW.left or self.x + self.r > VIEW.right:
            self.vx *= -0.8
            self.x = min(max(self.x, VIEW.left + self.r), VIEW.right - self.r)
        if self.y + self.r > VIEW.bottom:
            self.vy *= -0.72                 # bounce off the floor, losing energy
            self.vx *= 0.96
            self.y = VIEW.bottom - self.r
        if self.y - self.r < VIEW.top:
            self.vy = abs(self.vy) * 0.8
            self.y = VIEW.top + self.r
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
        self.f_title = pygame.font.Font(None, 54)
        self.f = pygame.font.Font(None, 26)
        self.f_small = pygame.font.Font(None, 22)

        self.player = Player(self.sr)
        self.name, self.src_path = "Demo loop", None
        self.player.load(make_demo(self.sr))
        self.status = "Put on headphones and press Play (Space)."
        self.exporting = None
        self.trail, self.particles = [], []
        self.ball_r, self.level_avg, self.last_block = 20.0, 0.0, None
        self.ffmpeg = find_ffmpeg()

        x, bw = PANEL_X, 340
        self.btn_open = Button((x, 120, bw, 44), "Open song…  (O)", self.open_dialog)
        self.btn_play = Button((x, 176, 164, 44), "Play", self.player.toggle, primary=True)
        self.btn_bypass = Button((x + 176, 176, 164, 44), "Compare original", self.toggle_bypass)
        self.btn_wav = Button((x, 500, 164, 44), "Export WAV", lambda: self.export("wav"))
        self.btn_mp3 = Button((x + 176, 500, 164, 44), "Export MP3", lambda: self.export("mp3"))
        self.btn_mp3.enabled = bool(self.ffmpeg)
        self.buttons = [self.btn_open, self.btn_play, self.btn_bypass, self.btn_wav, self.btn_mp3]

        eng = self.player.engine
        self.sliders = [
            Slider(x, 250, bw, "Seconds per lap", 2, 20, eng.lap, lambda v: f"{v:.1f} s", lambda v: setattr(eng, "lap", v)),
            Slider(x, 330, bw, "Distance from head", 0.5, 5, eng.distance, lambda v: f"{v:.1f} m", lambda v: setattr(eng, "distance", v)),
            Slider(x, 410, bw, "Reverb", 0, 0.8, eng.reverb, lambda v: f"{v * 100:.0f}%", lambda v: setattr(eng, "reverb", v)),
        ]
        self.seeking = False
        if path:
            self.load(path)

    # ---- actions
    def load(self, path):
        self.status = f"Loading {os.path.basename(path)}…"
        self.draw()
        pygame.display.flip()
        try:
            audio = load_song(path, self.sr)
        except Exception:
            hint = "" if self.ffmpeg else " Install ffmpeg to open M4A/AAC files."
            self.status = f"Couldn't open that file. Try MP3, WAV, OGG or FLAC.{hint}"
            return
        self.player.load(audio)
        self.name, self.src_path = os.path.basename(path), path
        self.status = "Loaded. Press Play (Space)."

    def open_dialog(self):
        path = ask_open_file()
        if path:
            self.load(path)
        else:
            self.status = "No file chosen. You can also drag a song onto the window."

    def toggle_bypass(self):
        eng = self.player.engine
        eng.bypass = not eng.bypass
        self.btn_bypass.label = "Back to 8D" if eng.bypass else "Compare original"

    def export(self, fmt):
        if self.exporting:
            return
        eng = self.player.engine
        music = os.path.join(os.path.expanduser("~"), "Music")
        folder = music if os.path.isdir(music) else os.path.expanduser("~")
        base = os.path.splitext(self.src_path)[0] if self.src_path else os.path.join(folder, "8D Orbit demo")
        out_path = f"{base} (8D).{fmt}"
        audio, sr, settings = self.player.audio, self.sr, (eng.lap, eng.distance, eng.reverb)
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
                        subprocess.run([self.ffmpeg, "-y", "-v", "error", "-i", tmp, "-b:a", "256k", out_path], check=True, **NO_WINDOW)
                self.status = f"Saved: {out_path}"
            except Exception as e:
                self.status = f"Export failed: {e}"
            finally:
                self.exporting = None

        threading.Thread(target=work, daemon=True).start()

    # ---- loop
    def run(self):
        while True:
            dt = self.clock.tick(60) / 1000
            for ev in pygame.event.get():
                if ev.type == pygame.QUIT:
                    pygame.quit()
                    return
                self.handle(ev)
            self.player.update()
            self.step(dt)
            self.draw()
            pygame.display.flip()

    def handle(self, ev):
        p = self.player
        if ev.type == pygame.DROPFILE:
            self.load(ev.file)
        elif ev.type == pygame.KEYDOWN:
            keys = {pygame.K_SPACE: p.toggle, pygame.K_o: self.open_dialog, pygame.K_b: self.toggle_bypass,
                    pygame.K_e: lambda: self.export("wav"),
                    pygame.K_m: lambda: self.export("mp3") if self.ffmpeg else None,
                    pygame.K_LEFT: lambda: p.seek(p.position() - 5), pygame.K_RIGHT: lambda: p.seek(p.position() + 5)}
            if ev.key in keys:
                keys[ev.key]()
        for s in self.sliders:
            if s.handle(ev):
                return
        if ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            if SEEK.inflate(0, 24).collidepoint(ev.pos):
                self.seeking = True
            else:
                for b in self.buttons:
                    if b.click(ev.pos):
                        break
        elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1 and self.seeking:
            self.seeking = False
            f = min(1, max(0, (ev.pos[0] - SEEK.x) / SEEK.w))
            p.seek(f * p.duration)

    def orbit_geometry(self):
        c = (VIEW.centerx, VIEW.centery + 10)
        radius = 120 + (self.player.engine.distance - 0.5) / 4.5 * 120
        return c, radius

    def step(self, dt):
        (cx, cy), R = self.orbit_geometry()
        th = self.player.phase()
        bx, by = cx + R * math.sin(th), cy - R * math.cos(th)
        lvl = self.player.level() if self.player.playing else 0.0
        self.ball_r += ((18 + min(lvl, 0.5) * 60) - self.ball_r) * min(1, dt * 12)
        # a loud hit throws out a burst of bouncing balls
        cur = self.player.current
        if cur and cur["start"] != self.last_block:      # check once per audio block
            self.last_block = cur["start"]
            if lvl > 0.03 and lvl > self.level_avg * 1.25 and len(self.particles) < 120:
                self.particles += [Particle(bx, by, th) for _ in range(6)]
            self.level_avg += (lvl - self.level_avg) * 0.3
        self.particles = [q for q in self.particles if q.step(dt)]
        self.trail.append((bx, by))
        self.trail = self.trail[-36:]
        self.ball = (bx, by, th)

    def draw(self):
        s, p = self.screen, self.player
        s.fill(BG)
        pygame.draw.rect(s, PANEL, (PANEL_X - 20, 0, W - PANEL_X + 20, H))
        pygame.draw.line(s, LINE, (PANEL_X - 20, 0), (PANEL_X - 20, H))

        # orbit view
        (cx, cy), R = self.orbit_geometry()
        for a in range(0, 360, 6):  # dashed circle
            r1, r2 = math.radians(a), math.radians(a + 3)
            pygame.draw.line(s, LINE, (cx + R * math.sin(r1), cy - R * math.cos(r1)), (cx + R * math.sin(r2), cy - R * math.cos(r2)), 2)
        for txt, pos in (("FRONT", (cx, cy - R - 28)), ("BACK", (cx, cy + R + 28)), ("L", (cx - R - 28, cy)), ("R", (cx + R + 28, cy))):
            t = self.f_small.render(txt, True, MUTED)
            s.blit(t, t.get_rect(center=pos))
        # head seen from above
        for ex in (-52, 52):
            pygame.draw.ellipse(s, HEAD, (cx + ex - 11, cy - 24, 22, 48))
            pygame.draw.ellipse(s, LINE, (cx + ex - 11, cy - 24, 22, 48), 2)
        pygame.draw.polygon(s, HEAD, [(cx - 10, cy - 54), (cx, cy - 72), (cx + 10, cy - 54)])
        pygame.draw.ellipse(s, HEAD, (cx - 50, cy - 58, 100, 116))
        pygame.draw.ellipse(s, LINE, (cx - 50, cy - 58, 100, 116), 2)

        # particles, trail, ball
        for q in self.particles:
            a = 1 - q.age / q.life
            col = tuple(int(BG[i] + (ACCENT[i] - BG[i]) * a) for i in range(3))
            pygame.draw.circle(s, col, (int(q.x), int(q.y)), int(q.r))
        for i, (tx, ty) in enumerate(self.trail):
            a = i / len(self.trail) * 0.45
            col = tuple(int(BG[k] + (ACCENT[k] - BG[k]) * a) for k in range(3))
            pygame.draw.circle(s, col, (int(tx), int(ty)), int(6 + i * 0.3))
        bx, by, th = self.ball
        ball_col = MUTED if p.engine.bypass else ACCENT
        pygame.draw.circle(s, ball_col, (int(bx), int(by)), int(self.ball_r))
        pygame.draw.circle(s, ACCENT_DARK, (int(bx), int(by)), max(3, int(self.ball_r * 0.28)))

        deg = int(math.degrees(th)) % 360
        sides = ["front", "front-right", "right", "back-right", "back", "back-left", "left", "front-left"]
        side = sides[int(((deg + 22.5) % 360) // 45)]
        info = self.f_small.render(f"{deg:3d}°  ·  {side}  ·  {'original' if p.engine.bypass else '8D on'}", True, MUTED)
        s.blit(info, (24, 20))

        # seek bar
        dur = max(p.duration, 1e-6)
        pos = p.position()
        if self.seeking:
            pos = min(1, max(0, (pygame.mouse.get_pos()[0] - SEEK.x) / SEEK.w)) * dur
        pygame.draw.rect(s, LINE, SEEK, border_radius=5)
        pygame.draw.rect(s, ACCENT, (SEEK.x, SEEK.y, SEEK.w * pos / dur, SEEK.h), border_radius=5)
        fmt = lambda t: f"{int(t // 60)}:{int(t % 60):02d}"
        s.blit(self.f_small.render(fmt(pos), True, MUTED), (SEEK.x, SEEK.bottom + 10))
        t = self.f_small.render(fmt(dur), True, MUTED)
        s.blit(t, (SEEK.right - t.get_width(), SEEK.bottom + 10))

        # panel
        s.blit(self.f_title.render("8D", True, ACCENT), (PANEL_X, 28))
        s.blit(self.f_title.render("Orbit", True, FG), (PANEL_X + 62, 28))
        name = self.name if len(self.name) < 40 else self.name[:37] + "…"
        s.blit(self.f_small.render(name, True, MUTED), (PANEL_X, 80))

        self.btn_play.label = "Pause" if p.playing else "Play"
        mouse = pygame.mouse.get_pos()
        for b in self.buttons:
            b.draw(s, self.f, mouse)
        for sl in self.sliders:
            sl.draw(s, self.f, self.f_small)

        if self.exporting is not None:
            bar = pygame.Rect(PANEL_X, 556, 340, 6)
            pygame.draw.rect(s, LINE, bar, border_radius=3)
            pygame.draw.rect(s, ACCENT, (bar.x, bar.y, bar.w * self.exporting, bar.h), border_radius=3)
            status = f"Exporting… {self.exporting * 100:.0f}%"
        else:
            status = self.status
        y = 572
        for line in wrap(status, self.f_small, 340):
            s.blit(self.f_small.render(line, True, MUTED), (PANEL_X, y))
            y += 18
        if not self.ffmpeg:
            s.blit(self.f_small.render("MP3 export needs ffmpeg installed.", True, LINE), (PANEL_X, H - 22))


def wrap(text, font, width):
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if font.size(test)[0] <= width:
            cur = test
        else:
            if cur:
                lines.append(cur)
            cur = w
    return lines + [cur] if cur else lines


if __name__ == "__main__":
    App(sys.argv[1] if len(sys.argv) > 1 else None).run()
