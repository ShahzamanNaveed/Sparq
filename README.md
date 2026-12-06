# Sparq

Sparq is a statically typed language built for the CS4031 Compiler Construction project. Its Python compiler translates a Sparq program into three-address code (TAC), generates instructions for a three-register machine, and runs them on a virtual machine.

## Try the marks program

Use Python 3.11 or newer. From the repository root, run the following command. On Windows, you can substitute `py` for `python`.

```sh
python -m sparq.vm examples/marks.spq
```

Enter `80 75 85` and press Enter. If the terminal is still waiting for input, signal end of input with Ctrl+Z then Enter on Windows, or Ctrl+D on Linux/macOS. The program prints

```text
240
Distinction
```

[Read the program](examples/marks.spq). It reads three integer marks (assumed to be out of 100) into an array, totals them with a `REPEAT` loop, and calls `grade`. Totals of 240 or higher earn a distinction, 150–239 earn a pass, and lower totals fail. A `SELECT` statement prints the corresponding message.

## Launch the desktop UI

Open the dark-themed compiler workbench to paste/edit `.spq` code, supply `READ` inputs, and inspect tokens, AST, semantics, TAC, target code, and VM output in one window:

```sh
python -m sparq.gui
```

## Follow the compiler

These commands use a four-line program with no input. The [worked walkthrough](docs/VIVA_WALKTHROUGH.md) connects each listing to the Python functions that produce it.

```sh
python -m sparq.lexer examples/expression.spq
python -m sparq.parser examples/expression.spq
python -m sparq.program_semantic examples/expression.spq
python -m sparq.tac examples/expression.spq --compare
python -m sparq.target_codegen examples/expression.spq --optimize --target-optimize
python -m sparq.vm examples/expression.spq --optimize --target-optimize
```

## Project references

- [Language syntax and grammar](docs/SPARQ_LANGUAGE_SPEC.md)
- [Parsing theory](docs/PARSER_THEORY.md), [full Sparq LL(1) analysis](docs/LL1_ANALYSIS.md), and [LR table demonstrations](docs/LR_DEMONSTRATIONS.md)
- [Semantic analysis](docs/SEMANTIC_ANALYSIS.md) and [attribute evaluation](docs/SDD_SDT_DEMONSTRATIONS.md)
- [TAC generation](docs/INTERMEDIATE_CODE_GENERATION.md) and [worked TAC examples](docs/IR_DEMONSTRATIONS.md)
- [Optimization passes](docs/CODE_OPTIMIZATION.md) and [target machine](docs/TARGET_ARCHITECTURE.md)
- [Course requirement mapping](docs/FINAL_COMPLIANCE_AUDIT.md), [milestone history](docs/MILESTONE_STATUS.md), and [viva study guide (PDF)](docs/SPARQ_VIVA_GUIDE.pdf)

## Run the tests

```sh
python -m pip install -e ".[test]"
python -m pytest -q
```

## Group members and contributions

> Fill in your group's actual names, roll numbers, and individual contributions before submission:

- **Member 1 (`<Name / Roll No>`):** Front-End (Language Specification, Lexer & Parser) — Sparq language design & BNF (`docs/SPARQ_LANGUAGE_SPEC.md`), scanner & tokens (`sparq/token.py`, `sparq/lexer.py`, `sparq/errors.py`), recursive-descent parser & AST (`sparq/ast_nodes.py`, `sparq/parser.py`), parsing theory tools (`tools/ll1_analysis.py`, `tools/operator_precedence.py`, `tools/lr_analysis.py`), and lexer/parser test suites.
- **Member 2 (`<Name / Roll No>`):** Middle-End (Semantic Analysis, SDT & TAC Generation) — Symbol tables, scopes & type rules (`sparq/symbols.py`, `sparq/type_rules.py`, `sparq/semantic.py`, `sparq/statement_semantic.py`, `sparq/function_semantic.py`, `sparq/program_semantic.py`), SDD/SDT/DAG & IR demos (`tools/semantic_demonstrations.py`, `tools/ir_demonstrations.py`), TAC IR, verifier & lowering (`sparq/ir.py`, `sparq/ir_builder.py`, `sparq/ir_verify.py`, `sparq/expression_lowering.py`, `sparq/statement_lowering.py`, `sparq/function_lowering.py`, `sparq/tac.py`), and semantic/TAC test suites.
- **Member 3 (`<Name / Roll No>`):** Back-End & Tooling (Optimization, Target Codegen, VM & UI) — CFG/DAG/constant/dead-code optimization (`sparq/optimization.py`), 3-register target ISA & code generation (`sparq/target.py`, `sparq/target_codegen.py`), machine-dependent target optimization (`sparq/target_optimization.py`), virtual machine (`sparq/vm.py`), desktop workbench UI (`sparq/gui.py`), and optimization/target/VM/integration test suites.

## External tools and academic integrity

- **Runtime & Standard Library:** Python 3.11+ (including `tkinter` for the optional desktop UI in `sparq/gui.py`; no third-party runtime dependencies).
- **Build & Testing Tools:** `setuptools` (packaging) and `pytest` (automated test suite).
- **AI Assistance:** AI coding/learning tools were used for concept clarification, debugging, documentation formatting, and UI/tooling support; the group remains responsible for independently understanding and defending the complete project.

The assignment requires all three group members to participate in the language design, implementation, testing, and documentation; understand the complete project; and defend it in the viva. Plagiarism and sharing complete work between groups are prohibited.
