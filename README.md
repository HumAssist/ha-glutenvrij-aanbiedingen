<p align="center"><img src="docs/logo.png" alt="Glutenvrije aanbiedingen" width="380"></p>

# Glutenvrije aanbiedingen voor Home Assistant

Zoekt automatisch de glutenvrije aanbiedingen bij **Albert Heijn, Jumbo, Lidl, Aldi, PLUS en Ekoplaza**. Je ziet ze als folder in de zijbalk van Home Assistant, met de dichtstbijzijnde filialen erbij, en je krijgt een melding zodra er iets nieuws is.

Alles draait binnen HA zelf: geen Docker, geen add-on en geen API-sleutels.

## Installatie
1. **HACS:** ga naar ⋮ → *Custom repositories*, voeg deze repo toe (type *Integration*) en installeer *Glutenvrije aanbiedingen*. Herstart daarna HA.
   Zonder HACS kopieer je `custom_components/glutenvrij_aanbiedingen` naar `/config/custom_components/` en herstart je HA.
2. Ga naar *Integratie toevoegen → Glutenvrije aanbiedingen* en kies je winkels, je postcode en de zoekstraal. Postcode en straal zijn optioneel en alleen nodig voor de filialen in de buurt.

Het eerste ophalen gebeurt op de achtergrond en duurt een paar minuten.

## Wat je krijgt
- **Zijbalk "Glutenvrij":** een folder per winkel met foto, prijs, korting, geldigheid en de dichtstbijzijnde filialen. Met de knop *Nu ophalen* start je direct een nieuwe ronde.
- **Sensors:**
  - `sensor.glutenvrije_aanbiedingen_totaal`
  - `sensor.glutenvrije_aanbiedingen_nieuw`
  - één sensor per winkel, met de attributen `aanbiedingen`, `filialen_dichtbij` en `fout`
- **Locatie:** `text.glutenvrije_aanbiedingen_postcode` en `number.glutenvrije_aanbiedingen_zoekstraal`. Je kunt ze aanpassen vanaf elk dashboard.
- **Knop:** `button.glutenvrije_aanbiedingen_nu_ophalen`
- **Event:** `glutenvrij_aanbiedingen_nieuw`, met de velden `aantal`, `winkels`, `producten` en `folder_url`
- **Blueprint voor meldingen:** [importeer deze](blueprints/automation/glutenvrij_aanbiedingen/melding_nieuwe_aanbiedingen.yaml). Als je op de melding tikt, opent de folder.

## Glutenvrij herkennen
Een product telt mee als het aan één van deze voorwaarden voldoet. De lijsten pas je aan via *Integratie → Configureren*.
1. De winkel geeft zelf een glutenvrij-label (AH, Ekoplaza en deels Jumbo).
2. Het merk staat op de merkenlijst, bijvoorbeeld Schär, Consenza of Damhert.
3. De naam bevat een trefwoord, zoals "glutenvrij".

De uitsluitlijst gaat altijd voor. Staat er bijvoorbeeld "bevat gluten" in de tekst, dan telt het product niet mee.

## Status per winkel
| Winkel | Bron | Glutenvrij herkennen |
|---|---|---|
| AH | app-API (zoeken op merken/trefwoorden, alleen bonus) | titel/merk |
| Jumbo | GraphQL jumbo.com (alleen promoties) | titel/merk |
| Lidl | aanbiedingenpagina (alleen Food) | titel/omschrijving |
| Aldi | aanbiedingenpagina (`__NEXT_DATA__`) | titel/omschrijving |
| Ekoplaza | zoek-API met aanbiedingsfilter | certificaat "Glutenvrij" + titel |
| PLUS | nog niet ondersteund (CSRF-token vereist) | – |

Alle bronnen zijn onofficieel en kunnen zonder aankondiging veranderen. Als één winkel faalt, blijven de andere werken. De fout zie je in de folder en in het attribuut `fout`.

**Filialen** komen uit OpenStreetMap (Overpass) en de postcode wordt omgezet via PDOK. Voorraad per filiaal geven de winkels niet vrij.

## Ontwikkelen
```bash
pip install pytest-homeassistant-custom-component home-assistant-frontend
pytest -q
```

## Logo
Eigen ontwerp: een graanaar met een kortingslabel. Het is bewust géén doorgestreepte korenaar, want dat is een beschermd keurmerk. Het merklogo wordt getoond vanaf HA 2026.3 (map `brand/`).
