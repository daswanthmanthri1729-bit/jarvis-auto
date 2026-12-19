import pytest

from ultron.ultron_desktop import wake_patterns


def test_own_name_wakes_and_ultron_still_does():
    prefix, anywhere = wake_patterns("Friday")
    assert anywhere.search("hey friday what's the time")
    assert anywhere.search("ultron open chrome") and anywhere.search("optimus, lock the pc")
    assert prefix.sub("", "Hey Friday, open Chrome").strip() == "open Chrome"
    assert not anywhere.search("I'll see you on fridays")
    two = wake_patterns("Iron Man")[1]
    assert two.search("ok iron man play music") and two.search("ironman play music")


def test_no_name_is_the_old_behaviour():
    prefix, anywhere = wake_patterns("")
    assert prefix.sub("", "Hey Ultron, what's the time?").strip() == "what's the time?"
    assert not anywhere.search("friday")


def test_name_is_saved_and_checked(monkeypatch, tmp_path):
    pytest.importorskip("fastapi")
    from ultron.server import control

    monkeypatch.setattr(control, "get_config_dir", lambda: tmp_path)
    assert control.wake_name() == ""
    assert control.set_wake_name("Friday") == "" and control.wake_name() == "Friday"
    assert control.set_wake_name("rm -rf /") != "" and control.wake_name() == "Friday"
    assert control.set_wake_name("a b c") != ""
    assert control.set_wake_name("") == "" and control.wake_name() == ""
