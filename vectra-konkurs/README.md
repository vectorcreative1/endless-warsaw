# Konkurs Vectra „Łap prezenty” (prototyp lokalny)

Strona konkursu: wybór bohatera (Dzisiek albo postać ze zdjęcia) → e-mail i regulamin → gra → pocztówka z wynikiem do udostępnienia.

```bash
python3 server.py              # http://127.0.0.1:8770
python3 server.py --selftest   # bez Nano Banana – test przepływu
python3 server.py --dzisiek-postcard   # pocztówka z Dziśkiem (1 wywołanie, już zrobiona: site/assets/postcard_dzisiek.jpg)
```

- Postać ze zdjęcia: kod z `../kartki-prototype/studio/make_card.py` (klucz Magnific w `~/.config/kartki/magnific.key`), wynik w `site/cards/<id>/`, + `postcard.jpg`.
- Uczestnicy i wyniki: `data/konkurs.sqlite` (e-mail nie wychodzi z serwera). Zgody na zdjęcie: `data/photo_consents.jsonl`.
- Wynik przyjmowany tylko z „biletem” rozgrywki i jeśli da się go zdobyć w czasie, który minął (`max_score`).
- Podgląd pocztówki: `game.html?postcard=340` (z `&card=<id>` dla postaci gracza).

Przed wystawieniem do internetu: serwer + domena, potwierdzanie e-maila kodem (teraz ten sam e-mail = ten sam uczestnik bez sprawdzania), limit generacji na osobę, regulamin.
