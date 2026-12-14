"""Tests for the buyer-name screen (invented example names only; no real buyer data)."""
import pytest

from check_buyers_gdpr import classify


@pytest.mark.parametrize("name", [
    "Jonas Petraitis", "JONAS PETRAITIS", "J. Petraitis", "Petraitis Jonas Antanas", "Abromavičius Jonas",
    "Ona Kazlauskienė-Jonaitė"])
def test_name_like_is_a_candidate(name):
    assert classify(name) == ("candidate", "name-like")


@pytest.mark.parametrize("name", [
    "Jonas Petraitis IĮ", "Individuali veikla Jonas Petraitis", "Ūkininko Petro Jonaičio ūkis", "Advokatas Jonas Petraitis",
    "Jonas Petraitis, verslo liudijimas Nr. 12"])
def test_person_marker_is_a_candidate(name):
    assert classify(name) == ("candidate", "marker")


@pytest.mark.parametrize("name", [
    "Vilniaus universitetas", "UAB Statyba", "VšĮ Jonavos ligoninė", "Kauno Juozo Gruodžio konservatorija",
    "Lietuvos kariuomenė", "AB Lietuvos paštas", "Birštono savivaldybės administracija"])
def test_organisations_are_not_candidates(name):
    assert classify(name)[0] != "candidate"


def test_short_legal_form_is_matched_as_a_whole_word_only():
    assert classify("Abromavičius Jonas")[0] == "candidate"       # "ab" inside a surname is not a legal form
    assert classify("Jonas Petraitis AB")[0] == "organisation"


def test_known_misses_are_documented_here():
    """The screen is not proof. These natural-person-like names are NOT caught (see the docstring of the script)."""
    assert classify("Gydytojo Jono Petraičio šeimos centras")[0] == "organisation"   # contains an organisation word
    assert classify("Petraitis, Jonas")[0] == "unclassified"                          # a comma is not allowed in a name
    assert classify("Kirpykla Aušra")[0] == "unclassified" or classify("Kirpykla Aušra") == ("candidate", "name-like")
    assert classify("Jonas")[0] == "unclassified"                                     # one word only
