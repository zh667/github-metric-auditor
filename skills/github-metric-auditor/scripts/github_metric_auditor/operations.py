from __future__ import annotations

from pathlib import Path
from typing import Any

from .utils import read_json, sha256_file


def verify_manifest(path: Path) -> dict[str, Any]:
    manifest_path = path / "manifest.json" if path.is_dir() else path
    if not manifest_path.is_file():
        raise ValueError(f"Manifest does not exist: {manifest_path}")
    manifest_path = manifest_path.resolve()
    manifest = read_json(manifest_path)
    files = manifest.get("files")
    if not isinstance(files, dict) or not files:
        raise ValueError("Manifest has no files to verify")

    checks = []
    for name in sorted(files):
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError(f"Manifest contains an unsafe file path: {name}")
        expected = files[name].get("sha256") if isinstance(files[name], dict) else None
        artifact = (manifest_path.parent / relative).resolve()
        try:
            artifact.relative_to(manifest_path.parent)
        except ValueError as error:
            raise ValueError(f"Manifest file escapes its artifact directory: {name}") from error
        actual = sha256_file(artifact) if artifact.is_file() else None
        checks.append(
            {
                "file": name,
                "exists": artifact.is_file(),
                "expected_sha256": expected,
                "actual_sha256": actual,
                "valid": bool(expected) and actual == expected,
            }
        )
    return {
        "manifest": str(manifest_path),
        "valid": all(item["valid"] for item in checks),
        "verified_files": len(checks),
        "checks": checks,
    }
