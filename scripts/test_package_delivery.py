from pathlib import Path
from zipfile import ZipFile

import pytest

from scripts.package_delivery import (
    MANIFEST,
    PREFIX,
    REQUIRED,
    build_archive,
    included,
    verify_archive,
)


def recreate_source(root: Path) -> None:
    for name in REQUIRED:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture\n", encoding="utf-8")
    (root / ".env.example").write_text("POSTGRES_OWNER_PASSWORD=\nPOSTGRES_API_PASSWORD=\n", encoding="utf-8")


def test_archive_is_reproducible_and_excludes_local_state(tmp_path: Path) -> None:
    recreate_source(tmp_path)
    (tmp_path / ".env").write_text("local placeholder\n", encoding="utf-8")
    local = tmp_path / "ml" / "datasets" / "local"
    local.mkdir()
    (local / "url.csv").write_text("local placeholder\n", encoding="utf-8")
    output = tmp_path / "first.zip"
    second = tmp_path / "second.zip"
    assert build_archive(tmp_path, output) == len(REQUIRED)
    assert build_archive(tmp_path, second) == len(REQUIRED)
    assert output.read_bytes() == second.read_bytes()
    assert verify_archive(output) == len(REQUIRED)
    with ZipFile(output) as entries:
        assert set(entries.namelist()) == {PREFIX + name for name in (*REQUIRED, MANIFEST)}
    assert not included("docs/evidence/local/report.json")
    assert not included("docs/NUL.md")


def test_generated_archive_rejects_modified_content(tmp_path: Path) -> None:
    recreate_source(tmp_path)
    output = tmp_path / "source.zip"
    changed = tmp_path / "changed.zip"
    build_archive(tmp_path, output)
    with ZipFile(output) as source, ZipFile(changed, "x") as target:
        for name in source.namelist():
            target.writestr(name, b"changed" if name == PREFIX + "README.md" else source.read(name))
    with pytest.raises(ValueError, match="contenido"):
        verify_archive(changed)


def test_sensitive_marker_is_detected_before_publication(tmp_path: Path) -> None:
    recreate_source(tmp_path)
    marker = b"-----BEGIN " + b"PRIVATE KEY-----"
    (tmp_path / "README.md").write_bytes(marker)
    output = tmp_path / "rejected.zip"
    with pytest.raises(ValueError, match="Material sensible"):
        build_archive(tmp_path, output)
    assert not output.exists()


def test_environment_template_must_have_empty_credentials(tmp_path: Path) -> None:
    recreate_source(tmp_path)
    (tmp_path / ".env.example").write_text("POSTGRES_OWNER_PASSWORD=fixture\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Material sensible"):
        build_archive(tmp_path, tmp_path / "rejected.zip")
