"""Tests for the Sparq GUI compilation and execution pipeline."""

from pathlib import Path

from sparq.gui import compile_and_run


ROOT = Path(__file__).resolve().parents[1]


def test_gui_pipeline_runs_marks_example():
    source = (ROOT / "examples" / "marks.spq").read_text(encoding="utf-8")
    snap = compile_and_run(source, "80 75 85", optimize_tac=True, optimize_target=True)
    assert snap.ok is True
    assert snap.output.strip().splitlines() == ["240", "Distinction"]
    assert "INT_LITERAL" in snap.tokens_text
    assert "FunctionDecl" in snap.ast_text
    assert "FUNC grade" in snap.semantic_text
    assert "OPTIMIZED TAC" in snap.tac_text
    assert "instructions=" in snap.target_text


def test_gui_pipeline_reports_compile_error():
    snap = compile_and_run('START { INT x = "bad"; }')
    assert snap.ok is False
    assert "SemanticError" in snap.output
    assert "SemanticError" in snap.status


def test_gui_pipeline_reports_runtime_error():
    snap = compile_and_run("START { SHOW(1 / 0); }", optimize_tac=False, optimize_target=False)
    assert snap.ok is False
    assert "Runtime error" in snap.output
