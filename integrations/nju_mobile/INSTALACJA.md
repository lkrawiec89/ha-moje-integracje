# nju mobile (nieoficjalna) — integracja Home Assistant

1. Skopiuj folder `custom_components/nju_mobile` do `/config/custom_components/` w Home Assistant
   (np. przez dodatek Studio Code Server lub Samba).
2. Zrestartuj Home Assistant (Ustawienia → System → Uruchom ponownie).
3. Ustawienia → Urządzenia i usługi → Dodaj integrację → „nju mobile".
4. Podaj e-mail i hasło do konta nju (to samo co w aplikacji / na njumobile.pl).

Powstaną urządzenia „nju …XXX" (po jednym na numer) oraz „nju konto":
pozostałe dane, pakiet, zużycie, odnowienie, opłata miesięczna, staż, portfel, faktury, problem z płatnością.

Uwagi:
- Integracja korzysta z nieoficjalnego API aplikacji nju — może przestać działać po zmianach u operatora.
- Hasło jest przechowywane w konfiguracji HA (.storage).
- Wykrywanie nieopłaconych faktur jest niesprawdzone na prawdziwej zaległości.
