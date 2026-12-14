"""All texts the user sees in the Streamlit app (src/app.py), in one place.

How it works:
  - TEXTS holds one dictionary per language. Today only "lt" (Lithuanian) exists.
  - app.py never writes a visible sentence itself; it asks for a text by its key: t("overview.title").
  - Some texts contain {placeholders}; app.py fills them in: t("overview.n_of", n=5, total=10).
  - To add English later: copy the whole "lt" block, call it "en", translate the values (not the keys),
    and change LANGUAGE below (or read it from a Streamlit widget).

Wording rule (agreed in the project): neutral, statistical language only. Words that imply wrongdoing
are never used; a pattern is described as a "statistinis nuokrypis" (statistical anomaly) at most.

Keys that start with "col." are table headers: "col.<column name in the data>".
Keys that start with "val." are readable names of coded values: "val.<column>.<code in the data>".
Everything in this file is TEXT FOR PEOPLE; code, comments and variable names stay in English.
"""

LANGUAGE = "lt"

TEXTS = {
    "lt": {
        # ------------------------------------------------------------------ general
        "app.page_title": "Viešųjų pirkimų rentgenas",
        "app.sidebar_title": "Viešųjų pirkimų rentgenas",
        "app.page_selector": "Puslapis",
        "app.missing_value_label": "(šaltinyje nenurodyta)",
        "app.loading": "Kraunama... pirmas atidarymas gali užtrukti kelias sekundes.",
        "app.about": ("Viešųjų pirkimų rentgenas: aprašomoji Lietuvos viešųjų pirkimų statistika, "
                      "{first}–{last} m. Mokomasis / portfolio projektas."),
        "widget.choose_options": "Pasirinkite...",
        "widget.choose_option": "Pasirinkite...",
        "error.no_database_public": ("Viešoji duomenų bazė nerasta (data/public/public_money_public.db). Ją sukuria "
                                     "`python src/build_public_db.py` iš pilnos vietinės bazės (žr. README.md)."),
        "error.no_database": ("Duomenų bazė nerasta. Pirmiausia ją sukurkite: paleiskite "
                              "`python src/build_database.py` (žr. README.md)."),

        # ------------------------------------------------------------------ pages (names in the sidebar)
        "page.overview": "Apžvalga",
        "page.search": "Pirkimų paieška",
        "page.buyer": "Pirkėjo profilis",
        "page.division": "Prekių ir paslaugų grupės (CPV)",
        "page.coverage": "Aprėptis ir kokybė",
        "page.values": "Vertės pasiskirstymas",
        "page.competition": "Konkurencijos palyginimas",
        "page.anomalies": "Statistiniai nuokrypiai",

        # ------------------------------------------------------------------ year selector and warning
        "year.selector": "Metai",
        "year.selector_help": ("Visi puslapiai rodo pasirinktų metų duomenis. {flagged} m. duomenys turi mažesnę aprėptį "
                               "ir yra pažymėti įspėjimu."),
        "year.option_flagged": "{year} (mažesnė aprėptis)",
        "year.warning": ("**Mažesnė duomenų aprėptis: {year} m. duomenys pažymėti kaip nepilnesni.** "
                         "Iš {n} pirkimų sutarties vertė žinoma {n_value} ({pct_value}), elektroninių pasiūlymų "
                         "duomenys yra {n_bids} ({pct_bids}), pirkimo pabaigos data – {n_end} ({pct_end}). "
                         "Kitais metais ({others}) šios dalys yra: sutarties vertė {range_value}, pasiūlymų duomenys "
                         "{range_bids}, pabaigos data {range_end}. Todėl šių metų skaičiai aprašo mažesnę ir kitaip "
                         "sudarytą pirkimų dalį: jie nelyginami su kitais metais ir nenaudojami išvadoms. "
                         "Daugiau: docs/data_sources.md."),
        "year.range": "{low}–{high}\u00a0%",

        # ------------------------------------------------------------------ overview: year comparison
        "yearcmp.title": "Metų palyginimas",
        "yearcmp.intro": ("Kiekvienų metų duomenų aprėptis ir pirkimų su vienu elektroniniu pasiūlymu dalis. "
                          "Dalis skaičiuojama tik iš pirkimų su pasiūlymų duomenimis (jų n yra stulpelyje „Su "
                          "pasiūlymų duomenimis“); „vienas pasiūlymas“ – kiekviena pirkimo dalis su duomenimis turi "
                          "lygiai vieną elektroninį pasiūlymą; intervalas – tikėtinas 95\u00a0% intervalas; "
                          "tiesioginiai pirkimai įtraukti."),
        "yearcmp.note": ("Aprėptis tarp metų skiriasi, todėl skirtumas gali atspindėti, kas įrašyta, o ne tik "
                         "konkurenciją; kai intervalai persidengia, skirtumai neatskiriami. Dalis aprašo dėsningumą; "
                         "ji nepaaiškina, kodėl jis atsiranda. {flagged} m. eilutė nepalyginama su kitomis."),
        "yearcmp.col_range": "95 % intervalas, %",
        "yearcmp.flagged_note": "nepalyginama: mažesnė aprėptis",
        "col.year": "Metai",

        # ------------------------------------------------------------------ footer and sidebar limits
        "footer": (
            "**Šaltinis:** OpenTender Lietuva per [Open Contracting Partnership duomenų registrą]({source_url}), "
            "{first}–{last} m.; CPV pavadinimai © Europos Sąjunga ([šaltinis]({cpv_url})).\n\n"
            "**Licencija:** [CC BY-NC-SA 4.0]({licence_url}) · tik nekomercinis naudojimas · duomenys pakeisti "
            "(žr. „Duomenų šaltiniai“).\n\n"
            "**Nėra įrodymas apie pažeidimą:** statistiniai nuokrypiai nėra įrodymas apie pažeidimą, klaidą ar "
            "neteisėtumą ir nėra susieti su jokiu konkrečiu pirkėju ar tiekėju. Lentelės yra aprašomoji statistika."),
        "limits.mobile": ("Apribojimai: sutarties vertė žinoma ne visiems pirkimams, pasiūlymų duomenys – dar mažesnei "
                          "daliai; rodomi vieni metai; grupės, turinčios mažiau nei {min_n} pirkimų, pažymimos kaip maža imtis."),
        "table.scroll_hint": "← Lentelę galima slinkti į šoną →",
        "limits.sidebar_title": "Pagrindiniai apribojimai",
        "limits.sidebar_text": (
            "- Sutarties vertė žinoma tik daliai pirkimų (žr. Apžvalgą).\n"
            "- Elektroninių pasiūlymų skaičiai yra dar mažesnei daliai; pasiūlymų rodikliai aprašo tik tuos pirkimus.\n"
            "- Rodomi vieni pasirinkti metai (metų palyginimas – Apžvalgoje); grupės, turinčios mažiau nei {min_n} "
            "pirkimų, pažymimos kaip maža imtis."),

        # ------------------------------------------------------------------ shared pieces
        "summary.n_tenders": "Pirkimai (n)",
        "summary.n_tenders_help": "{pct} nuo visų {total} duomenų pirkimų.",
        "summary.with_value": "Su sutarties verte",
        "summary.known_value": "Žinoma sutarties vertė, EUR",
        "summary.known_value_help": ("Suma tik tų pirkimų, kurių vertė žinoma. "
                                     "Pirkimai be vertės nelaikomi 0."),
        "summary.with_bid_data": "Su pasiūlymų duomenimis",
        "summary.small_sample": ("Maža imtis: tik {n} pirkimai (mažiau nei {min_n}). "
                                 "Dalys ir sumos gali smarkiai pasikeisti dėl kelių pirkimų."),
        "note.small_group": "n < {min_n}: rodiklis neskaičiuojamas",
        "note.direct_no_indicator": "tiesioginis pirkimas: rodiklis neskaičiuojamas",
        "table.group": "Grupė",
        "table.all_tenders": "Visi pirkimai",


        # ------------------------------------------------------------------ overview: hero, search, KPI cards
        "hero.title": "Viešųjų pirkimų rentgenas",
        "hero.subtitle": ("Aprašomoji Lietuvos viešųjų pirkimų statistika, {year} m. Čia rodoma duomenų aprėptis ir "
                          "dėsningumai. Jokių vertinimų apie priežastis."),
        "hero.search_label": "Ieškoti pirkėjo",
        "hero.search_placeholder": "Pradėkite rašyti pirkėjo pavadinimą...",
        "hero.search_note": ("Ieškoma tik pirkėjų pavadinimuose. Pirkimų pavadinimuose ir aprašymuose neieškoma: "
                             "šiame laisvame tekste gali būti asmens duomenų."),
        "hero.search_result": ("**{name}** – {n} pirkimų, iš jų {n_value} su žinoma sutarties verte "
                               "(žinoma vertė {value}). Daugiau: puslapis „Pirkėjo profilis“."),
        "kpi.tenders": "Pirkimai",
        "kpi.tenders_help": "Visi {year} m. pirkimai duomenų bazėje.",
        "kpi.with_value": "Su sutarties verte",
        "kpi.with_value_help": "{n} iš {total} pirkimų turi žinomą sutarties vertę.",
        "kpi.known_value": "Žinoma sutarčių vertė",
        "kpi.known_value_help": ("Suma {n} pirkimų, kurių vertė žinoma. Pirkimai be vertės nelaikomi 0, "
                                 "todėl tai ne visų {year} m. pirkimų vertė."),
        "kpi.with_bids": "Su pasiūlymų duomenimis",
        "kpi.with_bids_help": "{n} iš {total} pirkimų turi elektroninių pasiūlymų duomenis.",
        "units.billion": "mlrd. €",
        "units.million": "mln. €",
        "units.eur": "€",

        # ------------------------------------------------------------------ overview: charts
        "monthly.title": "Pirkimai pagal įrašo mėnesį",
        "monthly.note": ("Pirkimų skaičius (n) pagal įrašo datos mėnesį. „Įrašo data“ – šaltinio data, "
                         "kurios reikšmė dokumentuose neaprašyta."),
        "divbars.title": "Žinoma sutarčių vertė pagal CPV skyrių",
        "divbars.note": ("Dalys skaičiuojamos tik iš {n} pirkimų su žinoma sutarties verte ({pct} visų pirkimų). "
                       "Pirkimai be vertės neįtraukti, todėl diagrama rodo tik žinomą vertės dalį. Juostos ilgis – dalis nuo 100\u00a0%. "
                       "Rodoma {top} didžiausių skyrių, likusieji sudėti į „Kiti“."),
        "divbars.other": "Kiti skyriai ({n})",
        "comp.title": "Konkurencija: pirkimų su vienu pasiūlymu dalis",
        "comp.note": ("Aprašoma tik {n} pirkimų su elektroninių pasiūlymų duomenimis ({pct} visų pirkimų). "
                      "„Vienas pasiūlymas“ – kiekviena pirkimo dalis su duomenimis turi lygiai vieną elektroninį "
                      "pasiūlymą. Linija rodo tikėtiną 95 % intervalą. Dalis aprašo dėsningumą; ji nepaaiškina, "
                      "kodėl jis atsiranda."),
        "comp.axis": "Pirkimų su vienu pasiūlymu dalis, %",
        "comp.row_all_competitive": "Visi, išskyrus tiesioginius",
        "comp.row_open": "Atviri pirkimai",
        "comp.row_selective": "Riboti pirkimai",
        "comp.row_direct": "Tiesioginiai pirkimai",
        "comp.direct_title": "Tiesioginiai pirkimai – atskirai",
        "comp.direct_note": ("Tiesioginis pirkimas nėra konkurencinė procedūra, todėl čia „vienas pasiūlymas“ "
                             "reiškia kitką ir su kitais pirkimais nemaišomas."),
        "comp.headline_sub": "{label}: n = {n}, 95\u00a0% intervalas {low}–{high}\u00a0%",
        "comp.small_group": "{label}: n = {n} (mažiau nei {min_n}) – dalis neskaičiuojama.",
        "comp.tooltip_label": "Grupė",
        "comp.tooltip_n": "Pirkimų su duomenimis (n)",
        "comp.tooltip_share": "Dalis, %",
        "comp.tooltip_range": "95 % intervalas, %",

        # ------------------------------------------------------------------ page 1: overview
        "overview.title": "Viešųjų pirkimų rentgenas",
        "overview.intro": ("Aprašomoji viešųjų pirkimų statistika. Projekto tikslas – rasti statistinius nuokrypius, "
                           "t. y. duomenų dėsningumus, kurie skiriasi nuo likusių; tai nieko nesako apie priežastis. "
                           "Šiame puslapyje parodyta, kaip pilni duomenys – perskaitykite jį prieš žiūrėdami į kitus skaičius."),
        "overview.limits_title": "Pagrindiniai duomenų apribojimai",
        "overview.note_value": ("Sutarties vertė žinoma tik {pct_value} pirkimų ({with_value} iš {n}); sumose trūkstamos "
                                "vertės nelaikomos 0."),
        "overview.note_bids": ("Elektroninių pasiūlymų skaičiai yra {pct_bids} pirkimų ({with_bids}); visoms pirkimo "
                               "dalims – {complete_bids}. Pasiūlymų rodikliai aprašo tik tuos pirkimus."),
        "overview.note_year": ("Rodomi vieni pasirinkti metai ({year}); tarp metų lyginama lentelėje „Metų palyginimas“. "
                               "Grupės iki {min_n} pirkimų žymimos „maža imtis“."),
        "overview.limits_more_title": "Daugiau apie duomenų apribojimus",
        "overview.limits_more": (
            "- Duomenyse skaičiuojami **elektroniniai** pasiūlymai. Ar tai lygu visiems pasiūlymams, netikrinta.\n"
            "- Numatoma vertė – kitas skaičius nei sutarties vertė ir nėra sumokėta kaina.\n"
            "- „Įrašo data“ yra šaltinio data, kurios reikšmė dokumentuose neaprašyta; trukmės neskaičiuojamos.\n"
            "- Pirkimai aprašomi tik pagal pirkėją, CPV skyrių, pirkimo būdą ir kategoriją. "
            "Tiekėjų duomenų ir laisvo teksto (pavadinimų, aprašymų) nerodoma."),
        "overview.coverage_title": "Daugiau apie aprėptį",
        "start.title": "Kur pradėti",
        "start.journalist": ("**Žurnalistui:** **Pirkimų paieška** (filtrai ir CSV) ir **Pirkėjo profilis**. "
                             "Skaičiai aprašo, o ne aiškina, todėl žiūrėkite ir apribojimus."),
        "start.student": ("**Studentui:** **Metodika** aprašo, kaip skaičiuojami rodikliai; **Duomenų šaltiniai** – "
                          "iš kur duomenys ir kokia jų aprėptis."),
        "start.recruiter": ("**Rekrutuotojui:** **Statistiniai nuokrypiai** ir **Metodika** rodo, kaip analizė atlikta ir "
                            "patikrinta; kodas ir testai – projekto GitHub saugykloje (nuoroda README)."),
        "overview.coverage_note": ("Ta pati aprėptis pagal grupes. Mažos aprėpties grupės negalima lyginti "
                                   "su didelės aprėpties grupe."),
        "overview.by_method": "**Pagal pirkimo būdą**",
        "overview.by_category": "**Pagal pagrindinę kategoriją**",
        "overview.by_month": "**Pirkimai pagal įrašo mėnesį** (n; įrašo datos mėnuo)",

        # ------------------------------------------------------------------ page 2: tender search
        "search.title": "Pirkimų paieška",
        "search.intro": ("Pasirinkite filtrus kairėje. Tuščias filtras = be apribojimo. "
                         "Paieškos pagal pirkimų pavadinimus ar aprašymus nėra: šiame laisvame tekste gali būti "
                         "asmens duomenų."),
        "search.filters": "**Filtrai**",
        "search.limits_note": ("**Apribojimai:** sutarties vertė žinoma ne visiems pirkimams, pasiūlymų duomenys – dar "
                               "mažesnei daliai; rodomi vieni pasirinkti metai (daugiau – kairėje, „Pagrindiniai apribojimai“)."),
        "search.f_buyer": "Pirkėjas",
        "search.f_division": "CPV skyrius (pirmi 2 skaitmenys)",
        "search.f_method": "Pirkimo būdas",
        "search.f_category": "Pagrindinė kategorija",
        "search.f_month": "Įrašo mėnuo",
        "search.f_value_from": "Sutarties vertė nuo, EUR",
        "search.f_value_to": "Sutarties vertė iki, EUR",
        "search.value_filter_info": ("Vertės intervalas palieka tik pirkimus su žinoma sutarties verte: "
                                     "jis pašalino {removed} iš {before} pirkimų "
                                     "(įskaitant pirkimus be vertės)."),
        "search.no_match": "Pagal šiuos filtrus pirkimų nerasta.",
        "search.table_title": "Pirkimai",
        "search.table_note": ("{n} pirkimų, pirmiausia didžiausia žinoma sutarties vertė; pirkimai be vertės – gale. "
                              "Tuščia reikšmė reiškia „duomenyse nėra“, o ne 0."),
        "search.download": "Atsisiųsti lentelę (CSV)",
        "search.download_help": ("UTF-8 failas su lietuviškomis raidėmis; stulpelius skiria kabliataškis, "
                                 "todėl Excel jį atidaro teisingai."),
        "search.download_name": "pirkimai_{year}.csv",

        # ------------------------------------------------------------------ page 3: buyer profile
        "buyer.title": "Pirkėjo profilis",
        "buyer.intro": ("Vieno pirkėjo pirkimų skaičius, vertė ir CPV struktūra. Pirkėjai yra organizacijos "
                        "(perkančiosios organizacijos). Ar kuris nors pirkėjas yra fizinis asmuo, netikrinta. "
                        "Pirkėjai sąmoningai nerikiuojami pagal jokį konkurencijos rodiklį: grupės per mažos."),
        "buyer.select": "Pirkėjas (rašykite, kad rastumėte)",
        "buyer.empty_hint": ("**Pasirinkite pirkėją.** Rašykite pavadinimą aukščiau arba pasirinkite vieną iš pavyzdžių. "
                             "Pavyzdžiai – pirkėjai, turintys daugiausia pirkimų; tai nėra rekomendacija ar vertinimas."),
        "buyer.examples_label": "Pavyzdžiai (daugiausia pirkimų pasirinktais metais):",
        "buyer.placeholder": "Pasirinkite pirkėją...",
        "buyer.share_caption": ("Šis pirkėjas turi {pct_n} visų pirkimų ir {pct_value} žinomos sutarčių vertės "
                                "(iš pirkimų, kurių vertė žinoma)."),
        "buyer.cpv_title": "CPV struktūra (2 skaitmenų skyriai)",
        "buyer.cpv_note": ("Vertės stulpelis sudeda pirkimus, kurių vertė žinoma (stulpelis „Su sutarties verte“); "
                           "tuščia = nė vieno šio skyriaus pirkimo vertė nežinoma."),
        "buyer.by_method": "**Pagal pirkimo būdą** (n)",
        "buyer.by_category": "**Pagal pagrindinę kategoriją** (n)",
        "buyer.by_month": "**Pirkimai pagal įrašo mėnesį** (n)",

        # ------------------------------------------------------------------ page 4: CPV division
        "division.title": "CPV skyriaus vaizdas",
        "division.intro": ("CPV – ES prekių ir paslaugų klasifikatorius; skyrius – pirmi jo 2 skaitmenys. "
                           "Skyrių pavadinimai – iš oficialaus CPV 2008 klasifikatoriaus."),
        "division.info": ("Konkurencijos rodikliai (pirkimų, kuriuose kiekviena pirkimo dalis su duomenimis turi lygiai "
                          "vieną elektroninį pasiūlymą, dalis) skaičiuojami tik skyriams, turintiems bent {min_n} "
                          "netiesioginių pirkimų su elektroninių pasiūlymų duomenimis. Tiesioginiai pirkimai iš jų "
                          "išmesti. Intervalas – tikėtinas 95\u00a0% dalies intervalas. Dalis aprašo dėsningumą; "
                          "ji nepaaiškina, kodėl jis atsiranda."),
        "division.caption": ("{shown} iš {total} skyrių turi pakankamai pirkimų rodikliui. "
                             "Tuščia reikšmė = neskaičiuota arba duomenyse nėra."),
        "division.detail_title": "Vienas skyrius išsamiau",
        "division.select": "CPV skyrius",
        "division.by_method": ("**Pagal pirkimo būdą** (rodiklis tik ten, kur pirkimų su pasiūlymų duomenimis "
                               "yra bent {min_n}; tiesioginiams pirkimams dalis niekada neskaičiuojama)"),
        "division.by_category": "**Pagal pagrindinę kategoriją** (n)",
        "division.download": "Atsisiųsti skyrių lentelę (CSV)",
        "division.download_name": "cpv_skyriai_{year}.csv",

        # ------------------------------------------------------------------ page 5: statistical anomalies
        # ------------------------------------------------------------------ shared by the comparison pages
        "explain.what": "Ką matote?",
        "explain.how": "Kaip skaičiuojama?",
        "explain.not": "Ko šie duomenys neparodo?",
        "small_sample_short": "maža imtis",

        # ------------------------------------------------------------------ page: coverage and quality
        "cov.title": "Duomenų aprėptis ir kokybė",
        "cov.intro": ("Kiek pirkimų turi sutarties vertę, numatomą vertę, elektroninių pasiūlymų duomenis, pirkimo būdą "
                      "ir kategoriją – pagal metus, prekių ir paslaugų grupę (CPV skyrių) ir pirkimo būdą."),
        "cov.what": ("Kiekvienoje lentelės eilutėje – pirkimų grupė ir kiek jos pirkimų turi kiekvieną iš penkių laukų."),
        "cov.how": ("Langelyje – pirkimų su lauku skaičius ir (skliaustuose) jų dalis nuo visų grupės pirkimų. Laukas laikomas "
                    "turimu, kai šaltinio duomenyse jis nėra tuščias. Grupėms, turinčioms mažiau nei {min_n} pirkimų, dalis "
                    "nerodoma („maža imtis“). Skaičiai skaičiuojami iš duomenų, jie nėra įvesti ranka."),
        "cov.not": ("Trūkstama reikšmė nepaaiškina, kodėl jos nėra: duomenys galėjo būti nepateikti, neįrašyti arba "
                    "šaltinyje neegzistuoti. Aprėptis nesako, ar esama reikšmė yra teisinga, ir nieko nesako apie "
                    "pirkėjų ar tiekėjų elgesį."),
        "cov.limits_title": "Apribojimai",
        "cov.limit_1": "Aprėptis skaičiuojama pagal šaltinio laukus, o ne pagal tikrąjį pirkimų turinį.",
        "cov.limit_2": ("Grupės, turinčios mažiau nei {min_n} pirkimų, pažymimos kaip maža imtis; "
                        "CPV ir pirkimo būdo lentelės rodo tik pasirinktus metus."),
        "cov.limit_3": "Viešoje versijoje skaičiai, mažesni nei {n} (taip pat nulis), rodomi kaip „<{n}“.",
        "cov.reason_line": "Trūkstama reikšmė nepaaiškina, kodėl jos nėra.",
        "cov.by_year": "Pagal metus",
        "cov.by_year_note": ("Visi metai. 2024 m. aprėptis mažesnė, todėl jie su kitais metais nelyginami (žr. įspėjimą "
                             "viršuje); eilutė rodoma tik tam, kad matytųsi skirtumas."),
        "cov.by_division": "Pagal CPV skyrių ({year} m.)",
        "cov.by_method": "Pagal pirkimo būdą ({year} m.)",
        "cov.group_note": ("{year} m., {n} pirkimų. Eilutės išdėstytos pagal pirkimų skaičių, tai ne reitingas. "
                           "Grupėse, turinčiose mažiau nei {min_n} pirkimų, dalis nerodoma."),
        "cov.col_group": "Grupė",
        "cov.col_value": "Su sutarties verte",
        "cov.col_estimated": "Su numatoma verte",
        "cov.col_bids": "Su elektroninių pasiūlymų duomenimis",
        "cov.col_method": "Su pirkimo būdu",
        "cov.col_category": "Su kategorija",

        # ------------------------------------------------------------------ page: value distribution
        "vd.title": "Vertės pasiskirstymas",
        "vd.intro": ("Žinomų sutarčių verčių mediana, kvartiliai ir pasiskirstymas pagal pagrindinę kategoriją ir "
                     "CPV skyrių."),
        "vd.what": ("Kaip pasiskirsto žinomos sutarčių vertės (EUR): mediana (vidurinė vertė), kvartiliai (ribos, tarp "
                    "kurių yra vidurinė pusė pirkimų) ir histograma. Pagal nutylėjimą lyginami CPV skyriai vienoje "
                    "pagrindinėje kategorijoje."),
        "vd.how": ("Naudojami tik pirkimai su žinoma sutarties verte; kiekvienoje eilutėje rodoma, kokia jų dalis nuo "
                   "visų grupės pirkimų. „Dėžė“ rodo kvartilius, linija – medianą, „ūsai“ – 10-ąjį ir 90-ąjį procentilius; "
                   "mažiausia ir didžiausia vertė nerodomos. Ašis logaritminė (kiekvienas žingsnis – dešimt kartų didesnė "
                   "vertė). Grupėms, kuriose žinomų verčių mažiau nei {min_n}, statistikos nėra („maža imtis“)."),
        "vd.not": ("Šie skaičiai neparodo, kodėl vertės skiriasi: tai gali lemti pirkimo dydis, pobūdis ar tai, kaip vertė "
                   "apskaičiuota (didžiausia partijos vertė, tada suma). Skirtumas tarp grupių nėra vertinimas, o "
                   "vertė už „dėžės“ ribų nėra klaida. Pirkimai be žinomos vertės neįtraukti."),
        "vd.limits_title": "Apribojimai",
        "vd.limit_1": "Vertė žinoma tik daliai pirkimų (žr. stulpelį „Su sutarties verte“); skaičiai aprašo tik juos.",
        "vd.limit_2": "Rodomi vieni pasirinkti metai; vertės neatitaisytos infliacijai, todėl metų tarpusavyje nelyginamos.",
        "vd.limit_3": ("Kategorijų palyginimas yra tik aprašomasis: prekės, paslaugos ir darbai skiriasi pobūdžiu, "
                       "todėl pagrindinis palyginimas – skyriai vienoje kategorijoje."),
        "vd.limit_4": "Viešoje versijoje skaičiai, mažesni nei {n} (taip pat nulis), rodomi kaip „<{n}“; tokie histogramos stulpeliai nebraižomi.",
        "vd.mode": "Palyginimas",
        "vd.mode_within": "CPV skyriai vienoje kategorijoje",
        "vd.mode_between": "Kategorijos tarpusavyje",
        "vd.category": "Pagrindinė kategorija",
        "vd.no_category": "Šiais metais nėra kategorijos, turinčios bent {min_n} pirkimų su žinoma verte.",
        "vd.all_categories": "Visos kategorijos",
        "vd.by_division": "CPV skyriai kategorijoje „{category}“ ({year} m.)",
        "vd.by_category": "Pagrindinės kategorijos ({year} m.)",
        "vd.table_note": ("{year} m., {n} pirkimų pasirinkime. Eilutės išdėstytos pagal pirkimų su verte skaičių, tai ne "
                          "reitingas. Grupėse, kuriose žinomų verčių mažiau nei {min_n}, statistikos nėra."),
        "vd.between_note": "Kategorijos skiriasi pobūdžiu; šis palyginimas tik aprašo skirtumą ir nieko nepaaiškina.",
        "vd.col_median": "Mediana, EUR",
        "vd.col_q1": "Apatinis kvartilis, EUR",
        "vd.col_q3": "Viršutinis kvartilis, EUR",
        "vd.col_p10_p90": "10–90 % intervalas, EUR",
        "vd.box_title": "Vertės pagal grupes (logaritminė ašis)",
        "vd.box_subtitle": "{year} m. · dėžė – kvartiliai, linija – mediana, ūsai – 10–90 %",
        "vd.head_box": "Vertė, EUR",
        "vd.head_n": "Mediana ir n",
        "vd.median_text": "mediana {value}",
        "vd.n_text": "n = {n}",
        "vd.box_note": ("Rodomos tik grupės, turinčios pakankamai žinomų verčių. Dėžė apima vidurinę pusę pirkimų, "
                        "ūsai – nuo 10-ojo iki 90-ojo procentilio; ne visi pirkimai telpa tarp ūsų."),
        "vd.hist_choose": "Histograma grupei",
        "vd.hist_title": "Verčių pasiskirstymas: {name}",
        "vd.hist_subtitle": "pirkimų skaičius vertės intervale",
        "vd.hist_foot": ("Žinoma vertė {n} iš {total} pirkimų ({pct}). Stulpelio ilgis – pirkimų skaičius intervale; "
                         "skliaustuose – dalis nuo pirkimų su žinoma verte."),
        "vd.bin_first": "iki {high} EUR",
        "vd.bin_range": "{low}–{high} EUR",
        "vd.bin_last": "nuo {low} EUR",

        # ------------------------------------------------------------------ page: competition comparison
        "cmp.title": "Konkurencijos palyginimas",
        "cmp.intro": ("Pirkimų su vienu elektroniniu pasiūlymu dalis ir jos 95 % intervalas pagal CPV skyrių, pirkimo "
                      "būdą ir metus."),
        "cmp.what": ("Kokia dalis pirkimų turėjo vieną elektroninį pasiūlymą kiekvienoje grupėje, kiek pirkimų tai "
                     "grindžia (n) ir kokia jų dalis turi pasiūlymų duomenis."),
        "cmp.how": ("Skaičiuojami tik pirkimai su elektroninių pasiūlymų duomenimis. „Vienas pasiūlymas“ – kiekviena "
                    "pirkimo dalis su duomenimis turi lygiai vieną pasiūlymą. Intervalas (Wilson) rodo, kiek dalis galėtų "
                    "skirtis dėl mažos imties: kai intervalai persidengia, skirtumai neatskiriami. Grupės, turinčios "
                    "mažiau nei {min_n} pirkimų su pasiūlymų duomenimis, nerodomos („maža imtis“). Lyginamos tik panašios "
                    "grupės: tų pačių metų, o tiesioginiai pirkimai (ne konkurencinė procedūra) – atskirai."),
        "cmp.not": ("Dalis aprašo, kiek pasiūlymų gauta, bet nepaaiškina kodėl: priežastis gali būti pirkimo pobūdis, "
                    "rinka ar tai, kaip pasiūlymai užregistruoti. Skirtumas tarp grupių nėra vertinimas, nė viena grupė "
                    "nėra „geresnė“ ar „blogesnė“, ir šie skaičiai nieko nesako apie atskirus pirkėjus ar tiekėjus."),
        "cmp.limits_title": "Apribojimai",
        "cmp.limit_1": ("Elektroninių pasiūlymų duomenys yra tik daliai pirkimų; dalis aprašo tik pirkimus su tokiais "
                        "duomenimis (jų n ir aprėptis – lentelėse)."),
        "cmp.limit_2": ("Šaltinio duomenys nesako, kodėl pasiūlymų buvo vienas ar daugiau; tai aprašomoji statistika."),
        "cmp.limit_3": "Grupės, turinčios mažiau nei {min_n} pirkimų su pasiūlymų duomenimis, pažymimos kaip maža imtis.",
        "cmp.limit_4": ("Metų palyginime mažesnės aprėpties metai (2024) nelyginami; tiesioginiai pirkimai pagal nutylėjimą "
                        "neįtraukti."),
        "cmp.limit_5": ("Viešoje versijoje skaičiai, mažesni nei {n} (taip pat nulis), rodomi kaip „<{n}“; jei vienu ar "
                        "kitu atveju yra mažiau nei {n} pirkimų, dalis nerodoma."),
        "cmp.include_direct": "Įtraukti tiesioginius pirkimus (CPV skyriams ir metams)",
        "cmp.include_direct_help": ("Tiesioginis pirkimas nėra konkurencinė procedūra, todėl „vienas pasiūlymas“ čia "
                                    "reiškia kitką. Pagal nutylėjimą neįtraukiami; pirkimo būdo lentelėje jie rodomi atskirai."),
        "cmp.by_division": "Pagal CPV skyrių ({year} m.)",
        "cmp.division_note": ("{year} m., tik pirkimai su elektroninių pasiūlymų duomenimis. Eilutės išdėstytos pagal "
                              "pirkimų su duomenimis skaičių, tai ne reitingas. Grupės, turinčios mažiau nei {min_n} "
                              "tokių pirkimų, – maža imtis."),
        "cmp.by_method": "Pagal pirkimo būdą ({year} m.)",
        "cmp.method_note": "Kiekvienas būdas atskirai; tiesioginiai pirkimai – kita spalva ir nėra konkurencinė procedūra.",
        "cmp.by_year": "Pagal metus",
        "cmp.year_note": ("Lyginami metai, kurių aprėptis nėra pažymėta kaip mažesnė; {flagged} m. eilutė rodoma tik "
                          "aprėpčiai pamatyti ir nelyginama. Kai tiesioginiai pirkimai neįtraukti, jie nėra ir pirkimų skaičiuje (n)."),
        "cmp.not_comparable": "nepalyginama: mažesnė aprėptis",
        "cmp.col_single": "Pirkimų su vienu pasiūlymu",
        "cmp.col_share": "Vieno pasiūlymo dalis",
        "cmp.plot_division": "Vieno pasiūlymo dalis pagal CPV skyrių",
        "cmp.plot_method": "Vieno pasiūlymo dalis pagal pirkimo būdą",
        "cmp.plot_year": "Vieno pasiūlymo dalis pagal metus",
        "cmp.plot_note": ("Taškas – dalis, linija – 95 % intervalas; rodomos tik grupės, turinčios pakankamai pirkimų su "
                          "pasiūlymų duomenimis. Dalis aprašo dėsningumą; ji nepaaiškina, kodėl jis atsiranda."),

        # ------------------------------------------------------------------ glossary
        "page.glossary": "Žodynėlis",
        "gl.title": "Žodynėlis",
        "gl.intro": "Programoje vartojamų terminų paaiškinimai paprasta kalba.",
        "gl.how_to_read": ("**Kaip skaityti.** Kiekvienas terminas turi tris dalis: **Paprastai** – kasdienė reikšmė; "
                           "**Oficialiai** – ar sąvoka apibrėžta teisės aktuose (jei nežinome apibrėžimo, to nerašome); "
                           "**Šioje programoje** – ką mes turime galvoje ir kaip skaičiuojame. Mūsų apibrėžimai yra "
                           "statistiniai, o ne teisiniai."),
        "gl.label_plain": "Paprastai",
        "gl.label_legal": "Oficialiai",
        "gl.label_app": "Šioje programoje",
        "gl.open_glossary": "Daugiau žodynėlyje",
        "gl.popover_title": "Terminai",
        "gl.cpv.term": 'CPV (bendrasis viešųjų pirkimų žodynas)',
        "gl.cpv.plain": 'ES klasifikatorius, kuriuo pirkimo dalykas užkoduotas skaičiumi, pvz., 33 – medicinos įranga.',
        "gl.cpv.legal": 'Common Procurement Vocabulary, nustatytas Reglamentu (EB) Nr. 213/2008. Oficialūs pavadinimai imami iš to klasifikatoriaus.',
        "gl.cpv.app": 'Rodome CPV skyrių – pirmus du kodo skaitmenis. Kiekvienam pirkimui parenkamas vienas kodas (dažniausiai pasikartojantis pirkimo pozicijose; taisyklė aprašyta Metodikoje). Pirkimas gali turėti kelis kodus, todėl skyrius kartais aprašo tik dalį pirkimo.',
        "gl.buyer.term": 'Perkančioji organizacija (pirkėjas)',
        "gl.buyer.plain": 'Organizacija, kuri perka prekes, paslaugas ar darbus.',
        "gl.buyer.legal": 'Kas laikoma perkančiąja organizacija, nustatyta teisės aktuose (Lietuvoje – Viešųjų pirkimų įstatyme). Mes šio apibrėžimo netikriname.',
        "gl.buyer.app": 'Pirkėju vadiname organizaciją, nurodytą šaltinio duomenyse. Rodome tik pavadinimą; tai nereiškia, kad organizacija atitinka teisinį apibrėžimą. Pirkėjų nerikiuojame pagal jokį rodiklį.',
        "gl.contract_value.term": 'Sutarties vertė',
        "gl.contract_value.plain": 'Pinigų suma, už kurią sudaryta pirkimo sutartis.',
        "gl.contract_value.legal": 'Teisės aktuose vertės sąvokos ir jų skaičiavimo taisyklės gali skirtis; mes jų neaiškiname ir netaikome.',
        "gl.contract_value.app": 'Šioje programoje – apskaičiuota vertė iš šaltinio apdovanojimų eilučių, tik eurais: kiekvienoje partijoje imama didžiausia vertė, partijų vertės sudedamos (žr. Metodiką). Be vertės pirkimo vertė tuščia, ne 0. Tai ne oficialus sutarties dokumento skaičius.',
        "gl.estimated_value.term": 'Numatoma vertė',
        "gl.estimated_value.plain": 'Preliminari pirkimo vertė, įvertinta skelbiant pirkimą.',
        "gl.estimated_value.legal": 'Numatomos vertės reikšmė ir apskaičiavimas nustatyti teisės aktuose; mes jų nenagrinėjame.',
        "gl.estimated_value.app": 'Atskiras šaltinio laukas. Niekada nenaudojamas kaip sutarties vertė ir nepildo trūkstamos sutarties vertės. Pateikta ne visiems pirkimams (žr. „Aprėptis ir kokybė“).',
        "gl.single_bid.term": 'Vieno pasiūlymo pirkimas',
        "gl.single_bid.plain": 'Pirkimas, į kurį gautas tik vienas pasiūlymas.',
        "gl.single_bid.legal": 'Tai nėra teisinė sąvoka; ji čia naudojama tik kaip statistinis aprašas.',
        "gl.single_bid.app": 'Pirkimas su elektroninių pasiūlymų duomenimis, kurio didžiausias pasiūlymų skaičius bet kurioje partijoje yra 1. Dalis skaičiuojama tik tarp pirkimų su tokiais duomenimis. Ji aprašo, kiek pasiūlymų gauta, bet nepaaiškina kodėl.',
        "gl.direct.term": 'Tiesioginis pirkimas',
        "gl.direct.plain": 'Pirkimas, kai sutartis sudaroma be konkurencinės procedūros, kurioje varžosi keli tiekėjai.',
        "gl.direct.legal": 'Kada tiesioginis pirkimas leidžiamas, nustato teisės aktai; mes to nevertiname.',
        "gl.direct.app": 'Šaltinio pirkimo būdo reikšmė „direct“. Konkurencijos rodikliuose tiesioginiai pirkimai rodomi atskirai arba pagal nutylėjimą neįtraukiami, nes „vienas pasiūlymas“ čia reiškia kitką. Neteigiame, kad toks pirkimas yra teisėtas ar neteisėtas.',
        "gl.open.term": 'Atviras pirkimas',
        "gl.open.plain": 'Pirkimas, kuriame pasiūlymą gali pateikti kiekvienas suinteresuotas tiekėjas.',
        "gl.open.legal": 'Atviras konkursas yra viena iš teisės aktuose nustatytų procedūrų. Mes naudojame šaltinio pirkimo būdo reikšmę „open“ ir netikriname, ar ji tiksliai atitinka konkrečią teisinę procedūrą.',
        "gl.open.app": 'Šaltinio reikšmė „open“ rodoma kaip „atviras“. Atviri ir riboti pirkimai kartu vadinami konkurenciniais (be tiesioginių).',
        "gl.restricted.term": 'Ribotas pirkimas',
        "gl.restricted.plain": 'Pirkimas, kuriame pasiūlymą gali pateikti tik tiekėjai, atrinkti arba pakviesti pirkėjo.',
        "gl.restricted.legal": 'Ribotas konkursas yra viena iš teisės aktuose nustatytų procedūrų. Šaltinis naudoja reikšmę „selective“; ar ji tiksliai atitinka konkrečią teisinę procedūrą, nenagrinėjome.',
        "gl.restricted.app": 'Šaltinio reikšmę „selective“ rodome kaip „ribotas“. Tokių pirkimų duomenyse yra nedaug, todėl dalys dažnai turi plačius intervalus.',
        "gl.interval.term": 'Pasikliautinasis intervalas',
        "gl.interval.plain": 'Ribos, tarp kurių tikėtinai yra tikroji dalis, kai ji matuojama iš ribotos imties.',
        "gl.interval.legal": 'Statistinė sąvoka, ne teisinė.',
        "gl.interval.app": 'Rodome 95 % (Wilson) intervalą vieno pasiūlymo daliai. Mažesnė imtis – platesnis intervalas. Jei dviejų grupių intervalai persidengia, skirtumas neatskiriamas nuo atsitiktinio. Intervalas rodo neapibrėžtumą dėl imties dydžio, bet ne šaltinio duomenų tikslumą.',
        "gl.median.term": 'Mediana',
        "gl.median.plain": 'Vidurinė reikšmė: pusė verčių mažesnės, pusė didesnės.',
        "gl.median.legal": 'Statistinė sąvoka, ne teisinė.',
        "gl.median.app": 'Skaičiuojama iš grupės žinomų sutarčių verčių. Mažiau nei vidurkis priklauso nuo kelių labai didelių verčių, todėl ją naudojame vietoj vidurkio.',
        "gl.quartiles.term": 'Kvartiliai',
        "gl.quartiles.plain": 'Ribos, kurios padalija surikiuotas vertes į keturias lygias dalis. Apatinis kvartilis – ketvirtadalis verčių mažesnės, viršutinis – ketvirtadalis didesnės.',
        "gl.quartiles.legal": 'Statistinė sąvoka, ne teisinė.',
        "gl.quartiles.app": 'Tarp apatinio ir viršutinio kvartilio yra vidurinė pusė grupės pirkimų. „Dėžės“ diagramoje tai dėžė. Kvartiliai aprašo, kur yra dauguma verčių, ir nevertina, ar kuri nors vertė yra tinkama.',
        "gl.zscore.term": 'Robustusis z balas',
        "gl.zscore.plain": 'Rodiklis, kiek tipinių nuokrypių vertė yra nuo grupės tipinės vertės.',
        "gl.zscore.legal": 'Statistinė sąvoka, ne teisinė.',
        "gl.zscore.app": 'Skaičiuojamas iš vertės logaritmo grupėje (CPV skyrius, kategorija, pirkimo tipas): tipinė vertė – mediana, nuokrypis – MAD. „Robustusis“ reiškia, kad kelios kraštutinės vertės jo nesugadina. Slenkstis {z} yra susitarimas, ne išvada.',
        "gl.anomaly.term": 'Statistinis nuokrypis',
        "gl.anomaly.plain": 'Vertė, kuri statistiškai neįprasta palyginti su panašiais pirkimais.',
        "gl.anomaly.legal": 'Tai nėra teisinė sąvoka ir nėra išvada apie pažeidimą.',
        "gl.anomaly.app": 'Pirkimas, kurio robustusis z balas viršija slenkstį. Tai aprašymas: vertė gali būti neįprasta dėl pirkimo pobūdžio, duomenų užpildymo ar kitų priežasčių, kurių duomenys nerodo. Nepažymime nė vieno pirkėjo ar tiekėjo ir jų nevertiname.',
        "gl.coverage.term": 'Aprėptis',
        "gl.coverage.plain": 'Kiek pirkimų turi tam tikrą informaciją.',
        "gl.coverage.legal": 'Statistinė sąvoka, ne teisinė.',
        "gl.coverage.app": 'Pirkimų su laukeliu (pvz., sutarties verte) dalis nuo visų grupės pirkimų. Trūkstama reikšmė nepaaiškina, kodėl jos nėra. Mažesnės aprėpties metai (2024) nelyginami su kitais.',
        "gl.lt3.term": '„<3“',
        "gl.lt3.plain": 'Ženklas, rodantis, kad skaičius yra mažesnis nei 3 (taip pat 0).',
        "gl.lt3.legal": 'Tai mūsų taisyklė, ne teisės akto reikalavimas.',
        "gl.lt3.app": 'Viešoje versijoje tokie skaičiai rodomi kaip „<3“, o greta nerodoma dalis, kad iš skaičių nebūtų galima atkurti atskirų pirkimų.',
        "gl.small_sample.term": 'Maža imtis',
        "gl.small_sample.plain": 'Per mažai pirkimų, kad iš jų būtų galima daryti stabilias išvadas.',
        "gl.small_sample.legal": 'Statistinė sąvoka, ne teisinė.',
        "gl.small_sample.app": 'Grupės, turinčios mažiau nei {min_n} pirkimų (su verte ar pasiūlymų duomenimis – pagal rodiklį), rodomos su žyma „maža imtis“; jų dalys, medianos ir intervalai neskaičiuojami.',

        # ------------------------------------------------------------------ overview: guided questions
        "guide.title": "Klausimai, nuo kurių galite pradėti",
        "guide.caption": ("Mygtukas atidaro atitinkamą puslapį su jau parinktais nustatymais; metai lieka tie patys. "
                          "Puslapyje matysite ir n, aprėptį bei apribojimus."),
        "guide.division_value": "Kurie CPV skyriai turi didžiausią žinomą sutarčių vertę?",
        "guide.activity": "Kaip pasikeitė pirkimų skaičius nuo 2020 m.?",
        "guide.value_info": "Kiek išsami yra informacija apie sutarties vertę?",
        "guide.method_single_bid": "Kuo skiriasi vieno pasiūlymo dalis tarp pirkimo būdų?",
        "guide.one_bid_share": "Kokia pirkimų dalis turi vieną elektroninį pasiūlymą (visi būdai, pagal metus)?",
        "guide.goods_values": "Kokios būna prekių pirkimų sutarčių vertės?",

        # ------------------------------------------------------------------ share links
        "share.title": "Dalintis šiuo vaizdu",
        "share.text": ("Nukopijuokite žemiau esančią nuorodą (arba naršyklės adreso eilutę): ji atidaro tą patį puslapį, "
                       "metus ir pagrindinius filtrus (CPV skyrių, pirkimo būdą, kategoriją). Adrese nėra asmens duomenų, "
                       "pirkėjų pavadinimų ar pirkimų ID. Neteisingi nuorodos parametrai ignoruojami ir naudojami "
                       "numatytieji nustatymai."),

        # ------------------------------------------------------------------ CSV export (aggregated tables)
        "export.button": "Atsisiųsti suvestines (CSV)",
        "export.help": ("UTF-8 failas, stulpelius skiria kabliataškis. Pradžioje – antraštės eilutės (filtrai, laikotarpis, n, "
                        "aprėptis, metodika, apribojimai), toliau – lentelės. Failuose nėra pirkimų ID."),
        "export.name_coverage": "aprepti_{year}.csv",
        "export.name_values": "verciu_pasiskirstymas_{year}.csv",
        "export.name_competition": "konkurencijos_palyginimas_{year}.csv",
        "export.l_page": "Puslapis",
        "export.l_date": "Eksportavimo data",
        "export.l_period": "Laikotarpis",
        "export.l_filters": "Pasirinkti filtrai",
        "export.l_n": "Pirkimų skaičius (n) ir aprėptis pasirinktais metais",
        "export.l_source": "Šaltinis ir licencija",
        "export.l_method": "Metodikos pastaba",
        "export.l_limits": "Apribojimai",
        "export.l_small": "Mažos imties taisyklė",
        "export.l_mode": "Versija",
        "export.l_note": "Pastaba",
        "export.source_value": ("OpenTender Lietuva per Open Contracting Partnership duomenų registrą; licencija CC BY-NC-SA 4.0 "
                               "(būtinas šaltinio nurodymas, tik nekomercinis naudojimas, išvestiniai kūriniai – ta pačia licencija); "
                               "duomenys pakeisti (suvestinės apskaičiuotos). Viešųjų pirkimų rentgenas."),
        "export.small_value": ("Grupės, turinčios mažiau nei {min_n} pirkimų su atitinkamais duomenimis, žymimos „maža imtis“ "
                               "(statistikos nėra). Viešoje versijoje skaičiai, mažesni nei {n} (taip pat nulis), rašomi „<{n}“, "
                               "o greta jų dalys nerodomos."),
        "export.mode_public": "viešoji versija (tik suvestinės, be pirkimų ID)",
        "export.mode_local": "vietinė versija (tik suvestinės, be pirkimų ID)",
        "export.note": ("Aprašomoji statistika. Skaičiai nepaaiškina priežasčių ir nėra įrodymas apie pažeidimą, klaidą ar "
                        "neteisėtumą."),
        "export.period_coverage": "{first}–{last} m. (metų lentelė); {year} m. (CPV ir pirkimo būdo lentelės)",
        "export.period_year": "{year} m.",
        "export.period_competition": "{year} m. (CPV ir pirkimo būdo lentelės); metų lentelėje – visi metai, 2024 m. nelyginami",
        "export.filters_year": "Metai: {year}",
        "export.filters_values": "Metai: {year}; palyginimas: {mode}; grupė: {scope}; histograma: {histogram}",
        "export.filters_competition": "Metai: {year}; tiesioginiai pirkimai (CPV skyriams ir metams): {direct}",
        "export.direct_included": "įtraukti",
        "export.direct_excluded": "neįtraukti",
        "export.n_line": ("pirkimų {n}; su sutarties verte {value}; su numatoma verte {estimated}; su elektroninių pasiūlymų "
                          "duomenimis {bids}"),
        "export.col_p10": "10-asis procentilis, EUR",
        "export.col_p90": "90-asis procentilis, EUR",
        "export.col_from": "Intervalas nuo, EUR",
        "export.col_to": "Intervalas iki, EUR",
        "export.col_n": "Pirkimų (n)",
        "export.col_low": "95 % intervalas, apatinė riba, %",
        "export.col_high": "95 % intervalas, viršutinė riba, %",

        "anom.title": "Statistiniai nuokrypiai",
        "anom.intro": ("Sutarčių vertės, kurios statistiškai neįprastos palyginti su panašiais pirkimais. "
                       "Tai duomenų aprašymas: lentelės nesako, kodėl vertė tokia, ir nėra išvada apie jokį pirkėją "
                       "ar tiekėją. Pažymėtas pirkimas yra vieta, į kurią verta pažiūrėti, o ne rezultatas."),
        "anom.all_years": "Rodyti visus {first}–{last} m. kartu (grupių statistika ta pati)",
        "anom.all_years_help": "Išjungta: rodomi tik pasirinkti metai (metų pasirinkimas – virš šio jungiklio).",
        "anom.summary": ("**{period} iš {scored} įvertintų pirkimų {flagged} – {pct} – turi statistiškai neįprastą "
                         "vertę** ({high} neįprastai didelę, {low} neįprastai mažą). Tai aprašymas, o ne išvada: "
                         "pažymėtas pirkimas nėra klaida ar pažeidimas."),
        "anom.method_title": "Kaip tai skaičiuojama",
        "anom.method": (
            "- **Palyginimo grupė.** Pirkimas lyginamas tik su tos pačios prekių ir paslaugų grupės (CPV skyriaus), "
            "tos pačios pagrindinės kategorijos ir to paties pirkimo tipo (tiesioginis arba konkurencinis) pirkimais. "
            "Naudojamos grupės, turinčios bent {min_n} pirkimų su žinoma verte: {groups} grupių, sudarytų iš visų "
            "{first}–{last} m. pirkimų kartu.\n"
            "- **Tipinė vertė.** Kiekvienoje grupėje randama tipinė vertė ir tai, kiek vertės paprastai nukrypsta nuo "
            "jos. Tam naudojami metodai, kurie mažai priklauso nuo kelių kraštutinių verčių.\n"
            "- **Kada vertė laikoma neįprasta.** Kai ji nuo tipinės nukrypsta labiau nei {z} įprastų nuokrypių "
            "aukštyn („neįprastai didelė“) arba žemyn („neįprastai maža“). Slenkstis {z} yra susitarimas, ne išvada.\n"
            "- **Techninė pastaba.** Tipinė vertė – vertės logaritmo mediana, nuokrypis – MAD, nuokrypių skaičius – "
            "patikimasis z balas."),
        "anom.limits_title": "Apribojimai – perskaitykite prieš žiūrėdami į lenteles",
        "anom.limits": (
            "- **Nėra etikečių.** Nežinome, kurios vertės yra klaidingos, todėl negalime pasakyti, kaip dažnai metodas "
            "„teisus“. Duomenys nenurodo priežasčių.\n"
            "- **Vertinama tik dalis pirkimų.** Šiame pasirinkime {n_value} iš {n} pirkimų ({pct_value}) turi žinomą "
            "sutarties vertę, iš jų įvertinta {scored}. Likusieji „neįvertinti“ – tai nereiškia, kad jie įprasti.\n"
            "- **Grupės plačios.** CPV skyrius yra grubus grupavimas; dalis pirkimų turi kelis CPV skyrius, todėl jų "
            "vienas CPV kodas aprašo tik dalį pirkimo.\n"
            "- **Vertė yra apskaičiuota** (didžiausia partijos vertė, tada suma). Jei ši taisyklė konkrečiam pirkimui "
            "netinka, vertė gali būti per maža ar per didelė.\n"
            "- **Metų poslinkis.** 2023 m. vertės tose pačiose grupėse vidutiniškai apie 17,5 % didesnės nei 2020–2022 m. "
            "(infliacija nekoreguota); žr. docs/anomalies/method_and_evaluation.md.\n"
            "- **2024 m. neįvertinti** dėl mažesnės duomenų aprėpties."),
        "anom.notice_flagged": ("**{year} m. statistiniai nuokrypiai neskaičiuojami.** Šių metų duomenų aprėptis "
                                "mažesnė (žr. įspėjimą viršuje), todėl jie nenaudojami nei grupių statistikai, nei "
                                "nuokrypiams ieškoti. Pasirinkite {first}–{last} m., kad pamatytumėte rezultatus."),
        "anom.no_tables": ("Statistinių nuokrypių lentelių duomenų bazėje nėra. Paleiskite "
                           "`python src/anomalies.py`, tada `python src/audit_flagged.py` (žr. README.md)."),
        "anom.card_with_value": "Pirkimai su verte",
        "anom.card_with_value_help": "{n_value} iš {n} pirkimų turi žinomą sutarties vertę.",
        "anom.card_scored": "Įvertinta",
        "anom.card_scored_help": ("Įvertinti pirkimai, kurių grupėje yra bent {min_n} pirkimų. Neįvertinta: be vertės "
                                  "{no_value}, tuščia kategorija {category}, tuščias pirkimo būdas {method}, maža "
                                  "grupė {small}. Neįvertinti pirkimai nėra „įprasti“."),
        "anom.card_high": "Neįprastai didelė vertė",
        "anom.card_low": "Neįprastai maža vertė",
        "anom.foot_share_value": "{pct} pirkimų su verte",
        "anom.foot_share_scored": "{pct} įvertintų pirkimų",
        "anom.card_share_help": "Dalis nuo įvertintų pirkimų.",
        "anom.totals": ("Visų {first}–{last} m. kartu: įvertinta {scored}, pažymėta {flagged} ({pct}) – neįprastai "
                        "didelė vertė {high}, neįprastai maža vertė {low}."),
        "anom.order_note": "Pirkimai išdėstyti pagal metus ir pirkimo ID; tai ne reitingas.",
        "anom.table_ok_title": "Be duomenų kokybės dėsningumo (n = {n})",
        "anom.table_ok_note": ("Šių pirkimų žaliuosiuose duomenyse (apdovanojimų, partijų ir numatomos vertės "
                               "eilutėse) nerasta dėsningumo, kuris atitiktų duomenų problemą. Tai nereiškia, kad "
                               "vertė teisinga ar neteisinga."),
        "anom.table_dq_title": "Su duomenų kokybės dėsningumu (n = {n})",
        "anom.table_dq_note": ("Šių pirkimų žaliosiose eilutėse yra dėsningumas, atitinkantis galimą duomenų problemą "
                               "(stulpelis „Dėsningumas“). Tai neįrodo, kad problema yra, ir nesako, kokia vertė "
                               "teisinga. Neutralus skaitymas: vertė gali būti neįprasta dėl to, kaip ji įrašyta."),
        "anom.empty": "Pagal šį pasirinkimą pirkimų nėra.",
        "anom.groups_title": "Grupių lentelė ({n} grupių, turinčių bent {min_n} pirkimų su verte)",
        "anom.groups_note": ("Grupių statistika sudaryta iš visų {first}–{last} m. kartu. Vertė žemiau apatinės ribos "
                             "pažymima kaip neįprastai maža, virš viršutinės – kaip neįprastai didelė."),
        "anom.download": "Atsisiųsti pažymėtus pirkimus (CSV)",
        "anom.download_name": "statistiniai_nuokrypiai_{years}.csv",
        "anom.public_note": ("**Viešoje versijoje rodomos tik suvestinės.** Čia nėra atskirų pirkimų lentelių, pirkimų ID "
                             "ir atsisiuntimo failo: pažymėtas pirkimas yra statistinis nuokrypis, o ne išvada apie "
                             "konkretų pirkimą, o pavienis ID be konteksto galėtų būti suprastas klaidingai. Pilnas "
                             "vaizdas veikia tik vietoje (README: „Paleidimas vietoje pilnu režimu“)."),
        "anom.local_note": "Vietinis pilnas režimas (PUBLIC_MODE=0): žemiau rodomos ir atskirų pirkimų lentelės. Viešoje versijoje jų nėra.",
        "anom.small_counts_note": ("**Ką reiškia „<{n}“:** viešoje versijoje skaičiai, mažesni nei {n} (taip pat nulis), "
                                   "rodomi kaip „<{n}“, kad mažos grupės nebūtų atpažįstamos; pažymėtų dalis eilutėje "
                                   "su paslėptu skaičiumi rodoma kaip „–“."),
        "anom.groups_note_public": ("Grupių statistika sudaryta iš visų {first}–{last} m. kartu. Viešoje versijoje rodoma tik "
                                    "mediana ir grupės dydis; apatinė ir viršutinė ribos bei sklaida rodomos tik vietiniame "
                                    "pilname režime."),
        "anom.agg_title": "Suvestinės (tik skaičiai)",
        "anom.agg_year_title": "Pagal metus ir kryptį",
        "anom.agg_year_note": "Visi metai, kuriems skaičiuoti nuokrypiai; pažymėtų dalis – nuo įvertintų pirkimų.",
        "anom.agg_class_title": "Pagal duomenų kokybės patikros klasę ir kryptį",
        "anom.agg_class_note": ("Klasė nurodo, kokį dėsningumą rodo žaliosios eilutės (pirmoji tinkanti klasė). "
                                "Tai dėsningumas, atitinkantis galimą duomenų problemą, o ne įrodymas ir ne priežastis."),
        "anom.agg_group_title": "Pagal grupę (tik grupės, kuriose yra bent vienas pažymėtas pirkimas)",
        "anom.agg_group_note": ("Grupės dydis – pirkimai su verte iš visų metų kartu; pažymėtų skaičius – pagal pasirinktus "
                                "metus. Grupės išdėstytos pagal kodą, tai ne reitingas."),
        "anom.agg_method_title": "Pagal pirkimo tipą ir kryptį",
        "anom.agg_method_note": "Įvertinti ir pažymėti pirkimai pagal pasirinktus metus.",
        "col.audit_class": "Patikros klasė",
        "col.n_scored": "Įvertinta (n)",
        "col.n_high": "Neįprastai didelė vertė",
        "col.n_low": "Neįprastai maža vertė",
        "col.pct_flagged": "Pažymėta, %",
        "val.audit_class.currency_or_field_issue": "ne eurai arba trūksta sumos žaliuose duomenyse",
        "val.audit_class.multi_award_different": "vienoje partijoje kelios skirtingos sumos",
        "val.audit_class.repeated_or_summed_lots": "ta pati suma pakartota ir sudėta",
        "val.audit_class.units_candidate": "labai maža arba labai nutolusi nuo numatomos vertės (galbūt kiti vienetai)",
        "val.audit_class.no_issue_found": "dėsningumo žaliuose duomenyse nerasta",
        "anom.sign.other_currency_or_missing_amount": "apdovanojimo eilutė ne eurais arba be sumos",
        "anom.sign.database_value_differs_from_raw": "duomenų bazės vertė skiriasi nuo žaliųjų eilučių",
        "anom.sign.multi_award_different": "vienoje partijoje kelios apdovanojimo eilutės su skirtingomis vertėmis",
        "anom.sign.same_value_repeated_in_lot": ("kelios vienos partijos apdovanojimo eilutės turi tą pačią vertę "
                                                  "(atitinka vieną bendrą sumą, pakartotą kiekvienam tiekėjui; "
                                                  "skaičiuota vieną kartą)"),
        "anom.sign.same_value_in_several_lots": "ta pati vertė keliose partijose (atitinka pakartotą ir sudėtą vertę)",
        "anom.sign.whole_multiple_of_estimate": ("vertė yra sveikasis kartotinis nuo numatomos vertės, o apdovanotų "
                                                  "partijų tiek pat (atitinka pakartotą ir sudėtą vertę)"),
        "anom.sign.small_value_not_confirmed": ("vertė mažesnė nei 1 000 EUR, jos nepatvirtina numatoma vertė "
                                                 "(atitinka vertę, įvestą kitais vienetais, arba tikrai mažą pirkimą)"),
        "anom.sign.far_from_estimate": "vertė šimtą ar daugiau kartų skiriasi nuo numatomos vertės",
        "anom.note_only_some_lots": "vertė apima tik tas partijas, kurioms yra apdovanojimas",

        # ------------------------------------------------------------------ look of the pages (design mockup)
        "nav.label": "MENIU",
        "topbar.year_label": "Metai",
        "topline.home": "Pagrindinis",
        "topline.period": "Rodomi {year} m. duomenys",
        "topline.period_flagged": "Rodomi {year} m. duomenys · mažesnė aprėptis",
        "page.methodology": "Metodika",
        "page.sources": "Duomenų šaltiniai",
        "kpi.tenders_foot": "Pirkimų įrašų skaičius",
        "kpi.with_value_foot": "Pirkimų, kurių vertė žinoma",
        "kpi.known_value_foot": "Tik įrašams su žinoma verte",
        "kpi.with_bids_foot": "Pirkimų su pasiūlymų informacija",
        "summary.foot_n": "{pct} nuo visų {total} pirkimų",
        "summary.foot_of": "{n} iš {total} pirkimų",
        "summary.foot_known": "Tik pirkimams su žinoma verte",
        "month.abbr": "Sau|Vas|Kov|Bal|Geg|Bir|Lie|Rgp|Rgs|Spa|Lap|Grd",
        "monthly.subtitle": "{year} m. · pirkimų skaičius",
        "divbars.subtitle": "Dalis nuo žinomos vertės",
        "comp.subtitle": "Taškas – dalis · linija – 95\u00a0% pasikliautinasis intervalas",
        "comp.head_label": "Pirkimo būdas",
        "comp.head_share": "Dalis, % (95\u00a0% intervalas)",
        "comp.head_n": "Imtis",
        "comp.n_text": "n = {n}",
        "comp.small_text": "n < {min_n}: dalis neskaičiuojama",
        "comp.plot_note": ("Dalis aprašo dėsningumą; ji nepaaiškina, kodėl jis atsiranda. Tiesioginiai pirkimai "
                           "pateikiami atskirai (kita spalva): tai ne konkurencinė procedūra."),
        "buyers.title": "Pirkėjai pagal pirkimų skaičių ir žinomą vertę",
        "buyers.subtitle": "{shown} iš {total} pirkėjų · {year} m.",
        "buyers.foot": ("Eilės tvarka rodo tik pirkimų apimtį (n), o ne jokį vertinimą ar kokybės rodiklį. "
                        "Pirkėjai yra organizacijos; pasiūlymų ar nuokrypių rodiklių čia nėra."),
        "doc.english_only": ("Šis dokumentas yra **tik anglų kalba** (projekto dokumentacija, failas `{file}`). "
                             "Lietuviško vertimo kol kas nėra. Čia jis rodomas "
                             "nepakeistas, tik skaitymui."),
        "doc.summary_title": "Trumpai lietuviškai",
        "doc.missing": "Dokumento `{file}` nerasta projekto aplanke docs/.",
        "doc.full_title": "Visas tekstas (anglų k.)",
        "methodology.title": "Metodika",
        "methodology.intro": "Kaip gaunami šios programėlės skaičiai ir kokie jų apribojimai.",
        "methodology.summary": (
            "- **Vienas pirkimas – viena eilutė.** Kiekvienas pirkimas priklauso vieniems metams.\n"
            "- **Vienas CPV kodas pirkimui:** dažniausias 8 skaitmenų kodas tarp pirkimo prekių; jei lygiai tiek pat – "
            "pirmasis faile. CPV skyrius – pirmi du skaitmenys.\n"
            "- **Sutarties vertė:** tik eurais; kiekvienoje partijoje imama didžiausia vertė, paskui partijos sudedamos. "
            "Jei vertės nėra, laukas lieka tuščias (ne 0).\n"
            "- **Vieno pasiūlymo dalis:** skaičiuojama tik tarp pirkimų su elektroninių pasiūlymų duomenimis; rodomas "
            "95\u00a0% (Wilson) intervalas; kai tokių pirkimų mažiau nei 30, dalis neskaičiuojama.\n"
            "- **2024 m.** pažymėti kaip mažesnės aprėpties ir nepalyginami su kitais metais.\n"
            "- **Aprašomi dėsningumai, o ne priežastys.** Tiekėjų duomenys nenaudojami."),
        "sources.title": "Duomenų šaltiniai",
        "sources.log_title": "Kūrimo žurnalas ({n} skyr.)",
        "sources.log_note": ("Projekto kūrimo užrašai: kiekvieno etapo patikros, failų aprašai ir valymo taisyklės. "
                             "Reikalingi tik norint atkartoti darbą; pagrindiniai skyriai yra aukščiau."),
        "methodology.log_title": "Daugiau metodikos detalių ({n} skyr.)",
        "methodology.log_note": "Likę skyriai: CPV kodo parinkimas ir medianos bei imties dydžio klasės.",
        "sources.intro": "Iš kur gaunami duomenys, kada jie atsisiųsti ir kas apie juos patikrinta.",
        "sources.summary": (
            "- **Pirkimų duomenys:** OpenTender Lietuva (pagrindiniai šaltiniai: TED ir CVP IS), gauti per Open "
            "Contracting Partnership duomenų registrą; 2020–2024 m. duomenų failai atsisiųsti 2026-12-14; licencija "
            "CC BY-NC-SA 4.0.\n"
            "- **Duomenys pakeisti:** atrinkti ir išvalyti, apskaičiuoti rodikliai, sudarytos nuokrypių suvestinės; aprašas faile "
            "DATA_LICENSE.md. CC BY-NC-SA 4.0: tik nekomercinis naudojimas, išvestiniai kūriniai platinami ta pačia licencija.\n"
            "- **CPV skyrių pavadinimai:** oficialus CPV 2008 klasifikatorius (TED) – atskiras duomenų rinkinys su savo "
            "sąlygomis.\n"
            "- **Neapdoroti duomenų failai** (aplankas data/raw) yra tik vietinėje projekto kopijoje, viešoje saugykloje jų "
            "nėra; jie niekada nekeičiami, visas valymas atliekamas skriptais.\n"
            "- **Asmens duomenys:** tiekėjų duomenys nenaudojami; pirkimų pavadinimai ir aprašymai nerodomi, nes juose "
            "gali būti asmens duomenų."),

        # ------------------------------------------------------------------ table headers
        "col.main_ocid": "Pirkimo ID",
        "col.record_date": "Įrašo data",
        "col.record_month": "Įrašo mėnuo",
        "col.buyer_name": "Pirkėjas",
        "col.cpv_division": "CPV skyrius",
        "col.procurement_method": "Pirkimo būdas",
        "col.main_category": "Kategorija",
        "col.contract_value_eur": "Sutarties vertė, EUR",
        "col.estimated_value_eur": "Numatoma vertė, EUR",
        "col.bids_status": "Pasiūlymų duomenys",
        "col.electronic_bids_total": "Elektroniniai pasiūlymai (iš viso)",
        "col.n_tenders": "Pirkimų sk. (n)",
        "col.n_with_value": "Su sutarties verte",
        "col.pct_with_value": "Su verte, %",
        "col.n_with_bid_data": "Su pasiūlymų duomenimis",
        "col.pct_with_bid_data": "Su pasiūlymų duomenimis, %",
        "col.known_value_eur": "Žinoma vertė, EUR",
        "col.pct_of_buyer_tenders": "Pirkėjo pirkimų dalis, %",
        "col.n_competitive_with_bid_data": "Netiesioginiai su pasiūlymų duomenimis (n)",
        "col.pct_single_bid": "Vieno pasiūlymo dalis, %",
        "col.range_low": "Intervalo apačia, %",
        "col.range_high": "Intervalo viršus, %",
        "col.median_total_bids": "Pasiūlymų mediana",
        "col.note": "Pastaba",
        "col.source_year": "Metai",
        "col.status": "Kryptis",
        "col.group_median_eur": "Grupės mediana, EUR",
        "col.fold_vs_group_median": "Kartų nuo medianos",
        "col.percentile_in_group": "Procentilis grupėje, %",
        "col.z_score": "z balas",
        "col.group_n": "Grupės n",
        "col.group": "Grupė",
        "col.pattern": "Dėsningumas",
        "col.method_class": "Pirkimo tipas",
        "col.median_eur": "Mediana, EUR",
        "col.low_threshold_eur": "Žemiau – neįprastai maža, EUR",
        "col.high_threshold_eur": "Virš – neįprastai didelė, EUR",
        "col.robust_sigma_log10": "Sklaida (log10)",

        # ------------------------------------------------------------------ readable names of coded values
        "val.procurement_method.open": "atviras",
        "val.procurement_method.selective": "ribotas",
        "val.procurement_method.direct": "tiesioginis",
        "val.main_category.goods": "prekės",
        "val.main_category.services": "paslaugos",
        "val.main_category.works": "darbai",
        "val.status.unusually_high": "neįprastai didelė vertė",
        "val.status.unusually_low": "neįprastai maža vertė",
        "val.method_class.direct": "tiesioginis",
        "val.method_class.competitive": "konkurencinis (atviras / ribotas)",
        "val.bids_status.all_lots": "visoms pirkimo dalims",
        "val.bids_status.some_lots": "kai kurioms pirkimo dalims",
        "val.bids_status.no_electronic_data": "duomenų nėra",
    },
}


def t(key: str, **placeholders) -> str:
    """Return the text for `key` in the current language, with {placeholders} filled in.

    A missing key stops the program with a clear message (better than silently showing nothing).
    """
    try:
        text = TEXTS[LANGUAGE][key]
    except KeyError:
        raise KeyError(f"UI text '{key}' is missing for language '{LANGUAGE}' in src/ui_texts.py") from None
    return text.format(**placeholders) if placeholders else text


def value_label(column: str, code: object) -> object:
    """Readable name of a coded value, e.g. ("main_category", "goods") -> "prekės".

    If no name is defined (for example a buyer name or an empty value), the value is returned unchanged.
    """
    key = f"val.{column}.{code}"
    return TEXTS[LANGUAGE].get(key, code)


def has_text(key: str) -> bool:
    """True if a text with this key exists (used to find which table columns have a Lithuanian header)."""
    return key in TEXTS[LANGUAGE]
