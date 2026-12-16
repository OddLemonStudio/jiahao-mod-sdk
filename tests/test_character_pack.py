import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import package_character_pack as pack


# The packager checks preview integrity, not media decoding. The fixture media
# bytes are intentionally tiny; the Steam candidates exercise real PNG/MP3s.
PREVIEW = b"\x89PNG\r\n\x1a\npreview"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_part(root, part_id, kind, title, records, assets):
    definition = {"schema_version": 1, "pack_id": part_id, "title": title,
                  "characters": [], "actions": [], "dialogues": [], "items": [], **records}
    files = {**assets, pack.DEFINITION: pack.json_bytes(definition)}
    manifest = {
        "schema_version": 1, "content_id": part_id, "content_type": kind, "title": title,
        "status": "active", "preview": "preview.png", "preview_size_bytes": len(PREVIEW),
        "preview_sha256": sha(PREVIEW), "files": [
            {"path": path, "size_bytes": len(data), "sha256": sha(data)} for path, data in files.items()
        ],
    }
    for name, data in {**files, "preview.png": PREVIEW, pack.MANIFEST: pack.json_bytes(manifest)}.items():
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    return root


class CharacterPackTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.inputs = self.root / "installed"
        self.output = self.root / "candidate"
        self.base = self.inputs / "762452"
        self.action = self.inputs / "123955"
        self.voice = self.inputs / "298623"
        self.character = {
            "character_id": "pet", "name": "角色", "base": "pet/base.png",
            "idle_frames": ["pet/idle.png"], "idle_duration_ms": 100, "idle_frame_durations_ms": [100],
        }
        self.action_row = {
            "action_id": "wave", "character_id": "pet", "character_pack_id": "base",
            "dialogue_id": "", "duration_ms": 97, "frames": ["anims/002.png", "anims/001.png"],
            "frame_durations_ms": [27, 70], "dialogue": {"text": "你好", "voice": "anims/act.mp3"},
        }
        self.dialogue_row = {
            "line_id": "hello", "character_id": "pet", "character_pack_id": "base", "action_id": "wave",
            "action_pack_id": "action-part", "text": "你好", "voice_file": "lines/cn.mp3",
            "voice_files": {"ja": "lines/jp.mp3", "zh_cmn": "lines/cn.mp3"},
        }
        self.base_assets = {"pet/base.png": b"base", "pet/idle.png": b"idle"}
        self.action_assets = {"anims/001.png": b"f1", "anims/002.png": b"f2", "anims/act.mp3": b"act"}
        self.voice_assets = {"lines/cn.mp3": b"cn", "lines/jp.mp3": b"jp"}
        self.write_base()
        self.write_action()
        self.write_dialogue()

    def write_base(self, extra=None):
        write_part(self.base, "base", "character_pack", "Example · Skin 01/03 · Character",
                   {"characters": [self.character]}, {**self.base_assets, **(extra or {})})

    def write_action(self, extra=None):
        write_part(self.action, "action-part", "action_pack", "Example · Skin 02/03 · Actions",
                   {"actions": [self.action_row]}, {**self.action_assets, **(extra or {})})

    def write_dialogue(self, title="Example · Skin 03/03 · Voice"):
        write_part(self.voice, "voice-part", "dialogue_pack", title,
                   {"dialogues": [self.dialogue_row]}, self.voice_assets)

    def merge(self, limits=pack.Limits()):
        return pack.merge([self.base, self.action, self.voice], self.output, "complete", "完整包", limits=limits)

    def test_merge_localizes_references_and_preserves_payload(self):
        original = {p: p.read_bytes() for p in self.inputs.rglob("*") if p.is_file()}
        roots = pack.discover(self.inputs, "Example · Skin")
        self.assertEqual(roots, [self.base, self.action, self.voice])
        result = self.merge()
        combined = json.loads((self.output / pack.DEFINITION).read_bytes())
        self.assertEqual(combined["pack_id"], "complete")
        self.assertEqual(combined["characters"], [self.character])
        self.assertEqual(combined["actions"], [{**self.action_row, "character_pack_id": ""}])
        self.assertEqual(combined["dialogues"], [{**self.dialogue_row, "character_pack_id": "", "action_pack_id": ""}])
        for path, data in {**self.base_assets, **self.action_assets, **self.voice_assets}.items():
            self.assertEqual((self.output / path).read_bytes(), data)
        self.assertEqual({p: p.read_bytes() for p in self.inputs.rglob("*") if p.is_file()}, original)
        self.assertEqual(result["directory_files"], result["manifest_files"] + 2)
        self.assertEqual(result["directory_bytes"], sum(p.stat().st_size for p in self.output.rglob("*") if p.is_file()))
        self.assertEqual(result["contents"]["voice_files"], 3)
        self.assertEqual(pack.preflight(self.output), {k: v for k, v in result.items() if k != "sources"})

    def test_merge_without_dlc_omits_both_fields(self):
        self.merge()
        manifest = json.loads((self.output / pack.MANIFEST).read_bytes())
        self.assertNotIn("required_dlc_app_ids", manifest)
        self.assertNotIn("optional_dlc_app_ids", manifest)

    def test_merge_inherits_dlc_from_all_parts_and_required_takes_precedence(self):
        for directory, field, ids in ((self.base, "optional_dlc_app_ids", [5066260]),
                                      (self.action, "optional_dlc_app_ids", [5251570]),
                                      (self.voice, "required_dlc_app_ids", [5066260])):
            path = directory / pack.MANIFEST
            path.write_bytes(pack.json_bytes({**json.loads(path.read_bytes()), field: ids}))
        result = self.merge()
        manifest = json.loads((self.output / pack.MANIFEST).read_bytes())
        for data in (manifest, result, pack.preflight(self.output)):
            self.assertEqual(data["required_dlc_app_ids"], [5066260])
            self.assertEqual(data["optional_dlc_app_ids"], [5251570])

    def test_invalid_dlc_in_input_fails_preflight_and_merge_before_writing(self):
        path = self.base / pack.MANIFEST
        original = json.loads(path.read_bytes())
        for required, optional in (([5251570], [5251570]), ([], [5066260, 5066260]), ([999], []),
                                   (["5251570"], []), ([], [True]), (5251570, []), ([], None)):
            with self.subTest(required=required, optional=optional):
                path.write_bytes(pack.json_bytes({**original, "required_dlc_app_ids": required,
                                                  "optional_dlc_app_ids": optional}))
                with self.assertRaisesRegex(pack.PackError, r"manifest.json.*dlc_app_ids"):
                    pack.preflight(self.base)
                with self.assertRaisesRegex(pack.PackError, r"manifest.json.*dlc_app_ids"):
                    self.merge()
                self.assertFalse(self.output.exists())

    def test_merge_cli_dlc_flags(self):
        command = [sys.executable, pack.__file__, "merge", "--base", str(self.base),
                   "--output", str(self.output), "--id", "complete", "--title", "Complete",
                   "--required-dlc", "5066260", "--optional-dlc"]
        conflict = subprocess.run([*command, "5066260"], capture_output=True)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertFalse(self.output.exists())
        result = subprocess.run([*command, "5251570"], capture_output=True, check=True)
        self.assertEqual(json.loads(result.stdout)["required_dlc_app_ids"], [5066260])
        manifest = json.loads((self.output / pack.MANIFEST).read_bytes())
        self.assertEqual(manifest["required_dlc_app_ids"], [5066260])
        self.assertEqual(manifest["optional_dlc_app_ids"], [5251570])

    def test_merge_preserves_optional_action_frame_rate(self):
        for rate in (20, None):
            with self.subTest(rate=rate):
                self.action_row.update(frame_rate=rate, duration_ms=100, frame_durations_ms=[50, 50])
                self.write_action()
                self.output = self.root / f"candidate-{rate}"
                self.merge()
                action = json.loads((self.output / pack.DEFINITION).read_bytes())["actions"][0]
                self.assertEqual(action["frame_rate"], rate)
                self.assertEqual(action["duration_ms"], 100)
                self.assertEqual(action["frame_durations_ms"], [50, 50])
                self.assertEqual(pack.preflight(self.output)["result"], "sdk-preflight-passed")

    def test_merge_rejects_invalid_action_frame_rate(self):
        for rate in (0, 121, 20.5, "20", True):
            with self.subTest(rate=rate):
                self.action_row["frame_rate"] = rate
                self.write_action()
                with self.assertRaisesRegex(pack.PackError, r"actions\[0\].*\.frame_rate"):
                    self.merge()
                self.assertFalse(self.output.exists())

    def test_merge_preserves_explicit_dialogue_link_between_parts(self):
        self.action_row["dialogue_id"] = "hello"
        self.write_action()

        self.merge()

        combined = json.loads((self.output / pack.DEFINITION).read_bytes())
        self.assertEqual(combined["actions"][0]["dialogue_id"], "hello")
        self.assertEqual(combined["actions"][0]["character_pack_id"], "")
        self.assertEqual(combined["dialogues"][0]["line_id"], "hello")
        self.assertEqual(combined["dialogues"][0]["character_pack_id"], "")
        self.assertEqual(combined["dialogues"][0]["action_pack_id"], "")
        self.assertEqual(pack.preflight(self.output)["result"], "sdk-preflight-passed")

    def test_merge_rejects_dialogue_links_to_a_different_character_or_action(self):
        other_character = {**self.character, "character_id": "other-pet", "name": "Other pet"}
        write_part(self.base, "base", "character_pack", "Characters",
                   {"characters": [self.character, other_character]}, self.base_assets)
        self.action_row["dialogue_id"] = "hello"
        other_action = {**self.action_row, "action_id": "jump", "dialogue_id": ""}
        write_part(self.action, "action-part", "action_pack", "Actions",
                   {"actions": [self.action_row, other_action]}, self.action_assets)
        for character_id, action_id in (("other-pet", "wave"), ("pet", "jump")):
            with self.subTest(character_id=character_id, action_id=action_id):
                self.dialogue_row.update(character_id=character_id, action_id=action_id)
                self.write_dialogue()
                with self.assertRaisesRegex(pack.PackError, r"actions\[0\].*\.dialogue_id.*hello"):
                    self.merge()
                self.assertFalse(self.output.exists())

    def test_merge_rejects_two_actions_linking_the_same_dialogue(self):
        self.action_row["dialogue_id"] = "hello"
        other_action = {**self.action_row, "action_id": "jump"}
        write_part(self.action, "action-part", "action_pack", "Actions",
                   {"actions": [self.action_row, other_action]}, self.action_assets)
        self.dialogue_row.update(action_id="", action_pack_id="")
        self.write_dialogue()

        with self.assertRaisesRegex(pack.PackError, r"dialogue_id.*hello"):
            self.merge()
        self.assertFalse(self.output.exists())

    def test_merge_rejects_conflicting_bindings_for_an_action(self):
        self.action_row["dialogue_id"] = "alternate"
        self.write_action()
        alternate = {**self.dialogue_row, "line_id": "alternate", "action_id": "", "action_pack_id": ""}
        write_part(self.voice, "voice-part", "dialogue_pack", "Dialogues",
                   {"dialogues": [self.dialogue_row, alternate]}, self.voice_assets)

        with self.assertRaisesRegex(pack.PackError, r"dialogue_id.*alternate"):
            self.merge()
        self.assertFalse(self.output.exists())

    def test_missing_series_part_and_duplicate_part_number(self):
        self.write_dialogue("Other series 03/03 · Voice")
        with self.assertRaisesRegex(pack.PackError, "incomplete.*1–3"):
            pack.discover(self.inputs, "Example · Skin")
        self.write_dialogue("Example · Skin 02/03 · Voice")
        with self.assertRaisesRegex(pack.PackError, "repeat part number 2"):
            pack.discover(self.inputs, "Example · Skin")

    def test_conflicts_report_both_sources_even_with_equal_payload(self):
        self.write_base({"nested.png/child.png": b"child"})
        for conflict in ("pet/base.png", "PET/base.png", "pet/base.png/child.png", "nested.png"):
            with self.subTest(conflict=conflict):
                self.write_action({conflict: b"base"})
                with self.assertRaisesRegex(pack.PackError, self.action.name + r".*path conflict.*" + self.base.name):
                    self.merge()
                self.assertFalse(self.output.exists())
                (self.action / conflict).unlink()
                for parent in (self.action / conflict).parents:
                    if parent == self.action:
                        break
                    parent.rmdir()

    def test_missing_file_reports_manifest_row(self):
        (self.action / "anims/001.png").unlink()
        with self.assertRaisesRegex(pack.PackError, r"manifest\.json\.files\[0\].*missing.*123955.*001\.png"):
            self.merge()
        self.assertFalse(self.output.exists())

    def test_missing_asset_reference_reports_field(self):
        self.action_row["frames"][0] = "pet/base.png"  # Exists only in the other part.
        self.write_action()
        with self.assertRaisesRegex(pack.PackError, r"123955.*actions\[0\].*frames\[0\].*is not listed"):
            self.merge()

    def test_reference_does_not_silently_rebind_same_id_in_other_part(self):
        self.dialogue_row["action_pack_id"] = "absent-pack"
        self.write_dialogue()
        with self.assertRaisesRegex(pack.PackError, r"298623.*dialogues\[0\].*action_id.*absent-pack:wave"):
            self.merge()
        self.assertFalse(self.output.exists())

    def test_duplicate_logical_ids_report_both_sources(self):
        write_part(self.voice, "voice-part", "dialogue_pack", "Other voice",
                   {"actions": [self.action_row]}, self.voice_assets)
        with self.assertRaisesRegex(pack.PackError, r"298623.*duplicate action_id 'wave'.*123955"):
            self.merge()

    def test_hash_mismatch_rolls_back_and_preserves_existing_output(self):
        (self.action / "anims/001.png").write_bytes(b"x1")
        with self.assertRaisesRegex(pack.PackError, r"001\.png.*SHA-256 mismatch"):
            self.merge()
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.glob(".character-pack-*")), [])
        self.output.mkdir()
        marker = self.output / "keep"
        marker.write_text("untouched", encoding="utf-8")
        with self.assertRaisesRegex(pack.PackError, "must be a new directory"):
            self.merge()
        self.assertEqual(marker.read_text(encoding="utf-8"), "untouched")

    def test_preflight_checks_physical_directory_and_manifest_boundaries(self):
        result = self.merge()
        size = result["directory_bytes"]
        with patch.object(pack, "MAX_DIRECTORY_BYTES", size):
            pack.preflight(self.output)
        with patch.object(pack, "MAX_DIRECTORY_BYTES", size - 1):
            with self.assertRaisesRegex(pack.PackError, "directory bytes.*including manifest and preview"):
                pack.preflight(self.output)
        over = self.output / "unlisted"
        over.write_bytes(b"x")
        with patch.object(pack, "MAX_DIRECTORY_BYTES", size):
            with self.assertRaisesRegex(pack.PackError, "directory bytes.*exceeds"):
                pack.preflight(self.output)
        with self.assertRaisesRegex(pack.PackError, "unlisted file.*unlisted"):
            pack.preflight(self.output)
        over.unlink()
        pack.preflight(self.output, pack.Limits(result["manifest_files"], result["manifest_bytes"],
                                               result["definition_bytes"], result["directory_files"]))
        with self.assertRaisesRegex(pack.PackError, "directory files.*exceeds"):
            pack.preflight(self.output, pack.Limits(max_directory_files=result["directory_files"] - 1))
        with self.assertRaisesRegex(pack.PackError, "manifest file entries.*exceeds"):
            pack.preflight(self.output, pack.Limits(max_files=result["manifest_files"] - 1))
        with self.assertRaisesRegex(pack.PackError, "manifest bytes.*exceeds"):
            pack.preflight(self.output, pack.Limits(max_manifest_bytes=result["manifest_bytes"] - 1))

        with self.assertRaisesRegex(pack.PackError, "content/mod_pack.json bytes.*exceeds"):
            pack.preflight(self.output, pack.Limits(max_definition_bytes=result["definition_bytes"] - 1))

    def test_exact_one_gib_limit(self):
        self.assertEqual(pack.MAX_DIRECTORY_BYTES, 1_073_741_824)
        for size in (1_073_741_823, 1_073_741_824):
            pack.Limits().check(self.output, size, 200_000)
        with self.assertRaisesRegex(pack.PackError, "1073741825 exceeds 1073741824"):
            pack.Limits().check(self.output, 1_073_741_825, 200_000)

    def test_host_caps_are_inclusive_and_cannot_be_raised(self):
        limits = pack.Limits(40_000, 10_000_000, 5_000_000, 40_000)
        bound = dict(directory_bytes=1_073_741_824, manifest_bytes=8_388_608,
                     manifest_files=32_768, definition_bytes=2_097_152, directory_files=32_770)
        limits.check(self.output, **bound)
        for field, cap in bound.items():
            with self.subTest(field=field), self.assertRaisesRegex(pack.PackError, f"{cap+1} exceeds {cap}"):
                limits.check(self.output, **{**bound, field: cap+1})

    def test_file_and_preview_budgets_on_real_files(self):
        for name, cap in [("pet/base.png", 8_388_608), ("preview.png", 1_048_576)]:
            with self.subTest(name=name):
                for delta in (0, 1):
                    root = self.root / f"budget-{name.rsplit('/', 1)[-1]}-{delta}"
                    path = write_part(root, "cap", "character_pack", "Capacity fixture",
                                      {"characters": [self.character]}, self.base_assets)
                    manifest = path / pack.MANIFEST
                    data = json.loads(manifest.read_bytes())
                    contents = b"x" * (cap+delta)
                    (path / name).write_bytes(contents)
                    if name == "preview.png":
                        data.update(preview_size_bytes=len(contents), preview_sha256=sha(contents))
                    else:
                        row = next(row for row in data["files"] if row["path"] == name)
                        row.update(size_bytes=len(contents), sha256=sha(contents))
                    manifest.write_bytes(pack.json_bytes(data))
                    if delta:
                        with self.assertRaisesRegex(pack.PackError, f"{cap+1} exceeds {cap}"):
                            pack.preflight(path)
                        with self.assertRaisesRegex(pack.PackError, f"{cap+1} exceeds {cap}"):
                            pack.merge([path], self.output, "complete", "Complete")
                        self.assertFalse(self.output.exists())
                    else:
                        pack.preflight(path)

    def test_frame_limits_and_role_specific_extensions(self):
        self.action_row.update(frames=["anims/001.png"] * 48, duration_ms=48, frame_durations_ms=[1] * 48)
        self.write_action()
        self.merge()
        self.output = self.root / "second-candidate"
        self.action_row.update(frames=["anims/001.png"] * 49, duration_ms=49, frame_durations_ms=[1] * 49)
        self.write_action()
        with self.assertRaisesRegex(pack.PackError, r"actions\[0\].*frames.*49 exceeds 48"):
            self.merge()
        self.action_row.update(frames=["anims/img.jpg"], duration_ms=100, frame_durations_ms=[100])
        self.write_action({"anims/img.jpg": b"jpg"})
        with self.assertRaisesRegex(pack.PackError, r"frames\[0\].*img\.jpg.*expected \.png"):
            self.merge()
        (self.action / "anims/img.jpg").unlink()
        self.dialogue_row["voice_files"]["ja"] = "lines/invalid.png"
        self.voice_assets["lines/invalid.png"] = b"png"
        self.write_dialogue()
        self.action_row["frames"] = ["anims/001.png"]
        self.write_action()
        with self.assertRaisesRegex(pack.PackError, r"voice_files\['ja'\].*invalid\.png.*ogg"):
            self.merge()

    def test_gif_allowed_for_preview_but_not_payload(self):
        root = write_part(self.output, "gif", "character_pack", "GIF preview",
                          {"characters": [self.character]}, self.base_assets)
        (root / "preview.png").rename(root / "preview.GIF")
        manifest = root / pack.MANIFEST
        data = json.loads(manifest.read_bytes())
        data["preview"] = "preview.GIF"
        manifest.write_bytes(pack.json_bytes(data))
        pack.preflight(root)
        self.write_base({"payload.gif": b"gif"})
        self.output = self.root / "second-candidate"
        with self.assertRaisesRegex(pack.PackError, r"unsupported extension for 'payload\.gif'"):
            self.merge()

    def test_large_manifest(self):
        self.write_base({f"extras/unused-{i:04d}.png": b"x" for i in range(1100)})
        result = self.merge()
        self.assertGreater(result["manifest_bytes"], 128 * 1024)
        self.assertGreater(result["manifest_files"], 1100)

    def test_unsafe_paths_and_input_output_overlap(self):
        for path in ("../outside", "C:/outside", "//host/share", "x\\y", "a//b", "foo/LPT1.png"):
            with self.subTest(path=path), self.assertRaisesRegex(pack.PackError, "unsafe"):
                pack.relative_path(path, "fixture")
        with self.assertRaisesRegex(pack.PackError, "inside read-only input"):
            pack.merge([self.base], self.base / "output", "complete", "完整包")

    def test_preflight_does_not_accept_external_reference(self):
        row = {**self.action_row, "frames": ["pet/base.png"], "frame_durations_ms": [97],
               "character_pack_id": "somewhere-else", "dialogue": {"text": "example"}}
        write_part(self.output, "complete", "character_pack", "Complete",
                   {"characters": [self.character], "actions": [row]}, self.base_assets)
        with self.assertRaisesRegex(pack.PackError, "external reference somewhere-else:pet"):
            pack.preflight(self.output)

    def test_same_pack_character_reference_must_be_unqualified(self):
        row = {**self.action_row, "frames": ["pet/base.png"], "frame_durations_ms": [97],
               "character_pack_id": "complete", "dialogue": {"text": "example"}}
        write_part(self.output, "complete", "character_pack", "Complete",
                   {"characters": [self.character], "actions": [row]}, self.base_assets)
        with self.assertRaisesRegex(pack.PackError, "must leave character_pack_id empty or omit it"):
            pack.preflight(self.output)
        del row["character_pack_id"]
        write_part(self.output, "complete", "character_pack", "Complete",
                   {"characters": [self.character], "actions": [row]}, self.base_assets)
        pack.preflight(self.output)

    def test_schema_version_is_distinct_from_game_compatibility(self):
        manifest = self.base / pack.MANIFEST
        data = json.loads(manifest.read_bytes())
        manifest.write_bytes(pack.json_bytes({**data, "schema_version": 2}))
        with self.assertRaisesRegex(pack.PackError, "unsupported schema_version 2"):
            self.merge()


if __name__ == "__main__":
    unittest.main()
