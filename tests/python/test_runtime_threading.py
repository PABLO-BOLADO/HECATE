"""Banco de pruebas de hilos: lo que se mide y lo que se declara no medido."""

from __future__ import annotations

import sys

import pytest

from hecate.runtime import threading as modulo
from hecate.runtime.threading import (
    GIL_REASON,
    benchmark_workers,
    detect,
    scaling_law,
)


def test_detect_reports_the_running_interpreter() -> None:
    info = detect()
    expected = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    assert info.version == expected
    assert info.detail


def test_the_gil_state_comes_from_the_interpreter_not_from_the_version() -> None:
    info = detect()
    # La build estándar declara el GIL; si además el intérprete expone la consulta, debe coincidir.
    if info.free_threaded_build:
        assert not info.gil_enabled or "reactivado" in info.detail
    else:
        assert info.gil_enabled


def test_parallelism_is_only_claimed_when_the_gil_is_off() -> None:
    info = detect()
    assert info.can_run_parallel_python == (info.free_threaded_build and not info.gil_enabled)


def test_with_a_gil_the_benchmark_reports_not_measured() -> None:
    info = detect()
    report = benchmark_workers(workers=2, iterations=10_000)
    if info.can_run_parallel_python:
        assert report.measured
        assert report.reason == ""
    else:
        assert not report.measured
        assert report.reason == GIL_REASON
        assert report.threaded_ms != report.threaded_ms  # NaN, no un número inventado
        assert not report.uses_real_threads


def test_the_sequential_baseline_is_always_timed() -> None:
    # Aunque no se pueda medir el paralelismo, el coste secuencial es un dato real y se publica.
    report = benchmark_workers(workers=2, iterations=10_000)
    assert report.sequential_ms > 0.0
    assert report.workers == 2


def test_workers_must_be_positive() -> None:
    with pytest.raises(ValueError):
        benchmark_workers(workers=0)


def test_a_thread_count_reduces_the_scaling_to_one_when_fully_serial() -> None:
    assert scaling_law(8, serial_fraction=1.0) == pytest.approx(1.0)
    assert scaling_law(8, serial_fraction=0.0) == pytest.approx(8.0)
    assert scaling_law(4, serial_fraction=0.5) == pytest.approx(1.6)


def test_scaling_rejects_a_fraction_outside_the_unit_interval() -> None:
    with pytest.raises(ValueError):
        scaling_law(4, serial_fraction=1.5)
    with pytest.raises(ValueError):
        scaling_law(0, serial_fraction=0.5)


def test_la_ruta_paralela_se_ejercita_aunque_el_interprete_tenga_gil(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """La rama de hilos se prueba forzando ``can_run_parallel_python``.

    Sin esto, las líneas que crean y unen los hilos **nunca** se ejecutarían en esta máquina:
    requieren un intérprete sin GIL y el ADR 0010 documenta que no hay build `3.14t` con
    `torch`. No se marca `pragma: no cover`: se ejecuta de verdad, sólo que bajo el GIL, y lo
    que se comprueba es que el informe sale con ``measured=True`` y números finitos.

    El speed-up bajo GIL será próximo a 1 o incluso menor; **no se asevera que sea > 1**, porque
    afirmarlo sería mentir sobre el intérprete.
    """
    real = modulo.detect()

    class SinGil:
        """Informe que declara paralelismo, con el resto de campos reales."""

        can_run_parallel_python = True
        detail = "forzado por el test"
        free_threaded_build = True
        gil_enabled = False
        version = real.version

    monkeypatch.setattr(modulo, "detect", SinGil)

    report = benchmark_workers(workers=2, iterations=2_000)
    assert report.measured is True
    assert report.threaded_ms == report.threaded_ms  # no es NaN
    assert report.sequential_ms > 0.0
    assert report.speedup == pytest.approx(report.sequential_ms / report.threaded_ms)
    assert report.workers == 2


def test_workers_cero_se_rechaza_antes_de_medir() -> None:
    with pytest.raises(ValueError, match="workers"):
        benchmark_workers(workers=0, iterations=10)
