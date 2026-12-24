"""AutoCAD 2013 and later: what changes with the release the live engine is attached to."""

from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

import config
import server
from backends import com_backend as cb
from backends.cad_install import CadInstall


@pytest.fixture(autouse=True)
def _no_choice(monkeypatch):
    monkeypatch.delenv("CAD_PROGID", raising=False)
    monkeypatch.delenv("CAD_VERSION", raising=False)


@pytest.mark.parametrize(
    ("year", "progid"),
    [
        ("2013", "AutoCAD.Application.19"),
        ("2024", "AutoCAD.Application.24.3"),
        ("2027", "AutoCAD.Application.26"),
        ("auto", "AutoCAD.Application"),
        ("", "AutoCAD.Application"),
    ],
)
def test_cad_version_names_the_release_by_its_year(monkeypatch, year, progid):
    monkeypatch.setenv("CAD_VERSION", year)
    assert config.settings.cad_progid == progid


def test_a_chosen_progid_wins_over_the_year(monkeypatch):
    monkeypatch.setenv("CAD_VERSION", "2013")
    monkeypatch.setenv("CAD_PROGID", "GstarCAD.Application")
    assert config.settings.cad_progid == "GstarCAD.Application"
    monkeypatch.setenv("CAD_PROGID", "AutoCAD.Application")
    assert config.settings.cad_progid == "AutoCAD.Application.19"


def test_an_unknown_year_is_refused_by_name(monkeypatch):
    monkeypatch.setenv("CAD_VERSION", "2012")
    with pytest.raises(ValueError, match="CAD_VERSION"):
        _ = config.settings.cad_progid


@pytest.mark.parametrize(
    ("version", "progid"),
    [
        ("19.0s (LMS Tech)", "AutoCAD.AcCmColor.19"),
        ("25.1s (LMS Tech)", "AutoCAD.AcCmColor.25"),
        ("26.0s (LMS Tech)", "AutoCAD.AcCmColor.26"),
    ],
)
def test_the_colour_object_is_the_one_of_the_running_release(version, progid):
    app = SimpleNamespace(Version=version, GetInterfaceObject=lambda name: name)
    assert cb._new_color(app) == progid


class _Doc:
    def __init__(self, version):
        self.Application = SimpleNamespace(Version=version)
        self.saved = []

    def SaveAs(self, path, code):
        self.saved.append(code)


@pytest.mark.parametrize(
    ("version", "asked", "written", "code"),
    [
        ("19.0s", "R2018", "R2013", 60),
        ("21.0s", "R2018", "R2013", 60),
        ("22.0s", "R2018", "R2018", 64),
        ("26.0s", "R2018", "R2018", 64),
        ("19.0s", "R2010", "R2010", 48),
    ],
)
@pytest.mark.asyncio
async def test_an_older_autocad_exports_the_newest_format_it_has(
    monkeypatch, tmp_path, version, asked, written, code
):
    doc = _Doc(version)
    engine = object.__new__(cb.ComBackend)

    async def run(job, *args, **kwargs):
        return job()

    monkeypatch.setattr(cb, "_acad_doc", lambda: doc)
    monkeypatch.setattr(engine, "_run", run, raising=False)
    monkeypatch.setattr(engine, "_rekey_bound_sync", lambda d: None, raising=False)
    result = await engine.drawing_export_dwg(str(tmp_path / "a.dwg"), asked)
    assert (result["version"], doc.saved) == (written, [code])
    assert ("note" in result) is (written != asked)


@pytest.mark.parametrize(
    ("releases", "expected"),
    [
        ([], True),
        (["R19.0"], False),
        (["R24.3", "R25.0"], False),
        (["R19.0", "R25.1"], True),
        (["R26.0"], True),
    ],
)
def test_the_plugin_tools_are_listed_only_where_the_plugin_can_run(monkeypatch, releases, expected):
    from backends import cad_install

    installs = [CadInstall(r, "ACAD-1:409", "", "C:/acad", None) for r in releases]
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(cad_install, "find_autocad_installs", lambda: installs)
    assert server._plugin_can_run() is expected
