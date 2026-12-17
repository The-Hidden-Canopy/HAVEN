"""HAVEN People: a local address book with no account or network dependency."""

from .models import ApprovedNote, PersonRecord
from .service import PeopleService, next_weekday
from .store import PeopleStore
from .vcard import VCardError, parse_vcards, people_to_vcards, person_to_vcard

__all__ = [
    "ApprovedNote",
    "PeopleService",
    "PeopleStore",
    "PersonRecord",
    "VCardError",
    "next_weekday",
    "parse_vcards",
    "people_to_vcards",
    "person_to_vcard",
]
