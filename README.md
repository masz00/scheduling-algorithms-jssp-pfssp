# Algorytmy dla wybranych problemów optymalizacji kombinatorycznej (JSSP, PFSSP)

Repozytorium to stanowi moją część kodu stworzonego na potrzeby pracy inżynierskiej pod tytułem *"Algorytmy dla wybranych problemów optymalizacji kombinatorycznej"*. 

Praca była realizowana w zespole dwuosobowym. W ramach mojej pracy inżynierskiej zająłem się implementacją algorytmów optymalizacyjnych dla problemów harmonogramowania zadań:
- **JSSP** (Job Shop Scheduling Problem)
- **PFSSP** (Permutation Flow Shop Scheduling Problem)

Drugi autor pracy odpowiedzialny był za eksplorację problemów komiwojażera wariantów TSP oraz CVRPTW (kod dotyczący tych problemów nie znajduje się w tym repozytorium).

Poza algorytmami dla JSSP i PFSSP, napisałem również autorski zestaw narzędzi w języku Python do automatyzacji badań, uruchamiania benchmarków, weryfikacji rozwiązań i generowania wykresów.

---

##  Narzędzia Pomocnicze (Katalog `tools/`)

Stworzyłem system skryptów pozwalających na masowe uruchamianie, weryfikowanie i wizualizowanie wyników algorytmów. Skrypty znajdują się w folderze `tools`.

### 1. Benchmark (`tools/run_benchmark.py`)
Główny skrypt do masowego uruchamiania solverów, algorytmów własnych i zewnętrznych, nakładając limit czasu wykonania.

```bash
python tools/run_benchmark.py --problem jssp --instances sciezka/do/instancji --time 60 --algo ALGORYTM_Z_PARAMETRAMI [ALGORYTM_Z_PARAMETRAMI ...] --output sciezka/do/wynikow --filter
```

**Flagi:**
- `--filter`, `-f` [FRAZA1 FRAZA2...]: Uruchamia tylko instancje, których nazwa lub ścieżka zawiera podany tekst
- `--time`, `-t` [SEKUNDY]: Limit czasu dla pojedynczej instancji (domyślnie 5s)
- `--output`, `-o`: Nazwa folderu na wyniki (domyślnie `results`)
- `--recompile`, `-r`: Wymusza ponowną kompilację solverów C++ przed uruchomieniem
- `--verify`, `-v`: Autoamtyzuje sprawdzarki
- `--plot`, `-pl`: Generuje wykresy z skryptem `run_plot.py`
- `--seed`, `-s`: Ustawia ziarno losowości dla powtarzalności wyników

Wyniki są zapisywane wewnątrz wybranego katalogu w strukturze `[output_dir]/[problem]_results/[algo]/...`:
- `_sol.txt`: Plik z wartością funkcji celu i wyznaczonym rozwiązaniem.
- `.log`: Log z przebiegu optymalizacji z poszczególnych iteracji.

### 2. Generator Wykresów (`tools/run_plot.py`)
Tworzy PDFy wizualizujące wykresy zbieżności i wyniki.
<p align="center">
  <img src="cloud_ta21.png" alt="Przykładowy wykres zbieżności badanych algorytmów" width="800"/>
</p>

### 3. Automatyzacja sprawdzania rozwiązań (`tools/verify.py`)
Skrypt ten automatyzuje uruchamianie zewnętrznych sprawdzarek dostosowanych do każdego problemu (np. `jssp_verifier.exe`).
```bash
python tools/verify.py --problem jssp --instances sciezka/do/instancji --output sciezka/do/wynikow
```

---

> [!IMPORTANT]
> **Konfiguracja Hexaly**:
> Aby korzystać ze zintegrowanego solvera `hexaly`, należy upewnić się, że ścieżka do Hexaly jest poprawna. W plikach konfiguracyjnych wewnątrz katalogów `jssp` i `pfssp`, zmienna `os.environ["HEXALY_HOME"]` powinna wskazywać na odpowiedni folder instalacji (np. `C:\Users\nazwa_uzytkownika\hexaly_14_0`).

---

##  JSSP (Katalog `jssp/`)

Zaimplementowałem następujące warianty oraz podłączyłem zewnętrzne biblioteki do weryfikacji badawczej.

Dostępne reguły dyspozytorskie (konstrukcyjne): `FIFO`, `LIFO`, `SPT`, `LPT`, `MOPR`, `MWKR`, `LWKR`

### Implementacje Metaheurystyk:
*   **`TABU`** (Tabu Search): 
    - `T` (int): Kadencja (długość listy Tabu)
    - `N` (int): Maksymalna liczba odwiedzanych sąsiadów w iteracji.
    - *Przykład*: `TABU_T10_N50`
*   **`GA`** (Algorytm Memetyczny): 
    - Parametryzacja: Populacja (`P`), Kriżowanie (`C`), Mutacja (`M`), Elityzm (`E`), Turniej (`T`), Limit Iteracji Local Search (`L`).
    - *Przykład*: `GA_P100_C0.8_M0.05_E1_T3_L50`
*   **`GRASP`** (Greedy Randomized Adaptive Search Procedure):
    - Reguła bazowa + RCL (Rozmiar listy kandydatów).
    - *Przykład*: `GRASP_MWKR_5`

### Solvery

Wszystkie zintegrowane algorytmy zewnętrzne zostały podłączone w sposób umożliwiający pełną konfigurację ich specyficznych hiperparametrów (np. wagi inercji, rozmiar pamięci, współczynniki chłodzenia) natywnie z poziomu terminala poprzez system `run_benchmark.py`.

#### `ortools` 
*   **`W`** (int): Liczba równoległych wątków (workers). Domyślnie: `1`.
*   *Przykład*: `ortools_W1`

#### `hexaly` 
*   Wymagana licencja.
*   *Przykład*: `hexaly`

### Autorskie Adaptery Algorytmów Zewnętrznych

Poniżej znajdują się zintegrowane rozwiązania zewnętrzne. Aby uniknąć wątpliwości autorskich: w repozytorium znajdują się jedynie moje autorskie adaptery (skrypty łączące/wrappery) lub wycinki kodów niezbędne do poprawnego wywoływania i testowania podanych metod z głównego systemu. Autorem rdzennej logiki poniższych algorytmów są ich twórcy, wskazani w linkach poniżej:

#### `kalinni_tabu` - [GitHub](https://github.com/kalinni/JSSP-Tabu)
*   **`T`** (int): Rozmiar pamięci. Domyślnie: (`maszyny * 0.5`).
*   **`F`** (int): Limit pamięci częstości. Domyślnie:(`maszyny * 2`).
*   **`R`** (int): Maks. iteracji bez poprawy. Domyślnie: `12`.
*   *Przykład*: `kalinni_tabu_T50_F100`

#### `yiheng_pso` - [GitHub](https://github.com/yiheng-wang-duke/Metaheuristic-Algorithms-For-JSP-and-FJSP-Problems)
*   **`N`** (int): Liczba cząstek. Domyślnie: `30`.
*   **`I`** (int): Maks. iteracji. Domyślnie: `100000`.
*   **`W`** (float): Waga inercji. Domyślnie: `0.3`.
*   **`C1`** (float): Współczynnik poznawczy. Domyślnie: `1.0`.
*   **`C2`** (float): Współczynnik społeczny. Domyślnie: `2.0`.
*   **`M`** (float): Prawdopodobieństwo mutacji. Domyślnie: `0.5`.
*   *Przykład*: `yiheng_pso_N30_I100000`

#### `yiheng_ga` - [GitHub](https://github.com/yiheng-wang-duke/Metaheuristic-Algorithms-For-JSP-and-FJSP-Problems)
*   **`P`** (int): Rozmiar populacji. Domyślnie: `30`.
*   **`C`** (float): Prawdopodobieństwo krzyżowania. Domyślnie: `0.8`.
*   **`M`** (float): Prawdopodobieństwo mutacji. Domyślnie: `0.1`.
*   **`S`** (float): Współczynnik selekcji. Domyślnie: `0.2`.
*   *Przykład*: `yiheng_ga_P30_C0.8_M0.1`

#### `yiheng_sa` - [GitHub](https://github.com/yiheng-wang-duke/Metaheuristic-Algorithms-For-JSP-and-FJSP-Problems)
*   **`T`** (float): Temperatura początkowa. Domyślnie: `100.0`.
*   **`C`** (float): Współczynnik chłodzenia. Domyślnie: `0.999`.
*   **`S`** (float): Temperatura końcowa. Domyślnie: `0.1`.
*   *Przykład*: `yiheng_sa_T100_C0.999`

#### `dawoz_seq2seq` - [GitHub](https://github.com/dawoz/JSP-DeepRL-Seq2Seq)
*   **`BS`** (int): Batch size. Domyślnie: `128`.
*   **`ES`** (int): Epoch size. Domyślnie: `128`.
*   **`TRAIN`** (flaga): Włącz trening jeśli brak modelu.
*   *Przykład*: `dawoz_seq2seq_BS128_ES128_TRAIN`

#### `l2d` - [GitHub](https://github.com/zcaicaros/L2D)
*   **`S`** (int): Liczba prób próbkowania  Domyślnie: `1`.
*   *Przykład*: `l2d_S1000`

#### `cair` - [GitHub](https://github.com/cair/per-jsp)
*   **`A`** (float): Współczynnik uczenia Alfa. Domyślnie: `0.1`.
*   **`G`** (float): Współczynnik Gamma. Domyślnie: `0.9`.
*   **`E`** (float): Współczynnik eksploracji Epsilon. Domyślnie: `0.1`.
*   **`I`** (int): Liczba epizodów w partii. Domyślnie: `100`.
*   *Przykład*: `cair_A0.1_G0.9_E0.1_I100`

**Przykład testowania wybranch algorytmów na instancji `ta15` przy limicie 120s:**
```bash
python tools/run_benchmark.py --problem jssp --instances jssp/instances --filter ta15 --time 120 --algo MWKR TABU_T10_N50 GA_P100_C0.8_M0.05 GRASP_MWKR_5 kalinni_tabu_T50_F100 yiheng_pso_N30_I100000 ortools_W1 hexaly --output jssp_ta15_120_all
```

---

##  PFSSP (Katalog `pfssp/`)

Zaimplementowałem następujące struktury problemu Flow Shop.

Dostępne Heurystyki (w tym konstrukcyjne): `PALMER`, `CDS`, `NEH`, `GREEDY_LPT`

### Autorskie implementacje Metaheurystyk:
*   **`TABU`** (Tabu Search): 
    - `T` (Kadencja), `N` (Sąsiedzi), `M` (Zasięg ruchu).
    - *Przykład*: `TABU_T10_N50_M2`
*   **`GA`** (Algorytm Memetyczny): 
    - Specjalistyczna implementacja memetyczna z lokalnym przeszukiwaniem w locie: `P` (Populacja), `I` (Intensywność LS).
    - *Przykład*: `GA_P100_C0.8_M0.05_T2_E1_L50_I10`
*   **`GRASP`**:
    - Bazująca na znanych heurystykach m.in. NEH: *Przykład*: `GRASP_NEH_5`

### Solvery

Wszystkie zintegrowane algorytmy zewnętrzne zostały podłączone w sposób umożliwiający pełną konfigurację ich specyficznych hiperparametrów natywnie z poziomu terminala poprzez system `run_benchmark.py`.

#### `ortools`
*   **`W`** (int): Liczba równoległych wątków (workers). Domyślnie: `1`.
*   *Przykład*: `ortools_W1`

#### `hexaly`
*   Wymagana licencja.
*   *Przykład*: `hexaly`

### Autorskie Adaptery Algorytmów Zewnętrznych

Podobnie jak w module JSSP, w repozytorium zawarte są moje wtyczki i adaptery w języku Python ujednolicające interfejs na potrzeby automatycznych benchmarków z tego projektu. Autorem rdzennej logiki poniższych algorytmów pozostają ich główni twórcy:

#### `aguiar_ig` - [GitHub](https://github.com/js-aguiar/permutation-flowshop)
*   **`T`** (float): Temperatura.
*   **`D`** (int): Rozmiar destrukcji (liczba usuwanych zadań).
*   *Przykład*: `aguiar_ig_T0.5_D4`

#### `omega_ga` - [GitHub](https://github.com/omega-coder/flowshop_scheduling_problem)
*   **`P`** (int): Rozmiar populacji. Domyślnie: `50`.
*   **`I`** (int): Iteracje. Domyślnie: `100000`.
*   **`PC`** (float): Prawdopodobieństwo krzyżowania. Domyślnie: `1.0`.
*   **`PM`** (float): Prawdopodobieństwo mutacji. Domyślnie: `1.0`.
*   *Przykład*: `omega_ga_P50_I100000`

#### `omega_sa` - [GitHub](https://github.com/omega-coder/flowshop_scheduling_problem)
*   **`TI`** (float): Temp. początkowa. Domyślnie: `1000`.
*   **`TF`** (float): Temp. końcowa. Domyślnie: `1`.
*   **`A`** (float): Alfa (chłodzenie). Domyślnie: `0.9999`.
*   *Przykład*: `omega_sa_TI1000_A0.9999`

#### `longkangli_il` - [GitHub](https://github.com/lokali/PFSS-IL)
*   **`N`** (float): Procent sąsiadów. Domyślnie: `0.2`.
*   *Przykład*: `longkangli_il_N0.2`

#### `simosathan_aco` - [GitHub](https://github.com/simosathan9/Hybrid_ACO_Permutation_Flow-shop)
*   **`A`** (float): Waga wpływu feromonów (Alpha). Domyślnie: `1.0`.
*   **`B`** (float): Waga wpływu heurystyki (Beta). Domyślnie: `1.0`.
*   **`R`** (float): Współczynnik parowania feromonów (Rho). Domyślnie: `0.25`.
*   **`Q`** (float): Prawdopodobieństwo eksploatacji (Q0). Domyślnie: `0.99`.
*   *Przykład*: `simosathan_aco_A1.0_B1.0_R0.25_Q0.99`


**Przykład wywołania dla instancji PFSSP `ta041` przy limitowanym czasie 60s:**
```bash
python tools/run_benchmark.py --problem pfssp --instances pfssp/instances --filter ta041 --time 60 --algo PALMER NEH TABU_T10_N50_M2 GA_P100_C0.8 GRASP_NEH_5 longkangli_il_N0.2 ortools_W1 --output pfssp_all
```
