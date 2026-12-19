import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "set_key", Path(__file__).parents[1] / "configs" / "set_key.py"
)
set_key = importlib.util.module_from_spec(spec)
spec.loader.exec_module(set_key)


def test_save_replaces_old_key_and_keeps_others(tmp_path):
    f = tmp_path / "cloud-keys.env"
    f.write_text("TELEGRAM_BOT_TOKEN=t\nOPENROUTER_API_KEY=old\nULTRON_PROVIDER=nvidia\n")
    set_key.save(f, "openrouter", "sk-new-1234567")
    lines = f.read_text().splitlines()
    assert lines == [
        "TELEGRAM_BOT_TOKEN=t",
        "OPENROUTER_API_KEY=sk-new-1234567",
        "ULTRON_PROVIDER=openrouter",
    ]


def test_save_creates_the_file(tmp_path):
    f = tmp_path / "sub" / "cloud-keys.env"
    set_key.save(f, "nvidia", "nvapi-123456789")
    assert "NVIDIA_API_KEY=nvapi-123456789" in f.read_text()
