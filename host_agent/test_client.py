"""Minimal test client for Host Agent via HTTP."""

import argparse
import os
import httpx


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--prompt", required=True)
    args = p.parse_args()

    url = os.getenv("HOST_AGENT_A2A_URL", "http://127.0.0.1:8001/a2a/host")

    try:
        resp = httpx.post(url, json={"prompt": args.prompt}, timeout=60.0)
        resp.raise_for_status()
        print(resp.text)
    except Exception as e:
        print(f"❌ Failed to reach Host Agent at {url}: {e}")


if __name__ == "__main__":
    main()
