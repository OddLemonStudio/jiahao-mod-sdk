"""Validate standalone C# Workshop package bytes and rejection boundaries."""

import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


SCRIPT = Path(__file__).resolve().parents[1] / "package_workshop.py"
SPEC = importlib.util.spec_from_file_location("package_workshop", SCRIPT)
packager = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(packager)
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+a4NQAAAAASUVORK5CYII=")


class ManagedPackageTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.dll = self.root / "My author plugin.dll"
        self.dll.write_bytes(b"MZtest-dll")
        self.preview = self.root / "Author preview.PNG"
        self.preview.write_bytes(PNG)
        self.output = self.root / "package"

    def package(self, **overrides):
        arguments = dict(dll=self.dll, preview=self.preview, mod_id="author_mod",
                         title="作者的模组", output=self.output)
        arguments.update(overrides)
        return packager.package_workshop(**arguments)

    def test_exact_manifest_and_copied_bytes(self):
        manifest = self.package(description="A local community Mod")
        self.assertEqual(set(manifest), {"schema_version", "content_id", "content_type", "title", "status", "preview", "preview_size_bytes", "preview_sha256", "files", "description"})
        self.assertEqual((manifest["schema_version"], manifest["content_type"], manifest["status"]), (1, "managed_mod", "active"))
        self.assertEqual(manifest["preview"], "preview.png")
        self.assertEqual(manifest["preview_sha256"], hashlib.sha256(PNG).hexdigest())
        self.assertEqual(manifest["files"], [{"path": "content/plugin.dll", "size_bytes": self.dll.stat().st_size, "sha256": hashlib.sha256(self.dll.read_bytes()).hexdigest()}])
        self.assertEqual((self.output / "content/plugin.dll").read_bytes(), self.dll.read_bytes())
        self.assertEqual((self.output / "preview.png").read_bytes(), PNG)
        self.assertEqual(json.loads((self.output / "manifest.json").read_text()), manifest)
        self.assertEqual(sorted(str(file.relative_to(self.output)) for file in self.output.rglob("*") if file.is_file()), ["content/plugin.dll", "manifest.json", "preview.png"])
        self.assertNotIn(str(self.root), (self.output / "manifest.json").read_text())

    def test_cli_writes_distinct_dlc_requirements(self):
        command = [sys.executable, str(SCRIPT), "--dll", str(self.dll), "--preview", str(self.preview),
                   "--id", "author_mod", "--title", "作者的模组", "--output", str(self.output),
                   "--required-dlc", "5251570", "--optional-dlc", "5066260"]
        result = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        manifest = json.loads((self.output / "manifest.json").read_text())
        self.assertEqual(manifest["required_dlc_app_ids"], [5251570])
        self.assertEqual(manifest["optional_dlc_app_ids"], [5066260])
        self.assertEqual((self.output / "content/plugin.dll").read_bytes(), self.dll.read_bytes())

    def test_dlc_lists_are_unique_and_only_accept_official_ids(self):
        for required, optional in (([5251570], [5251570]), ([], [5066260, 5066260]),
                                   ([12345], []), (["5251570"], []), ([5251570.0], []),
                                   ([], [True]), (5251570, []), ([], None)):
            with self.subTest(required=required, optional=optional), self.assertRaises(packager.PackageError):
                self.package(required_dlc_app_ids=required, optional_dlc_app_ids=optional)
            self.assertFalse(self.output.exists())
        manifest = self.package(required_dlc_app_ids=[5066260, 5251570])
        self.assertEqual(manifest["required_dlc_app_ids"], [5066260, 5251570])
        self.assertNotIn("optional_dlc_app_ids", manifest)

    def test_rejects_overwrite_without_changing_existing_file(self):
        self.output.mkdir()
        original = self.output / "keep.txt"
        original.write_bytes(b"keep")
        with self.assertRaises(packager.PackageError):
            self.package()
        self.assertEqual(original.read_bytes(), b"keep")
        self.assertEqual(list(self.output.iterdir()), [original])

    def test_multiline_description_is_preserved(self):
        description = "作者介绍\n\t第二段"
        self.assertEqual(self.package(description=description)["description"], description)

    def test_invalid_values_leave_no_output(self):
        for arguments in ({"mod_id": "Upper"}, {"mod_id": "a.b"}, {"mod_id": "../a"},
                          {"mod_id": "a" * 65}, {"title": " "}, {"title": "字" * 81},
                          {"title": "line\nline"}, {"description": "x" * 501},
                          {"description": "bad\x00text"}):
            with self.subTest(arguments=arguments), self.assertRaises(packager.PackageError):
                self.package(**arguments)
            self.assertFalse(self.output.exists())

    def test_empty_and_oversized_dll_and_preview(self):
        for source, size in ((self.dll, 0), (self.dll, packager.MAX_DLL_BYTES + 1),
                             (self.preview, 0), (self.preview, packager.MAX_PREVIEW_BYTES + 1)):
            original = source.read_bytes()
            source.write_bytes(b"x" * size)
            with self.subTest(source=source.name, size=size), self.assertRaises(packager.PackageError):
                self.package()
            self.assertFalse(self.output.exists())
            source.write_bytes(original)

    def test_exact_size_bounds_are_allowed(self):
        self.dll.write_bytes(b"x" * packager.MAX_DLL_BYTES)
        self.preview.write_bytes(PNG + b"\0" * (packager.MAX_PREVIEW_BYTES - len(PNG)))
        result = self.package(title="字" * 80, description="字" * 500)
        self.assertEqual(result["files"][0]["size_bytes"], packager.MAX_DLL_BYTES)
        self.assertEqual(result["preview_size_bytes"], packager.MAX_PREVIEW_BYTES)

    def test_rejects_invalid_preview_header_and_unsupported_extensions(self):
        for name, data in (("bad.png", b"not png"), ("preview.svg", b"<svg/>")):
            image = self.root / name
            image.write_bytes(data)
            with self.subTest(name=name), self.assertRaises(packager.PackageError):
                self.package(preview=image)
            self.assertFalse(self.output.exists())

    def test_all_preview_formats_keep_exact_named_bytes(self):
        for extension, data in (("jpg", b"\xff\xd8\xfftest"), ("jpeg", b"\xff\xd8\xfftest"),
                                ("webp", b"RIFF\0\0\0\0WEBPtest"), ("gif", b"GIF89atest")):
            image = self.root / ("image." + extension)
            image.write_bytes(data)
            destination = self.root / extension
            result = self.package(preview=image, output=destination)
            self.assertEqual(result["preview"], "preview." + extension)
            self.assertEqual((destination / result["preview"]).read_bytes(), data)

    def test_rejects_symlink_inputs_and_output_ancestry(self):
        link = self.root / "relative.dll"
        try:
            link.symlink_to(self.dll.name)
        except OSError as error:
            self.skipTest(f"symlinks unavailable: {error}")
        with self.assertRaises(packager.PackageError):
            self.package(dll=link)
        folder_link = self.root / "linked"
        folder_link.symlink_to(self.root, target_is_directory=True)
        for arguments in ({"preview": folder_link / self.preview.name},
                          {"output": folder_link / "new"}, {"output": link}):
            with self.subTest(arguments=arguments), self.assertRaises(packager.PackageError):
                self.package(**arguments)
        self.assertFalse(self.output.exists())

    def test_rejects_directories_and_parent_traversal(self):
        for arguments in ({"dll": self.root}, {"output": self.root / "absent" / "package"},
                          {"dll": self.root / "nested" / ".." / self.dll.name}):
            with self.subTest(arguments=arguments), self.assertRaises(packager.PackageError):
                self.package(**arguments)
        self.assertFalse(self.output.exists())

    def test_partial_write_failure_removes_only_new_owned_output(self):
        original = Path.open

        def fail_manifest(file, *arguments, **keywords):
            if file.name == "manifest.json":
                raise OSError("fixture write failure")
            return original(file, *arguments, **keywords)

        with mock.patch.object(Path, "open", fail_manifest), self.assertRaises(packager.PackageError):
            self.package()
        self.assertFalse(self.output.exists())
        self.assertEqual(self.dll.read_bytes(), b"MZtest-dll")

    def test_cli_with_spaces_and_unicode_returns_success_and_failure_codes(self):
        command = [sys.executable, str(SCRIPT), "--dll", str(self.dll), "--preview", str(self.preview),
                   "--id", "author_mod", "--title", "作者的模组", "--output", str(self.output)]
        success = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(success.returncode, 0, success.stderr)
        failure = subprocess.run(command, capture_output=True, text=True, timeout=10)
        self.assertEqual(failure.returncode, 1)
        self.assertIn("output must be a new directory", failure.stderr)


if __name__ == "__main__":
    unittest.main()
