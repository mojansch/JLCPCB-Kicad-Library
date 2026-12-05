# pcmRepository.py
"""Maintain a KiCad Plugin and Content Manager (PCM) repository for this library.

KiCad only offers updates for packages listed in a repository it knows about.
This writes ``pcm/repository.json``, ``pcm/packages.json`` and ``pcm/resources.zip``
so that the repository URL

    https://raw.githubusercontent.com/<owner>/<repo>/main/pcm/repository.json

can be added in KiCad under Plugin and Content Manager -> Manage.

Usage:
    python pcmRepository.py --zip JLCPCB-KiCad-Library-2026.12.05.zip \
        --version 2026.12.05 --repo owner/JLCPCB-Kicad-Library
"""

import argparse
import hashlib
import json
import os
import time
import zipfile
from datetime import datetime, timezone

SCHEMA_URL = "https://go.kicad.org/pcm/schemas/v1"
KEEP_VERSIONS = 14
# Fixed timestamp so resources.zip is byte-identical as long as the icon does not change
ZIP_EPOCH = (2024, 1, 1, 0, 0, 0)


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)
        f.write("\n")


def package_version_entry(zip_path, version, download_url):
    with zipfile.ZipFile(zip_path) as package:
        metadata = json.loads(package.read("metadata.json"))
        install_size = sum(info.file_size for info in package.infolist())
    versions = [v for v in metadata.get("versions", []) if v.get("version") == version]
    if not versions:
        raise SystemExit(f"{zip_path}: metadata.json has no version {version}")
    entry = dict(versions[0])
    entry.update(
        {
            "download_sha256": sha256_file(zip_path),
            "download_size": os.path.getsize(zip_path),
            "install_size": install_size,
            "download_url": download_url,
        }
    )
    return metadata, entry


def build_resources_zip(path, identifier, icon_path):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as resources:
        info = zipfile.ZipInfo(f"{identifier}/icon.png", date_time=ZIP_EPOCH)
        info.compress_type = zipfile.ZIP_DEFLATED
        with open(icon_path, "rb") as f:
            resources.writestr(info, f.read())


def resource_entry(previous, url, sha256, now):
    """Keep the old timestamp when the file did not change, so KiCad does not re-download it."""
    if previous and previous.get("sha256") == sha256 and previous.get("url") == url:
        return previous
    return {
        "url": url,
        "sha256": sha256,
        "update_timestamp": int(now),
        "update_time_utc": datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
    }


def update_repository(
    zip_path, version, repo, out_dir="pcm", branch="main", icon="resources/icon.png", keep=KEEP_VERSIONS, now=None, url_dir="pcm"
):
    """Write packages.json, resources.zip and repository.json into ``out_dir``.

    ``url_dir`` is where ``out_dir`` lives inside the GitHub repository.
    """
    now = time.time() if now is None else now
    os.makedirs(out_dir, exist_ok=True)
    owner = repo.split("/", 1)[0]
    raw_base = f"https://raw.githubusercontent.com/{repo}/{branch}/{url_dir}"
    download_url = f"https://github.com/{repo}/releases/download/{version}/{os.path.basename(zip_path)}"

    metadata, entry = package_version_entry(zip_path, version, download_url)

    packages_path = os.path.join(out_dir, "packages.json")
    old_versions = []
    for package in (read_json(packages_path, {}) or {}).get("packages", []):
        if package.get("identifier") == metadata["identifier"]:
            old_versions = package.get("versions", [])

    package = {key: value for key, value in metadata.items() if key != "versions"}
    package["$schema"] = SCHEMA_URL
    package["versions"] = ([entry] + [v for v in old_versions if v.get("version") != version])[:keep]
    write_json(packages_path, {"packages": [package]})

    resources_path = os.path.join(out_dir, "resources.zip")
    build_resources_zip(resources_path, metadata["identifier"], icon)

    repository_path = os.path.join(out_dir, "repository.json")
    previous = read_json(repository_path, {}) or {}
    repository = {
        "$schema": "https://gitlab.com/kicad/code/kicad/-/raw/master/kicad/pcm/schemas/pcm.v1.schema.json#/definitions/Repository",
        "name": f"JLCPCB KiCad Library ({owner})",
        "maintainer": {"name": owner, "contact": {"github": f"https://github.com/{owner}"}},
        "packages": resource_entry(None, f"{raw_base}/packages.json", sha256_file(packages_path), now),
        "resources": resource_entry(
            previous.get("resources"), f"{raw_base}/resources.zip", sha256_file(resources_path), now
        ),
    }
    write_json(repository_path, repository)
    return repository


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--zip", required=True, help="package archive built by libraryCreatorScript.py")
    parser.add_argument("--version", required=True, help="package version, also the release tag")
    parser.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY"), help="owner/name on GitHub")
    parser.add_argument("--branch", default="main", help="branch the pcm/ folder is committed to")
    parser.add_argument("--out", default="pcm")
    parser.add_argument("--keep", type=int, default=KEEP_VERSIONS, help="number of versions to list")
    args = parser.parse_args()
    if not args.repo:
        parser.error("--repo is required outside GitHub Actions")

    update_repository(args.zip, args.version, args.repo, args.out, args.branch, keep=args.keep, url_dir=args.out)
    print(f"KiCad repository: https://raw.githubusercontent.com/{args.repo}/{args.branch}/{args.out}/repository.json")


if __name__ == "__main__":
    main()
