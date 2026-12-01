# 8D Orbit

A desktop app that turns any song into 8D audio. The sound circles around your head:
front, right, behind, left. Use headphones; on speakers it only sounds like left-right panning.

![8D Orbit](screenshot.png)

## Run it

```bash
pip install -r requirements.txt
python app.py              # starts with a demo loop
python app.py "my song.mp3"
```

Open a song with the **Open song** button, or drag the file onto the window.
MP3, WAV, OGG and FLAC work out of the box. M4A/AAC and **Export MP3** need
[ffmpeg](https://ffmpeg.org/download.html) installed.

## Controls

| Control | What it does |
| --- | --- |
| Seconds per lap | How long one full circle takes (2–20 s) |
| Distance from head | Closer is louder and drier, further is quieter with more room sound |
| Reverb | Amount of room echo |
| Compare original | Switch between the 8D version and the untouched song |
| Export WAV / MP3 | Saves `<song name> (8D).wav/.mp3` next to the original file |

Keys: `Space` play/pause · `O` open · `B` compare · `E` export WAV · `M` export MP3 · `←` `→` seek 5 s.

The bouncing balls fly off the sound on loud beats.

## How the 8D effect works (`engine.py`)

1. The song is mixed to mono, so it becomes one sound source.
2. That source moves in a circle. For each sample, its angle sets:
   - **volume per ear**: louder in the ear facing the sound,
   - **time delay per ear**: up to 0.66 ms later in the far ear, like a real head,
   - **muffling**: duller when the sound is behind you or on the far side of your head.
3. Distance lowers the volume and adds more reverb.
4. A generated stereo room reverb is added with FFT convolution.

Playback runs in 0.2 s blocks, so slider changes are heard almost right away.
