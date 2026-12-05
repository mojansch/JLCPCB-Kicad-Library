#!/usr/bin/env python3
"""Install a package archive like KiCad's Plugin and Content Manager and check it with kicad-cli.

Checks, against whatever KiCad version ``--kicad-cli`` belongs to (stable or nightly):

1. every symbol library loads (``kicad-cli sym upgrade``) without losing symbols,
2. the footprint library loads (``kicad-cli fp upgrade``) without losing footprints,
3. every footprint's 3D model resolves from the PCM install location with KiCad's
   default path settings (``kicad-cli pcb export step`` on a board with all footprints).

Only the Python standard library is used, so this runs inside the KiCad containers.

    python3 scripts/kicad_validate.py --kicad-cli kicad-cli-nightly JLCPCB-KiCad-Library-2026.12.05.zip
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

PCM_DIRECTORIES = {"plugins", "footprints", "3dmodels", "symbols", "resources", "colors", "templates", "scripts", "design_blocks"}
SYMBOL_RE = re.compile(r'^\s*\(symbol "([^"]+)"', re.M)
MODEL_RE = re.compile(r'\(model "([^"]+)"')
MISSING_MODEL_RE = re.compile(r"(?:File not found|Could not add 3D model|Cannot add 3D model)[^\n]*", re.I)


class Validator:
    def __init__(self, kicad_cli, package, workdir):
        self.kicad_cli = kicad_cli
        self.package = package
        self.workdir = workdir
        self.failures = []
        self.notes = []
        self.env = self._isolated_env()
        self.version = self._kicad_version()

    def _isolated_env(self):
        env = dict(os.environ)
        # Never touch the user's KiCad settings, and start from KiCad's defaults:
        # no user-defined path variables (e.g. a stale KICAD8_3RD_PARTY).
        for key in list(env):
            if re.fullmatch(r"KICAD\d*_.*|KISYS.*|KICAD_SYMBOL_DIR", key):
                del env[key]
        for name in ("config", "data", "cache"):
            os.makedirs(os.path.join(self.workdir, name), exist_ok=True)
        env.update(
            {
                "KICAD_CONFIG_HOME": os.path.join(self.workdir, "config"),
                "XDG_CONFIG_HOME": os.path.join(self.workdir, "config"),
                "XDG_DATA_HOME": os.path.join(self.workdir, "data"),
                "XDG_CACHE_HOME": os.path.join(self.workdir, "cache"),
                "KICAD_DOCUMENTS_HOME": os.path.join(self.workdir, "documents"),
            }
        )
        return env

    def run(self, *args, timeout=900):
        result = subprocess.run(
            [self.kicad_cli, *args], env=self.env, capture_output=True, text=True, timeout=timeout
        )
        return result.returncode, (result.stdout or "") + (result.stderr or "")

    def _kicad_version(self):
        code, output = self.run("version")
        match = re.search(r"(\d+)\.(\d+)\.\d+", output)
        if code != 0 or not match:
            sys.exit(f"Cannot determine the KiCad version from '{self.kicad_cli} version': {output}")
        return match.group(1), match.group(2), output.strip()

    def fail(self, message):
        print(f"FAIL: {message}")
        self.failures.append(message)

    def ok(self, message):
        print(f"ok:   {message}")
        self.notes.append(message)

    def install(self):
        """Extract like PCM: <dir>/<rest> -> $KICADn_3RD_PARTY/<dir>/<identifier with . -> _>/<rest>."""
        major, minor, _ = self.version
        third_party = os.path.join(self.env["KICAD_DOCUMENTS_HOME"], "kicad", f"{major}.{minor}", "3rdparty")
        with zipfile.ZipFile(self.package) as archive:
            metadata = json.loads(archive.read("metadata.json"))
            package_id = metadata["identifier"].replace(".", "_")
            for info in archive.infolist():
                parts = info.filename.split("/")
                if info.is_dir() or len(parts) < 2 or parts[0] not in PCM_DIRECTORIES:
                    continue
                target = os.path.join(third_party, parts[0], package_id, *parts[1:])
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with archive.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
        self.third_party = third_party
        self.package_id = package_id
        self.ok(f"installed {os.path.basename(self.package)} into {third_party}")

    def check_symbols(self):
        symbol_dir = os.path.join(self.third_party, "symbols", self.package_id)
        out_dir = os.path.join(self.workdir, "out", "symbols")
        os.makedirs(out_dir, exist_ok=True)
        libraries = sorted(f for f in os.listdir(symbol_dir) if f.endswith(".kicad_sym"))
        if not libraries:
            self.fail("package contains no symbol libraries")
        total = 0
        for name in libraries:
            source = os.path.join(symbol_dir, name)
            target = os.path.join(out_dir, name)
            code, output = self.run("sym", "upgrade", "--force", "-o", target, source)
            with open(source, encoding="utf-8") as f:
                expected = len(top_level_symbols(f.read()))
            if code != 0 or not os.path.exists(target):
                self.fail(f"{name}: kicad-cli could not load it (exit {code}): {output.strip()[-500:]}")
                continue
            with open(target, encoding="utf-8") as f:
                loaded = len(top_level_symbols(f.read()))
            if loaded != expected:
                self.fail(f"{name}: {expected} symbols in the file but KiCad loaded {loaded}")
            total += loaded
        self.ok(f"{len(libraries)} symbol libraries, {total} symbols load")

    def check_footprints(self):
        pretty = os.path.join(self.third_party, "footprints", self.package_id, "JLCPCB.pretty")
        out_dir = os.path.join(self.workdir, "out", "JLCPCB.pretty")
        expected = sorted(f for f in os.listdir(pretty) if f.endswith(".kicad_mod"))
        code, output = self.run("fp", "upgrade", "--force", "-o", out_dir, pretty)
        loaded = sorted(f for f in os.listdir(out_dir) if f.endswith(".kicad_mod")) if os.path.isdir(out_dir) else []
        if code != 0:
            self.fail(f"footprint library: kicad-cli exited with {code}: {output.strip()[-500:]}")
        missing = sorted(set(expected) - set(loaded))
        if missing:
            self.fail(f"footprints KiCad could not load: {', '.join(missing)}")
        else:
            self.ok(f"{len(loaded)} footprints load")
        self.pretty = pretty

    def check_models(self):
        footprints = []
        with_models = []
        for name in sorted(os.listdir(self.pretty)):
            if not name.endswith(".kicad_mod"):
                continue
            with open(os.path.join(self.pretty, name), encoding="utf-8") as f:
                content = f.read()
            footprints.append((name[: -len(".kicad_mod")], content))
            if MODEL_RE.search(content):
                with_models.append(name)

        board = os.path.join(self.workdir, "models", "models.kicad_pcb")
        os.makedirs(os.path.dirname(board), exist_ok=True)
        with open(board, "w", encoding="utf-8") as f:
            f.write(test_board(footprints))

        step = os.path.join(self.workdir, "models", "models.step")
        code, output = self.run("pcb", "export", "step", "--force", "-o", step, board, timeout=1800)
        problems = sorted(set(m.strip() for m in MISSING_MODEL_RE.findall(output)))
        if code != 0:
            self.fail(f"STEP export failed (exit {code}): {output.strip()[-800:]}")
        elif problems:
            self.fail(f"{len(problems)} 3D model problems:\n  " + "\n  ".join(problems))
        else:
            self.ok(f"3D models of all {len(with_models)} footprints resolve (default path settings)")

    def report(self):
        major, minor, full = self.version
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        lines = [f"## KiCad {major}.{minor} check", "", f"`{full.splitlines()[0] if full else ''}`", ""]
        lines += [f"- :white_check_mark: {n}" for n in self.notes]
        lines += [f"- :x: {f}" for f in self.failures]
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write("\n".join(lines) + "\n")
        print("\n".join(lines))
        return 1 if self.failures else 0


def top_level_symbols(content):
    """Names of the top-level symbols (not the "<name>_0_1" unit sub-symbols)."""
    names = SYMBOL_RE.findall(content)
    top = set(names)
    return [n for n in names if not (re.search(r"_\d+_\d+$", n) and re.sub(r"_\d+_\d+$", "", n) in top)]


def test_board(footprints):
    """A board with one instance of every footprint, placed on a grid."""
    placed = []
    for index, (name, content) in enumerate(footprints):
        body = content.strip()
        body = re.sub(r'^\(footprint "[^"]*"', f'(footprint "PCM_JLCPCB:{name}"', body, count=1)
        # Library-only header tokens are not valid inside a board
        body = re.sub(r'\n\s*\((?:version|generator|generator_version)\s[^()\n]*\)', "", body)
        x, y = 20 + (index % 12) * 25, 20 + (index // 12) * 25
        body = body.replace('(layer "F.Cu")', f'(layer "F.Cu")\n\t(at {x} {y})', 1)
        placed.append(body)
    width, height = 20 + 12 * 25, 20 + (len(footprints) // 12 + 1) * 25
    return (
        "(kicad_pcb\n\t(version 20240108)\n\t(generator \"jlcpcb-library-check\")\n"
        "\t(general\n\t\t(thickness 1.6)\n\t)\n"
        "\t(layers\n"
        '\t\t(0 "F.Cu" signal)\n\t\t(31 "B.Cu" signal)\n\t\t(32 "B.Adhes" user)\n\t\t(33 "F.Adhes" user)\n'
        '\t\t(34 "B.Paste" user)\n\t\t(35 "F.Paste" user)\n\t\t(36 "B.SilkS" user)\n\t\t(37 "F.SilkS" user)\n'
        '\t\t(38 "B.Mask" user)\n\t\t(39 "F.Mask" user)\n\t\t(40 "Dwgs.User" user)\n\t\t(41 "Cmts.User" user)\n'
        '\t\t(44 "Edge.Cuts" user)\n\t\t(46 "B.CrtYd" user)\n\t\t(47 "F.CrtYd" user)\n'
        '\t\t(48 "B.Fab" user)\n\t\t(49 "F.Fab" user)\n\t)\n'
        f'\t(gr_rect\n\t\t(start 0 0)\n\t\t(end {width} {height})\n\t\t(stroke\n\t\t\t(width 0.1)\n\t\t\t(type default)\n\t\t)\n'
        '\t\t(fill none)\n\t\t(layer "Edge.Cuts")\n\t)\n'
        + "\n".join(placed)
        + "\n)\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("package", help="package archive (JLCPCB-KiCad-Library-<version>.zip)")
    parser.add_argument("--kicad-cli", default="kicad-cli", help="kicad-cli binary to test with")
    parser.add_argument("--workdir", help="keep files here instead of a temporary directory")
    parser.add_argument("--skip-models", action="store_true", help="skip the (slow) 3D model check")
    args = parser.parse_args()

    workdir = args.workdir or tempfile.mkdtemp(prefix="kicad-check-")
    validator = Validator(args.kicad_cli, os.path.abspath(args.package), os.path.abspath(workdir))
    print(f"Testing with {validator.version[2].splitlines()[0] if validator.version[2] else args.kicad_cli}")
    validator.install()
    validator.check_symbols()
    validator.check_footprints()
    if not args.skip_models:
        validator.check_models()
    sys.exit(validator.report())


if __name__ == "__main__":
    main()
