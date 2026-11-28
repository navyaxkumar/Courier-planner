"""Run the real commands and save their console output as PNG images.

The images in docs/screenshots/ are rendered from captured program output,
so they can be regenerated at any time:   python scripts/capture_outputs.py
"""
import re
import subprocess
import sys
from pathlib import Path

from matplotlib import get_data_path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
FONT = Path(get_data_path()) / "fonts" / "ttf" / "DejaVuSansMono.ttf"


def run(*args: str) -> str:
    result = subprocess.run([sys.executable, *args], cwd=ROOT, check=True, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return result.stdout.rstrip()


def render(name: str, command: str, body: str) -> None:
    font = ImageFont.truetype(str(FONT), 22)
    lines = [f"$ {command}", "", *body.splitlines()]
    width = int(max(font.getlength(line) for line in lines)) + 48
    image = Image.new("RGB", (width, 30 * len(lines) + 40), (22, 24, 29))
    draw = ImageDraw.Draw(image)
    for i, line in enumerate(lines):
        draw.text((24, 20 + 30 * i), line, font=font,
                  fill=(125, 211, 160) if i == 0 else (226, 228, 233))
    image.save(OUT / f"{name}.png", optimize=True)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    command = "python -m courier plan --data data/small --capacity 15 --out outputs/small"
    text = run(*command.split()[1:])
    sections = {int(m.group(1)): m.group(0).rstrip() for m in
                re.finditer(r"^\[(\d)\].*?(?=^\[\d\]|^Saved|\Z)", text, re.M | re.S)}
    priority_and_selection = sections[2].split("\n\nDP table:\n")
    render("01_priority_order", command, sections[1])
    render("02_selection", command, priority_and_selection[0])
    render("03_dp_table", command, priority_and_selection[1])
    render("04_shortest_paths", command, sections[3])
    render("05_route", command, sections[4])
    render("06_packing_plan", command, sections[5])
    render("07_path_query", "python -m courier path D J", run("-m", "courier", "path", "D", "J"))
    render("08_unit_tests", "python -m unittest -v",
           run("-m", "unittest", "-v").replace("tests.test_courier.", ""))
    print(f"screenshots written to {OUT}")


if __name__ == "__main__":
    main()
