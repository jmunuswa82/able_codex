"""Configuration, bounded workspace inventory and subprocess execution."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import tomllib
from dataclasses import asdict, dataclass
from pathlib import Path

EXCLUDED = {".git", ".able", ".venv", "venv", "node_modules", "__pycache__", "build", "dist", ".idea", ".pytest_cache"}
SECRET_NAMES = re.compile(r"(^\.env($|\.)|credential|secret|id_rsa|id_ed25519|\.(pem|key|p12|pfx)$)", re.I)
SECRET_PATTERNS = {
    "private-key": re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----"),
    "credential-assignment": re.compile(r'''(?i)\b(?:api[_-]?key|password|secret|access[_-]?token)\s*[:=]\s*["'][^"'\s]{12,}["']'''),
}
MAX_FILE = 128 * 1024
MAX_FILES = 10000

@dataclass(frozen=True)
class Check:
    name: str
    command: tuple[str, ...]
    timeout: int = 120
    required: bool = True

def load_checks(path: Path) -> list[Check]:
    if not path.is_file():
        raise ValueError(f"Configuration missing: {path}; run able init")
    if path.stat().st_size > MAX_FILE:
        raise ValueError("Configuration exceeds size limit")
    with path.open("rb") as stream:
        raw = tomllib.load(stream)
    rows = raw.get("checks", [])
    if not isinstance(rows, list) or not rows or len(rows) > 50:
        raise ValueError("Define 1-50 [[checks]]")
    checks, names = [], set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Each check must be a table")
        name, command = row.get("name"), row.get("command")
        timeout, required = row.get("timeout", 120), row.get("required", True)
        if not isinstance(name, str) or not name.strip() or len(name) > 100 or name in names:
            raise ValueError("Check names must be unique, nonempty and <=100 characters")
        if not isinstance(command, list) or not command or not all(isinstance(x, str) and x and "\x00" not in x for x in command):
            raise ValueError(f"{name}: command must be a nonempty argument array")
        if type(timeout) is not int or not 1 <= timeout <= 3600 or type(required) is not bool:
            raise ValueError(f"{name}: invalid timeout or required flag")
        names.add(name)
        checks.append(Check(name, tuple(sys.executable if x == "{python}" else x for x in command), timeout, required))
    if not any(check.required for check in checks):
        raise ValueError("At least one check must be required")
    return checks

def resolve_file(root: Path, relative: str) -> Path:
    candidate = root / relative
    try:
        local = candidate.relative_to(root)
    except ValueError as exc:
        raise ValueError("File must be inside workspace") from exc
    if Path(relative).is_absolute() or ".." in local.parts or not local.parts:
        raise ValueError("File must be workspace-relative without parent traversal")
    for i, part in enumerate(local.parts):
        if part in EXCLUDED or SECRET_NAMES.search(part) or (root.joinpath(*local.parts[:i+1])).is_symlink():
            raise ValueError(f"Excluded or sensitive path: {relative}")
    if not candidate.is_file() or candidate.stat().st_size > MAX_FILE:
        raise ValueError(f"File missing or exceeds {MAX_FILE} bytes: {relative}")
    return candidate

def inventory(root: Path, max_files: int = MAX_FILES) -> tuple[list[dict], bool]:
    rows = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        base = Path(directory)
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDED and not SECRET_NAMES.search(d) and not (base/d).is_symlink())
        for name in sorted(files):
            file = base / name
            if SECRET_NAMES.search(name) or file.is_symlink():
                continue
            try:
                size = file.stat().st_size
                if not file.is_file():
                    continue
            except OSError:
                continue
            if len(rows) >= max_files:
                return rows, True
            rows.append({"path": file.relative_to(root).as_posix(), "bytes": size})
    return rows, False

def read_text(path: Path) -> str:
    with path.open("rb") as stream:
        raw = stream.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE or b"\x00" in raw:
        raise ValueError("File is binary or too large")
    return raw.decode("utf-8")

def scan(root: Path) -> dict:
    files, truncated = inventory(root)
    findings = []
    inspected = skipped = 0
    for row in files:
        if row["bytes"] > MAX_FILE:
            skipped += 1
            continue
        try:
            source = read_text(resolve_file(root, row["path"]))
        except (OSError, ValueError, UnicodeError):
            skipped += 1
            continue
        inspected += 1
        for i, line in enumerate(source.splitlines(), 1):
            for rule, pattern in SECRET_PATTERNS.items():
                if pattern.search(line):
                    findings.append({"path": row["path"], "line": i, "rule": rule})
    return {"findings": findings, "inspected": inspected, "skipped": skipped, "inventory_truncated": truncated,
            "scope": "heuristic credential-pattern scan of bounded UTF-8 files; not a comprehensive security audit"}

def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()

def run_command(command: tuple[str, ...], root: Path, timeout: int, prompt: str | None = None,
                capture: bool = False, output_limit: int = 64 * 1024) -> dict:
    start = time.monotonic()
    result = {"status": "BLOCKED", "returncode": None}
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as err:
        try:
            proc = subprocess.run(command, cwd=root, input=prompt.encode("utf-8") if prompt is not None else None,
                                  stdin=subprocess.DEVNULL if prompt is None else None,
                                  stdout=output, stderr=err, timeout=timeout, shell=False, check=False)
            result.update(status="PASS" if proc.returncode == 0 else "FAIL", returncode=proc.returncode)
        except subprocess.TimeoutExpired:
            result.update(status="TIMEOUT")
        except OSError:
            result.update(status="BLOCKED")
        result["duration_ms"] = round((time.monotonic() - start) * 1000)
        result["stdout_bytes"] = output.tell()
        result["stderr_bytes"] = err.tell()
        if capture:
            output.seek(0)
            result["output"] = output.read(output_limit).decode("utf-8", "replace")
            result["output_truncated"] = result["stdout_bytes"] > output_limit
    return result

def verify(root: Path, checks: list[Check]) -> dict:
    results = []
    for check in checks:
        results.append({"name": check.name, "required": check.required, **run_command(check.command, root, check.timeout)})
    return {"status": "PASS" if all(r["status"] == "PASS" for r in results if r["required"]) else "FAIL",
            "checks": results, "scope": "Configured trusted local commands only; zero exit code is not a comprehensive quality guarantee"}

def write_report(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            json.dump(data, tmp, indent=2, ensure_ascii=True)
            tmp.write("\n")
        except BaseException:
            tmp.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
