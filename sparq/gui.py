"""Desktop GUI for editing, compiling, inspecting, and running Sparq programs."""

from __future__ import annotations

from dataclasses import dataclass
import io
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from sparq.errors import LexicalError, SemanticError
from sparq.lexer import Lexer
from sparq.optimization import optimize_program
from sparq.parser import ParseError, Parser, format_ast
from sparq.program_semantic import SemanticAnalyzer
from sparq.tac import format_tac, generate_tac
from sparq.target import format_target
from sparq.target_codegen import CodeGenerationError, generate_target
from sparq.target_optimization import optimize_target_with_report
from sparq.token import TokenType
from sparq.vm import VMRuntimeError, VirtualMachine


EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"


@dataclass(frozen=True)
class PipelineSnapshot:
    """All phase outputs produced by running a Sparq program from the GUI."""

    ok: bool
    status: str
    output: str
    tokens_text: str
    ast_text: str
    semantic_text: str
    tac_text: str
    target_text: str


def _format_tokens(tokens: list) -> str:
    lines: list[str] = []
    for token in tokens:
        if token.type is TokenType.INT_LITERAL and len(token.lexeme) > 80:
            preview = token.lexeme[:24] + "..." + token.lexeme[-24:]
            lexeme_display = f"{preview!r} ({len(token.lexeme)} digits)"
            literal_display = f"<INT from {len(token.lexeme)} source digits>"
        else:
            lexeme_display = repr(token.lexeme)
            literal_display = repr(token.literal)
        lines.append(
            f"{token.line}:{token.column}-{token.end_line}:{token.end_column} "
            f"{token.type.name} {lexeme_display} {literal_display}"
        )
    return "\n".join(lines)


def _format_semantic(analysis) -> str:
    lines = [
        "Semantic analysis succeeded.",
        f"Functions: {len(analysis.signatures)}",
    ]
    for sig in analysis.signatures:
        params = ", ".join(
            f"{ptype.name} {pname}"
            for pname, ptype in zip(sig.parameter_names, sig.parameter_types)
        )
        lines.append(f"  FUNC {sig.name}({params}) -> {sig.return_type.name}")
    lines.append(f"Lexical scopes: {len(analysis.scopes)}")
    for scope in analysis.scopes:
        parent = f"parent={scope.parent_id}" if scope.parent_id is not None else "root"
        lines.append(f"  Scope #{scope.id} ({parent}): {len(scope.symbols)} symbol(s)")
        for sym in scope.symbols:
            size = f"[{sym.array_length}]" if sym.array_length is not None else ""
            lines.append(f"    {sym.name}: {sym.type.name}{size}")
    return "\n".join(lines)


def compile_and_run(
    source: str,
    stdin_text: str = "",
    *,
    optimize_tac: bool = True,
    optimize_target: bool = True,
) -> PipelineSnapshot:
    """Run all compiler phases and the VM, returning formatted results for each tab."""
    tokens_text = ""
    ast_text = ""
    semantic_text = ""
    tac_text = ""
    target_text = ""

    try:
        tokens = Lexer(source).tokenize()
        tokens_text = _format_tokens(tokens)

        program = Parser(tokens).parse()
        ast_text = format_ast(program)

        analysis = SemanticAnalyzer(program).analyze()
        semantic_text = _format_semantic(analysis)

        original_ir = generate_tac(program, analysis)
        if optimize_tac:
            active_ir = optimize_program(original_ir, analysis)
            tac_text = (
                "ORIGINAL TAC\n"
                + format_tac(original_ir)
                + "\n\nOPTIMIZED TAC\n"
                + format_tac(active_ir)
            )
        else:
            active_ir = original_ir
            tac_text = "ORIGINAL TAC\n" + format_tac(original_ir)

        ordinary_target = generate_target(active_ir)
        if optimize_target:
            active_target, report = optimize_target_with_report(ordinary_target)
            stage = report.stages[-1]
        else:
            from sparq.target_optimization import _stage

            active_target = ordinary_target
            stage = _stage("ordinary", active_target)

        target_text = (
            f"instructions={stage.instructions} estimated_cost={stage.estimated_cost}\n\n"
            + format_target(active_target)
        )
    except (LexicalError, ParseError, SemanticError, CodeGenerationError,
            TypeError, ValueError, RecursionError) as exc:
        return PipelineSnapshot(
            ok=False,
            status=f"Compile error: {type(exc).__name__}",
            output=f"{type(exc).__name__}: {exc}",
            tokens_text=tokens_text,
            ast_text=ast_text,
            semantic_text=semantic_text,
            tac_text=tac_text,
            target_text=target_text,
        )

    out_buf = io.StringIO()
    try:
        result = VirtualMachine(
            active_target,
            input_stream=io.StringIO(stdin_text),
            output_stream=out_buf,
        ).run()
        output = out_buf.getvalue()
        if not output:
            output = "(no output)"
        return PipelineSnapshot(
            ok=True,
            status=f"Success | steps={result.steps} | inputs_consumed={result.consumed_fields}",
            output=output,
            tokens_text=tokens_text,
            ast_text=ast_text,
            semantic_text=semantic_text,
            tac_text=tac_text,
            target_text=target_text,
        )
    except VMRuntimeError as exc:
        partial = out_buf.getvalue()
        msg = f"{partial}\nRuntime error: {exc}" if partial else f"Runtime error: {exc}"
        return PipelineSnapshot(
            ok=False,
            status="Runtime error",
            output=msg,
            tokens_text=tokens_text,
            ast_text=ast_text,
            semantic_text=semantic_text,
            tac_text=tac_text,
            target_text=target_text,
        )


PALETTE = {
    "bg": "#181A1F",
    "surface": "#21252B",
    "editor_bg": "#1E222A",
    "gutter_bg": "#1B1E24",
    "gutter_fg": "#636D83",
    "border": "#2C313A",
    "fg": "#E6EDF3",
    "muted": "#9DA5B4",
    "accent": "#3B82F6",
    "accent_hover": "#2563EB",
    "button_bg": "#2B303B",
    "button_hover": "#363C49",
    "select_bg": "#264F78",
    "success": "#3FB950",
    "error": "#F85149",
}


class SparqIDE:
    """Tkinter desktop window for the Sparq compiler and VM."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Sparq Compiler & VM")
        self.root.geometry("1200x760")
        self.root.minsize(880, 560)
        self.root.configure(bg=PALETTE["bg"])

        self.optimize_tac_var = tk.BooleanVar(value=True)
        self.optimize_target_var = tk.BooleanVar(value=True)
        self.example_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Ready — paste Sparq code and press Run (F5)")

        self._configure_styles()
        self._build_ui()
        self._load_initial_example()
        self.root.bind("<F5>", lambda _e: self.run_code())

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure(".", background=PALETTE["bg"], foreground=PALETTE["fg"], font=("Segoe UI", 10))
        style.configure("TFrame", background=PALETTE["bg"])
        style.configure("Surface.TFrame", background=PALETTE["surface"])
        style.configure("TLabel", background=PALETTE["bg"], foreground=PALETTE["muted"], font=("Segoe UI", 9, "bold"))
        style.configure("Surface.TLabel", background=PALETTE["surface"], foreground=PALETTE["fg"], font=("Segoe UI", 10))
        style.configure("Brand.TLabel", background=PALETTE["surface"], foreground=PALETTE["fg"], font=("Segoe UI", 11, "bold"))
        style.configure("BrandSub.TLabel", background=PALETTE["surface"], foreground=PALETTE["muted"], font=("Segoe UI", 9))

        style.configure(
            "TButton",
            background=PALETTE["button_bg"],
            foreground=PALETTE["fg"],
            borderwidth=0,
            focusthickness=0,
            padding=(12, 6),
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "TButton",
            background=[("active", PALETTE["button_hover"]), ("pressed", PALETTE["border"])],
        )

        style.configure(
            "Accent.TButton",
            background=PALETTE["accent"],
            foreground="#FFFFFF",
            borderwidth=0,
            focusthickness=0,
            padding=(16, 6),
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "Accent.TButton",
            background=[("active", PALETTE["accent_hover"]), ("pressed", "#1D4ED8")],
        )

        style.configure(
            "TCheckbutton",
            background=PALETTE["surface"],
            foreground=PALETTE["fg"],
            focuscolor="",
            font=("Segoe UI", 9),
        )
        style.map(
            "TCheckbutton",
            background=[("active", PALETTE["surface"])],
            indicatorcolor=[("selected", PALETTE["accent"]), ("!selected", PALETTE["border"])],
        )

        style.configure(
            "TCombobox",
            fieldbackground=PALETTE["editor_bg"],
            background=PALETTE["button_bg"],
            foreground=PALETTE["fg"],
            arrowcolor=PALETTE["fg"],
            bordercolor=PALETTE["border"],
            lightcolor=PALETTE["border"],
            darkcolor=PALETTE["border"],
            padding=4,
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", PALETTE["editor_bg"])],
            foreground=[("readonly", PALETTE["fg"])],
            selectbackground=[("readonly", PALETTE["editor_bg"])],
            selectforeground=[("readonly", PALETTE["fg"])],
        )
        self.root.option_add("*TCombobox*Listbox.background", PALETTE["surface"])
        self.root.option_add("*TCombobox*Listbox.foreground", PALETTE["fg"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", PALETTE["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")

        style.configure("TPanedwindow", background=PALETTE["bg"])
        style.configure("Sash", sashthickness=5, gripcount=0, background=PALETTE["border"])

        style.configure(
            "TNotebook",
            background=PALETTE["bg"],
            borderwidth=0,
            tabmargins=(0, 0, 0, 0),
        )
        style.configure(
            "TNotebook.Tab",
            background=PALETTE["surface"],
            foreground=PALETTE["muted"],
            padding=(14, 7),
            borderwidth=0,
            font=("Segoe UI", 9, "bold"),
        )
        style.map(
            "TNotebook.Tab",
            background=[("selected", PALETTE["editor_bg"]), ("active", PALETTE["button_bg"])],
            foreground=[("selected", PALETTE["fg"]), ("active", PALETTE["fg"])],
        )

        style.configure(
            "Dark.Vertical.TScrollbar",
            background=PALETTE["button_bg"],
            troughcolor=PALETTE["editor_bg"],
            bordercolor=PALETTE["editor_bg"],
            arrowcolor=PALETTE["muted"],
            relief="flat",
        )
        style.configure(
            "Dark.Horizontal.TScrollbar",
            background=PALETTE["button_bg"],
            troughcolor=PALETTE["editor_bg"],
            bordercolor=PALETTE["editor_bg"],
            arrowcolor=PALETTE["muted"],
            relief="flat",
        )
        style.configure(
            "Status.TLabel",
            background=PALETTE["surface"],
            foreground=PALETTE["muted"],
            font=("Segoe UI", 9),
            padding=(12, 5),
        )

    def _build_ui(self) -> None:
        toolbar = ttk.Frame(self.root, style="Surface.TFrame", padding=(12, 9))
        toolbar.pack(fill=tk.X)

        brand = ttk.Frame(toolbar, style="Surface.TFrame")
        brand.pack(side=tk.LEFT, padx=(0, 18))
        ttk.Label(brand, text="SPARQ", style="Brand.TLabel").pack(side=tk.LEFT)
        ttk.Label(brand, text="  Compiler & VM", style="BrandSub.TLabel").pack(side=tk.LEFT)

        ttk.Label(toolbar, text="Example:", style="Surface.TLabel").pack(side=tk.LEFT, padx=(0, 6))
        examples = sorted(p.name for p in EXAMPLES_DIR.glob("*.spq")) if EXAMPLES_DIR.exists() else []
        self.example_combo = ttk.Combobox(
            toolbar, textvariable=self.example_var, values=examples, state="readonly", width=18
        )
        self.example_combo.pack(side=tk.LEFT, padx=(0, 8))
        self.example_combo.bind("<<ComboboxSelected>>", self._on_example_selected)

        ttk.Button(toolbar, text="Open .spq...", command=self._open_file).pack(side=tk.LEFT, padx=(0, 14))
        ttk.Checkbutton(toolbar, text="Optimize TAC", variable=self.optimize_tac_var).pack(side=tk.LEFT, padx=6)
        ttk.Checkbutton(toolbar, text="Optimize Target", variable=self.optimize_target_var).pack(side=tk.LEFT, padx=6)

        ttk.Button(toolbar, text="Clear", command=self._clear_all).pack(side=tk.RIGHT, padx=(6, 0))
        ttk.Button(toolbar, text="▶  Run (F5)", style="Accent.TButton", command=self.run_code).pack(side=tk.RIGHT, padx=4)

        tk.Frame(self.root, height=1, bg=PALETTE["border"]).pack(fill=tk.X)

        paned = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=12, pady=10)

        left = ttk.Frame(paned)
        paned.add(left, weight=1)

        ttk.Label(left, text="SOURCE CODE (.spq)").pack(anchor=tk.W, pady=(0, 5))
        self.source_text, self.line_numbers = self._make_editor_with_gutter(left)

        ttk.Label(left, text="PROGRAM INPUT (STDIN FOR READ)").pack(anchor=tk.W, pady=(10, 5))
        self.input_text = self._make_text(left, height=4, editable=True, expand=False)

        right = ttk.Frame(paned)
        paned.add(right, weight=1)

        self.notebook = ttk.Notebook(right)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.tabs: dict[str, tk.Text] = {}
        for title in ("Output", "Tokens", "AST", "Semantic", "TAC", "Target"):
            frame = ttk.Frame(self.notebook, padding=(0, 4, 0, 0))
            self.notebook.add(frame, text=f"  {title}  ")
            self.tabs[title] = self._make_text(frame, height=20, editable=False, expand=True)

        tk.Frame(self.root, height=1, bg=PALETTE["border"]).pack(fill=tk.X, side=tk.BOTTOM)
        self.status_label = ttk.Label(self.root, textvariable=self.status_var, style="Status.TLabel", anchor=tk.W)
        self.status_label.pack(fill=tk.X, side=tk.BOTTOM)

    def _make_editor_with_gutter(self, parent: ttk.Frame) -> tuple[tk.Text, tk.Text]:
        container = tk.Frame(
            parent,
            bg=PALETTE["editor_bg"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            highlightcolor=PALETTE["accent"],
        )
        container.pack(fill=tk.BOTH, expand=True)

        gutter = tk.Text(
            container,
            width=4,
            padx=6,
            pady=8,
            bg=PALETTE["gutter_bg"],
            fg=PALETTE["gutter_fg"],
            bd=0,
            highlightthickness=0,
            font=("Consolas", 11),
            state=tk.DISABLED,
            takefocus=0,
            cursor="arrow",
        )
        text = tk.Text(
            container,
            height=22,
            padx=10,
            pady=8,
            wrap=tk.NONE,
            bg=PALETTE["editor_bg"],
            fg=PALETTE["fg"],
            insertbackground=PALETTE["fg"],
            selectbackground=PALETTE["select_bg"],
            selectforeground="#FFFFFF",
            bd=0,
            highlightthickness=0,
            font=("Consolas", 11),
            undo=True,
        )

        def on_yscroll(*args: str) -> None:
            y_scroll.set(*args)
            gutter.yview_moveto(args[0])

        def on_scroll_cmd(*args: str) -> None:
            text.yview(*args)
            gutter.yview(*args)

        y_scroll = ttk.Scrollbar(container, orient=tk.VERTICAL, style="Dark.Vertical.TScrollbar", command=on_scroll_cmd)
        x_scroll = ttk.Scrollbar(container, orient=tk.HORIZONTAL, style="Dark.Horizontal.TScrollbar", command=text.xview)
        text.configure(yscrollcommand=on_yscroll, xscrollcommand=x_scroll.set)

        gutter.grid(row=0, column=0, sticky="ns")
        text.grid(row=0, column=1, sticky="nsew")
        y_scroll.grid(row=0, column=2, sticky="ns")
        x_scroll.grid(row=1, column=0, columnspan=2, sticky="ew")
        container.rowconfigure(0, weight=1)
        container.columnconfigure(1, weight=1)

        text.bind("<KeyRelease>", lambda _e: self._refresh_line_numbers())
        text.bind("<MouseWheel>", lambda _e: self.root.after_idle(self._sync_gutter_scroll))
        return text, gutter

    def _make_text(self, parent: ttk.Frame, *, height: int, editable: bool, expand: bool) -> tk.Text:
        container = tk.Frame(
            parent,
            bg=PALETTE["editor_bg"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
            highlightcolor=PALETTE["accent"] if editable else PALETTE["border"],
        )
        container.pack(fill=tk.BOTH if expand else tk.X, expand=expand)
        text = tk.Text(
            container,
            height=height,
            padx=10,
            pady=8,
            wrap=tk.NONE,
            bg=PALETTE["editor_bg"],
            fg=PALETTE["fg"],
            insertbackground=PALETTE["fg"],
            selectbackground=PALETTE["select_bg"],
            selectforeground="#FFFFFF",
            bd=0,
            highlightthickness=0,
            font=("Consolas", 10 if not editable else 11),
            undo=editable,
        )
        y_scroll = ttk.Scrollbar(container, orient=tk.VERTICAL, style="Dark.Vertical.TScrollbar", command=text.yview)
        x_scroll = ttk.Scrollbar(container, orient=tk.HORIZONTAL, style="Dark.Horizontal.TScrollbar", command=text.xview)
        text.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)
        text.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        container.rowconfigure(0, weight=1)
        container.columnconfigure(0, weight=1)
        if not editable:
            text.configure(state=tk.DISABLED)
        return text

    def _sync_gutter_scroll(self) -> None:
        first, _ = self.source_text.yview()
        self.line_numbers.yview_moveto(first)

    def _refresh_line_numbers(self) -> None:
        line_count = int(self.source_text.index("end-1c").split(".")[0])
        numbers = "\n".join(str(i) for i in range(1, line_count + 1))
        self.line_numbers.configure(state=tk.NORMAL)
        self.line_numbers.delete("1.0", tk.END)
        self.line_numbers.insert("1.0", numbers)
        self.line_numbers.configure(state=tk.DISABLED)
        self._sync_gutter_scroll()

    def _set_readonly_text(self, widget: tk.Text, content: str, *, color: str | None = None) -> None:
        widget.configure(state=tk.NORMAL)
        if color is not None:
            widget.configure(fg=color)
        widget.delete("1.0", tk.END)
        widget.insert("1.0", content)
        widget.configure(state=tk.DISABLED)

    def _load_initial_example(self) -> None:
        default = EXAMPLES_DIR / "marks.spq"
        if default.exists():
            self.example_var.set(default.name)
            self.source_text.insert("1.0", default.read_text(encoding="utf-8"))
            self.input_text.insert("1.0", "80 75 85")
        else:
            self.source_text.insert("1.0", 'START {\n    SHOW("Hello from Sparq!");\n}\n')
        self._refresh_line_numbers()

    def _on_example_selected(self, _event=None) -> None:
        name = self.example_var.get()
        path = EXAMPLES_DIR / name
        if path.exists():
            self.source_text.delete("1.0", tk.END)
            self.source_text.insert("1.0", path.read_text(encoding="utf-8"))
            self._refresh_line_numbers()
            self.input_text.delete("1.0", tk.END)
            if name == "marks.spq":
                self.input_text.insert("1.0", "80 75 85")
            elif name == "optimization.spq":
                self.input_text.insert("1.0", "5")
            self.status_var.set(f"Loaded examples/{name}")
            self.status_label.configure(foreground=PALETTE["muted"])

    def _open_file(self) -> None:
        chosen = filedialog.askopenfilename(
            title="Open Sparq source file",
            filetypes=[("Sparq files", "*.spq"), ("All files", "*.*")],
        )
        if not chosen:
            return
        try:
            content = Path(chosen).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Open file failed", str(exc))
            return
        self.source_text.delete("1.0", tk.END)
        self.source_text.insert("1.0", content)
        self._refresh_line_numbers()
        self.status_var.set(f"Loaded {chosen}")
        self.status_label.configure(foreground=PALETTE["muted"])

    def _clear_all(self) -> None:
        self.source_text.delete("1.0", tk.END)
        self._refresh_line_numbers()
        self.input_text.delete("1.0", tk.END)
        for widget in self.tabs.values():
            self._set_readonly_text(widget, "", color=PALETTE["fg"])
        self.status_var.set("Cleared")
        self.status_label.configure(foreground=PALETTE["muted"])

    def run_code(self) -> None:
        source = self.source_text.get("1.0", tk.END)
        stdin_text = self.input_text.get("1.0", tk.END)
        snap = compile_and_run(
            source,
            stdin_text,
            optimize_tac=self.optimize_tac_var.get(),
            optimize_target=self.optimize_target_var.get(),
        )
        out_color = PALETTE["fg"] if snap.ok else PALETTE["error"]
        self._set_readonly_text(self.tabs["Output"], snap.output, color=out_color)
        self._set_readonly_text(self.tabs["Tokens"], snap.tokens_text)
        self._set_readonly_text(self.tabs["AST"], snap.ast_text)
        self._set_readonly_text(self.tabs["Semantic"], snap.semantic_text)
        self._set_readonly_text(self.tabs["TAC"], snap.tac_text)
        self._set_readonly_text(self.tabs["Target"], snap.target_text)
        self.status_var.set(snap.status)
        self.status_label.configure(foreground=PALETTE["success"] if snap.ok else PALETTE["error"])
        self.notebook.select(0)


def main() -> int:
    root = tk.Tk()
    SparqIDE(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
