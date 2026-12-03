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

## #2 P0

- 2026-11-20 — `P0(criterion)` (domyślnie każdy trójkąt + kotwica `--at`; `contains(p)` =
  trójkąt zawierający punkt), rejestracja w CLI, `tests/test_p0.py` wg DoD — wzorzec dla
  P1–P4: oczekiwany graf budowany ręcznie i porównanie `nx.utils.graphs_equal`.

## #3 P1

## #4 P2

- 2026-11-27 — `P2` (slajd 22): LHS `pattern(2, [((0, 3), (1, 3))])`, predykat
  `BR6==1 ∧ BR1..3==0 ∧ RE1==1`, RHS `BR1=1` u sąsiada (`R` bez zmian). `tests/test_p2.py`
  wg DoD na siatkach z `mesh.from_triangles(..., refinement)`: para trójkątów, złe atrybuty,
  brak krawędzi bond–bond, propagacja łańcuchem do brzegu w większym grafie, brak dopasowania
  w `mesh.square(2)`; rysunki przed/po (`--viz`). Kontrakt P2 zielony.

## #5 P3

## #6 P4

## #7 Aplikacja (RefineTriangle)

## #8 Notebook
