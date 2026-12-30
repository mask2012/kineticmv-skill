---
name: kineticmv
description: Turn any MP3/WAV/M4A/FLAC song (+ optional LRC/SRT/plain lyrics and 0..N photos) into a beat-synced 1080p kinetic lyric music video, Spotify Canvas 8s loop, or audio-reactive spectrum MP4 via the KineticMV cloud rendering API. Use whenever the user asks to create a lyric video, kinetic typography MV, music video, Spotify Canvas, or beat-synced visualizer from an audio file.
---

# KineticMV — Cloud Kinetic Lyric Music Video Skill

Render beat-synchronized 1080p kinetic typography music videos directly from local audio, optional lyrics, and `0..N` images using the zero-dependency CLI at `scripts/kineticmv.py` (powered by [KineticMV](https://kineticmv.app)).

- **Zero external dependencies**: runs on built-in Python 3 stdlib on macOS, Linux, and Windows.
- **Works with or without images**:
  - Pass `--images <dir_or_files...>` for image-driven cinema/editorial/punk MV presets (`1..N` images, up to 48).
  - Omit `--images` (0 images) to automatically trigger **Pure Lyric Showpiece** mode (generative backgrounds + bold kinetic typography).
- **Automatic BPM & tempo detection**: `--preset auto` analyzes the audio track, classifies slow/medium/fast tempo, and selects a matched master preset from all 36 curated styles.
- **Supported output formats**:
  - `vertical-9x16` — 1080×1920 vertical (Reels / TikTok / Shorts / Douyin)
  - `landscape-16x9` — 1920×1080 widescreen (YouTube / Bilibili)
  - `square-1x1` — 1080×1080 square (Instagram / feeds)
  - `spotify-canvas-8s` — 1080×1920 8-second looping Spotify Canvas

## Credentials & Configuration

`scripts/kineticmv.py` resolves `KINETICMV_API_URL` and `KINETICMV_API_KEY` automatically in this priority order:

1. CLI flags: `--api-url <url>` and `--api-key <your-api-key>`
2. Environment variables: `KINETICMV_API_URL` and `KINETICMV_API_KEY`
3. User home config file: `~/.kineticmv.env`
4. Skill-local config file: `<skill_dir>/.env`
5. Built-in default API URL: `https://kineticmv.app`

Example `~/.kineticmv.env`:

```dotenv
# Optional — defaults to https://kineticmv.app
KINETICMV_API_URL=https://kineticmv.app
KINETICMV_API_KEY=YOUR_KINETICMV_API_KEY
```

If credentials are missing, ask the user for their `KINETICMV_API_KEY` (available from [https://kineticmv.app](https://kineticmv.app)) and optional custom `KINETICMV_API_URL` if not using the default `https://kineticmv.app`, or tell them to save it in `~/.kineticmv.env`. Never print or echo the full plaintext API key back in logs.

## Recommended Creator Workflow

Follow this flow for reliable, credit-friendly results:

1. **Check service readiness & balance**:
   ```bash
   python3 scripts/kineticmv.py health
   python3 scripts/kineticmv.py me
   ```
   Confirm at least 1 render worker is online (`workersOnline >= 1`) and check remaining credits before starting a full-song render.

2. **Browse presets (when the user requests a specific mood/style)**:
   ```bash
   python3 scripts/kineticmv.py presets
   python3 scripts/kineticmv.py presets --tempo slow --mode pure
   python3 scripts/kineticmv.py presets --tempo fast --mode images
   ```

3. **Run a free 8-second chorus preview first** (recommended unless the user explicitly asks to render the full song immediately):
   ```bash
   python3 scripts/kineticmv.py render \
     --mp3 ./song.mp3 \
     --lyrics ./song.lrc \
     --images ./photos/ \
     --preset auto \
     --format vertical-9x16 \
     --preview \
     --out ./song-preview.mp4
   ```
   Previews cost **0 credits** and verify lyrics timing, visual direction, and pacing quickly.

4. **Render the full 1080p music video** (1 credit per full-song render):
   ```bash
   python3 scripts/kineticmv.py render \
     --mp3 ./song.mp3 \
     --lyrics ./song.lrc \
     --images ./photos/ \
     --preset auto \
     --format vertical-9x16 \
     --out ./song-kineticmv.mp4
   ```

5. **Report back clearly** with:
   - Detected BPM and tempo tier (`slow` / `medium` / `fast`)
   - Resolved preset ID
   - Output resolution, duration, and file size
   - Local saved MP4 path and cloud download URL

## Common CLI Patterns

### Pure Lyric Showpiece (0 images, inline or file lyrics)
```bash
python3 scripts/kineticmv.py render \
  --mp3 ./ballad.mp3 \
  --lyrics ./ballad.lrc \
  --preset pure-ink-scroll-zen \
  --format vertical-9x16 \
  --out ./ballad-lyric-mv.mp4
```

### Widescreen 16:9 Cinema MV with Folder of Photos
```bash
python3 scripts/kineticmv.py render \
  --mp3 ./track.wav \
  --lyrics ./track.srt \
  --images ./stills/ \
  --preset wong-kar-wai-midnight \
  --format landscape-16x9 \
  --title "Midnight Express" \
  --artist "The Wanderers" \
  --out ./midnight-16x9.mp4
```

### Square 1:1 Social Release
```bash
python3 scripts/kineticmv.py render \
  --mp3 ./single.mp3 \
  --lyrics ./single.lrc \
  --images ./cover.jpg \
  --preset auto \
  --format square-1x1 \
  --out ./single-1x1.mp4
```

### Spotify Canvas 8-Second Loop (custom start offset)
```bash
python3 scripts/kineticmv.py render \
  --mp3 ./single.mp3 \
  --images ./cover.jpg ./live1.jpg \
  --preset spotify-canvas-ember-loop \
  --format spotify-canvas-8s \
  --start 42 \
  --duration 8 \
  --out ./canvas-8s.mp4
```

### Advanced Recipe Overrides & Machine-Readable JSON Output
```bash
python3 scripts/kineticmv.py render \
  --mp3 ./song.mp3 \
  --lyrics-text "Line one\nLine two\nLine three" \
  --preset apple-music-velvet \
  --overrides '{"paletteId":"tokyo-mist","showSongHeader":false}' \
  --json
```

### Check, Wait, Cancel Jobs & CLI Version
```bash
python3 scripts/kineticmv.py status job_abc123def456
python3 scripts/kineticmv.py status job_abc123def456 --wait --out ./recovered.mp4
python3 scripts/kineticmv.py cancel job_abc123def456
python3 scripts/kineticmv.py --version
```

## Pricing & Credits

One-time credit packs with **no subscriptions** — credits never expire, are shared across Web Studio ([https://kineticmv.app](https://kineticmv.app)) and the Agent Skill, and are automatically refunded if a job fails or is canceled:

- **Free (`$0`)**: Web Studio preview + 2 free 8-second previews/day (`--preview`, 0 credits)
- **Single Track (`$5`)**: 1 credit
- **Creator Pack (`$15`)**: 5 credits (save 40%)
- **Studio / Agent Pack (`$39`)**: 25 credits (save 69%)

## Notes & Troubleshooting

- **Supported input files**:
  - Audio (max 80 MB): `.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`
  - Lyrics (max 2 MB, or inline `--lyrics-text`): `.lrc`, `.srt`, `.txt`
  - Images (max 25 MB each, up to 48 images): `.jpg`, `.jpeg`, `.png`, `.webp`
- **Credit protection**: Failed or canceled jobs automatically refund any charged credit.
- **HTTP 402 (`INSUFFICIENT_CREDITS`)**: Inform the user they are out of credits for full renders, share [https://kineticmv.app](https://kineticmv.app) to top up one-time credits, and offer to run a free `--preview` instead.
