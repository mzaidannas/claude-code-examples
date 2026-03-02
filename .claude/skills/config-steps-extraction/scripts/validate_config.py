"""
validate_config.py

Validates a scraper configuration JSON against the same rules enforced by
price_calculator.py at runtime.  Run standalone or import validate_config().

Usage:
    python validate_config.py <config.json>
    python validate_config.py              # reads JSON from stdin
    cat config.json | python validate_config.py

Discrepancies between SKILL.md and the real engine (as of current codebase):
  - SKILL.md calls the JS-execution step "modify",
    but price_calculator.py only recognises "modify_element".
  - SKILL.md lists "longest" as a wait duration,
    but price_calculator.py only maps "short"/"default"/"long"/"longer";
    any other value silently falls back to 1.0 s.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from typing import Any


# ---------------------------------------------------------------------------
# Constants — kept in sync with price_calculator.py
# ---------------------------------------------------------------------------

VALID_STEP_TYPES: set[str] = {
    "select",
    "input",
    "click",
    "wait",
    "blur",
    "modify_element",
    "read_price",
    "navigate",
    "reload",
    "captcha",
    "decide_config",
}

# price_calculator._handle_wait: short=0.5, default=1.0, long=1.5, longer=3.0
VALID_WAIT_DURATIONS: set[str] = {"short", "default", "long", "longer"}

# price_calculator._convert_value: "mm" (no-op) or "cm" (/10)
VALID_UNITS: set[str] = {"mm", "cm", ""}

VALID_CAPTCHA_SOLVING_METHODS: set[str] = {"Manual", "External Service (2Captcha)"}
VALID_CAPTCHA_TYPES: set[str] = {"checkbox", "recaptcha_v2"}

# Typo / near-miss hints surfaced as warnings rather than errors
_STEP_TYPE_SUGGESTIONS: dict[str, str] = {
    "modify": "modify_element",   # SKILL.md uses wrong name
}
_DURATION_SUGGESTIONS: dict[str, str] = {
    "longest": "longer",          # SKILL.md lists "longest" which is unknown to engine
}


# ---------------------------------------------------------------------------
# Result containers
# ---------------------------------------------------------------------------

@dataclass
class Issue:
    path: str
    message: str
    level: str = "ERROR"   # "ERROR" | "WARNING"

    def __str__(self) -> str:
        return f"  {self.level} [{self.path}] {self.message}"


@dataclass
class ValidationResult:
    issues: list[Issue] = field(default_factory=list)

    @property
    def errors(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "ERROR"]

    @property
    def warnings(self) -> list[Issue]:
        return [i for i in self.issues if i.level == "WARNING"]

    @property
    def is_valid(self) -> bool:
        return len(self.errors) == 0

    def error(self, path: str, message: str) -> None:
        self.issues.append(Issue(path=path, message=message, level="ERROR"))

    def warn(self, path: str, message: str) -> None:
        self.issues.append(Issue(path=path, message=message, level="WARNING"))


# ---------------------------------------------------------------------------
# Per-step validation — mirrors _process_step() dispatch in price_calculator
# ---------------------------------------------------------------------------

def _validate_step(step: Any, category: str, idx: int, result: ValidationResult) -> None:
    path = f"categories.{category}.steps[{idx}]"

    if not isinstance(step, dict):
        result.error(path, "Step must be a JSON object")
        return

    step_type = step.get("type")

    if step_type is None:
        result.error(path, 'Missing required field "type"')
        return

    # Near-miss hint before the unknown-type error
    if step_type in _STEP_TYPE_SUGGESTIONS:
        suggestion = _STEP_TYPE_SUGGESTIONS[step_type]
        result.warn(
            path,
            f'Step type "{step_type}" is not recognised by the engine — '
            f'did you mean "{suggestion}"?',
        )
        return  # No point continuing; the engine would raise ValueError

    if step_type not in VALID_STEP_TYPES:
        result.error(
            path,
            f'Unknown step type "{step_type}". '
            f'Valid types: {sorted(VALID_STEP_TYPES)}',
        )
        return

    # ---- type-specific field checks ----------------------------------------

    if step_type == "select":
        has_value = "value" in step
        has_index = bool(step.get("use_index")) and "option_index" in step
        if not has_value and not has_index:
            result.error(
                path,
                '"select" requires "value" OR both "use_index" + "option_index"',
            )
        if "selector" not in step and "select_element" not in step:
            result.error(path, '"select" requires "selector" or "select_element"')
        _check_unit(step, path, result)

    elif step_type == "input":
        if "selector" not in step:
            result.error(path, '"input" requires "selector"')
        _check_unit(step, path, result)

    elif step_type == "click":
        if "selector" not in step:
            result.error(path, '"click" requires "selector"')

    elif step_type == "wait":
        duration = step.get("duration")
        if duration is not None:
            if duration in _DURATION_SUGGESTIONS:
                result.warn(
                    path,
                    f'"duration" value "{duration}" is not recognised by the engine '
                    f'and will silently default to 1.0 s — '
                    f'did you mean "{_DURATION_SUGGESTIONS[duration]}"?',
                )
            elif duration not in VALID_WAIT_DURATIONS:
                result.warn(
                    path,
                    f'"duration" value "{duration}" is not in '
                    f'{sorted(VALID_WAIT_DURATIONS)} and will silently default to 1.0 s',
                )

    elif step_type == "blur":
        pass  # selector is optional

    elif step_type == "modify_element":
        if "selector" not in step:
            result.error(path, '"modify_element" requires "selector"')
        _check_unit(step, path, result)

    elif step_type == "read_price":
        if "selector" not in step:
            result.error(path, '"read_price" requires "selector"')
        includes_vat = step.get("includes_vat")
        if includes_vat is not None and not isinstance(includes_vat, bool):
            result.error(path, '"includes_vat" must be a boolean (true / false)')

    elif step_type == "navigate":
        if "url" not in step:
            result.error(path, '"navigate" requires "url"')

    elif step_type == "reload":
        pass  # no required fields beyond "type"

    elif step_type == "captcha":
        solving_method = step.get("solving_method", "Manual")
        if solving_method not in VALID_CAPTCHA_SOLVING_METHODS:
            result.error(
                path,
                f'"solving_method" must be one of '
                f'{sorted(VALID_CAPTCHA_SOLVING_METHODS)}, got "{solving_method}"',
            )
        captcha_type = step.get("captcha_type", "checkbox")
        if captcha_type not in VALID_CAPTCHA_TYPES:
            result.error(
                path,
                f'"captcha_type" must be one of '
                f'{sorted(VALID_CAPTCHA_TYPES)}, got "{captcha_type}"',
            )

    elif step_type == "decide_config":
        if "selector" not in step:
            result.error(path, '"decide_config" requires "selector"')


def _check_unit(step: dict, path: str, result: ValidationResult) -> None:
    unit = step.get("unit")
    if unit is not None and unit not in VALID_UNITS:
        result.error(
            path,
            f'"unit" must be "mm", "cm", or "" (empty string), got "{unit}"',
        )


# ---------------------------------------------------------------------------
# Top-level config validation
# ---------------------------------------------------------------------------

def validate_config(config: Any) -> ValidationResult:
    """
    Validate a domain config dict.

    Accepts both the outer wrapper shape produced by the skill:
        { "domain": "...", "config": { "categories": {...} }, ... }
    and the inner shape directly:
        { "categories": {...}, "domain": "..." }
    """
    result = ValidationResult()

    if not isinstance(config, dict):
        result.error("root", "Config must be a JSON object")
        return result

    # Unwrap outer wrapper if present
    if "config" in config and isinstance(config["config"], dict):
        inner = config["config"]
    else:
        inner = config

    # categories
    if "categories" not in inner:
        result.error("config", 'Missing required field "categories"')
        return result

    categories = inner["categories"]
    if not isinstance(categories, dict):
        result.error("config.categories", '"categories" must be a JSON object')
        return result

    if not categories:
        result.error("config.categories", '"categories" must contain at least one entry')
        return result

    for cat_name, cat_body in categories.items():
        cat_path = f"categories.{cat_name}"

        if not isinstance(cat_body, dict):
            result.error(cat_path, "Category must be a JSON object")
            continue

        if "steps" not in cat_body:
            result.error(cat_path, 'Category missing required "steps" array')
            continue

        steps = cat_body["steps"]
        if not isinstance(steps, list):
            result.error(f"{cat_path}.steps", '"steps" must be an array')
            continue

        if not steps:
            result.warn(f"{cat_path}.steps", '"steps" array is empty')
            continue

        for i, step in enumerate(steps):
            _validate_step(step, cat_name, i, result)

    return result


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main() -> None:
    if len(sys.argv) > 1:
        path = sys.argv[1]
        try:
            with open(path) as fh:
                data = json.load(fh)
        except FileNotFoundError:
            print(f"ERROR: File not found: {path}", file=sys.stderr)
            sys.exit(1)
        except json.JSONDecodeError as exc:
            print(f"ERROR: Invalid JSON in {path}: {exc}", file=sys.stderr)
            sys.exit(1)
    else:
        try:
            data = json.load(sys.stdin)
        except json.JSONDecodeError as exc:
            print(f"ERROR: Invalid JSON on stdin: {exc}", file=sys.stderr)
            sys.exit(1)

    result = validate_config(data)

    if result.warnings:
        print(f"{len(result.warnings)} warning(s):")
        for w in result.warnings:
            print(w)

    if result.is_valid:
        print("Config is VALID." + (" (with warnings)" if result.warnings else ""))
        sys.exit(0)
    else:
        print(f"Config is INVALID — {len(result.errors)} error(s):")
        for e in result.errors:
            print(e)
        sys.exit(1)


if __name__ == "__main__":
    main()
