#!/usr/bin/env python3
"""将独立 C# Mod DLL 打包，供上传至创意工坊。"""

import argparse
from contextlib import suppress
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import unicodedata


MAX_DLL_BYTES = 8 * 1024 * 1024
MAX_PREVIEW_BYTES = 1024 * 1024
PREVIEW_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
OFFICIAL_DLC_APP_IDS = {5251570, 5066260}
SDK_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z", re.ASCII)


class PackageError(ValueError):
    """输入无法组成有效的托管 Mod 包。"""


def _plain_path(value, label):
    path = Path(value).expanduser()
    if ".." in path.parts:
        raise PackageError(f"{label} cannot contain parent-directory traversal")
    absolute = Path(os.path.abspath(path))
    for part in (absolute, *absolute.parents):
        if part.is_symlink():
            raise PackageError(f"{label} cannot use symbolic links")
    return absolute


def _read_file(path, maximum, label):
    try:
        if not stat.S_ISREG(path.lstat().st_mode):
            raise PackageError(f"{label} must be a regular file")
        descriptor = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
        with os.fdopen(descriptor, "rb") as source:
            if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
                raise PackageError(f"{label} must be a regular file")
            data = source.read(maximum + 1)
    except OSError as error:
        raise PackageError(f"{label} cannot be read") from error
    if not data or len(data) > maximum:
        raise PackageError(f"{label} must contain 1 through {maximum} bytes")
    return data


def _valid_preview(extension, data):
    if extension == "png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if extension in {"jpg", "jpeg"}:
        return data.startswith(b"\xff\xd8\xff")
    if extension == "webp":
        return data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    return data[:6] in {b"GIF87a", b"GIF89a"}


def _display_text(value, maximum, label, required, multiline=False):
    if not isinstance(value, str) or len(value) > maximum or (required and not value.strip()):
        raise PackageError(f"{label} must contain {'1' if required else '0'} through {maximum} characters")
    if any(unicodedata.category(character) in {"Cc", "Cs"}
           and not (multiline and character in "\n\t") for character in value):
        raise PackageError(f"{label} cannot contain control characters")
    return value


def package_workshop(dll, preview, mod_id, title, output, description="", *,
                     required_dlc_app_ids=(), optional_dlc_app_ids=()):
    """创建新包，并保留已校验的 DLL 和预览图原始字节。"""
    if not isinstance(mod_id, str) or SDK_ID.fullmatch(mod_id) is None:
        raise PackageError("id must match a lowercase SDK identifier")
    title = _display_text(title, 80, "title", True)
    description = _display_text(description, 500, "description", False, multiline=True)
    dll_path = _plain_path(dll, "DLL")
    preview_path = _plain_path(preview, "preview")
    destination = _plain_path(output, "output")
    if destination.exists():
        raise PackageError("output must be a new directory")
    if not destination.parent.is_dir():
        raise PackageError("output parent directory must exist")
    if dll_path.suffix.lower() != ".dll":
        raise PackageError("DLL filename must end in .dll")
    extension = preview_path.suffix.lower().lstrip(".")
    if extension not in PREVIEW_EXTENSIONS:
        raise PackageError("preview format must be PNG, JPEG, WebP or GIF")
    dll_bytes = _read_file(dll_path, MAX_DLL_BYTES, "DLL")
    preview_bytes = _read_file(preview_path, MAX_PREVIEW_BYTES, "preview")
    if not _valid_preview(extension, preview_bytes):
        raise PackageError("preview bytes do not match the image extension")
    preview_name = f"preview.{extension}"
    manifest = {
        "schema_version": 1,
        "content_id": mod_id,
        "content_type": "managed_mod",
        "title": title,
        "status": "active",
        "preview": preview_name,
        "preview_size_bytes": len(preview_bytes),
        "preview_sha256": hashlib.sha256(preview_bytes).hexdigest(),
        "files": [{
            "path": "content/plugin.dll",
            "size_bytes": len(dll_bytes),
            "sha256": hashlib.sha256(dll_bytes).hexdigest(),
        }],
    }
    if description:
        manifest["description"] = description
    seen = set()
    for key, ids in (("required_dlc_app_ids", required_dlc_app_ids),
                     ("optional_dlc_app_ids", optional_dlc_app_ids)):
        if not isinstance(ids, (list, tuple)):
            raise PackageError(f"{key} must be a list of official DLC App IDs")
        for app_id in ids:
            if type(app_id) is not int or app_id not in OFFICIAL_DLC_APP_IDS:
                raise PackageError(f"{key} must contain only official DLC App IDs")
            if app_id in seen:
                raise PackageError("a DLC App ID may be declared only once across both lists")
            seen.add(app_id)
        if ids:
            manifest[key] = list(ids)
    manifest_bytes = (json.dumps(manifest, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    created = []
    directories = []
    try:
        destination.mkdir()
        directories.append(destination)
        content = destination / "content"
        content.mkdir()
        directories.append(content)
        for relative, data in (
            ("content/plugin.dll", dll_bytes),
            (preview_name, preview_bytes),
            ("manifest.json", manifest_bytes),
        ):
            target = destination / relative
            with target.open("xb") as file:
                created.append(target)
                file.write(data)
    except OSError as error:
        for target in reversed(created):
            with suppress(OSError):
                target.unlink(missing_ok=True)
        for directory in reversed(directories):
            with suppress(OSError):
                directory.rmdir()
        raise PackageError("package could not be written to a new output directory") from error
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dll", required=True, help="独立 C# 插件 DLL")
    parser.add_argument("--preview", required=True, help="PNG、JPEG、WebP 或 GIF 预览图，最大 1 MiB")
    parser.add_argument("--id", required=True, dest="mod_id", help="小写 SDK Mod ID")
    parser.add_argument("--title", required=True, help="创意工坊标题，1 至 80 字符")
    parser.add_argument("--description", default="", help="可选简介，最多 500 字符")
    parser.add_argument("--required-dlc", type=int, action="append", default=[], choices=sorted(OFFICIAL_DLC_APP_IDS),
                        help="加载 Mod 所必需的官方 DLC，可重复传入不同的 App ID")
    parser.add_argument("--optional-dlc", type=int, action="append", default=[], choices=sorted(OFFICIAL_DLC_APP_IDS),
                        help="仅用于扩展内容的官方 DLC，可重复传入不同的 App ID")
    parser.add_argument("--output", required=True, help="已有父目录下用于存放包的新目录")
    arguments = parser.parse_args(argv)
    try:
        package_workshop(arguments.dll, arguments.preview, arguments.mod_id,
                         arguments.title, arguments.output, arguments.description,
                         required_dlc_app_ids=arguments.required_dlc, optional_dlc_app_ids=arguments.optional_dlc)
    except PackageError as error:
        print(f"Package error: {error}", file=sys.stderr)
        return 1
    print("Created managed Mod package.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
