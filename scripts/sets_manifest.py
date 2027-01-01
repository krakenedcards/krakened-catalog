"""Manifest, index and release notes of a custom sets publication (T-273, workflow sets.yml).

sets_manifest.py <source dir> <new output dir> <version>   copies the archives, writes manifest.json
sets_manifest.py --index <manifest.json> <index file>      writes the index entry
sets_manifest.py --notes <manifest.json>                   prints one line per set

The application checks the result again (`catalog-sign verify-sets`, same code).
"""

import hashlib
import json
import shutil
import sys
import tarfile
from pathlib import Path

KIND = "custom_sets"
FIELDS = {"id", "game", "name", "author", "terms"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def card_count(archive: Path, game: str, name: str) -> int:
    """Number of cards, after checking that the archive holds only cards of this set."""
    with tarfile.open(archive) as tar:
        manifest = json.load(tar.extractfile("manifest.json"))
        if manifest["decks"]:
            sys.exit(f"{archive.name}: a set must not contain decks")
        for member in tar.getnames():
            if member != "manifest.json" and not member.startswith(("custom-cards/", "custom-art/")):
                sys.exit(f"{archive.name}: unexpected entry {member}")
        for entry in manifest["custom_cards"]:
            card = json.load(tar.extractfile(entry["file"]))
            if card["game"] != game or (card.get("set") or {}).get("name") != name:
                sys.exit(f"{archive.name}: {entry['card_id']} is not a card of {name}")
    return len(manifest["custom_cards"])


def build(source: Path, out: Path, version: str) -> None:
    out.mkdir(parents=True)
    sets = []
    for item in json.loads((source / "sets.json").read_text(encoding="utf-8")):
        if set(item) != FIELDS:
            sys.exit(f"sets.json: expected fields {sorted(FIELDS)}, got {sorted(item)}")
        path = f"{item['id']}.krakened"
        archive = source / path
        sets.append({
            **item,
            "cards": card_count(archive, item["game"], item["name"]),
            "path": path,
            "bytes": archive.stat().st_size,
            "sha256": sha256(archive),
        })
        shutil.copyfile(archive, out / path)
    manifest = {"format_version": 1, "kind": KIND, "version": version, "sets": sets}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def index(manifest: Path, out: Path) -> None:
    version = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    entry = {"format": 1, "kind": KIND, "release_tag": version, "manifest_sha256": sha256(manifest)}
    out.write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")


def notes(manifest: Path) -> None:
    for s in json.loads(manifest.read_text(encoding="utf-8"))["sets"]:
        print(f"- **{s['name']}** ({s['game']}, {s['cards']} cards), by {s['author']}. {s['terms']}")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["--index", manifest, out]:
            index(Path(manifest), Path(out))
        case ["--notes", manifest]:
            notes(Path(manifest))
        case [source, out, version]:
            build(Path(source), Path(out), version)
        case _:
            sys.exit(__doc__)
