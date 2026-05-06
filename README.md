# New Point What-If Simulator

CLI do analizy geograficznej dostępności punktów InPost. Projekt korzysta z prawdziwego publicznego API InPost, domyślnie skanuje pełnomiejski obszar Krakowa i pokazuje, gdzie hipotetyczny nowy punkt najbardziej skróciłby dystans do najbliższego punktu odbioru.

Najważniejszy artefakt to interaktywny raport Plotly HTML:

- `scan` generuje mapę rankingu kandydatów i automatyczne before/after dla najlepszego punktu,
- `simulate` pozwala ręcznie wygenerować before/after dla dowolnego punktu.

To nie jest pełny model site selection. To uczciwy symulator geograficzny: liczy odległość, a nie popyt, koszty ani potencjał biznesowy.

## Problem

Pytanie „gdzie postawić nowy punkt?” jest biznesowo złożone. Do dobrej decyzji potrzebne byłyby dane o populacji, popycie, kosztach, ruchu pieszym, dostępności lokali, ograniczeniach operacyjnych i kanibalizacji istniejących punktów.

Ten projekt celowo rozwiązuje węższy problem:

> Jeśli rozważamy dodanie punktu w danym obszarze, które lokalizacje najbardziej poprawiają czysto geograficzną dostępność?

## Co Projekt Robi

- pobiera prawdziwe punkty InPost z `GET https://api-global-points.easypack24.net/v1/points`,
- filtruje dane dla miasta, domyślnie `Kraków`,
- cache'uje odpowiedzi API i geokodowania w `.cache/`,
- tworzy regularną siatkę testową w wybranym bbox,
- liczy dystans każdej komórki siatki do najbliższego istniejącego punktu,
- komendą `scan` testuje wiele kandydatów, tworzy ranking top lokalizacji i automatycznie symuluje najlepszego,
- komendą `simulate` pokazuje efekt before/after dla wybranego punktu,
- obsługuje nowy punkt jako GPS albo adres przez Nominatim/OpenStreetMap,
- zapisuje CSV, JSON i interaktywną mapę Plotly HTML.

## Czego Projekt Nie Robi

- nie przewiduje popytu,
- nie uwzględnia populacji ani gęstości zabudowy,
- nie analizuje kosztów ani dostępności lokali,
- nie liczy dojścia pieszo po sieci ulic,
- nie mówi „tu na pewno należy postawić punkt”,
- nie zastępuje procesu site selection.

Ranking kandydatów oznacza tylko: „w tej regularnej siatce ten punkt ma najlepszy zbalansowany wynik geograficznej poprawy dostępności”.

## Szybki Start

Wymagania: Python 3.11+.

```powershell
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -e ".[dev]"
```

Krok 1: znajdź najlepszych kandydatów dla pełnomiejskiego presetu Krakowa:

```powershell
inpost-what-if scan `
  --city "Kraków" `
  --grid-step-m 500 `
  --candidate-step-m 500 `
  --max-existing-distance-m 2000 `
  --distance-cap-m 2000 `
  --score-mode balanced
```

Wynik w terminalu wygląda tak:

```text
Top kandydaci
- #1: ... | score ... m | ważona poprawa ... m | surowa ... m | max ... m | komórki ... (...)
- #2: ... | score ... m | ważona poprawa ... m | surowa ... m | max ... m | komórki ... (...)
- #3: ... | score ... m | ważona poprawa ... m | surowa ... m | max ... m | komórki ... (...)
```

Powstaną pliki:

- `output/krakow_candidate_scan_candidates.csv`,
- `output/krakow_candidate_scan_summary.json`,
- `output/krakow_candidate_scan_map.html`,
- `output/krakow_best_candidate_what_if_map.html`,
- `output/krakow_dashboard.html`.

Najprościej otworzyć połączony dashboard:

```powershell
start output\krakow_dashboard.html
```

Krok 2: uruchom before/after dla najlepszego kandydata:

```powershell
inpost-what-if simulate `
  --city "Kraków" `
  --new-lat 50.012576 `
  --new-lon 19.860000 `
  --grid-step-m 500
```

Powstaną pliki:

- `output/krakow_what_if_grid.csv`,
- `output/krakow_what_if_summary.json`,
- `output/krakow_what_if_map.html`.

Mapy można też otworzyć osobno:

```powershell
start output\krakow_candidate_scan_map.html
start output\krakow_best_candidate_what_if_map.html
```

## Wariant Z Adresem

```powershell
inpost-what-if simulate --new-address "Czerwone Maki 33, Kraków"
```

Adres jest geokodowany przez Nominatim/OpenStreetMap i cache'owany. GPS jest bardziej deterministyczny, dlatego przykłady rekrutacyjne używają współrzędnych.

## Jak Czytać Wynik

`scan` odpowiada na pytanie: „które punkty kandydackie w tym obszarze dają najlepszy zbalansowany wynik dostępności?”.

Domyślny ranking nie sortuje już po samej pustce w sieci. Używa `score-mode balanced`, czyli:

- liczy surową poprawę dystansu,
- odrzuca kandydatów zbyt daleko od istniejącej sieci przez `--max-existing-distance-m 2000`,
- przycina ekstremalne dystanse przez `--distance-cap-m 2000`,
- waży komórki siatki proxy urbanizacji: im bliżej istniejącej sieci InPost, tym większa waga,
- zachowuje surowe metryki w CSV/JSON, żeby wynik był audytowalny.

`simulate` odpowiada na pytanie: „co dokładnie zmienia się po dodaniu jednego konkretnego punktu?”.

Najważniejsze metryki:

- `mean_reduction_m` - średnia redukcja dystansu na całej siatce,
- `weighted_mean_reduction_m` - średnia redukcja ważona proxy urbanizacji,
- `score_m` - metryka używana do rankingu kandydatów,
- `nearest_existing_distance_m` - dystans kandydata do najbliższego istniejącego punktu, używany jako filtr kontekstu sieci,
- `median_reduction_m` - mediana redukcji, często `0`, bo nowy punkt działa lokalnie,
- `max_reduction_m` - największa pojedyncza poprawa,
- `new_point_nearest_pct` - procent komórek, dla których nowy punkt stał się najbliższy.

Przykładowy wynik `simulate` dla najlepszego kandydata z demo:

```text
Wynik symulacji
- Komórki siatki: 72
- Istniejące punkty: 764
- Średni dystans przed: 370 m
- Średni dystans po: 347 m
- Średnia redukcja: 23 m
- Mediana redukcji: 0 m
- Maksymalna redukcja: 1019 m
- Nowy punkt najbliższy dla: 3 komórek (4.2%)
```

## Raporty Plotly

Projekt nie ma osobnego serwera dashboardowego. Dashboardem są statyczne, interaktywne pliki HTML Plotly:

- `krakow_candidate_scan_map.html` - mapa kandydatów w granicy miasta z OpenStreetMap, kolor oznacza średnią poprawę,
- `krakow_best_candidate_what_if_map.html` - automatyczne before/after dla najlepszego kandydata,
- `krakow_what_if_map.html` - before/after wygenerowane ręcznie przez `simulate`,
- `krakow_dashboard.html` - prosty widok łączący ranking i before/after.

Gotowe przykładowe raporty są w `examples/sample_output/`.

## Algorytm

1. Pobierz punkty z API InPost dla miasta.
2. Odrzuć punkty bez współrzędnych oraz punkty inne niż `Operating`.
3. Użyj bbox z CLI albo pełnomiejskiego presetu Krakowa jako zakresu startowego.
4. Domyślnie pobierz poligon miasta z OpenStreetMap/Nominatim i przytnij siatkę do granicy miasta. Można to wyłączyć przez `--no-city-boundary`.
5. Wygeneruj regularną siatkę testową. Domyślny krok 500 m jest kompromisem: ma interpretację lokalnej dostępności pieszej i nadal pozwala szybko wygenerować raport dla całego miasta.
6. Zbuduj `BallTree` na istniejących punktach z metryką `haversine`.
7. Policz dystans każdej komórki siatki do najbliższego istniejącego punktu.
8. Zbuduj proxy wagi komórek: komórki bliżej istniejącej sieci InPost dostają większą wagę niż odległe puste obrzeża.
9. Dla `scan`: potraktuj komórki siatki kandydackiej jako możliwe nowe punkty i policz poprawę dla każdego kandydata.
10. Odrzuć kandydatów dalej niż 2000 m od istniejącego punktu, żeby ranking nie wybierał pustych obrzeży miasta.
11. W rankingu kandydatów domyślnie zastosuj cap 2000 m, żeby pojedyncze skrajne obrzeża nie zdominowały średniej poprawy.
12. Sortuj kandydatów po `score_m`, czyli ważonej poprawie w trybie `balanced`.
13. Dla `simulate`: dodaj jeden wskazany punkt i policz `min(dystans_przed, dystans_do_nowego_punktu)`.
14. Zapisz ranking, metryki i mapę Plotly.

## Decyzje Techniczne

- **Python 3.11+**: prosty ekosystem do CLI i analizy danych.
- **httpx**: klient HTTP do API InPost i Nominatim.
- **pandas/numpy**: tabele wynikowe i wektorowe liczenie dystansów.
- **scikit-learn BallTree**: szybkie nearest-neighbor z haversine.
- **Plotly HTML**: interaktywny raport bez uruchamiania aplikacji webowej.
- **Typer**: czytelne CLI.
- **pytest**: testy logiki geograficznej, siatki, symulacji i rankingu kandydatów.
- **JSON cache**: proste, jawne cache'owanie odpowiedzi API.

## Kompromisy Pod Limit 16 Godzin

- Ranking kandydatów jest geograficzny, nie biznesowy.
- Siatka jest regularna, nie ważona populacją. To neutralne próbkowanie przestrzeni, a nie model rozmieszczenia mieszkańców.
- Odległość to haversine, nie realna trasa piesza.
- Ranking kandydatów używa domyślnego capu 2000 m, bo po pewnym dystansie wynik ma oznaczać „duża luka dostępności”, a nie liniowo nagradzać jeszcze dalsze obrzeża.
- Ranking odrzuca kandydatów dalej niż 2000 m od istniejącego punktu. To nie jest reguła biznesowa InPost, tylko pragmatyczny filtr „nie wybieraj pustego pola bez kontekstu sieci”.
- Tryb `balanced` używa istniejącej sieci InPost jako proxy aktywności miejskiej. To lepsze niż czysta pustka w sieci, ale nadal słabsze niż prawdziwe dane o populacji i popycie.
- Pełnomiejski preset Krakowa jest prostokątnym zakresem startowym, ale domyślnie siatka jest przycinana do poligonu miasta z OpenStreetMap. Jeśli Nominatim jest niedostępny, projekt wraca do prostokątnego bbox.
- Raport to Plotly HTML, nie pełny web dashboard.
- Testy integracyjne prawdziwego API nie są automatyczne, żeby testy były szybkie i deterministyczne.

## Obsługa Błędów

Projekt obsługuje:

- błędy HTTP API InPost,
- pustą odpowiedź lub brak użytecznych punktów,
- punkty bez współrzędnych,
- błędne współrzędne GPS,
- błędny format `bbox`,
- nowy punkt poza analizowanym obszarem,
- brak wyników geokodowania adresu,
- zbyt gęstą siatkę,
- brak kandydatów po filtrze minimalnego dystansu od istniejącego punktu.

## Testy I Lint

```powershell
pytest
ruff check src tests
```

Testy nie dotykają sieci.

## Docker

```powershell
docker build -t inpost-what-if .
docker run --rm -v "${PWD}/output:/app/output" inpost-what-if scan --city "Kraków"
```

## Struktura Projektu

```text
inpost-what-if-simulator/
  README.md
  pyproject.toml
  Dockerfile
  src/inpost_what_if/
    api.py
    boundary.py
    cache.py
    candidates.py
    cli.py
    geo.py
    geocoding.py
    grid.py
    models.py
    presets.py
    report.py
    simulation.py
  tests/
    test_boundary.py
    test_candidates.py
    test_geo.py
    test_grid.py
    test_simulation.py
  examples/
    sample_config.md
    sample_output/
  output/
    .gitkeep
```

## Dalsze Kroki

- siatka ważona populacją lub zabudową,
- odległość piesza po sieci dróg zamiast haversine,
- ranking wielu bboxów w całym mieście,
- porównanie kilku miast,
- eksport statycznego PNG do README,
- prosty dashboard Streamlit jako dodatkowa warstwa,
- testy kontraktowe API z nagraną odpowiedzią.

## Źródła Danych

Projekt używa prawdziwego publicznego API InPost Points:

- endpoint: `https://api-global-points.easypack24.net/v1/points`,
- dokumentacja InPost Points opisuje paginację, pola `items`, `city`, `type`, `page`, `per_page` i brak wymaganej autoryzacji,
- geokodowanie adresów: Nominatim/OpenStreetMap.

Dokumentacja InPost: <https://dokumentacja-inpost.atlassian.net/wiki/spaces/PL/pages/28639230/1.23.0+Points>
