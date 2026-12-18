# Metodika

Kaip šiame projekte gaunami skaičiai, paprastais žodžiais. Tikslios taisyklės ir jas patvirtinančios patikros aprašytos
faile [data_sources.md](data_sources.md) (anglų kalba); kodas yra aplanke `src/`. Viskas čia aprašo duomenis tokius, kokie
jie yra: nieko nesakoma apie skaičiaus atsiradimo priežastis.

## 1. Kas yra viena eilutė

Viena lentelės `tenders` eilutė yra vienas **pirkimas** (šaltinyje – vienas `main_ocid`). Kiekvienas pirkimas priklauso
vieniems metams, `source_year`: failo, iš kurio jis gautas, metams. Skriptai tikrina, ar tai sutampa su jo `record_date`
metais.

## 2. Vienas CPV kodas pirkimui

CPV yra ES klasifikatorius, nurodantis, kas perkama (prekės, paslaugos, darbai). Pirkime gali būti keli objektai, ir
kiekvienas turi savo CPV kodą. Analizei reikia vieno kodo pirkimui, todėl:

1. Peržiūrimi visi pirkimo objektai (`tender_items.csv`) ir skaičiuojama, kaip dažnai pasitaiko kiekvienas 8 skaitmenų
   kodas.
2. Imamas **dažniausiai** pasitaikantis kodas.
3. Jei du kodai pasitaiko vienodai dažnai, imamas tas, kuris yra **pirmas faile**. Eilės tvarka faile nieko nereiškia,
   todėl šis lygių atvejų sprendimas yra savavališkas, bet visada tas pats.
4. **CPV skyrius** yra pirmi du to kodo skaitmenys (pavyzdžiui, `33` – medicinos įranga). Tai grubi grupė, naudojama
   diagramose ir lentelėse.

Du pagalbiniai stulpeliai parodo, kaip gerai vienas kodas apibūdina pirkimą: `n_cpv_codes` (kiek skirtingų kodų turi jo
objektai) ir `cpv_mixed` (objektai priklauso daugiau nei vienam skyriui). 2023 m. 14 % pirkimų yra mišrūs. Jiems skyrius
apibūdina tik dalį pirkimo.

CPV kodai visada tvarkomi kaip **tekstas**, niekada kaip skaičiai: kaip skaičiai jie prarastų pirmąjį nulį skyriuose,
tokiuose kaip `03` ir `09`.

## 3. Sutarties vertė pirkimui (didžiausia pagal partiją, paskui suma)

Pirkimo sutarties vertė imama iš jo sutarčių skyrimo eilučių (`awards.csv`), tik eurais.

1. Paliekamos tik tos sutarčių skyrimo eilutės, kuriose yra suma **ir** valiuta EUR. Kitos valiutos (kelios DKK ar BGN)
   nekonvertuojamos ir į skaičiavimą neįtraukiamos.
2. Skyrimai sugrupuojami pagal **partiją** (tas pats pirkimas ir tie patys `relatedLots`). Kiekvienoje partijoje imama
   **didžiausia** vertė.
3. Pirkimo partijų vertės **sudedamos**. Tai yra pirkimo `contract_value_eur`.
4. Pirkimas be jokios tinkamos vertės lieka su **tuščia** verte (niekada ne 0) ir su `value_status`, kuris nurodo, kodėl
   ji tuščia (pavyzdžiui, `no_award`: šaltinyje tam pirkimui nėra sutarties skyrimo eilutės).

Kodėl didžiausia vertė pagal partiją, o ne paprasta suma: kai partijoje yra keli skyrimai, daugumoje tokių partijų
kiekvienas skyrimas turi lygiai tą pačią sumą. Tai atrodo kaip viena bendra vertė, pakartota kiekvienam tiekėjui.
Sudėjus jas tie patys pinigai būtų suskaičiuoti kelis kartus (2023 m. išeitų 11,7 mlrd. EUR vietoj 4,58 mlrd. EUR). Šis
paaiškinimas yra skaičių skaitymas, o ne tai, ką dokumentuoja šaltinis.

Numatoma vertė (`estimated_value_eur`, iš `main.csv`) yra kitas skaičius: vertinimas, padarytas skelbiant pirkimą. Ji
laikoma savo stulpelyje ir niekada nenaudojama kaip sutarties vertė.

## 4. Elektroniniai pasiūlymai ir vieno pasiūlymo dalis

Šaltinis kiekvienai partijai nurodo **elektroninių** pasiūlymų skaičių (`electronicBids`). Ar jis lygus visiems
pasiūlymams, netikrinta. Iš jo kiekvienam pirkimui nustatomas `bids_status`:

- `all_lots`: pasiūlymų skaičius yra kiekvienai pirkimo partijai;
- `some_lots`: jis yra tik kai kurioms partijoms (pirkimo bendras skaičius tada yra apatinė riba);
- `no_electronic_data`: pasiūlymų skaičiaus nėra visai. Tokių pirkimų konkurencijos lygis **nežinomas**. Jie
  neskaičiuojami nei „konkurenciniais“, nei „vieno pasiūlymo“.

**Vienas pasiūlymas** (visur naudojamas rodiklis): pirkimas turi pasiūlymų duomenis ir **kiekviena partija, turinti
duomenis, turi lygiai vieną elektroninį pasiūlymą** (didžiausias pasiūlymų skaičius pagal jo partijas yra 1).

**Vieno pasiūlymo dalis** grupėje = pirkimai su vienu pasiūlymu / grupės pirkimai **su pasiūlymų duomenimis**. Ji
matuojama tik pirkimuose su pasiūlymų duomenimis, todėl kiekvienoje lentelėje šalia dalies rodomas tų pirkimų skaičius
(`n`). Tiesioginiai pirkimai rodomi atskirai, nes tiesioginis pirkimas nėra konkurencinė procedūra, ir „vienas
pasiūlymas“ ten reiškia ką kita.

**Intervalas.** Dalis, išmatuota iš nedaugelio pirkimų, yra nepatikima, todėl prie kiekvienos dalies pateikiamas
**95 % pasikliautinasis intervalas** (Wilsono intervalas): reikšmių ribos, kurios tikėtinos tikrajai daliai, žinant
pirkimų skaičių. Esant maždaug 30 pirkimų intervalas yra platus, esant 2 000 – siauras. Skaičiavimas yra paprasta
aritmetika (`wilson_interval` faile `src/analysis.py`), kai z = 1,96. Jei dviejų grupių ar dviejų metų intervalai
persidengia, skirtumo tokio dydžio imtyje negalima atskirti nuo atsitiktinumo. Kai mažiau nei 30 pirkimų turi pasiūlymų
duomenis, dalis neskaičiuojama visai.

## 5. Mediana ir dydžio klasės

Sutarčių vertėms vietoj vidurkio naudojama **mediana** (vidurinė vertė): keli labai dideli pirkimai vidurkį stipriai
pakeičia (10 didžiausių pirkimų sudaro nuo 26 % iki 43 % žinomos sutarčių vertės, priklausomai nuo metų). Labai didelės
vertės laikomos statistiniais nuokrypiais. Jos netaisomos ir nešalinamos, ir nėra žinoma, kad tai klaidos.

## 6. Aprėptis ir kaip lyginami metai

**Aprėptis** = pirkimų, kurie apskritai turi lauką, dalis: sutarties vertę, elektroninių pasiūlymų duomenis, pirkimo
pabaigos datą. Kiekvienas skaičius apie vertes ar pasiūlymus aprašo tik pirkimus, turinčius tuos duomenis, o ne visus
pirkimus.

Metus galima statyti vieną šalia kito (2020–2023), kai jų aprėptis panaši, o prie kiekvienos dalies rodomi `n` ir 95 %
intervalas. **2024 m. pažymėti kaip mažesnės aprėpties** (`low_coverage_year = 1`): žymiai mažesnė jų duomenų dalis turi
sutarties vertę, pasiūlymų duomenis ir pabaigos datą, o paskutiniai du mėnesiai atrodo kitaip nei likę metai (aprėptis ir
skaičiai – [data_sources.md](data_sources.md)). Duomenys nesako, kodėl. Jie rodomi su įspėjimu, neįtraukiami į išvadas
faile `docs/analysis/comparison.md` ir nelyginami su kitais metais.

## 7. Žinomi apribojimai

- **Trūkstami duomenys nėra atsitiktiniai.** Aprėptis skiriasi tarp pirkimo būdų ir kategorijų, todėl grupių skirtumas
  gali atspindėti tai, kas įrašyta, o ne tik tai, kas vyksta.
- **Datos.** `record_date` ir `tender_end_date` neturi dokumentuotos reikšmės. Ataskaitose mėnesiai yra įrašo mėnesiai,
  o ne paskelbimo ar sutarties skyrimo mėnesiai, ir trukmių neskaičiuojama.
- **Vienas kodas pirkimui** paslepia kitus mišraus pirkimo objektus.
- **Silpnesnė prielaida kai kuriais metais.** Taisyklė „didžiausia vertė pagal partiją“ remiasi prielaida, kad keli
  vienos partijos skyrimai dažniausiai kartoja vieną vertę. Partijų su keliais skirtingų verčių skyrimais 2020–2023 m. yra
  nedaug (2–12 per metus), o 2024 m. – 45; joms taisyklė gali sumažinti sutarties vertę.
- **Mažos grupės.** Grupės, turinčios mažiau nei 30 pirkimų, pažymimos, ir joms jokio konkurencijos rodiklio nerodoma.
- **Jokių paaiškinimų.** Dėsningumas duomenyse aprašomas, bet niekada nepaaiškinamas. Sutarties ir numatomos vertės
  skirtumas ar vienas elektroninis pasiūlymas pats savaime nėra pažeidimo ar kokio nors kito dalyko įrodymas.
- **Pirkėjai.** `buyer_id` yra šaltinio identifikatorius, o ne įmonės kodas. Vienas `buyer_id` skirtingais metais žymi
  dvi skirtingas organizacijas, o pirkėjai nerikiuojami pagal jokį konkurencijos rodiklį (imtys vienam pirkėjui per
  mažos).
- **Asmens duomenys (BDAR).** Tiekėjų duomenys neįkelti. Laisvo teksto pirkimų stulpeliuose (pavadinimas, aprašymas)
  gali būti žmonių vardų, todėl jie niekur nerodomi nei programoje, nei ataskaitose.

## 8. Maži skaičiai viešoje versijoje

Viešoji programa (viešasis režimas, numatytasis) skaito tik mažą viešąją duomenų bazę. Kad nedidelių pirkimų grupių
nebūtų galima perskaityti po vieną, kiekvienai lentelei, kortelei, užrašui ir diagramai, kurie skaičiuoja ar sumuoja
pirkimus, taikomos dvi taisyklės:

- **Skaičiai, mažesni nei 3, rodomi kaip „<3“.** Tai apima nulį. Dalis, kuri atskleistų paslėptą skaičių (skaičius,
  padalytas iš žinomos bendros sumos), paliekama tuščia („–“). Stulpelinėse diagramose reikšmei, mažesnei nei 3,
  stulpelis nepiešiamas.
- **Vertė (sutarčių verčių suma) rodoma tik tada, kai bent 10 grupės pirkimų turi vertę.** Kelių verčių suma yra labai
  artima vienai sutarčiai. Pirkimų skaičius lieka matomas, kad skaitytojas matytų, kodėl vertės nėra. Žinomos vertės dalys
  kaip vardiklį naudoja visą pirkėjo žinomą vertę, įskaitant paslėptas vertes, todėl rodomų dalių suma gali būti mažesnė
  nei 100 %.

Tas pats slenkstis (10) sprendžia, kurie pirkėjo CPV skyriai gauna atskirą eilutę: skyriai, turintys mažiau nei 10
pirkimų, sujungiami į „Kiti CPV skyriai“ (jų skaičiai vis tiek sudedami). Pirkėjo portfelis apima 2020–2023 m. kartu;
2024 m. rodomi tik metų raidoje, nes jų aprėptis mažesnė (žr. 6 skyrių).

Vietinis režimas (`PUBLIC_MODE=0`, pilna duomenų bazė savo kompiuteryje) rodo tikslius skaičius. Pirkimų paieška
išvardija po vieną pirkimą eilutėje ir nėra maskuojama, nes viena eilutė yra vienas pirkimas; jos suvestinių kortelėms
taikomos aukščiau aprašytos taisyklės. Statistinių nuokrypių puslapis rodo bendras sumas tikslias (tik suvestinės), o
atskirų grupių skaičius maskuoja.

Šios taisyklės aprašo, kas rodoma, o ne kas yra tiesa: jos paslepia mažus skaičius, bet jų nekoreguoja. Pirkėjo
portfelis yra užregistruotų pirkimų aprašas, o ne pirkėjo vertinimas.
