# A02 — Online Assessment

Three tasks, Python 3 (standard library only — no install step, no venv, no
network). Everything below runs from this directory.

```
orders.csv              supplied input for Task 1
report.txt              supplied draft report to review
sample_v1.json          supplied v1 sample (3 rows)
sample_v2.json          supplied v2 sample (3 rows)
starter.py              supplied incomplete stub — kept for reference only; superseded by v1.py / v2.py

task1_rules.py          Task 1 domain rules (pure: no file I/O)
task1_orders.py         Task 1 CSV in -> clean.csv / excluded.csv / summary.json
out/                    actual Task 1 output, committed
  clean.csv
  excluded.csv
  summary.json

pricing_rules.py        v1 + v2 pricing rules (pure: no I/O)
pricing_cli.py          shared JSON in/out for both versions
v1.py                   Task 2 entry point
v2.py                   Task 3 entry point
cases_v1.json           my boundary cases for v1 (the supplied sample covers none of them)
cases_v2.json           my boundary cases for v2
results/                actual program output, committed
  sample_v1.json  cases_v1.json  sample_v2.json  cases_v2.json

tests/                  70 automated tests (stdlib unittest)
scripts/crosscheck_sqlite.py   independent Task 1 re-derivation in SQL
```

## How to run

```bash
# Task 1 — regenerate the three artefacts from orders.csv
python3 task1_orders.py orders.csv out
#   -> "20 valid orders, 9672400 VND, 30 excluded rows -> out/"

# Task 2 (v1) — file argument, or stdin when omitted
python3 v1.py sample_v1.json          # supplied sample
python3 v1.py cases_v1.json           # boundary + invalid-input cases
echo '[{"id":"Z","subtotal":960000,"shipping":30000}]' | python3 v1.py

# Task 3 (v2) — same interface, `eligible` added to the input
python3 v2.py sample_v2.json
python3 v2.py cases_v2.json

# Tests
python3 -m unittest discover -s tests -t .      # 70 tests

# Independent cross-check of Task 1 (exits 1 on any disagreement)
python3 scripts/crosscheck_sqlite.py
```

Both programs read a JSON array and print a JSON array. Exit code 2 with a
message on stderr means the *file* was wrong (not valid JSON, or not an array);
an invalid *element* never exits non-zero — it comes back as
`{"id": ..., "error": "INVALID_INPUT"}` and the rest of the array is still
processed.

---

# Task 1 — review and correction of the draft report

## Method

Rows are read in file order with Python's `csv` module (the file has CRLF line
endings, so `open(..., newline='')` matters). Each row is classified by the
brief's precedence — a row is reported under the **first** reason that applies:

```
DUPLICATE -> STATUS -> MISSING_AMOUNT -> NEGATIVE_AMOUNT -> CURRENCY
```

The duplicate check therefore runs on `order_id` alone, before any field is
validated, and the *first* occurrence is the one kept even when that first row is
itself excluded.

`revenue_vnd = amount` for VND, `amount * 24,200` for USD. No floats anywhere: the
conversion is integer multiplication, so totals are exact.

## Results

| | |
|---|---|
| data rows | 50 (header is row 1, so data spans rows 2–51) |
| distinct `order_id` | 45 |
| valid orders | **20** |
| revenue | **9,672,400 VND** |
| excluded rows | 30 |

Exclusions by reason: `STATUS` 22, `DUPLICATE` 5, `MISSING_AMOUNT` 1,
`NEGATIVE_AMOUNT` 1, `CURRENCY` 1.

| customer | revenue_vnd |
|---|---|
| C01 | 1,210,000 |
| C02 | 1,860,000 |
| C03 | 1,870,000 |
| C04 | 1,130,000 |
| C05 | 540,000 |
| C06 | 1,060,000 |
| C07 | 2,002,400 |

The 30 exclusions break down as 22 status, 5 duplicate, and 3 field-level
failures. These five rows are where a careless implementation goes wrong:

| row | order_id | reason | why it is the interesting one |
|---|---|---|---|
| 21 | O012 | MISSING_AMOUNT | empty amount, and it is the **first** copy — row 38 is the duplicate |
| 26 | O006 | DUPLICATE | the first copy (row 23) is a valid 22 USD order |
| 28 | O018 | NEGATIVE_AMOUNT | `-100`, and it is COMPLETED, so the amount decides |
| 41 | O030 | DUPLICATE | the first copy (row 4) is COMPLETED with amount `0`, which is valid |
| 48 | O024 | CURRENCY | `200 EUR`, a clean-looking amount in an unsupported currency |

Two rows are easy to lose to a truthiness bug and must not be: row 4 (`O030`,
amount `0` — legal, revenue 0) is counted, and row 23 (`O006`, 22 USD) becomes
532,400 VND. Keeping the *last* copy of a duplicate instead of the first would
turn row 21 into a DUPLICATE and row 38 into MISSING_AMOUNT — same counts,
different rows.

## What the draft report says, and what is wrong with it

> *"Báo cáo nháp: số dòng = 50; doanh thu = 22,150,144 VND (cộng trực tiếp cột
> amount). Kết luận: khách hàng có doanh thu cao nhất là khách hàng có lợi nhuận
> cao nhất; nên cấp toàn bộ ngân sách ưu đãi cho khách hàng đó."*

Its method — stated in the report itself — is to sum the `amount` column
directly. Reproducing that gives exactly 22,150,144: it is the sum of all 48
non-empty amounts, with no deduplication, no status filter, the `-100` included,
and `22 USD` and `200 EUR` both added as if they were 22 and 200 VND. The figure
is reproducible, which is what makes it diagnosable rather than just wrong.

Errors, in order of consequence:

1. **Revenue is overstated by 129%** (22,150,144 vs 9,672,400 — a factor of 2.29).
   Every later conclusion in the report inherits this.
2. **Currencies are mixed.** `amount` is in VND and USD; a single total requires
   the 24,200 rate. Adding them raw treats 22 USD as 22 VND.
3. **Non-completed orders are counted as revenue.** 22 rows are PENDING,
   CANCELLED or REFUNDED, none of which is revenue.
4. **Duplicates are counted twice**, adding 1,722,400 VND of pure double counting
   (490,000 + 700,000 + 532,400).
5. **Invalid values are counted:** the negative `-100` and the EUR order.
6. **"Highest revenue = highest profit" is not a rule of arithmetic.** Revenue is
   a top line; profit needs costs, and the file contains no cost data at all.
7. **"Give that customer the entire budget" is not justified by the data.** Even
   if revenue were the criterion, the ranking is separated by 132,400 VND — and
   the leader's margin over C03 comes entirely from a single FX-converted row.
   Budget allocation needs margin, retention and the expected uplift of the spend,
   none of which exists here.
8. **The row count is right but mislabelled.** 50 is the number of data rows, not
   the number of orders; there are 45 distinct orders and 20 valid ones.

**Highest-revenue customer:** C07, 2,002,400 VND, ahead of C03 at 1,870,000.

That lead deserves a caveat rather than a conclusion: 532,400 of C07's total is
`O006`, one 22 USD order. At the stated rate it is the fourth-largest single
order in the file, and without it C07 falls to 1,470,000 and C03 takes first
place. On 20 valid orders from 7 customers, "the top customer" is one row deep.

## Can profit and budget allocation be determined?

**No to both**, from this file.

- **Profit** needs cost of goods sold per order, per-order shipping and payment
  fees, the actual discounts granted, refund amounts, and marketing/overhead
  allocation. The file has none of these; it has revenue only. Revenue minus
  nothing is not profit.
- **Budget allocation** needs, in addition to margin: customer lifetime value or
  retention/churn, acquisition cost, and the measured response to past
  promotions (uplift per VND of incentive). None is present, and with 20 orders
  there is no basis for statistically meaningful segmentation either.

Additional data that would make both answerable: unit cost per order (or gross
margin per order), shipping cost actually paid, payment gateway fee rate,
discount/voucher amount per order, refunded amount per order (the current
`REFUNDED` status carries no amount), order and refund timestamps (the file has
**no date column at all**, so no trend, cohort or seasonality analysis is
possible), product category and quantity (to separate price effects from volume),
marketing spend by channel, and — for allocation — historical promotion results
per customer.

## How I cross-checked the result

Four independent checks, all reproducible with the commands above:

1. **Count identity.** 50 rows = 20 clean + 30 excluded; 30 = 22 + 5 + 1 + 1 + 1;
   45 distinct ids = 20 valid + 25 excluded-first-occurrences. Asserted in
   `tests/test_task1_orders.py`.
2. **Amount identity.** Summing every FX-converted amount over the 45
   first-occurrence rows gives 21,492,400 VND; subtracting the amounts on the 23
   excluded first-occurrence rows (11,820,000) leaves exactly 9,672,400. Including
   the 5 duplicate rows as well gives 23,214,800, and 23,214,800 − 9,672,400 =
   13,542,400 = 11,820,000 + 1,722,400 — the two identities agree.
3. **A second implementation, not a second run.** `scripts/crosscheck_sqlite.py`
   loads the CSV into SQLite and re-derives everything in SQL, with dedup via
   `MIN(row)`, an independent reason `CASE`, and integer conversion in the
   database. It prints `MATCH: SQLite re-derivation equals out/summary.json
   exactly` and exits non-zero otherwise. Both implementations produce identical
   summaries, including all seven per-customer figures.
4. **Internal consistency and determinism.** `sum(revenue_by_customer.values())
   == revenue_vnd` is asserted; regenerating the output twice byte-for-byte
   identical is asserted. Three rows (4, 21, 48) were also recomputed by hand.

---

# Task 2 — v1 payment calculation

Implemented exactly as specified, in integer arithmetic:

```
automatic_discount = min(subtotal // 10, 75_000)   if subtotal > 440_000 else 0
voucher_discount   = 0
shipping_charged   = 0                             if subtotal >= 960_000 else shipping
total              = subtotal - automatic_discount - voucher_discount + shipping_charged
```

Valid input: `subtotal` and `shipping` are whole VND amounts in
`[0, 1_000_000_000]`. JSON has a single number type, so an integral value may
arrive written as `500000.0`; that is accepted and treated as the integer 500,000
(exactly one input form, two spellings — `D01` below). Everything else —
`true`/`false`, strings, `null`, fractional decimals (`500000.5`, `30000.5`),
`NaN`/`Infinity`, missing fields, values outside the range — is `INVALID_INPUT`
for that element only. Extra fields are ignored. `id` is echoed verbatim.

### Actual results (`results/cases_v1.json`, shipping 30,000 unless noted)

| id | subtotal | discount | shipping charged | total |
|---|---|---|---|---|
| C01 | 0 | 0 | 30,000 | 30,000 |
| C02 | 439,999 | 0 | 30,000 | 469,999 |
| C03 | 440,000 | 0 | 30,000 | 470,000 |
| C04 | 440,001 | 44,000 | 30,000 | 426,001 |
| C05 | 749,999 | 74,999 | 30,000 | 705,000 |
| C06 | 750,000 | 75,000 | 30,000 | 705,000 |
| C07 | 959,999 | 75,000 | 30,000 | 914,999 |
| C08 | 960,000 | 75,000 | 0 | 885,000 |
| C09 | 1,000,000,000 (ship 1e9) | 75,000 | 0 | 999,925,000 |
| C10 | 500,000 (+ extra field) | 50,000 | 30,000 | 480,000 |
| D01 | 500,000 written as `500000.0` (shipping `30000.0`) | 50,000 | 30,000 | 480,000 |
| B01…B08 | bool / fractional decimal / string / null / negative / too large / fractional shipping / missing shipping | — | — | `INVALID_INPUT` |
| B09 | 960,000 (after eight invalid elements) | 75,000 | 0 | 885,000 |

The supplied `sample_v1.json` tops out at 439,999, so it exercises **no discount
and no free shipping at all**: all three rows come back unchanged apart from the
added fields (`results/sample_v1.json`). The boundary table above is the part
that can actually be wrong, which is why `cases_v1.json` exists.

Two boundaries are worth naming: `440,000` gets no discount (`>` is strict) while
`440,001` gets 44,000; and `749,999` and `750,000` end at the same total (705,000)
because the cap absorbs the difference. `960,000` is the first free-shipping
price (`>=` is inclusive), and shipping is waived on the subtotal *before*
discount, so a heavily discounted large order still ships free.

---

# Task 3 — v2 with `eligible`

### What changed

One thing moved and one thing did not:

| | v1 | v2 |
|---|---|---|
| discount condition and base | `subtotal > 440,000`, 10% of `subtotal` | `eligible > 440,000`, 10% of `eligible` |
| 75,000 cap | on the discount | unchanged, still the single combined cap |
| free shipping | `subtotal >= 960,000` | **unchanged** — still the full `subtotal` |
| payment total | `subtotal - discount - voucher + shipping` | **unchanged** — still starts from the full `subtotal` |
| new input field | — | `eligible`, required, whole number, `0 <= eligible <= subtotal`, else `INVALID_INPUT` (an integral decimal such as `500000.0` is accepted, as in v1) |
| output shape | id, automatic_discount, voucher_discount, shipping, total | identical — `eligible` is input only, per "same JSON interface" |

The code change is a single parameter: `pricing_rules.compute_v2` calls the same
`_automatic_discount()` helper with `eligible` instead of `subtotal`, and keeps
`sub` for the shipping decision and the total. v1 is not copied — a copy is how
the two versions drift apart.

### Actual results (`results/cases_v2.json`)

| id | subtotal | eligible | discount | shipping charged | total |
|---|---|---|---|---|---|
| N01 | 960,000 | 0 | 0 | 0 | 960,000 |
| N02 | 2,000,000 | 300,000 | 0 | 0 | 2,000,000 |
| N03 | 1,200,000 | 750,000 | 75,000 | 0 | 1,125,000 |
| N04 | 1,200,000 | 1,200,000 | 75,000 | 0 | 1,125,000 |
| N05 | 500,000 | 440,000 | 0 | 30,000 | 530,000 |
| N06 | 500,000 | 440,001 | 44,000 | 30,000 | 486,000 |
| D01 | 500,000 as `500000.0` | 500,000 as `500000.0` | 50,000 | 30,000 | 480,000 |
| B01–B07 | eligible above subtotal / missing / null / fractional decimal / bool / string / negative | — | — | `INVALID_INPUT` |
| B08 | 960,000 | 960,000 | 75,000 | 0 | 885,000 |

Rows C01–C09 are the same inputs as in `cases_v1.json` with `eligible = subtotal`
and come back identical to v1 — visible by comparing `results/cases_v1.json` and
`results/cases_v2.json` row for row (ids C01…C09).

N02 is the case that shows the requirement change doing its job: a 2,000,000 VND
order with only 300,000 VND of promoted products gets no discount, while still
shipping free because shipping follows the full subtotal.

### Proof that v1 behaviour is not broken

`tests/test_regression.py` asserts
`compute_v2(s, ship, eligible=s) == compute_v1(s, ship)` over **461,605** pairs:
every subtotal in `range(0, 1,200,001, 13)` plus all fourteen boundary values,
crossed with shipping in `{0, 1, 30,000, 45,000, 1,000,000,000}`. A divergence
fails with the offending pair printed. It also upgrades the supplied
`sample_v1.json` in memory to v2 (`eligible = subtotal`) and asserts the two
output arrays are equal element by element.

---

# Assumptions and limitations

Where the brief left room, this is the reading I took — each is a decision a
reviewer can challenge, so the reasoning is here rather than buried in code.

| Topic | Reading | Why |
|---|---|---|
| Integer written as a decimal (`500000.0`) | accepted, normalised to 500,000 | JSON has one number type, so `500000.0` is a legitimate spelling of the integer 500,000; treating spelling as invalid input would reject data the brief allows. Fractional values (`500000.5`), `NaN` and `Infinity` are still `INVALID_INPUT`. |
| Output `shipping` | the amount actually charged (0 when waived) | the total formula uses "the shipping fee after any waiver"; echoing the pre-waiver fee would make the row's own numbers not add up |
| `eligible` in v2 output | not echoed | "same JSON interface, with `eligible` added to the input" |
| Amount that is not an integer at all (`abc`, `12.5`) | `MISSING_AMOUNT` | the brief's reason list has no "malformed" value; no usable amount exists on the row |
| Element with no `id` / non-string `id` | `{"id": <as given>, "error": "INVALID_INPUT"}` | out of the stated contract; still better to return an identified error than to crash |
| CSV currency case | case-sensitive (`vnd` → `CURRENCY`) | the brief names the two supported codes in upper case; the supplied data is consistent |
| Top-level input not a JSON array | exit 2 with a stderr message | that is a caller error, unlike an invalid element |

Limitations, stated plainly:

- Task 1 answers only what the file can support. Profit, margin and budget
  allocation are declared undeterminable rather than estimated from revenue; the
  file also has no dates, so no time-based analysis is offered.
- The "highest revenue" ranking is fragile by nature (one FX-converted row moves
  first place), and that is said in the answer rather than hidden.
- v2's `eligible` is validated but not used for the 75,000 cap separately — the
  brief says "all conditions and discounts (including the combined cap) use
  `eligible`", so the cap stays a single ceiling on the one discount.
- Tests are stdlib `unittest` and cover rules, boundaries, invalid types and the
  v1↔v2 equivalence; no fuzzing or property-based library is used.
- Amounts arriving as integral decimals (`500000.0`) are normalised to integers, so
  the arithmetic stays exact; fractional decimals, `NaN` and `Infinity` are
  rejected rather than rounded.

# How I used AI

I used an AI assistant (Claude, via Hermes) for all three tasks: to read the
brief, to draft the pipeline and program structure, to write the tests, and to
draft this README. The judgement calls above — the precedence reading, the
duplicate-before-status trap, the decimal reading, the shipping echo — were made
explicitly and are documented so they can be checked rather than assumed. The
decimal policy changed once during review: the first version rejected `500000.0`
outright, and it now normalises integral decimals to integers while still refusing
fractional ones; `D01` in both case files records the accepted form and `B02` /
`B04` the rejected one.

The checks that earned their place while working:

- **The zero-amount row.** The first draft of the classification used
  `if not amount:`, which silently dropped `O030` (amount `0`). The rule test for
  "zero is valid" caught it before it reached the output.
- **The duplicate direction.** Writing the MISSING_AMOUNT/DUPLICATE pair as a test
  (rows 21 and 38) forced the "keep the first occurrence even if it is invalid"
  rule to be explicit instead of accidental.
- **My own arithmetic in the tests.** Three expected values in the v2 and v1
  tables were wrong on first run (a mis-multiplied total, and two rows above the
  free-shipping threshold that I had expected to pay shipping). The implementation
  was right and the tests were wrong — fixed in the tests, which is the right
  direction and is why the tables in this README are copied from the program's
  own output rather than typed from memory.
- **The sample's blind spot.** Checking what `sample_v1.json` actually covers
  showed it contains no discounted order at all, so the boundary cases had to be
  written by hand; the supplied sample would have passed a wrong implementation.

# How I verified the results

- 70 automated tests pass (`python3 -m unittest discover -s tests -t .`): Task 1
  precedence (17 tests), Task 1 end-to-end against the real file (13), v1 rules
  and typing (20), v2 rules and typing (15), and the v1→v2 equivalence regression
  (5).
- Task 1 was re-derived by a separate SQL implementation; both agree exactly, and
  the script exits non-zero when they do not.
- Every table in this README is copied from committed program output
  (`out/`, `results/`), not transcribed by hand.
- The commands in "How to run" were executed in a clean copy of this folder; the
  regenerated `results/` and `out/` files were diffed against the committed ones
  and came back byte-identical.
