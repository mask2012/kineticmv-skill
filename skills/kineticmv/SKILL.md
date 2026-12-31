---
name: kineticmv
description: Turn any MP3/WAV/M4A/FLAC song (+ optional LRC/SRT/plain lyrics and 0..N photos) into a beat-synced kinetic lyric music video, Spotify Canvas 8s loop, or audio-reactive spectrum MP4 via the KineticMV cloud rendering API. Use whenever the user asks to create a lyric video, kinetic typography MV, music video, Spotify Canvas, or beat-synced visualizer from an audio file.
---

# KineticMV — Cloud Kinetic Lyric Music Video Skill

Render beat-synchronized kinetic typography music videos (9:16 Reels/TikTok/Douyin, 16:9 YouTube/Bilibili, 1:1 Square, or 8-second Spotify Canvas loops) directly from local audio, optional lyrics, and `0..N` images using the zero-dependency CLI at `scripts/kineticmv.py`.

- **Zero external dependencies**: runs on built-in Python 3 stdlib on macOS, Linux, and Windows.
- **Works with or without images**:
  - Pass `--images <dir_or_files...>` for image-driven cinema/editorial/punk MV presets.
  - Omit `--images` (0 images) to automatically trigger **Pure Lyric Showpiece** mode (generative backgrounds + bold kinetic typography).
- **Automatic BPM & tempo detection**: `--preset auto` analyzes the audio track, classifies slow/medium/fast tempo, and selects a matched master preset from all 36 curated styles.

## Credentials & Configuration

`scripts/kineticmv.py` resolves `KINETICMV_API_URL` and `KINETICMV_API_KEY` automatically in this priority order:

1. CLI flags: `--api-url <url>` and `--api-key <kmv_live_...>`
2. Environment variables: `KINETICMV_API_URL` and `KINETICMV_API_KEY`
3. User home config file: `~/.kineticmv.env`
4. Skill-local config file: `<skill_dir>/.env`
5. Built-in default API URL: `https://kineticmv.app`

Example `~/.kineticmv.env`:

```dotenv
# Optional — defaults to https://kineticmv.app
KINETICMV_API_URL=https://kineticmv.app
KINETICMV_API_KEY=kmv_live_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
```

If `KINETICMV_API_KEY` is missing:
- For **8-second previews (`--preview`)**: `scripts/kineticmv.py render --preview` automatically runs in **Keyless Free Trial Mode** (2 free 8s previews/day, 0 credits, no Pass Key needed)!
- For **Full 1080p MVs**: ask the user for their `KINETICMV_API_KEY` (purchased from `$1.90` at `https://kineticmv.app`), save it to `~/.kineticmv.env` (`chmod 600`), and never print or echo the full plaintext API key back in logs.

## Pricing & Credit Usage (v1.0.2)

Credits are shared across Web Studio (`https://kineticmv.app`) and this AI Agent Skill, never expire, and have zero recurring subscriptions:

- **Credit Usage**: **8s Preview (`--preview`) = 0 credits** (works keyless for 2 free previews/day, or unlimited 0-credit previews with an active Pass Key) · **Full 1080p MV = 1 credit** · **Auto-refunded on failure or queue cancellation**.
- **Single Track (`$1.90`)**: 1 full-length 1080p watermark-free MV credit (`$1.90/MV`).
- **Creator Pack (`$6.90`)**: 5 full-length 1080p MV credits (`$1.38/MV`, save 27%).
- **Studio / Agent Pack (`$19.90`)**: 25 full-length 1080p MV credits (`$0.80/MV`, save 58%).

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

3. **Run a free 8-second chorus preview first** (0 credits — works even without a Pass Key via keyless trial mode, 2/day):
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
   Previews cost **0 credits** and verify lyrics timing, visual direction, and pacing quickly. Without `KINETICMV_API_KEY`, `--preview` automatically routes through `/v1/trial/*` (up to 24 images, 2 free previews/day).

4. **Render the full music video** (1 credit on pay-as-you-go / creator plans; 0 on admin keys):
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

### Check, Wait, or Cancel Existing Jobs
```bash
python3 scripts/kineticmv.py status job_abc123def456
python3 scripts/kineticmv.py status job_abc123def456 --wait --out ./recovered.mp4
python3 scripts/kineticmv.py cancel job_abc123def456
```

## Job Polling & Progress Response (`GET /v1/jobs/:id` & `GET /v1/trial/jobs/:id`)

Every job status poll returns both the current pipeline stage and an overall monotonically increasing completion percentage (`0..100` integer):

| Field | Type | Description |
| :--- | :--- | :--- |
| `stage` | `string` | Current pipeline stage (`queued` \| `downloading` \| `analyzing` \| `rendering` \| `encoding` \| `uploading` \| `done` \| `failed` \| `canceled`). Same value as `status`. |
| `status` | `string` | Backwards-compatible alias of `stage`. |
| `percentage` | `integer` | Overall job completion percentage (`0..100`). Guaranteed `0` when `queued` and `100` when `done`. Same value as `progress`. |
| `progress` | `integer` | Backwards-compatible alias of `percentage` (`0..100`). |
| `stageMessage` | `string \| null` | Human-readable detail for the current stage (e.g. `Rendering frames 420/1200 (35%)`). |

Overall percentage progression across stages:
- `queued`: `0%`
- `downloading`: `2% -> 12%` (increments as each audio, lyrics, and image asset downloads)
- `analyzing`: `12% -> 20%` (audio BPM/DSP analysis, image prep, composition compile)
- `rendering`: `20% -> 86%` (live frame-by-frame rendering progress)
- `encoding`: `86% -> 94%` (video assembly and final MP4 encoding)
- `uploading`: `94% -> 99%` (uploading final MP4 to cloud storage)
- `done`: `100%`

Example `GET /v1/jobs/:id` response during rendering:
```json
{
  "jobId": "job_abc123def456",
  "status": "rendering",
  "stage": "rendering",
  "progress": 48,
  "percentage": 48,
  "stageMessage": "Rendering frames 510/1200 (43%)",
  "mode": "full",
  "queuePosition": 0
}
```

When running `render` or `status --wait`, the CLI streams concise progress updates to stderr such as:
```text
[kineticmv] job_abc123def456: [rendering] 48% — Rendering frames 510/1200 (43%)
```

## Notes & Troubleshooting

- **Supported input files**:
  - Audio (max 80 MB): `.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`
  - Lyrics (max 2 MB, or inline `--lyrics-text`): `.lrc`, `.srt`, `.txt`
  - Images (max 25 MB each, up to 48 images): `.jpg`, `.jpeg`, `.png`, `.webp`
- **Credit protection**: Failed or canceled jobs automatically refund any charged credit.
- **HTTP 402 (`INSUFFICIENT_CREDITS`)**: Inform the user they are out of credits for full renders, and offer to run a free `--preview` instead.
