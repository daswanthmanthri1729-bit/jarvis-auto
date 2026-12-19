"""Presentations by voice: "Ultron, make a 6-slide deck on our launch plan".

The brain writes the slides (title, bullets, speaker notes); this saves them in
~/Documents/Ultron Presentations and opens the file. Formats, all MIT-licensed:
- pptx:   PowerPoint, with python-pptx (scanny/python-pptx). Opens in PowerPoint,
          Google Slides and Keynote.
- reveal: one HTML file using reveal.js (hakimel/reveal.js) from the jsDelivr CDN.
- marp:   Marp markdown (marp-team/marp); export with `npx @marp-team/marp-cli`.
- slidev: Slidev markdown (slidevjs/slidev); present with `npx @slidev/cli`.
Saving a new file in your own Documents folder needs no extra yes.
"""

from __future__ import annotations

import html
import os
import re
import time
from pathlib import Path
from typing import Any

from ultron.server import assistant_tools as at

REVEAL = "https://cdn.jsdelivr.net/npm/reveal.js@6.0.2/dist"
MAX_SLIDES = 30
FORMATS = ("pptx", "reveal", "marp", "slidev")

TOOLS = [
    at._fn(
        "make_presentation",
        "Make a slide deck and open it. Write the slides yourself: short titles, 3 to 5 short "
        "bullets each, and speaker notes. format: pptx (PowerPoint, the default), reveal (web "
        "slides), marp or slidev (markdown decks).",
        {
            "title": {"type": "string"},
            "format": {"type": "string", "enum": list(FORMATS)},
            "slides": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string"},
                        "bullets": {"type": "array", "items": {"type": "string"}},
                        "notes": {"type": "string"},
                    },
                    "required": ["title"],
                },
            },
        },
        ["title", "slides"],
    )
]
NAMES = {t["function"]["name"] for t in TOOLS}


def folder() -> Path:
    return Path(os.environ.get("ULTRON_SLIDES_DIR", Path.home() / "Documents" / "Ultron Presentations"))


def clean(slides: Any) -> list[dict[str, Any]]:
    out = []
    for s in (slides if isinstance(slides, list) else [])[:MAX_SLIDES]:
        if not isinstance(s, dict) or not str(s.get("title", "")).strip():
            continue
        bullets = s.get("bullets") if isinstance(s.get("bullets"), list) else []
        out.append(
            {
                "title": str(s["title"]).strip()[:200],
                "bullets": [str(b).strip()[:300] for b in bullets if str(b).strip()][:10],
                "notes": str(s.get("notes") or "").strip()[:2000],
            }
        )
    return out


def pptx(title: str, slides: list[dict[str, Any]], path: Path) -> None:
    from pptx import Presentation

    deck = Presentation()
    cover = deck.slides.add_slide(deck.slide_layouts[0])
    cover.shapes.title.text = title
    for s in slides:
        slide = deck.slides.add_slide(deck.slide_layouts[1])  # title and content
        slide.shapes.title.text = s["title"]
        body = slide.placeholders[1].text_frame
        body.text = s["bullets"][0] if s["bullets"] else ""
        for b in s["bullets"][1:]:
            body.add_paragraph().text = b
        if s["notes"]:
            slide.notes_slide.notes_text_frame.text = s["notes"]
    deck.save(path)


def reveal(title: str, slides: list[dict[str, Any]]) -> str:
    e = html.escape
    sections = [f"<section><h1>{e(title)}</h1></section>"]
    for s in slides:
        items = "".join(f"<li>{e(b)}</li>" for b in s["bullets"])
        notes = f'<aside class="notes">{e(s["notes"])}</aside>' if s["notes"] else ""
        sections.append(f"<section><h2>{e(s['title'])}</h2><ul>{items}</ul>{notes}</section>")
    return (
        f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>{e(title)}</title>'
        f'<link rel="stylesheet" href="{REVEAL}/reveal.css"><link rel="stylesheet" href="{REVEAL}/theme/black.css">'
        f'</head><body><div class="reveal"><div class="slides">{"".join(sections)}</div></div>'
        f'<script src="{REVEAL}/reveal.js"></script><script>Reveal.initialize({{hash: true}});</script></body></html>'
    )


def markdown(title: str, slides: list[dict[str, Any]], kind: str) -> str:
    front = "---\nmarp: true\ntheme: default\npaginate: true\n---\n" if kind == "marp" else (
        f"---\ntheme: default\ntitle: {title}\n---\n"
    )
    parts = [f"{front}\n# {title}\n"]
    for s in slides:
        bullets = "\n".join(f"- {b}" for b in s["bullets"])
        notes = f"\n\n<!--\n{s['notes'].replace('-->', '')}\n-->" if s["notes"] else ""
        parts.append(f"# {s['title']}\n\n{bullets}{notes}\n")
    return "\n---\n\n".join(parts)


def make(title: str, slides: Any, fmt: str = "pptx") -> Path:
    slides = clean(slides)
    if not slides:
        raise ValueError("no slides")
    fmt = fmt if fmt in FORMATS else "pptx"
    title = title.strip()[:200] or "Presentation"
    name = "-".join(re.findall(r"[A-Za-z0-9]+", title))[:60] or "slides"
    folder().mkdir(parents=True, exist_ok=True)
    ext = {"pptx": ".pptx", "reveal": ".html", "marp": ".marp.md", "slidev": ".slides.md"}[fmt]
    path = folder() / f"{time.strftime('%Y-%m-%d_%H%M')}_{name}{ext}"
    if fmt == "pptx":
        pptx(title, slides, path)
    else:
        text = reveal(title, slides) if fmt == "reveal" else markdown(title, slides, fmt)
        path.write_text(text, encoding="utf-8")
    return path


def run(name: str, args: dict[str, Any], said: str) -> Any:
    fmt = str(args.get("format") or "pptx")
    try:
        path = make(str(args.get("title") or ""), args.get("slides"), fmt)
    except ValueError:
        return "I need at least one slide with a title. What should the deck say?"
    if hasattr(os, "startfile") and fmt in ("pptx", "reveal"):
        os.startfile(path)  # type: ignore[attr-defined]  # Windows: PowerPoint or the browser
    tip = {
        "marp": " To export it, run npx @marp-team/marp-cli on it with --pptx or --pdf.",
        "slidev": " To present it, run npx @slidev/cli on it.",
    }.get(fmt, "")
    return f"Your deck is ready: {path.name}, {len(clean(args.get('slides')))} slides, in {folder().name}.{tip}"


def execute(action: str, args: dict[str, Any]) -> str:
    return f"Unknown action {action}"  # nothing here waits for a yes
