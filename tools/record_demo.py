"""Capture real CLI stdout and render terminal replay GIF, MP4, and manifest.json."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
VIDEO_DIR = ROOT / "docs" / "video"


def _mono_font(size: int = 16) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
        "/usr/share/texmf/fonts/opentype/public/lm/lmmono8-regular.otf",
    ]
    for fp in candidates:
        if Path(fp).is_file():
            return ImageFont.truetype(fp, size=size)
    return ImageFont.load_default()


def _render_frame(lines: list[tuple[str, tuple[int, int, int]]], title: str) -> Image.Image:
    width, height = 980, 540
    img = Image.new("RGB", (width, height), color=(15, 23, 42))
    draw = ImageDraw.Draw(img)

    # Window title bar.
    draw.rectangle([(0, 0), (width, 38)], fill=(30, 41, 59))
    draw.ellipse([(16, 12), (30, 26)], fill=(239, 68, 68))
    draw.ellipse([(38, 12), (52, 26)], fill=(245, 158, 11))
    draw.ellipse([(60, 12), (74, 26)], fill=(34, 197, 94))
    font = _mono_font(15)
    draw.text((96, 11), title, fill=(203, 213, 225), font=font)

    y = 52
    for text, color in lines[-23:]:
        draw.text((20, y), text[:108], fill=color, font=font)
        y += 20
    return img


def main() -> int:
    VIDEO_DIR.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["PYTHONPATH"] = str(ROOT / "src")

    # Warm Python import cache before timing segments.
    subprocess.run(
        [sys.executable, "-c", "import prometheus_alert_burn_auditor"],
        cwd=ROOT,
        env=env,
        check=True,
    )

    commands = [
        (
            "burn-auditor compare",
            [sys.executable, "-m", "prometheus_alert_burn_auditor.cli", "compare"],
        ),
        (
            "burn-auditor audit-contracts --strict",
            [
                sys.executable,
                "-m",
                "prometheus_alert_burn_auditor.cli",
                "audit-contracts",
                "--strict",
            ],
        ),
        (
            "burn-auditor floor",
            [sys.executable, "-m", "prometheus_alert_burn_auditor.cli", "floor"],
        ),
    ]

    manifest_entries: list[dict[str, object]] = []
    frames: list[Image.Image] = []
    buffer: list[tuple[str, tuple[int, int, int]]] = []

    for display_cmd, argv in commands:
        t0 = time.perf_counter()
        proc = subprocess.run(argv, cwd=ROOT, env=env, capture_output=True, text=True, check=False)
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        manifest_entries.append(
            {
                "command": display_cmd,
                "exit_code": proc.returncode,
                "duration_ms": elapsed_ms,
                "stdout_lines": len(proc.stdout.splitlines()),
            }
        )

        buffer.append((f"$ {display_cmd}", (56, 189, 248)))
        for _ in range(4):
            frames.append(_render_frame(buffer, f"prometheus-alert-burn-auditor | {display_cmd}"))

        for line in proc.stdout.splitlines():
            color = (226, 232, 240)
            if "[CRITICAL]" in line or "Claim supported by 30-day sample: no" in line:
                color = (251, 113, 133)
            elif "[HIGH]" in line:
                color = (251, 191, 36)
            elif "100.00%" in line:
                color = (74, 222, 128)
            buffer.append((line, color))
            frames.append(_render_frame(buffer, f"prometheus-alert-burn-auditor | {display_cmd}"))

        status_color = (74, 222, 128) if proc.returncode == 0 else (251, 113, 133)
        buffer.append((f"[exit {proc.returncode} in {elapsed_ms} ms]", status_color))
        buffer.append(("", (226, 232, 240)))
        for _ in range(10):
            frames.append(_render_frame(buffer, f"prometheus-alert-burn-auditor | {display_cmd}"))

    manifest = {
        "note": "Replay of real captured CLI stdout paced by recorded command execution.",
        "fps": 6,
        "frames": len(frames),
        "segments": manifest_entries,
    }
    (VIDEO_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        for idx, frame in enumerate(frames):
            frame.save(tmp_path / f"frame_{idx:04d}.png", format="PNG")

        mp4_path = VIDEO_DIR / "demo.mp4"
        gif_path = VIDEO_DIR / "demo.gif"
        palette_path = tmp_path / "palette.png"

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                "6",
                "-i",
                str(tmp_path / "frame_%04d.png"),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(mp4_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                "6",
                "-i",
                str(tmp_path / "frame_%04d.png"),
                "-vf",
                "palettegen",
                str(palette_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-framerate",
                "6",
                "-i",
                str(tmp_path / "frame_%04d.png"),
                "-i",
                str(palette_path),
                "-lavfi",
                "paletteuse=dither=bayer",
                str(gif_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    gif_kb = round(gif_path.stat().st_size / 1024.0, 1)
    print(f"Generated docs/video/demo.gif ({gif_kb} KB), demo.mp4, and manifest.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
