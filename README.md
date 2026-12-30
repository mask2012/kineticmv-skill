# KineticMV Agent Skill

Turn any song (`.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`) + optional lyrics (`.lrc`, `.srt`, `.txt`) + `0..N` photos into a beat-synced **1080p kinetic lyric music video**, **audio spectrum visualizer**, or **8-second Spotify Canvas loop** directly from **Claude Code, Codex, Cursor, Antigravity, Workbuddy**, and any `skills.sh`-compatible AI agent.

**Website & Web Studio**: [https://kineticmv.app](https://kineticmv.app) · **Guides**: [AI Agent Lyric Video Skill](https://kineticmv.app/guides/ai-agent-lyric-video-skill/) · [Suno Lyric Video Guide](https://kineticmv.app/guides/suno-lyric-video/)

- **Zero dependencies** — `scripts/kineticmv.py` runs on built-in Python 3 stdlib (macOS, Linux, Windows).
- **Works with 0 images or 1–48 photos** — omit `--images` to trigger Pure Lyric Showpiece mode automatically.
- **Auto BPM & tempo matching** — `--preset auto` analyzes the audio and selects from 36 curated visual styles.
- **Free 8-second chorus preview (keyless!)** — `--preview` costs 0 credits and works immediately **even without an API key** (2 free previews/day via Keyless Trial Mode), so you can verify pacing and lyric sync before rendering the full track.

---

## Install

### All Agents (via `skills.sh`)

```bash
npx skills add mask2012/kineticmv-skill --global
```

Works with Claude Code, Codex, Cursor, Antigravity, Windsurf, Workbuddy, and other Agent Skills-compatible tools.

### Claude Code (Native Plugin Marketplace)

```bash
claude plugin marketplace add mask2012/kineticmv-skill
claude plugin install kineticmv@kineticmv-skill
```

### Updating to the Latest Version

```bash
# skills.sh
npx skills add mask2012/kineticmv-skill --global

# Claude Code plugin
claude plugin update kineticmv@kineticmv-skill
```

---

## Configure API Key (Optional for 8s Preview, Required for Full 1080p)

- **8s Preview (`--preview`)**: **0 credits** — runs immediately even with **no Pass Key** (2 free 8s previews/day).
- **Full 1080p MV**: **1 credit** — auto-refunded if a render fails or is canceled in queue.

Get your Pass Key at [https://kineticmv.app](https://kineticmv.app) (from `$1.90`, never expires) and save it in `~/.kineticmv.env` (`chmod 600 ~/.kineticmv.env`, shared across Web Studio and all AI agents):

```dotenv
# Optional — defaults to https://kineticmv.app
KINETICMV_API_URL=https://kineticmv.app
KINETICMV_API_KEY=YOUR_KINETICMV_API_KEY
```

Credentials are resolved in order: CLI flags (`--api-url`, `--api-key`) → environment variables (`KINETICMV_API_URL`, `KINETICMV_API_KEY`) → `~/.kineticmv.env` → `<skill_dir>/.env` → default API URL (`https://kineticmv.app`). Legacy `*.workers.dev` API URLs remain backward-compatible.

---

## CLI Usage

```bash
# Check CLI version
python3 skills/kineticmv/scripts/kineticmv.py --version

# Check cloud API & render worker health
python3 skills/kineticmv/scripts/kineticmv.py health

# Check remaining credits and recent jobs
python3 skills/kineticmv/scripts/kineticmv.py me

# Browse all 36 curated presets (filter by tempo or mode)
python3 skills/kineticmv/scripts/kineticmv.py presets
python3 skills/kineticmv/scripts/kineticmv.py presets --tempo slow --mode pure
python3 skills/kineticmv/scripts/kineticmv.py presets --tempo fast --mode images

# Free 8-second chorus preview (0 credits — works keyless with no API key!)
python3 skills/kineticmv/scripts/kineticmv.py render \
  --mp3 ./song.mp3 \
  --lyrics ./song.lrc \
  --images ./photos/ \
  --preset auto \
  --format vertical-9x16 \
  --preview \
  --out ./song-preview.mp4

# Full-song 1080p vertical 9:16 MV
python3 skills/kineticmv/scripts/kineticmv.py render \
  --mp3 ./song.mp3 \
  --lyrics ./song.lrc \
  --images ./photos/ \
  --preset auto \
  --format vertical-9x16 \
  --out ./song-mv.mp4

# Pure Lyric Showpiece (0 images)
python3 skills/kineticmv/scripts/kineticmv.py render \
  --mp3 ./ballad.mp3 \
  --lyrics ./ballad.lrc \
  --preset pure-ink-scroll-zen \
  --format landscape-16x9 \
  --out ./ballad-16x9.mp4

# Spotify Canvas 8-second loop
python3 skills/kineticmv/scripts/kineticmv.py render \
  --mp3 ./single.mp3 \
  --images ./cover.jpg \
  --preset spotify-canvas-ember-loop \
  --format spotify-canvas-8s \
  --start 42 \
  --duration 8 \
  --out ./canvas-8s.mp4
```

### Supported Formats

| Format | Resolution | Best For |
| :--- | :--- | :--- |
| `vertical-9x16` | 1080×1920 | TikTok, Reels, YouTube Shorts, Douyin |
| `landscape-16x9` | 1920×1080 | YouTube, Bilibili, widescreen MV |
| `square-1x1` | 1080×1080 | Social feeds, album promos |
| `spotify-canvas-8s` | 1080×1920 | 8-second looping Spotify Canvas |

---

## Pricing (One-Time Credit Packs, No Subscriptions)

Credits never expire, work across both the [Web Studio](https://kineticmv.app) and this Agent Skill, and are automatically refunded if a render fails or is canceled.

| Pack | Price | Credits | Details |
| :--- | :--- | :--- | :--- |
| **Free** | `$0` | 0 | Web preview + 2 free keyless 8s previews/day (`--preview`, 0 credits) |
| **Single Track** | `$1.90` | 1 credit | 1 full 1080p music video render (`$1.90` / track) |
| **Creator Pack** | `$6.90` | 5 credits | Save 27% (`$1.38` / track) |
| **Studio / Agent Pack** | `$19.90` | 25 credits | Save 58% (`$0.80` / track) |

Explore more workflows in our guides:
- [AI Agent Lyric Video Skill Guide](https://kineticmv.app/guides/ai-agent-lyric-video-skill/)
- [How to Make a Suno Lyric Video](https://kineticmv.app/guides/suno-lyric-video/)

---

## Prompt-Only Usage

After installing the skill and saving your key in `~/.kineticmv.env`, simply prompt your AI agent:

```text
Use the kineticmv skill to turn ./song.mp3 and ./song.lrc (with photos in ./photos/) into a vertical 9:16 kinetic lyric music video.
1. Run `health` and `me` to confirm workers are online and check remaining credits.
2. Render a free 8-second `--preview` first to ./preview.mp4.
3. Render the full 1080p MV to ./song-mv.mp4 and report detected BPM, chosen preset, local file path, and cloud download URL.
```

---

## 中文快速上手

1. **一键安装 Skill**（支持 Claude Code / Codex / Cursor / Antigravity / Workbuddy）：
   ```bash
   npx skills add mask2012/kineticmv-skill --global
   ```
   或通过 Claude Code 插件市场安装：
   ```bash
   claude plugin marketplace add mask2012/kineticmv-skill
   claude plugin install kineticmv@kineticmv-skill
   ```

2. **（可选）配置 API Key** — **8 秒试看（`--preview`）无需通行码即可免费运行（每日 2 次，0 点）**；渲染完整版 1080p MV（消耗 1 点）需在 [kineticmv.app](https://kineticmv.app) 获取通行码并写入 `~/.kineticmv.env`（`chmod 600`）：
   ```dotenv
   KINETICMV_API_KEY=YOUR_KINETICMV_API_KEY
   ```

3. **先免费预览 8 秒高潮，再渲染完整 1080p MV**：
   ```bash
   # 检查服务状态与余额
   python3 skills/kineticmv/scripts/kineticmv.py health
   python3 skills/kineticmv/scripts/kineticmv.py me

   # 0 积分免费 8 秒预览（不传 --images 自动进入纯歌词视觉模式）
   python3 skills/kineticmv/scripts/kineticmv.py render \
     --mp3 ./song.mp3 \
     --lyrics ./song.lrc \
     --preview \
     --out ./preview.mp4

   # 渲染完整版 1080p 竖屏 MV
   python3 skills/kineticmv/scripts/kineticmv.py render \
     --mp3 ./song.mp3 \
     --lyrics ./song.lrc \
     --images ./photos/ \
     --preset auto \
     --format vertical-9x16 \
     --out ./song-mv.mp4
   ```

---

## License

[MIT](./LICENSE) © 2026 [KineticMV](https://kineticmv.app)
