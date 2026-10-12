import json
import subprocess


PUBLIC_BUCKET = "mzansi-public"
PRIVATE_BUCKET = "mzansi-private"
QUARANTINE_BUCKET = "mzansi-quarantine"


def run(*args):
    subprocess.run(
        ["awslocal", *args],
        check=True,
    )


def bucket_exists(name):
    result = subprocess.run(
        [
            "awslocal",
            "s3api",
            "head-bucket",
            "--bucket",
            name,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    return result.returncode == 0


def ensure_bucket(name):
    if bucket_exists(name):
        print(
            f"[mzansi-init] Bucket exists: {name}",
            flush=True,
        )
        return

    run(
        "s3api",
        "create-bucket",
        "--bucket",
        name,
    )

    print(
        f"[mzansi-init] Created bucket: {name}",
        flush=True,
    )


print(
    "[mzansi-init] Initializing S3 buckets...",
    flush=True,
)


for bucket in (
    PUBLIC_BUCKET,
    PRIVATE_BUCKET,
    QUARANTINE_BUCKET,
):
    ensure_bucket(bucket)


print(
    "[mzansi-init] Configuring public bucket...",
    flush=True,
)


public_access = {
    "BlockPublicAcls": False,
    "IgnorePublicAcls": False,
    "BlockPublicPolicy": False,
    "RestrictPublicBuckets": False,
}


run(
    "s3api",
    "put-public-access-block",
    "--bucket",
    PUBLIC_BUCKET,
    "--public-access-block-configuration",
    json.dumps(public_access),
)


public_policy = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "MzansiPublicRead",
            "Effect": "Allow",
            "Principal": "*",
            "Action": "s3:GetObject",
            "Resource": (
                f"arn:aws:s3:::{PUBLIC_BUCKET}/*"
            ),
        }
    ],
}


run(
    "s3api",
    "put-bucket-policy",
    "--bucket",
    PUBLIC_BUCKET,
    "--policy",
    json.dumps(public_policy),
)


print(
    "[mzansi-init] Locking private buckets...",
    flush=True,
)


private_access = {
    "BlockPublicAcls": True,
    "IgnorePublicAcls": True,
    "BlockPublicPolicy": True,
    "RestrictPublicBuckets": True,
}


for bucket in (
    PRIVATE_BUCKET,
    QUARANTINE_BUCKET,
):
    run(
        "s3api",
        "put-public-access-block",
        "--bucket",
        bucket,
        "--public-access-block-configuration",
        json.dumps(private_access),
    )


print(
    "[mzansi-init] S3 initialization complete.",
    flush=True,
)