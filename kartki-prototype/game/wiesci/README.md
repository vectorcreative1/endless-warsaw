# Ważne wieści!

Interaktywna kartka do ogłaszania ważnej nowiny. Kurier z nieba zrzuca tobołki, a odbiorca łapie je na koc trzymany przez nadawców. Każdy złapany tobołek zapala kolejną literę hasła („Łap, co niesie bocian!”).
Na końcu odbiorca dostaje kartkę z datą, miejscem, wiadomością i przyciskiem „Będę!”. Bohaterami są **nadawcy**: w grze stoją bokiem (cała postać) i trzymają koc, a na kartce końcowej machają z okna. Dziecka nie pokazujemy.

**Etap:** szablon na grafikach zastępczych.
- **Zimowa plansza** (teraz): panorama świątecznego miasteczka z „Zjazdu na sankach”, zaspy z „Pojedynku”.
- **Pozy Marty i Tomka:** z „Łap prezenty” (trzymanie koca) i z „Pojedynku” (radość w finale).
- **Bocian, tobołki i koc** są rysowane w kodzie.
- Pliki z `assets/` (lista niżej) podmienią zastępstwa automatycznie, bez zmian w kodzie.

## Kafelek
- **Etykieta:** Kartka interaktywna (czerwona pigułka, klasa `card`)
- **Tytuł:** Ważne wieści!
- **Opis:** Bocian przyniesie bliskim Waszą nowinę – z datą i zaproszeniem.
- **Podgląd:** `wiesci/index.html?preview=1`. Gra sama się rozgrywa w pętli (ok. 25 s): przylot, łapanie (para sama chodzi pod tobołki), finał. Bez dźwięku, przycisków i ekranu startowego.

## Uruchomienie
```bash
cd game
python3 -m http.server 8000
```
- http://localhost:8000/wiesci/index.html – demo (bociankowe, Ola i Bartek → Kasia, wszystkie pola)
- `…?occasion=ciaza` (bez daty i miejsca, więc bez karteczek), `&gender=chlopiec|dziewczynka|niespodzianka`
- `…?occasion=bociankowe`, `…?occasion=pepkowe` (data i miejsce, bez „co przynieść”)
- `…?occasion=slub`, `…?occasion=urodziny`: **ukryte wpisy testowe** (nie ma ich w przełączniku demo)
- `…?card=demo-wiesci` – kartka z `cards/demo-wiesci/card.js`
- `…?preview=1` – podgląd do kafelka (działa z każdą okazją)

Przełącznik okazji widać na ekranie startowym **tylko w demo** (bez `?card=`).

**Sterowanie:**
- przeciąganie palcem albo ruch myszy: para idzie za kursorem, a przy brzegu ekranu plansza przesuwa się dalej,
- ←/→ albo A/D (przytrzymanie = bieg wzdłuż ulicy),
- Spacja/Enter to stuknięcie (gwizd, pominięcie finału),
- M wycisza muzykę (jest też przycisk 🔊).

## Przebieg
| Krok | Co się dzieje | Akcja odbiorcy |
|---|---|---|
| start | „{Nadawca} ma/mają dla Ciebie ważne wieści!”, portrety nadawców, „Otwórz niebo” (startuje muzykę) | przycisk |
| gwizd | Kurier krąży z tobołkiem. Gwizd → ląduje na kominie, sapie, przekrzywia mu się czapka, rzuca żart | stuknięcie |
| mini-gra | Wchodzą nadawcy z kocem, a u góry pojawia się pasek z hasłem (litery zakryte). Kurier lata w lewo i prawo i zrzuca rzeczy łukiem, coraz szybciej i częściej. Szczegóły niżej | ruch |
| karteczki | Pod koniec z okna wylatują karteczki KIEDY? / GDZIE? / CO PRZYNIEŚĆ? (tylko te z danymi) | – |
| finał | Konfetti (przy `ciaza` w kolorach płci), nadawcy podskakują i przybijają piątkę, wielkie hasło na środku. Po ok. 3,8 s kartka końcowa; stuknięcie przyspiesza | – / stuknięcie |
| kartka | Kartka końcowa z przyciskami (bez zmian) | przyciski |

**Plansza:**
- Ulica ma ok. 2,5 ekranu szerokości (`SCENE.worldW` = 3000 px).
- Kamera rusza, gdy para wyjdzie poza środek ekranu (`SCENE.deadZone`).
- Warstwy przesuwają się z różną prędkością, co daje głębię: tło-panorama (połowa prędkości), zaspy za postaciami (razem z nimi), zaspa na pierwszym planie (szybciej). Do tego pada śnieg.
- Kurier lata nad ulicą, ale nie odlatuje od pary dalej niż na ok. ekran.
- Gdy tobołek spada poza ekranem, przy krawędzi miga strzałka z tobołkiem: trzeba podbiec.
- Złapany tobołek wlatuje do najbliższego okna kamienicy na tle (okno błyska).

**Mini-gra w szczegółach:**
- **Tobołek** odbija się od koca (koc ugina się jak trampolina) i leci łukiem do okna domu. W oknie błyska światło i zapala się kolejna litera hasła. Spacje i znaki (! ?) odsłaniają się same.
- **Krótkie hasła:** jedna litera potrzebuje 1–3 tobołków (`GAME.perLetterTarget` = 18 tobołków na całe hasło). Przy dwóch tobołkach litera najpierw jaśnieje, a potem świeci w całości.
- **Złoty tobołek** (ok. 8%) odsłania od razu całe następne słowo.
- **Wpadki** (ok. 16%): skarpetka, smoczek, czapeczka. Złapana wpadka → dymek „To nie to!” i spada z koca. Żadna litera nie przepada.
- **Pudło:** tobołek odbija się od śniegu. Para reaguje komicznie (zderzenie głowami z gwiazdkami, chwianie się albo przechylenie), a kurier rzuca żart z okazji.
- **Nie da się przegrać:** po 75 s albo gdy zapali się 60% hasła, reszta liter zapala się sama po kolei, a kurier robi pętlę radości. W tym czasie wylatują karteczki.
- Podpowiedź „Łap tobołki!” znika po pierwszym ruchu (albo sama po 7 s). W rogu jest licznik złapanych tobołków 🎁.

Tempo ustawia obiekt `GAME` w `index.html`: `duration`, `autoAt`, `dropEvery`, `gravity`, `courierSpeed`, `goldChance`, `junkChance`, `perLetterTarget`, `keySpeed`.

## Dane kartki: `cards/<id>/card.js`
```js
window.CARD = {
  "id": "ola-bartek-wiesci-1a2b",
  "game": "wiesci",
  "occasion": "bociankowe",          // ciaza | bociankowe | pepkowe (testowo: slub, urodziny)
  "senders": ["Ola", "Bartek"],      // 1 lub 2 osoby, mianownik
  "senderCards": ["ola-1234", "bartek-5678"],   // id osób: stąd pozy hold / cheer / wave (w tej samej kolejności co senders)
  "recipient": "Kasia",              // opcjonalnie; na starcie „Dla: Kasia”
  "gender": "niespodzianka",         // tylko ciaza: niespodzianka | chlopiec | dziewczynka (kolory koca, konfetti, tobołków)
  "when": "2027-04-12T16:00",        // opcjonalnie; "RRRR-MM-DD" (cały dzień) albo "RRRR-MM-DDTGG:MM"
  "where": "Ogród u Oli, ul. Lipowa 5, Kraków", // opcjonalnie; idzie do mapy i kalendarza
  "bring": "Ulubioną książkę z dzieciństwa z dedykacją", // opcjonalnie
  "message": "Nie możemy się doczekać!",        // opcjonalnie, do ok. 120 znaków
  "rsvpPhone": "48600000000",        // opcjonalnie, tylko cyfry z kierunkowym (inne znaki gra usuwa)
  "people": ["Ola", "Bartek"]
};
```
- Pola są takie same jak wcześniej.
- Puste lub brakujące `when`, `where`, `bring` → brak karteczki, brak wiersza na kartce, brak przycisku kalendarza lub mapy.
- Jedna osoba: po obu stronach koca stoi ta sama postać.
- Dwie osoby wypisujemy jako „Ola i Bartek”. Nagłówek startu ma wariant dla 1 i 2 osób („ma” / „mają”), bez odmiany imion.
- Strona może czytać listę okazji i teksty z `window.WIESCI` (`OCCASIONS`, `TEXTS`, `PALETTES`, `GAME`…), np. do formularza.

## Okazje (obiekt `OCCASIONS` w `index.html`)
| `occasion` | Kurier | Trzymają | Spada | Hasło | Główny przycisk | Kolory |
|---|---|---|---|---|---|---|
| `ciaza` | bocian, czapka listonosza | koc w kropki | tobołek | BĘDZIE NAS WIĘCEJ! | Wyślij gratulacje | z `gender`: żółty + miętowy / błękit / róż |
| `bociankowe` | bocian, czapka imprezowa | koc w kropki | tobołek z balonikiem | ZAPRASZAMY NA BOCIANKOWE! | Będę! | imprezowe |
| `pepkowe` | bocian, czapka listonosza | koc w kropki | tobołek | ŚWIĘTUJEMY NOWEGO CZŁONKA RODZINY! | Będę! | rodzinne |
| `slub` *(ukryty)* | dwa gołębie | welon | obrączki, koperty | BIERZEMY ŚLUB! | Będę! | biel, róż, złoto |
| `urodziny` *(ukryty)* | balon z koszem | obrus w kratkę | prezenty, baloniki | ZAPRASZAMY NA URODZINY! | Będę! | kolorowe |

**Nowa okazja** = nowy wpis w `OCCASIONS` + pliki w `assets/`. Logika się nie zmienia. Pola wpisu:

| Pole | Wartość |
|---|---|
| `label` | nazwa w przełączniku demo |
| `courier` | klucz z `COURIERS` (`stork`, `doves`, `balloon`) |
| `hat` | klucz z `HATS` albo `null` |
| `holdItem` | klucz z `HOLD_ITEMS` (`blanket`, `veil`, `tablecloth`) |
| `dropItem` | klucz albo lista kluczy z `DROP_ITEMS`; z listy gra losuje |
| `junk` | lista kluczy z `JUNK`; opcjonalnie, domyślnie wszystkie |
| `palette` | klucz z `PALETTES` albo `'gender'` |
| `slogan` | hasło okazji |
| `primary` | `'rsvp'` albo `'congrats'` |
| `calTitle` | tytuł wydarzenia w kalendarzu |
| `jokes` | lista żartów kuriera |
| `hidden` | `true` = nie ma go w przełączniku demo |

Rejestry `COURIERS`, `HOLD_ITEMS`, `DROP_ITEMS` i `JUNK` mają nazwy plików i kotwice. Dopóki brakuje plików, gra rysuje zastępstwa.

## Przyciski na kartce końcowej (bez zmian)
| Przycisk | Co robi |
|---|---|
| **Będę!** (główny, bez `rsvpPhone` ukryty) | Otwiera `https://wa.me/<rsvpPhone>?text=Będę! Do zobaczenia 12.04 🎉` (bez daty: „Będę! Do zobaczenia 🎉”). Najpierw wysyła zdarzenie `wiesci:odpowiedz`; `preventDefault()` pozwala stronie przejąć akcję. |
| **Wyślij gratulacje** (zamiast „Będę!” przy `ciaza`) | WhatsApp z „Gratulacje! Ale wieści! 💛”. Bez numeru otwiera `wa.me/?text=…`, a odbiorca sam wybiera rozmowę. |
| **Dodaj do kalendarza** (tylko z `when`) | Pobiera `wazne-wiesci.ics` zrobiony w przeglądarce: tytuł `calTitle`, miejsce, opis (hasło, nadawcy, co przynieść, wiadomość). Z godziną wydarzenie trwa 3 h, bez godziny cały dzień. |
| **Pokaż na mapie** (tylko z `where`) | Otwiera `https://www.google.com/maps/search/?api=1&query=<where>`. |
| **Zapisz kartkę** | PNG 1080×1920 (pion) z osobnego canvasu: okno z nadawcami, hasło, informacje, wiadomość. Na telefonie arkusz udostępniania, na komputerze pobranie `wazne-wiesci-<nadawcy>.png`. |
| **Wyślij własne ogłoszenie** (`id="shareBtn"`) | Zdarzenie `wiesci:wlasne`, potem `/?game=wiesci` (`CONFIG.ownUrl`). `home.js` blokuje przycisk w planie Standard. |

## Postacie: pozy `hold`, `cheer`, `wave`
Pozy są opisane w obiekcie `POSES`, a zastępstwa w `PLACEHOLDER_PEOPLE`. Pliki: `cards/<senderCard>/wiesci/<poza>.png`.

**Wspólne zasady:**
- **Wejście:** `master.png` osoby (obraz 1) + bloki KEEP i BG z `prompty/2_styl_i_zasady.txt`.
- **Tło:** płaska zieleń `#00FF00`; gra sama ją wycina. Bez zieleni na postaci.
- **Skala:** obie osoby w tej samej skali (głowa podobnej wielkości).
- **Kierunek:** `hold` i `cheer` to **cała postać z boku, patrząca w prawo**. Osobę stojącą po prawej gra odbija lustrzanie. Odbicie odwraca też napis na swetrze, dlatego dla drugiej osoby warto zrobić `hold_left.png` (ta sama poza, patrzy w lewo). Gra użyje go zamiast odbicia.

### `hold` – trzyma koc (mini-gra)
- **Kadr:** cała postać, stopy przy dolnej krawędzi. **Widok:** z boku (profil / trzy czwarte), patrzy w prawo. **Proporcje:** 2:3.
- **Rozmiar w grze:** wysokość ok. 290 px (`POSES.hold.height`).
- **Poza:** pochylona do przodu, obie ręce wyciągnięte przed siebie na wysokości pasa, pięści zaciśnięte, jakby trzymała brzeg koca. Jak w „Łap prezenty”, tylko bez worka.
- **Położenie dłoni:** `POSES.hold.hand` = `{ x, y }` (ułamki obrazka od lewej i od góry). Teraz `{ x: .66, y: .5 }`. Po pierwszych wygenerowanych pozach trzeba to sprawdzić.
- **Pliki:** `hold.png` (patrzy w prawo), opcjonalnie `hold_left.png` (patrzy w lewo, dla drugiej osoby).
- **Opis po angielsku:**
  > Image 1 is our finished 3D character. Draw this exact character full body, seen from the side (three-quarter profile) facing RIGHT, leaning forward with both arms stretched out in front at waist height, fists closed as if holding the edge of a big blanket, knees slightly bent, excited smile, eyes looking up at the sky. Keep the SAME red sweater with the knitted name exactly as in image 1. Same modern Disney / Pixar 3D render style, same warm lighting as image 1. Background: one flat pure green colour #00FF00 filling the whole image, no shadows, no floor, no blanket, no sack, no text, no extra objects. Do not use green anywhere on the character. Feet at the bottom edge.
- Dla `hold_left.png` ten sam opis z „facing LEFT”.

### `cheer` – radość w finale
- **Kadr:** cała postać, ta sama skala co `hold`. **Widok:** z boku, patrzy w prawo. **Proporcje:** 1:2. **Rozmiar w grze:** ok. 320 px.
- **Poza:** pięść wysoko w górze, druga ręka przy piersi, otwarte usta, radość. Jak `win` z „Pojedynku”.
- Gra **nie odbija** tej pozy (napis zostaje czytelny), więc w finale obie osoby patrzą w prawo.
- Bez tego pliku gra pokazuje w finale pozę `hold` z podskokiem.
- **Opis po angielsku:**
  > Image 1 is our finished 3D character. Draw this exact character full body, seen from the side (three-quarter profile) facing RIGHT, cheering with one fist raised high above the head, the other fist at the chest, huge happy open-mouth smile. Keep the SAME red sweater with the knitted name exactly as in image 1. Same modern Disney / Pixar 3D render style, same warm lighting as image 1. Background: one flat pure green colour #00FF00 filling the whole image, no shadows, no floor, no text, no extra objects. Do not use green anywhere on the character. Feet at the bottom edge, some green space above the raised fist.

### `wave` – macha z okna (kartka końcowa)
- **Kadr:** od pasa w górę (pas tuż przy dolnej krawędzi). **Widok:** przodem. **Proporcje:** 1:1.
- **Rozmiar w grze:** wysokość ok. 240 px w oknie 290×236 px; w PNG ok. 2× większa.
- **Opis po angielsku:**
  > Image 1 is our finished 3D character. Draw this exact character seen from the waist up, facing the viewer, leaning slightly forward as if looking out of a window, one hand raised high and waving happily, the other hand resting in front at waist level, big joyful smile, eyes looking at the viewer. Keep the SAME red sweater with the knitted name exactly as in image 1. Same modern Disney / Pixar 3D render style, same warm lighting as image 1. Background: one flat pure green colour #00FF00 filling the whole image, no shadows, no floor, no window frame, no gradient, no text, no extra objects. Do not use green anywhere on the character. Leave some green space above the head and above the raised hand.

### Zastępstwo na teraz (`PLACEHOLDER_PEOPLE`, folder `assets/placeholder/`)
| Plik | Skąd | Uwagi |
|---|---|---|
| `marta_hold.png`, `tomek_hold.png` | `postacie/*/lap-prezenty/hero_bottom_*.png` | Marta patrzy w prawo, Tomek w lewo. Worek gra wymazuje prostokątami `erase`; resztę zasłania koc |
| `marta_cheer.png`, `tomek_cheer.png` | `postacie/*/pojedynek/*_win.png` | |
| `marta.png`, `tomek.png` | mastery zmniejszone do 760 px | kadr od pasa w górę do okna na kartce końcowej |

- **Ścieżka do prawdziwych póz:** `CONFIG.personSrc(id, pose)`. Jeśli pliku nie ma, gra bierze zastępstwo.
- Po podpięciu generatora pliki postaci z `placeholder/` można usunąć.
- Portrety na ekranie startowym gra wycina sama z górnej części pozy.

## Tła (obiekt `BACKGROUNDS`)
| Klucz | Co to |
|---|---|
| `zima` (teraz, `CONFIG.scene`) | panorama `bg_zima.jpg`, a do czasu wygenerowania `placeholder/bg_zima.jpg` (kopia `tla/sanki_miasteczko.jpg`, 2799×1340). Gra dokleja jej lustrzane odbicie, więc ulica jest dwa razy szersza: w środku powstaje symetryczna kamienica. Zaspa z przodu `placeholder/front_snow.png` i zaspy w tle `placeholder/mound0–4.png` pochodzą z „Pojedynku”. Pada śnieg |
| `wiosna` | tło rysowane kodem (dom z oknem, brzozy, trawnik). Na wiosnę wystarczy ustawić `CONFIG.scene = 'wiosna'` albo dodać wpis z wygenerowaną wiosenną panoramą |

**Nowe tło** = nowy wpis w `BACKGROUNDS` z polami:
- `file` – nazwa pliku w `assets/`,
- `chimneys` – kominy, na których siada kurier,
- `windows` – okna, do których wlatują tobołki,
- opcjonalnie `front`, `mounds`, `snow`, `mirror`, `parallax`.

Punkty podaje się w pikselach oryginalnego obrazka. Adres `…?debug=1` pokazuje je na ekranie jako kropki (w = okna, c = kominy), co ułatwia ustawienie.

## Grafiki do wygenerowania później (`assets/`)
Każdy plik jest opcjonalny. Brak pliku oznacza zastępstwo z kodu. Sprite'y mogą być na zieleni `#00FF00` (gra wycina klucz) albo z przezroczystością. **Nie używać zieleni w samych rysunkach.**

| Plik | Co to | Uwagi |
|---|---|---|
| `bg_zima.jpg` | szeroka panorama ok. 2800×1340: zimowe świąteczne miasteczko o zachodzie słońca, kamienice z oświetlonymi oknami i kominami, w dolnej 1/3 pusty, równy plac ze śniegiem | styl jak tła innych gier. Po podmianie ustaw w `BACKGROUNDS.zima` kominy i okna (pomaga `?debug=1`). Wiosną: `bg_wiosna.jpg` w tym samym układzie |
| `courier_stork_fly.png` | bocian w locie, profil, **patrzy w prawo**, skrzydła rozłożone, nogi z tyłu, dziób lekko otwarty (trzyma supeł) | bez czapki i bez tobołka (to osobne warstwy). Kotwice w `COURIERS.stork` |
| `courier_stork_sit.png` | bocian stojący na kominie, profil, patrzy w prawo, zmęczony, skrzydła złożone | bez czapki i tobołka; stopy przy dolnej krawędzi |
| `hat_cap.png` | granatowa czapka listonosza z czerwonym otokiem i złotą plakietką | osobno, żeby mogła się przekrzywiać |
| `hat_party.png` | stożkowa imprezowa czapeczka w paski z pomponem | dla `bociankowe` |
| `hold_blanket.png` | koc w kropki widziany z przodu, rozpięty poziomo i lekko ugięty w środku | gra rozciąga go między dłońmi; górna krawędź ok. 20% wysokości od góry |
| `drop_bundle.png` | tobołek: tkanina w groszki zawiązana u góry wstążką z kokardą | wys. ok. 110 px w grze |
| `drop_bundle_gold.png` | złoty tobołek (złota tkanina, błyszczy) | gra dodaje poświatę i iskry |
| `drop_sock.png` | skarpetka niemowlęca | wpadka |
| `drop_pacifier.png` | smoczek | wpadka |
| `drop_hat.png` | czapeczka niemowlęca z pomponem | wpadka |
| `card_bg.png` | tło kartki końcowej w pionie 1080×1920 (kremowe, ozdobna złota ramka) | używane w PNG „Zapisz kartkę” |
| `music.mp3` | pogodna, lekka muzyka w pętli | |
| `whistle.mp3` | gwizd „fiu-fiuu” | teraz syntezowany w WebAudio |
| `pop.mp3` | wylot karteczki | teraz syntezowany w WebAudio |

Pliki dla ukrytych okazji (też opcjonalne):
- **Bociankowe:** `drop_bundle_balloon.png`.
- **Ślub:** `drop_rings.png`, `drop_envelope.png`, `hold_veil.png`, `courier_doves_fly.png` / `courier_doves_sit.png`.
- **Urodziny:** `drop_gift.png`, `drop_balloon.png`, `hold_tablecloth.png`, `courier_balloon.png`.

Kurier i czapka to dwie osobne warstwy. Dzięki temu jeden bocian obsłuży wszystkie okazje, a czapka może się przekrzywiać przy lądowaniu.

Pozostałe efekty (konfetti, padający śnieg, sapanie, iskry, błysk w oknie, strzałki przy krawędzi) są w kodzie.

## Do akceptacji
- **Teksty:** obiekt `TEXTS` na górze `index.html`.
  - Nowe: podpowiedź gry, warianty „To nie to!”, licznik, karteczki.
  - Żarty bociana są w `STORK_JOKES` (dotychczasowe + „Ups! To nie ten komin!”).
- **Nowe żarty do akceptacji:**
  - Ślub: „Gruchu-gruchu… ups!”, „Ale to ciężkie!”, „Ale o co tu chodzi?”.
  - Urodziny: „Wiatr zniósł mnie z kursu!”, „Tort leci osobnym lotem!”, „Kto tu ma urodziny?”.
- **Kolory:** obiekt `PALETTES` (nowe palety `slub` i `urodziny`).
- **Tempo gry:** obiekt `GAME`.

## Uwagi
- Ekran 1280×720 w poziomie, skalowany w całości (canvas + nakładki HTML). Na telefonie w pionie gra pokazuje „Obróć telefon poziomo 🔄”.
- Dopóki nie ma grafik, konsola przeglądarki pokazuje błędy 404 dla brakujących plików z `assets/`. Tak ma być: gra wtedy rysuje zastępstwa.
- Przykładowa kartka do testów: `game/cards/demo-wiesci/card.js`.
