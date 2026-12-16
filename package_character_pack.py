#!/usr/bin/env python3
"""Offline merge and preflight for Jiahao schema-1 asset character packs."""

import argparse
from collections import Counter
from contextlib import nullcontext
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import unicodedata


MAX_DIRECTORY_BYTES = 1_073_741_824
MAX_MANIFEST_BYTES = 8_388_608
MAX_MANIFEST_FILES = 32_768
MAX_DIRECTORY_FILES = MAX_MANIFEST_FILES + 2
MAX_DEFINITION_BYTES = 2_097_152
MAX_FILE_BYTES = 8_388_608
MAX_PREVIEW_BYTES = 1_048_576
MAX_SEQUENCE_FRAMES = 48
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}
AUDIO_EXTENSIONS = {".mp3", ".ogg", ".wav"}
PREVIEW_EXTENSIONS = IMAGE_EXTENSIONS | {".gif"}
PAYLOAD_EXTENSIONS = IMAGE_EXTENSIONS | AUDIO_EXTENSIONS | {".json"}
MANIFEST = "manifest.json"
DEFINITION = "content/mod_pack.json"
PART_TYPES = {"character_pack", "action_pack", "dialogue_pack"}
ID_FIELDS = {"characters": "character_id", "actions": "action_id", "dialogues": "line_id"}
OFFICIAL_DLC_APP_IDS = {5251570, 5066260}
DLC_FIELDS = ("required_dlc_app_ids", "optional_dlc_app_ids")
MANIFEST_FIELDS = set("schema_version content_id content_type title description status preview "
                      "preview_size_bytes preview_sha256 files".split()) | set(DLC_FIELDS)
DEFINITION_FIELDS = {*ID_FIELDS, "schema_version", "pack_id", "title", "description", "items"}
RECORD_FIELDS = {
    "characters": set("character_id name price_dollars base idle_frames idle_duration_ms "
                      "idle_frame_durations_ms".split()),
    "actions": set("action_id character_id character_pack_id dialogue_id dialogue duration_ms "
                   "frame_rate frame_durations_ms frames trigger_stage".split()),
    "dialogues": set("line_id character_id character_pack_id action_id action_pack_id category text "
                     "translations trigger_stage voice_file voice_files".split()),
}
INVALID_CHARS = frozenset('<>:"\\|?*')
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])(?:\.|$)", re.I)
SDK_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}")
SHA256 = re.compile(r"[0-9a-fA-F]{64}")


class PackError(ValueError):
    pass


def require(condition, where, message):
    if not condition:
        raise PackError(f"{where}: {message}")


def plain_path(value):
    path = Path(value).expanduser()
    require(".." not in path.parts, path, "parent traversal is not allowed")
    path = path.absolute()
    for component in (*reversed(path.parents), path):
        try:
            info = component.lstat()
        except FileNotFoundError:
            continue
        require(not is_link(info), component, "links and reparse points are not allowed")
    return path.resolve(strict=False)


def is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def relative_path(value, where):
    require(isinstance(value, str) and bool(value), where, "expected a relative asset path")
    for part in value.split("/"):
        require(part and not part.endswith((".", " ")) and not DEVICE.match(part)
                and not any(c in INVALID_CHARS or unicodedata.category(c) in {"Cc", "Cs"} for c in part),
                where, f"unsafe or non-portable path {value!r}")
    return value


class PathIndex:
    """Detect collisions consistently, including on case-insensitive filesystems."""

    def __init__(self):
        self.nodes = {}

    def add(self, path, source):
        parts = path.split("/")
        for i in range(1, len(parts) + 1):
            prefix = "/".join(parts[:i])
            key = unicodedata.normalize("NFC", prefix.casefold())
            is_file = i == len(parts)
            if key in self.nodes:
                old_prefix, old_is_file, old_source = self.nodes[key]
                require(not (is_file or old_is_file or old_prefix != prefix), source,
                        f"path conflict at {prefix!r} with {old_prefix!r} from {old_source}")
            else:
                self.nodes[key] = prefix, is_file, source


def inventory(root):
    require(root.is_dir(), root, "expected a package directory")
    sizes = {}
    paths = PathIndex()

    def walk(directory):
        for path in sorted(directory.iterdir()):
            info = path.lstat()
            require(not is_link(info), path, "links and reparse points are not allowed")
            if stat.S_ISDIR(info.st_mode):
                walk(path)
            else:
                require(stat.S_ISREG(info.st_mode), path, "expected a regular file")
                relative = relative_path(path.relative_to(root).as_posix(), path)
                paths.add(relative, path)
                sizes[relative] = info.st_size

    walk(root)
    return sizes


def parse_json(data, where):
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, where, f"duplicate JSON key {key!r}")
            result[key] = value
        return result

    def invalid_constant(value):
        raise PackError(f"{where}: invalid JSON value {value!r}")

    try:
        obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique_pairs,
                         parse_constant=invalid_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise PackError(f"{where}: invalid UTF-8 JSON: {exc}") from exc
    require(isinstance(obj, dict), where, "expected a JSON object")
    return obj


def fields(obj, allowed, where):
    require(isinstance(obj, dict), where, "expected a JSON object")
    unknown = obj.keys() - allowed
    require(not unknown, where, f"unsupported fields: {', '.join(sorted(unknown))}")


def text(obj, key, where, required=False):
    value = obj.get(key, "")
    require(isinstance(value, str) and (not required or bool(value.strip())),
            f"{where}.{key}", "expected a nonempty string" if required else "expected a string")
    return value


def version_one(obj, where):
    version = obj.get("schema_version")
    require(type(version) is int and version == 1, where, f"unsupported schema_version {version!r}; expected 1")


def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode("utf-8")


@dataclass(frozen=True)
class FileRecord:
    source: Path
    size_bytes: int
    sha256: str

    def check(self, size, digest):
        require(size == self.size_bytes, self.source, f"size mismatch: declared {self.size_bytes}, actual {size}")
        require(digest == self.sha256, self.source, f"SHA-256 mismatch: declared {self.sha256}, actual {digest}")

    def read(self):
        data = self.source.read_bytes()
        self.check(len(data), hashlib.sha256(data).hexdigest())
        return data

    def verify_or_copy(self, destination=None):
        size = 0
        digest = hashlib.sha256()
        if destination is not None:
            destination.parent.mkdir(parents=True, exist_ok=True)
        with self.source.open("rb") as src, (destination.open("xb") if destination else nullcontext()) as dst:
            while chunk := src.read(1024 * 1024):
                size += len(chunk)
                digest.update(chunk)
                if dst is not None:
                    dst.write(chunk)
        actual_digest = digest.hexdigest()
        self.check(size, actual_digest)
        return FileRecord(destination or self.source, size, actual_digest)

    def manifest_entry(self, path):
        return {"path": path, "size_bytes": self.size_bytes, "sha256": self.sha256}


@dataclass
class Package:
    root: Path
    manifest: dict
    definition: dict
    files: dict
    preview: FileRecord
    sizes: dict

    @property
    def id(self):
        return self.manifest["content_id"]


def file_record(root, path, size, digest, sizes, where):
    require(path in sizes, where, f"missing file: {root / path}")
    require(type(size) is int and size >= 0, where, "size_bytes must be a nonnegative integer")
    require(size == sizes[path], root / path, f"size mismatch: declared {size}, actual {sizes[path]}")
    require(isinstance(digest, str) and SHA256.fullmatch(digest), where, "expected a 64-digit SHA-256")
    return FileRecord(root / path, size, digest.lower())


def require_extension(path, allowed, where):
    require(Path(path).suffix.lower() in allowed, where,
            f"unsupported extension for {path!r}; expected {', '.join(sorted(allowed))}")


def check_file_budget(record, maximum):
    require(record.size_bytes <= maximum, record.source,
            f"file bytes: {record.size_bytes} exceeds {maximum}")


def validate_dlc(manifest, where):
    seen = set()
    for key in DLC_FIELDS:
        ids = manifest.get(key, [])
        require(isinstance(ids, (list, tuple)), f"{where}.{key}", "expected a list of DLC App IDs")
        for app_id in ids:
            require(type(app_id) is int and app_id in OFFICIAL_DLC_APP_IDS,
                    f"{where}.{key}", "expected an official DLC App ID")
            require(app_id not in seen, f"{where}.{key}", f"duplicate DLC App ID {app_id}")
            seen.add(app_id)


def load_package(root, limits=None):
    sizes = inventory(root)
    mf = root / MANIFEST
    require(MANIFEST in sizes, mf, "missing manifest")
    if limits is not None:
        limits.check(root, sum(sizes.values()), sizes[MANIFEST], definition_bytes=sizes.get(DEFINITION),
                     directory_files=len(sizes))
    manifest = parse_json(mf.read_bytes(), mf)
    fields(manifest, MANIFEST_FIELDS, mf)
    validate_dlc(manifest, mf)
    version_one(manifest, mf)
    pack_id = text(manifest, "content_id", mf, True)
    pack_type = text(manifest, "content_type", mf, True)
    require(pack_type in PART_TYPES, mf, f"unsupported content_type {pack_type!r}")
    if limits is not None:
        require(pack_type == "character_pack", mf, "expected character_pack")
    require(manifest.get("status") == "active", mf, "expected status 'active'")
    text(manifest, "title", mf, True)
    text(manifest, "description", mf)
    preview_path = relative_path(manifest.get("preview"), f"{mf}.preview")
    require(preview_path not in {MANIFEST, DEFINITION}, mf, "preview path overlaps a package definition")
    require_extension(preview_path, PREVIEW_EXTENSIONS, f"{mf}.preview")
    preview = file_record(root, preview_path, manifest.get("preview_size_bytes"),
                          manifest.get("preview_sha256"), sizes, f"{mf}.preview")
    require(preview.size_bytes > 0, preview.source, "empty preview")
    if limits is not None:
        check_file_budget(preview, MAX_PREVIEW_BYTES)
    rows = manifest.get("files")
    require(isinstance(rows, list), mf, "files must be an array")
    if limits is not None:
        limits.check(root, sum(sizes.values()), sizes[MANIFEST], len(rows))
    files = {}
    for i, row in enumerate(rows):
        where = f"{mf}.files[{i}]"
        fields(row, {"path", "size_bytes", "sha256"}, where)
        path = relative_path(row.get("path"), where)
        require(path not in files and path not in {MANIFEST, preview_path}, where,
                f"duplicate or reserved file path {path!r}")
        require_extension(path, PAYLOAD_EXTENSIONS, where)
        record = file_record(root, path, row.get("size_bytes"), row.get("sha256"), sizes, where)
        if limits is not None and path != DEFINITION:
            check_file_budget(record, MAX_FILE_BYTES)
        files[path] = record
    require(DEFINITION in files, mf, f"missing manifest entry {DEFINITION!r}")
    extras = sizes.keys() - files.keys() - {MANIFEST, preview_path}
    require(not extras, mf, f"unlisted file(s): {', '.join(sorted(extras))}")
    doc = parse_json(files[DEFINITION].read(), files[DEFINITION].source)
    where = root / DEFINITION
    fields(doc, DEFINITION_FIELDS, where)
    version_one(doc, where)
    require(doc.get("pack_id") == pack_id, where, f"pack_id must match manifest content_id {pack_id!r}")
    text(doc, "title", where, True)
    text(doc, "description", where)
    require(doc.get("items", []) == [], where, "nonempty items are outside this character-pack format")
    for group in ID_FIELDS:
        require(isinstance(doc.get(group, []), list), f"{where}.{group}", "expected an array")
    return Package(root, manifest, doc, files, preview, sizes)


@dataclass(frozen=True)
class Limits:
    max_files: int | None = None
    max_manifest_bytes: int | None = None
    max_definition_bytes: int | None = None
    max_directory_files: int | None = None

    def __post_init__(self):
        # Optional authoring budgets can only tighten the host limits.
        for field, cap in (("max_files", MAX_MANIFEST_FILES), ("max_manifest_bytes", MAX_MANIFEST_BYTES),
                           ("max_definition_bytes", MAX_DEFINITION_BYTES), ("max_directory_files", MAX_DIRECTORY_FILES)):
            value = getattr(self, field)
            object.__setattr__(self, field, cap if value is None else min(value, cap))

    def check(self, where, directory_bytes, manifest_bytes, manifest_files=None, definition_bytes=None,
              directory_files=None):
        for value, maximum, label in (
            (directory_bytes, MAX_DIRECTORY_BYTES, "directory bytes (including manifest and preview)"),
            (directory_files, self.max_directory_files, "directory files (including manifest and preview)"),
            (manifest_bytes, self.max_manifest_bytes, "manifest bytes"),
            (definition_bytes, self.max_definition_bytes, "content/mod_pack.json bytes"),
            (manifest_files, self.max_files, "manifest file entries (excluding manifest and preview)"),
        ):
            if value is not None and maximum is not None:
                require(value <= maximum, where, f"{label}: {value} exceeds {maximum}")


def asset(package, value, where, extensions):
    path = relative_path(value, where)
    require_extension(path, extensions, where)
    require(path in package.files and path != DEFINITION, where,
            f"asset {path!r} is not listed in {package.root / MANIFEST}")
    require(package.files[path].size_bytes > 0, where, f"asset {path!r} is empty")


def frame_sequence(package, row, paths_key, times_key, duration_key, where):
    paths = row.get(paths_key, [])
    require(isinstance(paths, list) and (paths or paths_key != "frames"), f"{where}.{paths_key}",
            "expected a nonempty array" if paths_key == "frames" else "expected an array")
    require(len(paths) <= MAX_SEQUENCE_FRAMES, f"{where}.{paths_key}",
            f"too many frames: {len(paths)} exceeds {MAX_SEQUENCE_FRAMES}")
    for i, path in enumerate(paths):
        asset(package, path, f"{where}.{paths_key}[{i}]", {".png"})
    duration = row.get(duration_key)
    if duration_key in row:
        require(type(duration) is int and duration >= 0, f"{where}.{duration_key}",
                "expected a nonnegative integer")
    if times_key in row:
        times = row[times_key]
        require(isinstance(times, list) and len(times) == len(paths)
                and all(type(t) is int and t > 0 for t in times), f"{where}.{times_key}",
                f"expected one positive duration per {paths_key} entry")
        if duration is not None and times:
            require(sum(times) == duration, f"{where}.{times_key}", f"sum does not match {duration_key}")
    return len(paths)


def voices(package, row, single, multiple, where):
    paths = set()
    voice = text(row, single, where)
    if voice:
        asset(package, voice, f"{where}.{single}", AUDIO_EXTENSIONS)
        paths.add(voice)
    if multiple and multiple in row:
        variants = row[multiple]
        require(isinstance(variants, dict), f"{where}.{multiple}", "expected language-to-file mapping")
        for language, path in variants.items():
            asset(package, path, f"{where}.{multiple}[{language!r}]", AUDIO_EXTENSIONS)
            paths.add(path)
    return paths


def collect(packages, local_only=False):
    """Validate references against their original namespace before collapsing it."""
    entries = {}
    combined = {key: [] for key in ID_FIELDS}
    line_for_action = {}
    action_for_line = {}
    media = Counter(idle_frames=0, action_frames=0)
    voice_paths = set()
    for package in packages:
        for group, id_field in ID_FIELDS.items():
            for i, row in enumerate(package.definition.get(group, [])):
                where = f"{package.root / DEFINITION}:{group}[{i}]"
                fields(row, RECORD_FIELDS[group], where)
                row_id = text(row, id_field, where, True)
                where += f" ({row_id})"
                key = group, row_id
                if key in entries:
                    raise PackError(f"{where}: duplicate {id_field} {row_id!r}; first defined at {entries[key][2]}")
                entries[key] = package, row, where

    def bind(package, row, field, pack_field, group, where, required=False):
        target = text(row, field, where, required)
        qualifier = text(row, pack_field, where)
        if not target:
            require(not qualifier, f"{where}.{pack_field}", f"specified without {field}")
            return
        owner = qualifier or package.id
        require(not local_only or owner == package.id, f"{where}.{field}",
                f"external reference {owner}:{target} in complete pack")
        require(not (local_only and pack_field == "character_pack_id" and qualifier),
                f"{where}.{pack_field}", "local character reference must leave character_pack_id empty or omit it")
        entry = entries.get((group, target))
        require(entry is not None and entry[0].id == owner, f"{where}.{field}",
                f"cannot resolve {owner}:{target} in {group}")
        if qualifier and not local_only:
            row[pack_field] = ""

    def link_dialogue(action_id, dialogue_id, where):
        previous_line = line_for_action.get(action_id, dialogue_id)
        require(previous_line == dialogue_id, where,
                f"action {action_id!r} has conflicting dialogue_id values {previous_line!r} and {dialogue_id!r}")
        previous_action = action_for_line.get(dialogue_id, action_id)
        require(previous_action == action_id, where,
                f"dialogue {dialogue_id!r} cannot be used by both actions {previous_action!r} and {action_id!r}")
        line_for_action[action_id] = dialogue_id
        action_for_line[dialogue_id] = action_id

    def validate_action_dialogue(package, row, where):
        dialogue_id = text(row, "dialogue_id", where)
        if not dialogue_id:
            return
        where += ".dialogue_id"
        entry = entries.get(("dialogues", dialogue_id))
        require(entry is not None, where, f"cannot resolve dialogue {dialogue_id!r} in the supplied packs")
        dialogue_pack, dialogue, _ = entry
        require(dialogue_pack.id == package.id or package.manifest["content_type"] == "action_pack",
                where, f"dialogue {dialogue_id!r} must be in the same character pack")
        require(dialogue.get("character_id") == row["character_id"],
                where, f"dialogue {dialogue_id!r} belongs to a different character")
        require(dialogue.get("action_id", "") in ("", row["action_id"]),
                where, f"dialogue {dialogue_id!r} is linked to a different action")
        link_dialogue(row["action_id"], dialogue_id, where)

    for (group, row_id), (package, source, where) in entries.items():
        row = source.copy()
        if group == "characters":
            asset(package, row.get("base"), f"{where}.base", IMAGE_EXTENSIONS)
            media["idle_frames"] += frame_sequence(package, row, "idle_frames", "idle_frame_durations_ms",
                                                  "idle_duration_ms", where)
        else:
            bind(package, row, "character_id", "character_pack_id", "characters", where, required=True)
            if group == "actions":
                validate_action_dialogue(package, row, where)
                frame_rate = row.get("frame_rate")
                if frame_rate is not None:
                    require(type(frame_rate) in (int, float) and 1 <= frame_rate <= 120
                            and frame_rate == int(frame_rate), f"{where}.frame_rate", "expected an integer from 1 to 120")
                media["action_frames"] += frame_sequence(package, row, "frames", "frame_durations_ms",
                                                        "duration_ms", where)
                if "dialogue" in row:
                    fields(row["dialogue"], {"text", "voice"}, f"{where}.dialogue")
                    voice_paths.update(voices(package, row["dialogue"], "voice", None, f"{where}.dialogue"))
            else:
                bind(package, row, "action_id", "action_pack_id", "actions", where)
                if row.get("action_id"):
                    link_dialogue(row["action_id"], row_id, f"{where}.action_id")
                voice_paths.update(voices(package, row, "voice_file", "voice_files", where))
        combined[group].append(row)
    require(bool(combined["characters"]), packages[0].root, "complete pack has no characters")
    return combined, {**media, "voice_files": len(voice_paths), **{key: len(rows) for key, rows in combined.items()}}


def preflight(root, limits=Limits()):
    root = plain_path(root)
    package = load_package(root, limits)
    _, contents = collect([package], local_only=True)
    package.preview.verify_or_copy()
    for path, record in package.files.items():
        if path != DEFINITION:  # Already verified while reading JSON.
            record.verify_or_copy()
    return {"result": "sdk-preflight-passed", "path": str(root), "content_id": package.id,
            **{key: package.manifest[key] for key in DLC_FIELDS if package.manifest.get(key)},
            "directory_files": len(package.sizes), "directory_bytes": sum(package.sizes.values()),
            "manifest_files": len(package.files), "manifest_bytes": package.sizes[MANIFEST],
            "definition_bytes": package.sizes[DEFINITION],
            "limits": {"directory_bytes": MAX_DIRECTORY_BYTES, "directory_files": limits.max_directory_files,
                       "manifest_files": limits.max_files,
                       "manifest_bytes": limits.max_manifest_bytes, "definition_bytes": limits.max_definition_bytes,
                       "file_bytes": MAX_FILE_BYTES, "preview_bytes": MAX_PREVIEW_BYTES,
                       "sequence_frames": MAX_SEQUENCE_FRAMES},
            "contents": contents, "host_verified": False}


def discover(source_root, series_title):
    """Select one complete numbered series by its manifest titles, not folder names."""
    source_root = plain_path(source_root)
    require(source_root.is_dir(), source_root, "expected a parent directory of installed packages")
    prefix = series_title.strip() + " "
    pattern = re.compile(re.escape(prefix) + r"([0-9]+)/([0-9]+) · .+")
    matches = {}
    declared_total = None
    for child in sorted(source_root.iterdir()):
        info = child.lstat()
        if is_link(info) or not stat.S_ISDIR(info.st_mode):
            continue
        mf = child / MANIFEST
        if not mf.exists():
            continue
        mf = plain_path(mf)
        require(mf.is_file(), mf, "expected a regular manifest file")
        manifest = parse_json(mf.read_bytes(), mf)
        title = manifest.get("title")
        if not isinstance(title, str) or not title.startswith(prefix):
            continue
        match = pattern.fullmatch(title)
        require(match is not None, mf, f"invalid numbered series title {title!r}")
        index, total = map(int, match.groups())
        require(1 <= index <= total, mf, f"invalid part number {index}/{total}")
        require(declared_total is None or total == declared_total, mf, f"inconsistent series total {total}")
        declared_total = total
        require(index not in matches, mf, f"repeat part number {index}; first found at {matches.get(index)}")
        matches[index] = child
    require(declared_total is not None, source_root, f"no manifest title matches {series_title!r}")
    present = sorted(matches)
    require(len(present) == declared_total, source_root,
            f"series {series_title!r} incomplete: expected parts 1–{declared_total}; found {present}")
    return [matches[index] for index in present]


def merge(sources, output, content_id, title, description=None, limits=Limits(), source_root=None,
          *, required_dlc_app_ids=(), optional_dlc_app_ids=()):
    extra_dlc = {"required_dlc_app_ids": required_dlc_app_ids, "optional_dlc_app_ids": optional_dlc_app_ids}
    validate_dlc(extra_dlc, "merge")
    roots = [plain_path(path) for path in sources]
    require(bool(roots), "sources", "at least one character_pack is required")
    destination = plain_path(output)
    require(not destination.exists(), destination, "output must be a new directory")
    require(destination.parent.is_dir(), destination, "output parent must already exist")
    parts = [part.casefold() for part in destination.parts]
    require(not any(parts[i:i+3] == ["steamapps", "workshop", "content"] for i in range(len(parts))),
            destination, "Steam Workshop content is read-only input")
    forbidden = roots + ([plain_path(source_root)] if source_root is not None else [])
    for root in forbidden:
        require(not destination.is_relative_to(root), destination, f"output is inside read-only input {root}")
    require(SDK_ID.fullmatch(content_id), "--id", "expected a lowercase SDK identifier (1–64 characters)")
    require(title.strip(), "--title", "expected a nonempty title")
    packages = [load_package(root) for root in roots]
    base = packages[0]
    require(base.manifest["content_type"] == "character_pack", base.root / MANIFEST,
            "first input must be the character_pack")
    seen_ids = {}
    paths = PathIndex()
    preview_path = base.manifest["preview"]
    check_file_budget(base.preview, MAX_PREVIEW_BYTES)
    paths.add(MANIFEST, "generated manifest")
    paths.add(DEFINITION, "generated definition")
    paths.add(preview_path, base.preview.source)
    assets = {}
    for i, package in enumerate(packages):
        where = package.root / MANIFEST
        require(i == 0 or package.manifest["content_type"] != "character_pack", where,
                "only one character_pack is supported; remaining inputs must be action_pack or dialogue_pack")
        require(package.id not in seen_ids, where,
                f"duplicate content_id {package.id!r}; first defined at {seen_ids.get(package.id)}")
        seen_ids[package.id] = where
        for path, record in package.files.items():
            if path != DEFINITION:
                paths.add(path, record.source)
                check_file_budget(record, MAX_FILE_BYTES)
                assets[path] = record
    contents, _ = collect(packages)
    merged = {**base.definition, **contents, "pack_id": content_id, "title": title, "items": []}
    manifest = {**base.manifest, "content_id": content_id, "title": title}
    # Merge all required IDs first so an optional declaration never weakens a part's requirement.
    declarations = [package.manifest for package in packages] + [extra_dlc]
    seen_dlc = set()
    for key in DLC_FIELDS:
        ids = {app_id for source in declarations for app_id in source.get(key, [])} - seen_dlc
        if ids:
            manifest[key] = sorted(ids)
            seen_dlc.update(ids)
        else:
            manifest.pop(key, None)
    if description is not None:
        merged["description"] = manifest["description"] = description
    definition_bytes = json_bytes(merged)
    assets[DEFINITION] = FileRecord(destination / DEFINITION, len(definition_bytes),
                                   hashlib.sha256(definition_bytes).hexdigest())
    def render_manifest(records, preview):
        return json_bytes({**manifest, "preview_size_bytes": preview.size_bytes, "preview_sha256": preview.sha256,
                           "files": [record.manifest_entry(path) for path, record in sorted(records.items())]})

    manifest_bytes = render_manifest(assets, base.preview)
    limits.check(destination, len(manifest_bytes) + base.preview.size_bytes
                 + sum(record.size_bytes for record in assets.values()), len(manifest_bytes), len(assets),
                 len(definition_bytes), len(assets) + 2)
    for package in packages[1:]:
        package.preview.verify_or_copy()
    with tempfile.TemporaryDirectory(prefix=".character-pack-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "package"
        (stage / DEFINITION).parent.mkdir(parents=True)
        (stage / DEFINITION).write_bytes(definition_bytes)
        preview = base.preview.verify_or_copy(stage / preview_path)
        copied = {path: record.verify_or_copy(stage / path) for path, record in assets.items() if path != DEFINITION}
        copied[DEFINITION] = assets[DEFINITION]
        (stage / MANIFEST).write_bytes(render_manifest(copied, preview))
        result = preflight(stage, limits)
        if os.name == "nt":  # Windows rename never replaces an existing target.
            stage.rename(destination)
        else:
            destination.mkdir()  # Claim the new directory without overwriting anything.
            try:
                stage.replace(destination)
            except OSError:
                destination.rmdir()
                raise
    return {**result, "path": str(destination), "sources": [
        {"content_id": package.id, "path": str(package.root)} for package in packages
    ]}


def positive_int(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("expected a positive integer")
    return number


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    combine = sub.add_parser("merge", help="assemble a new complete character pack")
    checks = sub.add_parser("preflight", help="verify an existing complete character pack without writing")
    combine.add_argument("--base", help="directory of the primary character_pack")
    combine.add_argument("--part", action="append", default=[], help="additional package directory (repeatable)")
    combine.add_argument("--source-root", help="parent directory to search for manifests")
    combine.add_argument("--series-title", help="title prefix before the numbered part, with --source-root")
    combine.add_argument("--output", required=True, help="new output directory, outside input directories")
    combine.add_argument("--id", required=True, help="content_id for the new pack; choose an unused ID for testing")
    combine.add_argument("--title", required=True, help="title for the complete pack")
    combine.add_argument("--description", help="optional replacement description for the complete pack")
    combine.add_argument("--required-dlc", type=int, action="append", default=[], choices=sorted(OFFICIAL_DLC_APP_IDS),
                         help="additional DLC required for the whole pack (repeatable)")
    combine.add_argument("--optional-dlc", type=int, action="append", default=[], choices=sorted(OFFICIAL_DLC_APP_IDS),
                         help="additional DLC for optional content (repeatable)")
    checks.add_argument("directory", help="directory containing manifest.json")
    for command in (combine, checks):
        command.add_argument("--max-files", type=positive_int, help="optional stricter limit on manifest files[] entries")
        command.add_argument("--max-directory-files", type=positive_int,
                             help="optional stricter limit on total files, including the manifest and preview")
        command.add_argument("--max-manifest-bytes", type=positive_int, help="optional stricter limit on manifest.json bytes")
        command.add_argument("--max-definition-bytes", type=positive_int, help="optional stricter limit on content/mod_pack.json bytes")
    args = parser.parse_args(argv)
    limits = Limits(args.max_files, args.max_manifest_bytes, args.max_definition_bytes, args.max_directory_files)
    try:
        if args.command == "merge":
            if args.base and not (args.source_root or args.series_title):
                sources = [args.base, *args.part]
            elif args.source_root and args.series_title and not (args.base or args.part):
                sources = discover(args.source_root, args.series_title)
            else:
                combine.error("specify --base [--part ...] or --source-root with --series-title")
            result = merge(sources, args.output, args.id, args.title, args.description, limits, args.source_root,
                           required_dlc_app_ids=args.required_dlc, optional_dlc_app_ids=args.optional_dlc)
        else:
            result = preflight(args.directory, limits)
    except (ValueError, OSError) as exc:
        print(f"Character pack error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=True, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
