import hashlib
import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pcmRepository import update_repository  # noqa: E402

METADATA = {
    "$schema": "https://go.kicad.org/pcm/schemas/v1",
    "name": "JLCPCB KiCad Library",
    "description": "d",
    "description_full": "d",
    "identifier": "com.github.CDFER.JLCPCB-Kicad-Library",
    "type": "library",
    "author": {"name": "Chris Dirks", "contact": {"web": "https://keastudios.co.nz/"}},
    "license": "MIT",
    "resources": {"homepage": "https://github.com/example/JLCPCB-Kicad-Library"},
    "versions": [],
}


class RepositoryTests(unittest.TestCase):
    def make_zip(self, folder, version):
        metadata = dict(METADATA, versions=[{"version": version, "status": "stable", "kicad_version": "8.0"}])
        path = os.path.join(folder, f"JLCPCB-KiCad-Library-{version}.zip")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("metadata.json", json.dumps(metadata))
            z.writestr("symbols/JLCPCB-Resistors.kicad_sym", "(kicad_symbol_lib)\n")
        return path

    def test_versions_and_hashes(self):
        with tempfile.TemporaryDirectory() as tmp:
            icon = os.path.join(tmp, "icon.png")
            with open(icon, "wb") as f:
                f.write(b"png")
            out = os.path.join(tmp, "pcm")
            for i, version in enumerate(("2026.12.04", "2026.12.05", "2026.12.05")):
                archive = self.make_zip(tmp, version)
                repository = update_repository(
                    archive, version, "example/JLCPCB-Kicad-Library", out, icon=icon, keep=5, now=1_800_000_000 + i
                )

            with open(os.path.join(out, "packages.json"), encoding="utf-8") as f:
                packages = json.load(f)
            versions = packages["packages"][0]["versions"]
            self.assertEqual([v["version"] for v in versions], ["2026.12.05", "2026.12.04"])
            with open(archive, "rb") as f:
                self.assertEqual(versions[0]["download_sha256"], hashlib.sha256(f.read()).hexdigest())
            self.assertEqual(
                versions[0]["download_url"],
                "https://github.com/example/JLCPCB-Kicad-Library/releases/download/2026.12.05/JLCPCB-KiCad-Library-2026.12.05.zip",
            )

            with open(os.path.join(out, "packages.json"), "rb") as f:
                self.assertEqual(repository["packages"]["sha256"], hashlib.sha256(f.read()).hexdigest())
            self.assertEqual(
                repository["packages"]["url"],
                "https://raw.githubusercontent.com/example/JLCPCB-Kicad-Library/main/pcm/packages.json",
            )
            # resources.zip did not change, so its timestamp must not either
            self.assertEqual(repository["resources"]["update_timestamp"], 1_800_000_000)
            with zipfile.ZipFile(os.path.join(out, "resources.zip")) as z:
                self.assertEqual(z.namelist(), ["com.github.CDFER.JLCPCB-Kicad-Library/icon.png"])

    def test_schema(self):
        """Validate against KiCad's PCM schema when jsonschema and the network are available."""
        try:
            import jsonschema
            import requests

            schema = requests.get(
                "https://gitlab.com/kicad/code/kicad/-/raw/master/kicad/pcm/schemas/pcm.v1.schema.json", timeout=30
            ).json()
        except Exception as e:  # pragma: no cover - optional
            self.skipTest(f"schema not available: {e}")
        with tempfile.TemporaryDirectory() as tmp:
            icon = os.path.join(tmp, "icon.png")
            with open(icon, "wb") as f:
                f.write(b"png")
            archive = self.make_zip(tmp, "2026.12.05")
            repository = update_repository(archive, "2026.12.05", "example/JLCPCB-Kicad-Library", tmp, icon=icon)
            with open(os.path.join(tmp, "packages.json"), encoding="utf-8") as f:
                packages = json.load(f)
        definitions = {"definitions": schema["definitions"]}
        jsonschema.validate(repository, {**definitions, "$ref": "#/definitions/Repository"})
        jsonschema.validate(packages, {**definitions, "$ref": "#/definitions/PackageArray"})
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "metadata.json")) as f:
            jsonschema.validate(json.load(f), schema)


if __name__ == "__main__":
    unittest.main()
