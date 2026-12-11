import json
import os
import uuid


ALLOWED_CONTENT_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
    "text/plain",
}


def _response(status_code, payload=None):
    return {
        "statusCode": status_code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(payload) if payload is not None else "",
    }


def _s3():
    import boto3

    return boto3.client("s3")


def _object_key(upload_id):
    try:
        return f"uploads/{uuid.UUID(upload_id)}"
    except (ValueError, TypeError, AttributeError):
        return None


def _is_missing_object(error):
    response = getattr(error, "response", {})
    details = response.get("Error", {})
    return details.get("Code") in {"404", "NoSuchKey", "NotFound"}


def handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "")
    upload_id = (event.get("pathParameters") or {}).get("id")
    bucket = os.environ["BUCKET_NAME"]
    expiry = int(os.environ.get("URL_EXPIRY_SECONDS", "300"))
    s3 = _s3()

    if method == "POST" and not upload_id:
        try:
            body = json.loads(event.get("body") or "")
            if not isinstance(body, dict):
                raise ValueError
            content_type = body.get("contentType")
        except (json.JSONDecodeError, ValueError):
            return _response(400, {"error": "body must be a JSON object"})
        if not isinstance(content_type, str) or content_type not in ALLOWED_CONTENT_TYPES:
            return _response(400, {"error": "unsupported contentType"})

        upload_id = str(uuid.uuid4())
        key = f"uploads/{upload_id}"
        upload_url = s3.generate_presigned_url(
            "put_object",
            Params={"Bucket": bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=expiry,
        )
        return _response(
            201,
            {
                "id": upload_id,
                "key": key,
                "uploadUrl": upload_url,
                "contentType": content_type,
                "expiresIn": expiry,
            },
        )

    key = _object_key(upload_id) if upload_id else None
    if not key:
        return _response(404, {"error": "Route not found"})

    if method == "GET" and event.get("rawPath", "").endswith("/download"):
        try:
            s3.head_object(Bucket=bucket, Key=key)
        except Exception as error:
            if _is_missing_object(error):
                return _response(404, {"error": "Upload not found"})
            raise
        download_url = s3.generate_presigned_url(
            "get_object",
            Params={"Bucket": bucket, "Key": key},
            ExpiresIn=expiry,
        )
        return _response(200, {"downloadUrl": download_url, "expiresIn": expiry})

    if method == "DELETE":
        s3.delete_object(Bucket=bucket, Key=key)
        return {"statusCode": 204, "headers": {}, "body": ""}

    return _response(404, {"error": "Route not found"})
