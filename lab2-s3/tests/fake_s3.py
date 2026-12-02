import hashlib
from datetime import datetime, timezone

from botocore.exceptions import ClientError


def client_error(code: str, status: int, operation: str):
    return ClientError(
        {"Error": {"Code": code, "Message": code}, "ResponseMetadata": {"HTTPStatusCode": status}},
        operation,
    )


class FakeBody:
    def __init__(self, data: bytes):
        self._data = data

    def read(self):
        return self._data

    def close(self):
        pass

    def iter_chunks(self, chunk_size=1024):
        for i in range(0, len(self._data), chunk_size):
            yield self._data[i:i + chunk_size]


class FakeS3Client:
    def __init__(self):
        self.buckets: dict[str, dict] = {}

    def _bucket(self, name, op):
        if name not in self.buckets:
            raise client_error("NoSuchBucket", 404, op)
        return self.buckets[name]

    def list_buckets(self):
        return {"Buckets": [{"Name": n, "CreationDate": b["created"]} for n, b in self.buckets.items()]}

    def create_bucket(self, Bucket):
        if Bucket in self.buckets:
            raise client_error("BucketAlreadyOwnedByYou", 409, "CreateBucket")
        self.buckets[Bucket] = {"created": datetime.now(timezone.utc), "objects": {}}

    def delete_bucket(self, Bucket):
        bucket = self._bucket(Bucket, "DeleteBucket")
        if bucket["objects"]:
            raise client_error("BucketNotEmpty", 409, "DeleteBucket")
        del self.buckets[Bucket]

    def put_object(self, Bucket, Key, Body=b"", ContentType="binary/octet-stream", Metadata=None):
        bucket = self._bucket(Bucket, "PutObject")
        data = Body if isinstance(Body, bytes) else Body.read()
        bucket["objects"][Key] = {
            "data": data,
            "type": ContentType,
            "meta": dict(Metadata or {}),
            "modified": datetime.now(timezone.utc),
            "etag": '"' + hashlib.md5(data).hexdigest() + '"',
        }

    def _object(self, Bucket, Key, op, code="NoSuchKey"):
        bucket = self._bucket(Bucket, op)
        if Key not in bucket["objects"]:
            raise client_error(code, 404, op)
        return bucket["objects"][Key]

    def head_object(self, Bucket, Key):
        obj = self._object(Bucket, Key, "HeadObject", code="404")
        return {
            "ContentLength": len(obj["data"]),
            "ContentType": obj["type"],
            "LastModified": obj["modified"],
            "ETag": obj["etag"],
            "Metadata": obj["meta"],
        }

    def get_object(self, Bucket, Key, Range=None):
        obj = self._object(Bucket, Key, "GetObject")
        data = obj["data"]
        if Range:
            if not data:
                raise client_error("InvalidRange", 416, "GetObject")
            start, end = Range.removeprefix("bytes=").split("-")
            data = data[int(start):int(end) + 1]
        return {"Body": FakeBody(data), "ContentType": obj["type"], "ContentLength": len(data)}

    def delete_object(self, Bucket, Key):
        self._bucket(Bucket, "DeleteObject")["objects"].pop(Key, None)

    def delete_objects(self, Bucket, Delete):
        objects = self._bucket(Bucket, "DeleteObjects")["objects"]
        for item in Delete["Objects"]:
            objects.pop(item["Key"], None)
        return {}

    def list_objects_v2(self, Bucket, Prefix="", Delimiter=None, MaxKeys=1000, ContinuationToken=None):
        objects = self._bucket(Bucket, "ListObjectsV2")["objects"]
        keys = sorted(k for k in objects if k.startswith(Prefix))
        entries = []
        seen_prefixes = set()
        for key in keys:
            rest = key[len(Prefix):]
            if Delimiter and Delimiter in rest:
                common = Prefix + rest.split(Delimiter, 1)[0] + Delimiter
                if common not in seen_prefixes:
                    seen_prefixes.add(common)
                    entries.append(("prefix", common))
            else:
                entries.append(("key", key))
        start = int(ContinuationToken or 0)
        page = entries[start:start + MaxKeys]
        truncated = start + MaxKeys < len(entries)
        result = {
            "Contents": [
                {"Key": k, "Size": len(objects[k]["data"]), "LastModified": objects[k]["modified"]}
                for kind, k in page if kind == "key"
            ],
            "CommonPrefixes": [{"Prefix": p} for kind, p in page if kind == "prefix"],
            "IsTruncated": truncated,
        }
        if truncated:
            result["NextContinuationToken"] = str(start + MaxKeys)
        return result

    def list_object_versions(self, Bucket, MaxKeys=1000):
        self._bucket(Bucket, "ListObjectVersions")
        return {"Versions": [], "DeleteMarkers": []}

    def generate_presigned_url(self, ClientMethod, Params, ExpiresIn):
        return f"https://s3.example/{Params['Bucket']}/{Params['Key']}?X-Amz-Expires={ExpiresIn}"
