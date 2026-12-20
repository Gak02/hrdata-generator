"""Match today's bilingual draft to the selected intent and verify both downloads."""

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from hr_generator.presets import preset_config
from hr_generator.results import download, generate_result
from web import opportunities
from web.guides import JST, SETTINGS
from web.search_guides import load_story, stories


def prepare(path: Path, rows: list[dict], today) -> Path:
    """Add a new file only. Committing, pushing and deploying are separate steps."""
    return prepare_selected(path, opportunities.select_intent(rows), today)


def prepare_selected(path: Path, winner: str, today) -> Path:
    """The cloud writer receives only the winning ID from the read-only job."""
    if winner in ("no_data", "no_candidate") or path.stem != winner:
        raise ValueError("No eligible matching topic")
    if any(
        item.published.isocalendar()[:2] == today.isocalendar()[:2]
        for item in stories().values()
    ):
        raise ValueError("An exercise has already been selected this week")
    original = path.read_bytes()
    story = load_story(path)
    if story.published != today:
        raise ValueError("Use today's publication date in Japan")
    with TemporaryDirectory() as temp:
        for language in ("Japanese", "English"):
            cfg = preset_config(story.guide.scenario, language, **SETTINGS)
            result = generate_result(cfg)
            (kind,) = story.guide.formats
            name, _, data = download(result, kind)
            file = Path(temp) / name
            file.write_bytes(data)
            story.check(language, {kind: file})
    if original != path.read_bytes():
        raise ValueError("The draft changed during validation")
    folder = opportunities.EDITORIAL
    if folder.is_symlink():
        raise ValueError("Expected a local article directory")
    folder.mkdir(exist_ok=True)
    target = folder / path.name
    with target.open("xb") as stream:
        stream.write(original)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path)
    args = parser.parse_args()
    try:
        rows = json.load(sys.stdin, object_pairs_hook=opportunities.unique_fields)
        print(prepare(args.draft, rows, datetime.now(JST).date()))
    except (ValueError, TypeError, OSError, RecursionError):
        parser.exit(2, "Draft validation failed. Do not publish.\n")


if __name__ == "__main__":
    main()
