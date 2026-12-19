from ultron.ultron_desktop import popup_alpha, popup_caption


def test_popup_stays_while_active_then_fades():
    assert popup_alpha(True, 99) == 1.0
    assert popup_alpha(False, 1) == 1.0  # holds after the answer
    assert 0 < popup_alpha(False, 4.5) < 1  # fading
    assert popup_alpha(False, 6) == 0.0  # gone


def test_popup_caption_shows_newest_words_of_this_call():
    said = [(10.0, "It is sunny."), (12.0, "Twenty degrees.")]
    assert popup_caption("speaking", 9, (11.0, "weather?"), said) == (
        "Twenty degrees.",
        False,
    )
    assert popup_caption("thinking", 9, (13.0, "weather?"), said) == (
        "\u201cweather?\u201d",
        True,
    )
    # older words belong to the last call: show what Ultron is doing instead
    assert popup_caption("hearing", 20, (13.0, "x"), said) == ("Listening\u2026", False)
    assert popup_caption("thinking", 20, (0.0, ""), []) == ("Thinking\u2026", False)
