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
        "app.loading": "Kraunami duomenys...",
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
        "page.division": "CPV skyrius",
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
        "footer": ("Duomenys: OpenTender Lietuva (pagrindiniai šaltiniai: TED ir nacionalinis portalas CVP IS), "
                   "gauti per [Open Contracting Partnership duomenų registrą]({source_url}), {first}–{last} m. "
                   "Licencija: [CC BY-NC-SA 4.0]({licence_url}) – privalomas šaltinio nurodymas, "
                   "tik nekomercinis naudojimas, išvestiniai kūriniai – ta pačia licencija. "
                   "CPV skyrių pavadinimai: oficialus CPV 2008 klasifikatorius (Reglamentas (EB) Nr. 213/2008), "
                   "© Europos Sąjunga, [šaltinis]({cpv_url}). "
                   "Duomenys pakeisti (atrinkti, išvalyti, apskaičiuoti rodikliai, nuokrypių suvestinės); aprašas – "
                   "faile DATA_LICENSE.md. "
                   "Lentelės yra aprašomoji statistika; jos nepaaiškina, kodėl reikšmė yra tokia. "
                   "**Statistiniai nuokrypiai nėra įrodymas apie pažeidimą, klaidą ar neteisėtumą ir nėra susieti su jokiu "
                   "konkrečiu pirkėju ar tiekėju.** "
                   "Tai nekomercinis demonstracinis projektas."),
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
        "donut.title": "Žinoma sutarčių vertė pagal CPV skyrių",
        "donut.note": ("Dalys skaičiuojamos tik iš {n} pirkimų su žinoma sutarties verte ({pct} visų pirkimų). "
                       "Pirkimai be vertės neįtraukti, todėl diagrama rodo tik žinomą vertės dalį. "
                       "Rodoma {top} didžiausių skyrių, likusieji sudėti į „Kiti“."),
        "donut.other": "Kiti skyriai ({n})",
        "donut.tooltip_division": "CPV skyrius",
        "donut.tooltip_value": "Žinoma vertė, EUR",
        "donut.tooltip_share": "Žinomos vertės dalis",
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
        "overview.coverage_title": "Duomenų aprėptis",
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
        "anom.title": "Statistiniai nuokrypiai",
        "anom.intro": ("Sutarčių vertės, kurios statistiškai neįprastos palyginti su panašiais pirkimais. "
                       "Tai duomenų aprašymas: lentelės nesako, kodėl vertė tokia, ir nėra išvada apie jokį pirkėją "
                       "ar tiekėją. Pažymėtas pirkimas yra vieta, į kurią verta pažiūrėti, o ne rezultatas."),
        "anom.all_years": "Rodyti visus {first}–{last} m. kartu (grupių statistika ta pati)",
        "anom.all_years_help": "Išjungta: rodomi tik šoninėje juostoje pasirinkti metai.",
        "anom.method_title": "Kaip tai skaičiuojama",
        "anom.method": (
            "- **Grupė.** Pirkimas lyginamas tik su tos pačios CPV skyriaus, tos pačios pagrindinės kategorijos ir to "
            "paties pirkimo tipo (tiesioginis arba konkurencinis – atviras ar ribotas) pirkimais. Naudojamos grupės, "
            "turinčios bent {min_n} pirkimų su žinoma verte: {groups} grupių, sudarytų iš visų {first}–{last} m. "
            "pirkimų kartu.\n"
            "- **Tipinė vertė.** Grupėje imama vertės logaritmo mediana ir MAD (tipinis nuokrypis nuo medianos). "
            "Jie mažai priklauso nuo kelių kraštutinių verčių.\n"
            "- **z balas.** Kiek tipinių nuokrypių vertė yra nuo grupės medianos. Kai z didesnis nei {z} – "
            "„neįprastai didelė vertė“, kai mažesnis nei −{z} – „neįprastai maža vertė“. Slenkstis {z} yra "
            "susitarimas, ne išvada.\n"
            "- **Žmogaus kalba.** Prie kiekvieno pirkimo rodomas procentilis grupėje („didesnė nei x % grupės "
            "pirkimų“) ir kiek kartų vertė skiriasi nuo grupės medianos."),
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
        "anom.small_counts_note": ("Viešoje versijoje skaičiai, mažesni nei {n} (taip pat nulis), rodomi kaip „<{n}“, o "
                                   "pažymėtų dalis eilutėje su paslėptu skaičiumi – kaip „–“."),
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
        "brand.sub": "DUOMENYS · APŽVALGA · KONTEKSTAS",
        "topbar.year_label": "Ataskaitiniai metai",
        "topline.home": "Pagrindinis",
        "topline.period": "Duomenų laikotarpis: {year} m. · Rodoma statistinė aprėptis",
        "topline.period_flagged": "Duomenų laikotarpis: {year} m. · Mažesnė duomenų aprėptis",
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
        "donut.subtitle": "Dalis nuo žinomos vertės",
        "donut.center_big": "100\u00a0%",
        "donut.center_small": "žinoma vertė",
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
                             "Lietuviško vertimo kol kas nėra. Puslapis tik skaitomas: čia jo turinys rodomas "
                             "nekeičiant."),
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
        "sources.intro": "Iš kur imami duomenys, kada atsisiųsti ir kas apie juos patikrinta.",
        "sources.summary": (
            "- **Pirkimų duomenys:** OpenTender Lietuva (pagrindiniai šaltiniai: TED ir CVP IS), gauta per Open "
            "Contracting Partnership duomenų registrą; 2020–2024 m. failai atsisiųsti 2026-12-14; licencija "
            "CC BY-NC-SA 4.0.\n"
            "- **CPV skyrių pavadinimai:** oficialus CPV 2008 klasifikatorius (TED) – atskiras duomenų rinkinys su savo "
            "sąlygomis.\n"
            "- **Žalieji failai** aplanke data/raw nekeičiami; visas valymas daromas skriptais.\n"
            "- **Asmens duomenys:** tiekėjų duomenys nenaudojami; pirkimų pavadinimai ir aprašymai nerodomi, nes gali "
            "turėti asmens duomenų."),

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
