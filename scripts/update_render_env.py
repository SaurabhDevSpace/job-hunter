#!/usr/bin/env python3
"""Update environment variables for Render web services via Render REST API.

Usage:
    export RENDER_API_KEY="rnd_..."
    python scripts/update_render_env.py

Or:
    python scripts/update_render_env.py --render-key "rnd_..." --key OPENROUTER_API_KEY --value "sk-or-v1-..."
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


def load_env_var_from_file(var_name: str, env_path: Path) -> str | None:
    if not env_path.is_file():
        return None
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            if k.strip() == var_name:
                return v.strip().strip("\"'")
    return None


def render_request(method: str, path: str, api_key: str, data: dict | list | None = None) -> dict | list:
    url = f"https://api.render.com/v1{path}"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    payload = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=payload, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as resp:
            content = resp.read().decode("utf-8")
            return json.loads(content) if content else {}
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Render API error {e.code} on {method} {path}: {err_msg}") from e


def update_service_env_var(service_id: str, service_name: str, key: str, value: str, api_key: str) -> bool:
    try:
        render_request("PUT", f"/services/{service_id}/env-vars/{key}", api_key, {"value": value})
        print(f"✓ Updated {key} for {service_name} ({service_id})")
        return True
    except Exception as e:
        print(f"✗ Failed to update {service_name}: {e}", file=sys.stderr)
        return False


def main():
    parser = argparse.ArgumentParser(description="Update environment variables across Render services.")
    parser.add_argument("--render-key", help="Render API key (or set RENDER_API_KEY env var)")
    parser.add_argument("--key", default="OPENROUTER_API_KEY", help="Environment variable name to update")
    parser.add_argument("--value", help="Environment variable value (defaults to reading from .env)")
    parser.add_argument("--prefix", default="jobhunter-", help="Service name prefix to target (default: jobhunter-)")
    args = parser.parse_args()

    render_key = args.render_key or os.environ.get("RENDER_API_KEY")
    if not render_key:
        print(
            "Error: Render API key required. Pass --render-key or set RENDER_API_KEY in your environment.\n"
            "You can generate one at: https://dashboard.render.com/u/settings#api-keys",
            file=sys.stderr,
        )
        sys.exit(1)

    val = args.value
    if not val:
        val = os.environ.get(args.key) or load_env_var_from_file(args.key, Path(".env"))
    if not val:
        print(f"Error: No value found for {args.key} in args, environment, or .env", file=sys.stderr)
        sys.exit(1)

    print(f"Fetching services matching prefix '{args.prefix}' from Render...")
    services = render_request("GET", "/services?limit=100", render_key)

    matched = []
    for item in services:
        svc = item.get("service", item)
        name = svc.get("name", "")
        if name.startswith(args.prefix):
            matched.append((svc.get("id"), name))

    if not matched:
        print(f"No services found starting with '{args.prefix}'. Found services: {[s.get('service', s).get('name') for s in services]}")
        sys.exit(0)

    print(f"Found {len(matched)} service(s): {', '.join(name for _, name in matched)}")
    for sid, sname in matched:
        update_service_env_var(sid, sname, args.key, val, render_key)

    print("\nAll done!")


if __name__ == "__main__":
    main()
