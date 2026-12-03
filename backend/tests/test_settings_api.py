import pytest

pytest.importorskip("flask_sqlalchemy")

URL = "https://drive.google.com/drive/folders/abc123"


def test_drive_folder_link(client, as_admin, as_one, as_treasurer):
    assert client.get("/api/settings", headers=as_one).get_json() == {"drive_folder_url": None}
    assert client.put("/api/settings", json={"drive_folder_url": URL}, headers=as_one).status_code == 403
    assert client.put("/api/settings", json={"drive_folder_url": URL}, headers=as_treasurer).status_code == 403
    assert client.put("/api/settings", json={"drive_folder_url": "drive.google.com/x"}, headers=as_admin).status_code == 422
    r = client.put("/api/settings", json={"drive_folder_url": URL}, headers=as_admin)
    assert r.status_code == 200 and r.get_json()["drive_folder_url"] == URL
    assert client.get("/api/settings", headers=as_one).get_json()["drive_folder_url"] == URL
    # clearing it
    assert client.put("/api/settings", json={"drive_folder_url": ""}, headers=as_admin).get_json()["drive_folder_url"] is None
    assert client.put("/api/settings", json={"theme": "x"}, headers=as_admin).status_code == 422
