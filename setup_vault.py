"""Provision a dedicated Notte vault using Stripe's public test fixture only."""
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ENV = Path(__file__).resolve().parent / ".env"

# https://docs.stripe.com/testing#cards • sandbox Mastercard, never a user card.
TEST_CARD = {
    "card_holder_name": "ChorePilot Sandbox",
    "card_number": "5555555555554444",
    "card_cvv": "123",
    "card_full_expiration": "12/35",
}


def main():
    load_dotenv(ENV)
    if os.getenv("NOTTE_VAULT_ID"):
        print("Notte vault already configured. No changes.")
        return
    key = os.environ["NOTTE_API_KEY"]
    with requests.Session() as client:
        client.headers.update(Authorization="Bearer " + key)

        def post(path, **data):
            try:
                response = client.post("https://api.notte.cc/vaults/" + path, json=data,
                                       timeout=15, allow_redirects=False)
                if not 200 <= response.status_code < 300:
                    raise SystemExit(f"Notte vault setup failed (HTTP {response.status_code}).")
                return response.json()
            except requests.RequestException:
                raise SystemExit("Notte vault setup failed. Check the Notte console.") from None

        vault = post("create", name="ChorePilot sandbox")["vault_id"]
        post(f"{vault}/card", credit_card=TEST_CARD)
    ENV.touch(mode=0o600)
    ENV.chmod(0o600)
    with ENV.open("a") as file:
        file.write(f"\nNOTTE_VAULT_ID={vault}\n")
    print("Test vault configured in .env.")


if __name__ == "__main__":
    main()
