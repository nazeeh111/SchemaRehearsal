# Design and tradeoffs

The user supplies one ordinary SQLite database, one migration and one deterministic scenario suite. The result shows whether those scenarios behave differently without applying SQL writes to the selected database or exposing its result cells in reports.

## Execution

1. Validate bounded suite input and reserve an exclusive output directory before database execution.
2. Open the database read-only and copy it using SQLite's backup API. Its progress callback bounds pages and time, including busy retries. Ordinary file copying is not used because committed state can reside in a write-ahead log.
3. Run integrity and foreign-key checks on the snapshot, then hash its serialized copied state. The hash is of this normalized snapshot, not the live main file or WAL bytes.
4. Migrate a second copy. A quote/comment-aware scan skips irrelevant semicolons and uses SQLite's `complete_statement` to recognize complete trigger bodies. The scan checks its deadline. Explicit migration transactions are supported and must close. Check migrated integrity and foreign keys; record schema-object differences as context.
5. Make fresh baseline/migrated copies for every scenario. Compare mutation outcomes using exact SQLite constraint codes. Optional `transaction: "commit"` runs steps in one engine-controlled transaction and compares commit outcomes too. Roll back a failed commit before observations. If SQLite ends a transaction implicitly, skip remaining steps and record `not_run` and commit `not_attempted`. Compare observation values as typed tuples, ordered by default or counted as a multiset. Original values exist only in memory during comparison.
6. Write JSON and HTML-escaped static HTML. No snapshots, result cells, bound values, SQL or raw exception messages are written to reports. Schema and user-selected descriptive names are retained.

A schema diff is context rather than a pass/fail gate: a useful migration changes schema. Explicit workloads distinguish intended structural changes from lost side effects. A passing workload does not establish correctness outside that workload.

## Restrictions

The SQLite authorizer denies ATTACH/DETACH, virtual tables by default, explicit TEMP objects, dangerous pragmas and external file/extension functions. VACUUM INTO requires an attachment and is rejected. Scenario mutations permit DML, not DDL or transaction control; observations permit reads only. Independent copies avoid relying on rollback to erase every possible scenario effect.

Scenario steps default to autocommit mode, so each successful statement commits individually. `transaction: "commit"` starts and commits one transaction with fixed engine SQL outside the user-SQL authorizer. User-supplied transaction control remains denied. Exact `expect_commit_error` constraint expectations are legal only in commit mode. Unexpected baseline step or commit outcomes invalidate the baseline; migrated differences change the result. Cleanup clears deadline handlers before rollback so pending rows cannot reach observations. Nested transactions and savepoints are unsupported.

Foreign keys and recursive triggers are enabled for all scenario connections. A migration can temporarily alter foreign-key behavior, but final checks still run and scenario settings are restored. Applications intentionally using different settings are outside this version's contract. Common time/random functions are denied to reduce misleading comparisons; deterministic ordering and suitable scenarios remain the author's responsibility.

The progress deadline and backup callback bound cooperative execution. Page quotas bound each main database copy; explicit TEMP objects are denied so they cannot bypass that quota. Internal SQLite sorting uses memory. Row and encoded-byte quotas bound returned values. These do not sandbox a malicious SQLite engine or impose a hard total resident-memory ceiling. The CLI executes no Python supplied by users or shell commands and loads no SQLite extensions.

## Privacy and recovery

Raw SQLite messages can contain data, so reports contain diagnostic classes/codes. Names and result shapes may still be sensitive metadata. Hashes are reproducibility evidence, not anonymization.

The selected source opens read-only. SQLite can still touch coordination sidecars, and live writers can change the source; directory byte immutability is not promised. Tests verify main-file/WAL bytes and logical records in controlled fixtures. Output and examples use new directories and exclusive file creation. Failure can leave a partial new report directory for inspection; it never replaces an existing deliverable.

## Primary references

- [SQLite backup API](https://www.sqlite.org/backup.html): WAL-aware snapshots.
- [SQLite table-rebuild procedure](https://www.sqlite.org/lang_altertable.html): reconstructing related objects.
- [SQLite DROP TABLE](https://www.sqlite.org/lang_droptable.html): associated triggers are removed.
- [SQLite pragmas](https://www.sqlite.org/pragma.html): integrity and foreign-key checks are separate.
- [Python sqlite3](https://docs.python.org/3/library/sqlite3.html): backup, authorizer, limits and progress callbacks.
- [Atlas migration tests](https://www.atlasgo.io/testing/migrate): existing work; no novelty claim for the general technique.

## Opt-in full-text search

`allow_fts5=True` permits only SQLite's built-in FTS5 module, including migration
creation/removal and its required internal operations. The default still refuses
virtual-table sources. Other virtual modules and external extension loading remain
unsupported. Scenario schema/transaction changes and observation writes stay
blocked. See the [search walkthrough](full-text-search.md) for the runnable
synthetic workflow and the distinction between general database integrity, full
FTS5 index consistency and declared search semantics.

## Value-free explanations

Set `explain=True` on `rehearse` or `rehearse_sequence`, or pass
`--explain`. Each unequal observation gets a compact `difference` object.
The engine computes it from the same typed results it compared. There is no
second query and no serialized per-cell digest. Without the option, reports
retain their original JSON fields.

| `kind` | What the report tells you |
| --- | --- |
| `columns` | The query width changed, even if neither query returned rows. |
| `order` | The same typed rows occur with the same multiplicities in a different order. `row` locates the first differing position. |
| `cell` | The first unequal ordered position, with one-based `row`, `column`, `before_type` and `after_type`. The types may match while values differ. |
| `length` | One ordered result is a strict prefix of the other. `row` is the first extra position. |
| `multiset` | After cancelling exact typed matches, `before_only` and `after_only` count remaining copies on each side. |

Column count takes precedence over row comparison. Ordered results need
[a deterministic tie-breaker](https://sqlite.org/lang_select.html#orderby).
An inserted row can shift later positions. A reported position alone cannot
identify the database record responsible. Types refer to SQLite
[storage classes](https://sqlite.org/datatype3.html) in the result.
The duplicate counts have the same motivation as
[`EXCEPT ALL`](https://www.postgresql.org/docs/current/queries-union.html)
and use the same private counters as the comparison. Keepstep never runs a
database-wide [sqldiff](https://sqlite.org/sqldiff.html) or exports the
underlying data. The extra metadata may still be sensitive.

The named FTS5 option uses SQLite’s
[rank-one consistency command](https://www.sqlite.org/fts5.html#the_integrity_check_command).
Only `SQLITE_CORRUPT_VTAB` from that command becomes `inconsistent`.
A table absent from the exact set of admitted names is `missing`.
Keep queries and index checks together to cover both application semantics
and index maintenance.
