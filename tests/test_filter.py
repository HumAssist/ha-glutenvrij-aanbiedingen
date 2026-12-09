from custom_components.glutenvrij_aanbiedingen.const import DEFAULT_BRANDS, DEFAULT_EXCLUDE, DEFAULT_KEYWORDS
from custom_components.glutenvrij_aanbiedingen.glutenfilter import GlutenFilter
from custom_components.glutenvrij_aanbiedingen.models import Offer

F = GlutenFilter(DEFAULT_BRANDS, DEFAULT_KEYWORDS, DEFAULT_EXCLUDE)


def test_match_reasons():
    assert F.match(Offer("lidl", "1", "Ciabatta", brand="Schär")) == "merk"
    assert F.match(Offer("ah", "2", "Glutenvrij brood")) == "trefwoord"
    assert F.match(Offer("eko", "3", "Crackers", store_label_glutenfree=True)) == "label"
    assert F.match(Offer("ah", "4", "Pindakaas")) is None
    assert F.match(Offer("ah", "5", "Brood glutenvrij? nee, bevat gluten")) is None


def test_free_from_regex_and_strict():
    assert F.match(Offer("aldi", "6", "Chorizo", description="Vrij van kleurstof, gluten en lactose.")) == "trefwoord"
    assert F.match(Offer("ah", "7", "Komkommer", description="glutenvrij", extra={"strict": True})) is None
    assert F.match(Offer("eko", "8", "Crackers", brand="Le Pain Des Fleur")) == "merk"
