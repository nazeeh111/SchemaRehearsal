# Keepstep

*Repository: SchemaRehearsal. Package and CLI: `schema-rehearsal`.*

**A migration can pass SQLite checks and still erase the rows your app needs.** Keepstep runs the same declared workload on independent before/after copies and reports changed values, types and outcomes. It never applies the migration to the selected source database.

In the worked table rebuild, **both parent IDs remain while three child rows disappear**. Integrity and foreign-key checks still pass. Keepstep's exact relationship observation catches the loss; corrected and unchanged controls retain the children.

<picture><source media="(max-width: 600px)" srcset="docs/presentation/children-mobile.svg"><img src="docs/presentation/children.svg" alt="Actual synthetic child-parent links and the retained migration's cascade-delete mechanism, with CLI outcomes 1/0/0 despite passing SQLite general checks." width="100%"></picture>

[Follow the exact case](docs/presentation/README.md) · [Download its complete replay](https://raw.githubusercontent.com/nazeeh111/SchemaRehearsal/e24fa0f573d9635887d5c0259fb1c32476449f29/docs/presentation/worked-example.zip) · [Open the changed report](docs/presentation/records/old/report.html) · [Run this case without installing](docs/presentation/README.md#run-the-real-comparison)

<img src="docs/presentation/old-report-desktop.png" alt="Recorded Keepstep report: child relationships change from 3 rows to 0 while the two control observations and SQLite checks pass." width="100%">

*Only the declared workload is checked. The example replays retained generated SQL directly on an owned synthetic SQLite fixture, not a deployment or live application. [Original case, generator versions and reporter credit](examples/drizzle-table-rebuild/README.md). [Recorded search example](https://nazeeh111.github.io/SchemaRehearsal/) · [CI semantics](docs/continuous-integration.md).*


**See it in three commands (Python 3.11+, Git; no install):**

```sh
git clone https://github.com/nazeeh111/SchemaRehearsal.git
cd SchemaRehearsal
python3 examples/drizzle-table-rebuild/run.py child-loss-demo
```

The wrapper runs the retained generated migration, a corrected migration and an unchanged control on copies of a synthetic parent and child database. Expected lines:

```text
old       exit 1  child rows 3 -> 0
fixed     exit 0  child rows 3 -> 3
unchanged exit 0  child rows 3 -> 3
All three runs passed integrity and foreign-key checks.
Source database and case input bytes unchanged.
```

The old migration keeps both parent IDs while three child rows disappear. Open `child-loss-demo/old/report.html` to see the report. The declared workload is in [`examples/drizzle-table-rebuild/suite.json`](examples/drizzle-table-rebuild/suite.json). [Run the real comparison](docs/presentation/README.md#run-the-real-comparison).

Built by [Nazeeh Abdul-Hadi](https://nazeeh111.github.io/).

**FTS5 search example (Python 3.11+, Git, SQLite with FTS5; no install):**

```sh
git clone https://github.com/nazeeh111/SchemaRehearsal.git
cd SchemaRehearsal
python3 examples/quickstart.py --fts5 search-demo
```

The wrapper runs a broken migration, a repaired one and an unchanged control on copies of a synthetic articles database. Expected lines:

```text
broken    exit 1  search hits 1 -> 0
repaired  exit 0  search hits 1 -> 1
unchanged exit 0  search hits 1 -> 1
```

The broken migration loses the updated article's search hit. Open `search-demo/broken/report.html` to see the report.

## Try it without installing

Use Python 3.11+, Git and a SQLite build with built-in FTS5. Cloning needs network access; the example then runs locally without installation or a database server.

```sh
git clone https://github.com/nazeeh111/SchemaRehearsal.git
cd SchemaRehearsal
python3 examples/quickstart.py --fts5 search-demo
```

Open `search-demo/broken/report.html`. The wrapper verifies the expected broken, repaired and unchanged synthetic results:

| Migration | Updated article's search hits, before → after | Rehearsal exit |
| --- | --- | --- |
| Broken | 1 → 0 | 1: behavior changed |
| Repaired | 1 → 1 | 0: declared behavior matched |
| Unchanged control | 1 → 1 | 0: declared behavior matched |

The wrapper itself exits 0 when it reproduces those expected results, including the intentionally failing broken case. Choose a new output directory with an existing parent. This demonstrates the included workload, not your application; general integrity checks do not establish FTS5 index/content consistency.

## Diagnose a changed result

With the search demo above, try both diagnostics from this checkout. These
options apply to `check` and `sequence`. The 0.4.0 release predates them.

```sh
PYTHONPATH=src python3 -m schema_rehearsal check \
  --allow-fts5 --check-fts5 search --explain \
  --database search-demo/fixture/articles.sqlite \
  --migration search-demo/fixture/broken.sql \
  --suite search-demo/fixture/suite.json --output search-diagnosis
```

Expect exit **1**. Open `search-diagnosis/report.html`. The edited article
loses its search hit. The first scenario also shows `search` changing from
`ok` to `inconsistent`. The [index check](docs/full-text-search.md#check-the-index-after-each-scenario)
catches this stale entry even if your only query counts articles.

For ordinary SQLite tables, `--explain` works on its own. When row counts
stay the same, the report can still show **Row 2, column 2 changed from
integer to text**. Ordered comparisons use one-based result positions.
For a multiset, the report counts unmatched copies on each side, preserving
duplicates. Values, SQL and parameters stay out of both reports. Positions,
types and counts can still reveal information. [How to interpret each result](docs/design.md#value-free-explanations).

<details>
<summary>Audit and search example details</summary>

Python 3.11 or later and Git are enough. This runs the actual engine from the
source checkout with synthetic data; it needs no package installation, account
or database server. Cloning requires network access; the demo then runs locally.

```sh
git clone https://github.com/nazeeh111/SchemaRehearsal.git
cd SchemaRehearsal
python3 examples/quickstart.py rehearsal-demo
```

Expected output:

```text
broken    exit 1  audit rows 17 -> 0
repaired  exit 0  audit rows 17 -> 17
unchanged exit 0  audit rows 17 -> 17
All three runs passed integrity and foreign-key checks.
Generated source database bytes unchanged.
```

Open `rehearsal-demo/broken/report.html`, then compare
`rehearsal-demo/repaired/report.html`. The wrapper checks all three results and
returns 0 when those expected exits are reproduced. `summary.json` records the
results and generated source database hashes. This is a demonstration, not a
check of your own application. Choose a new directory to run it again.

To run the separate FTS5 search example, use the same no-install path:

```sh
python3 examples/quickstart.py --fts5 search-demo
```

This requires built-in SQLite FTS5. Open `search-demo/broken/report.html`: an
updated article has one search hit before migration and zero after it. The
repaired and unchanged controls each retain the hit. The printed general
integrity checks do not check FTS5 index/content consistency. See the
[search walkthrough](docs/full-text-search.md#compare-against-sqlites-own-checks)
for SQLite's dedicated check and the complete example.

</details>

<a id="install-the-command"></a>
<details>
<summary>Install the command</summary>

The installed command remains `schema-rehearsal`, and Python imports remain
`schema_rehearsal`; existing suites and scripts keep working.

[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776ab)](pyproject.toml) [![SQLite · local copies](https://img.shields.io/badge/SQLite-local_copies-4a36b7)](docs/design.md) [![MIT](https://img.shields.io/badge/license-MIT-555)](LICENSE)

No runtime dependencies, network connection or database server are needed after
installation. First create and activate a virtual environment:

```sh
python3 -m venv .venv
. .venv/bin/activate
```

The [v0.4.0 release](https://github.com/nazeeh111/SchemaRehearsal/releases/tag/v0.4.0) wheel is a historical snapshot. From the directory containing that wheel, install it without network access:

```sh
python -m pip install --no-index --no-deps schema_rehearsal-0.4.0-py3-none-any.whl
```

The current source identifies itself as `0.4.1.dev0`; install it from the cloned checkout above:

```sh
python -m pip install .
```

Check the installed command with `schema-rehearsal --version`.

</details>

<a id="try-a-migration-that-loses-an-audit-trail"></a>
<details>
<summary>Audit-trail example</summary>

```sh
schema-rehearsal example example
schema-rehearsal check --database example/orders.sqlite \
  --migration example/broken.sql --suite example/suite.json --output broken-report
# Exit 1: the payment workflow changes.

schema-rehearsal check --database example/orders.sqlite \
  --migration example/repaired.sql --suite example/suite.json --output repaired-report
# Exit 0: declared behaviors match.
```

Open `broken-report/report.html` in your browser, or read `report.json` in CI. Every output directory must be new; existing files are never replaced. The example command also requires a new directory, with an existing parent. An error can leave a partial new directory for inspection; choose a new path for a retry.

For an application check, preserve all nonzero command exits as failures. The
[CI guide](docs/continuous-integration.md) covers single migrations, ordered
checkpoints and retaining a report after failure.

The original synthetic fixture has 20 accounts and 200 orders. Both migrations keep those rows and pass integrity and foreign-key checks. Paying 17 orders produces 17 audit records before migration, **zero** after the broken migration, and 17 after the repaired one. A second scenario checks an exact constraint failure; a third demonstrates that scenarios start independently. No production database is included.

</details>

<a id="catch-a-regression-that-a-later-migration-repairs"></a>
<details>
<summary>Check an ordered migration sequence</summary>

A final-state check can match while an earlier migration checkpoint breaks a
workflow. `sequence` applies explicitly ordered migrations on a single cumulative
copy and runs the same suite after each committed checkpoint. Every checkpoint
compares with **one frozen starting snapshot**, even if another writer changes
the source during the rehearsal.

```sh
schema-rehearsal sequence --database app.sqlite --suite suite.json \
  --migration 001.sql --migration 002.sql --migration 003.sql \
  --output sequence-report
```

The [runnable sequence example](docs/sequences.md) demonstrates a middle migration
that loses an audit trigger and a final migration that restores it. Checking only
the final state returns `matched`; the sequence returns exit 1, with checkpoint
results `matched → changed → matched` and `first_changed: 2`. Its self-contained
HTML report lets you inspect each checkpoint's witnesses and schema differences.

Changes keep the aggregate result `changed` even after repair. Execution errors
and invalid baselines stop the sequence and mark later checkpoints `not_run`;
their exits 2 or 3 take precedence over a previously observed change. `first_changed`
is the earliest observed difference, not a causal proof. Reports use ordinal
checkpoint numbers and input hashes, omitting migration filenames and SQL.

Up to eight migrations, 1 MiB of combined migration SQL and one shared 30-second
cooperative budget are supported. Each file must end outside a transaction;
transactions cannot span files. Foreign-key enforcement and recursive triggers
are restored after each checkpoint, so a later migration needing foreign keys
disabled must explicitly disable them. The same workloads must be valid against
the starting schema and relevant checkpoints. New application versions,
concurrent deployments and migration-runner bookkeeping are not modeled.

</details>

<a id="keep-search-working-after-a-migration"></a>
<details>
<summary>Search maintenance and FTS5</summary>

The [full-text search walkthrough](docs/full-text-search.md) reproduces this report with synthetic data. Audit, transaction and checkpoint examples are included too.

Built-in SQLite FTS5 support is explicit: use `--allow-fts5` with `check` or
`sequence`. Declared writes exercise index maintenance; read-only `MATCH`
observations compare search behavior. A consistent index can still return
different results after a tokenizer change.

```sh
schema-rehearsal example --fts5 search-example
schema-rehearsal check --allow-fts5 \
  --database search-example/articles.sqlite \
  --migration search-example/broken.sql \
  --suite search-example/suite.json --output search-report
# Exit 1: article rows remain, but an update stops reaching search.
```

The [full-text search walkthrough](docs/full-text-search.md) includes repaired,
tokenizer and checkpoint examples. Add `--check-fts5 search` to run SQLite’s
own index consistency check on each settled copy. General database checks alone
cannot establish that the index follows edits to its content. Other virtual-table
modules remain refused.

</details>

<a id="describe-the-behavior-you-depend-on"></a>
<details>
<summary>Write a workload suite</summary>

The [runnable walkthrough](docs/walkthrough.md) demonstrates how to ignore row
order without missing changed duplicates, then shows how to extend a workload.

A suite is a JSON file. Each named scenario has mutation `steps`, followed by read-only `observations`:

```json
{
  "format": "schema-rehearsal/v1",
  "scenarios": [{
    "name": "Pay an order",
    "steps": [{
      "sql": "UPDATE orders SET status=? WHERE id=?",
      "parameters": ["paid", 1]
    }],
    "observations": [{
      "name": "Audit coverage",
      "sql": "SELECT order_id, new_status FROM audit ORDER BY order_id",
      "order": "ordered"
    }]
  }]
}
```

Each step is one SQL statement; triggers run normally. Bound parameters support null, strings, signed 64-bit integers and finite real numbers. A step can declare `"expect_error": "SQLITE_CONSTRAINT_CHECK"` or another exact SQLite constraint code. If the baseline does not meet that expectation, the baseline is invalid. A different constraint outcome after migration is a behavior change. Other SQLite execution failures are errors, with their raw messages withheld.

Observations compare SQLite value types and values. Integer `1`, real `1.0`, text `"1"`, null and a BLOB are distinct. `ordered` is the default: provide an `ORDER BY` that makes your intended order deterministic. `multiset` ignores row order but preserves duplicate multiplicity. Column count is compared; result-column labels are not. Step result rows are consumed and bounded, but only their success/constraint outcomes are compared; use observations for values you want checked.

The migration file supports multiple statements, quoted semicolons, trigger bodies and explicit transactions. It must finish with no open transaction. Scenario steps run in autocommit mode by default. Add `"transaction": "commit"` to a scenario to commit its steps together, and optionally `"expect_commit_error": "SQLITE_CONSTRAINT_FOREIGNKEY"` to expect an exact commit constraint failure. A failed commit rolls back before observations. If SQLite rolls back implicitly, later steps are `not_run` and commit is `not_attempted`; that baseline is invalid, or a migrated difference is changed. See the [runnable transaction walkthrough](docs/transactions.md).

Scenario SQL cannot control transactions, use savepoints or modify schema. Observations cannot mutate the database. Every scenario starts from fresh copies, not the preceding scenario's result.

</details>

<a id="what-the-result-means"></a>
<details>
<summary>What the result means</summary>

A table rebuild can preserve every row and pass database integrity checks while dropping an audit trigger or breaking search maintenance. Keepstep runs your declared workloads on independent before/after copies and reports what changed. It never applies a migration to your selected source database.

| Exit | Status | Meaning |
| --- | --- | --- |
| 0 | `matched` | All declared behaviors match. |
| 1 | `changed` | At least one step, commit outcome or observation changed. |
| 2 | `error` | Invalid input, unsupported operation, migration failure, limit, or other execution/output error. |
| 3 | `invalid_baseline` | Baseline database checks or a baseline scenario failed. |

Reports keep the engine version, input hashes, copied-snapshot hash, database checks, schema-object changes, scenario outcomes and result shapes. They omit SQL, parameters, raw result cells, database paths, snapshots and raw SQLite errors. **Scenario names, observation names, schema names and row counts remain visible metadata.** Do not put secrets in those names. Hashes are evidence of equality, not anonymization. Retain inputs privately to reproduce a result.

If a changed observation has the same shape on both sides, add
[`--explain`](#diagnose-a-changed-result), find the named query in your
private suite and inspect its ordered results on disposable copies.

This tool tests declared behaviors, not all possible application behavior. It does not generate or apply production migrations, certify migration safety, measure production performance, or model concurrent application writers.

</details>

<a id="boundaries"></a>
<details>
<summary>Input and execution boundaries</summary>

The source opens with SQLite `mode=ro`. SQLite's backup API captures committed WAL data into a private in-memory snapshot; simply copying the main database file would miss it. SQL writes run only on copies. SQLite may create or update coordination sidecars such as `-shm`, and another writer may change the source concurrently. We do not promise that the whole source directory stays byte-for-byte identical. Use a selected database you are permitted to read, and retain your normal backups.

Default limits: 64 MiB per database copy and source sidecar, 1 MiB per input file, 32 scenarios, 64 steps and 16 observations per scenario, 10,000 rows and 2 MiB encoded result data per statement, and a 30-second cooperative execution deadline. Result bounds apply to migration and step results too. Copies coexist, so these are workload bounds, not a hard total process-memory or operating-system sandbox. A single SQLite call or OS operation can delay cooperative interruption.

External attachment, extension loading, virtual tables by default, explicit TEMP objects, file-writing SQL, unsafe pragmas and common time/random functions are blocked. Migrations may set only `foreign_keys`, `defer_foreign_keys` and `user_version`; selected metadata pragmas are readable. Foreign-key enforcement and recursive triggers are enabled for scenarios. Only built-in FTS5 is available with explicit opt-in; your SQLite build must include it. Custom collations/functions, encrypted databases and other virtual-table modules are unsupported. A workload requiring blocked date/time functions needs fixed values supplied as parameters. See [design and tradeoffs](docs/design.md).

</details>

<a id="development"></a>
<details>
<summary>Development and verification</summary>

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
python -m compileall -q src
```

CI is configured to run tests on Linux with Python 3.11 and 3.14, build a wheel and run the installed CLI outside the source tree. See [verification](docs/verification.md) for actual recorded results and remaining limits.

</details>

Original software under the [MIT license](LICENSE). Migration testing is an established technique; this project focuses on a small, local SQLite workflow and explicit behavioral evidence.

### Reduce a long scenario

`minimize` removes steps from one explicitly selected scenario while repeatedly
running the same rehearsal:

```sh
schema-rehearsal minimize --database app.sqlite --migration migration.sql \
  --suite scenarios.json --scenario 'Create order' --observation 'Orders' \
  --output reduced-suite.json --max-trials 100 --seconds 60
schema-rehearsal check --database app.sqlite --migration migration.sql \
  --suite reduced-suite.json --output reduced-check
```

Use `--commit` instead of `--observation` for a changed commit outcome. The
source database is opened read-only by the rehearsal engine; each trial uses
independent before and after copies. The output must not exist. The suite file
contains the selected scenario and its SQL and parameters, so treat it as
sensitive. A value-free JSON summary is printed to standard output.

For observations the reducer compares the exact before and after normalized
result cells in memory, respecting ordered or multiset semantics. It does not
write or hash those cells. Commit witnesses retain the exact before and after
outcome codes. The initial witness is repeated; a changed source snapshot aborts
without publishing a result. SQL using randomness or time can still make later
trials unstable, so recheck the reduced suite and inspect it before sharing.

The search tries contiguous groups of steps first, then narrows to individual
steps. This can remove compensating actions together even when either removal
on its own changes the witness. It can leave other removable groups behind.
`complete` means single-step removals from the final scenario were exhausted;
`inconclusive` means invalid or failed trials occurred, and `budget_exhausted`
means the search stopped early. Both retain the last observed witness and exit
2; `complete` exits 0. The first two rehearsals count toward the trial budget.
Each trial observes the engine's limits; the remaining time is passed to the
engine and is not an operating-system hard timeout.

The completed suite is published as an exclusive atomic file link, so a handled
interruption before publication leaves no output and existing paths are never
replaced. A crash can leave a temporary file beside the output; it cannot leave
a partial file at the requested path. An interruption after publication may
prevent the summary from being printed even though the suite exists.
