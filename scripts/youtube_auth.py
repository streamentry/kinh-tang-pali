#!/usr/bin/env python3
"""Authorize the local uploader and report the channel selected by OAuth."""
import argparse
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser

import requests

API = "https://youtube.googleapis.com/youtube/v3"
GOOGLE_OAUTH_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/youtube.force-ssl"


def write_private(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
        try:
            json.dump(payload, output)
            output.flush()
            os.fsync(output.fileno())
            os.replace(output.name, path)
        finally:
            Path(output.name).unlink(missing_ok=True)


def client_config(path):
    client = json.loads(path.read_text()).get("installed", {})
    if not client.get("client_id") or not client.get("client_secret"):
        raise SystemExit("Choose the JSON for a Google Desktop app OAuth client.")
    return client


def token_request(client, fields):
    response = requests.post(GOOGLE_OAUTH_URL, data={
        "client_id": client["client_id"], "client_secret": client["client_secret"], **fields,
    }, timeout=30)
    if not response.ok:
        raise SystemExit(f"Google token exchange failed (HTTP {response.status_code}).")
    return response.json()


def authorize(client):
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    state = secrets.token_urlsafe(32)
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            if url.path != "/callback" or query.get("state") != [state]:
                self.send_error(400, "Unexpected OAuth callback")
                return
            result.update(query)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"YouTube authorization received. Return to Codex.")

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        server.timeout = 1
        redirect = f"http://127.0.0.1:{server.server_port}/callback"
        url = "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
            "client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code",
            "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state,
            "code_challenge_method": "S256", "code_challenge": challenge,
        })
        if not webbrowser.open(url):
            raise SystemExit("Could not open the Google consent page.")
        print("Waiting for consent in the local browser.", flush=True)
        deadline = time.monotonic() + 300
        while not result and time.monotonic() < deadline:
            server.handle_request()
    if not result.get("code"):
        raise SystemExit("Google consent was declined or the callback timed out.")
    token = token_request(client, {
        "grant_type": "authorization_code", "code": result["code"][0],
        "redirect_uri": redirect, "code_verifier": verifier,
    })
    if not token.get("refresh_token"):
        raise SystemExit("Google did not return an offline refresh token.")
    return token


def channel(access_token):
    response = requests.get(f"{API}/channels", params={"part": "snippet,contentDetails", "mine": "true"},
                            headers={"Authorization": f"Bearer {access_token}"}, timeout=30)
    if not response.ok:
        raise SystemExit(f"YouTube channel lookup failed (HTTP {response.status_code}). Check API enablement and OAuth.")
    items = response.json().get("items", [])
    if len(items) != 1:
        raise SystemExit(f"Expected one authenticated channel, got {len(items)}.")
    row = items[0]
    return {"id": row["id"], "title": row["snippet"]["title"],
            "uploads_playlist": row["contentDetails"]["relatedPlaylists"]["uploads"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", required=True, type=Path)
    parser.add_argument("--token", type=Path, default=Path("audio/youtube/oauth-token.json"))
    args = parser.parse_args()
    client = client_config(args.client)
    if args.token.exists():
        saved = json.loads(args.token.read_text())
        if saved["client_id"] != client["client_id"]:
            raise SystemExit("Stored authorization belongs to a different OAuth client.")
        token = token_request(client, {"grant_type": "refresh_token", "refresh_token": saved["refresh_token"]})
    else:
        token = authorize(client)
    identity = channel(token["access_token"])
    if args.token.exists() and saved["channel_id"] != identity["id"]:
        raise SystemExit("Authenticated channel changed. Use a separate token path.")
    if not args.token.exists():
        write_private(args.token, {"client_id": client["client_id"],
                                   "refresh_token": token["refresh_token"], "channel_id": identity["id"]})
    print(json.dumps(identity, ensure_ascii=False))


if __name__ == "__main__":
    main()
