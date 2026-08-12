"""Regenerate the CLI portfolio capture from the deterministic demo dataset."""

from pathlib import Path

from rich.console import Console

from caffeine_scout.config import load_config
from caffeine_scout.demo import build_demo_dashboard_data
from caffeine_scout.presentation import print_scan


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    output_path = root / "assets" / "cli-demo.svg"
    data = build_demo_dashboard_data(load_config(root / "config.example.yaml"))
    console = Console(record=True, width=150, color_system="truecolor")
    print_scan(data.scan_result, console)
    console.save_svg(
        str(output_path),
        title="Caffeine Scout deterministic demo scan",
        clear=False,
    )
    clean_svg = "\n".join(line.rstrip() for line in output_path.read_text().splitlines())
    output_path.write_text(clean_svg + "\n")


if __name__ == "__main__":
    main()
