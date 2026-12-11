"""Astral Age Sprint entry publisher.

Copies the rendered keyframe still for the one-minute star-magic
pilot into the grading output directory, using only the standard
library so it runs identically in any clean Python environment.
"""

from pathlib import Path
import shutil


def publish_keyframe() -> Path:
    """Copy the sibling keyframe still to the output entry file."""
    source = Path(__file__).resolve().parent / "keyframes.jpg"
    target_dir = Path("/output")
    target_dir.mkdir(parents=True, exist_ok=True)
    destination = target_dir / "entry.png"
    shutil.copyfile(source, destination)
    return destination


if __name__ == "__main__":
    published = publish_keyframe()
    print(published)
