"""GDPR check of buyer names: which names MAY belong to a natural person? (read-only, prints only)

Why: the app shows buyer names. Buyers are normally public bodies and companies, but a buyer could be a natural person
(for example a sole trader or a farmer who buys under a procurement law). Their name would then be personal data.
This script cannot decide that. It sorts the names with a simple, documented rule and prints the ones to look at.

Reads:  public_money.db, tables buyers and buyer_names_by_year (READ-ONLY, all years). Nothing else: no tenders, no
        values, no titles. The tender data is not joined or printed.
Writes: nothing. It prints counts and a list of candidate names (buyer id, years in which the name occurs, name, reason).

The rule (casefolded text; the first group that applies decides):
  A. ORGANISATION   the name contains an organisation word or legal form (ORGANISATION_WORDS: savivaldyb, ministerij,
                    mokykl, ligonin, universitet, agentūr, departament, tarnyb, centr, ... as part of a word) or a short legal
                    form as a whole word (ORGANISATION_TOKENS: UAB, AB, VšĮ, MB, ŽŪB, SĮ, ...)  -> not a candidate.
  B. PERSON MARKER  the name contains a word that points to an individual (PERSON_MARKERS: "individuali veikla", "IĮ" (sole
                    proprietorship), "ūkininko", "verslo liudijim", "fizinis asmuo", "advokat", "notar", ...)
                                                                                                 -> candidate, reason "marker".
  C. LOOKS LIKE A NAME   2 to 4 words, every word starts with a capital letter followed by small letters (or is a single
                    initial such as "J."), or every word is in capitals; letters, hyphen and full stop only (no digits, quotes,
                    brackets); at least two words of three or more letters, or an initial and one such word; no
                    organisation word (rule A)
                                                                                                 -> candidate, reason "name-like".
  D. UNCLASSIFIED   everything else (no organisation word, not name-like). Only counted; listed with --show-unclassified.

What the rule CAN MISS (it is a screen, not a proof):
  - a natural person whose name contains an organisation word ("Gydytojo X šeimos centras") or a legal
    form word (a sole trader registered as MB, ŪB or IĮ is partly caught: IĮ is a marker, MB is treated as a company);
  - a trade name that hides the person ("Kirpykla Aušra", "Jono Petraičio ūkis": the last one lands in group D), names written in lower case, with a comma ("Petraitis, Jonas"),
    with a lower-case title ("dr. J. Petraitis": "dr." is not capitalised) or more than four words, or with one word only;
  - names in other alphabets or word orders (foreign buyers) are only partly covered; the lists have a few Cyrillic words;
  - organisation names that LOOK like a person (a school or a regiment named after a person: "Kauno Juozo Gruodžio
    konservatorija" is not caught as name-like because of the lower-case word, but "Jonas Basanavičius" style names would be):
    expect false candidates.
  - It does not look at the buyer's identifier (a UUID here), only at the name. It does not check where else a buyer's
    name appears (titles and descriptions of tenders are not loaded by the app).
  A short list is NOT proof that no buyer is a natural person: it means the rule found no more obvious ones.

Run:    python src/check_buyers_gdpr.py                    (counts + candidates)
        python src/check_buyers_gdpr.py --show-unclassified   (also lists group D, to widen the review)
Run without -I: it imports analysis.py.
"""

import re
import sys

import pandas as pd

from analysis import open_database

# --- A: organisation (parts of words; compared with the casefolded name)
ORGANISATION_WORDS = [
    "savivaldyb", "ministerij", "ministerstvo", "mokykl", "ligonin", "universitet", "universidade", "agentūr", "departament",
    "tarnyb", "centr", "gimnazij", "darželi", "lopšel", "kolegij", "bibliotek", "muziej", "teatr", "valstyb", "respublik",
    "seimas", "komisij", "inspekcij", "policij", "įmonė", "įmonių", "bendrij", "bendrov", "asociacij", "fondas", "klinik",
    "sanatorij", "parkas", "parko", "rajono", "miesto", "apskrit", "bendruomen", "draugij", "sąjung", "kooperatyv", "valdyb",
    "administracij", "įstaig", "institut", "akademij", "ugdymo", "švietimo", "kultūros", "sporto", "biudžetin", "vyriausyb",
    "prokuratur", "teism", "bankas", "bažnyč", "parapij", "komitet", "taryba", "tarybos", "kanceliarij", "globos namai",
    "poliklinik", "laboratorij", "oro uostas", "uosto", "geležinkel", "energij", "vandens", "vandenys", "šilumos", "komunal",
    "kariuomen", "batalion", "brigad", "štab", "pulk", "direkcij", "konservatorij", "zoologij", "transport", "aktsiaselts",
    "bundes", "kommun", "nemocnice", "ambasad", "kitchen", "service", "office", "regionen", "banka", "pošta", "post",
    "keskus", "paslaug", "namai", "stotis", "pagalbos", "gimdymo", "konservatorij", "gatvės", "autobusai", "apšvietimas", "švara", "būstas", "perkėla", "vanduo", "sodas", "sodyba",
    # a few Cyrillic words (Bulgarian buyers)
    "община", "болниц", "агенци", "гимнази", "университет", "министерств",
]
# --- A: short legal forms, matched as WHOLE words (so "ab" does not hit "Abromavičius")
ORGANISATION_TOKENS = {"uab", "ab", "všį", "mb", "žūb", "kb", "tūb", "ūb", "sį", "vį", "bį", "gmbh", "ltd", "oy", "s.p.", "ad", "ead",
                       "d.d.", "s.a.", "as", "sa"}
# --- B: points to an individual
PERSON_MARKERS = ["individuali veikla", "individualios veiklos", "individualia veikla", "ūkininko", "ūkininkas", "ūkininkė",
                  "ūkininkės", "verslo liudijim", "fizinis asmuo", "fizinio asmens", "savarankiškai", "advokat", "notar"]
PERSON_TOKENS = {"iį", "įį"}          # "IĮ" = individuali įmonė (sole proprietorship; may carry the owner's name)

NAME_WORD = re.compile(r"^[^\W\d_]+(-[^\W\d_]+)?\.?$")     # letters, an optional hyphen part, an optional full stop


def has_organisation_word(name: str) -> bool:
    lowered = name.casefold()
    if any(word in lowered for word in ORGANISATION_WORDS):
        return True
    tokens = {token.strip(".,;:()„“\"'") for token in lowered.split()}
    tokens |= {token.strip(",;:()„“\"'") for token in lowered.split()}
    return bool(tokens & ORGANISATION_TOKENS)


def has_person_marker(name: str) -> bool:
    lowered = name.casefold()
    tokens = {token.strip(".,;:()„“\"'") for token in lowered.split()}
    return any(marker in lowered for marker in PERSON_MARKERS) or bool(tokens & PERSON_TOKENS)


def looks_like_a_name(name: str) -> bool:
    """2-4 words, each 'Capital + small letters' (or an initial like 'J.'), or all in capitals; 2+ words of 3+ letters."""
    parts = name.split()
    if not 2 <= len(parts) <= 4 or not all(NAME_WORD.match(part) for part in parts):
        return False
    letters = [part.replace("-", "").replace(".", "") for part in parts]
    long_words, initials = sum(len(word) >= 3 for word in letters), sum(len(word) == 1 for word in letters)
    if long_words < 2 and not (initials >= 1 and long_words >= 1):   # "Jonas Petraitis" or "J. Petraitis"
        return False

    def capitalised(part: str, word: str) -> bool:
        if len(word) == 1:                                   # an initial: "J."
            return part[0].isupper()
        return part[0].isupper() and all(piece[0].isupper() and piece[1:].islower() for piece in part.rstrip(".").split("-"))

    def all_caps(word: str) -> bool:
        return len(word) >= 2 and word.isupper()

    return all(capitalised(p, w) for p, w in zip(parts, letters)) or all(all_caps(w) or len(w) == 1 for w in letters)


def classify(name: str) -> tuple:
    """(group, reason): group is 'organisation', 'candidate' or 'unclassified'."""
    if has_organisation_word(name):
        return "organisation", ""
    if has_person_marker(name):
        return "candidate", "marker"
    if looks_like_a_name(name):
        return "candidate", "name-like"
    return "unclassified", ""


def load_names() -> pd.DataFrame:
    """One row per (buyer id, name): the names of the table buyers and of buyer_names_by_year, with the years they occur in."""
    connection = open_database()
    try:
        by_year = pd.read_sql_query("SELECT buyer_id, buyer_name, source_year FROM buyer_names_by_year", connection)
        chosen = pd.read_sql_query("SELECT buyer_id, buyer_name FROM buyers", connection)
    finally:
        connection.close()
    years = by_year.groupby(["buyer_id", "buyer_name"])["source_year"].apply(lambda s: ",".join(str(y) for y in sorted(set(s))))
    table = pd.concat([by_year[["buyer_id", "buyer_name"]], chosen]).drop_duplicates().reset_index(drop=True)
    table["years"] = [years.get((b, n), "(table buyers)") for b, n in zip(table["buyer_id"], table["buyer_name"])]
    return table


def main() -> None:
    show_unclassified = "--show-unclassified" in sys.argv
    names = load_names()
    names[["group", "reason"]] = [classify(n) for n in names["buyer_name"]]
    ids = names.groupby("group")["buyer_id"].nunique()
    print(f"Buyer ids in the database: {names['buyer_id'].nunique()}; (id, name) pairs checked: {len(names)}; "
          f"distinct names: {names['buyer_name'].nunique()}")
    print("Names by group (pairs):  " + ", ".join(f"{g}: {int((names['group'] == g).sum())}"
                                                    for g in ["organisation", "candidate", "unclassified"]))
    print("Buyer ids with at least one name in the group:  " + ", ".join(f"{g}: {int(ids.get(g, 0))}"
                                                                          for g in ["organisation", "candidate", "unclassified"]))
    candidates = names[names["group"] == "candidate"].sort_values(["reason", "buyer_name"])
    print(f"\nCandidates to review ({len(candidates)} pairs, {candidates['buyer_id'].nunique()} buyer ids):")
    for row in candidates.itertuples():
        print(f"  [{row.reason}] {row.buyer_name}   (id {row.buyer_id[:8]}, years {row.years})")
    if show_unclassified:
        rest = names[names["group"] == "unclassified"].sort_values("buyer_name")
        print(f"\nUnclassified ({len(rest)} pairs):")
        for row in rest.itertuples():
            print(f"  {row.buyer_name}   (id {row.buyer_id[:8]}, years {row.years})")
    print("\nThis is a screen on names only. It can miss natural persons (see the top of this file) and it lists some "
          "organisations as candidates. Nothing was changed in the database or the app.")


if __name__ == "__main__":
    main()
