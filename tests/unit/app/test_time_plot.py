"""TimePlot's axis ticks: bounded however small, large or broken the range is (it runs on the GUI thread)."""

from pathlib import Path

import pytest
from PyQt5.QtCore import QUrl
from PyQt5.QtQml import QQmlComponent, QQmlEngine

from bench_kit import qml_import_dir

TIME_PLOT = qml_import_dir() / "BenchKit" / "Components" / "TimePlot.qml"


@pytest.fixture
def plot(qapp):
    engine = QQmlEngine()
    engine.addImportPath(str(qml_import_dir()))
    component = QQmlComponent(engine, QUrl.fromLocalFile(str(TIME_PLOT)))
    item = component.create()
    assert item is not None, component.errorString()
    yield item
    item.deleteLater()
    engine.deleteLater()


def ticks(plot, lo, hi, step):
    result = plot.ticks(lo, hi, step)
    return [float(v) for v in (result.toVariant() if hasattr(result, "toVariant") else result)]


def test_ticks_cover_the_range_at_whole_steps(plot):
    assert ticks(plot, -0.3, 2.1, 0.5) == [0.0, 0.5, 1.0, 1.5, 2.0]


@pytest.mark.parametrize("lo, hi, step", [
    (4294967295.0, 4294967295.0 + 1e-6, 1e-9),   # a step too small to change a large 32-bit value
    (0.0, 1e12, 1.0),                            # far more ticks than fit
    (0.0, 10.0, 0.0),                            # deep zoom with minXStep: 0
    (0.0, float("inf"), float("inf")),
    (0.0, 10.0, float("nan")),
])
def test_ticks_stay_bounded(plot, lo, hi, step):
    assert len(ticks(plot, lo, hi, step)) <= plot.property("maxTicks")
