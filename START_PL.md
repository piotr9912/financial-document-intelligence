# Folio — ćwiczenie z dokumentami finansowymi

1. Rozpakuj ZIP do nowego folderu. Uruchom dwuklikiem start_windows.bat. Pierwsze uruchomienie wymaga internetu. Instalator pobierze biblioteki i modele OCR do środowiska .venv.
2. Poczekaj na komunikat „Uvicorn running”. W przeglądarce otwórz http://127.0.0.1:8004. Zostaw terminal otwarty. Ctrl+C zatrzyma aplikację.
3. Na początku zobaczysz trzy dokumenty, cztery strony i jedną stronę OCR. Wszystkie dane są fikcyjne.

## Zadanie dla analityka

Sprawdź, czy faktura INV-2048 ma odpowiadający jej wpis na wyciągu.

- Wyszukaj INV-2048. Otwórz oba wyniki. Porównaj nazwę dostawcy, kwotę, datę i status. Wyciąg pokazuje obciążenie 12 500 EUR na stronie 2. Samo podobieństwo numeru nie wystarcza do uzgodnienia.
- Wpisz „Jakie było saldo końcowe?”. Otwórz pierwszą stronę wyciągu i sprawdź wynik 79 500 EUR.
- Wpisz „Kurs wymiany”. Porównaj odczyt 1.0800 ze skanem FX-8051. Kliknij obraz, aby go powiększyć. Przycisk Download page JSON zapisuje pola i tekst bieżącej strony.
- Wpisz INV-9999. Oczekiwany jest brak dopasowania.
- Zaimportuj ponownie samples/invoice.pdf. Aplikacja pominie duplikat.

## Ćwiczenie w Pythonie

Otwórz app/search.py w VS Code. Znajdź ALIASES i do słów dla beneficiary dodaj „adresat”. W tests/test_folio.py obok przypadku Beneficiary dodaj pytanie „Adresat” z tym samym oczekiwanym wynikiem. Uruchom testy w terminalu PowerShell z katalogu projektu.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

Po zmianach w sposobie tworzenia wektorów zatrzymaj aplikację, zmień nazwę folio.sqlite3 na backup.sqlite3 i uruchom ponownie. Powstanie nowy indeks z trzema przykładami. Dodatkowe dokumenty pozostaną w kopii starej bazy.

## Dane i koszty

Pracuj wyłącznie na fikcyjnych PDF-ach z zaufanego źródła. Pliki, ich tekst i wektory pozostają w lokalnej bazie folio.sqlite3 bez szyfrowania. Wyszukiwanie i OCR działają lokalnie. Zakres polskich synonimów jest ograniczony. Reguły odczytują wybrane angielskie etykiety.

Opcjonalny tryb AI wymaga ustawienia OPENAI_API_KEY i OPENAI_MODEL w środowisku serwera. Po zaznaczeniu zgody i kliknięciu Search pages do OpenAI trafi pytanie i pełny odczytany tekst maksymalnie trzech stron. Mogą pojawić się opłaty. Przyciski przykładowych pytań zawsze używają lokalnego wyszukiwania. Nie zapisuj klucza w plikach projektu.
