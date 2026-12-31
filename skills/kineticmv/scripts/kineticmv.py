#!/usr/bin/env python3
"""Zero-dependency CLI client for the KineticMV Cloud Rendering API.

Works out of the box with Python 3 stdlib on macOS, Linux, and Windows.
"""

from __future__ import annotations

import argparse
import http.client
import json
import mimetypes
import os
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

SKILL_DIR = Path(__file__).resolve().parent.parent
HOME_ENV_PATH = Path.home() / ".kineticmv.env"
SKILL_ENV_PATH = SKILL_DIR / ".env"

VERSION = "1.0.2"
DEFAULT_API_URL = "https://kineticmv.app"
USER_AGENT = f"kineticmv-cli/{VERSION}"

AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".flac", ".ogg"}
LYRICS_EXTS = {".lrc", ".srt", ".txt"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

EXTRA_MIME_TYPES = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".m4a": "audio/mp4",
    ".flac": "audio/flac",
    ".ogg": "audio/ogg",
    ".lrc": "text/plain; charset=utf-8",
    ".srt": "text/plain; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".mp4": "video/mp4",
}

VALID_FORMATS = (
    "vertical-9x16",
    "landscape-16x9",
    "square-1x1",
    "spotify-canvas-8s",
)


class ApiError(RuntimeError):
    def __init__(self, status: int, code: str, message: str, payload: Any = None):
        super().__init__(f"HTTP {status} [{code}]: {message}")
        self.status = status
        self.code = code
        self.message = message
        self.payload = payload


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def load_dotenv(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return values
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            values[key] = val
    return values


def resolve_credentials(
    cli_api_url: Optional[str],
    cli_api_key: Optional[str],
) -> Tuple[str, str]:
    """Resolve API URL and API key in priority order:
    CLI flags -> env vars -> ~/.kineticmv.env -> <skill_dir>/.env -> built-in default URL
    """
    skill_env = load_dotenv(SKILL_ENV_PATH)
    home_env = load_dotenv(HOME_ENV_PATH)

    api_url = (
        (cli_api_url or "").strip()
        or os.environ.get("KINETICMV_API_URL", "").strip()
        or home_env.get("KINETICMV_API_URL", "").strip()
        or skill_env.get("KINETICMV_API_URL", "").strip()
        or DEFAULT_API_URL
    )
    api_key = (
        (cli_api_key or "").strip()
        or os.environ.get("KINETICMV_API_KEY", "").strip()
        or home_env.get("KINETICMV_API_KEY", "").strip()
        or skill_env.get("KINETICMV_API_KEY", "").strip()
    )
    return api_url.rstrip("/"), api_key


def require_api_url(api_url: str) -> str:
    if not api_url:
        raise SystemExit(
            "Error: Missing KINETICMV_API_URL. Pass --api-url, set env KINETICMV_API_URL, "
            f"or add it to {HOME_ENV_PATH} / {SKILL_ENV_PATH}."
        )
    if not (api_url.startswith("http://") or api_url.startswith("https://")):
        raise SystemExit(f"Error: KINETICMV_API_URL must start with http:// or https:// (got {api_url!r}).")
    return api_url


def require_api_key(api_key: str) -> str:
    if not api_key:
        raise SystemExit(
            "Error: Missing KINETICMV_API_KEY. Pass --api-key, set env KINETICMV_API_KEY, "
            f"or add it to {HOME_ENV_PATH} / {SKILL_ENV_PATH}. "
            "Tip: pass --preview to run a free 8s trial preview without a key (2/day), "
            "or get non-expiring credits from $1.90 at https://kineticmv.app."
        )
    return api_key


def natural_sort_key(path: Path) -> List[Any]:
    parts = re.split(r"(\d+)", path.name.lower())
    return [int(p) if p.isdigit() else p for p in parts]


def guess_content_type(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    if ext in EXTRA_MIME_TYPES:
        return EXTRA_MIME_TYPES[ext]
    guessed, _ = mimetypes.guess_type(str(file_path))
    return guessed or "application/octet-stream"


def format_bytes(num_bytes: Optional[int]) -> str:
    if num_bytes is None:
        return "unknown"
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024.0 or unit == "GB":
            return f"{size:.2f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{num_bytes} B"


TRANSIENT_HTTP_STATUSES = {502, 503, 504}
DEFAULT_RETRY_BACKOFFS = (1.0, 2.0, 4.0)


def _is_connect_phase_url_error(exc: urllib.error.URLError) -> bool:
    """Return True when a URLError indicates failure before an HTTP response was committed."""
    reason = exc.reason
    if isinstance(reason, (TimeoutError, socket.timeout, http.client.HTTPException)):
        return False
    return True


def api_request(
    api_url: str,
    method: str,
    path: str,
    api_key: Optional[str] = None,
    body: Optional[Dict[str, Any]] = None,
    timeout: int = 60,
    max_attempts: int = 4,
    retry_on_read_errors: Optional[bool] = None,
    extra_headers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    url = f"{api_url}{path}"
    headers: Dict[str, str] = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    if extra_headers:
        headers.update(extra_headers)

    data: Optional[bytes] = None
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=utf-8"

    if retry_on_read_errors is None:
        retry_on_read_errors = (
            method.upper() == "GET"
            or path in ("/v1/uploads/presign", "/v1/trial/presign")
            or path.endswith("/cancel")
        )

    attempts = max(1, max_attempts)

    for attempt in range(1, attempts + 1):
        req = urllib.request.Request(url=url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            raw_err = exc.read().decode("utf-8", errors="replace")
            parsed: Any = None
            code = f"HTTP_{exc.code}"
            msg = raw_err[:400] or exc.reason or "Request failed"
            try:
                parsed = json.loads(raw_err)
                if isinstance(parsed, dict) and isinstance(parsed.get("error"), dict):
                    code = str(parsed["error"].get("code") or code)
                    msg = str(parsed["error"].get("message") or msg)
            except Exception:
                pass
            if exc.code in TRANSIENT_HTTP_STATUSES and attempt < attempts:
                wait = DEFAULT_RETRY_BACKOFFS[min(attempt - 1, len(DEFAULT_RETRY_BACKOFFS) - 1)]
                log(
                    f"[kineticmv] Transient HTTP {exc.code} on {method} {path} "
                    f"(attempt {attempt}/{attempts}); retrying in {wait:.0f}s..."
                )
                time.sleep(wait)
                continue
            raise ApiError(exc.code, code, msg, parsed) from None
        except urllib.error.URLError as exc:
            can_retry = retry_on_read_errors or _is_connect_phase_url_error(exc)
            if can_retry and attempt < attempts:
                wait = DEFAULT_RETRY_BACKOFFS[min(attempt - 1, len(DEFAULT_RETRY_BACKOFFS) - 1)]
                log(
                    f"[kineticmv] Transient network error on {method} {path} "
                    f"(attempt {attempt}/{attempts}): {exc.reason}; retrying in {wait:.0f}s..."
                )
                time.sleep(wait)
                continue
            raise RuntimeError(f"Network error calling {method} {url}: {exc.reason}") from None
        except (
            TimeoutError,
            socket.timeout,
            ConnectionResetError,
            ConnectionAbortedError,
            BrokenPipeError,
            http.client.IncompleteRead,
            http.client.RemoteDisconnected,
            http.client.BadStatusLine,
            ssl.SSLError,
        ) as exc:
            if retry_on_read_errors and attempt < attempts:
                wait = DEFAULT_RETRY_BACKOFFS[min(attempt - 1, len(DEFAULT_RETRY_BACKOFFS) - 1)]
                log(
                    f"[kineticmv] Transient connection error on {method} {path} "
                    f"(attempt {attempt}/{attempts}): {exc}; retrying in {wait:.0f}s..."
                )
                time.sleep(wait)
                continue
            raise RuntimeError(f"Network error calling {method} {url}: {exc}") from None

    raise RuntimeError(f"Network error calling {method} {url}: exhausted {attempts} attempts")


def upload_file_put(
    put_url: str,
    file_path: Path,
    content_type: str,
    retries: int = 3,
    timeout: int = 180,
) -> None:
    payload = file_path.read_bytes()
    headers = {
        "User-Agent": USER_AGENT,
        "Content-Type": content_type,
        "Content-Length": str(len(payload)),
    }
    last_err: Optional[Exception] = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                url=put_url,
                data=payload,
                headers=headers,
                method="PUT",
            )
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                resp.read()
                if 200 <= resp.status < 300:
                    return
                last_err = RuntimeError(f"Unexpected PUT status {resp.status}")
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:300]
            last_err = RuntimeError(f"PUT HTTP {exc.code}: {err_body}")
        except Exception as exc:
            last_err = exc
        if attempt < retries:
            wait = 1.5 * attempt
            log(f"[kineticmv] Upload retry {attempt}/{retries - 1} for {file_path.name} in {wait:.1f}s...")
            time.sleep(wait)
    raise RuntimeError(f"Failed to upload {file_path.name} after {retries} attempts: {last_err}")


def download_file_stream(
    url: str,
    dest_path: Path,
    retries: int = 4,
    timeout: int = 300,
) -> int:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".part")
    last_err: Optional[Exception] = None

    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url=url, headers={"User-Agent": USER_AGENT}, method="GET")
            total_written = 0
            with urllib.request.urlopen(req, timeout=timeout) as resp, tmp_path.open("wb") as fh:
                while True:
                    chunk = resp.read(256 * 1024)
                    if not chunk:
                        break
                    fh.write(chunk)
                    total_written += len(chunk)
            tmp_path.replace(dest_path)
            return total_written
        except urllib.error.HTTPError as exc:
            last_err = exc
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            if exc.code not in TRANSIENT_HTTP_STATUSES or attempt >= retries:
                break
            wait = DEFAULT_RETRY_BACKOFFS[min(attempt - 1, len(DEFAULT_RETRY_BACKOFFS) - 1)]
            log(
                f"[kineticmv] Download transient HTTP {exc.code} "
                f"(attempt {attempt}/{retries}); retrying in {wait:.0f}s..."
            )
            time.sleep(wait)
        except (
            urllib.error.URLError,
            TimeoutError,
            socket.timeout,
            ConnectionResetError,
            ConnectionAbortedError,
            BrokenPipeError,
            http.client.IncompleteRead,
            http.client.HTTPException,
            ssl.SSLError,
            OSError,
        ) as exc:
            last_err = exc
            if tmp_path.exists():
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
            if attempt < retries:
                wait = DEFAULT_RETRY_BACKOFFS[min(attempt - 1, len(DEFAULT_RETRY_BACKOFFS) - 1)]
                log(
                    f"[kineticmv] Download retry {attempt}/{retries - 1} ({exc}) "
                    f"in {wait:.0f}s..."
                )
                time.sleep(wait)

    raise RuntimeError(f"Failed to download output MP4 after {retries} attempts: {last_err}")


def collect_images(raw_paths: Optional[Sequence[str]]) -> List[Path]:
    if not raw_paths:
        return []
    collected: List[Path] = []
    seen = set()
    for raw in raw_paths:
        p = Path(raw).expanduser().resolve()
        if not p.exists():
            raise SystemExit(f"Error: Image path not found: {raw}")
        if p.is_dir():
            dir_images = [
                child
                for child in p.iterdir()
                if child.is_file() and child.suffix.lower() in IMAGE_EXTS
            ]
            dir_images.sort(key=natural_sort_key)
            for child in dir_images:
                if child not in seen:
                    seen.add(child)
                    collected.append(child)
        elif p.is_file():
            if p.suffix.lower() not in IMAGE_EXTS:
                raise SystemExit(
                    f"Error: Unsupported image format {p.suffix!r} for {p.name}. "
                    f"Allowed: {', '.join(sorted(IMAGE_EXTS))}."
                )
            if p not in seen:
                seen.add(p)
                collected.append(p)
        else:
            raise SystemExit(f"Error: Invalid image path: {raw}")
    return collected


def parse_overrides(raw: Optional[str]) -> Dict[str, Any]:
    if not raw:
        return {}
    text = raw.strip()
    if text.startswith("@"):
        fp = Path(text[1:]).expanduser().resolve()
        if not fp.is_file():
            raise SystemExit(f"Error: Overrides JSON file not found: {fp}")
        text = fp.read_text(encoding="utf-8")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Error: Invalid --overrides JSON: {exc}") from None
    if not isinstance(parsed, dict):
        raise SystemExit("Error: --overrides must decode to a JSON object.")
    return parsed


def extract_job_progress(job: Dict[str, Any]) -> Tuple[str, int, str]:
    """Return normalized (stage, percentage 0..100, stageMessage) from a job payload."""
    stage = str(job.get("stage") or job.get("status") or "unknown")
    raw_pct = job.get("percentage")
    if raw_pct is None:
        raw_pct = job.get("progress")
    if stage == "queued":
        pct = 0
    elif stage == "done":
        pct = 100
    else:
        try:
            pct = max(0, min(100, int(round(float(raw_pct or 0)))))
        except (TypeError, ValueError):
            pct = 0
    stage_msg = str(job.get("stageMessage") or "").strip()
    return stage, pct, stage_msg


def format_poll_progress_line(job_id: str, job: Dict[str, Any]) -> str:
    stage, pct, stage_msg = extract_job_progress(job)
    queue_pos = int(job.get("queuePosition") or 0)
    if stage == "queued" and queue_pos > 0:
        detail = f"position #{queue_pos}"
        if stage_msg:
            detail = f"{detail}, {stage_msg}"
        return f"[kineticmv] {job_id}: [{stage}] {pct}% — {detail}"
    if stage_msg:
        return f"[kineticmv] {job_id}: [{stage}] {pct}% — {stage_msg}"
    return f"[kineticmv] {job_id}: [{stage}] {pct}%"


def poll_until_terminal(
    api_url: str,
    api_key: str,
    job_id: str,
    poll_interval: float,
    trial_token: Optional[str] = None,
) -> Dict[str, Any]:
    last_key: Optional[Tuple[str, int, str, int]] = None
    consecutive_errors = 0

    while True:
        try:
            if trial_token:
                job = api_request(
                    api_url,
                    "GET",
                    f"/v1/trial/jobs/{job_id}",
                    extra_headers={"X-Trial-Token": trial_token},
                )
            else:
                job = api_request(api_url, "GET", f"/v1/jobs/{job_id}", api_key=api_key)
            consecutive_errors = 0
        except ApiError as exc:
            if exc.status not in TRANSIENT_HTTP_STATUSES:
                raise
            consecutive_errors += 1
            if consecutive_errors >= 6:
                raise RuntimeError(f"Lost connection while polling {job_id}: {exc}") from None
            log(f"[kineticmv] Transient poll error ({consecutive_errors}/6): {exc}")
            time.sleep(max(1.0, poll_interval))
            continue
        except Exception as exc:
            consecutive_errors += 1
            if consecutive_errors >= 6:
                raise RuntimeError(f"Lost connection while polling {job_id}: {exc}") from None
            log(f"[kineticmv] Transient poll error ({consecutive_errors}/6): {exc}")
            time.sleep(max(1.0, poll_interval))
            continue

        stage, pct, stage_msg = extract_job_progress(job)
        queue_pos = int(job.get("queuePosition") or 0)

        state_key = (stage, pct, stage_msg, queue_pos)
        if state_key != last_key:
            last_key = state_key
            log(format_poll_progress_line(job_id, job))

        if stage in ("done", "failed", "canceled"):
            return job

        time.sleep(max(0.5, poll_interval))


def print_job_result(
    job: Dict[str, Any],
    local_output: Optional[Path],
    as_json: bool,
) -> int:
    stage, pct, stage_msg = extract_job_progress(job)
    status = str(job.get("status") or stage)
    result = job.get("result") or {}
    payload = dict(job)
    payload.setdefault("stage", stage)
    payload.setdefault("percentage", pct)
    payload.setdefault("progress", pct)
    if local_output is not None:
        payload["localOutputPath"] = str(local_output)

    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0 if status == "done" else 1

    print(f"Job ID:          {job.get('jobId')}")
    print(f"Stage:           [{stage}] {pct}%")
    if stage_msg:
        print(f"Stage Message:   {stage_msg}")
    print(f"Status:          {status}")
    print(f"Progress:        {pct}%")
    print(f"Mode:            {job.get('mode')}")
    if status == "queued" and job.get("queuePosition"):
        print(f"Queue Position:  #{job.get('queuePosition')}")
    if status == "done":
        if result.get("detectedBpm") is not None or result.get("tempoTier"):
            bpm_str = f"{result.get('detectedBpm')} BPM" if result.get("detectedBpm") is not None else "n/a"
            tier_str = result.get("tempoTier") or "n/a"
            print(f"Audio Analysis:  {bpm_str} ({tier_str})")
        if result.get("resolvedPreset"):
            print(f"Preset:          {result.get('resolvedPreset')}")
        if result.get("width") and result.get("height"):
            dur = f"{result.get('durationSec'):.1f}s" if isinstance(result.get("durationSec"), (int, float)) else "n/a"
            print(f"Output Spec:     {result.get('width')}x{result.get('height')} · {dur} · {format_bytes(result.get('fileSizeBytes'))}")
        if local_output is not None:
            print(f"Local File:      {local_output}")
        if result.get("downloadUrl"):
            print(f"Download URL:    {result.get('downloadUrl')}")
        return 0

    if job.get("error"):
        print(f"Error:           {job.get('error')}")
    if job.get("creditsRefunded"):
        print("Credits:         Refunded")
    return 1


# ============================================================================
# Subcommand Handlers
# ============================================================================


def cmd_version(args: argparse.Namespace, api_url: str, _api_key: str) -> int:
    if args.as_json:
        print(
            json.dumps(
                {
                    "name": "kineticmv",
                    "version": VERSION,
                    "apiUrl": api_url,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print(f"kineticmv {VERSION}")
    return 0


def cmd_health(args: argparse.Namespace, api_url: str, _api_key: str) -> int:
    api_url = require_api_url(api_url)
    data = api_request(api_url, "GET", "/v1/health")
    if args.as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    print(f"Service:         {data.get('service')} v{data.get('version')}")
    print(f"Status:          {'OK' if data.get('ok') else 'DEGRADED'}")
    print(f"Workers Online:  {data.get('workersOnline', 0)}")
    print(f"Queue Depth:     {data.get('queueDepth', 0)}")
    workers = data.get("workers") or []
    for w in workers:
        cur = f" (job: {w.get('currentJobId')})" if w.get("currentJobId") else ""
        print(f"  - {w.get('workerId')}: {w.get('status')}{cur}")
    return 0


def cmd_me(args: argparse.Namespace, api_url: str, api_key: str) -> int:
    api_url = require_api_url(api_url)
    api_key = require_api_key(api_key)
    data = api_request(api_url, "GET", "/v1/me", api_key=api_key)
    if args.as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    print(f"Key Prefix:      {data.get('keyPrefix')}...")
    if data.get("label"):
        print(f"Label:           {data.get('label')}")
    print(f"Plan:            {data.get('plan')}")
    print(f"Status:          {data.get('status')}")
    print(f"Credits Left:    {data.get('creditsRemaining')}")
    recent = data.get("recentJobs") or []
    if recent:
        print(f"Recent Jobs ({len(recent)}):")
        for j in recent:
            stage, pct, _ = extract_job_progress(j)
            print(
                f"  - {j.get('jobId')}  [{j.get('mode')}]  [{stage}] {pct}%"
            )
    return 0


def cmd_presets(args: argparse.Namespace, api_url: str, _api_key: str) -> int:
    api_url = require_api_url(api_url)
    params: Dict[str, str] = {}
    if args.tempo:
        params["tempo"] = args.tempo
    if args.mode:
        params["mode"] = args.mode
    qs = f"?{urllib.parse.urlencode(params)}" if params else ""
    data = api_request(api_url, "GET", f"/v1/presets{qs}")
    if args.as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    presets = data.get("presets") or []
    print(f"KineticMV Presets ({data.get('total', len(presets))}):")
    for p in presets:
        mode_tag = "images" if p.get("hasImages") else "pure  "
        print(
            f"  {p.get('id', ''):30s} [{p.get('tempoTier', ''):6s} | {mode_tag} | {p.get('defaultFormat', ''):17s}]  {p.get('name')}"
        )
        if p.get("tagline"):
            print(f"    {p.get('tagline')}")
    return 0


def _trial_limit_error(exc: ApiError) -> ApiError:
    return ApiError(
        exc.status,
        exc.code,
        (
            f"Daily free 8s trial limit reached ({exc.message}). "
            "Purchase non-expiring credits starting at $1.90 at https://kineticmv.app "
            f"and save KINETICMV_API_KEY in {HOME_ENV_PATH} for unlimited previews and full 1080p MVs."
        ),
        exc.payload,
    )


def cmd_render(args: argparse.Namespace, api_url: str, api_key: str) -> int:
    api_url = require_api_url(api_url)
    use_trial = bool(args.preview) and not bool(api_key)
    if not use_trial:
        api_key = require_api_key(api_key)

    audio_path = Path(args.mp3).expanduser().resolve()
    if not audio_path.is_file():
        raise SystemExit(f"Error: Audio file not found: {args.mp3}")
    if audio_path.suffix.lower() not in AUDIO_EXTS:
        raise SystemExit(
            f"Error: Unsupported audio extension {audio_path.suffix!r}. "
            f"Allowed: {', '.join(sorted(AUDIO_EXTS))}."
        )

    lyrics_path: Optional[Path] = None
    if args.lyrics:
        lyrics_path = Path(args.lyrics).expanduser().resolve()
        if not lyrics_path.is_file():
            raise SystemExit(f"Error: Lyrics file not found: {args.lyrics}")
        if lyrics_path.suffix.lower() not in LYRICS_EXTS:
            raise SystemExit(
                f"Error: Unsupported lyrics extension {lyrics_path.suffix!r}. "
                f"Allowed: {', '.join(sorted(LYRICS_EXTS))}."
            )

    image_paths = collect_images(args.images)
    overrides = parse_overrides(args.overrides)

    # Build upload manifest
    upload_entries: List[Tuple[str, Path, str]] = []  # (role, path, content_type)
    upload_entries.append(("audio", audio_path, guess_content_type(audio_path)))
    if lyrics_path is not None:
        upload_entries.append(("lyrics", lyrics_path, guess_content_type(lyrics_path)))
    for img_path in image_paths:
        upload_entries.append(("image", img_path, guess_content_type(img_path)))

    presign_req = {
        "files": [
            {
                "name": fp.name,
                "contentType": ctype,
                "size": fp.stat().st_size,
            }
            for (_role, fp, ctype) in upload_entries
        ]
    }

    if use_trial:
        try:
            presign_resp = api_request(
                api_url,
                "POST",
                "/v1/trial/presign",
                body=presign_req,
            )
        except ApiError as exc:
            if exc.status == 429 or exc.code == "TRIAL_LIMIT_REACHED":
                raise _trial_limit_error(exc) from None
            raise
        remaining_before = presign_resp.get("remainingToday")
        rem_str = str(remaining_before) if remaining_before is not None else "?"
        log(
            f"[kineticmv] No API key found — running free 8s trial preview "
            f"({rem_str}/2 remaining today)..."
        )
    else:
        log(
            f"[kineticmv] Presigning {len(upload_entries)} file(s) "
            f"(audio + {'lyrics + ' if lyrics_path else ''}{len(image_paths)} image(s))..."
        )
        presign_resp = api_request(
            api_url,
            "POST",
            "/v1/uploads/presign",
            api_key=api_key,
            body=presign_req,
        )

    signed_files = presign_resp.get("files") or []
    if len(signed_files) != len(upload_entries):
        raise RuntimeError("Presign response file count mismatch.")

    audio_asset: Dict[str, Any] = {}
    lyrics_asset: Optional[Dict[str, Any]] = None
    image_assets: List[Dict[str, Any]] = []

    for idx, ((role, fp, ctype), signed) in enumerate(zip(upload_entries, signed_files), start=1):
        put_url = signed["putUrl"]
        cos_key = signed["cosKey"]
        signed_ctype = signed.get("contentType") or ctype
        log(f"[kineticmv] Uploading ({idx}/{len(upload_entries)}): {fp.name} ({format_bytes(fp.stat().st_size)})")
        upload_file_put(put_url, fp, signed_ctype)

        asset_obj = {"name": fp.name, "cosKey": cos_key}
        if role == "audio":
            audio_asset = asset_obj
        elif role == "lyrics":
            lyrics_asset = asset_obj
        else:
            image_assets.append(asset_obj)

    if args.lyrics_text:
        lyrics_text = args.lyrics_text.replace("\\n", "\n")
        if lyrics_asset is None:
            lyrics_asset = {"text": lyrics_text}
        else:
            lyrics_asset["text"] = lyrics_text

    mode = "preview" if args.preview else "full"
    job_payload: Dict[str, Any] = {
        "mode": mode,
        "audio": audio_asset,
        "images": image_assets,
        "format": args.format,
        "preset": args.preset,
        "overrides": overrides,
        "startSec": args.start,
        "durationSec": args.duration,
    }
    if lyrics_asset is not None:
        job_payload["lyrics"] = lyrics_asset
    if args.title:
        job_payload["title"] = args.title
    if args.artist:
        job_payload["artist"] = args.artist

    if use_trial:
        try:
            created = api_request(
                api_url,
                "POST",
                "/v1/trial/jobs",
                body=job_payload,
            )
        except ApiError as exc:
            if exc.status == 429 or exc.code == "TRIAL_LIMIT_REACHED":
                raise _trial_limit_error(exc) from None
            raise
        job_id = created["jobId"]
        trial_token = created.get("trialToken")
        if not trial_token:
            raise RuntimeError("Trial job response missing trialToken.")
        log(
            f"[kineticmv] Created free trial job {job_id} (mode=preview, format={args.format}, "
            f"preset={args.preset}, remainingToday={created.get('remainingToday', '?')}/2)"
        )
        final_job = poll_until_terminal(
            api_url=api_url,
            api_key="",
            job_id=job_id,
            poll_interval=args.poll_interval,
            trial_token=trial_token,
        )
    else:
        created = api_request(
            api_url,
            "POST",
            "/v1/jobs",
            api_key=api_key,
            body=job_payload,
        )
        job_id = created["jobId"]
        log(
            f"[kineticmv] Created job {job_id} (mode={mode}, format={args.format}, preset={args.preset}, "
            f"creditsCharged={created.get('creditsCharged', 0)}, creditsRemaining={created.get('creditsRemaining', '?')})"
        )
        final_job = poll_until_terminal(
            api_url=api_url,
            api_key=api_key,
            job_id=job_id,
            poll_interval=args.poll_interval,
        )

    local_out: Optional[Path] = None
    if final_job.get("status") == "done" and not args.no_download:
        download_url = (final_job.get("result") or {}).get("downloadUrl")
        if download_url:
            out_path = (
                Path(args.out).expanduser().resolve()
                if args.out
                else Path.cwd() / f"{audio_path.stem}-kineticmv.mp4"
            )
            log(f"[kineticmv] Downloading rendered MP4 to {out_path}...")
            nbytes = download_file_stream(download_url, out_path)
            log(f"[kineticmv] Saved {out_path} ({format_bytes(nbytes)})")
            local_out = out_path

    return print_job_result(final_job, local_out, args.as_json)


def cmd_status(args: argparse.Namespace, api_url: str, api_key: str) -> int:
    api_url = require_api_url(api_url)
    api_key = require_api_key(api_key)

    if args.wait:
        job = poll_until_terminal(
            api_url=api_url,
            api_key=api_key,
            job_id=args.job_id,
            poll_interval=args.poll_interval,
        )
    else:
        job = api_request(api_url, "GET", f"/v1/jobs/{args.job_id}", api_key=api_key)

    local_out: Optional[Path] = None
    if job.get("status") == "done" and args.out:
        download_url = (job.get("result") or {}).get("downloadUrl")
        if download_url:
            out_path = Path(args.out).expanduser().resolve()
            log(f"[kineticmv] Downloading rendered MP4 to {out_path}...")
            nbytes = download_file_stream(download_url, out_path)
            log(f"[kineticmv] Saved {out_path} ({format_bytes(nbytes)})")
            local_out = out_path

    return print_job_result(job, local_out, args.as_json)


def cmd_cancel(args: argparse.Namespace, api_url: str, api_key: str) -> int:
    api_url = require_api_url(api_url)
    api_key = require_api_key(api_key)
    data = api_request(
        api_url,
        "POST",
        f"/v1/jobs/{args.job_id}/cancel",
        api_key=api_key,
        body={},
    )
    if args.as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    print(f"Job ID:    {data.get('jobId')}")
    print(f"Status:    {data.get('status')}")
    print(f"Refunded:  {'yes' if data.get('refunded') else 'no'}")
    if data.get("message"):
        print(f"Note:      {data.get('message')}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--api-url",
        default=argparse.SUPPRESS,
        help=f"KineticMV API base URL (overrides KINETICMV_API_URL; default: {DEFAULT_API_URL})",
    )
    common.add_argument(
        "--api-key",
        default=argparse.SUPPRESS,
        help="KineticMV Bearer API key (overrides KINETICMV_API_KEY)",
    )

    parser = argparse.ArgumentParser(
        prog="kineticmv.py",
        description="KineticMV Cloud Rendering CLI (zero-dependency Python 3 stdlib)",
        parents=[common],
    )
    parser.add_argument(
        "-V",
        "--version",
        action="version",
        version=f"kineticmv {VERSION}",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # version
    p_version = sub.add_parser("version", parents=[common], help="Print CLI version")
    p_version.add_argument("--json", action="store_true", dest="as_json", help="Output raw JSON")
    p_version.set_defaults(handler=cmd_version)

    # health
    p_health = sub.add_parser("health", parents=[common], help="Check API gateway & worker health")
    p_health.add_argument("--json", action="store_true", dest="as_json", help="Output raw JSON")
    p_health.set_defaults(handler=cmd_health)

    # me
    p_me = sub.add_parser("me", parents=[common], help="Inspect API key credits and recent jobs")
    p_me.add_argument("--json", action="store_true", dest="as_json", help="Output raw JSON")
    p_me.set_defaults(handler=cmd_me)

    # presets
    p_presets = sub.add_parser("presets", parents=[common], help="List all 36 curated master presets")
    p_presets.add_argument("--tempo", choices=("slow", "medium", "fast"), help="Filter by tempo tier")
    p_presets.add_argument("--mode", choices=("images", "pure"), help="Filter by image vs pure-lyric mode")
    p_presets.add_argument("--json", action="store_true", dest="as_json", help="Output raw JSON")
    p_presets.set_defaults(handler=cmd_presets)

    # render
    p_render = sub.add_parser("render", parents=[common], help="Upload media and render a KineticMV MP4")
    p_render.add_argument("--mp3", required=True, help="Path to audio file (.mp3/.wav/.m4a/.flac/.ogg)")
    p_render.add_argument("--lyrics", default=None, help="Optional lyrics file (.lrc/.srt/.txt)")
    p_render.add_argument("--lyrics-text", default=None, help="Optional inline lyrics text")
    p_render.add_argument(
        "--images",
        nargs="+",
        default=None,
        help="Optional image file(s) or directory (0 images -> Pure Lyric Showpiece mode)",
    )
    p_render.add_argument(
        "--preset",
        default="auto",
        help="Master preset ID or 'auto' (default: auto)",
    )
    p_render.add_argument(
        "--format",
        choices=VALID_FORMATS,
        default="vertical-9x16",
        help="Output aspect format (default: vertical-9x16)",
    )
    p_render.add_argument(
        "--preview",
        action="store_true",
        help="Render a free 8-second chorus preview (0 credits; works keyless for 2 free previews/day)",
    )
    p_render.add_argument("--start", type=float, default=0.0, help="Start offset in seconds (default: 0)")
    p_render.add_argument("--duration", type=float, default=0.0, help="Clip duration in seconds (0 = auto/full)")
    p_render.add_argument("--title", default=None, help="Optional song title displayed in header")
    p_render.add_argument("--artist", default=None, help="Optional artist name displayed in header")
    p_render.add_argument(
        "--overrides",
        default=None,
        help="Optional recipe overrides JSON string or @path/to/overrides.json",
    )
    p_render.add_argument(
        "--out",
        default=None,
        help="Output MP4 path (default: <mp3_stem>-kineticmv.mp4)",
    )
    p_render.add_argument(
        "--no-download",
        action="store_true",
        help="Skip downloading the rendered MP4 locally (return download URL only)",
    )
    p_render.add_argument(
        "--poll-interval",
        type=float,
        default=2.5,
        help="Job status polling interval in seconds (default: 2.5)",
    )
    p_render.add_argument("--json", action="store_true", dest="as_json", help="Output final payload as JSON")
    p_render.set_defaults(handler=cmd_render)

    # status
    p_status = sub.add_parser("status", parents=[common], help="Check status of an existing render job")
    p_status.add_argument("job_id", help="Job ID (e.g. job_...)")
    p_status.add_argument("--wait", action="store_true", help="Wait until the job finishes")
    p_status.add_argument("--out", default=None, help="Download completed MP4 to this path")
    p_status.add_argument(
        "--poll-interval",
        type=float,
        default=2.5,
        help="Polling interval when --wait is set (default: 2.5)",
    )
    p_status.add_argument("--json", action="store_true", dest="as_json", help="Output raw JSON")
    p_status.set_defaults(handler=cmd_status)

    # cancel
    p_cancel = sub.add_parser("cancel", parents=[common], help="Cancel a queued or running job")
    p_cancel.add_argument("job_id", help="Job ID to cancel")
    p_cancel.add_argument("--json", action="store_true", dest="as_json", help="Output raw JSON")
    p_cancel.set_defaults(handler=cmd_cancel)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    api_url, api_key = resolve_credentials(
        getattr(args, "api_url", None),
        getattr(args, "api_key", None),
    )

    try:
        return int(args.handler(args, api_url, api_key))
    except ApiError as exc:
        if getattr(args, "as_json", False):
            print(
                json.dumps(
                    {
                        "error": {
                            "status": exc.status,
                            "code": exc.code,
                            "message": exc.message,
                        }
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        else:
            log(f"Error: {exc}")
        return 1
    except RuntimeError as exc:
        if getattr(args, "as_json", False):
            print(json.dumps({"error": {"message": str(exc)}}, ensure_ascii=False, indent=2))
        else:
            log(f"Error: {exc}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
