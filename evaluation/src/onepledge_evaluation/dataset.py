"""A data set written by `onepledge-datagen`, read as hostile input (SPEC 5.3, SPEC_DECISIONS 74).

Only `manifest.json` (the timeline) and `reference.json` (banks, facilities, demo users) are read
here, and the tape files they name; the answer key is read by the scorecard alone. Each JSON file
goes through the bounded parser, every field is checked for its type, and a path taken from a file
must be relative, free of `..` and resolve inside the data directory without leaving it through a
link; otherwise the problem is one sentence naming the file.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from onepledge_evaluation.bounded_json import parse_bounded_json, require_object
from onepledge_evaluation.errors import DataSetError

MAX_FILE_BYTES = 5 * 1024 * 1024
MANIFEST = "manifest.json"
REFERENCE = "reference.json"
CHECKSUMS = "checksums.json"


def _text(document: dict[str, object], key: str, source: str) -> str:
    value = document.get(key)
    if not isinstance(value, str) or not value:
        raise DataSetError(f"{source} has no text value for {key}.")
    return value


def _optional_text(document: dict[str, object], key: str, source: str) -> str | None:
    value = document.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise DataSetError(f"{source} has a value of the wrong type for {key}.")
    return value


def _integer(document: dict[str, object], key: str, source: str) -> int:
    value = document.get(key)
    if not isinstance(value, int) or isinstance(value, bool):
        raise DataSetError(f"{source} has no whole number for {key}.")
    return value


def _objects(document: dict[str, object], key: str, source: str) -> list[dict[str, object]]:
    value = document.get(key)
    if not isinstance(value, list):
        raise DataSetError(f"{source} has no list for {key}.")
    return [require_object(item, f"{source} {key}") for item in value]


@dataclass(frozen=True)
class Step:
    """One tape submission of the timeline (SPEC 5.3)."""

    step_id: str
    scene: int | None
    bank_code: str
    facility_code: str
    kind: str
    as_of_date: str
    file: str
    uploader_role: str
    concurrent_group: str | None
    data_rows: int


@dataclass(frozen=True)
class DemoUser:
    """One of the nine demo users of reference.json (no password: that is DEMO_USER_PASSWORD)."""

    bank_code: str
    email: str
    display_name: str
    role: str


@dataclass(frozen=True)
class Manifest:
    """The timeline of a data set."""

    seed: int
    profile: str
    steps: tuple[Step, ...]

    def step(self, step_id: str) -> Step:
        """The step with this id; a DataSetError when the data set has none."""
        for step in self.steps:
            if step.step_id == step_id:
                return step
        raise DataSetError(f"{MANIFEST} has no step {step_id}.")

    def has_step(self, step_id: str) -> bool:
        """Whether the timeline has this step."""
        return any(step.step_id == step_id for step in self.steps)


@dataclass(frozen=True)
class Reference:
    """The banks, facility codes and demo users of a data set."""

    bank_names: dict[str, str]
    facility_banks: dict[str, str]
    demo_users: tuple[DemoUser, ...]

    def user(self, bank_code: str, role: str) -> DemoUser:
        """The demo user of this bank with this role."""
        for user in self.demo_users:
            if user.bank_code == bank_code and user.role == role:
                return user
        raise DataSetError(f"{REFERENCE} has no {role} demo user for {bank_code}.")


class DataSet:
    """One data directory and the files the harness may read from it."""

    def __init__(self, directory: Path) -> None:
        self.directory = directory

    def path(self, relative: str, source: str) -> Path:
        """`relative` inside the data directory, refused when it leaves it."""
        pure = PurePosixPath(relative)
        if pure.is_absolute() or ".." in pure.parts or not pure.parts:
            raise DataSetError(f"{source} names a path outside the directory.")
        root = self.directory.resolve()
        resolved = (root / Path(*pure.parts)).resolve()
        if root not in resolved.parents:
            raise DataSetError(f"{source} names a path outside the directory.")
        return resolved

    def read_bytes(self, relative: str, source: str) -> bytes:
        """The bytes of a regular file of the data set, at most 5 MiB."""
        path = self.path(relative, source)
        if not path.is_file():
            raise DataSetError(f"{relative} is missing from {self.directory}; run make data first.")
        if path.stat().st_size > MAX_FILE_BYTES:
            raise DataSetError(f"{relative} is larger than 5 MiB.")
        return path.read_bytes()

    def _document(self, name: str) -> dict[str, object]:
        return require_object(parse_bounded_json(self.read_bytes(name, name), name), name)

    def require_complete(self) -> None:
        """A DataSetError unless the directory holds a generated data set."""
        if not self.directory.is_dir():
            raise DataSetError(f"There is no data set at {self.directory}; run make data first.")
        for name in (MANIFEST, REFERENCE, CHECKSUMS):
            self.read_bytes(name, name)

    def manifest(self) -> Manifest:
        """The timeline, every step checked and every tape path confined to the directory."""
        document = self._document(MANIFEST)
        steps = []
        for index, item in enumerate(_objects(document, "steps", MANIFEST), start=1):
            source = f"{MANIFEST} step {index}"
            scene = item.get("scene")
            if scene is not None and (not isinstance(scene, int) or isinstance(scene, bool)):
                raise DataSetError(f"{source} has a value of the wrong type for scene.")
            step = Step(
                _text(item, "step_id", source),
                scene,
                _text(item, "bank_code", source),
                _text(item, "facility_code", source),
                _text(item, "kind", source),
                _text(item, "as_of_date", source),
                _text(item, "file", source),
                _text(item, "uploader_role", source),
                _optional_text(item, "concurrent_group", source),
                _integer(item, "data_rows", source),
            )
            self.path(step.file, MANIFEST)
            steps.append(step)
        return Manifest(
            _integer(document, "seed", MANIFEST), _text(document, "profile", MANIFEST), tuple(steps)
        )

    def reference(self) -> Reference:
        """Banks, facilities and demo users."""
        document = self._document(REFERENCE)
        banks = {
            _text(b, "bank_code", REFERENCE): _text(b, "bank_name", REFERENCE)
            for b in _objects(document, "banks", REFERENCE)
        }
        facilities = {
            _text(f, "facility_code", REFERENCE): _text(f, "bank_code", REFERENCE)
            for f in _objects(document, "facilities", REFERENCE)
        }
        users = tuple(
            DemoUser(
                _text(u, "bank_code", REFERENCE),
                _text(u, "email", REFERENCE),
                _text(u, "display_name", REFERENCE),
                _text(u, "role", REFERENCE),
            )
            for u in _objects(document, "demo_users", REFERENCE)
        )
        return Reference(banks, facilities, users)
