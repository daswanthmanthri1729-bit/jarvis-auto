"""Save the brain's API key on this PC: asks for it (hidden) and writes it to
~/.openjarvis/cloud-keys.env with ULTRON_PROVIDER, keeping every other line."""

from __future__ import annotations

import getpass
import sys
from pathlib import Path

# name: (key in cloud-keys.env, where to get one)
PROVIDERS = {
    "openrouter": ("OPENROUTER_API_KEY", "openrouter.ai -> Keys"),
    "nvidia": ("NVIDIA_API_KEY", "build.nvidia.com -> Get API Key"),
    "gemini": ("GEMINI_API_KEY", "aistudio.google.com -> Get API key"),
}


def save(path: Path, provider: str, key: str) -> None:
    name = PROVIDERS[provider][0]
    lines = path.read_text(encoding="utf-8-sig").splitlines() if path.exists() else []
    drop = (name + "=", "ULTRON_PROVIDER=")
    lines = [ln for ln in lines if not ln.strip().startswith(drop)]
    lines += [f"{name}={key}", f"ULTRON_PROVIDER={provider}"]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    from ultron.core.paths import get_config_dir

    names = list(PROVIDERS)
    for i, n in enumerate(names, 1):
        print(f"  {i}. {n:<11} (get a key at {PROVIDERS[n][1]})")
    pick = input("Which one? [1] ").strip() or "1"
    if not pick.isdigit() or not 1 <= int(pick) <= len(names):
        print("Not one of the numbers above.")
        return 1
    provider = names[int(pick) - 1]
    key = getpass.getpass("Paste the key (it stays hidden), then Enter: ").strip()
    if len(key) < 10 or any(c.isspace() for c in key):
        print("That doesn't look like a key. Nothing saved.")
        return 1
    path = get_config_dir() / "cloud-keys.env"
    save(path, provider, key)
    print(f"Saved to {path}. Quit Ultron from the tray and start it again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
