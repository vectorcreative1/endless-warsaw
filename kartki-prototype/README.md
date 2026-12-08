# Kartki — prototyp „gra z twoją twarzą”

Zdjęcie osoby → 4 pozy bohatera z workiem (Nano Banana) → gra „Łap prezenty” z tą osobą.

```
studio/make_card.py   generacja kartki (opis osoby → 4 pozy → wycięcie tła → wyrównanie do worka)
studio/work/<id>/     surowe odpowiedzi modelu + check.png do kontroli (nie commitować — zdjęcia ludzi)
game/                 kopia vectra-gift-catch, która czyta ?card=<id>
game/cards/<id>/      hero_*.png + card.js
```

## Uruchomienie: strona (zdjęcie → gra)

```bash
python3 studio/server.py           # http://127.0.0.1:8765 – imię, zdjęcie, zgoda, „Zrób grę!”
python3 studio/server.py --selftest   # to samo bez API (oryginalne pozy) – test przepływu
```

Klucz Magnific: `~/.config/kartki/magnific.key` (albo `MAGNIFIC_API_KEY`). Bez niego skrypt użyje Gemini (`~/.config/kartki/gemini.key`).
Jeśli worek w pozie nie trafia na miejsce (`iou` < 0.55), poza jest generowana ponownie (maks. 2 razy).

## Uruchomienie: z terminala

```bash
export GEMINI_API_KEY=...        # tylko w terminalu, nie w plikach
python3 studio/make_card.py --photo ~/zdjecie.jpg --id babcia-ania --name "Babcia Ania"
open "game/index.html?card=babcia-ania"
```

Test bez API (sprawdza wycięcie i wyrównanie na oryginalnych pozach): `python3 studio/make_card.py --selftest --name "Test"` → `game/index.html?card=selftest`.

Modele: `GEMINI_IMAGE_MODEL` (domyślnie `gemini-2.5-flash-image`; dla większego podobieństwa spróbuj `gemini-3-pro-image-preview`), `GEMINI_TEXT_MODEL` (`gemini-2.5-flash`).

## Co sprawdzić po generacji

- `studio/work/<id>/check.png`: fioletowa linia = krawędź worka, w którą gra „wrzuca” prezenty. Musi leżeć na futrze worka.
- `iou` w logu: poniżej 0.55 oznacza, że worek się rozjechał i pozę trzeba wygenerować ponownie.
- Podobieństwo twarzy i to, czy wszystkie 4 pozy wyglądają jak jedna postać.

## Czego jeszcze nie ma (to już etap MVP)

Strona do przesyłania zdjęcia, backend z kluczem, kolejka, ponowna generacja jednej pozy, udostępnianie (WhatsApp/Messenger), rodzinny ranking, usuwanie zdjęcia po generacji.
