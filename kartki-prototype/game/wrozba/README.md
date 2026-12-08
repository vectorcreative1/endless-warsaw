# Wróżba od…

Interaktywna kartka: nadawca zostaje wróżką i przepowiada odbiorcy 4 zabawne wróżby.
Na końcu odbiorca dostaje kartkę z kompletem wróżb (do zapisania jako PNG w pionie).

## Kafelek
- **Etykieta:** Kartka interaktywna (czerwona pigułka, klasa `card`)
- **Tytuł:** Wróżba od…
- **Opis:** Zostań wróżką i wywróż bliskim 4 zabawne przepowiednie!
- **Podgląd:** `wrozba/index.html?preview=1` (sam się odtwarza w pętli, bez dźwięku i przycisków)

## Uruchomienie
```bash
cd game
python3 -m http.server 8000
```
- http://localhost:8000/wrozba/index.html: tryb demo (Marta → Kasia, wersja ogólna, losowanie przy starcie)
- http://localhost:8000/wrozba/index.html?v=nowy-rok&year=2027: demo noworoczne
- http://localhost:8000/wrozba/index.html?card=demo-wrozba: kartka z `cards/demo-wrozba/card.js` (noworoczna, stałe wróżby)
- http://localhost:8000/wrozba/index.html?preview=1: podgląd do kafelka

Sterowanie: dotyk/klik w dowolnym miejscu sceny, spacja/Enter (dalej), ←/→ wybór karty, M wycisza muzykę (jest też przycisk 🔊).

## Dane kartki: `cards/<id>/card.js`
```js
window.CARD = {
  "id": "marta-wrozba-1a2b",
  "game": "wrozba",
  "sender": "Marta",            // imię nadawcy (mianownik), wróżka
  "senderCard": "marta-7572",   // id osoby nadawcy: stąd poza wróżki
  "recipient": "Kasia",         // imię odbiorcy (mianownik)
  "message": "Bo kawa z Tobą to najlepsza wróżba.",   // opcjonalnie, do ok. 120 znaków; "" = bez wiadomości
  "version": "ogolna",          // "ogolna" | "nowy-rok"
  "year": 2027,                 // tylko dla "nowy-rok"
  "picks": [3, 7, 0, 4]         // indeksy wróżb: [miłość (kula), pieniądze (karta), radość (wosk), podróże (fusy)]
};
```
- `picks` losuje strona **przy tworzeniu kartki** i zapisuje. Zakresy: wersja ogólna 0–9 w każdej sferze, noworoczna 0–5.
  Ponowne otwarcie linku pokazuje te same wróżby. Wybór jednej z trzech kart to tylko zabawa (wynik się nie zmienia).
  Złe lub brakujące `picks` → gra losuje sama.
- Wszystkie teksty (wróżby, nagłówki, reakcje, podpowiedzi wiadomości do formularza) są w obiekcie `TEXT` na górze `index.html`.
  Strona może je stamtąd czytać (`window.WROZBA.TEXT`), np. podpowiedzi wiadomości w formularzu: `TEXT.messageHints`.
- Rok w wersji noworocznej to zmienna `{rok}` w tekstach, więc za rok wystarczy zmienić `year` w danych kartki.

## Przyciski na kartce końcowej
| Przycisk | Co robi teraz | Do podpięcia |
|---|---|---|
| **Teraz Ty mi wywróż!** (główny) | Wysyła zdarzenie `wrozba:rewanz` (`detail.recipient` = imię nadawcy). Jeśli nikt go nie przechwyci (`preventDefault()`), przechodzi na `/?game=wrozba&recipient=<Nadawca>`. | Formularz nowej kartki z wpisanym odbiorcą. Adres w `CONFIG.revengeUrl`. |
| **Zapisz kartkę** | PNG 1080×1920 (pion) rysowany na osobnym canvasie. Na telefonie arkusz udostępniania (zapis do zdjęć), na komputerze pobranie pliku `wrozba-od-<nadawca>.png`. | – |
| **Wyślij własną wróżbę** (`id="shareBtn"`) | Zdarzenie `wrozba:wlasna`, potem `/?game=wrozba`. `home.js` blokuje przycisk w planie Standard. | Adres w `CONFIG.ownUrl`. |

## Postać: nowa poza `fortune_idle`
Gra potrzebuje **jednej** pozy. Ruch robi animacja (kołysanie, oddech, poświata, przybliżenie kamery), nie kolejne pozy.

1. **Nazwa pliku:** `fortune_idle` → `cards/<senderCard>/wrozba/fortune_idle.png` (PNG z przezroczystością; zieleń gra też wytnie sama).
2. **Wejście:** `master.png` osoby (obraz 1) + bloki KEEP i BG z `prompty/2_styl_i_zasady.txt`. Model Nano Banana Pro, 2K.
3. **Opis po angielsku** (sprawdzony na Marcie, wynik w `assets/fortune_idle.png`; „Marta” w ubraniu = imię z mastera):
   > Image 1 is our finished 3D character. Draw this exact character as a friendly fortune teller, seen from the waist up, facing the viewer in a slight three-quarter view, sitting behind a table (the table is NOT drawn), both forearms resting forward as if on a tabletop, hands open and slightly raised as if hovering over a crystal ball (no ball drawn), playful mysterious smile, one eyebrow slightly raised. Outfit: the SAME red sweater with the knitted name exactly as in image 1, plus a soft fringed shawl in deep plum with small gold embroidered stars draped over the shoulders, and a matching plum headscarf tied around the head with a small gold coin trim – hair still visible. Big gold hoop earrings. Same modern Disney / Pixar 3D render style, same lighting as image 1. Background: one flat pure green colour #00FF00 filling the whole image, no shadows, no floor, no gradient, no text, no extra objects. Do not use green anywhere on the character.
4. **Kadr:** od pasa w górę, z zapasem zieleni nad głową (pierwsza próba ucięła czubek chusty; poprawione przez rozszerzenie obrazka w Magnific, Nano Banana Flash, 75 kr.). Model czasem dorysowuje nogi pod stołem: przyciąć od tuż nad chustą do tuż pod przedramionami.
5. **Widok:** przodem, lekko 3/4.
6. **Proporcje:** 3:4 (po przycięciu ok. 1:0,92).
7. **Rozmiar w grze:** wysokość pozy `charH: 462` px przy ekranie 1280×720 (czubek głowy ok. y 18), dół przedramion na tylnej krawędzi blatu (y ≈ 440), imię na swetrze nad kulą.

Stół, kula, karty, świeca i filiżanka to osobne warstwy w grze: **nie rysować ich z postacią.**

### Co podmienić przy podpięciu generatora (obiekt `CONFIG` w `index.html`)
- `characterSrc`: ścieżka do pozy (teraz `../cards/<senderCard>/wrozba/fortune_idle.png`). Jeśli plik nie istnieje, gra bierze **zastępstwo** `assets/fortune_idle.png` (poza wróżki Marty wygenerowana według opisu powyżej).
- `realCrop`: kadr prawdziwej pozy (domyślnie cały obrazek).
- `portraitCrop`: wycinek twarzy na portret (start i kartka końcowa), w ułamkach szerokości/wysokości postaci. Sprawdzić na pierwszej prawdziwej pozie.
- `charH`, `charX`, `charY`: rozmiar i położenie postaci na scenie.
- Po podpięciu `assets/fortune_idle.png` zostaje tylko jako zapas, gdy pozy osoby brak.

## Grafiki (`assets/`, Nano Banana Pro przez Magnific, 2k → zmniejszone do JPG)
| Plik | Co | Uwagi |
|---|---|---|
| `fortune_idle.png` | poza wróżki Marty (zastępstwo, wejście: `postacie/marta/master_marta-7572.png`) | zieleń wycinana w grze; przycięta od czubka chusty do przedramion |
| `bg.jpg`, `bg_ny.jpg` | salon wróżb: ogólny i noworoczny (fajerwerki, serpentyny, balony) | 1920×1072 |
| `table.jpg` | stolik z obrusem na zieleni | gra wycina zieleń, bierze dolne 66% (u góry była smuga) i rozciąga blat |
| `props.jpg` | arkusz 2×2: kula, świeca, miska z wodą, filiżanka | na zieleni |
| `cards.jpg` | arkusz 2×1: rewers karty, złoty awers | na zieleni |
| `shapes.jpg` | arkusz 5×2: kanapa, budzik, filiżanka, nuta, walizka / pinezka, pizza, kot, palma, rozbłysk | wosk; wersja „fusy” to ten sam rysunek przyciemniony w kodzie |
| `icons.jpg` | arkusz 2×2: ikony sfer (serce, monety, iskry, samolot) | na zieleni |
| `card_h.jpg`, `card_v.jpg` | tło kartki końcowej: w grze (poziom) i w PNG (pion) | |

Arkusze są cięte automatycznie (siatka + przycięcie przezroczystych brzegów), a zieleń wycinana w przeglądarce przy starcie (`keyGreen`).
Brak któregoś pliku = gra rysuje zastępstwo z kodu. Kotara, poświaty, iskry, mgła w kuli i krople wosku są animowane w kodzie.
`assets/music.mp3` to tymczasowo kopia muzyki z pojedynku; do podmiany na spokojną „magiczną” muzykę.
Efekty dźwiękowe (kotara, rozbłysk, karta, wosk, fusy) są syntezowane w WebAudio, bez plików.

## Uwagi
- Ekran 1280×720 w poziomie, skalowany w całości (canvas + nakładki HTML); na telefonie w pionie „Obróć telefon poziomo 🔄”.
  Scena i kartka końcowa to osobne warstwy, więc ewentualny układ pionowy dla kartek da się dodać bez przebudowy.
- Brak wiadomości od nadawcy: wróżka nic nie mówi na początku i od razu zaprasza do kuli (nie dopisujemy nowych tekstów).
- Reakcje wróżki nie powtarzają się w jednym seansie (pula uniwersalna + pula danego rekwizytu).
