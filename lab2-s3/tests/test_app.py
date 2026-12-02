import io

import pytest

from app import create_app
from app.storage import S3Storage, StorageError, validate_bucket_name
from tests.fake_s3 import FakeS3Client


@pytest.fixture
def fake():
    return FakeS3Client()


@pytest.fixture
def client(fake):
    app = create_app(
        {"TESTING": True, "SECRET_KEY": "test", "S3_ACCESS_KEY_ID": "k", "S3_SECRET_ACCESS_KEY": "s"},
        storage=S3Storage(fake, "https://s3.example", "test"),
    )
    return app.test_client()


@pytest.mark.parametrize("name", ["ab", "UPPER", "bad_name", "-start", "end-", "a..b", "192.168.0.1", "x" * 64])
def test_invalid_bucket_names(name):
    with pytest.raises(StorageError):
        validate_bucket_name(name)


@pytest.mark.parametrize("name", ["abc", "my-photos-2026", "data.v1", "x" * 63])
def test_valid_bucket_names(name):
    assert validate_bucket_name(name) == name


def test_create_list_delete_bucket_web(client, fake):
    resp = client.post("/buckets", data={"name": "photos"}, follow_redirects=True)
    assert resp.status_code == 200
    assert "photos" in fake.buckets
    assert "Бакет «photos» создан" in resp.get_data(as_text=True)

    page = client.get("/").get_data(as_text=True)
    assert "photos" in page

    resp = client.post("/buckets/photos/delete", follow_redirects=True)
    assert "photos" not in fake.buckets


def test_duplicate_bucket_shows_error(client, fake):
    client.post("/buckets", data={"name": "photos"})
    resp = client.post("/buckets", data={"name": "photos"}, follow_redirects=True)
    assert "уже есть бакет" in resp.get_data(as_text=True)


def test_invalid_bucket_name_shows_error(client, fake):
    resp = client.post("/buckets", data={"name": "Bad_Name"}, follow_redirects=True)
    assert "Имя бакета" in resp.get_data(as_text=True)
    assert fake.buckets == {}


def test_delete_non_empty_bucket_requires_force(client, fake):
    fake.create_bucket(Bucket="photos")
    fake.put_object(Bucket="photos", Key="a.txt", Body=b"1")
    resp = client.post("/buckets/photos/delete", follow_redirects=True)
    assert "Бакет не пуст" in resp.get_data(as_text=True)
    assert "photos" in fake.buckets

    client.post("/buckets/photos/delete", data={"force": "on"})
    assert "photos" not in fake.buckets


def test_upload_files_with_cyrillic_caption(client, fake):
    fake.create_bucket(Bucket="photos")
    resp = client.post(
        "/buckets/photos/upload",
        data={"prefix": "trip", "caption": "Закат на море", "files": [(io.BytesIO(b"\x89PNG"), "sunset.png")]},
        content_type="multipart/form-data",
    )
    assert resp.status_code == 302
    obj = fake.buckets["photos"]["objects"]["trip/sunset.png"]
    assert obj["type"] == "image/png"
    assert obj["meta"]["caption"].isascii()

    page = client.get("/buckets/photos/object?key=trip/sunset.png").get_data(as_text=True)
    assert "Закат на море" in page
    assert "presigned" in page


def test_key_value_text_and_preview(client, fake):
    fake.create_bucket(Bucket="kv")
    resp = client.post("/buckets/kv/text", data={"key": "notes/hello.txt", "value": "Привет, S3!"})
    assert resp.status_code == 302
    page = client.get("/buckets/kv/object?key=notes/hello.txt").get_data(as_text=True)
    assert "Привет, S3!" in page


def test_empty_text_value(client, fake):
    fake.create_bucket(Bucket="kv")
    client.post("/buckets/kv/text", data={"key": "empty.txt", "value": ""})
    assert client.get("/buckets/kv/object?key=empty.txt").status_code == 200


def test_folders_listing_and_delete_folder(client, fake):
    fake.create_bucket(Bucket="photos")
    client.post("/buckets/photos/folder", data={"prefix": "", "name": "trip"})
    fake.put_object(Bucket="photos", Key="trip/1.jpg", Body=b"1")
    fake.put_object(Bucket="photos", Key="root.txt", Body=b"2")

    root = client.get("/buckets/photos").get_data(as_text=True)
    assert "trip/" in root and "root.txt" in root and "1.jpg" not in root

    inside = client.get("/buckets/photos?prefix=trip/").get_data(as_text=True)
    assert "1.jpg" in inside

    client.post("/buckets/photos/object/delete", data={"key": "trip/"})
    assert list(fake.buckets["photos"]["objects"]) == ["root.txt"]


def test_raw_download(client, fake):
    fake.create_bucket(Bucket="files")
    fake.put_object(Bucket="files", Key="отчёт.txt", Body=b"data", ContentType="text/plain")
    resp = client.get("/buckets/files/object/raw?key=отчёт.txt&download=1")
    assert resp.status_code == 200
    assert resp.data == b"data"
    assert resp.headers["Content-Disposition"].startswith("attachment; filename*=UTF-8''")


def test_missing_object_and_bucket(client, fake):
    assert client.get("/buckets/nope/object/raw?key=x").status_code == 404
    resp = client.get("/buckets/nope", follow_redirects=True)
    assert "Бакет не найден" in resp.get_data(as_text=True)


def test_delete_object(client, fake):
    fake.create_bucket(Bucket="files")
    fake.put_object(Bucket="files", Key="a.txt", Body=b"1")
    client.post("/buckets/files/object/delete", data={"key": "a.txt"})
    assert fake.buckets["files"]["objects"] == {}


def test_pagination(client, fake):
    fake.create_bucket(Bucket="many")
    for i in range(70):
        fake.put_object(Bucket="many", Key=f"f{i:03}.txt", Body=b"x")
    page = client.get("/buckets/many").get_data(as_text=True)
    assert "Следующая страница" in page and "f059.txt" in page and "f060.txt" not in page
    page2 = client.get("/buckets/many?token=60").get_data(as_text=True)
    assert "f069.txt" in page2


def test_api_full_cycle(client, fake):
    assert client.post("/api/buckets", json={"name": "api-bucket"}).status_code == 201
    assert client.get("/api/buckets").get_json()[0]["name"] == "api-bucket"

    resp = client.put("/api/buckets/api-bucket/object?key=docs/a.json", data=b'{"a": 1}', content_type="application/json")
    assert resp.status_code == 201

    listing = client.get("/api/buckets/api-bucket/objects").get_json()
    assert listing["folders"] == ["docs/"]
    listing = client.get("/api/buckets/api-bucket/objects?prefix=docs").get_json()
    assert listing["objects"][0]["key"] == "docs/a.json"

    assert client.get("/api/buckets/api-bucket/object?key=docs/a.json").data == b'{"a": 1}'
    meta = client.get("/api/buckets/api-bucket/object/meta?key=docs/a.json").get_json()
    assert meta["content_type"] == "application/json" and meta["size"] == 8

    assert client.delete("/api/buckets/api-bucket").status_code == 409
    assert client.delete("/api/buckets/api-bucket/object?key=docs/a.json").status_code == 200
    assert client.delete("/api/buckets/api-bucket").status_code == 200
    assert client.get("/api/buckets").get_json() == []


def test_api_errors(client):
    resp = client.get("/api/buckets/nope/objects")
    assert resp.status_code == 404
    assert resp.get_json()["code"] == "NoSuchBucket"
    assert client.post("/api/buckets", json={"name": "BAD"}).status_code == 400
    assert client.get("/api/buckets/x/object").status_code == 400


def test_api_create_bucket_with_query(client, fake):
    assert client.post("/api/buckets?name=from-query").status_code == 201
    assert "from-query" in fake.buckets


def test_api_rejects_invalid_json_shape_and_limit(client):
    assert client.post("/api/buckets", json=["bucket"]).status_code == 400
    assert client.post("/api/buckets", json={"name": 123}).status_code == 400
    for limit in ("oops", "0", "1001"):
        response = client.get("/api/buckets/test/objects", query_string={"limit": limit})
        assert response.status_code == 400
        assert response.get_json()["code"] == "InvalidLimit"


def test_force_delete_drains_multiple_pages(client, fake):
    fake.create_bucket(Bucket="many-objects")
    for i in range(1001):
        fake.put_object(Bucket="many-objects", Key=f"{i}.txt")

    response = client.delete("/api/buckets/many-objects?force=true")
    assert response.status_code == 200
    assert response.get_json()["objects_deleted"] == 1001
    assert "many-objects" not in fake.buckets


def test_force_delete_reports_partial_s3_failure(client, fake, monkeypatch):
    fake.create_bucket(Bucket="locked")
    fake.put_object(Bucket="locked", Key="locked.txt")
    monkeypatch.setattr(fake, "delete_objects", lambda **_: {
        "Errors": [{"Key": "locked.txt", "Code": "AccessDenied"}]
    })

    response = client.delete("/api/buckets/locked?force=true")
    assert response.status_code == 403
    assert response.get_json()["code"] == "AccessDenied"
    assert "locked.txt" in fake.buckets["locked"]["objects"]


def test_missing_credentials_do_not_prevent_startup():
    app = create_app({"TESTING": True, "S3_ACCESS_KEY_ID": "", "S3_SECRET_ACCESS_KEY": ""})
    client = app.test_client()
    assert client.get("/health").status_code == 200
    response = client.get("/api/buckets")
    assert response.status_code == 503
    assert response.get_json()["code"] == "MissingS3Credentials"


def test_health(client):
    assert client.get("/health").get_json() == {"status": "UP"}


def test_active_content_is_not_rendered_inline(client, fake):
    fake.create_bucket(Bucket="files")
    fake.put_object(Bucket="files", Key="x.html", Body=b"<script>alert(1)</script>", ContentType="text/html")
    resp = client.get("/buckets/files/object/raw?key=x.html")
    assert resp.headers["Content-Disposition"].startswith("attachment")
    assert resp.headers["Content-Security-Policy"] == "sandbox"
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    resp.close()
    api_resp = client.get("/api/buckets/files/object?key=x.html")
    assert api_resp.headers["Content-Security-Policy"] == "sandbox"
    api_resp.close()


def test_images_still_inline(client, fake):
    fake.create_bucket(Bucket="files")
    fake.put_object(Bucket="files", Key="a.png", Body=b"\x89PNG", ContentType="image/png")
    resp = client.get("/buckets/files/object/raw?key=a.png")
    assert resp.headers["Content-Disposition"].startswith("inline")
    assert "Content-Security-Policy" not in resp.headers
    resp.close()
