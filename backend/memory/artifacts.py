from pathlib import Path
import tempfile
from uuid import UUID


def case_directory(root, case_id):
    if UUID(case_id).hex != case_id:
        raise ValueError("Malformed case ID.")
    base = root / "cases"
    directory = base / case_id
    if base.resolve() != base or directory.resolve() != directory:
        raise ValueError("Case directories must stay within the workspace.")
    return directory


def atomic_write(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent,
                                     delete=False) as handle:
        temporary = Path(handle.name)
        handle.write(content)
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)
