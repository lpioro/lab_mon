# Lab Mon · Proxmox

Dashboard do samodzielnego hostowania w LAN. Pokazuje węzły Proxmox VE,
kontenery LXC i maszyny VM w widoku topologii oraz tabeli adresów. Menu po
lewej przełącza widoki. Filtry obejmują źródło, typ i stan gościa oraz wyszukiwanie
po nazwie, adresie, moście i usłudze. Interfejs używa lokalnego Bootstrap 5.3.8.

Aplikacja wykonuje zapytania GET do Proxmoxa, a token przechowuje w środowisku
procesu. Repozytorium i obraz zawierają wyłącznie kod, przykładową konfigurację
i fikcyjne dane trybu demo. Dane z API trafiają do pamięci aplikacji i przeglądarki
osoby korzystającej z dashboardu. GitHub Actions używa wyłącznie trybu demo.

## 1. Token Proxmoxa

Utwórz dedykowanego użytkownika `monitor@pve` oraz token `dashboard` z włączoną
separacją uprawnień. Do odczytu całego klastra nadaj rolę **PVEAuditor** z
dziedziczeniem na ścieżce `/` zarówno użytkownikowi, jak i tokenowi. Gdy chcesz
ograniczyć widoczność, zawęź ACL do właściwych węzłów i gości. Zasoby niewidoczne
dla tokenu nie pojawią się w dashboardzie.

Token ma postać `monitor@pve!dashboard`, a sekret jest osobną wartością zwracaną
przy utworzeniu. Do integracji wystarcza rola odczytu. Użyj ważnego certyfikatu TLS
zgodnego z nazwą lub IP w adresie API. W przypadku własnego CA umieść jego publiczny
certyfikat obok lokalnej konfiguracji i ustaw `ca_file` na nazwę pliku.

- [Dokumentacja uprawnień Proxmox VE](https://pve.proxmox.com/pve-docs/chapter-pveum.html)
- [Proxmox VE API Viewer](https://pve.proxmox.com/pve-docs/api-viewer/)

## 2. Konfiguracja lokalna

```bash
git clone https://github.com/lpioro/lab_mon.git
cd lab_mon
mkdir -p config
cp config.example.toml config/config.toml
cp .env.example .env
chmod 600 .env
```

Wpisz adres API w `config/config.toml` i dane tokenu w `.env`. W przypadku klastra
dodaj jedno źródło wskazujące dowolny dostępny węzeł, aby uniknąć powielania zasobów.
Dla samodzielnych instalacji dodaj osobne bloki `[[proxmox]]` z unikalnym `id`
i oddzielnymi zmiennymi środowiskowymi. Aplikacja łączy się bezpośrednio z API
z hosta lub kontenera, na którym działa. Zwykle potrzebuje dostępu do portu TCP 8006.

| Ustawienie | Działanie |
| --- | --- |
| `dashboard.title`, `description` | Nagłówek i opis dashboardu |
| `dashboard.theme`, `default_view` | Motyw jasny/ciemny i widok początkowy |
| `dashboard.refresh_seconds`, `timeout_seconds` | Minimalny odstęp odczytów i limit czasu połączenia API |
| `dashboard.read_guest_networks` | Odczyt konfiguracji sieci VM i LXC |
| `dashboard.show_addresses` | Ukrywa adresy i bramy z API, adresy źródeł i pole `endpoint` usług w danych wysyłanych do przeglądarki |
| `history.enabled`, `interval_seconds`, `retention_days` | Włączenie historii węzłów, częstotliwość próbkowania i retencja |
| `discovery.enabled`, `interval_seconds`, `cidrs`, `ports` | Włączenie wykrywania usług, odstęp skanów, dozwolone podsieci i porty TCP |
| `[[proxmox]]` | Adres, etykieta, nazwy zmiennych tokenu i opcjonalne CA każdego źródła |
| `[[services]]` | Nazwa, endpoint, opis i lista zależności przypisane przez `source` i `vmid` |

Dla Compose pliki konfiguracji i CA muszą być czytelne dla użytkownika kontenera
o UID 10001. Sekret trafia do kontenera przez `env_file`. Po zmianach uruchom
aplikację ponownie.

Zakładka **Konfiguracja** pokazuje ustawienia pliku TOML wczytane przy starcie.
Można je edytować i pobrać jako nowy TOML. Przy ukrywaniu adresów uzupełnij
adresy źródeł i usług przed użyciem wyeksportowanego pliku. Zapisany lokalnie
wygląd ma pierwszeństwo do chwili użycia przycisku **Przywróć wygląd z pliku**.
Pola tokenu pokazują nazwy zmiennych środowiskowych. Ich wartości wpisujesz
lokalnie w `.env`.

## 3. Docker

Obraz `ghcr.io/lpioro/lab_mon:latest` jest budowany dla Linux/amd64 przez GitHub
Actions. Dla prywatnej paczki zaloguj się do GHCR przy użyciu tokenu GitHub
z prawem odczytu paczek. To osobny token, niezależny od tokenu Proxmoxa.

```bash
docker compose pull
docker compose up -d
```

Otwórz [http://127.0.0.1:8080](http://127.0.0.1:8080). Domyślne wiązanie Compose
ogranicza dostęp do lokalnego hosta. Do dostępu z innej maszyny użyj tunelu SSH
lub reverse proxy z TLS i uwierzytelnianiem. Dashboard ma model dostępu oparty na
wiązaniu adresu i warstwie reverse proxy.

Budowa lokalna oraz uruchomienie z własnej kopii obrazu

```bash
docker build -t lab-mon:local .
LAB_MON_IMAGE=lab-mon:local docker compose up -d
```

Próba obrazu z danymi przykładowymi

```bash
docker run --rm -p 127.0.0.1:8080:8080 ghcr.io/lpioro/lab_mon:latest --demo
```

## 4. Python w venv

Wymagany Python 3.11 lub nowszy. Polecenia dla Linux i macOS

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt

# Demo bez Proxmoxa
python -m lab_mon --demo

# Uruchomienie z lokalnym tokenem
set -a
. ./.env
set +a
python -m lab_mon --config config/config.toml
```

Aplikacja nasłuchuje domyślnie pod `127.0.0.1:8080`. Opcje `--host` i `--port`
oraz zmienne `LAB_MON_HOST` i `LAB_MON_PORT` pozwalają zmienić adres i port.

## Zakres odczytu

### Wykrywanie usług

Zakładka **Wykrywanie usług** pokazuje wynik ostatniego skanu TCP. Aby uruchomić
wykrywanie, dodaj lub uzupełnij sekcję `[discovery]` w pliku konfiguracji i
zrestartuj Lab Mon. Przykład z fikcyjną podsiecią

```toml
[discovery]
enabled = true
interval_seconds = 300
cidrs = ["10.123.0.0/24"]
ports = [22, 80, 443, 1883, 5678, 8080, 8123]
```

Skaner korzysta z adresów uruchomionych VM i LXC odczytanych z konfiguracji
Proxmoxa (`read_guest_networks = true`). Podsieci ograniczają listę tych adresów.
Adres przydzielony przez DHCP wymaga odczytu spoza bieżącego zakresu skanera.
Jeden przebieg sprawdza do 64 adresów i 32 wskazanych portów. Wykrycie oznacza,
że port przyjął połączenie TCP z hosta Lab Mon. Nazwa aplikacji jest wskazówką
wynikającą z typowego portu. Wynik jest przechowywany w pamięci i aktualizowany
w tle. Usługi i zależności wpisane w `[[services]]` służą jako osobny opis.

### Historia hostów

Zakładka **Historia** pokazuje CPU i RAM wybranego węzła w zakresie 1 godziny,
24 godzin, 7 lub 30 dni. W tabeli są ostatnie odczyty stanu i czasu pracy.
Wykresy pokazują średnie w przedziałach czasu. Gdy API nie odpowiada,
aplikacja zostawia lukę. Stan offline zapisuje tylko wtedy, gdy raportuje go Proxmox.

Kolektor pracuje w tle, gdy działa aplikacja. Domyślnie zapisuje próbkę co 60 s
i usuwa odczyty starsze niż 30 dni. Historia zaczyna się od pierwszego
udanego odczytu po uruchomieniu. W trybie `--demo` wykresy pokazują fikcyjne dane.

Przy uruchomieniu przez venv baza SQLite trafia do `data/history.sqlite3`
w katalogu roboczym. Docker Compose przechowuje ją w wolumenie `lab-mon-history`
pod ścieżką `/data/history.sqlite3`. Po aktualizacji użyj również nowego
`compose.yaml`, aby kontener miał wolumen do zapisu. Ścieżkę pliku można zmienić
zmienną `LAB_MON_HISTORY_DB`. Próbki zawierają identyfikator źródła, nazwę węzła,
czas odczytu, CPU, RAM, stan i czas pracy. Pozostają na hoście Lab Mon.

- `/cluster/resources` zwraca zasoby widoczne dla tokenu i przypisanie gości do węzłów.
- `/cluster/status` uzupełnia adresy węzłów, jeśli API je udostępnia.
- Sieć LXC jest czytana z konfiguracji `netN`, a VM z `netN` i `ipconfigN`.
  Wartości DHCP i konfiguracja cloud-init opisują ustawienia, nie aktualną dzierżawę.
- Usługi i zależności są deklaracjami z TOML. Obecność wpisu nie oznacza aktywnego nasłuchu.
- Po awarii źródła dashboard pokazuje ostatni udany odczyt z pamięci z oznaczeniem
  **Dane archiwalne**. Pierwsza awaria jest oznaczona jako **Niedostępne**.
- `/healthz` sprawdza dostępność aplikacji. Połączenie z każdym źródłem widać w dashboardzie.

Testy lokalne

```bash
python -m unittest discover -s tests -v
```

## Start systemowy (venv na Linux)

Przykładowa jednostka: `deploy/systemd/lab-mon.service`. Zakłada instalację
w `/opt/lab_mon`, istniejące konto systemowe `labmon` i działające venv.
Przed instalacją dopasuj ścieżki oraz konto do swojej instancji. Katalog kodu
powinien być tylko do odczytu dla konta usługi, a pliki konfiguracji i CA
czytelne dla tego konta. Plik `.env` z sekretami zabezpiecz uprawnieniami 0600
i pozostaw pod kontrolą administratora. Systemd wczytuje go bezpośrednio.

Domyślnie dashboard nasłuchuje na 127.0.0.1:8080. Dostęp z LAN skonfiguruj
przez uwierzytelniony reverse proxy. Nie uruchamiaj jednocześnie wersji
ręcznej i jednostki na tym samym porcie.

Przed pierwszym startem zatrzymaj ręcznie uruchomioną instancję i wykonaj
kopię dotychczasowej bazy SQLite. Jeśli istnieje historia, przenieś ją
(przy zatrzymanym procesie) do `/var/lib/lab-mon/history.sqlite3` z prawami
zapisu dla konta labmon. Nie nadpisuj istniejącej bazy.

Po przygotowaniu lokalnego konta, konfiguracji i ścieżek:

```bash
sudo install -m 0644 deploy/systemd/lab-mon.service /etc/systemd/system/lab-mon.service
sudo systemctl daemon-reload
sudo systemctl enable --now lab-mon
systemctl status lab-mon
journalctl -u lab-mon -n 50
curl --fail http://127.0.0.1:8080/healthz
```

Wycofanie: `sudo systemctl disable --now lab-mon`. Dane pozostają w katalogu
stanu. Docker Compose nadal jest niezależną alternatywą wdrożenia.

Dashboard pokazuje stan źródeł oraz kolektorów historii, discovery i monitoringu HTTP usług.
Wskaźniki kolektorów nie wykonują dodatkowych zapytań sieciowych.
Odpowiedź /healthz nadal potwierdza działanie procesu HTTP, nie dostępność
Proxmoxa. Stan archiwalny kolektora oznacza przekroczenie dwukrotności
skonfigurowanego odstępu od ostatniego odczytu.

Kolektor **Health checks** jest aktywny tylko, gdy co najmniej jeden wpis
`[[services]]` ma `health_check = true`. Pokazuje liczbę monitorowanych usług
i czas ostatniego ukończonego cyklu. Stan `Niedostępne` oznacza błąd samego
cyklu kolektora; stan pojedynczej usługi pozostaje widoczny w panelu
**Service Health**.

## Service Health

W istniejącym bloku `[[services]]` ustaw endpoint HTTP(S), `health_check = true`
i opcjonalnie `health_expected = 200`. Domyślnie monitoring jest wyłączony.
Kolektor sprawdza do 16 jawnie skonfigurowanych usług co 60 sekund, z limitem
czasu operacji sieciowej 3 s. Nie podąża za przekierowaniami, nie wysyła tokenów,
weryfikuje TLS i nie zapisuje historii. Wynik zawiera kod HTTP, czas do nagłówków
odpowiedzi i czas sprawdzenia. Demo nie wykonuje zapytań. Używaj wyłącznie
endpointów GET bez skutków ubocznych. UP oznacza zgodność kodu, nie pełną
sprawność aplikacji. Zmiana konfiguracji wymaga restartu.

## Cloudflare Tunnel (opcjonalnie)

Panel pokazuje wszystkie nieusunięte tunele cloudflared na jednym koncie.
Utwórz token API z uprawnieniem **Account → Cloudflare Tunnel → Read**
wyłącznie dla tego konta. Nie używaj tokenu uruchomieniowego tunelu.
Ustaw w lokalnym pliku środowiska procesu (Compose używa `.env`, prawa 0600):

```dotenv
LAB_MON_CF_ACCOUNT_ID='<32 znaki hex identyfikatora konta>'
LAB_MON_CF_API_TOKEN='<token API tylko do odczytu>'
```

Po aktualizacji kodu uruchom ponownie usługę lub odtwórz kontener z nowym
obrazem. Weryfikacja w LAN: `curl -fsS http://127.0.0.1:8080/api/cloudflare`.
Bez obu ustawień panel pozostaje ukryty. Błędna lub częściowa konfiguracja
daje stan `misconfigured`. Tryb `--demo` używa fikcyjnych danych bez połączeń.
Nazwy tuneli są widoczne w dashboardzie i API. Ogranicz dostęp do zaufanej sieci.

Kolektor odpytuje GET /accounts/{account_id}/cfd_tunnel w tle co 60 s po
zakończeniu cyklu (100 rekordów na stronę, maks. 100 stron, timeout 5 s
na operację sieciową). Odczyt dashboardu korzysta z pamięci procesu.
`unavailable` oznacza błąd API, np. 403 lub 429. Poprzedni wynik pozostaje
widoczny z czasem odczytu. Po 120 s bez aktualizacji poprawny wynik staje
się archiwalny (`stale`). Brak historii i automatycznych zmian w Cloudflare.

- `down` i zero połączeń: sprawdź host, usługę cloudflared oraz jej logi.
  Cloudflare może wtedy zwracać HTTP 530 z komunikatem 1033.
- `degraded`: sprawdź połączenia konektora. `inactive`: tunel jeszcze się nie połączył.
- `healthy`: sprawdź dodatkowo publiczny URL w **Service Health**.
  Stan tunelu sam w sobie nie potwierdza działania aplikacji.
