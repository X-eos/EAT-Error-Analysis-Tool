# EAT: Error Analysis Tool

A multi-level error detection tool for a subset of C (*Mini C*), built with
**Flex** and **Bison**, with a **Python/Tkinter** GUI.
Course project for CSE 324 (Compiler Design Lab), Bangladesh University of Business and Technology (BUBT).

![C](https://img.shields.io/badge/C11-analyzer-blue) ![Flex](https://img.shields.io/badge/Flex-lexer-orange) ![Bison](https://img.shields.io/badge/Bison-parser-yellow) ![Python](https://img.shields.io/badge/Python-Tkinter%20GUI-green) ![Tests](https://img.shields.io/badge/tests-19%20passing-brightgreen) ![License](https://img.shields.io/badge/license-MIT-lightgrey)

The analyzer reports every problem in one run, in four categories:

| Category | Kind | Examples |
|---|---|---|
| **Lexical** | error | invalid character `@`, `int 2count;`, `12.3.4`, unterminated string/comment, `'ab'` |
| **Syntax** | error | missing `;`, unbalanced `( )` / `{ }`, `if () {`, `x = 5 + ;`, `else` without `if` |
| **Semantic** | error | undeclared / redeclared variable, `int a = "text";`, `int while = 3;`, `%` on float, `break` outside a loop |
| **Logical** | warning | unused variable, use before initialization, division by zero, `if (x = 5)`, unreachable code, infinite loop, empty body, printf format mismatch |

## Requirements

| Tool | Version |
|---|---|
| GCC (or Clang) | any C11 compiler |
| Flex | 2.6+ |
| Bison | **3.6+** (macOS ships 2.3, so run `brew install bison`) |
| Python | 3.9+ with Tkinter |
| make | GNU make (on Windows use MSYS2 / MinGW) |

## Getting the code

```bash
git clone https://github.com/X-eos/EAT-Error-Analysis-Tool.git
cd EAT-Error-Analysis-Tool
```

## Opening the program (macOS)

Double-click **`EAT.app`** in the project folder. You can drag it to the Dock, but keep the app
itself inside the project folder, because it starts the code next to it.

The first start compiles the analyzer automatically, which takes a few seconds. If something goes wrong,
the details are in `build/launcher.log`.

## Quick start (terminal)

```bash
make            # builds build/eat
make run        # starts the GUI
make test       # runs the regression tests
```

The GUI builds the analyzer automatically on first start if `build/eat` is missing.

### Command line

The analyzer also works on its own:

```bash
./build/eat samples/06_mixed_errors.c
```

```
TYPE      | LINE | MESSAGE
LEXICAL   |    8 | Invalid character '#'
SYNTAX    |    9 | Missing ';' at the end of the statement
SEMANTIC  |   10 | Variable 'count' is not declared
LOGICAL   |   12 | Assignment 'score = 100' used as the condition of 'if'; did you mean '=='?
LOGICAL   |   16 | Division by zero
LOGICAL   |   17 | Variable 'bonus' is used before it is initialized
```

| Option | Effect |
|---|---|
| `-j`, `--json` | JSON output with columns, hints, symbols and tokens (used by the GUI) |
| `-s`, `--symbols` | also print the symbol table |
| `-t`, `--tokens` | also print the token stream |
| `-q`, `--quiet` | no header line and no summary |
| no file or `-` | read from standard input |

Exit status: `0` no errors (warnings allowed), `1` errors found, `2` usage or I/O failure.

## The GUI

- **Code editor** with line numbers, syntax highlighting, auto-indent and undo/redo.
- **Color-coded problem lines**: purple for lexical, red for syntax, orange for semantic and
  yellow for logical. A marker in the gutter and an underline at the exact column show where
  each problem is. Hover a line to see its messages.
- **Live analysis** re-checks the code as you type (it can be switched off).
- **Problems panel**: one summary card per category, and clicking a card shows only that
  category. It also has a search box and a detail card with a plain-language hint for the
  selected problem. Click a problem to jump to it in the editor.
- **Symbols / Tokens / Report** tabs show the symbol table, the token stream from the lexer,
  and the analyzer's terminal report (copy or export it).
- Light and dark themes, sample programs, keyboard shortcuts
  (`⌘/Ctrl+Enter` or `F5` analyze, `F8` next problem, `⌘/Ctrl+F` filter, `⌘/Ctrl+1…4` tabs).

## Project structure

```
EAT-Error-Analysis-Tool/
├── EAT.app                      macOS launcher (double-click to start the GUI)
├── Makefile
├── analyzer/                    C back end (Lex + Yacc)
│   ├── include/                 one header per module
│   └── src/
│       ├── lexer.l              Phase 1: tokens and lexical errors
│       ├── parser.y             Phase 2: grammar, AST building, error recovery
│       ├── syntax.c             plain-language syntax error messages
│       ├── semantic.c           Phase 3: scopes, declarations, type checks
│       ├── logical.c            Phase 4: warnings for suspicious code
│       ├── symtab.c             scoped symbol table
│       ├── ast.c                syntax tree, constant folding, printing
│       ├── diagnostics.c        central store for every problem (dedup + sort)
│       ├── report.c             table and JSON output
│       ├── toklog.c             token stream recorder
│       ├── types.c              data type helpers
│       └── main.c               command-line interface
├── gui/                         Python front end
│   ├── main.py                  entry point
│   └── eat_gui/
│       ├── app.py               main window, wires everything together
│       ├── analyzer.py          runs the C analyzer, parses its JSON
│       ├── models.py            Diagnostic / Symbol / Token / AnalysisResult
│       ├── config.py            paths, names, categories, timings
│       ├── theme.py             palettes (dark/light), fonts, ttk styles
│       ├── samples.py           discovers samples/*.c
│       └── widgets/             editor, highlighter, problems panel, tables,
│                                header, status bar, dialogs, common controls
├── samples/                     demonstration programs (one per category + mixed)
└── tests/
    ├── run_tests.py             golden-output regression tests
    ├── cases/                   extra edge cases
    └── expected/                expected analyzer output
```

### How the analyzer works

```
source ─► lexer.l ─► parser.y ─► AST ─► semantic.c ─► logical.c ─► report.c
           │            │                    │             │
           └────────────┴──── diagnostics.c ◄┴─────────────┘
                                      symtab.c (shared by semantic and logical)
```

1. **Lexer** reports invalid tokens, then still hands the parser a usable token so analysis continues.
2. **Parser** builds the AST. Bison's `error` token recovers at `;`, `{` and `}`.
   A missing `;` is recovered without losing the statement, and missing `}` at the end of
   the file is closed automatically so the rest of the program is still checked.
3. **Semantic** pass walks the AST with a scoped symbol table and assigns a type to every expression.
4. **Logical** pass uses those types and symbols to find likely mistakes (warnings only).
5. Follow-on errors are suppressed: after a lexical error on a line, the parser's resulting
   syntax error on that line is not shown.

## Extending the project

| To add… | Change |
|---|---|
| a new **logical warning** | add a check in `analyzer/src/logical.c` (call `warn(...)`), add a sample line, then run `python3 tests/run_tests.py --update` |
| a new **semantic rule** | add it to `check_expr` / `check_stmt` in `semantic.c` |
| a new **keyword or operator** | add the token in `parser.y`, the pattern in `lexer.l`, and the grammar rule |
| a better **syntax message** | add a case to `syntax_explain()` in `syntax.c` |
| a new **output format** | add a function to `report.c` and an option in `main.c` |
| a new **GUI panel** | create a widget in `gui/eat_gui/widgets/`, register it in `app.py` (`self.pages` and the tab bar) |
| new **colors** | edit the `DARK` / `LIGHT` palettes in `gui/eat_gui/theme.py` |

After changing the analyzer's output, check the new output with `make samples`, then refresh the
golden files with `python3 tests/run_tests.py --update`.

## Limitations

- Only the Mini C subset is supported: `int`, `float`, `char`, `if`/`else`, `while`, `for`,
  `return`, `break`, `continue`, `printf` and `#include`. Pointers, arrays, structures and
  user-defined function calls are reported as unsupported.
- Logical checks are pattern-based. They can warn about correct code or miss some mistakes.
- The tool analyzes code only. It does not generate machine code or run the program.

## License

Released under the [MIT License](LICENSE).

## Author

**Md Sazzad Anam Samin** · CSE, Bangladesh University of Business and Technology (BUBT)

- Website: [mdsazzad.online](https://mdsazzad.online)
- GitHub: [@X-eos](https://github.com/X-eos)
