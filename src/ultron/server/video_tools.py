"""Ultron video editing: subtitles, cut silences, split scenes, trim, merge.

Uses FFmpeg (installed by Setup Ultron.cmd), faster-whisper (already Ultron's
speech-to-text) and PySceneDetect. All offline and free. The user picks videos
with find_files first ("find my latest video in Downloads"), then refers to
them by number. Edits never touch the original: each writes a new file next to
it. Jobs run in the background and Ultron says when they are done.
"""

from __future__ import annotations

import logging
import re
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from typing import Any

from ultron.server import assistant_tools as at

logger = logging.getLogger(__name__)

_S = {"type": "string"}
_I = {"type": "integer"}
_NUM = {"type": "integer", "description": "Number from the last find_files result"}

TOOLS = [
    at._fn(
        "video_subtitles",
        "Make subtitles for a video (offline speech recognition): writes an .srt, and with "
        "burn=true also a copy with the subtitles drawn on.",
        {"number": _NUM, "burn": {"type": "boolean"}},
        ["number"],
    ),
    at._fn(
        "video_cut_silence",
        "Cut the silent pauses out of a video (talking-head / tutorial clean-up).",
        {"number": _NUM},
        ["number"],
    ),
    at._fn(
        "video_scenes",
        "Split a video into one file per scene (automatic scene detection).",
        {"number": _NUM},
        ["number"],
    ),
    at._fn(
        "video_trim",
        "Keep only part of a video. start/end like '0:10', '1:02:30' or seconds.",
        {"number": _NUM, "start": _S, "end": _S},
        ["number", "start", "end"],
    ),
    at._fn(
        "video_merge",
        "Join several videos into one, in the order given.",
        {"numbers": {"type": "array", "items": _I}},
        ["numbers"],
    ),
]
NAMES = {t["function"]["name"] for t in TOOLS}

_VIDEO_EXT = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv"}
_ENCODE = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
_JOB = threading.Lock()  # one video job at a time: they are CPU-heavy


def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    winget = Path.home() / "AppData/Local/Microsoft/WinGet/Links/ffmpeg.exe"
    if winget.exists():
        return str(winget)
    raise RuntimeError("FFmpeg is not installed. Run Setup Ultron.cmd again.")


def _run(args: list[str], cwd: Path | None = None) -> str:
    r = subprocess.run(
        [_ffmpeg(), "-hide_banner", "-y", *args],
        cwd=cwd, capture_output=True, text=True, errors="replace",
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if r.returncode != 0:
        raise RuntimeError("FFmpeg failed: " + r.stderr.strip()[-300:])
    return r.stderr


def _new(src: Path, tag: str, ext: str | None = None) -> Path:
    """A path next to src that doesn't exist yet: clip_subtitled.mp4, clip_subtitled-2.mp4..."""
    ext = src.suffix if ext is None else ext
    out = src.with_name(f"{src.stem}_{tag}{ext}")
    n = 2
    while out.exists():
        out = src.with_name(f"{src.stem}_{tag}-{n}{ext}")
        n += 1
    return out


def parse_time(t: Any) -> float:
    """'1:02:30', '0:10', '75' or '75.5' -> seconds."""
    parts = str(t).strip().split(":")
    if not 1 <= len(parts) <= 3 or not all(re.fullmatch(r"\d+(\.\d+)?", p) for p in parts):
        raise ValueError(f"I can't read the time {t!r}. Say it like 1:30 or 90.")
    secs = 0.0
    for p in parts:
        secs = secs * 60 + float(p)
    return secs


def _srt_time(s: float) -> str:
    ms = round(s * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def to_srt(segments: list[tuple[float, float, str]]) -> str:
    return "".join(
        f"{i}\n{_srt_time(a)} --> {_srt_time(b)}\n{text.strip()}\n\n"
        for i, (a, b, text) in enumerate(segments, 1)
    )


def keep_segments(duration: float, silences: list[tuple[float, float]],
                  pad: float = 0.12, min_len: float = 0.25) -> list[tuple[float, float]]:
    """The speaking parts between silences, padded so words aren't clipped."""
    keep, t = [], 0.0
    for a, b in silences + [(duration, duration)]:
        s, e = max(0.0, t - pad), min(duration, a + pad)
        if e - s >= min_len:
            if keep and s <= keep[-1][1]:
                keep[-1] = (keep[-1][0], e)
            else:
                keep.append((s, e))
        t = b
    return keep


def _silences(stderr: str) -> tuple[float, list[tuple[float, float]]]:
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
    if not m:
        raise RuntimeError("couldn't read the video's length")
    duration = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])
    starts = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", stderr)]
    if len(ends) < len(starts):  # silent till the end
        ends.append(duration)
    return duration, list(zip(starts, ends))


# -- the jobs (run in a background thread) -------------------------------------


def _subtitles(src: Path, burn: bool) -> str:
    from faster_whisper import WhisperModel

    # int8 runs on any CPU; "small" is the accuracy/speed sweet spot on a laptop.
    model = WhisperModel("small", device="auto", compute_type="int8")
    segs, _ = model.transcribe(str(src), vad_filter=True)
    srt = _new(src, "subtitles", ".srt")
    srt.write_text(to_srt([(s.start, s.end, s.text) for s in segs]), encoding="utf-8")
    if not burn:
        return f"Subtitles saved as {srt.name}."
    out = _new(src, "subtitled")
    with tempfile.TemporaryDirectory() as tmp:
        # The subtitles filter can't take Windows paths (C:\ breaks it), so run it from a temp dir.
        shutil.copy(srt, Path(tmp) / "subs.srt")
        _run(["-i", str(src), "-vf", "subtitles=subs.srt", *_ENCODE, str(out)], cwd=Path(tmp))
    return f"Done. {out.name} has the subtitles burned in, and {srt.name} has them as text."


def _cut_silence(src: Path) -> str:
    log = _run(["-i", str(src), "-af", "silencedetect=noise=-35dB:d=0.6", "-f", "null", "-"])
    duration, silences = _silences(log)
    keep = keep_segments(duration, silences)
    if not keep:
        return f"{src.name} seems to be all silence, so I didn't cut it."
    cut = duration - sum(e - s for s, e in keep)
    if cut < 1:
        return f"{src.name} has no long pauses to cut."
    parts = []
    for i, (s, e) in enumerate(keep):
        f = min(0.03, (e - s) / 2)  # 30 ms fades so cuts don't pop
        parts.append(
            f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{i}];"
            f"[0:a]atrim={s:.3f}:{e:.3f},asetpts=PTS-STARTPTS,"
            f"afade=t=in:d={f:.3f},afade=t=out:st={e - s - f:.3f}:d={f:.3f}[a{i}];"
        )
    joined = "".join(f"[v{i}][a{i}]" for i in range(len(keep)))
    graph = "".join(parts) + f"{joined}concat=n={len(keep)}:v=1:a=1[v][a]"
    out = _new(src, "tight")
    with tempfile.TemporaryDirectory() as tmp:
        script = Path(tmp) / "cuts.txt"
        script.write_text(graph, encoding="utf-8")
        _run(["-i", str(src), "-filter_complex_script", str(script),
              "-map", "[v]", "-map", "[a]", *_ENCODE, str(out)])
    return f"Done. {out.name} is {cut:.0f} seconds shorter ({len(keep)} parts kept)."


def _secs(tc: Any) -> float:
    s = getattr(tc, "seconds", None)  # PySceneDetect 0.7+; older ones only have get_seconds()
    return float(s if s is not None else tc.get_seconds())


def _scenes(src: Path) -> str:
    from scenedetect import ContentDetector, detect

    scenes = detect(str(src), ContentDetector())
    if len(scenes) < 2:
        return f"I found only one scene in {src.name}, so there's nothing to split."
    folder = _new(src, "scenes", "")
    folder.mkdir()
    for i, (a, b) in enumerate(scenes[:200], 1):  # shortcut: caps at 200 scenes, raise if needed
        _run(["-ss", f"{_secs(a):.3f}", "-to", f"{_secs(b):.3f}",
              "-i", str(src), *_ENCODE, str(folder / f"scene-{i:03}.mp4")])
    return f"Done. {min(len(scenes), 200)} scenes are in the folder {folder.name}."


def _trim(src: Path, start: float, end: float) -> str:
    out = _new(src, "trimmed")
    _run(["-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", str(src), *_ENCODE, str(out)])
    return f"Done. The trimmed clip is {out.name}."


def _merge(srcs: list[Path]) -> str:
    out = _new(srcs[0], "merged")
    with tempfile.TemporaryDirectory() as tmp:
        lst = Path(tmp) / "list.txt"
        lst.write_text(
            "".join("file '{}'\n".format(str(p).replace("'", "'\\''")) for p in srcs),
            encoding="utf-8",
        )
        # shortcut: concat needs clips with the same size and frame rate (phone clips are); scale first if not
        _run(["-f", "concat", "-safe", "0", "-i", str(lst), *_ENCODE, str(out)])
    return f"Done. {len(srcs)} videos joined into {out.name}."


def _background(label: str, job, *args) -> str:
    if not _JOB.acquire(blocking=False):
        return "I'm still working on the last video. I'll tell you when it's done."

    def work() -> None:
        try:
            msg = job(*args)
        except Exception as exc:  # report it; never crash the server thread
            logger.warning("video job %s failed: %s", label, exc)
            msg = f"The {label} didn't work: {exc}"
        finally:
            _JOB.release()
        at.push_event("video", msg)
        at._telegram(msg)

    threading.Thread(target=work, daemon=True, name=f"video-{label}").start()
    return f"Working on the {label} now. It can take a few minutes; I'll tell you when it's done."


def _video(n: Any) -> Path:
    try:
        p = at._LAST_FILES[int(n) - 1]
    except (TypeError, ValueError, IndexError):
        raise ValueError("Find the video first (for example: find my latest video in Downloads), "
                         "then use its number.") from None
    if p.suffix.lower() not in _VIDEO_EXT:
        raise ValueError(f"{p.name} isn't a video file.")
    return p


def run(name: str, args: dict[str, Any], said: str) -> Any:
    try:
        if name == "video_merge":
            nums = args.get("numbers") or []
            if len(nums) < 2:
                return "Give me at least two video numbers to join."
            return _background("merge", _merge, [_video(n) for n in nums])
        src = _video(args.get("number"))
        if name == "video_subtitles":
            return _background("subtitles", _subtitles, src, bool(args.get("burn")))
        if name == "video_cut_silence":
            return _background("silence cut", _cut_silence, src)
        if name == "video_scenes":
            return _background("scene split", _scenes, src)
        if name == "video_trim":
            start, end = parse_time(args.get("start")), parse_time(args.get("end"))
            if end <= start:
                return "The end time has to be after the start time."
            return _background("trim", _trim, src, start, end)
    except ValueError as exc:
        return str(exc)
    return f"Unknown video tool {name}"


def execute(action: str, args: dict[str, Any]) -> str:
    return f"Unknown action {action}"  # nothing here needs a yes: edits only create new files


if __name__ == "__main__":  # self-check of the pure helpers (no FFmpeg needed)
    assert parse_time("1:02:30") == 3750 and parse_time("0:10") == 10 and parse_time(75) == 75
    assert to_srt([(1.5, 3.25, " Hi ")]) == "1\n00:00:01,500 --> 00:00:03,250\nHi\n\n"
    assert keep_segments(10, [(2, 5)]) == [(0.0, 2.12), (4.88, 10)]
    assert keep_segments(10, [(0, 10)]) == []
    assert _new(Path("/x/clip.mp4"), "scenes", "").name == "clip_scenes"
    assert _silences("Duration: 00:00:10.00, x\nsilence_start: 2\nsilence_end: 5 |")[1] == [(2, 5)]
    print("video helpers ok")
