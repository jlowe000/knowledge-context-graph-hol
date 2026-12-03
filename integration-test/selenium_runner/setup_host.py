"""Host-only private setup output publication; never mounted in the container."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import stat
import tempfile
import uuid

from contracts import SafeError, parse_json, require, validate_config
from setup_journal import (MAX_SETUP_BYTES, new_capture, pack_hash, setup_input,
                           titles, validate_capture)


def linked_path(path):
    if path.is_symlink():
        return True
    junction = getattr(path, "is_junction", None)
    if junction is not None and junction():
        return True
    if os.name == "nt":
        # Python 3.10/3.11 have no Path.is_junction. Windows lstat exposes
        # reparse attributes since 3.5; reject all such redirections consistently.
        try:
            attributes = path.lstat().st_file_attributes
        except FileNotFoundError:
            return False  # The fresh leaf need not exist; parent is checked below.
        except (OSError, AttributeError):
            raise SafeError("SETUP_OUTPUT_LINK") from None
        return bool(attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT)
    return False


def safe_path(path, repo):
    require(path is not None, "FIXTURES_OUTPUT_REQUIRED")
    path = Path(path).absolute()
    for item in (path, *path.parents):
        require(not linked_path(item), "SETUP_OUTPUT_LINK")
    resolved = path.resolve()
    require(not resolved.is_relative_to(repo.resolve()) and
            not resolved.is_relative_to((repo.parent / "knowledge-context-graph-hol-release").resolve()), "OUTPUT_INSIDE_CHECKOUT")
    require(resolved.parent.is_dir(), "SETUP_OUTPUT_PARENT_REQUIRED")
    return resolved


def publish_new(path, value):
    """Same-directory atomic hard-link publication; never fall back to replace."""
    payload = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    require(len(payload) <= MAX_SETUP_BYTES, "SETUP_CAPTURE_INVALID")
    temporary = None
    try:
        fd, name = tempfile.mkstemp(prefix=".kce-setup-", dir=path.parent)
        temporary = Path(name)
        with os.fdopen(fd, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
        return hashlib.sha256(payload).hexdigest()
    except FileExistsError:
        raise SafeError("SETUP_OUTPUT_EXISTS") from None
    except OSError:
        raise SafeError("SETUP_OUTPUT_WRITE_FAILED") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class SetupOutput:
    def __init__(self, destination, target_path, receipt_path, repo):
        self.repo = repo
        self.path = safe_path(destination, repo)
        self.sidecar = safe_path(Path(str(self.path) + ".setup.json"), repo)
        self.result = safe_path(Path(str(self.path) + ".capture.json"), repo)
        self.receipt = safe_path(receipt_path, repo) if receipt_path is not None else None
        paths = [self.path, self.sidecar, self.result]
        if self.receipt is not None:
            paths.append(self.receipt)
        require(len(set(paths)) == len(paths) and all(p != target_path.resolve() for p in paths), "OUTPUT_OVERWRITES_CONFIG")
        require(all(not p.exists() for p in paths), "SETUP_OUTPUT_EXISTS")
        self.parents = {p.parent: (p.parent.stat().st_dev, p.parent.stat().st_ino) for p in paths}
        # Probe same-filesystem hard links before any external operation. Own names only.
        with tempfile.TemporaryDirectory(prefix=".kce-setup-probe-", dir=self.path.parent) as temporary:
            first, second = Path(temporary) / "first", Path(temporary) / "second"
            first.write_bytes(b"probe")
            try:
                os.link(first, second)
            except OSError:
                raise SafeError("SETUP_OUTPUT_WRITE_FAILED") from None
        self.run_token = uuid.uuid4().hex
        self.published = False

    def publish(self, path, value):
        # Recheck before every publication. This detects replaced directories and
        # links between stages; it is not a simultaneous hostile-race guarantee.
        try:
            require(safe_path(path, self.repo) == path, "SETUP_OUTPUT_PARENT_CHANGED")
            parent = path.parent.stat()
            require((parent.st_dev, parent.st_ino) == self.parents[path.parent], "SETUP_OUTPUT_PARENT_CHANGED")
        except OSError:
            raise SafeError("SETUP_OUTPUT_PARENT_CHANGED") from None
        return publish_new(path, value)

    def reserve(self):
        # Immutable initial sidecar survives host/container death. A distinct final
        # capture sidecar is appended; no user/previous-run artifact is replaced.
        self.publish(self.sidecar, {"run_token": self.run_token, "pack_sha256": pack_hash(),
                                  "state": "unknown", "planned_titles": titles(self.run_token)})

    def consume(self, raw, returncode, target, parse_receipt):
        data = parse_json(raw.encode("utf-8"), "CONFIG", MAX_SETUP_BYTES)
        require(isinstance(data, dict) and set(data) == {"receipt", "capture", "fixtures"}, "SETUP_CAPTURE_INVALID")
        receipt = parse_receipt(json.dumps(data["receipt"]), "setup-journal", returncode)
        successful = returncode == 0
        capture = validate_capture(data["capture"], self.run_token, complete=successful)
        require(successful or capture["state"] != "complete", "SETUP_CAPTURE_INVALID")
        fixture = data["fixtures"]
        if successful:
            validate_config({"target": target, "fixtures": fixture})
            planned = titles(self.run_token)
            for role, item in fixture.items():
                key = {"populated": "service", "empty": "service", "other_owned": "options", "foreign": "foreign"}[role]
                require(item["context_title"] == planned[key] and item["conversation_id"] == capture["conversations"][role], "SETUP_CAPTURE_INVALID")
                answers = [op["ids"][-1] for op in capture["operations"] if op["role"] == role and op["action"] == "ask"]
                if answers:
                    require(item["answer_id"] == answers[-1], "SETUP_CAPTURE_INVALID")
            require(fixture["populated"]["turn_count"] == 22 and fixture["populated"]["note_count"] == 21, "SETUP_CAPTURE_INVALID")
        else:
            require(fixture is None, "SETUP_CAPTURE_INVALID")
        # Save validated recovery evidence first, even if final manifest publication fails.
        self.publish(self.result, {"capture": capture, "fixtures": fixture})
        digest = self.publish(self.path, fixture) if successful else None
        self.published = successful
        receipt["setup"] = {"run_token": self.run_token, "state": "captured" if successful else capture["state"]}
        if digest:
            receipt["setup"]["manifest_sha256"] = digest
        return receipt
