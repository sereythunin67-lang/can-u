# 8D Orbit

Makes any song sound like it's circling around your head. Wear headphones,
it doesn't really work on speakers.

![8D Orbit](screenshot.png)

## Running it

You need Python 3.10 or newer.

```
pip install -r requirements.txt
python app.py
```

On Windows you can also just double-click `Open 8D Orbit.bat`.

It opens with a short demo loop. Hit **Open song…** or drag a file onto the
window. MP3, WAV, M4A, OGG and FLAC all work.

The knobs: drag up/down to turn them, scroll works too, hold Shift for
small steps, double-click to reset.

- **Lap time** is how long one trip around your head takes.
- **Distance** is how far away the sound is. Further away = quieter, more echo.
- **Reverb** is how much room echo gets added.
- **Volume** is the output level.

Flip the **Original / 8D** switch (or press B) to hear the difference.
Click anywhere on the waveform to jump there.

Export saves a copy next to the original song, called `song (8D).wav` or
`.mp3`. It never overwrites, a second export becomes `song (8D 2).wav`.

Keys: Space play/pause, O open, B original/8D, E export WAV,
M export MP3, ← → skip 5 seconds.

## How it works

The song gets mixed down to one sound, then that sound is moved around a
circle. Wherever it is, the ear facing it hears it a bit louder and a fraction
of a millisecond sooner than the other ear, and it's muffled a little when
it's behind you. That's roughly how your brain works out where a sound is
coming from. A bit of reverb is added on top so it feels like a room.

All of that lives in `engine.py`. `app.py` is the window.
