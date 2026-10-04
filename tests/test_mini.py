from minio import Minio
import io

client = Minio(
    "localhost:9000",
    access_key="admin",
    secret_key="change-me-please",
    secure=False,
)

data = b'{"hello": "minio"}'
client.put_object(
    "my-bucket",
    "bronze/test/hello.json",
    io.BytesIO(data),
    length=len(data),
    content_type="application/json",
)
print("Uploaded successfuly!")
