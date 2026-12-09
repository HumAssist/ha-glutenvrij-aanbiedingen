from .ah import AlbertHeijn
from .aldi import Aldi
from .ekoplaza import Ekoplaza
from .jumbo import Jumbo
from .lidl import Lidl
from .plus import Plus

ALL_STORES = {s.key: s for s in (AlbertHeijn, Jumbo, Lidl, Aldi, Plus, Ekoplaza)}
