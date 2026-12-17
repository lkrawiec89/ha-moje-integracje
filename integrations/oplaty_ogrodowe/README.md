# Opłaty Ogrodowe (ROD) – Integracja Home Assistant

Niestandardowa integracja (**Custom Component**) dla Home Assistant umożliwiająca integrację z systemem **Opłaty Ogrodowe** (ROD – Rodzinne Ogrody Działkowe, platforma [oplatyogrodowe.pl](https://oplatyogrodowe.pl)).

---

## 🌟 Funkcje

* **Automatyczna konfiguracja z poziomu interfejsu GUI:**
  * Wybór Twojego miasta i Ogrodu Działkowego (ROD) z listy rozwijanej pobieranej na żywo z serwera.
  * Wybór numeru działki z listy.
  * Autoryzacja za pomocą PIN-u lub hasła.
* **Finanse i płatności:**
  * `sensor.rod_..._pozostalo_do_zaplaty` (PLN, klasa `monetary`) – kwota pozostała do uregulowania.
  * `sensor.rod_..._kwota_zaplacona` (PLN, klasa `monetary`) – suma dotychczasowych wpłat.
  * `sensor.rod_..._naliczenia_razem` (PLN, klasa `monetary`) – łączne naliczenia.
  * `binary_sensor.rod_..._zaleglosc_w_oplatach` (klasa `problem`) – stan `ON`, jeśli są nieopłacone rachunki.
* **Liczniki mediów (Integracja z Energy Dashboard):**
  * `sensor.rod_..._licznik_wody` (m³, klasa `water`) – stan podlicznika wody + data odczytu.
  * `sensor.rod_..._licznik_energii_elektrycznej` (kWh, klasa `energy`) – stan podlicznika energii + data odczytu.
* **Organizacja i zarząd ROD:**
  * `sensor.rod_..._ostatni_komunikat_zarzadu` – tytuł, treść i data najnowszego ogłoszenia zarządu.
  * `binary_sensor.rod_..._komunikaty_od_zarzadu` – informacja o dostępnych komunikatach.
  * `sensor.rod_..._prace_spoleczne` (godziny) – liczba przepracowanych godzin na rzecz ogrodu.
  * `sensor.rod_..._konto_bankowe_do_wplat` – numer rachunku bankowego ogrodu wraz z wygenerowanym sugerowanym tytułem przelewu w atrybutach.
  * `sensor.rod_..._powierzchnia_dzialki` (m²) – metraż działki oraz dane formalne nabycia.

---

## 📦 Instalacja

### Metoda 1: Kopiowanie ręczne (Zalecana)

1. Skopiuj katalog `custom_components/oplaty_ogrodowe` do katalogu konfiguracji Twojego Home Assistanta:
   ```text
   /config/custom_components/oplaty_ogrodowe
   ```
2. Uruchom ponownie Home Assistant (`Ustawienia` $\rightarrow$ `System` $\rightarrow$ `Uruchom ponownie`).
3. Przejdź do `Ustawienia` $\rightarrow$ `Urządzenia oraz usługi` $\rightarrow$ `Dodaj integrację`.
4. Wyszukaj **Opłaty Ogrodowe (ROD)**.
5. Postępuj zgodnie z instrukcjami na ekranie:
   * Wybierz miasto i swój ogród ROD,
   * Wybierz numer działki,
   * Wpisz PIN lub hasło.

### Metoda 2: HACS (Jako niestandardowe repozytorium)

1. W HACS przejdź do zakładki **Integracje**.
2. Kliknij ikonę menu z trzema kropkami w prawym górnym rogu i wybierz **Repozytoria niestandardowe**.
3. Wklej link do repozytorium i jako kategorię wybierz **Integracja**.
4. Zainstaluj integrację i uruchom ponownie Home Assistanta.

---

## 🔔 Przykładowe automatyzacje

### 1. Powiadomienie na telefon o nowym rachunku lub zaległości
```yaml
alias: "ROD: Powiadomienie o zaległości"
trigger:
  - platform: numeric_state
    entity_id: sensor.rod_demo_dzialka_01_pozostalo_do_zaplaty
    above: 0
action:
  - service: notify.notify
    data:
      title: "Zaległość w opłatach ogrodowych!"
      message: "Do zapłaty pozostało: {{ states('sensor.rod_demo_dzialka_01_pozostalo_do_zaplaty') }} PLN."
```

### 2. Powiadomienie o nowym komunikacie od zarządu ROD
```yaml
alias: "ROD: Nowy komunikat zarządu"
trigger:
  - platform: state
    entity_id: sensor.rod_demo_dzialka_01_ostatni_komunikat_zarzadu
action:
  - service: notify.notify
    data:
      title: "Nowy komunikat zarządu ROD!"
      message: >
        Tytuł: {{ states('sensor.rod_demo_dzialka_01_ostatni_komunikat_zarzadu') }}
        Treść: {{ state_attr('sensor.rod_demo_dzialka_01_ostatni_komunikat_zarzadu', 'tresc') }}
```

---

## 📊 Karta Lovelace (Przykładowy widok na pulpicie)

```yaml
type: entities
title: Działka ROD
entities:
  - entity: sensor.rod_demo_dzialka_01_pozostalo_do_zaplaty
    name: Pozostało do zapłaty
  - entity: sensor.rod_demo_dzialka_01_kwota_zaplacona
    name: Zapłacono
  - entity: binary_sensor.rod_demo_dzialka_01_zaleglosc_w_oplatach
    name: Status płatności
  - entity: sensor.rod_demo_dzialka_01_licznik_wody
    name: Licznik wody
  - entity: sensor.rod_demo_dzialka_01_licznik_energii_elektrycznej
    name: Licznik prądu
  - entity: sensor.rod_demo_dzialka_01_prace_spoleczne
    name: Prace społeczne
  - entity: sensor.rod_demo_dzialka_01_ostatni_komunikat_zarzadu
    name: Zarząd ROD
  - entity: sensor.rod_demo_dzialka_01_konto_bankowe_do_wplat
    name: Konto bankowe
```
