#!/usr/bin/env python3
# src/generate_google_oauth.py
from __future__ import annotations
import argparse, json, webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlparse, parse_qs

from google_auth_oauthlib.flow import Flow
from google.oauth2.credentials import Credentials

# mcp-gsuite scopes
MCP_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/calendar",
]

REDIRECT_URI = "http://localhost:4100/code"
HOST = "localhost"
PORT = 4100

class CaptureHandler(BaseHTTPRequestHandler):
    # store the full redirect URL for fetch_token
    last_path: str | None = None
    def do_GET(self):
        # Save the full URL we were redirected to
        CaptureHandler.last_path = f"http://{self.headers['Host']}{self.path}"
        # simple success page
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        message = "<h1>✅ Auth complete</h1>You can close this tab."
        self.wfile.write(message.encode("utf-8"))
    def log_message(self, *_args, **_kwargs):  # silence console noise
        pass

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gauth-file", default="./.gauth.json", help="Web client JSON (matches mcp-gsuite README)")
    ap.add_argument("--credentials-dir", default="./creds", help="Where to write .oauth.<email>.json")
    ap.add_argument("--email", required=True, help="Google account email (used for output filename)")
    ap.add_argument("--login-hint", default=None, help="Optional login hint (defaults to --email)")
    args = ap.parse_args()

    gauth = Path(args.gauth_file)
    creds_dir = Path(__file__).resolve().parent.parent 
    creds_dir.mkdir(parents=True, exist_ok=True)

    client_config = json.loads(gauth.read_text(encoding="utf-8"))

    import os
    os.environ['OAUTHLIB_INSECURE_TRANSPORT'] = '1'

    # Build Flow for a WEB client with explicit redirect URI
    flow = Flow.from_client_config(
        client_config,
        scopes=MCP_SCOPES,
        redirect_uri=REDIRECT_URI,
    )

    # Create authorization URL
    auth_url, _state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="select_account consent",
        login_hint=args.login_hint or args.email,
    )

    # Start local HTTP server to capture the code
    httpd = HTTPServer((HOST, PORT), CaptureHandler)
    # Open browser to Google's consent page
    webbrowser.open(auth_url)

    # Serve *one* request (the OAuth redirect), then stop
    httpd.handle_request()

    if not CaptureHandler.last_path:
        raise SystemExit("ERROR: No redirect captured on localhost:4100")

    # Exchange code for tokens
    flow.fetch_token(authorization_response=CaptureHandler.last_path)

    # Save credentials in the format mcp-gsuite expects
    creds: Credentials = flow.credentials
    out = creds_dir / f".oauth2.{args.email}.json"
    out.write_text(creds.to_json(), encoding="utf-8")
    print(f"✅ Saved OAuth credentials → {out.resolve()}")

if __name__ == "__main__":
    main()
