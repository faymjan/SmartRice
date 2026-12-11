#!/usr/bin/env python3
import argparse
import base64
import getpass
import os
import httpx
from cryptography.hazmat.backends import default_backend
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding

RSA_PUBLIC_KEY_PEM = os.environ.get("SMART_RICE_RSA_PUBLIC_KEY", "").replace("\\n", "\n").strip()
if not RSA_PUBLIC_KEY_PEM.startswith("-----BEGIN PUBLIC KEY-----"):
    raise RuntimeError("SMART_RICE_RSA_PUBLIC_KEY is missing or malformed")


def login(client: httpx.Client, account: str, password: str) -> str:
    pk = serialization.load_pem_public_key(RSA_PUBLIC_KEY_PEM.encode(), backend=default_backend())
    enc = base64.b64encode(pk.encrypt(password.encode(), padding.PKCS1v15())).decode()
    body = client.post("/auth/login", json={"userAccount": account, "encryptedPassword": enc}).json()
    return body["data"]["tokenValue"]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("task_id")
    parser.add_argument("--spring-base", default="http://127.0.0.1:12653")
    parser.add_argument("--account", required=True)
    args = parser.parse_args()

    client = httpx.Client(base_url=args.spring_base.rstrip("/"), timeout=60.0)
    token = login(client, args.account, getpass.getpass("Local account password: "))
    r = client.get(f"/business/prescription-task/{args.task_id}", headers={"Authorization": f"Bearer {token}"})
    print(r.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
