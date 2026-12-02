#!/usr/bin/env python3
"""Count the code lines of lean-snake, read its other numbers, and print them as LaTeX commands.

Usage: python3 -I sloc.py <path of the lean-snake repository>

The script reads `lean-solution/{src,app,tools,test}` in the repository and writes the LaTeX
text to stdout. If a `.lean` file is in no layer, or if `lean-solution` does not exist, the
script prints a message to stderr and exits with status 1. It prints nothing to stdout then.

A code line is a line that is not blank and is not in a comment (`--` line comment, `/- -/`
block comment, `/-- -/` doc comment, `/-! -/` module comment).

Each code line belongs to the top-level block that contains it. A block starts at a line in
column 0 that starts with a keyword. The kinds of block:

* impl:  def, abbrev, structure, inductive, instance, deriving (part of the inductive before it)
* proof: theorem, lemma
* test:  example, #guard, #eval, #print, #check
* frame: import, namespace, end, open, variable, section

Impl: the impl lines and the frame lines. Proof: the proof lines. In `src/Sw/CompilerCorrect.lean`,
`src/Sw/CoreLangLemmas.lean`, `src/Main.lean`, `app/SnakeCorrect.lean`, and `app/PongCorrect.lean`,
each line (defs and frame lines too) is Proof, because only the proof uses them. Test: the test lines of a file under `src/`, `app/`, or
`tools/`, and each code line of a file in `test/`. Thms: the number of theorems and lemmas.
Lines: the sum of Impl, Proof, and Test.

`test/HwTest.lean` is split by the circuit that each example uses. `test/Bench.lean` is split by
its namespaces. A file name with `#part` counts only the lines of that part. The frame lines
of `test/HwTest.lean` go to Gates.

A group is the sum of the numbers over its layers. `Hardware` is the instruction set, the machine
model, the circuits, and the Verilog tools. `Software` is the assembler, the core language, the
compiler, the end-to-end theorem, and the front end. The two groups together are the rows of the
stack figure. `Stack` is each layer that is not a game: the two groups, the board program, and
the test harness. `Games` is the two games, their rules, their proofs, the
library, and the lemmas about the core language that the two game proofs share. The groups `Fig...`
are the rows of the stack figure (figures/stack.drawio.svg) that have more than one layer.

The script also writes these numbers:

* Gates: each `example : (f ...).gateCount = n` in `test/HwTest.lean` gives `\\Gates<F>` = n.
  `lake test` checks each example, thus the number in the text is correct.
* RomWords: the line `ROM words: n` in `test/Measure.lean`. A `#guard_msgs` checks it.
* RomWordsPong: the number of lines of the listing `build/games/pong.lst`, which `make computer`
  writes. No test checks it.
* LangLinesSnake, LangLinesPong: the code lines of the program text in `def game` of
  `app/Snake.lean` and of `app/Pong.lean`, without blank lines and `//` comments.
* SnakeProof, PongProof: the code lines of each part of `app/SnakeCorrect.lean` and of
  `app/PongCorrect.lean` (see `PROOF_PARTS`).
* Fpga: the results of `make computer` in `lean-solution`, from `build/games/board.nextpnr.log`
  and `build/games/board.yosys.log`. The computer is the same for each game: only the ROM words
  are different. If the logs do not exist, the script exits with status 1. The script does not
  run `make computer`. If the code changes, run `make computer` before the script.
"""
import re
import subprocess
import sys
from pathlib import Path

ROOT = None  # the directory `lean-solution`, set in `main`

# (key, name, files with Impl and Proof, files with Test only)
LAYERS = [
    ("Circuit", "Circuit", ["src/Hw/Circuit.lean"], []),
    ("Gates", "Gates", ["src/Hw/Gates.lean"], ["test/HwTest.lean#Gates"]),
    ("Bus", "Bus", ["src/Hw/Bus.lean"], []),
    ("Adder", "Adder", ["src/Hw/Adder.lean"], ["test/HwTest.lean#Adder"]),
    ("Alu", "ALU", ["src/Hw/Select.lean", "src/Hw/Alu.lean"], ["test/HwTest.lean#ALU"]),
    ("Isa", "ISA", ["src/Isa.lean", "src/IsaPorts.lean"], ["test/IsaTest.lean"]),
    ("Cycle", "Machine model", ["src/Hw/Cycle.lean"], []),
    ("Cpu", "CPU circuit", ["src/Hw/Cpu.lean"], ["test/HwTest.lean#CPU"]),
    ("Computer", "Computer circuit", ["src/Hw/Computer.lean"], ["test/HwTest.lean#Computer"]),
    ("Verilog", "Verilog tools",
     ["tools/Verilog/Printer.lean", "tools/Verilog/Modules.lean",
      "tools/Verilog/Machine.lean", "tools/Verilog/Board.lean"],
     ["test/Bench.lean#bench"]),
    ("Asm", "Assembler", ["src/Sw/Asm.lean"], ["test/AsmTest.lean"]),
    ("Demo", "Board program", ["app/Demo.lean"], ["test/DemoTest.lean", "test/Bench.lean#demo"]),
    ("CoreLang", "Core language", ["src/Sw/CoreLang.lean", "src/Sw/CoreLangPrint.lean"], []),
    ("CoreLemmas", "Core language lemmas", ["src/Sw/CoreLangLemmas.lean"], []),
    ("Compiler", "Compiler", ["src/Sw/Compiler.lean", "src/Sw/CompilerCorrect.lean"],
     ["test/CompilerTest.lean"]),
    ("Main", "End-to-end theorem", ["src/Main.lean"], []),
    ("FrontEnd", "Front end", ["src/Sw/Lang.lean", "src/Sw/LangParser.lean"],
     ["test/LangTest.lean"]),
    ("Library", "Library", ["app/Library.lean"], []),
    ("Snake", "Snake", ["app/Snake.lean"],
     ["test/SnakeTest.lean", "test/Measure.lean", "test/Bench.lean#snake"]),
    ("SnakeSpec", "Snake rules", ["app/SnakeSpec.lean"], []),
    ("SnakeCorrect", "Snake proof", ["app/SnakeCorrect.lean"], []),
    ("Pong", "Pong", ["app/Pong.lean"], []),
    ("PongSpec", "Pong rules", ["app/PongSpec.lean"], []),
    ("PongCorrect", "Pong proof", ["app/PongCorrect.lean"], []),
    ("Harness", "Test harness", [], ["test/Harness.lean"]),
    ("Emit", "emit", ["tools/Emit.lean"], []),
]

# The hardware side of docs/plan.md.
HARDWARE = ["Circuit", "Gates", "Bus", "Adder", "Alu", "Isa", "Cycle", "Cpu", "Computer",
            "Verilog", "Emit"]

# The software side without the games. Demo and Harness are test support, thus they are in
# neither group.
SOFTWARE = ["Asm", "CoreLang", "Compiler", "Main", "FrontEnd"]

# (key, keys of its layers, text of its comment line); None means all layers
GROUPS = [("Hardware", HARDWARE, ", ".join(HARDWARE)),
          ("Software", SOFTWARE, ", ".join(SOFTWARE)), ("Total", None, "all layers")]
GAME = ["Snake", "Library", "SnakeSpec", "SnakeCorrect"]
# Games: the two games, and the lemmas about the core language that only the game proofs use.
GAMES = GAME + ["CoreLemmas", "Pong", "PongSpec", "PongCorrect"]
# Stack: the hardware and the software without the games.
STACK = [key for key, *_ in LAYERS if key not in GAMES]
GROUPS += [("Stack", STACK, ", ".join(STACK)), ("Games", GAMES, ", ".join(GAMES))]
# The rows of the stack figure with more than one layer. Demo and Harness are in no row.
GROUPS += [(f"Fig{key}", keys, ", ".join(keys)) for key, keys in [
    ("Game", GAME),
    ("Compiler", ["Compiler", "Asm", "Main"]),
    ("Circuit", ["Circuit", "Gates", "Bus", "Adder", "Alu", "Cpu", "Computer"]),
    ("Verilog", ["Verilog", "Emit"]),
]]

KIND = {
    "def": "impl", "abbrev": "impl", "structure": "impl", "inductive": "impl",
    "instance": "impl", "theorem": "proof", "lemma": "proof", "example": "test",
    "#guard": "test", "#eval": "test", "#print": "test", "#check": "test",
    "#guard_msgs": "test", "import": "frame", "namespace": "frame", "end": "frame",
    "open": "frame", "variable": "frame", "section": "frame",
}
START = re.compile(r"^(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+|noncomputable\s+)*"
                   r"(def|abbrev|structure|inductive|instance|theorem|lemma|example|#guard_msgs|"
                   r"#guard|#eval|#print|#check|import|namespace|end|open|variable|section)\b"
                   r"\s*([^\s:({\[]*)")

HW_RULES = [("Computer", r"\bcomputer\b"), ("CPU", r"\bcpu\b"), ("ALU", r"\b(alu|select)\b"),
            ("Adder", r"\b(adder|fullAdder)\b")]


def code_lines(text):
    """Yield (line number, line) for each code line, with the comments removed."""
    depth = 0
    for no, line in enumerate(text.splitlines(), 1):
        out = []
        i = 0
        in_str = False
        while i < len(line):
            two = line[i:i + 2]
            if depth > 0:
                if two == "/-":
                    depth += 1
                    i += 2
                elif two == "-/":
                    depth -= 1
                    i += 2
                else:
                    i += 1
                continue
            ch = line[i]
            if in_str:
                out.append(ch)
                if ch == "\\":
                    out.append(line[i + 1:i + 2])
                    i += 2
                    continue
                if ch == '"':
                    in_str = False
                i += 1
                continue
            if ch == '"':
                in_str = True
                out.append(ch)
                i += 1
            elif two == "--":
                break
            elif two == "/-":
                depth += 1
                i += 2
            else:
                out.append(ch)
                i += 1
        s = "".join(out)
        if s.strip():
            yield no, s


def blocks(text):
    """Classify each code line by its block. Return a list of (kind, keyword, name, lines)."""
    result = []
    cur = None
    for no, s in code_lines(text):
        m = START.match(s)
        if m and not s.startswith(" "):
            kw, name = m.group(1), m.group(2)
            cur = [KIND[kw], kw, name, []]
            result.append(cur)
        elif cur is None:
            cur = ["frame", "?", "", []]
            result.append(cur)
        cur[3].append(no)
    return result


def hw_part(text):
    """Map each code line of HwTest to a layer name by the first rule that its block matches."""
    result = {}
    for kind, kw, name, lines in blocks(text):
        if kind == "frame":
            for no in lines:
                result[no] = "Gates"
            continue
        src = text.splitlines()
        body = "\n".join(src[no - 1] for no in lines)
        layer = "Gates"
        for lay, pat in HW_RULES:
            if re.search(pat, body):
                layer = lay
                break
        for no in lines:
            result[no] = layer
    return result


def bench_part(text):
    """Bench.lean: the namespaces Demo and Snake go to their layers, the rest to Verilog tools."""
    result, cur = {}, "bench"
    for no, line in enumerate(text.splitlines(), 1):
        if line.startswith("namespace Demo"):
            cur = "demo"
        elif line.startswith("namespace Snake"):
            cur = "snake"
        result[no] = cur
        if line.startswith("end Demo") or line.startswith("end Snake"):
            cur = "bench"
    return result


def measure(path, only=None):
    """Return (impl, proof, test, thms) for a file under src/app/tools, or Test for test/."""
    text = (ROOT / path).read_text()
    is_test = path.startswith("test/")
    cnt = {"impl": 0, "proof": 0, "test": 0}
    thms = 0
    if is_test:
        part = (hw_part(text) if path.endswith("HwTest.lean") else
                bench_part(text) if path.endswith("Bench.lean") else None)
        for no, _ in code_lines(text):
            if only is None or (part is not None and part[no] == only):
                cnt["test"] += 1
        return cnt["impl"], cnt["proof"], cnt["test"], 0
    correct = path.endswith(("Sw/CompilerCorrect.lean", "Sw/CoreLangLemmas.lean", "src/Main.lean",
                             "app/SnakeCorrect.lean", "app/PongCorrect.lean"))
    for kind, kw, name, lines in blocks(text):
        if correct:
            cnt["proof"] += len(lines)
        elif kind == "frame":
            cnt["impl"] += len(lines)
        else:
            cnt[kind] += len(lines)
        if kw in ("theorem", "lemma"):
            thms += 1
    return cnt["impl"], cnt["proof"], cnt["test"], thms


def find(text, pat, what, last=False):
    """Return the first (or the last) group 1 of `pat` in `text`. Exit if `pat` has no match."""
    ms = re.findall(pat, text)
    if not ms:
        sys.exit(f"sloc.py: no {what}")
    return ms[-1] if last else ms[0]


def gates():
    """Return {circuit: NAND gates} from the gate-count examples of `test/HwTest.lean`."""
    text = (ROOT / "test/HwTest.lean").read_text()
    result = {}
    # The body of an example does not go into the next example.
    for name, n in re.findall(r"example\s*:\s*\((\w+)\b(?:(?!example).)*?\)\.gateCount\s*=\s*(\d+)",
                              text, re.S):
        if name in result:
            sys.exit(f"sloc.py: two gate counts of {name}")
        result[name] = int(n)
    return result


def lang_lines(path, name):
    """Count the code lines of the program text in the string of `def name` in `path`."""
    text = (ROOT / path).read_text()
    m = re.search(rf'^def {name}\b[^\n]*?s!"(.*?)^"', text, re.S | re.M)
    if not m:
        sys.exit(f"sloc.py: no program text `def {name}` in {path}")
    return sum(1 for line in m.group(1).splitlines()
               if line.strip() and not line.strip().startswith("//"))


# The parts of the proof of a game. Each part has the sections (`/-! ## title`) of
# `app/SnakeCorrect.lean` or `app/PongCorrect.lean` whose titles start with one of its prefixes.
PROOF_PARTS = [
    ("Statement", ["The statement", "The claim"]),
    ("Logic", ["The kernel", "Calls and frames"]),
    ("Names", ["The core term", "The names", "Cells and addresses", "Words"]),
    ("Grid", ["The invariant", "The three steps of the grid"]),
    ("Procs", ["The procedure"]),
]


def proof_parts(path):
    """Count the code lines of each part of the proof of a game. The lines before the first
    section go to the first part. If a section is in no part, exit."""
    text = (ROOT / path).read_text()
    part = {}
    cur = PROOF_PARTS[0][0]
    for no, line in enumerate(text.splitlines(), 1):
        m = re.match(r"/-! ##+ (.*?)\s*(-/)?$", line)
        if m:
            title = m.group(1)
            cur = next((key for key, prefixes in PROOF_PARTS
                        if any(title.startswith(p) for p in prefixes)), None)
            if cur is None:
                sys.exit(f"sloc.py: the section '{title}' of {path} is in no part")
        part[no] = cur
    result = {key: 0 for key, _ in PROOF_PARTS}
    for no, _ in code_lines(text):
        result[part[no]] += 1
    return result


def fpga():
    """Return the results of `make computer`: the place-and-route log and the synthesis log."""
    logs = [ROOT / "build/games/board.nextpnr.log", ROOT / "build/games/board.yosys.log"]
    for p in logs:
        if not p.is_file():
            sys.exit(f"sloc.py: {p} does not exist. Run `make computer` in lean-solution.")
    pnr, ys = (p.read_text() for p in logs)
    # The last statistics of yosys are the statistics of the full design.
    stat = ys[ys.rindex("Count including submodules"):]
    return {
        "Cells": find(pnr, r"ICESTORM_LC:\s+(\d+)/", "logic cells"),
        "Rams": find(pnr, r"ICESTORM_RAM:\s+(\d+)/", "block RAMs"),
        "Pins": find(pnr, r"SB_IO:\s+(\d+)/", "pins"),
        # The last frequency is the frequency after the routes.
        "MHz": find(pnr, r"Max frequency for clock\s+'clk': ([\d.]+) MHz", "frequency", last=True),
        "Luts": find(stat, r"(\d+)\s+SB_LUT4\b", "LUTs"),
        "Carries": find(stat, r"(\d+)\s+SB_CARRY\b", "carry cells"),
        "FlipFlops": sum(int(n) for n in re.findall(r"(\d+)\s+SB_DFF\w*", stat)),
    }


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def main():
    global ROOT
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -I sloc.py <path of the lean-snake repository>")
    repo = Path(sys.argv[1])
    ROOT = repo / "lean-solution"
    if not ROOT.is_dir():
        sys.exit(f"sloc.py: {ROOT} does not exist")
    layers = {}
    seen = set()
    for key, name, files, tests in LAYERS:
        row = [0, 0, 0, 0]
        for f in files + tests:
            p, _, only = f.partition("#")
            seen.add(p)
            row = [a + b for a, b in zip(row, measure(p, only or None))]
        layers[key] = row
    rest = sorted(str(q.relative_to(ROOT)) for d in ("src", "app", "tools", "test")
                  for q in (ROOT / d).rglob("*.lean") if str(q.relative_to(ROOT)) not in seen)
    if rest:
        sys.exit("sloc.py: files in no layer: " + ", ".join(rest))
    commit = git(repo, "rev-parse", "--short", "HEAD")
    if git(repo, "status", "--porcelain", "--", "lean-solution"):
        commit += "-dirty"

    def fmt(v):
        if isinstance(v, int):
            return f"{v:,}"
        if isinstance(v, str) and v.isdigit():
            return f"{int(v):,}"
        return v

    def commands(key, row):
        return [f"\\newcommand{{\\Sloc{key}{col}}}{{{fmt(v)}\\xspace}}"
                for col, v in zip(("Impl", "Proof", "Test", "Thms", "Lines"), row + [sum(row[:3])])]

    out = ["% Code lines of lean-snake. sloc.py writes this file. Do not edit it.",
           "% Rules: see sloc.py.",
           f"\\newcommand{{\\SlocCommit}}{{{commit}\\xspace}}"]
    for key, name, files, tests in LAYERS:
        out.append(f"% {name}: " + ", ".join(files + tests))
        out += commands(key, layers[key])
    for key, keys, text in GROUPS:
        out.append(f"% {key}: {text}")
        out += commands(key, [sum(layers[k][i] for k in keys or layers) for i in range(4)])
    out.append("% NAND gates: the gate-count examples of test/HwTest.lean")
    # A LaTeX command name has letters only: `and2` gives `\GatesAndTwo`.
    digits = "Zero One Two Three Four Five Six Seven Eight Nine".split()
    out += [f"\\newcommand{{\\Gates{re.sub(r'[0-9]', lambda d: digits[int(d.group())], k[0].upper() + k[1:])}}}{{{fmt(v)}\\xspace}}"
            for k, v in gates().items()]
    rom = find((ROOT / "test/Measure.lean").read_text(), r"ROM words: (\d+)", "ROM words")
    out.append("% ROM words of Snake: test/Measure.lean")
    out.append(f"\\newcommand{{\\RomWords}}{{{fmt(rom)}\\xspace}}")
    lst = ROOT / "build/games/pong.lst"
    if not lst.is_file():
        sys.exit(f"sloc.py: {lst} does not exist. Run `make computer` in lean-solution.")
    out.append("% ROM words of Pong: the lines of build/games/pong.lst")
    out.append(f"\\newcommand{{\\RomWordsPong}}"
               f"{{{fmt(sum(1 for line in lst.read_text().splitlines() if line.strip()))}\\xspace}}")
    for game in ("Snake", "Pong"):
        out.append(f"% Code lines of the program text of {game}: app/{game}.lean, def game")
        out.append(f"\\newcommand{{\\LangLines{game}}}"
                   f"{{{fmt(lang_lines(f'app/{game}.lean', 'game'))}\\xspace}}")
        out.append(f"% The parts of the {game} proof: app/{game}Correct.lean, by sections")
        out += [f"\\newcommand{{\\{game}Proof{k}}}{{{fmt(v)}\\xspace}}"
                for k, v in proof_parts(f"app/{game}Correct.lean").items()]
    out.append("% The results of `make computer`: build/games/board.nextpnr.log, board.yosys.log")
    out += [f"\\newcommand{{\\Fpga{k}}}{{{fmt(v)}\\xspace}}" for k, v in fpga().items()]
    print("\n".join(out))


if __name__ == "__main__":
    main()
