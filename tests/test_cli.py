"""Tests for the unified `omai` CLI dispatcher (`omai/cli.py`)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

import omai
from omai import cli

ROOT = Path(__file__).resolve().parents[1]


def test_cli_help_and_version():
    proc = subprocess.run(
        [sys.executable, "-m", "omai.cli", "--help"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    for sub in ("info", "resolve", "plots", "validate", "build"):
        assert sub in proc.stdout

    ver = subprocess.run(
        [sys.executable, "-m", "omai.cli", "--version"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert f"openmaterials-ai {omai.__version__}" in ver.stdout


def test_cli_info_text_and_json(capsys):
    assert cli.main(["info"]) == 0
    out = capsys.readouterr().out
    assert f"openmaterials-ai {omai.__version__}" in out
    assert "Codes:" in out and "51" in out

    assert cli.main(["info", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["version"] == omai.__version__
    assert data["codes"] == 51
    assert data["quantities"] == 145
    assert data["plots"] == 24
    assert data["lean_operators_proved"] == 85


def test_cli_info_package_mode_without_checkout(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_checkout_root", lambda: None)
    assert cli.main(["info", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["source"] == "package"
    assert data["codes"] == 51
    assert data["quantities"] == 145
    assert data["operators"] == 142
    assert data["plots"] == 24


def test_cli_resolve_text_and_json(capsys):
    assert cli.main(["resolve", "quasi-harmonic", "approximation", "--limit", "3"]) == 0
    out = capsys.readouterr().out
    assert out.strip() and "No matches" not in out

    assert cli.main(["resolve", "thermal conductivity", "--limit", "3", "--json"]) == 0
    hits = json.loads(capsys.readouterr().out)
    assert hits and any("ThermalConductivity" in h["id"] for h in hits)


def test_cli_plots_list_and_filter(capsys):
    assert cli.main(["plots", "--json"]) == 0
    all_plots = json.loads(capsys.readouterr().out)
    assert len(all_plots) == 24

    assert cli.main(["plots", "PhononDOS", "--kind", "node", "--json"]) == 0
    dos_plots = json.loads(capsys.readouterr().out)
    assert [p["id"] for p in dos_plots] == ["phonon.dos"]

    assert cli.main(["plots", "NonexistentNode"]) == 0
    assert "No bound plots" in capsys.readouterr().out


def test_cli_validate_records_and_checks(tmp_path, capsys):
    valid_path = tmp_path / "valid.json"
    vectors = json.loads((ROOT / "omai" / "vectors" / "records.json").read_text(encoding="utf-8"))
    valid_path.write_text(json.dumps(vectors[0]["record"]), encoding="utf-8")
    assert cli.main(["validate", str(valid_path)]) == 0
    assert "OK" in capsys.readouterr().out

    invalid_path = tmp_path / "invalid.json"
    invalid_path.write_text(json.dumps({"not": "a record"}), encoding="utf-8")
    assert cli.main(["validate", str(invalid_path)]) == 1
    assert "FAIL" in capsys.readouterr().err

    assert cli.main(["validate", "--check-plots"]) == 0
    assert "OK   plot_bindings" in capsys.readouterr().out


def test_cli_validate_package_mode(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_checkout_root", lambda: None)
    assert cli.main(["validate"]) == 0
    out = capsys.readouterr().out
    assert "OK   plot_bindings" in out
    assert "OK   formula_bindings" in out


def test_cli_build_requires_checkout(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_checkout_root", lambda: None)
    assert cli.main(["build", "plots"]) == 1
    assert "requires a source checkout" in capsys.readouterr().err


def test_cli_build_help():
    with pytest.raises(SystemExit) as exc:
        cli.main(["build", "--help"])
    assert exc.value.code == 0
