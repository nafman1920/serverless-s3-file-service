# Serverless S3 File Service

A serverless file-upload API built with AWS Lambda, API Gateway HTTP API, and Amazon S3. Clients request a short-lived presigned URL, then upload directly to a private, encrypted S3 bucket without streaming file bytes through Lambda.

## Architecture

```text
Client -> API Gateway -> Python Lambda -> presigned S3 URL
Client -------------------------------> private S3 bucket
```

SAM provisions the API, Lambda execution role, and S3 bucket. The bucket blocks public access, encrypts objects at rest, and denies insecure transport. Browser CORS is restricted to the configured frontend origin; the default is `http://localhost:3000`. The API itself has no authentication, so add an authorizer and per-user object authorization before production use.

## API

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/uploads` | Get a presigned upload URL |
| `GET` | `/uploads/{id}/download` | Get a presigned download URL |
| `DELETE` | `/uploads/{id}` | Delete an uploaded object |

Create an upload request:

```json
{
  "contentType": "image/png"
}
```

Allowed content types are `image/jpeg`, `image/png`, `image/webp`, `application/pdf`, and `text/plain`. The response contains a generated object `id`, the `key`, an `uploadUrl`, the required `contentType`, and URL expiry time. Upload with the exact returned content type:

```sh
curl -X PUT "$UPLOAD_URL" \
  -H 'content-type: image/png' \
  --data-binary @photo.png
```

The presigned upload and download URLs expire after five minutes. Upload size limits, identity and user-specific object authorization should be added for production workloads.

## Deploy

Prerequisites: AWS CLI configured with deployment permissions, AWS SAM CLI, and Python 3.12.

```sh
sam build
sam deploy --guided
```

Set `AllowedOrigin` to the exact origin of your frontend when prompted. SAM prints the API URL after deployment.

### Deploy from GitHub Actions

The **Deploy to AWS** workflow is manual-only. To configure it:

1. In AWS IAM, add the GitHub OIDC provider `https://token.actions.githubusercontent.com` with audience `sts.amazonaws.com` if your account does not already have it.
2. Create an IAM role trusted only by this repository's `main` branch. Use the role ARN in the next step. Its permissions must allow CloudFormation/SAM to deploy this stack's API Gateway, Lambda, S3 bucket/policy, IAM roles, and SAM artifacts bucket; keep them scoped to this project.
3. In the repository's **Settings → Secrets and variables → Actions → Variables**, add `AWS_ROLE_ARN`, `AWS_REGION`, and `ALLOWED_ORIGIN` (for example, `https://your-site.example`).
4. Open **Actions → Deploy to AWS → Run workflow** and select `main`.

Use this trust-policy condition for the role, replacing `<ACCOUNT_ID>`:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
        "token.actions.githubusercontent.com:sub": "repo:nafman1920/serverless-s3-file-service:ref:refs/heads/main"
      }
    }
  }]
}
```

The workflow requests short-lived credentials through OIDC; no AWS access keys are stored in GitHub.

Remove the stack when finished to avoid ongoing AWS charges:

```sh
sam delete
```

## Test

The unit tests use Python's standard library and mock S3:

```sh
python -m unittest discover -s tests -v
```

## Project highlights

- Python 3.12 Lambda with API Gateway HTTP API payload v2 events
- Direct-to-S3 presigned uploads and temporary download links
- Private bucket, public-access blocks, encryption, and TLS-only bucket policy
- Restrictive S3 CORS and scoped Lambda permissions
- Content-type validation and focused tests without AWS credentials
