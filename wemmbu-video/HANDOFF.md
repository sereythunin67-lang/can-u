# Handoff: Wemmbu theory video (for Claude on the user's PC)

The user makes Khmer-language Minecraft SMP theory videos. This folder has everything made so far for a 10–20 minute Khmer video about Wemmbu's episode **"I Explored Beyond the Minecraft Nether"** (Unstable SMP; Halastair, Agyl, the Forge).

## What's here
- `script-for-elevenlabs.txt`: the Khmer voiceover text, with English names, split into `=====` sections. The user makes the voiceover in ElevenLabs (Eleven v4, their cloned voice).
- `../wemmbu-halastair-theory-script-kh.md`: the same script with editing notes and Wemmbu timestamps
- `CUT-LIST.md`: 30-step edit plan mapping each section to Wemmbu clips (timestamps in minutes, e.g. 239:00 = 3:59:00), cards, 3D scenes and quote overlays
- `cards/`: 15 animated Khmer cards (`c*.mp4`, 4 seconds each, 1080p30) and 9 transparent quote overlays (`q*.png`, 1920×1080)
- `scenes/`: 4 rendered 3D scenes (A Halastair, B Lakerek grave, C Forge, D Agyl in chains)
- `tools/`: the generators. three.js scenes rendered headless with Playwright, motion blur via ffmpeg `tmix`
  - `npm install`, then `node render.cjs A.html fr_A 60`, then ffmpeg (see `renderall.sh`)
  - Cards: `node cards.cjs`, which reads `cards.json` and renders `card.html` with Khmer fonts from @fontsource
  - `gwatch.py`: asks Gemini about a YouTube URL (key read from `~/.config/watch/.env`, `GEMINI_API_KEY=`). Optional start/end offsets for long videos.

## Channel branding
- Channel name: **My Unstable SMP Fan**
- `branding/profile-picture.png` (with name banner), `branding/profile-picture-no-text.png`, `branding/watermark.png` (1920×1080 transparent, bottom-right logo and name)
- Watermark is already burned into `scenes/` and `cards/`. On the final video, overlay it over the whole thing: `ffmpeg -i final.mp4 -i branding/watermark.png -filter_complex overlay -c:a copy final_wm.mp4`

## Next job: make the finished video
1. Footage: the user has Wemmbu's full video (about 3–4 hours) in `C:\Users\Admin\Downloads\Telegram Desktop`. Check that it includes the ending (Halastair's apprentice offer at about 3:56–3:59).
2. Get the user's ElevenLabs voiceover MP3s (one per section is easiest).
3. Use ffmpeg to cut the clips from CUT-LIST.md, then assemble in order: clips, cards and scenes, with quote PNG overlays, slow zooms, a little shake, whooshes and cuts every 4–6 seconds, all timed to the voiceover. Music bed at about -20 dB. Export 1080p30 H.264.
4. Khmer subtitles: burn them in from the script lines, using the Noto Sans Khmer font (in `tools/node_modules/@fontsource` after `npm install`).

## Notes
- Several facts came from Gemini watching the video and should be checked (listed at the bottom of the script .md): the "Lak" sign, the "Lakerek" grave, the skull altar resembling Spoke's machines, who asked for the Mage's name, and Agyl's lines.
- Never put API keys in files or the repo.
