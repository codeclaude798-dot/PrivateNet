"""
Unit tests for the standalone scripts/health_check.py diagnostic utility.
"""

import os
import sqlite3
import sys
import pytest

# Ensure scripts directory is accessible
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPTS_DIR = os.path.join(BASE_DIR, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from health_check import check_database, check_wireguard_cli


def test_check_database_valid(tmp_path):
    db_file = tmp_path / "valid_test.db"
    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    cur.execute("CREATE TABLE users (id INTEGER PRIMARY KEY);")
    cur.execute("CREATE TABLE devices (id INTEGER PRIMARY KEY);")
    conn.commit()
    conn.close()

    ok, msg = check_database(str(db_file))
    assert ok is True
    assert "users" in msg
    assert "devices" in msg


def test_check_database_missing_file(tmp_path):
    missing_file = tmp_path / "nonexistent.db"
    ok, msg = check_database(str(missing_file))
    assert ok is False
    assert "not found" in msg.lower()


def test_check_database_missing_tables(tmp_path):
    db_file = tmp_path / "incomplete.db"
    conn = sqlite3.connect(str(db_file))
    cur = conn.cursor()
    cur.execute("CREATE TABLE other_table (id INTEGER PRIMARY KEY);")
    conn.commit()
    conn.close()

    ok, msg = check_database(str(db_file))
    assert ok is False
    assert "missing expected tables" in msg.lower()


def test_check_wireguard_cli():
    ok, msg, is_warn = check_wireguard_cli()
    assert isinstance(ok, bool)
    assert isinstance(msg, str)
    assert isinstance(is_warn, bool)
