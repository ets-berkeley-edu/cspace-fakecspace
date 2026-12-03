"""Sample record sets a client asks for after a reset (F9): POST /_fake/seed {"set": "<name>"}.

The simulator starts empty. Each app seeds the set it needs (its up command and its tests do), so each app's tests see
what they always have; in shared mode both apps' sets are seeded into the same museum.
"""
from __future__ import annotations

from collections.abc import Callable

from .store import Media, Store, new_csid

# The BMU's sample Object records. Most are ordinary; 9-9999 is on two objects, to exercise "matches several objects".
BMU_OBJECTS = [
    ("15-1234", "Ordinary; a Media record with ID 15-1234 already exists"),
    ("12-5678", "Ordinary"),
    ("15-1240", "Ordinary"),
    ("1-2345", "Ordinary"),
    ("9-9999", "Shares its number with another object"),
    ("9-9999", "Shares its number with another object"),
    ("3-1001", "Ordinary"),
    ("3-1002", "Ordinary"),
    ("3-1003.1", "Ordinary; a part number with a dot (filename 3-1003.1_a.jpg)"),
    ("16-4711", "Ordinary"),
]

# Objects PAHMA's public portal ETL treats as sensitive (cspace-solr-ucb pahma/mergeObjectsAndMediaPAHMA.py), or nearly
# so: the BMU ticks Restricted for the sensitive ones (BMU design: Protected files, Per-tenant signals). GET
# collectionobjects/{csid} returns these fields where PAHMA keeps them: the status, department and field collection
# place as refNames (these are their display names) in collectionobjects_pahma; the object name, usage and brief
# description as text in collectionobjects_common; the access limitations in collectionobjects_anthropology with
# PAHMA's option keys (types displayVisualRestriction, publicationRestriction; levels preference, recommendation,
# restriction). The places are in vocab.PLACES.
BMU_SENSITIVE_OBJECTS = [
    ("12-2001", "Sensitive: culturally sensitive, Human Remains department (the public portal hides its images)",
     {"objectStatus": ["culturally sensitive"], "department": "Human Remains"}),
    ("12-2002", "Sensitive: culturally sensitive, in another department; also a display restriction, which the ETL "
     "doesn't read",
     {"objectStatus": ["culturally sensitive"], "department": "Nonnative California (archaeology and ethnology)",
      "accessRestrictions": [{"type": "displayVisualRestriction", "level": "restriction"}]}),
    ("12-2003", "Not sensitive: a display restriction at the preference level only (the ETL doesn't read it)",
     {"accessRestrictions": [{"type": "displayVisualRestriction", "level": "preference"}]}),
    ("12-2004", "Sensitive: from a US site, its usage is burial",
     {"fieldCollectionPlace": "Alameda County, California", "usage": "burial"}),
    ("12-2005", "Not sensitive: its usage is burial, but it isn't from a US site",
     {"fieldCollectionPlace": "Cusco, Peru", "usage": "burial"}),
    ("12-2006", "Sensitive: from a US site, its name is charm stone",
     {"fieldCollectionPlace": "California", "objectName": "charm stone"}),
    ("12-2007", "Sensitive: from a US site, \"human remains\" in its description",
     {"fieldCollectionPlace": "Alameda County, California", "objectName": "basket",
      "briefDescription": "Found with human remains"}),
]


def bmu(store: Store) -> None:
    """The BMU's samples: 18 Objects (seven sensitive or nearly, one soft-deleted) and a Media record 15-1234 with no
    file."""
    for number, note in BMU_OBJECTS:
        store.objects[new_csid()] = {"objectNumber": number, "deleted": False, "note": note}
    for number, note, sensitivity in BMU_SENSITIVE_OBJECTS:
        store.objects[new_csid()] = {"objectNumber": number, "deleted": False, "note": note,
                                     "sensitivity": sensitivity}
    # Soft-deleted in CollectionSpace: searches with wf_deleted=false don't find it.
    store.objects[new_csid()] = {"objectNumber": "3-1004", "deleted": True, "note": "Deleted: searches don't find it"}
    csid = new_csid()
    store.media[csid] = Media(csid, identification_number="15-1234")


SETS: dict[str, Callable[[Store], None]] = {"bmu": bmu}


def seed(store: Store, name: str) -> None:
    """Adds a sample set to the store (once: seeding a set again before a reset changes nothing)."""
    if name not in SETS:
        raise ValueError(f"unknown sample set {name}: one of {', '.join(sorted(SETS))}")
    if name in store.seeded:
        return
    SETS[name](store)
    store.seeded.append(name)
