# 📈 Financial Alert Bot & Automated Paper Trading Platform

Automatyczny, rozproszony system klasy **Quantitative Trading** działający w architekturze Backend-Frontend. Bot w trybie ciągłym monitoruje wybrane instrumenty finansowe w interwale intraday (15m), implementuje zaawansowaną strategię zbiegu sygnałów technicznych (**Confluence Strategy**) oraz w pełni autonomicznie zarządza wirtualnym portfelem inwestycyjnym (Paper Trading) wraz z modułami kontroli ryzyka (**Take Profit / Stop Loss**).

---

## 🎯 Cel projektu

Głównym celem systemu jest **wspomaganie podejmowania decyzji inwestycyjnych na rynkach finansowych oraz eliminacja czynnika emocjonalnego z tradingu**. 

Aplikacja została zaprojektowana jako osobisty, zautomatyzowany analityk giełdowy, który:
* **Działa w trybie ciągłym (24/7):** Skanuje rynek co 15 minut, odciążając inwestora od konieczności ciągłego śledzenia wykresów.
* **Selekcjonuje okazje o wysokim prawdopodobieństwie sukcesu:** Filtruje szum rynkowy i generuje alerty zakupowe tylko w momentach perfekcyjnego zbiegu trzech niezależnych wskaźników technicznych.
* **Symuluje i weryfikuje strategię na żywym organizmie:** Automatycznie prowadzi wirtualny portfel inwestycyjny, pozwalając na testowanie założeń zarządzania kapitałem (alokacja $10 000 na pozycję) oraz automatyczne zamykanie transakcji w celu ochrony zysków lub cięcia strat bez ingerencji człowieka.

---

## 🛠 Tech Stack (Zestaw Technologiczny)

Projekt został podzielony na niezależne warstwy zgodnie z najlepszymi praktykami inżynierii oprogramowania:

### Backend & Silnik Algorytmiczny
* **Python:** Główny język programowania całego ekosystemu.
* **FastAPI / Uvicorn:** Ultraszybki, asynchroniczny serwer aplikacji stanowiący rdzeń backendu.
* **APScheduler (AsyncIOScheduler):** Silnik odpowiedzialny za precyzyjne, cykliczne uruchamianie potoków danych w tle.
* **yfinance:** Biblioteka integrująca bota bezpośrednio z surowymi, rzeczywistymi danymi rynkowymi Yahoo Finance.
* **Pandas:** Wektorowa, wysokowydajna analiza danych giełdowych i obliczanie wskaźników w pamięci RAM.

### Warstwa Danych & ORM
* **SQLAlchemy 2.0 (AsyncSession):** Nowoczesny, asynchroniczny system mapowania relacyjno-obiektowego (ORM) z pełnym wykorzystaniem typowania `Mapped`.
* **SQLite:** Relacyjna baza danych przechowująca pełną konfigurację spółek, historię cenową, logi alertów oraz stan portfela.

### Frontend & Komunikacja
* **Streamlit:** Interaktywny, responsywny panel kontrolny (Dashboard) prezentujący dane live, zaawansowane wykresy techniczne oraz statystyki wirtualnego portfela w czasie rzeczywistym.
* **Discord Webhooks API:** System natychmiastowych powiadomień push wysyłający sformatowane alerty transakcyjne bezpośrednio na serwer użytkownika.

---

## 💻 Instrukcja Uruchomienia & Strategia Infrastrukturalna

Aplikacja działa w architekturze rozproszonej, co daje dwie skrajne możliwości wdrożenia systemu w zależności od potrzeb użytkownika:

### Opcja A: Środowisko Lokalne (Development / Testy)
Możesz uruchomić system na własnym komputerze, otwierając dwa niezależne terminale w folderze projektu:
1. **Uruchomienie Backend bota:** `python -m uvicorn src.api.main:app --reload`
2. **Uruchomienie Panelu UI:** `streamlit run src/frontend/app.py`
* **Ważna uwaga rynkowa:** Aby bot prawidłowo zbierał dane i wysyłał alerty, komputer musi być włączony, a terminale aktywne w trakcie trwania sesji giełdowej. Zamknięcie klapy laptopa lub wyłączenie systemu zatrzymuje działanie harmonogramu zadań (APScheduler).

### Opcja B: Środowisko Produkcyjne 24/7 (Serwer VPS w Chmurze)
Dla zapewnienia pełnej niezależności, stabilności i ciągłości działania bez przerw, system został dostosowany do wdrożenia na zewnętrznym serwerze **VPS (Virtual Private Server)** z systemem Linux (np. Ubuntu na platformach AWS, DigitalOcean czy OVH):
* Backend uruchamiany jest jako usługa systemowa (`systemd service`), co gwarantuje automatyczny restart bota w tle nawet po reboocie całego serwera.
* Frontend Streamlit wystawiany jest na publicznym porcie, umożliwiając monitorowanie wirtualnego portfela i wskaźników z poziomu przeglądarki na smartfonie z dowolnego miejsca na świecie.

---

## 🧠 Problemy Inżynieryjne & Proces Myślowy (Case Studies)

Podczas projektowania i implementacji systemu napotkano kilka krytycznych wyzwań architektonicznych. Poniżej przedstawiono proces analityczny oraz techniczne rozwiązania tych problemów.

### 1. Problem Brutalnego Resetu Bazy (Zarządzanie Stanem)
* **Problem:** Przy każdym automatycznym przeładowaniu kodu przez Uvicorna (`--reload`), funkcja startowa typu `lifespan` wykonywała operację `drop_all` na strukturach SQLAlchemy. Powodowało to natychmiastowe czyszczenie bazy danych pliku `.db` do zera. Użytkownik tracił nowo dodane w Streamlicie spółki i historię transakcji przy każdym restarcie aplikacji.
* **Proces Myślowy:** Należało rozdzielić fazę inicjalizacji bazy danych od fazy zarządzania jej cyklem życia. Środowisko produkcyjne nie może pozwalać aplikacji na destrukcyjne operacje na danych bez wyraźnego żądania administratora.
* **Rozwiązanie:** Zablokowano i zakomentowano metodę `Base.metadata.drop_all`, pozostawiając wyłącznie bezpieczną funkcję `Base.metadata.create_all`, która tworzy tabele tylko wtedy, gdy fizycznie nie ma ich jeszcze na dysku.

### 2. Problem Poskręcanych Wykresów i Przeciążenia Pamięci RAM
* **Problem:** Chcąc wyświetlić historię całego miesiąca wstecz, bot zaczął masowo pobierać i zapisywać do bazy setki historycznych punktów cenowych (interwał 15m). Przekazanie tak ogromnej paczki surowych danych do przeglądarki drastycznie spowolniło renderowanie Streamlita, a osie X wykresów stały się nieczytelne, ponieważ tysiące pionowych dat nachodziło na siebie.
* **Proces Myślowy:** Aplikacja frontonowa nie powinna służyć do przetwarzania Big Data w przeglądarce użytkownika. Należało przenieść odpowiedzialność za agregację i odchudzanie danych na warstwę zapytań bazodanowych (SQL).
* **Rozwiązanie:** 1. Do zapytań SQL wprowadzono twardy sufit bezpieczeństwa `LIMIT 4000`.
  2. Zastosowano bezpośrednie formatowanie daty na poziomie silnika bazy danych za pomocą funkcji `strftime('%m-%d %H:%M')`, drastycznie odchudzając ciągi tekstowe przekazywane na oś X.
  3. We frontendzie zastosowano filtrację `.head(150).sort_values('timestamp', ascending=True)`, dostarczając do wykresu optymalną i idealnie posortowaną chronologicznie paczkę danych.

### 3. Problem Spłaszczonego Wykresu (Konflikt Skali Wskaźników)
* **Problem:** Wykres techniczny stał się całkowicie nieczytelny i płaski (przypominał poziomą linię). Wynikało to z faktu, że na jedną oś pionową (Y) próbowano wrzucić cenę akcji (np. Apple ~300$), wskaźnik RSI (skala 0-100) oraz wskaźnik MACD (skala -5 do +5). Skrajne różnice matematyczne zmusiły bibliotekę renderującą do maksymalnego spłaszczenia serii.
* **Proces Myślowy:** Wskaźniki analizy technicznej dzielą się na nakładane na cenę (Price Overlays) oraz oscylatory dolne. Próba ich unifikacji na jednym wykresie to błąd logiczny.
* **Rozwiązanie:** Rozbito architekturę frontendu na dwa niezależne, pionowe wykresy o odrębnych skalach: górny wykres dedykowany dla Ceny/EMA/Bollingera oraz dolny wykres przeznaczony wyłącznie dla oscylatora RSI. Dodatkowo na wykresie RSI wprogramowano stałą poziomą linię referencyjną na poziomie `35`, dając natychmiastowy sygnał wizualny o strefie zakupu.

### 4. Błędy Typowania Typu Generycznego (`Hashable` oraz `Result[Any]`)
* **Problem:** Statyczne analizatory kodu (Pylance/Pyright) zgłaszały błędy krytyczne typu: *Cannot access attribute "to_pydatetime" for class "Hashable"* oraz *Attribute "rowcount" is unknown dla klasy Result*. Kod działał poprawnie w Runtime, ale błędy lintera uniemożliwiały czyste budowanie aplikacji.
* **Proces Myślowy:** Metoda `.iterrows()` z Pandasa oraz asynchroniczne zapytania w SQLAlchemy zwracają obiekty opakowane w interfejsy generyczne. Linter nie wie, że indeksem jest oś czasu `DatetimeIndex`, a wynikiem operacji DELETE jest obiekt `CursorResult`.
* **Rozwiązanie:** Zastosowano jawne rzutowanie typów i asercje dla kompilatora. W pętli Pandasa dodano `assert isinstance(indeks_czasu, pd.Timestamp)`, a przy operacji usuwania przestarzałych danych bezpiecznie wyciągnięto atrybut za pomocą wbudowanej metody Pythona: `liczba_usunietych = getattr(result_clean, "rowcount", 0)`.


---

## 📁 Struktura Projektu

Aplikacja została ustrukturyzowana zgodnie z zasadami separacji odpowiedzialności (Separation of Concerns):

```text
Financial-alert-bot/
│
├── src/
│   ├── api/
│   │   ├── main.py            # Punkt wejścia FastAPI, inicjalizacja lifespan aplikacji
│   │   └── scheduler.py       # Pętla wykonawcza bota (zarządzanie TP/SL oraz skanowanie rynku)
│   │
│   ├── core/
│   │   └── database.py        # Konfiguracja asynchronicznego silnika bazy danych (AsyncSession)
│   │
│   ├── frontend/
│   │   └── app.py             # Kod panelu kontrolnego Streamlit (widoki, wykresy, portfel)
│   │
│   ├── models/                # Deklaratywne modele danych SQLAlchemy 2.0
│   │   ├── alert.py           # Logi wysłanych alertów push
│   │   ├── portfolio.py       # Historia i stan pozycji VirtualPosition (Paper Trading)
│   │   ├── price.py           # Historyczne punkty cenowe i wskaźniki (15m)
│   │   └── ticker.py          # Konfiguracja monitorowanych instrumentów
│   │
│   └── services/              # Warstwa logiki biznesowej i integracji z zewnętrznymi API
│       ├── indicators.py      # Matematyczne, wektorowe obliczanie wskaźników (Pandas)
│       ├── market_data.py     # Pobieranie danych intraday z Yahoo Finance
│       └── notifier.py        # Integracja z Discord API przez Webhooki
│
├── financial_bot.db           # Relacyjna baza danych SQLite
├── requirements.txt           # Zależności projektu
└── README.md                  # Dokumentacja techniczna projektu



---

## 📊 Matematyczna Logika Strategii (Confluence Engine)

Algorytm podejmuje decyzję o wejściu w pozycję lub wysłaniu powiadomienia wyłącznie w momencie zaistnienia **zbiegu sygnałów (Confluence)**. Eliminuje to fałszywe sygnały generowane przez pojedyncze wskaźniki w okresach konsolidacji rynku.

### Kryteria Wejścia (Sygnał Kupna)
Algorytm weryfikuje warunki na najświeższej zamkniętej świecy 15-minutowej:

1. **Filtr Trendu Długoterminowego (EMA 200):**
   $$Price_{live} > EMA_{200}$$
   *Pozycja otwierana jest wyłącznie, gdy rynek znajduje się w globalnym trendzie wzrostowym. Bot nie kupuje akcji w trendzie spadkowym.*

2. **Skrajne Wyprzedanie Rynkowe (RSI 14):**
   $$RSI \le Próg_{Alarmowy} \quad (\text{domyślnie } 35)$$
   *Potwierdzenie psychologiczne: rynek jest lokalnie skrajnie wyprzedany, co statystycznie zwiększa prawdopodobieństwo natychmiastowego odbicia ceny w górę.*

3. **Statystyczna Granica Zmienności (Wstęgi Bollingera):**
   $$Price_{live} \le BB_{Lower}$$
   *Cena musi dotknąć lub przebić dolną wstęgę Bollingera (2 odchylenia standardowe od średniej SMA 20). Oznacza to matematyczne niedowartościowanie ceny w danym kanale zmienności.*

### Kryteria Wyjścia (Zarządzanie Ryzykiem)
Po otwarciu pozycji bot co 15 minut monitoruje procentową stopę zwrotu ($PnL_{\%}$):

* **Take Profit (+5.0%):** Automatyczna realizacja zysków po osiągnięciu celu matematycznego.
* **Stop Loss (-3.0%):** Matematyczna ochrona wirtualnego kapitału. Natychmiastowe cięcie straty w przypadku niekorzystnego ruchu na rynku.

---

## 🗄️ Architektura Bazy Danych

System zarządza stanem danych przy użyciu powiązanych relacyjnie tabel. Każdy model dziedziczy po asynchronicznej klasie bazowej `Base` z użyciem silnego typowania deklaratywnego.

```text
  ┌──────────────┐
  │   tickers    │
  └──────┬───────┘
         │
         ├───────────────────────┬───────────────────────┐
         │ 1:N                   │ 1:N                   │ 1:N
         ▼                       ▼                       ▼
  ┌──────────────┐        ┌──────────────┐        ┌───────────────────┐
  │price_history │        │alert_history │        │ virtual_portfolio │
  └──────────────┘        └──────────────┘        └───────────────────┘