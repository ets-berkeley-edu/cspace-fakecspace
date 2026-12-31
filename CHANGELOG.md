# Changelog

## 0.7.0

Searching Person, Organization and Place terms by name (`pt`) follows CollectionSpace (services,
`NuxeoRepositoryClientImpl.getFilteredJDBC`) and each museum's tenant bindings. A client that searches PAHMA's or
UCJEPS's terms for text inside a name must change: search for the start of the name, or put `*` first.

- PAHMA, UCJEPS and the Botanical Garden match only the start of a name; a leading `*` makes it match anywhere.
  BAMPFA and Cinefiles match anywhere; a leading `^` makes it match only the start.
- At every museum, `*` inside the text stands for any text, and a trailing `^` means the name ends there.
- A search ignores `pgSz`, returns at most the museum's limit (100; 425 at the Botanical Garden), sorted by name, and
  gives the number returned as `totalItems`, so a list that was cut off doesn't say so.
- Without `pt`, or with a blank one, the list is paged as before.

## 0.6.0

What Serena's placeholder image from a Blob CSID needs (cspace-media-server, MON-81). Only additions: no client has to
change.

- `GET blobs/<csid>/content`: a Blob's original file.
- `GET blobs/<csid>` has a `collectionspace_core` with the Blob's own `workflowState`, which a Media record's soft
  delete doesn't change.
- `POST /_fake/blobs`: a Blob that no Media record holds (PAHMA's placeholder image is one), in any workflow state, and
  with only some of its files if `files` names them. PAHMA's older images have no Small or FullHD.

## 0.5.0

The sample sensitive Objects follow the tests of PAHMA's public portal ETL (cspace-solr-ucb
`pahma/mergeObjectsAndMediaPAHMA.py`), which the BMU now mirrors. A client that read `nagpraStatus` must change: the
BMU's `tenants/pahma.yaml` did.

- `nagpraStatus` is gone. PAHMA has no such element; its NAGPRA fields are in `collectionobjects_nagpra`, and the ETL
  doesn't read them.
- 12-2002 is now culturally sensitive in a department other than Human Remains (it keeps its display restriction).
  New: 12-2004 (US site, usage burial), 12-2005 (usage burial, not a US site: not sensitive), 12-2006 (US site, named
  charm stone) and 12-2007 (US site, "human remains" in its description).
- `GET collectionobjects/<csid>` adds, where PAHMA keeps them: `collectionobjects_common`'s
  `objectNameList/objectNameGroup/objectName`, `briefDescriptions/briefDescription` and
  `usageGroupList/usageGroup/usage` (text), and `collectionobjects_pahma`'s
  `pahmaFieldCollectionPlaceList/pahmaFieldCollectionPlace` (a place refName).
- Place terms: `GET placeauthorities/urn:cspace:name(place)/items/urn:cspace:name(<short id>)` (and the term search)
  for a few places (`vocab.PLACES`). `relations?sbj=<place csid>&prd=hasBroader` lists a place's broader place, with
  the subject and object's `csid`, `refName` and `name`, as PAHMA's server does; walking up gives the place hierarchy.
  `accountperms` lists `placeauthorities`.
- A term's `collectionspace_core` has its `uri` (`/<authority>/<vocabulary csid>/items/<term csid>`), for Person and
  Organization terms too.

## 0.4.0

`GET collectionobjects/<csid>` returns the sample sensitive Objects (12-2001 to 12-2003) in the shape PAHMA stores
them (PAHMA's UI profile, `cspace-ui-plugin-profile-pahma`). A client that read the old shape must change: the BMU's
`tenants/pahma.yaml` read `responsibleDepartment` and the type labels.

- The department is `collectionobjects_pahma/pahmaTmsLegacyDepartment`, a refName
  (`...:vocabularies:name(pahmaTmsLegacyDepartments):item:name(...)'Human Remains'`), not
  `collectionobjects_common/responsibleDepartments/responsibleDepartment` as text.
- The status, `collectionobjects_pahma/pahmaObjectStatusList/pahmaObjectStatus`, is a refName (vocabulary
  `pahmaObjectStatuses`), not text.
- Access limitations are in a new part, `collectionobjects_anthropology`
  (`http://collectionspace.org/services/collectionobject/domain/anthropology`), under
  `accessRestrictionGroupList/accessRestrictionGroup`, not in `collectionobjects_pahma`. The type is the option key
  (`displayVisualRestriction`), not the label (`display/visual`).
- `nagpraStatus` stays in `collectionobjects_pahma`, unchanged.

## 0.3.0

- `GET media/<csid>` returns `media_<museum>`'s Approved for web as `approvedForWeb`, the element name CollectionSpace
  uses (PAHMA's `media_pahma.xsd`), not `approvedforweb`, the database column's. A client that looked for the
  lowercase name found it here and nothing in CollectionSpace.
- `compose.shared.yml`: one simulator on the Docker network `fakecspace-shared` for both apps' shared mode (F6,
  F7), at http://localhost:8680. No change to the package.

## 0.2.0

What Serena's "Make one from the simulator" (Manual refresh) and its fake ETL need, from Serena's own simulator
(cspace-media-server PR #146) before it moves to this package.

- A Media record has a `kind` (image, card, pdf, 3D, audio, video) and an `access` (public, restricted), as a servable
  list gives them. `GET /_fake/media` lists both.
- `POST /_fake/media` takes `"access"` (default public) and `"museum"`: the store to add the record to, whatever the
  request's host name, so a client that calls one address can add records for each museum.
- A file uploaded with `PUT media/<csid>/blob` sets the record's kind from its type (application/pdf: pdf; audio/*,
  video/*, model/*: audio, video, 3D; anything else: image).

## 0.1.0

The first release: the BMU's and Serena's simulators merged into one package.

- Every CollectionSpace endpoint and `/_fake` hook of both simulators.
- One store per museum, told apart by host name or path prefix; `/_fake/reset` empties them all.
- Starts empty; `POST /_fake/seed {"set": "bmu"}` adds the BMU's samples.
- PAHMA's tenant ID is 14 (Serena's). `admin` has both apps' roles.
- One shape for `POST /_fake/fail` (JSON: `step`, `path`, `match`, `status`, `effect`, `times`, `agent`), replacing
  the BMU's query parameters and Serena's `{match, status, times}`.
- A file uploaded with `PUT media/<csid>/blob` (5 MB or less) is served as the original and as every derivative, at
  `media/<csid>/blob/...` and `blobs/<csid>/derivatives/...`.
- `GET /_fake/media` lists a museum's Media records, for a mock ETL's servable list.
- `Store.requests` records `{user, path}` of every signed-in request (the BMU's `calls`); `Store.calls` is the paths
  of record and file requests (Serena's).
