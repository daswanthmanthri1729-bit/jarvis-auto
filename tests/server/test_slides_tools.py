"""Presentations by voice: every format saves, the deck holds what the brain wrote."""

from __future__ import annotations

import pytest

from ultron.server import slides_tools

SLIDES = [
    {"title": "Problem", "bullets": ["Fridges waste food", "<script>x</script>"], "notes": "Say it slowly"},
    {"title": "Plan", "bullets": ["MVP in 4 weeks"]},
    {"title": "  "},  # no title: dropped
]


@pytest.fixture(autouse=True)
def _folder(monkeypatch, tmp_path):
    monkeypatch.setenv("ULTRON_SLIDES_DIR", str(tmp_path))


def test_pptx_holds_slides_and_notes():
    from pptx import Presentation

    deck = Presentation(str(slides_tools.make("Fridge Plan", SLIDES, "pptx")))
    assert [s.shapes.title.text for s in deck.slides] == ["Fridge Plan", "Problem", "Plan"]
    assert deck.slides[1].notes_slide.notes_text_frame.text == "Say it slowly"


def test_reveal_escapes_text():
    text = slides_tools.make("Deck", SLIDES, "reveal").read_text(encoding="utf-8")
    assert "&lt;script&gt;" in text and "<script>x" not in text
    assert text.count("<section>") == 3 and "reveal.js@6.0.2" in text


@pytest.mark.parametrize("fmt,front", [("marp", "marp: true"), ("slidev", "title: Deck")])
def test_markdown_decks(fmt, front):
    text = slides_tools.make("Deck", SLIDES, fmt).read_text(encoding="utf-8")
    assert front in text and text.count("\n---\n\n") == 3  # front matter end + 2 slide breaks and "- MVP in 4 weeks" in text


def test_voice_reply_and_empty_deck():
    said = slides_tools.run("make_presentation", {"title": "Deck", "slides": SLIDES, "format": "marp"}, "")
    assert "2 slides" in said and "marp-cli" in said
    assert "at least one slide" in slides_tools.run("make_presentation", {"title": "x", "slides": []}, "")
