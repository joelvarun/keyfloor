# keyfloor

Assigns the underlined Alt key in menu labels by exact bipartite matching, and proves the answer is optimal.

## Problem

Every desktop menu item carries an access key: the one underlined character that fires the item when you hold Alt. Inside a menu, no two items may share one, and an item may only use a character that actually appears in its own label. That makes the job a constrained global choice, but nobody treats it that way. It gets done by walking the menu top to bottom and taking whichever letter is still free, which is why shipped software is full of items keyed on a letter buried in the middle of a word.

The greedy walk is not merely untidy, it is wrong in a specific way: it commits to each item before it has seen what the items below it need. Give `Print` the letter `P` and `Properties` is stranded. Nothing in the process notices, because nothing in the process ever looks at the menu as a whole. There is also no way to tell a menu that got a bad assignment from a menu where no good assignment exists, so a developer staring at an awkward key has no idea whether to keep hunting.

Both problems have had an exact answer in the literature for decades. It has just never been pointed at menus.

## What it does

keyfloor models one menu as a bipartite graph: items on one side, the characters that occur in their labels on the other, an edge wherever an item could use a character, weighted by how good that position is (first character of the label, start of a later word, inner consonant, inner vowel, digit). It then solves in two lexicographic stages.

1. **Cardinality.** A maximum matching gives the largest number of items that can be keyed at all. When some cannot be, Koenig's construction extracts a Hall witness: a set of items whose candidate characters are collectively too few. That witness is the answer to "could I have done better" and it is checkable by hand.
2. **Cost.** Among the maximum-cardinality assignments, the Hungarian algorithm minimizes total quality tier. Its dual potentials certify the result: when the dual bound equals the realized cost, the assignment is optimal, and no search over alternatives is needed.

It ships as a library, a CLI with an `audit` mode that lints access keys a project already has, and a benchmark that re-keys every menu Windows ships on the local machine.

## Why it is interesting

The optimality is not a claim in a README, it is an artifact the tool hands back. Two independent certificates come out of every solve: a linear programming dual bound for the cost, and a Hall witness for the items that no assignment can key. The test suite checks both on all 734 corpus menus, and separately checks the solver against brute-force enumeration and against scipy.

The benchmark is also unusually honest about its baseline. Windows keeps its own menus as binary `MENU` and `MENUEX` resources inside System32 DLLs, with the access keys already marked by `&`. Those are real assignments made by real people who shipped a real product, so the corpus provides a human baseline rather than a synthetic one, and the comparison runs on exactly the labels Microsoft used.

The result that matters is not that keyfloor wins. It is that keyfloor lands exactly on the floor: 118 unkeyable items, against a Hall-certified lower bound of 118. There is nothing left on the table.

## Architecture

FigJam board: https://www.figma.com/board/OJsHNsWoOdTZZ9hyvbezUJ

The diagram shows both halves of the project: the solve path from menu labels through the bipartite model to an assignment plus its two certificates, and the corpus path that reads RT_MENU resources out of Windows PE files to feed the benchmark.

```mermaid
graph TD
  A["Menu labels"] --> B["Candidate characters, scored by position"]
  B --> C["Maximum matching"]
  C --> D{"All items matched?"}
  D -->|"No"| E["Hall witness: proof N items cannot be keyed"]
  D -->|"Yes"| F["Hungarian algorithm over tiers"]
  E --> F
  F --> G["Assignment plus dual bound"]
  G --> H{"dual equals cost?"}
  H -->|"Yes"| I["Proven optimal"]
```

## Results

![Before vs After](docs/before_after.png)

The metric is the quality of access keys across 734 distinct sibling menus (4036 items) parsed out of `RT_MENU` resources in `C:\Windows\System32`. Each method re-keys every menu from scratch, from the same labels, so the comparison is like for like.

The baseline that matters is **greedy in menu order**: walk the menu top to bottom, give each item the best character still free. This is what hand assignment does and what the auto-mnemonic helpers in GUI toolkits do, and it is not a straw man, it already prefers first characters and word initials. It simply decides locally.

| Method | No access key | Inner-letter keys | Mean quality tier |
|---|---|---|---|
| Shipped by Windows | 449 | 917 | 0.769 |
| Greedy in menu order | 157 | 636 | 0.516 |
| First letters, then scan | 158 | 563 | 0.453 |
| **keyfloor** | **118** | **482** | **0.429** |

Against the greedy baseline, keyfloor keys 39 more items (157 unkeyed down to 118, a 24.8 percent cut), moves 154 keys off an inner letter and onto a first character or word initial (636 down to 482, a 24.2 percent cut), and lowers mean quality tier 16.8 percent. The whole corpus solves in 110 ms, about 0.15 ms per menu, so this is cheap enough to run on every build.

The second number is the one to read carefully. **118 is not just better, it is the floor.** Hall's theorem certifies that 118 of those 4036 items cannot receive an access key under any assignment whatsoever, and keyfloor leaves exactly 118 unkeyed. The greedy baseline's extra 39 failures were pure avoidable loss.

Two caveats, stated plainly. First, `first letters, then scan` beats keyfloor on first-character keys alone (2837 against 2804) because it optimizes that single tier directly; it pays for it everywhere else, ending with 81 more inner-letter keys and 40 more unkeyed items. keyfloor minimizes the total, and a method that chases one component can win that component. Second, the `shipped by Windows` row also shows 224 duplicate access keys, but some of those are items that are never on screen together (Task Manager's `Ex&pand` and `Colla&pse` share `p` and are mutually exclusive), so treat 224 as an upper bound on real collisions rather than a bug count. The greedy comparison is unaffected: every method sees identical input.

The headline survives dropping degenerate menus. Restricted to menus whose labels are all at least three characters (726 groups, 3966 items), greedy leaves 136 unkeyed against keyfloor's 98 on a floor of 98, with 623 inner-letter keys against 469.

## How to run it

```bash
git clone https://github.com/joelvarun/keyfloor
cd keyfloor
pip install -r requirements.txt
```

Assign keys to a menu (one label per line, or a JSON list):

```bash
python -m keyfloor.cli assign examples/file_menu.txt
```

Lint access keys a project already uses, with `&` markers in place. Exits non-zero when it finds problems, so it drops into CI:

```bash
python -m keyfloor.cli audit examples/taskmgr_process_menu.txt --fix
```

Reproduce the chart and the table above from the local Windows install:

```bash
python generate_chart.py
```

Run the benchmark alone, with Hall witnesses for the menus that cannot be fully keyed:

```bash
python -m keyfloor.cli bench --certificates 3
```

Check the optimality proofs:

```bash
python -m pytest tests/ -q
```

The library is two calls:

```python
from keyfloor import assign, audit

result = assign(["New", "Open", "Options", "Print", "Properties", "Paste", "Exit"])
result.marked        # ['&New', '&Open', 'Option&s', '&Print', 'P&roperties', 'Pas&te', '&Exit']
result.cost          # 6.0
result.dual_bound    # 6.0, equal to cost means proven optimal
result.witness       # None when every item could be keyed
```

The benchmark and the audit of Windows menus need Windows, since they read PE resources through `kernel32`. The solver itself is pure Python with no dependencies and runs anywhere.

## Example outputs

Assigning a dense File menu, where seven of ten labels start with `P` or `O`:

```
$ python -m keyfloor.cli assign examples/file_menu.txt
&New                                             Alt+N      first character
&Open                                            Alt+O      first character
Open &Recent                                     Alt+R      word initial
Option&s                                         Alt+S      inner consonant
&Print                                           Alt+P      first character
Print Pre&view                                   Alt+V      inner consonant
Proper&ties                                      Alt+T      inner consonant
P&aste                                           Alt+A      inner vowel
&Export                                          Alt+E      first character
E&xit                                            Alt+X      inner consonant

cost 12, dual bound 12 (equal means proven optimal)
```

Auditing Task Manager's real process context menu, lifted straight out of `Taskmgr.exe.mui`:

```
$ python -m keyfloor.cli audit examples/taskmgr_process_menu.txt --fix
duplicate Alt+P: Expand, Collapse

1 problem(s). current cost 9, optimal cost 3

suggested assignment:
  &Expand
  &Collapse
  &Switch to
  &Restart
  End &task
  Resource &values
  &Provide feedback
  Efficiency &mode
  &Debug
```

A menu that provably cannot be solved, with the witness that proves it:

```
$ python -m keyfloor.cli bench --certificates 3
...
user32.dll.mui:1 menu//Insert Unicode control character
  2 forced unassigned; 11 items over 9 characters
    LRM
    RLM
    LRE
    RLE
    LRO
    RLO
    ASS
    ISS
    AAFS
    IAFS
    RS
```

That is the real "Insert Unicode control character" menu, the one every Windows text box offers on right click. Those eleven labels draw on nine distinct characters between them, so at least two can never carry an access key no matter who does the assigning. keyfloor keys nine of them and names the other two instead of leaving a developer to wonder, which is the whole difference between a menu that was assigned badly and a menu that cannot be assigned.

