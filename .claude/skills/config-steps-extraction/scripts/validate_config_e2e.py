"""
validate_config_e2e.py

End-to-end validation: runs a scraper config against a live product URL using
the *real* PriceCalculator engine, then reports whether the price was extracted.

Structural validation is always run first; the browser scraping step is skipped
if structural errors are found (pass --skip-structural to override).

Requirements:
    Run from the project root with the virtual environment active:
        source .venv/bin/activate
        python .claude/skills/config-steps-extraction/scripts/validate_config_e2e.py ...

Usage:
    python .claude/skills/config-steps-extraction/scripts/validate_config_e2e.py \\
        --config path/to/config.json \\
        --url   "https://example.com/product" \\
        --length    1000 \\
        --width     800  \\
        --thickness 3    \\
        [--quantity 1]                          (default: 1)
        [--country  nl]                         (default: nl)
        [--category square_meter_price]         (default: square_meter_price)
        [--skip-structural]                     skip structural pre-check

The --config file may contain the full outer wrapper produced by the skill:
    { "domain": "...", "config": { "categories": {...} }, ... }
or the inner config directly:
    { "categories": {...}, "domain": "..." }
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

# ---------------------------------------------------------------------------
# Bootstrap: add project root to sys.path so app.* imports work
# ---------------------------------------------------------------------------

_SCRIPT_DIR = Path(__file__).resolve().parent
_PROJECT_ROOT = _SCRIPT_DIR.parents[3]  # scripts/ → config-steps-extraction/ → skills/ → .claude/ → project root
sys.path.insert(0, str(_PROJECT_ROOT))

# ---------------------------------------------------------------------------
# App imports (require activated venv + project root on path)
# ---------------------------------------------------------------------------

try:
    from app.services.price_calculator import PriceCalculator
except ImportError as exc:
    sys.exit(
        f"ERROR: Could not import PriceCalculator — is the virtual environment active "
        f"and are you running from the project root?\n  {exc}"
    )

from validate_config import validate_config, ValidationResult  # same scripts/ directory


# ---------------------------------------------------------------------------
# Thin subclass: injects a raw config dict, skipping the DB load in __init__
# ---------------------------------------------------------------------------

class _ValidationCalculator(PriceCalculator):
    """
    PriceCalculator subclass for validation purposes.

    Bypasses the database config-load in __init__ and uses the supplied raw
    config dict instead.  Country configs are still fetched from the database
    (the DB must be reachable) so that VAT / currency logic is identical to
    production.
    """

    def __init__(self, raw_inner_config: dict, url: str) -> None:
        # Do NOT call super().__init__() — that would attempt a DB connection.
        self.configs = {}
        domain = self._normalize_domain(url)
        self.configs[domain] = raw_inner_config

    def _load_configs(self) -> None:
        """Intentionally a no-op: configs are injected in __init__."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _extract_inner_config(data: dict) -> dict:
    """Return the inner config dict regardless of whether it is wrapped."""
    if "config" in data and isinstance(data["config"], dict):
        return data["config"]
    return data


def _build_dimensions(args: argparse.Namespace) -> dict:
    return {
        "thickness": args.thickness,
        "length": args.length,
        "width": args.width,
        "quantity": args.quantity,
    }


def _print_section(title: str) -> None:
    print(f"\n{'─' * 60}")
    print(f"  {title}")
    print(f"{'─' * 60}")


# ---------------------------------------------------------------------------
# Main validation logic
# ---------------------------------------------------------------------------

async def run_e2e(args: argparse.Namespace, raw_data: dict) -> int:
    """
    1. Structural validation
    2. Live browser run via PriceCalculator
    Returns an exit code (0 = success, 1 = failure).
    """
    exit_code = 0

    # ------------------------------------------------------------------ #
    # 1. Structural validation                                             #
    # ------------------------------------------------------------------ #
    _print_section("Step 1 / 2 — Structural validation")

    struct_result: ValidationResult = validate_config(raw_data)

    if struct_result.warnings:
        print(f"  {len(struct_result.warnings)} warning(s):")
        for w in struct_result.warnings:
            print(w)

    if struct_result.is_valid:
        print("  Structural check PASSED.")
    else:
        print(f"  Structural check FAILED — {len(struct_result.errors)} error(s):")
        for e in struct_result.errors:
            print(e)
        if not args.skip_structural:
            print("\n  Skipping browser run due to structural errors.")
            print("  (Pass --skip-structural to run the browser step anyway.)")
            return 1
        print("\n  --skip-structural is set; continuing to browser run anyway.")

    # ------------------------------------------------------------------ #
    # 2. Live browser run                                                  #
    # ------------------------------------------------------------------ #
    _print_section("Step 2 / 2 — Live browser run")

    inner_config = _extract_inner_config(raw_data)
    dimensions = _build_dimensions(args)

    print(f"  URL      : {args.url}")
    print(f"  Category : {args.category}")
    print(f"  Country  : {args.country}")
    print(f"  Dims     : length={args.length} mm  width={args.width} mm  "
          f"thickness={args.thickness} mm  qty={args.quantity}")
    print()

    calculator = _ValidationCalculator(inner_config, args.url)

    try:
        price_excl, price_incl = await calculator.calculate_price(
            args.url,
            dimensions,
            country=args.country,
            category=args.category,
        )
    except Exception as exc:
        print(f"  FAILED — {type(exc).__name__}: {exc}")
        return 1

    if price_excl == 0.0 and price_incl == 0.0:
        print("  FAILED — Both prices returned as 0.00 (price not found or extraction error).")
        return 1

    print(f"  Price excl. VAT : {price_excl:.2f}")
    print(f"  Price incl. VAT : {price_incl:.2f}")
    print("\n  Browser run PASSED.")

    return exit_code


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="End-to-end validation of a scraper config against a live URL.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    p.add_argument("--config", required=True, metavar="FILE",
                   help="Path to the config JSON file")
    p.add_argument("--url", required=True, metavar="URL",
                   help="Product URL to scrape")
    p.add_argument("--length", required=True, type=float, metavar="MM",
                   help="Length in millimeters")
    p.add_argument("--width", required=True, type=float, metavar="MM",
                   help="Width in millimeters")
    p.add_argument("--thickness", required=True, type=float, metavar="MM",
                   help="Thickness in millimeters")
    p.add_argument("--quantity", type=int, default=1, metavar="N",
                   help="Quantity (default: 1)")
    p.add_argument("--country", default="nl", metavar="CODE",
                   help="Country code for VAT lookup (default: nl)")
    p.add_argument("--category", default="square_meter_price",
                   choices=["square_meter_price", "shipping"],
                   help="Config category to run (default: square_meter_price)")
    p.add_argument("--skip-structural", action="store_true",
                   help="Run browser step even if structural validation fails")
    return p


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()

    # Load config file
    try:
        with open(args.config) as fh:
            raw_data = json.load(fh)
    except FileNotFoundError:
        sys.exit(f"ERROR: Config file not found: {args.config}")
    except json.JSONDecodeError as exc:
        sys.exit(f"ERROR: Invalid JSON in {args.config}: {exc}")

    exit_code = asyncio.run(run_e2e(args, raw_data))
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
