"""Consistency checks on the library files committed to the repository."""

import glob
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

PRETTY = os.path.join(ROOT, "footprints", "JLCPCB.pretty")
SHAPES = os.path.join(ROOT, "3dmodels", "JLCPCB.3dshapes")
STOCK_FOOTPRINT_LIBRARIES = {"Diode_THT"}
MODEL_PREFIX = "${KICAD8_3RD_PARTY}/3dmodels/com_github_CDFER_JLCPCB-Kicad-Library/JLCPCB.3dshapes/"


def symbol_libraries():
    return sorted(glob.glob(os.path.join(ROOT, "symbols", "*.kicad_sym")))


def balanced(content):
    depth = 0
    in_string = escaped = False
    for char in content:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == '"':
            in_string = True
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0 and not in_string


class LibraryTests(unittest.TestCase):
    def test_symbol_files_are_well_formed(self):
        for path in symbol_libraries():
            with open(path, encoding="utf-8") as f:
                content = f.read()
            self.assertTrue(content.startswith("(kicad_symbol_lib"), path)
            self.assertTrue(balanced(content), f"unbalanced parentheses or quotes in {path}")

    def test_every_footprint_reference_exists(self):
        footprints = {os.path.splitext(f)[0] for f in os.listdir(PRETTY)}
        missing = set()
        for path in symbol_libraries():
            with open(path, encoding="utf-8") as f:
                for reference in re.findall(r'\(property "Footprint" "([^"]*)"', f.read()):
                    library, _, name = reference.partition(":")
                    if library in STOCK_FOOTPRINT_LIBRARIES or not reference:
                        continue
                    if library != "PCM_JLCPCB" or name not in footprints:
                        missing.add(f"{os.path.basename(path)}: {reference}")
        self.assertEqual(sorted(missing), [])

    def test_every_model_path_resolves(self):
        models = set(os.listdir(SHAPES))
        problems = []
        for path in glob.glob(os.path.join(PRETTY, "*.kicad_mod")):
            with open(path, encoding="utf-8") as f:
                for model in re.findall(r'\(model "([^"]+)"', f.read()):
                    if not model.startswith(MODEL_PREFIX):
                        problems.append(f"{os.path.basename(path)}: unexpected model path {model}")
                    elif model[len(MODEL_PREFIX) :] not in models:
                        problems.append(f"{os.path.basename(path)}: missing {model[len(MODEL_PREFIX):]}")
        self.assertEqual(problems, [])

    def test_generated_libraries_are_not_empty(self):
        for name in ("Resistors", "Capacitors", "Diodes", "Transistors"):
            with open(os.path.join(ROOT, "symbols", f"JLCPCB-{name}.kicad_sym"), encoding="utf-8") as f:
                count = sum(1 for line in f if line.startswith('\t(symbol "'))
            self.assertGreater(count, 50, name)


if __name__ == "__main__":
    unittest.main()
