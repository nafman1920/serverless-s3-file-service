import json
import sys
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, "src")
import app


UPLOAD_ID = "12345678-1234-5678-1234-567812345678"


def event(method, upload_id=None, body=None, raw_path="/uploads"):
    return {
        "requestContext": {"http": {"method": method}},
        "pathParameters": {"id": upload_id} if upload_id else None,
        "body": json.dumps(body) if body is not None else None,
        "rawPath": raw_path,
    }


class FileServiceTests(unittest.TestCase):
    def setUp(self):
        self.client = Mock()
        self.patcher = patch.object(app, "_s3", return_value=self.client)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)
        self.env_patcher = patch.dict(
            "os.environ", {"BUCKET_NAME": "test-bucket", "URL_EXPIRY_SECONDS": "300"}
        )
        self.env_patcher.start()
        self.addCleanup(self.env_patcher.stop)

    def test_create_returns_presigned_put_url(self):
        self.client.generate_presigned_url.return_value = "https://example.test/put"
        response = app.handler(
            event("POST", body={"contentType": "image/png"}), None
        )
        payload = json.loads(response["body"])
        self.assertEqual(response["statusCode"], 201)
        self.assertEqual(payload["uploadUrl"], "https://example.test/put")
        self.assertEqual(payload["contentType"], "image/png")
        self.client.generate_presigned_url.assert_called_once_with(
            "put_object",
            Params={
                "Bucket": "test-bucket",
                "Key": f"uploads/{payload['id']}",
                "ContentType": "image/png",
            },
            ExpiresIn=300,
        )

    def test_create_rejects_unsupported_content_type(self):
        response = app.handler(
            event("POST", body={"contentType": "application/x-executable"}), None
        )
        self.assertEqual(response["statusCode"], 400)
        self.client.generate_presigned_url.assert_not_called()

    def test_download_returns_not_found_for_missing_object(self):
        error = RuntimeError("missing")
        error.response = {"Error": {"Code": "NoSuchKey"}}
        self.client.head_object.side_effect = error
        response = app.handler(
            event("GET", UPLOAD_ID, raw_path=f"/uploads/{UPLOAD_ID}/download"),
            None,
        )
        self.assertEqual(response["statusCode"], 404)

    def test_download_presigns_existing_object(self):
        self.client.generate_presigned_url.return_value = "https://example.test/get"
        response = app.handler(
            event("GET", UPLOAD_ID, raw_path=f"/uploads/{UPLOAD_ID}/download"),
            None,
        )
        self.assertEqual(response["statusCode"], 200)
        self.assertEqual(json.loads(response["body"])["downloadUrl"], "https://example.test/get")

    def test_invalid_upload_id_is_not_used_as_s3_key(self):
        response = app.handler(event("DELETE", "../private"), None)
        self.assertEqual(response["statusCode"], 404)
        self.client.delete_object.assert_not_called()


if __name__ == "__main__":
    unittest.main()
