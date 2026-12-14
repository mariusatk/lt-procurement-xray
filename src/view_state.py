"""Share links: which view settings go into the address (query parameters) and how they are read back safely.

Pure Python (no Streamlit), so it can be tested. Rules:
- only a few coarse settings are ever put in an address: the year and a page's main filters (CPV division,
  procurement method, main category, comparison mode, 'include direct awards'). Never a buyer, a tender id, a name,
  free text or anything personal;
- every value read from an address is checked against a list of allowed values; anything else is ignored, so a
  broken or invented link falls back to the defaults and can never break the app or inject text.
"""
from dataclasses import dataclass
from typing import Callable, Mapping

MAX_LIST_ITEMS = 12       # a list parameter keeps at most this many values
MAX_VALUE_LENGTH = 24     # a single value longer than this is ignored


@dataclass(frozen=True)
class Param:
    name: str                  # the name in the address, e.g. "year"
    state_key: str             # the st.session_state key it controls, e.g. "year"
    kind: str                  # "choice" (one value), "bool" ("1" / "0") or "list" (comma separated)
    cast: Callable = str       # how a checked text value becomes the stored value (int for the year)


def parse_params(raw: Mapping[str, str], specs: list[Param], allowed: Mapping[str, set]) -> dict:
    """{state_key: value} for the parameters in `raw` that are valid. Invalid or unknown ones are left out."""
    result = {}
    for spec in specs:
        text = raw.get(spec.name)
        if not isinstance(text, str) or not text or len(text) > MAX_VALUE_LENGTH * MAX_LIST_ITEMS:
            continue
        options = allowed.get(spec.name, set())
        if spec.kind == "choice":
            if len(text) <= MAX_VALUE_LENGTH and text in options:
                result[spec.state_key] = spec.cast(text)
        elif spec.kind == "bool":
            if text in ("0", "1"):
                result[spec.state_key] = text == "1"
        elif spec.kind == "list":
            values = [v for v in text.split(",")[:MAX_LIST_ITEMS] if len(v) <= MAX_VALUE_LENGTH and v in options]
            if values:
                result[spec.state_key] = [spec.cast(v) for v in values]
    return result


def build_params(state: Mapping, specs: list[Param], allowed: Mapping[str, set]) -> dict[str, str]:
    """The address parameters that describe the current view (only valid, non-empty settings)."""
    params = {}
    for spec in specs:
        value = state.get(spec.state_key)
        if value is None:
            continue
        options = allowed.get(spec.name, set())
        if spec.kind == "choice" and str(value) in options:
            params[spec.name] = str(value)
        elif spec.kind == "bool" and value is True:
            params[spec.name] = "1"
        elif spec.kind == "list":
            values = [str(v) for v in value if str(v) in options][:MAX_LIST_ITEMS]
            if values:
                params[spec.name] = ",".join(values)
    return params
