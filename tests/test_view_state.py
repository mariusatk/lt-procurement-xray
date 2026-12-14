"""Tests for share links (src/view_state.py): valid links are read back, broken ones fall back safely."""
import view_state as vs

SPECS = [vs.Param("year", "year", "choice", int), vs.Param("division", "f_division", "list"),
         vs.Param("direct", "cmp_direct", "bool"), vs.Param("mode", "vd_mode", "choice")]
ALLOWED = {"year": {"2020", "2021", "2022", "2023", "2024"}, "division": {"33", "45", "72"},
           "mode": {"within", "between"}}


def test_valid_parameters_become_state_values():
    raw = {"year": "2022", "division": "33,72", "direct": "1", "mode": "between"}
    assert vs.parse_params(raw, SPECS, ALLOWED) == {"year": 2022, "f_division": ["33", "72"], "cmp_direct": True,
                                                    "vd_mode": "between"}


def test_invalid_values_are_ignored_not_repaired():
    raw = {"year": "1999", "division": "33,999,<script>", "direct": "yes", "mode": "../../etc"}
    assert vs.parse_params(raw, SPECS, ALLOWED) == {"f_division": ["33"]}        # only the valid division survives


def test_unknown_parameters_and_empty_values_are_ignored():
    assert vs.parse_params({"buyer": "Some Name", "year": ""}, SPECS, ALLOWED) == {}


def test_very_long_or_huge_input_is_ignored():
    assert vs.parse_params({"year": "2023" * 50, "division": "33," * 500}, SPECS, ALLOWED) == {}


def test_list_is_limited_in_length():
    allowed = {"division": {str(n) for n in range(100)}}
    raw = {"division": ",".join(str(n) for n in range(50))}
    result = vs.parse_params(raw, [vs.Param("division", "f", "list")], allowed)
    assert len(result["f"]) == vs.MAX_LIST_ITEMS


def test_build_params_describes_the_view_and_skips_defaults_and_invalid_state():
    state = {"year": 2023, "f_division": ["33", "xx"], "cmp_direct": False, "vd_mode": "within", "buyer_choice": "Name"}
    assert vs.build_params(state, SPECS, ALLOWED) == {"year": "2023", "division": "33", "mode": "within"}
    assert vs.build_params({**state, "cmp_direct": True}, SPECS, ALLOWED)["direct"] == "1"


def test_build_then_parse_round_trip():
    state = {"year": 2021, "f_division": ["45", "72"], "cmp_direct": True, "vd_mode": "within"}
    params = vs.build_params(state, SPECS, ALLOWED)
    assert vs.parse_params(params, SPECS, ALLOWED) == state


def test_nothing_personal_can_be_built_into_an_address():
    state = {"year": 2023, "buyer_choice": "Vilniaus universitetas", "glossary_focus": "cpv"}
    assert vs.build_params(state, SPECS, ALLOWED) == {"year": "2023"}              # only the listed settings are ever used
