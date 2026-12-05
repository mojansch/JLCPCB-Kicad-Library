# feed.py
"""Helpers for reading the JLCPCB basic/preferred parts feed.

The feed is published daily by https://github.com/CDFER/jlcpcb-parts-database.
In mid 2026 its format changed:

* ``price`` went from a JSON list (``[{"qFrom": 1, "price": 0.0042}, ...]``) to a
  tiered string (``"1-49:0.0887,50-149:0.0707,..."``).
* ``extra`` (``{"attributes": {...}, ...}``) was replaced by a flat ``attributes``
  JSON object.
* Categories were renamed (``Transistors`` -> ``Transistors/Thyristors``, ...).
* Many rows (mostly diodes, TVS and transistors) have an empty ``description``.

Everything here accepts both the old and the new format.
"""

import json
import math
import os
import re

FEED_BASE_URL = "https://cdfer.github.io/jlcpcb-parts-database"
FEED_FILENAME = "jlcpcb-components-basic-preferred.csv"

# A healthy feed has ~1500 rows. Anything far below that means the upstream
# scraper had a bad day and we must not rebuild the libraries from it
# (that is what wiped the libraries on 2026-09-21).
MIN_FEED_ROWS = int(os.environ.get("JLC_MIN_FEED_ROWS", "500"))
REQUIRED_FEED_CATEGORIES = ("Resistors", "Capacitors", "Diodes")


def is_missing(value) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and value.strip() == ""


def text(value, default: str = "") -> str:
    """Return ``value`` as a clean string, or ``default`` when it is empty/NaN."""
    if is_missing(value):
        return default
    return re.sub(r"\s+", " ", str(value)).strip()


def to_int(value, default: int = 0) -> int:
    if is_missing(value):
        return default
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def parse_base_price(value):
    """Return the price of the first quantity tier, or ``None``.

    Accepts the legacy JSON list and the current ``"1-49:0.0887,50-149:..."`` string.
    """
    if is_missing(value):
        return None
    raw = str(value).strip()

    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        parsed = None

    if isinstance(parsed, list):
        if not parsed or not isinstance(parsed[0], dict):
            return None
        try:
            return float(parsed[0].get("price"))
        except (TypeError, ValueError):
            return None
    if isinstance(parsed, (int, float)):
        return float(parsed)

    first_tier = raw.split(",", 1)[0]
    if ":" not in first_tier:
        return None
    try:
        return float(first_tier.rsplit(":", 1)[1])
    except ValueError:
        return None


def parse_attributes(value) -> dict:
    """Return the component attributes as ``{name: value}`` (strings only).

    Accepts the current flat ``attributes`` JSON and the legacy ``extra`` JSON
    (where they live under ``extra["attributes"]``). Placeholder values ("-")
    are dropped.
    """
    if is_missing(value):
        return {}
    if isinstance(value, dict):
        data = value
    else:
        try:
            data = json.loads(str(value))
        except (json.JSONDecodeError, TypeError):
            return {}
    if not isinstance(data, dict):
        return {}
    nested = data.get("attributes")
    attributes = nested if isinstance(nested, dict) else data

    result = {}
    for key, val in attributes.items():
        if not isinstance(key, str) or is_missing(val) or isinstance(val, (dict, list)):
            continue
        val = text(val)
        if val and val != "-":
            result[text(key)] = val
    return result


def row_attributes(row) -> dict:
    """Attributes of a feed row, whichever column the feed uses."""
    for column in ("attributes", "extra"):
        if column in row and not is_missing(row[column]):
            return parse_attributes(row[column])
    return {}


def synthesize_description(attributes: dict, package: str = "", subcategory: str = "", rohs=None) -> str:
    """Rebuild a JLCPCB-style description for rows where the feed has none.

    JLCPCB descriptions are the sorted attribute values followed by the package,
    the subcategory and "ROHS", e.g.
    ``-55℃~+150℃ 1 NPN 160V ... SOT-23 Bipolar (BJT) ROHS``.
    The symbol generators classify parts by keywords in that text, so an empty
    description silently dropped hundreds of diodes and transistors.
    """
    words = sorted(text(v) for v in attributes.values() if text(v))
    words += [w for w in (text(package), text(subcategory)) if w]
    if to_int(rohs, 0) == 1:
        words.append("ROHS")
    return " ".join(words)


def row_description(row, attributes=None) -> str:
    description = text(row.get("description"))
    if description:
        return description
    if attributes is None:
        attributes = row_attributes(row)
    return synthesize_description(
        attributes, text(row.get("package")), text(row.get("subcategory")), row.get("rohs")
    )


def validate_feed(df) -> list:
    """Return a list of reasons why ``df`` must not be used to rebuild the libraries."""
    problems = []
    required_columns = {"lcsc", "category", "subcategory", "package", "joints", "stock", "price"}
    missing_columns = required_columns - set(df.columns)
    if missing_columns:
        problems.append(f"feed is missing columns: {sorted(missing_columns)}")
        return problems
    if "attributes" not in df.columns and "extra" not in df.columns:
        problems.append("feed has neither an 'attributes' nor an 'extra' column")

    if len(df) < MIN_FEED_ROWS:
        problems.append(f"feed has only {len(df)} rows (expected at least {MIN_FEED_ROWS})")

    categories = {text(c) for c in df["category"]}
    for required in REQUIRED_FEED_CATEGORIES:
        if not any(required.casefold() in c.casefold() for c in categories):
            problems.append(f"feed has no '{required}' rows")

    if len(df):
        priced = sum(parse_base_price(p) is not None for p in df["price"])
        if priced < 0.9 * len(df):
            problems.append(f"only {priced} of {len(df)} prices could be parsed - did the price format change?")
    return problems


def escape_sexpr(value) -> str:
    """Escape a value for use inside a quoted KiCad s-expression string."""
    return text(value).replace("\\", "\\\\").replace('"', '\\"')
