"""Build and validate a portable, hash-verified evidence bundle."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit


class PackageError(ValueError):
    """The evidence package is unsafe or incomplete."""


def _relative(value: str) -> str:
    if not isinstance(value, str) or not value or "\\" in value:
        raise PackageError("Artifact path must be a relative POSIX path.")
    path = PurePosixPath(value)
    if ':' in value or any(part in ("", ".", "..") for part in value.split('/')):
        raise PackageError("Artifact path traversal is not allowed.")
    return path.as_posix()


def _source_file(locator: str, base: Path) -> tuple[Path, str]:
    parsed = urlsplit(locator)
    if parsed.scheme == "file":
        if parsed.netloc not in ("", "localhost"):
            raise PackageError("Remote file artifact is not allowed.")
        raw = Path(unquote(parsed.path))
    elif not parsed.scheme:
        raw = Path(unquote(parsed.path))
        if not raw.is_absolute():
            raw = base / raw
    else:
        raise PackageError("Evidence locator is not a local saved response.")
    # Do not resolve before checking symlinks: resolve would hide every symlink component.
    candidate = raw if raw.is_absolute() else base / raw
    try:
        relative = candidate.absolute().relative_to(base)
    except ValueError as exc:
        raise PackageError("Evidence artifact must be inside base_dir.") from exc
    current = base
    for part in relative.parts:
        current = current / part
        if current.is_symlink():
            raise PackageError("Symbolic links are not allowed in source evidence.")
    path = current.resolve(strict=True)
    if base not in path.parents or not path.is_file():
        raise PackageError("Evidence artifact must be a regular file inside base_dir.")
    return path, parsed.fragment


def _check_raw_secrets(path: Path) -> None:
    from report_security import check_secrets
    import re

    body = path.read_bytes()
    if len(body) > 64 * 1024 * 1024:
        raise PackageError("Raw evidence exceeds the 64 MiB safety limit.")
    text = body.decode("utf-8", errors="replace")
    try:
        parsed = json.loads(text)
    except (json.JSONDecodeError, ValueError):
        parsed = None
    if (parsed is not None and check_secrets(parsed)) or check_secrets(text):
        raise PackageError("Raw evidence contains a secret-bearing field or URL.")
    patterns = (
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        r"(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}",
        r"(?i)\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password|mnemonic|seed_phrase)\b\s*[:=]\s*['\"]?[^\s,'\"]{6,}",
    )
    if any(re.search(pattern, text) for pattern in patterns):
        raise PackageError("Raw evidence contains credential-like text.")


def _digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_bundle(report: dict, output: Path, *, base_dir: Path | None = None) -> dict:
    """Write investigation.json, raw evidence, manifest.json, and standalone report.html.

    ``output`` is a new directory. Locators in the copied investigation use paths
    relative to that directory. The original report is not modified.
    """
    from copy import deepcopy
    from render_report import render

    output = Path(output)
    if output.exists():
        raise PackageError("Output directory must not already exist.")
    base = Path(base_dir or Path.cwd()).resolve()
    prepared = deepcopy(report)
    output.mkdir(parents=True)
    (output / "evidence" / "raw").mkdir(parents=True)
    entries = []
    try:
        for evidence in prepared.get("evidence", []):
            locator = evidence.get("locator", "")
            if urlsplit(str(locator)).scheme not in ("file", ""):
                continue
            source, fragment = _source_file(str(locator), base)
            if source.suffix.lower() in {'.html', '.htm', '.xhtml', '.svg', '.js', '.mjs', '.css'}:
                raise PackageError("Active content is not allowed as a raw evidence artifact.")
            _check_raw_secrets(source)
            expected = evidence.get("artifact_sha256")
            if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected) or _digest(source) != expected:
                raise PackageError("Evidence artifact SHA-256 mismatch.")
            name = expected + source.suffix.lower()
            rel = "evidence/raw/" + name
            destination = output / rel
            if not destination.exists():
                shutil.copyfile(source, destination)
            evidence["locator"] = rel + ("#" + fragment if fragment else "")
            entries.append({"path": rel, "sha256": expected, "bytes": source.stat().st_size})
        # Replace local source URLs and acquisition paths with portable bundle links.
        by_hash = {item["sha256"]: item["path"] for item in entries}
        for source in prepared.get("sources", []):
            url = str(source.get("url", ""))
            parsed_url = urlsplit(url)
            if parsed_url.scheme == "file" or (not parsed_url.scheme and (Path(url).is_absolute() or url.startswith("."))):
                source["url"] = by_hash.get(source.get("sha256"), "local-artifact")
            artifact = source.get("artifact")
            if isinstance(artifact, str) and artifact:
                source["artifact"] = by_hash.get(source.get("sha256"), "local-artifact")
        # Nested research packets can contain collector-local directory names.
        # They are not evidence locators and must not expose machine paths.
        def portable_metadata(value):
            if isinstance(value, dict):
                for key, child in value.items():
                    if key == 'artifact' and isinstance(child, str) and Path(child).is_absolute():
                        value[key] = 'research-packet-not-included'
                    else:
                        portable_metadata(child)
            elif isinstance(value, list):
                for child in value:
                    portable_metadata(child)
        portable_metadata(prepared)
        # Validate every portable relative link before writing or rendering.
        for item in entries:
            validate_artifact(output, item["path"], item["sha256"])
        investigation_path = output / "investigation.json"
        investigation_path.write_text(json.dumps(prepared, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        manifest = {"format": "crypto-aml-evidence-bundle-v1", "files": sorted({e["path"]: e for e in entries}.values(), key=lambda x: x["path"])}
        manifest_path = output / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        report_path = output / "report.html"
        report_path.write_text(render(prepared, _bundle_dir=output), encoding="utf-8")
        for path in (investigation_path, report_path):
            manifest["files"].append({"path": path.name, "sha256": _digest(path), "bytes": path.stat().st_size})
        manifest["files"].sort(key=lambda item: item["path"])
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return manifest
    except Exception:
        shutil.rmtree(output, ignore_errors=True)
        raise


def validate_artifact(root: Path, relative_path: str, expected_sha256: str) -> Path:
    """Validate a bundle artifact path and its content hash. Reject links and traversal."""
    rel = _relative(relative_path)
    root = Path(root).resolve(strict=True)
    target = root.joinpath(*PurePosixPath(rel).parts)
    current = root
    for part in PurePosixPath(rel).parts:
        current = current / part
        if current.is_symlink():
            raise PackageError("Symbolic links are not allowed in evidence packages.")
    target = target.resolve(strict=True)
    if root not in target.parents or not target.is_file():
        raise PackageError("Evidence file is missing or outside the package.")
    if rel.startswith("evidence/raw/") and target.suffix.lower() in {'.html', '.htm', '.xhtml', '.svg', '.js', '.mjs', '.css'}:
        raise PackageError("Active content is not allowed as a raw evidence artifact.")
    if not re.fullmatch(r"[0-9a-f]{64}", str(expected_sha256)) or _digest(target) != expected_sha256:
        raise PackageError("Evidence artifact SHA-256 mismatch.")
    return target


def validate_package(root: Path) -> dict:
    """Validate all manifest entries and report evidence references."""
    root = Path(root).resolve(strict=True)
    manifest_path = root / 'manifest.json'
    if manifest_path.is_symlink() or not manifest_path.is_file():
        raise PackageError('The bundle must contain a regular manifest file.')
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format") != "crypto-aml-evidence-bundle-v1" or not isinstance(manifest.get("files"), list):
        raise PackageError("Unsupported evidence bundle manifest.")
    known = set()
    for entry in manifest["files"]:
        rel = _relative(entry.get("path"))
        if rel in known:
            raise PackageError("Duplicate evidence package path.")
        known.add(rel)
        path = validate_artifact(root, rel, entry.get("sha256", ""))
        if entry.get("bytes") != path.stat().st_size:
            raise PackageError("Evidence artifact size mismatch.")
    required_documents = {"investigation.json", "report.html"}
    if not required_documents.issubset(known):
        raise PackageError("Manifest must hash investigation.json and report.html.")
    report = json.loads((root / "investigation.json").read_text(encoding="utf-8"))
    for evidence in report.get("evidence", []):
        locator = evidence.get("locator", "")
        if locator.startswith("evidence/"):
            rel = _relative(urlsplit(locator).path)
            if rel not in known:
                raise PackageError("Investigation references an unlisted evidence artifact.")
            validate_artifact(root, rel, evidence.get("artifact_sha256", ""))
        elif urlsplit(str(locator)).scheme in ('file', ''):
            raise PackageError('Local evidence must reference a listed artifact in the evidence directory.')
    from review import validate
    errors = validate(report)
    if errors:
        raise PackageError('Invalid packaged investigation: ' + '\n'.join(errors))
    return manifest


def unpack_zip(archive, output):
    """Extract regular files to a new directory. Reject unsafe archive paths."""
    from stat import S_IFDIR, S_IFMT, S_IFREG
    from zipfile import ZipFile

    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    try:
        with ZipFile(archive) as bundle:
            entries = bundle.infolist()
            if len(entries) > 100_000 or sum(entry.file_size for entry in entries) > 8 * 1024**3:
                raise PackageError('Archive exceeds the extraction budget.')
            paths = set()
            for entry in entries:
                rel = _relative(entry.filename.removesuffix('/'))
                kind = S_IFMT(entry.external_attr >> 16)
                if rel in paths or kind not in (0, S_IFDIR if entry.is_dir() else S_IFREG):
                    raise PackageError('Archive contains a duplicate path or a special file.')
                paths.add(rel)
                target = output / rel
                if entry.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with bundle.open(entry) as source, target.open('xb') as destination:
                        shutil.copyfileobj(source, destination)
    except Exception:
        shutil.rmtree(output)
        raise


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    args = parser.parse_args()
    validate_package(args.directory)
    print('Evidence package is valid.')
