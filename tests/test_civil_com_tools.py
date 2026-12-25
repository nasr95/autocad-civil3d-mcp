"""The civil_* tools: which COM class each release gets, what they send Civil 3D, and what they refuse.

The fakes copy what Civil 3D 2027 answered in a live run (names, enum values, AddPointMultiple, tangent PVIs).
"""

from __future__ import annotations

import inspect
from types import SimpleNamespace as NS

import pytest
from fastmcp import Client, FastMCP

from civil3d import com_tools as ct


@pytest.mark.parametrize(
    ("autocad", "civil"),
    [
        ("20.1s (LMS Tech)", "10.5"),  # 2016
        ("22.0s (LMS Tech)", "12.0"),  # 2018
        ("24.3s (LMS Tech)", "13.6"),  # 2024
        ("25.1s (LMS Tech)", "13.8"),  # 2026
        ("26.0s (LMS Tech)", "13.9"),  # 2027
    ],
)
def test_each_release_gets_its_own_com_class(autocad, civil):
    assert ct.com_version(autocad) == civil


def test_every_civil_release_from_2013_is_known():
    import config

    assert {float(n) for n in config.CAD_VERSION_NUMBERS.values()} == {
        float(f"{major}.{minor}") for major, minor in ct.COM_VERSIONS
    }


@pytest.mark.parametrize("version", ["18.2s", "27.0", "", "BricsCAD"])
def test_an_unknown_release_is_refused(version):
    with pytest.raises(RuntimeError, match="2013 to 2027"):
        ct.com_version(version)


class Collection(list):
    Count = property(len)

    def Item(self, i):
        return self[i]


class Surface:
    Handle, Layer, StyleName, Description, Type = "A1", "0", "Basic", "", 2

    def __init__(self, name, sent):
        self.Name, self.sent = name, sent
        self.Statistics = NS(
            NumberOfPoints=3, MinElevation=1, MaxElevation=3, MeanElevation=2, MinX=0, MinY=0, MaxX=9, MaxY=9,
            Area2d=40.5, Area3d=41, NumberOfTriangles=1, CutVolume=4000.0, FillVolume=9000.0,
            BottomSurface=NS(Name="EG"), TopSurface=NS(Name="FG"),
        )  # fmt: skip

    def AddPointMultiple(self, values):
        self.sent.append(list(values))


class Surfaces(Collection):
    sent: list

    def AddTinSurface(self, data):
        self.append(Surface(data.Name, self.sent))
        return self[-1]

    def AddTinVolumeSurface(self, data):
        self.sent.append((data.BaseSurface.Name, data.ComparisonSurface.Name))
        self.append(Surface(data.Name, self.sent))
        self[-1].Type = 4
        return self[-1]


@pytest.fixture
def civil(monkeypatch):
    monkeypatch.setattr(ct, "_doubles", list)
    surfaces = Surfaces()
    surfaces.sent = []
    profiles = Collection()

    def add_profile(name, kind, style):
        pvis = NS(Add=lambda *a: surfaces.sent.append(a))
        profiles.append(
            NS(
                Name=name,
                Handle="P",
                Type=kind,
                StartingStation=0,
                EndingStation=90,
                ElevationMin=1,
                ElevationMax=2,
                PVIs=pvis,
            )  # fmt: skip
        )
        return profiles[-1]

    profiles.Add = add_profile
    axis = NS(Name="Road", StartingStation=0.0, EndingStation=100.0, Profiles=NS(
        Count=0, Item=profiles.Item, Add=add_profile))  # fmt: skip
    c = object.__new__(ct.Civil)
    c.db = NS(
        Surfaces=surfaces, SurfaceStyles=Collection([NS(Name="Basic")]), Sites=Collection(),
        AlignmentsSiteless=Collection([axis]), LandProfileStyles=Collection([NS(Name="Layout")]),
        PointGroups=Collection(),
    )  # fmt: skip
    c.doc = NS(ActiveLayer=NS(Name="0"))
    c.new = lambda name: NS()
    c.sent = surfaces.sent
    return c


def test_a_surface_is_made_from_points(civil):
    row = ct._do_surface_create(civil, "EG", [[0, 0, 1], [9, 0, 2], [9, 9, 3]])
    assert row["ok"] and row["type"] == "tin" and row["style"] == "Basic"
    assert civil.sent == [[0, 0, 1, 9, 0, 2, 9, 9, 3]]


def test_a_taken_name_is_refused_before_anything_is_made(civil):
    ct._do_surface_create(civil, "EG")
    with pytest.raises(ValueError, match="already in the drawing"):
        ct._do_surface_create(civil, "eg")
    assert civil.db.Surfaces.Count == 1


def test_cut_and_fill_go_from_the_ground_to_the_design(civil):
    ct._do_surface_create(civil, "EG")
    ct._do_surface_create(civil, "FG")
    row = ct._do_volume_surface_create(civil, "VOL", base="EG", comparison="FG")
    assert civil.sent == [("EG", "FG")]
    assert (row["cut"], row["fill"], row["net"]) == (4000.0, 9000.0, 5000.0)
    with pytest.raises(ValueError, match="same surface"):
        ct._do_volume_surface_create(civil, "V2", base="EG", comparison="EG")


def test_data_for_a_volume_surface_or_none_is_refused(civil):
    ct._do_surface_create(civil, "EG")
    with pytest.raises(ValueError, match="give points"):
        ct._do_surface_add_data(civil, "EG")
    civil.db.Surfaces[0].Type = 4
    with pytest.raises(ValueError, match="not a TIN"):
        ct._do_surface_add_data(civil, "EG", points=[[0, 0, 0]])
    assert civil.sent == []


def test_a_design_profile_has_tangent_pvis_in_station_order(civil):
    ct._do_profile_create(civil, "FG", "road", [[90, 2], [0, 1]])
    assert civil.sent == [(0, 1, 1, 0.0, 0.0), (90, 2, 1, 0.0, 0.0)]


def test_the_rounded_end_station_a_tool_reported_is_taken(civil):
    civil.db.AlignmentsSiteless[0].EndingStation = 99.99997
    ct._do_profile_create(civil, "FG", "Road", [[0, 1], [100.0, 2]])
    assert civil.sent[-1] == (99.99997, 2, 1, 0.0, 0.0)


@pytest.mark.parametrize("pvis", [[[0, 1], [500, 2]], [[5, 1], [5, 2]]])
def test_a_wrong_station_is_refused(civil, pvis):
    with pytest.raises(ValueError, match="station"):
        ct._do_profile_create(civil, "FG", "Road", pvis)
    assert civil.sent == []


def test_a_missing_name_says_what_there_is(civil):
    with pytest.raises(ValueError, match="no alignment named 'X'.*Road"):
        civil.alignment("X")


def test_plain_autocad_is_told_apart():
    def refuse(progid):
        raise OSError("Problem in loading application")

    with pytest.raises(RuntimeError, match="need Civil 3D, not plain AutoCAD"):
        ct.Civil(NS(Version="26.0s", GetInterfaceObject=refuse), NS())


def test_another_active_drawing_is_refused():
    active = NS(Database=NS(), FullName="", Name="B.dwg")
    app = NS(Version="26.0s", GetInterfaceObject=lambda progid: NS(ActiveDocument=active))
    with pytest.raises(RuntimeError, match="not the drawing of this session"):
        ct.Civil(app, NS(FullName="", Name="A.dwg"))


def test_a_change_is_one_undo_step_and_one_repaint_and_a_read_is_none(monkeypatch):
    from backends import com_backend

    marks = []
    doc = NS(StartUndoMark=lambda: marks.append("start"), EndUndoMark=lambda: marks.append("end"))
    monkeypatch.setattr(com_backend, "_acad_doc", lambda: doc)
    monkeypatch.setattr(com_backend, "_acad_app", lambda: None)
    monkeypatch.setattr(com_backend, "_regen", lambda: marks.append("repaint"))
    monkeypatch.setattr(ct, "Civil", lambda app, d: "civil")
    ct.on_com_thread(lambda c: {}, undo_step=False)
    assert marks == []

    def fail(c):
        raise ValueError

    with pytest.raises(ValueError):
        ct.on_com_thread(fail, undo_step=True)
    assert marks == ["start", "end", "repaint"]


def _served(backend):
    server = FastMCP("t")
    for spec in ct.TOOLS:
        server.add_tool(ct.as_tool(spec, lambda ctx: backend))
    return server


@pytest.mark.asyncio
async def test_the_tools_carry_their_cost_and_only_their_own_parameters():
    async with Client(_served(None)) as client:
        tools = {t.name: t for t in await client.list_tools()}
    assert len(tools) == len(ct.TOOLS) == 18
    for spec in ct.TOOLS:
        tool = tools[spec.name]
        assert tool.annotations.readOnlyHint is (spec.cost == "read")
        assert set(tool.inputSchema["properties"]) == set(
            list(inspect.signature(spec.run).parameters)[1:]
        )


@pytest.mark.asyncio
async def test_a_call_reaches_the_com_thread_with_its_arguments():
    class Backend:
        name = "com"

        async def _run(self, job):
            return {"ok": True, "tool": job.args[0].__name__, **job.keywords}

    async with Client(_served(Backend())) as client:
        got = await client.call_tool("civil_surface_info", {"name": "EG"})
    assert got.data == {"ok": True, "tool": "_do_surface_info", "undo_step": False, "name": "EG"}


@pytest.mark.asyncio
async def test_a_headless_session_is_told_to_open_civil():
    async with Client(_served(NS(name="ezdxf"))) as client:
        got = await client.call_tool("civil_status", {}, raise_on_error=False)
    assert got.is_error and "needs a running Civil 3D" in got.content[0].text


@pytest.mark.parametrize(
    ("query", "tool"),
    [
        ("إنشاء سطح من نقاط", "civil_surface_create"),
        ("احسب كميات الحفر والردم", "civil_volume_surface_create"),
        ("محور الطريق", "civil_alignment_from_polyline"),
        ("قطاع طولي من السطح", "civil_profile_from_surface"),
        ("ارسم دائرة", "entity_create_circle"),
        ("طباعة اللوحات", "batch_plot"),
    ],
)
def test_arabic_requests_find_them_without_the_plugin(query, tool, monkeypatch):
    import server
    from discovery.aliases import PLUGIN_ALIASES, ToolAliases
    from discovery.transform import CadSearchTransform

    for spec in ct.TOOLS:  # as server.py registers them
        monkeypatch.setitem(PLUGIN_ALIASES, spec.name, ToolAliases(synonyms=spec.synonyms))
    tools = [*server._local_tool_components(), *(ct.as_tool(spec, None) for spec in ct.TOOLS)]
    assert tool in [t.name for t in CadSearchTransform().rank(tools, query).hits]
