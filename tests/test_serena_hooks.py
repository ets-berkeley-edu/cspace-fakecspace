"""Serena's development hooks: records with sample files, soft delete, replace, restore, approval, an outage, and the
list a mock ETL reads (F12)."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from fakecspace import bands
from fakecspace.app import store

from .conftest import SERENA, museum


def test_a_record_with_sample_files(client: TestClient) -> None:
    r = client.post("/_fake/media", json={"csid": "m-1", "blob": "b-1"}).json()
    assert r == {"csid": "m-1", "files": ["FullHD", "Medium", "OriginalJpeg", "Small", "Thumbnail", "content"]}
    assert client.get("/cspace-services/media/m-1/blob/content", auth=SERENA).content.startswith(b"\x89PNG")
    xml = client.get("/cspace-services/media/m-1", auth=SERENA).text
    assert "<blobCsid>b-1</blobCsid>" in xml and "<identificationNumber>2026.1.1</identificationNumber>" in xml
    assert "<approvedForWeb>true</approvedForWeb>" in xml and "'All'</publishTo>" in xml
    assert client.post("/_fake/media", json={"csid": "m-1", "kind": "pdf"}).json()["kept"] is True


@pytest.mark.parametrize(("kind", "type_"), [("pdf", "application/pdf"), ("3D", "model/x3d+xml")])
def test_documents_and_3d(client: TestClient, kind: str, type_: str) -> None:
    client.post("/_fake/media", json={"csid": "m-1", "kind": kind})
    r = client.get("/cspace-services/media/m-1/blob/content", auth=SERENA)
    assert r.headers["content-type"].startswith(type_)
    assert client.get("/cspace-services/media/m-1/blob/derivatives/Thumbnail/content", auth=SERENA).status_code == 404


def test_bad_records_are_refused(client: TestClient) -> None:
    assert client.post("/_fake/media", json={"csid": "m-1", "kind": "audio"}).status_code == 400
    assert client.post("/_fake/media", json={"csid": "m-1", "kind": "pdf", "band": "1MB"}).status_code == 400
    assert client.post("/_fake/media", json={"csid": "m-1", "band": "2MB"}).status_code == 400


def test_soft_delete_and_undelete(client: TestClient) -> None:
    client.post("/_fake/media", json={"csid": "m-1"})
    client.post("/_fake/delete/m-1")
    assert "<workflowState>deleted</workflowState>" in client.get("/cspace-services/media/m-1", auth=SERENA).text
    assert store.media["m-1"]["deleted"] is True
    client.post("/_fake/undelete/m-1")
    assert store.media["m-1"].state == "project"


def test_replace_makes_a_new_blob_and_restore_undoes_it(client: TestClient) -> None:
    client.post("/_fake/media", json={"csid": "m-1", "blob": "b-1"})
    before = client.get("/cspace-services/media/m-1/blob/content", auth=SERENA).content
    new_blob = client.post("/_fake/replace/m-1").json()["blob"]
    assert new_blob != "b-1" and store.media_of_blob(new_blob) is store.media["m-1"]
    assert client.get("/cspace-services/media/m-1/blob/content", auth=SERENA).content != before
    assert client.post("/_fake/restore/m-1").json()["blob"] == "b-1"
    assert client.get("/cspace-services/media/m-1/blob/content", auth=SERENA).content == before


def test_approval_and_removing_the_file(client: TestClient) -> None:
    client.post("/_fake/media", json={"csid": "m-1"})
    client.post("/_fake/approve/m-1", json={"approved": False})
    assert "<approvedForWeb>false</approvedForWeb>" in client.get("/cspace-services/media/m-1", auth=SERENA).text
    client.post("/_fake/remove-file/m-1")
    assert client.get("/cspace-services/media/m-1/blob/content", auth=SERENA).status_code == 404


def test_a_hook_given_a_blob_csid_says_so(client: TestClient) -> None:
    client.post("/_fake/media", json={"csid": "m-1", "blob": "b-1"})
    r = client.post("/_fake/delete/b-1")
    assert r.status_code == 404 and "Blob of Media record m-1" in r.text


def test_an_outage_answers_503_and_keeps_the_records(client: TestClient) -> None:
    client.post("/_fake/media", json={"csid": "m-1"})
    client.post("/_fake/unreachable", json={"on": True})
    assert client.get("/cspace-services/media/m-1", auth=SERENA).status_code == 503
    client.post("/_fake/unreachable", json={"on": False})
    assert client.get("/cspace-services/media/m-1", auth=SERENA).status_code == 200


def test_the_list_for_a_mock_etl(client: TestClient) -> None:
    client.post("/_fake/media", json={"csid": "m-1", "blob": "b-1"})
    client.post("/_fake/media", json={"csid": "m-2"})
    client.post("/_fake/remove-file/m-2")
    listed = {m["csid"]: m for m in client.get("/_fake/media").json()}
    assert listed["m-1"]["blobCsid"] == "b-1" and listed["m-1"]["files"]
    assert listed["m-2"]["files"] == []


def test_a_band_records_file_is_marked_with_its_csid(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(bands, "noise_jpeg", lambda target: b"\xff\xd8" + b"j" * 100)
    bands.reset()
    client.post("/_fake/media", json={"csid": "m-1", "band": "100KB"})
    r = client.get("/cspace-services/media/m-1/blob/content", auth=SERENA)
    assert r.content.startswith(b"\xff\xd8\xff\xfe") and b"fakecspace m-1" in r.content
    assert int(r.headers["content-length"]) == len(r.content)
    bands.reset()


def test_calls_are_recorded_in_order(client: TestClient) -> None:
    client.post("/_fake/media", json={"csid": "m-1"})
    client.get("/cspace-services/media/m-1", auth=SERENA)
    client.get("/cspace-services/media/m-1/blob/content", auth=SERENA)
    assert client.get("/_fake/calls").json() == ["/cspace-services/media/m-1",
                                                 "/cspace-services/media/m-1/blob/content"]


def test_kind_and_access_are_listed(client: TestClient) -> None:
    """0.2.0: a servable list needs each record's kind and access (Serena's "Make one from the simulator")."""
    client.post("/_fake/media", json={"csid": "m-1", "blob": "b-1", "kind": "pdf", "access": "restricted"})
    client.post("/_fake/media", json={"csid": "m-2", "blob": "b-2", "kind": "card"})
    listed = {m["csid"]: (m["kind"], m["access"]) for m in client.get("/_fake/media").json()}
    assert listed == {"m-1": ("pdf", "restricted"), "m-2": ("card", "public")}
    assert client.post("/_fake/media", json={"csid": "m-3", "access": "secret"}).status_code == 400


def test_a_record_added_for_another_museum(client: TestClient) -> None:
    """0.2.0: "museum" in the body names the store, whatever the host name (the fake ETL calls one address)."""
    client.post("/_fake/media", json={"csid": "m-1", "museum": "cinefiles"})
    assert [m["csid"] for m in museum("cinefiles").get("/_fake/media").json()] == ["m-1"]
    assert client.get("/_fake/media").json() == []
    assert client.post("/_fake/media", json={"csid": "m-2", "museum": "louvre"}).status_code == 400


@pytest.mark.parametrize(("content_type", "kind"), [("image/jpeg", "image"), ("application/pdf", "pdf"),
                                                    ("audio/mpeg", "audio"), ("video/mp4", "video"),
                                                    ("model/gltf-binary", "3D"), ("application/octet-stream", "image")])
def test_an_uploaded_files_kind(content_type: str, kind: str) -> None:
    from fakecspace.store import kind_of
    assert kind_of(content_type) == kind


def test_a_blob_that_no_media_record_holds(client: TestClient) -> None:
    r = client.post("/_fake/blobs", json={"csid": "b-9", "files": ["content", "Thumbnail", "Medium", "OriginalJpeg"]})
    assert r.json() == {"csid": "b-9", "files": ["Medium", "OriginalJpeg", "Thumbnail", "content"]}
    assert client.get("/cspace-services/blobs/b-9/content", auth=SERENA).content.startswith(b"\x89PNG")
    assert client.get("/cspace-services/blobs/b-9/derivatives/Medium/content", auth=SERENA).status_code == 200
    assert client.get("/cspace-services/blobs/b-9/derivatives/Small/content", auth=SERENA).status_code == 404
    assert "<workflowState>project</workflowState>" in client.get("/cspace-services/blobs/b-9", auth=SERENA).text
    found = client.get('/cspace-services/media?as=media_common:blobCsid="b-9"', auth=SERENA)
    assert "<list-item>" not in found.text
    assert client.post("/_fake/blobs", json={"csid": "b-9"}).json()["kept"] is True
    client.post("/_fake/blobs", json={"csid": "b-8", "state": "deleted"})
    assert "<workflowState>deleted</workflowState>" in client.get("/cspace-services/blobs/b-8", auth=SERENA).text
    for bad in ({"csid": "b-7", "files": ["Huge"]}, {"csid": "b-7", "band": "2MB"}, {"csid": "b-7", "museum": "x"}):
        assert client.post("/_fake/blobs", json=bad).status_code == 400


def test_a_media_records_blob_has_its_own_files_and_state(client: TestClient) -> None:
    client.post("/_fake/media", json={"csid": "m-1", "blob": "b-1"})
    client.post("/_fake/delete/m-1")
    assert client.get("/cspace-services/blobs/b-1/content", auth=SERENA).status_code == 200
    assert "<workflowState>project</workflowState>" in client.get("/cspace-services/blobs/b-1", auth=SERENA).text
    assert client.get("/cspace-services/blobs/b-0/content", auth=SERENA).status_code == 404
    assert client.get("/cspace-services/blobs/b-1/content").status_code == 401
