from dataclasses import dataclass, field
from pathlib import Path
import os

import yaml


ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    root: Path
    api_key: str | None = field(repr=False)
    model: str = "gemini-flash-latest"
    global_cap_usd: str = "5"
    case_cap_usd: str = "0.50"
    max_steps: int = 12
    max_output_tokens: int = 1536
    context_tokens: int = 12_000

    @classmethod
    def load(cls, root=ROOT):
        path = root / ".env"
        key = os.environ.get("GOOGLE_API_KEY")
        if not key and path.is_file():
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                name, separator, value = line.removeprefix("export ").partition("=")
                if separator and name.strip() == "GOOGLE_API_KEY":
                    key = value.split(" #", 1)[0].strip().strip("\x22\x27")
        model = os.environ.get("TRIAGE_GEMINI_MODEL", "").strip() or cls.model
        return cls(root, key, model=model)

    @property
    def runtime(self):
        return self.root / ".runtime"

    @property
    def db(self):
        return self.runtime / "triage.db"

    @property
    def pricing(self):
        return yaml.safe_load((self.root / "backend" / "pricing.yaml").read_text(encoding="utf-8"))
