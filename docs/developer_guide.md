# Developer guide

## Architecture in one paragraph

Every formula is an immutable `Node(kind, text, kids, attrs)` tree (`exg/core.py`). Each kind is
declared once in `exg/specs.py` with its ordered slots, a category and a flag that says whether it has
computational meaning. Layout rules (`exg/layout.py`) and exporters (`exg/emit_py.py`,
`exg/emit_markup.py`) dispatch on the kind. The window (`exg/gui/app.py`) only forwards events to
`exg/gui/controller.py`.

## Adding a template

Example: a binomial coefficient `binom(n, k)`.

1. **Declare it** in `exg/specs.py`:

   ```python
   R("binom", ("n", "k"), "functions", "binomial coefficient")
   ```

2. **Lay it out** with a rule (any module imported by the package):

   ```python
   from exg.core import layout_rule
   from exg import layout as LY

   @layout_rule("binom")
   def lay_binom(n, ctx, path):
       top, bot = LY.L(n, ctx, path, 0), LY.L(n, ctx, path, 1)
       stack = LY.stack(top, LY.Box(max(top.w, bot.w), 0, 0), bot, ctx)
       return LY.fence(LY.center_on_axis(stack, ctx), "(", "(", ctx)
   ```

3. **Export it**: add a branch to `PyEmitter.e` (`math.comb(n, k)`, `sp.binomial(n, k)`), to
   `Latex.e` (`\binom{n}{k}`) and to the parser (`\binom` in `Parser.atom`).
4. **Offer it**: add `("C(n,k)", "binom", {})` to a tab in `PALETTES` (`exg/gui/controller.py`).
5. **Test it**: add the kind to `broad()` in `tests/generators.py`; the round-trip and XML tests will
   then cover it automatically.

## Presentational nodes

Kinds registered with `semantic=False` are exported to Python as their first child and produce an
entry in the loss report. Use this for notation without computational meaning.

## Running the checks

```bash
python -m pytest                 # unit, property and interface tests
python paper/verify.py           # numbers of Table 8 and Fig. 9
python paper/figures.py          # figures of the article
```
