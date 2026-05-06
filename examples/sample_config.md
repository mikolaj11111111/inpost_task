# Przykładowy workflow

Najpierw przeskanuj obszar i znajdź top kandydatów:

```powershell
inpost-what-if scan `
  --city "Kraków" `
  --grid-step-m 500 `
  --candidate-step-m 500 `
  --max-existing-distance-m 2000 `
  --distance-cap-m 2000 `
  --score-mode balanced `
  --output-dir output
```

Po tej komendzie otwórz połączony dashboard:

```powershell
start output\krakow_dashboard.html
```

Potem uruchom symulację before/after dla najlepszego kandydata:

```powershell
inpost-what-if simulate `
  --city "Kraków" `
  --new-lat 50.012576 `
  --new-lon 19.860000 `
  --grid-step-m 500 `
  --output-dir output
```

Wariant z adresem:

```powershell
inpost-what-if simulate `
  --city "Kraków" `
  --new-address "Czerwone Maki 33, Kraków" `
  --grid-step-m 700
```
