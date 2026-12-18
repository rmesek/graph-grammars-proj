# PROGRESS

Status, osoby i terminy: Issues i milestone'y na GitHubie. Tu tylko dziennik zmian —
każdy pisze wyłącznie we własnej sekcji (brak konfliktów przy merge'u).

## #1 Setup

- 2026-11-20 — uv/ruff/pytest, CI tylko na PR (lint → testy Ubuntu/Windows/macOS), model
  cp-grafu (networkx, bondy jako węzły), `Production` + `pattern()`, `graph.bisect`,
  wizualizacja matplotlib, CLI `nvb draw|list|apply`, Issues #1–#8, materiały w `docs/`.
- 2026-11-20 — automatyczna rejestracja produkcji (brak konfliktów przy równoległych PR),
  zasady zakresu PR, `gh pr update-branch` i sprzątanie po merge'u w README/AGENTS.
- 2026-11-20 — `viz.draw(graph=...)`: duże siatki (> 64 trójkątów) rysowane bez cp-grafu,
  czytelne adaptacje jak na slajdzie 27; `nvb draw|apply --graph/--no-graph`.
- 2026-11-20 — `tests/test_contract.py`: kontrakt P0–P4 (kształt, która produkcja pasuje w
  którym stanie, przekazanie `BR` i świeżych dzieci, siatka bez wiszących węzłów), każda
  produkcja sprawdzana osobno; zweryfikowany na prototypie P1–P4 i 13 celowych błędach.
- 2026-11-20 — poprawki wygody pracy zespołu po przeglądzie: podkatalogi w `viz_save` (brak
  nadpisywania rysunków), test przeciwnej orientacji w P3 (`test_contract.py`), łagodniejszy
  `ruff`, szybsze CI na PR (Ubuntu + równoległy lint; pełna matryca 3 OS na `main`),
  wyłączenie wymogu aktualnej gałęzi na `main`, `.gitattributes`, ściągawka `pattern()`/`m` i
  workflow bez `gh` w `README.md`, doprecyzowanie Issues #3–#6.
- 2026-11-20 — doprecyzowanie opisu `BR=0` na połówkach krawędzi refinacji w P3/P4 (`README.md`,
  komentarz w `tests/test_contract.py`).
- 2026-11-20 — przywrócenie zwięzłego opisu instalacji `Wymagany uv.` w `README.md` (cofnięcie
  nadmiarowego dopisku o Pythonie 3.13 z PR #14, wcześniej usuniętego w PR #10).
- 2026-11-27 — czytelniejszy rysunek `nvb.viz`: legenda pod rysunkiem pogrupowana jak na
  slajdach 17–18 (struktura grafu, element, krawędź), numer `Tn` przy szczycie trójkąta, lekkie
  osie współrzędnych z siatką.
- 2026-12-03 — dodanie typecheckera `ty` do `pyproject.toml` (grupa `dev`) i CI (`lint`) oraz
  doprecyzowanie typów (`Match` z przeciążonym `__getitem__` w `base.py`, zawężenie typów w
  `test_contract.py`, `test_p1.py` i `test_p4.py`).
- 2026-12-04 — poprawki po niezależnym audycie rdzenia i testów: ochrona `add_triangle` przed
  kolizją `next_id`, izomorfizm indukowany i pełna średnica wzorca (`nx.diameter`) bez kopii
  w `Production.matches`, odporność `viz.draw` na uszkodzone grafy testowe, walidacja
  `mesh.from_triangles`/`square` i `--mesh`/`-n` w CLI oraz uzupełnienie testów (`test_graph`,
  `test_base`, `test_p0`, `test_p2`, `test_p3`, `test_contract`, `test_viz_cli`).
- 2026-12-04 — wsparcie dla wywodów w API i CLI: `Match.triangles`, `Step` i `Production.apply_step`
  w `base.py`, kotwice per krok (`P0@0`), zapis rysunku po każdym kroku (`--steps-dir`),
  wypisywanie dopasowanych/utworzonych ID oraz wyjście z kodem `1` przy `no match` w `cli.py`.
- 2026-12-04 — czyszczenie starych PNG kroków w `--steps-dir` (bez ruszania innych plików) oraz
  aktualizacja komentarza `pytest --viz` w `README.md`.
- 2026-12-11 — porządki po niezależnym audycie przed Zadaniem 2: walidacja `NaN`/`inf`,
  zdegenerowanych trójkątów i `bool` w `mesh.py`/`p0.py`/`refine.py`; transakcyjny `on_step`
  (brak częściowych PNG przy rollbacku) i jawny błąd dla brudnego `R=1` w `refine.py`; `O(1)`
  `apply_step` w `base.py`; ochrona przed kolizją nazw w `derivations/`; skalowanie etykiet i
  kropek dla małych trójkątów (`g=4/5`) oraz `dpi=150` w `viz.py`; czysta obsługa `--at`,
  wypisywanie kroków bez `--steps-dir` i tytuły bez `n=1` dla siatek wywodów w `cli.py`; testy
  regresyjne (`test_group2_d1`, `test_refine`, `test_viz_cli`, `test_p3`) i aktualizacja dokumentacji.

- 2026-12-18 — dodanie prezentacji ze specyfikacją Zadania 3 (`docs/NewestVertex_part2Zadanie3.pdf`).

## #2 P0

- 2026-11-20 — `P0(criterion)` (domyślnie każdy trójkąt + kotwica `--at`; `contains(p)` =
  trójkąt zawierający punkt), rejestracja w CLI, `tests/test_p0.py` wg DoD — wzorzec dla
  P1–P4: oczekiwany graf budowany ręcznie i porównanie `nx.utils.graphs_equal`.

## #3 P1

- 2026-11-27 — `P1`: `R==1` ∧ `BR1..3==0` ∧ `RE1==1` → `BR1=1` na krawędzi
  refinacji (bond 1 wzorca = bond hosta z `RE=1`, dowolny `index`), `R` bez zmian;
  `tests/test_p1.py` wg DoD (złe atrybuty, brak bondu, większy graf `square(2)`, brak
  ponownego zastosowania, rysunek z przerywaną krawędzią RE, CLI `apply P0 P1`).

## #4 P2

- 2026-11-27 — `P2` (slajd 22): LHS `pattern(2, [((0, 3), (1, 3))])`, predykat
  `BR6==1 ∧ BR1..3==0 ∧ RE1==1`, RHS `BR1=1` u sąsiada (`R` bez zmian). `tests/test_p2.py`
  wg DoD na siatkach z `mesh.from_triangles(..., refinement)`: para trójkątów, złe atrybuty,
  brak krawędzi bond–bond, propagacja łańcuchem do brzegu w większym grafie, brak dopasowania
  w `mesh.square(2)`; rysunki przed/po (`--viz`). Kontrakt P2 zielony.

## #5 P3

- 2026-11-27 — implementacja `P3(Production)` (`src/nvb/productions/p3.py`: dopasowanie dwóch
  trójkątów ze wspólną krawędzią refinacji, predykat `BR6==RE6==1 ∧ BR1..3==0 ∧ RE1==1`, bisekcja
  przez `graph.bisect`, przepięcie otoczenia przez `graph.rewire` i parowanie połówek wspólnej
  krawędzi po współrzędnych), testy jednostkowe z wizualizacją w `tests/test_p3.py` oraz zielony
  `tests/test_contract.py`.

## #6 P4

- 2026-12-03 — `P4(Production)` (`src/nvb/productions/p4.py`: `pattern(1)`, predykat
  `BR1==B1==RE1==1`, bisekcja przez `graph.bisect` po indeksie hosta, dziedziczenie `B`/`BR` i
  przepięcie osadzenia przez `graph.rewire`, połączenie nowego boku wewnętrznego i usunięcie
  rodzica), testy `tests/test_p4.py` wg DoD z wizualizacją oraz zielony `tests/test_contract.py`.

## #7 Aplikacja (RefineTriangle)

- 2026-12-04 — sterowanie `RefineTriangle` (`src/nvb/refine.py`: `refine`, `refine_triangle`,
  `in_circle`) stosujące P0 po jednym elemencie i łańcuch zgodności P1–P4 na stosie z
  kotwiczeniem `at=...`; walidacja `is_compatibly_divisible` / `check_compatibly_divisible` i
  sprawdzenie zgodności siatki (brak wiszących węzłów) `is_compatible` w `src/nvb/mesh.py`;
  komenda `nvb refine` w `src/nvb/cli.py` (`--steps`, `--point`, `--circle`, `--at`,
  `--steps-dir`); `on_step` przekazuje rekord `Step(production, matched, created)`; testy
  `tests/test_refine.py` (inwariant zgodności, odtworzenie przykładu ze slajdu 27 z rysunkami,
  siatka 10k trójkątów, CLI).

- 2026-12-11 — przygotowanie sterownika i CLI pod część 2: `start_id` w `mesh.from_triangles`,
  walidacja zgodności siatki (`is_compatible`) w `nvb refine` (dopuszczająca częściowo
  podzielone acykliczne siatki startowe), powtarzalne `--at` oraz czytelna obsługa błędów
  wywodu (`exit 1`).

## Część 2 — Grupa 1

- 2026-12-11 — wywód 1 (slajd 9): siatka startowa `group1-d1` (`src/nvb/derivations/group1.py`),
  wywód sterownikiem `RefineTriangle` od `T5`
  (`uv run nvb refine --mesh group1-d1 --at 5 --steps-dir out/group1-d1`), testy
  `tests/test_group1_d1.py` porównujące każdy graf pośredni ze slajdem (ID, krawędzie, atrybuty,
  współrzędne). `P3` numeruje dzieci od rodzica z mniejszym ID, jak na slajdach 9–11.
- 2026-12-18 — wywód 2 (`docs/GRUPA1_Zadanie2.pdf`): siatka startowa `group1-d2` (T0–T7 wokół
  środka), trzy adaptacje sterownikiem: T0, T9, T16
  (`uv run nvb refine --mesh group1-d2 --at 0 --at 9 --at 16 --steps-dir out/group1-d2`); testy
  `tests/test_group1_d2.py` sprawdzają kroki i siatkę po każdej adaptacji. Produkcje i miejsca jak
  w PDF-ie; numery 8 trójkątów (T12–T15, T22–T25) są zamienione parami, bo `P3` numeruje dzieci od
  rodzica z mniejszym ID, a w PDF-ie bywa odwrotnie.

## Część 2 — Grupa 2

- 2026-12-11 — materiały do części 2 w `docs/` (`NewestVertex_part2.pdf`, `GRUPA1/2/3_Zadanie2.pdf`),
  bezkonfliktowy rejestr siatek wywodów (`src/nvb/derivations/__init__.py` + `cli.py`) oraz siatka
  startowa **GRUPA2 - Wywód1** (`group2-d1`, `T1..T7`, slajd 10) w `src/nvb/derivations/group2.py`
  z testami `tests/test_group2_d1.py`.
- 2026-12-11 — katalog `reports/` na raporty: raport P0 (`reports/p0/`), raport P2 (`reports/p2/`) i raport GRUPA2 - Wywód1
  (`reports/group2-d1/`, LaTeX + PDF; obrazki z `nvb refine --mesh group2-d1 --at 7 --steps-dir
  reports/group2-d1/steps`, PDF: `tectonic raport_g2_wywod1.tex` w tym katalogu).
- 2026-12-18 — **GRUPA2 - Zadanie 2** (`docs/GRUPA2_Zadanie2.pdf`): siatka startowa `group2-d2`
  (`T0..T5`) w `src/nvb/derivations/group2.py`, 3-etapowy wywód sterownikiem `RefineTriangle`
  (`uv run nvb refine --mesh group2-d2 --at 0 --at 7 --at 12 --steps-dir out/group2-d2`, 15 kroków
  produkcji, 6 → 16 trójkątów do generacji `g=4`) oraz pełne testy krok po kroku
  `tests/test_group2_d2.py` (porównanie każdego z 15 grafów pośrednich przez `nx.utils.graphs_equal`).
- 2026-12-18 — raport **GRUPA2 - Zadanie 2** w `reports/group2-d2/` (LaTeX + PDF; obrazki z
  `nvb refine --mesh group2-d2 --at 0 --at 7 --at 12 --steps-dir reports/group2-d2/steps`, PDF:
  `tectonic raport_g2_zadanie2.tex` w tym katalogu).
