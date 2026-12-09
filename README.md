# Glutenvrije aanbiedingen voor Home Assistant

Zoekt automatisch de glutenvrije aanbiedingen bij **Albert Heijn, Jumbo, Lidl, Aldi, PLUS en Ekoplaza**. Je ziet ze als folder in de zijbalk van Home Assistant, met de dichtstbijzijnde filialen erbij, en je krijgt een melding zodra er iets nieuws is.

Alles draait binnen HA zelf: geen Docker, geen add-on en geen API-sleutels.

## Installatie
1. **HACS:** ga naar ⋮ → *Custom repositories*, voeg deze repo toe (type *Integration*) en installeer *Glutenvrije aanbiedingen*. Herstart daarna HA.
   Zonder HACS kopieer je `custom_components/glutenvrij_aanbiedingen` naar `/config/custom_components/` en herstart je HA.
2. **Helpers** (optioneel, nodig voor filialen in de buurt): ga naar *Instellingen → Apparaten & diensten → Helpers*.
   - Tekst: `input_text.glutenvrij_postcode`, bijvoorbeeld `1234AB`
   - Nummer: `input_number.glutenvrij_straal`, van 1 tot 50 km
3. Ga naar *Integratie toevoegen → Glutenvrije aanbiedingen* en kies de winkels, de helpers en hoe vaak er opgehaald wordt.

Het eerste ophalen gebeurt op de achtergrond en duurt een paar minuten.

## Wat je krijgt
- **Zijbalk "Glutenvrij":** een folder per winkel met foto, prijs, korting, geldigheid en de dichtstbijzijnde filialen. Met de knop *Nu ophalen* start je direct een nieuwe ronde.
- **Sensors:**
  - `sensor.glutenvrije_aanbiedingen_totaal`
  - `sensor.glutenvrije_aanbiedingen_nieuw`
  - één sensor per winkel, met de attributen `aanbiedingen`, `filialen_dichtbij` en `fout`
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
| Winkel | Bron | Status |
|---|---|---|
| AH | app-API | te testen |
| Jumbo | mobiele API | te testen |
| Lidl | zoek-API van lidl.nl | te testen |
| Aldi, PLUS, Ekoplaza | zoekpagina (JSON-LD) | experimenteel |

Alle bronnen zijn onofficieel en kunnen zonder aankondiging veranderen. Als één winkel faalt, blijven de andere werken. De fout zie je in de folder en in het attribuut `fout`.

**Filialen** komen uit OpenStreetMap (Overpass) en de postcode wordt omgezet via PDOK. Voorraad per filiaal geven de winkels niet vrij.

## Ontwikkelen
```bash
pip install pytest-homeassistant-custom-component home-assistant-frontend
pytest -q
```
