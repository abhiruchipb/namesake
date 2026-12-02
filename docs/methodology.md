# Methodology (v1: first names, India and World)

How a typed first name becomes "about M people alive in India (or across 15 countries) share it".
The web app offers two views: **India**, and **World**, which adds up fifteen countries: India, the
US, the UK, Canada, France, Spain, Argentina, Brazil, Switzerland, Austria, Ireland, Poland, Finland, Belgium and New Zealand. Code: [`pipeline/namesake/estimate.py`](../pipeline/namesake/estimate.py) (math),
[`build.py`](../pipeline/namesake/build.py) (US), [`india.py`](../pipeline/namesake/india.py) (India),
[`births.py`](../pipeline/namesake/births.py) + [`registers.py`](../pipeline/namesake/registers.py) (the other thirteen) and [`world.py`](../pipeline/namesake/world.py) (World).
The US method comes first; [India](#india), [birth registers and censuses](#birth-registers-and-censuses) and [World](#world) follow.

## SSA births, weighted by survival

SSA publishes how many babies got each name in each year (by sex). Births are not people
alive today, so each cohort is weighted by the share still alive at its age on 1 Jul 2025
(SSA period life table):

    alive(name) = Σ_year,sex births(name, year, sex) × survival(sex, 2025 − year)

SSA omits any name/sex/year cell under 5. SSA also publishes the *total* card holders born
each year, so the population SSA covers is

    alive_all = Σ_year,sex total_births(year, sex) × survival(sex, 2025 − year)

Then `p = alive(name) / alive_all`, and `people = 341,784,857 × p`. Unlisted names keep their
real share of the denominator. This assumes the 2025 resident population has the same
first-name mix as US-born SSN holders.

## Names missing from the lists

Saying "zero people" would be wrong: you exist. Below the publication threshold, the number
of names with `c` bearers follows a power law `n(c) ∝ c^−α`. We fit `α` by maximum likelihood
on listed names above the threshold (Clauset et al. 2009). A random *person* with an unlisted
name has `c` bearers with probability ∝ `c · c^−α`. We report that distribution's median, with
its 10th to 90th percentile as the range. The cap on `c` is the most living people an unlisted
name could have: 4 births in every year and sex, weighted by survival.

Check: extending the fitted law down to c = 1 predicts how many living people hold unlisted
names. SSA's birth totals give that number directly. The build report prints both. The first
real build (SSA 1880–2025) gave 15.5M implied vs 16.0M actual (0.97×). An anchor test fails
outside 0.8–1.25×.

## Ranges and confidence (v0)

| Case | Range | Confidence |
|---|---|---|
| Listed by SSA | low ÷1.2; high (count + hidden_max) ×1.2 | high if hidden_max ≤ 20% of count, medium if ≤ count, else low |
| Not listed | 10th–90th percentile of the tail | low |

A listed name's count is a lower bound, because SSA also hides that name's own year/sex cells
under 5. `hidden_max` is the most those hidden cells could add: 4 births in each one, weighted by
survival. The 1.2 width is a judgement call, not a measurement. Backtesting replaces it.

## Known limitations

- **Immigrants.** SSA covers US-born SSN holders. About 14% of residents were born abroad,
  with a different name mix, so names common among immigrants (e.g. Mohammed, Priya) are
  undercounted.
- **Period life table.** Today's mortality is applied to older cohorts, which lived through
  higher mortality. This overstates survival for the elderly.
- **Spelling.** Exact spelling only: Aarav and Arav count separately.
- **Script.** Only Latin script for now.
- The first name is the first token after titles and initials are removed; "Last, First" is
  understood.

## Tiers

| Tier | 1 in N |
|---|---|
| Everyday Hero | < 10,000 |
| Familiar Face | 10,000 – 100,000 |
| Rare Bloom | 100,000 – 1M |
| Unicorn | 1M – 10M |
| Mythical | ≥ 10M |
| One of One | fewer than 5 people (overrides the above) |

## India

There is no official table of Indian first names, so India uses the closest public substitute:
aggregated name counts from the **2017 electoral rolls** published as the
[naampy dataset](https://doi.org/10.7910/DVN/WZGJBM) (Sood & Laohaprapanon, CC0). It holds only
counts per state, birth year and first-name spelling: no individual records. Spellings with 100 or
fewer roll entries nationally are omitted from it.

### Cleaning

- **Maharashtra and Gujarat are left out.** Their rolls put the surname in the first-name column
  (the top "first names" there are Patil, Jadhav, Patel), which would make surnames look like
  India's commonest first names.
- **Birth years after 1999 are dropped.** Everyone on a 2017 roll is an adult; later years are
  data-entry errors (about 9M entries).
- What remains: 416M roll entries, 172,081 spellings, 29 states and union territories.
  Tamil Nadu, West Bengal and Telangana are not in the dataset, and Karnataka only partly.

### Matching by sound, not spelling

The rolls are transliterated from Indian scripts in two styles: ordinary English spellings
(Delhi, Kerala, Andhra: "rajesh") and a machine scheme (UP, Bihar, Punjab, Odisha: "raajes",
"samjay", "paramajeeth"). Nobody types "raajes", so both the rolls and the typed name are folded to
a **sounds-alike key** ([`fold.py`](../pipeline/namesake/fold.py)): aspiration dropped (sh→s, th→t),
long vowels shortened, o/u and e/i merged, f and p merged (the machine scheme writes f as "ph":
Irfan = iraphaan, Asif = aasiph), the inherent "a" between consonants dropped
(Paramjit = paramajeeth), and spellings of Muhammad (including the rolls' "Mo.") merged.
The 172,081 spellings fold to 80,227 names. The fold is lossy on purpose: it merges real variants
(Priya/Priyaa, Pooja/Puja) and occasionally two different short names. The browser runs an
identical TypeScript port, checked against 3,000 real roll spellings.

### Estimate

For each birth year on the rolls, a name's share of that year's roll entries is multiplied by the
number of Indians of that age alive in mid-2025 ([UN World Population Prospects 2024](https://population.un.org/wpp/),
1,463,865,527 people in total). That handles deaths since 2017 and the different sizes of each age group.

The rolls stop at people born in 1999, but **43% of India is 25 or younger**. Their share of each
name is projected from adults born 1985-98. This is the weakest part of the estimate: a name that
only became popular after 2000 (Aarav, Vihaan) is badly undercounted.

**Maharashtra's under-25s are measured instead** (9.28% of India: 112.4M of 1,210.9M in Census 2011).
The Maharashtra CET Cell publishes, per institute, who was allotted an engineering or pharmacy seat
(CAP Round I), with each student's name and gender. [`scripts/cet_names.py`](../pipeline/scripts/cet_names.py)
reads those PDFs in memory and keeps only first-name counts per sex for names held by 5+ students,
plus the total students of each sex; no name, record or PDF is ever saved. A name's share among CET
girls is applied to Maharashtra's girls under 25, and its share among boys to the boys (the lists
are two-thirds boys). The other 90.7% of India's under-25s keep the projection.

The lists read "SURNAME OWN-NAME FATHER'S-NAME": on 2024 engineering the 2nd word matches the
student's gender 97% of the time, the 1st and 3rd about 65%. Many 2025 rows read "OWN-NAME
FATHER'S-NAME SURNAME"; those are found by checking which end is a given name on the voter rolls
(common there and 85%+ one gender), and for girls, a female name followed by a male one. A check: in
a clean list about 3% of students hold names shared evenly by girls and boys (surname- or father's-
name-like); reading the 2nd word everywhere gave 15.6% on 2025 lists, the rule gives 4.6%.

The effect is large for names of this generation: Sanskruti went from 63 (not in the rolls at all)
to about 200,000, Vaishnavi from 31,000 to 880,000, Sakshi from 290,000 to 1.1M. It rests on students
born around 2005-07 who took an engineering or pharmacy CET, applied to every Maharashtrian under 25:
names given mostly to younger children, or rarely to science students, are still off.

**Delhi's children aged 0-13 are measured too** (1.39% of India: 16.8M of 1,210.9M in Census 2011).
The Directorate of Education publishes every child selected in the computerised draws of lots for
EWS, DG and CWSN seats in private schools (Nursery, KG, Class 1) and for EWS freeship seats in
Classes 2-9: for session 2026-27, 26 lists and 60,958 children. [`scripts/dl_ews_names.py`](../pipeline/scripts/dl_ews_names.py)
reads them in memory and keeps only first-name counts for names held by 5+ children, plus the total;
a child selected in two draws is counted once. The lists are scans with an OCR text layer: 44 of
61,178 rows could not be read. They have no sex column; names are given one (see "Lists without sex"
below), which puts the lists at 41% girls. Delhi's 14-25-year-olds keep the projection, and its adults are on the rolls.

The lists cover only children from families that qualify for these seats (low income, or a
disadvantaged group, or a disability), mostly aged 2-6. Names of this generation move a lot:
Ayansh went from 63 (not in the rolls) to about 34,000, Advik from 63 to 15,000, Shivansh from 12,000
to 64,000, Aarav from 14,000 to 59,000. Rajesh dropped 0.4%, because Delhi's children no longer get
the adults' projection. Every one of those numbers comes from Delhi alone: the same names elsewhere
in India, outside Maharashtra, are still missed.

**Uttar Pradesh's under-25s are measured from NEET counselling lists** (16.5% of India: 199.8M of
1,210.9M in Census 2011). DGME UP publishes every candidate registered for each round of its MBBS/BDS
counselling, with the candidate's own name first. [`scripts/neet_names.py`](../pipeline/scripts/neet_names.py)
reads all five 2026 round lists in memory, counts a candidate on several lists once (33,900 candidates;
42 rows unreadable), and keeps first-name counts for names held by 5+ candidates, plus the total. Only
the name is read: the category columns are never used. The lists have no sex column; by name (below)
they are 47% girls.

The lists are not UP alone. Candidates from other states can take private-college seats: about 10%
are marked as other-state reserved categories, and other-state general candidates can't be told apart.
Most come from neighbouring Hindi-speaking states. More importantly, NEET candidates come from
families that can prepare for a medical entrance exam, so names more common in poorer and rural
families are undercounted, and that undercount now applies to 104M young people.
**Madhya Pradesh's under-25s are measured the same way** (6.0% of India: 72.6M in Census 2011), from
the six 2025 merit lists DME MP publishes (2026's are not up). These lists do carry sex and MP
domicile, so girls' and boys' shares are kept apart and the 1,295 candidates from other states are
left out: 15,198 MP candidates remain (54% girls), and 182 rows whose name wraps onto the next line
could not be read. Khushi went from 960,000 to 1.25M, Harshita from 870,000 to 1.19M.

**Jharkhand's under-25s too** (2.7% of India: 33.0M in Census 2011), from JCECEB's state-quota lists
for six years of NEET (2021-2026; All India and NRI lists, open to other states, are skipped). They
carry sex and date of birth, so a candidate who sat NEET in several years (a new roll number each
time) is counted once, by first name and birth date: 15,349 candidates (57% girls), born about
2000-2009. About 5% of rows could not be read. Shreya went from 1.70M to 1.83M.

**Tamil Nadu's under-25s too** (6.0% of India: 72.1M in Census 2011), the state the voter rolls lack
entirely. The DME publishes the 2026 MBBS/BDS provisional rank lists with names: the government-quota
and 7.5% government-school lists are Tamil Nadu candidates (management quota, open to other states,
is skipped). 34,650 candidates; about 5% of rows could not be read. The community column only marks
where the name ends and is never read. Initials ("S PRIYA", "PRIYA S") are skipped, as on the page.
Tamil names were close to absent before: Harini went from 5,700 to 250,000, Dharshini from 63 (not in
the data) to 230,000, Janani from 33,000 to 190,000.

**Lists without sex** (Delhi, UP, Tamil Nadu, Haryana) are split into girls and boys by name, because a list that
leans to one sex would otherwise give that sex's names too much weight (NEET lists lean female, Delhi's
lotteries male). A name's sex comes from the voter rolls (500+ entries, 85%+ one sex) or, failing that,
from the lists that carry sex themselves (Maharashtra, MP, Jharkhand, Rajasthan; 10+ holders, 85%+ one
sex), never from a list split this way. Names of unknown sex are split in the list's own ratio, which
leaves their share of the list unchanged. By name, Delhi's lists are 42% girls, UP's 47%, Tamil Nadu's
55%. Unknown-sex names are 42%, 34% and 64% of candidates: in Tamil Nadu mostly names the rolls don't hold.

**Rajasthan's under-25s too** (5.7% of India: 68.5M in Census 2011), from every 2026 merit list in the
counselling board's public notifications. They carry sex and the candidate's home state: 3,131
candidates from other states are left out, leaving 15,463 (47% girls); 8 rows could not be read.
Khushi went from 1.35M to 1.67M, Harshit from 1.31M to 1.64M.

**Gujarat's under-25s too** (5.0% of India: 60.4M in Census 2011), whose voter rolls can't be used at
all. ACPUGMEC's "General Merit List" for each 2026 MBBS/BDS round ranks every candidate; the
per-category lists are subsets and are never opened, and the category rank printed on some rows only
marks where the name starts. A girl's row ends in a glued-on "F" (girls' given names lean that way 3 to
1); when the last word is a known boy's name ending in F (Ashraf, Latif), the F is kept as part of it. Rows mix "SURNAME OWN FATHER" with "OWN FATHER SURNAME", so
the own name is picked as for Maharashtra's CET lists, plus two-word names ("MAHI CHAUDHARI"), in two
passes: words the first pass finds held evenly by girls and boys (Chaudhary, which the rolls also hold
as a given name) are treated as surnames the second time. Names shared evenly by girls and boys then
hold 1.1% of candidates (Patel and Chaudhari led the list before). 15,651 candidates (56% girls); about
4% of rows could not be read. Gujarati names had been near absent: Hetvi went from 4,500 to 113,000,
Dhruvi from 23,000 to 159,000, Het from 34,000 to 162,000. Gujarat's adults are still not counted: its
rolls stay excluded.

**Punjab's and Haryana's under-25s too** (2.3% and 2.1% of India: 27.7M and 25.4M in Census 2011).
BFUHS publishes each 2026 MBBS/BDS round's merit list with sex and an "eligible for 85% state quota"
column, which marks Punjab's own candidates: 590 others are left out, leaving 5,511 (69% girls). Later
rounds' lists wrap a row over up to two lines; 664 rows still could not be read, most of them
candidates already counted from round 1. Haryana's UHSR posts a "merit list cum allotment" per round
with no sex column (split by name: 58% girls) and no domicile column, so like UP's it includes some
candidates from other states; 7,930 candidates. Only the first words after the registration number are
read; the category, course and college that follow never are. Punjabi names had been thin:
Jashanpreet went from 63 (not in the data) to 70,000, Gurleen from 11,000 to 109,000, Harleen from
11,000 to 58,000.

**Andhra Pradesh's under-25s too** (4.1% of India: 49.4M, the state as it has been since Telangana
split off in 2014). Dr NTR UHS publishes the 2026-27 MBBS/BDS merit lists for the competent-authority
quota, the state's own seats, with sex and local area; the 490 non-local (APNL) candidates are left
out, leaving 14,029 (59% girls); 934 rows could not be read. Telugu names put the family name first
("GORANTLA SAI DEEPAK"), so the own name is the first full word after it (an initial standing for the
family name is skipped). Compound given names count under their first word, as the page reads what
people type, and some of those lead names are shared by girls and boys (Sai, Venkata, Naga, Satya):
they make up most of the 10% of candidates holding evenly shared names. Without them it is 3.1%, of
which Reddy, Shaik and Gari (own-name-first rows) are about 0.8%. Sai went from 630,000 to 1.36M,
Jahnavi from 60,000 to 163,000, Hasini from 45,000 to 112,000.

**Telangana's under-25s too** (2.9% of India: 35.0M in Census 2011), a state the voter rolls lack.
KNRUHS's 2026-27 MBBS/BDS merit lists for the competent-authority quota (the state's own seats) carry
sex as F/M; the category codes after it are never read. 18,527 candidates (73% girls); 131 rows could
not be read. Names are read surname first as for Andhra Pradesh, which suits Telugu names but not every
Muslim name: in "MOHAMMED ABDUL RAHMAN" Mohammed is taken as the family name, so such rows count as
Abdul. One exception is made: a two-word name ending in a women's honorific (Begum, Bee, Bi, Khatoon,
Khanam, Unnisa) is read own name first ("FATIMA BEGUM"), or Begum alone would have gained 74,000. A
general picker that checks which end is a given name was tried and did no better here (the rolls hold
Begum as a given name too). Fatima went from 545,000 to 779,000, Sahasra from 19,000 to 76,000, Sai
from 1.36M to 1.91M.

**Measured states lower Muhammad.** NEET lists hold fewer Muhammads than the adults' projection gave
those states' young, so each NEET state lowers India's Muhammad count (21.5M to 20.5M with Rajasthan,
Gujarat, Punjab and Haryana).
Some of that may be real, but NEET candidates under-represent poorer families, and so likely Muslim
families too. In World, Maria (21.6M) now edges out Mohammed (21.3M).

Tried and dropped: **Karnataka** (KEA's public NEET score list and seat-allotment lists carry roll
numbers, ranks and colleges but no names) and, for now, **West Bengal** (WBMCC's PDFs use a font with no
character map, so the text reads as glyph numbers and would need OCR; only later-round lists are still
up).

The effect of UP is large: Anshika went from 79,000 to 740,000, Ananya from 100,000 to 680,000, Aditya
from 860,000 to 2.0M. Rajesh fell 8%, because UP's young no longer get the adults' projection.

Omitted spellings (≤100 roll entries) are handled with the same Zipf tail fit as the US
(alpha 1.70): they hold about 6.5% of people, and a name not found gets a low-confidence tail range.

### Ranges and confidence

India is never "high" confidence.

| Confidence | When | Range |
|---|---|---|
| medium | at least 2,000 roll entries, and under half the estimate is projected children | count ÷ 1.5 to (count + projected children) × 1.5 |
| low | otherwise | count ÷ 2.5 to (count + projected children) × 2.5 |

The upper bound allows the projected children to be twice what the adults suggest.

### Known limitations (India)

- A 2017 snapshot of adults; children are projected, not measured.
- **Young names outside Maharashtra, UP, MP, Jharkhand, Tamil Nadu, Rajasthan, Gujarat, Punjab, Haryana, Andhra Pradesh, Telangana and Delhi, and older Gujarati names, can be missing outright.**
  A name given mostly after 2000 outside those twelve, or held mostly by Gujarat's adults (whose rolls are unusable), may
  have no spelling above the 100-entry cut, and then gets the "not in the data" estimate (about 60
  people), which is not a count. Abhiruchi shows only its older bearers in UP, MP and Bihar (176 roll
  entries). Aarav, India's top boy's name of the 2010s, comes out at about 170,000, from Delhi's
  children and UP's NEET candidates. Engineering admission results in UP, MP, Tamil Nadu and
  Karnataka show only after a student logs in (their NEET merit lists are public), and Delhi's college and private-school nursery
  lists are login-only or scattered over 1,741 school websites with no index.
- naampy's native-script file (`in_rolls_state_year_native_fn_naampy_x10_en`, spellings with more than 10
  entries per state) was tried on 1 Dec 2026 and not adopted. It doubles the distinct names, but
  only for 9 northern states, and its machine transliteration loses common typed names
  (Vikas → "vicks", Jaya, Vinay, Gudiya, Janaki) and drops the rolls' 2.4M "Mo." (Mohammad) entries.
  On 76 common northern names it matched typed spellings better 6 times and worse 9 times.
- Five large states are missing or partial, so regional names from the South and East
  (Murugan, Senthil) are undercounted, while northern names are slightly overcounted.
- Transliteration noise survives folding for some spellings (Hanumantha vs hanamamtha).
- Surnames used as first names in other states are counted as first names.
- Names are never used to infer caste, religion or community, and no such fields are read.

## Birth registers and censuses

Thirteen countries publish official name lists. Birth registers count babies per exact spelling, year
and sex; census and population-register snapshots count people alive on one date. Switzerland's
list is both: residents on one date, broken down by birth year.

| Country | Source | Kind | Years used | Leaves out | People covered | Confidence |
|---|---|---|---|---|---|---|
| UK | ONS (England and Wales) | births | 1996-2025 | under 3 a year | 24.5M of 69.6M (35%) | up to high |
| | NRS (Scotland) | births | 1996-2023 | nothing | | |
| | NISRA (Northern Ireland) | births | 1997-2025 | under 3 a year | | |
| Canada | Statistics Canada (17-10-0147) | births | 1991-2025 | under 5 a year | 16.3M of 40.1M (41%) | up to high |
| France | INSEE, Fichier des prénoms | births | 1926-2025 | under 5 a year | 66.6M (all) | up to high |
| Argentina | RENAPER via datos.gob.ar | births | 1926-2015 | nothing | 39.9M of 45.9M (87%) | medium at most |
| Spain | INE, residents on 1 Jan 2025 | snapshot | - | under 20 people | 47.9M (all) | up to high |
| Brazil | IBGE 2022 census (Nomes no Brasil API) | snapshot | - | under 20 people nationally | 212.8M (all) | up to high |
| Switzerland | BFS STATPOP, residents on 31 Dec 2025 by birth year | residents | 1926-2025 | names with under 3 residents | 9.0M (all) | up to high |
| Austria | Statistik Austria (OGDEXT_VORNAMEN_1) | births | 1984-2025 | names given once in 1984-2025 | 4.2M of 9.1M (46%) | up to high |
| Ireland | CSO (VSA50 boys, VSA60 girls) | births | 1964-2025 | under 3 a year | 4.3M of 5.3M (81%) | up to high |
| Poland | PESEL register, 20 Jan 2026 (dane.gov.pl) | snapshot | - | under 2 people per sex | 38.1M (all) | up to high |
| Finland | DVV population register, 4 Aug 2026 | snapshot | - | under 5 people per sex | 5.6M (all) | up to high |
| Belgium | Statbel, residents on 1 Jan 2017 by municipality | snapshot | - | under 5 people in a municipality | 11.8M (all) | medium at most |
| New Zealand | DIA birth registrations | births | 1926-2025 | under 10 a year | 5.3M (all) | medium at most |

### Estimate

    share(name, year) = babies given the name that year / all babies born that year
    people(name)      = Σ_year share × people of that age alive in mid-2025 (UN WPP 2024)

UN population by age handles deaths and migration since birth, assuming migrants share the name
mix of babies born there. A snapshot has one "year": its shares apply to the whole mid-2025
population. Years stop at age 99, because the UN groups everyone 100+ together.

A multi-word given name counts under its first word, because that is what the app reads from what
people type: Spain's "MARIA CARMEN" and Argentina's "Juan Manuel" count as Maria and Juan. That makes
Maria Spain's top name (about 5M), as Spanish speakers would expect.

UK years combine whichever nations' lists exist: England and Wales are about 89% of UK births, so
1996 (England and Wales alone) and 2024-25 (no Scottish list loaded) still give UK shares. Scotland's
list goes back to 1974, but on its own it can't stand in for the whole UK.

**Only the covered cohorts count.** The UK, Canadian, Austrian and Irish lists start in 1996, 1991,
1984 and 1964, and Argentina's stops in 2015, so each counts only the people born in its years. "1 in N" compares like
with like, but older UK and Canadian names (Margaret, Gérard) are absent or rare.

### People the lists leave out

"All babies born that year" includes the ones with omitted names. Their number is estimated per list
with the same Zipf fit as the US, from the names each list does publish. Scotland's complete lists
test it: cut at 3 like England's, the fit predicts 0.92× the babies actually below the cut.
Estimated omissions: 1.30M of 19.4M babies in England and Wales, 95k of 682k in Northern Ireland,
1.60M of 12.8M in Canada, 8.4M of 83.2M in France, 2.9M of 47.7M in Spain, 221k of 3.83M in Ireland,
135k of 44.2M in Poland, 91k of 5.50M in Finland.

Switzerland and Austria list every name down to a single person per year and leave out only names
that are rare overall (under 3 Swiss residents; given once in Austria since 1984). The fit says that
is about 0.3% of people, but the real gap is ten times that: the Swiss lists hold 8.86M of the
9,127,100 residents STATPOP counted on 31 Dec 2025, 2.9% short, and Austria's 2021-24 lists are
2.5-2.9% short of its live births (86,078; 82,627; 77,605; 77,238). Switzerland therefore uses the
known total. Austria can't: its 1984-2009 lists cover citizens only, whose births
aren't published, so it is treated as complete and its counts run about 3% high, inside the range.
A Swiss name in no list has at most 2 residents. (Statistics Canada's
"proportion" column is a share of the *listed* names only, so it can't give real birth totals.)

Brazil's census total can't be used the same way: of its 203.1M residents, about 8M (3.9%) were
imputed by IBGE without a name. The list holds 190.0M; the fit puts 4.3M under the cut of 20, close
to the ~5M gap left once the imputed are set aside, so the fit is used (tail check 1.17×).

### Country caveats

- **Brazil** is the 2022 census (residents on 1 Aug 2022), read from IBGE's public names API by
  `scripts/ibge_names.py`, per sex, every name held by 20+ people. Babies born since (about 3% of
  Brazilians) are assumed to share the 2022 mix. It replaced the 2010 census, which missed 1 in 5.
- **Argentina's** yearly totals don't track births: 1990-96 list 1.1-1.35M names a year against
  about 700k births, and 1980, 1997 and 2009 hold half the usual number of distinct names. No name is
  double-counted across accent forms (under 0.1% of any year), so shares within a year are used, but
  never at high confidence.
- **Poland's** PESEL register lists 44.1M people against 38.1M residents (UN): it also holds Poles
  living abroad and foreigners given a PESEL number, most recently Ukrainians. Only shares are used,
  so their names count toward Poland's mix.
- **Belgium** is a 2017 snapshot counted per municipality: a name held by under 5 people in a
  municipality is left out there, so the lists hold 8.85M of the 11,322,088 legal residents. The known
  total sets the denominator; the 2.47M left out are not added to any name. A name spread thinly
  (Aarav) is undercounted and can hide up to 4 people in each of 588 municipalities per sex, which
  the range carries. Nobody born since 2017 is in it. Medium confidence at most.
- **New Zealand** lists only names given 10+ times a year, which hides about 45% of babies born in
  the 2020s (about 12% in 1950). Those hidden babies are estimated with the Zipf fit, which against approximate
  published birth counts (about 49k in 1950, 64k in 2010, 58k in 2024) is within 4% for 1950-2010 but about 12% high for 2020 and 25% high for 2024.
  So names given mostly since 2015 come out up to 20% low. Yearly birth totals would fix it, but
  Stats NZ offers them only as an interactive Infoshare export. A few rows of the file use other
  encodings than its code page 850; the four that change a name (Björn, Esmé, Zoé, Kōwhai) are
  mended in `registers.DIA_FIXES`. Medium confidence at most.
- **Finland's** register list covers Finnish citizens (5.4M of 5.6M residents); foreign residents'
  names are assumed to follow the same mix.
- **Austria's** lists for 1984-2009 cover babies with Austrian citizenship only; from 2010 every
  baby. Spellings are normalised by Statistik Austria.

Ranges and confidence follow the US rules (`hidden_max` = up to threshold − 1 in each list a name is
missing from). For a name in no list, the tail check is looser than the US one (Zipf-implied vs
estimated unlisted people runs 0.2× to 1.9× here, against 0.97× for the US), so those ranges are
rough. They are always low confidence.

## World

World adds the fifteen countries together: **2.29B people**, 28% of the world's 8.23B (UN WPP 2024).
It is not a global estimate. No dataset counts first names for the other 72%, and stretching fifteen
countries to cover them would mostly be guesswork. The page says "across 15 countries" (the count
comes from the data) but, by choice, never names them; this document does.

### Spelling or sound

The fourteen non-Indian countries ("the West" below) publish exact spellings; India's rolls can only
be matched by sound. Applying India's sounds-alike key to Western names would merge different
names: Paul/Paula, Eric/Erica, Joe/Zoe, Alexander/Alexandra. Measured on the US, UK and Canada lists,
a third of people would get a different name's count mixed into theirs. So World keeps exact spellings for the West and adds
India's people per sound. **Whichever side holds more people with a sound decides:**

- **India holds more** (Priya, Rajesh, Mohammed, Aisha): spellings are transliterations, so every
  spelling gets all of India's people with that sound, as in India mode. Priya and Priyaa both get
  every Indian Priya.
- **The West holds more** (Paul/Paula, Mary/Maria, Sarah/Sara): India's people with that sound are
  shared out over the Western spellings in proportion to their Western counts, so India's "pul"
  (1.04M people, mostly Paul and Phool) is split between Paul and Paula by how common each is in the West.

A spelling no Western list has (Raajes) gets India's count alone. A country that doesn't list a name
adds 0 to the count but its unlisted ceiling to the high end of the range. Confidence is the
confidence of the largest part. A name in no list anywhere gets each country's unlisted estimate,
added up (about 530 people, 33-3,300).

### Rank and rarer-than

Full shares overlap: an Indian Priya counts toward Priya and Priyaa. Rank and "rarer than X% of
people" therefore use a separate split in which every Indian sound is shared out by Western counts.
In that split each person is counted exactly once (a build check enforces it). A name's World count
is compared against those shares.

### Known limitations (World)

- Every limit of the countries above, including the people the UK, Canadian and Argentine lists
  don't reach and Brazil's children born since August 2022.
- 72% of the world is not covered: China, Indonesia, Pakistan, Nigeria, Bangladesh, Mexico, Germany
  and more. None publishes first-name counts we could find. Australia was considered: its states and
  data.gov.au publish only top-100 lists, which can't give a count for any name outside the top 100.
- Official lists that exist but aren't used: Czechia's interior ministry stopped publishing counts
  after 2016; Sweden's SCB stopped in 2024; Denmark offers only a per-name search; Norway lists only
  names with 200+ bearers.
- Also checked and left out (Dec 2026): Pakistan, Afghanistan, Sri Lanka and the UAE publish no
  first-name counts; Nepal's voter roll is a per-person search site with anti-scraping traps, so it
  isn't bulk-collected; Israel's full list (CBS, 1949-2024) is in Hebrew and Arabic script only;
  Argentina's 2012-2024 list counts every given name separately, so first names can't be told from
  middle names; the Netherlands, Italy and Germany offer per-name search or city lists only; Latvia's
  statistics site didn't respond.
- Countries without official lists are never filled in from social-media profiles: those count
  accounts, not people, and can't give ages.
- Where India and the West hold similar numbers of a sound (Omar: 150k vs 153k), a small change in
  either can flip the rule.
