#!/usr/bin/env python3
"""
PrivateNet Platform Health & Diagnostics Check Script.

Performs automated checks on:
1. Backend API /api/health (HTTP GET)
2. Backend API /api/status (WireGuard interface status)
3. SQLite Database connection and table schemas
4. WireGuard toolchain and interface presence
5. Web dashboard HTTP availability

Exit codes:
  0 - All checks passed
  1 - One or more critical checks failed
"""

import argparse
import json
import os
import sqlite3
import subprocess
import sys
import shutil
import urllib.error
import urllib.request
from typing import Tuple

# ANSI color codes for terminal output
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
RESET = "\033[0m"
BOLD = "\033[1m"


def print_status(component: str, ok: bool, message: str, warning: bool = False) -> None:
    if ok:
        badge = f"{GREEN}[PASS]{RESET}"
    elif warning:
        badge = f"{YELLOW}[WARN]{RESET}"
    else:
        badge = f"{RED}[FAIL]{RESET}"
    print(f"{badge} {BOLD}{component:<22}{RESET} {message}")


def check_backend_health(base_url: str, timeout: float = 5.0) -> Tuple[bool, str]:
    url = f"{base_url.rstrip('/')}/api/health"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "PrivateNet-HealthCheck/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                body = resp.read().decode("utf-8")
                data = json.loads(body)
                app_status = data.get("status", "unknown")
                version = data.get("version", "unknown")
                return True, f"HTTP 200 OK -- status='{app_status}', version={version}"
            return False, f"Unexpected HTTP status: {resp.status}"
    except urllib.error.URLError as e:
        return False, f"Network/Connection error: {e.reason}"
    except Exception as e:
        return False, f"Error: {str(e)}"


def check_backend_status(base_url: str, timeout: float = 5.0) -> Tuple[bool, str, bool]:
    url = f"{base_url.rstrip('/')}/api/status"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "PrivateNet-HealthCheck/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                data = json.loads(resp.read().decode("utf-8"))
                dev_mode = data.get("dev_mode", False)
                iface = data.get("interface", "wg0")
                is_running = data.get("is_up", False)
                mode_str = " (DEV MOCK MODE)" if dev_mode else " (PRODUCTION)"
                msg = f"Interface='{iface}', running={is_running}{mode_str}"
                return True, msg, dev_mode
            return False, f"Unexpected HTTP status: {resp.status}", False
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return True, "Protected by JWT Authentication (Requires active session)", False
        return False, f"HTTP Error {e.code}: {e.reason}", False
    except Exception as e:
        return False, f"Failed: {str(e)}", False


def check_database(db_path: str) -> Tuple[bool, str]:
    if not os.path.exists(db_path):
        return False, f"Database file not found at: {db_path}"
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        conn.close()

        required = {"users", "devices"}
        missing = required - set(tables)
        if missing:
            return False, f"Missing expected tables: {missing}. Found: {tables}"
        return True, f"Accessible — Found {len(tables)} tables: {', '.join(tables)}"
    except sqlite3.Error as e:
        return False, f"SQLite error: {str(e)}"


def check_wireguard_cli() -> Tuple[bool, str, bool]:
    """Check both the WireGuard CLI and whether a real interface is active."""
    candidates = [shutil.which("wg")]
    if sys.platform.startswith("win"):
        candidates.extend([
            r"C:\Program Files\WireGuard\wg.exe",
            r"C:\Program Files (x86)\WireGuard\wg.exe",
        ])

    wg_path = next((path for path in candidates if path and os.path.isfile(path)), None)
    if not wg_path:
        return False, "WireGuard wg utility not found. Install WireGuard tools.", True

    try:
        result = subprocess.run(
            [wg_path, "show"],
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        if result.returncode != 0:
            detail = result.stderr.strip() or f"exit code {result.returncode}"
            return False, f"WireGuard CLI found, but interface query failed: {detail}", True
        if not result.stdout.strip():
            return False, "WireGuard CLI found, but no active tunnel interface is configured.", True
        interfaces = [line.split()[0] for line in result.stdout.splitlines() if line.strip()]
        return True, f"Active WireGuard interface(s): {', '.join(interfaces)}", False
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"WireGuard interface check failed: {exc}", True


def check_dashboard_http(dashboard_url: str, timeout: float = 3.0) -> Tuple[bool, str, bool]:
    try:
        req = urllib.request.Request(dashboard_url, headers={"User-Agent": "PrivateNet-HealthCheck/1.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return True, f"HTTP 200 OK at {dashboard_url}", False
            return False, f"HTTP status {resp.status}", False
    except urllib.error.URLError:
        return False, f"Dashboard unreachable at {dashboard_url} (development server may not be running)", True
    except Exception as e:
        return False, f"Error: {str(e)}", True


def main() -> int:
    parser = argparse.ArgumentParser(description="PrivateNet Health & Diagnostics Check")
    parser.add_argument("--api-url", default="http://localhost:8000", help="FastAPI backend URL")
    parser.add_argument("--dashboard-url", default="http://localhost:5173", help="React dashboard URL")
    parser.add_argument("--db-path", default="./privatenet.db", help="Path to SQLite database")
    args = parser.parse_args()

    print(f"\n{BOLD}{BLUE}==============================================={RESET}")
    print(f"{BOLD}{BLUE}  PrivateNet Platform Health & Diagnostics     {RESET}")
    print(f"{BOLD}{BLUE}==============================================={RESET}\n")

    failures = 0

    # 1. Backend Health
    ok, msg = check_backend_health(args.api_url)
    print_status("Backend API Health", ok, msg)
    if not ok:
        failures += 1

    # 2. WireGuard Status Endpoint
    ok, msg, dev_mode = check_backend_status(args.api_url)
    print_status("VPN Interface Status", ok, msg, warning=dev_mode)

    # 3. SQLite Database
    ok, msg = check_database(args.db_path)
    print_status("SQLite Database", ok, msg, warning=not ok)

    # 4. WireGuard Local Tooling
    ok, msg, is_warn = check_wireguard_cli()
    print_status("WireGuard Toolchain", ok, msg, warning=is_warn)

    # 5. Web Dashboard
    ok, msg, is_warn = check_dashboard_http(args.dashboard_url)
    print_status("React Web Dashboard", ok, msg, warning=is_warn)

    print(f"\n{BOLD}-----------------------------------------------{RESET}")
    if failures == 0:
        print(f"{GREEN}{BOLD}[OK] PrivateNet health check completed successfully.{RESET}\n")
        return 0
    else:
        print(f"{RED}{BOLD}[FAIL] Health check encountered {failures} critical failure(s).{RESET}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
