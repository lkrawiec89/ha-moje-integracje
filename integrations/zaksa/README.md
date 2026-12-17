# ZAKSA Kędzierzyn-Koźle

Czujnik `sensor.zaksa_mecz`: najbliższy mecz (odliczanie, hala, transmisja), wynik na żywo, ostatnie wyniki, forma (W/P) i tabela PlusLigi.
Dane z plusliga.pl i zaksa.pl, bez logowania. Poza meczem odświeżanie co 15 min, w oknie meczowym co minutę.

Instalacja: skopiuj `custom_components/zaksa` do `/config/custom_components/`, zrestartuj HA, dodaj integrację „ZAKSA Kędzierzyn-Koźle".
Korzysta z nieoficjalnych źródeł (parsowanie stron) — zmiana układu stron może ją zepsuć.
