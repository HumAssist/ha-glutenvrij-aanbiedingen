# Glutenvrije aanbiedingen

Zoekt elke dag de glutenvrije aanbiedingen bij **Albert Heijn, Jumbo, Lidl, Aldi, PLUS en Ekoplaza** en toont ze als overzichtelijke folder, met de dichtstbijzijnde filialen. Komt met een Home Assistant-integratie (HACS) voor sensors en meldingen.

```
[Docker-backend]  scrapers → glutenvrij-filter → SQLite → folderpagina + JSON-API
        ▲                                                     │
        └──────── postcode/straal (HA-helpers) ── [HA-integratie: sensors, knop, event]
```

## 1. Backend (Docker via Komodo)
1. In Komodo maak je een Stack aan op basis van deze repo, met `docker-compose.yml`.
2. Deploy de stack. De folder staat daarna op `http://<homelab>:8085/`.
3. Pas de merken en trefwoorden aan in `./config/brands.yaml`. Er is geen herstart nodig.

| Variabele | Standaard | Uitleg |
|---|---|---|
| `GV_SCHEDULE` | `0 7 * * *` | Cron voor het ophalen |
| `GV_STORES` | alle | Welke winkels worden opgehaald |
| `GV_POSTCODE` / `GV_RADIUS_KM` | leeg / 10 | Fallback als HA niets meestuurt |
| `GV_API_TOKEN` | leeg | Beschermt `POST /api/refresh` |

API: `GET /api/offers?postcode=1234AB&radius=10`, `GET /api/status`, `POST /api/refresh`.

## 2. Home Assistant (HACS)
1. In HACS ga je naar ⋮ → *Custom repositories*, voeg je deze repo toe (type *Integration*) en installeer je hem. Herstart daarna HA.
2. Maak twee helpers aan:
   - `input_text.glutenvrij_postcode`, bijvoorbeeld `1234AB`
   - `input_number.glutenvrij_straal`, bijvoorbeeld van 1 tot 50 km
3. Ga naar *Instellingen → Integraties → Toevoegen → Glutenvrije aanbiedingen*. Vul de backend-URL in en kies de twee helpers.

**Entiteiten**
- `sensor.glutenvrije_aanbiedingen_totaal`, met de attributen `folder_url` en `per_winkel`
- `sensor.glutenvrije_aanbiedingen_nieuw`
- `sensor.glutenvrije_aanbiedingen_<winkel>`, met de attributen `aanbiedingen`, `filialen_dichtbij` en `fout`
- `button.glutenvrije_aanbiedingen_nu_ophalen`
- Het event `glutenvrij_aanbiedingen_nieuw`, met de velden `aantal`, `winkels`, `producten` en `folder_url`

**Melding:** importeer de blueprint `blueprints/automation/glutenvrij_aanbiedingen/melding_nieuwe_aanbiedingen.yaml`.

**Dashboard:** gebruik een Webpagina-kaart (iframe) met `http://<homelab>:8085/?postcode=...`. Je kunt ook een Markdown-kaart maken op basis van de attributen van de winkelsensor.

## Status per winkel
| Winkel | Bron | Glutenvrij herkennen | Status |
|---|---|---|---|
| AH | app-API | label + merk/trefwoord | te testen |
| Jumbo | mobiele API | badges + merk/trefwoord | te testen |
| Lidl | zoek-API lidl.nl | merk/trefwoord | te testen |
| Aldi, PLUS, Ekoplaza | zoekpagina (JSON-LD) | merk/trefwoord | experimenteel |

Alle bronnen zijn onofficieel en kunnen veranderen. Als één winkel faalt, blijven de andere gewoon werken. De fout zie je in de folder en in het attribuut `fout`.

**Filialen** komen uit OpenStreetMap (Overpass) en de postcode wordt omgezet via PDOK. Voorraad per filiaal is niet beschikbaar.
