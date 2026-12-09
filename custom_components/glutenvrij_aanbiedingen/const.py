DOMAIN = "glutenvrij_aanbiedingen"

CONF_POSTCODE = "postcode"
CONF_RADIUS = "radius_km"
CONF_POSTCODE_ENTITY = "postcode_entity"  # legacy (externe helper)
CONF_RADIUS_ENTITY = "radius_entity"
CONF_STORES = "stores"
CONF_SCAN_HOURS = "scan_hours"
CONF_BRANDS = "brands"
CONF_KEYWORDS = "keywords"
CONF_EXCLUDE = "exclude"

DEFAULT_SCAN_HOURS = 6
DEFAULT_RADIUS_KM = 10
EVENT_NEW = "glutenvrij_aanbiedingen_nieuw"
PANEL_URL = "glutenvrij"
STATIC_URL = "/glutenvrij_aanbiedingen_static"

STORE_NAMES = {
    "ah": "Albert Heijn", "jumbo": "Jumbo", "lidl": "Lidl",
    "aldi": "Aldi", "plus": "PLUS", "ekoplaza": "Ekoplaza",
}

DEFAULT_BRANDS = [
    "Schär", "Schar", "Consenza", "Damhert", "AH Glutenvrij", "Jumbo Glutenvrij", "Free From",
    "Bezgluten", "Le Pain des Fleurs", "Nairn's", "Genius", "Semper", "Glutafin", "Proceli",
    "BFree", "Snack a Jacks", "Barilla Glutenvrij", "Valeo",
]
DEFAULT_KEYWORDS = ["glutenvrij", "gluten-vrij", "glutenfree", "gluten free", "zonder gluten", "vrij van gluten"]
DEFAULT_EXCLUDE = ["bevat gluten", "glutenrijk"]
