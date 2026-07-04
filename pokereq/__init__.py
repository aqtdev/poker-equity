"""pokereq — range-vs-range Texas Hold'em equity calculator."""

from .cards import card_from_str, cards_from_str, card_to_str, cards_to_str
from .equity import calculate_equity, EquityError
from .evaluator import evaluate7, hand_category
from .ranges import parse_range, range_matrix, RangeError

__all__ = [
    "calculate_equity", "EquityError",
    "evaluate7", "hand_category",
    "parse_range", "range_matrix", "RangeError",
    "card_from_str", "cards_from_str", "card_to_str", "cards_to_str",
]
__version__ = "1.0.0"
