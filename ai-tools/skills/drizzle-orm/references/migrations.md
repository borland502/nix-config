# Drizzle Kit migration review

## Choose the operation

Confirm migration ownership first. If another tool owns the SQL, use its
history and release process. For example, [dbmate](../../dbmate/SKILL.md)
tracks numeric versions. A Kit check cannot validate that history. When
using Kit for introspection only, verify the schema filters and compare
output in isolation before incorporating any changes.

Identify the environment and authorization before the first database operation.
Use the existing project command, working directory and config. Inspect what
a script actually runs, including pre- and post-scripts. A config can execute
code. Resolve its target without printing credentials or connection strings.

| Intent | Kit operation | Evidence and side effects |
| --- | --- | --- |
| Produce a reviewable change | [generate](https://orm.drizzle.team/docs/drizzle-kit-generate) | Compares schema definitions with migration snapshots and writes migration artifacts. Inspect SQL and metadata together. |
| Validate local history | [check](https://orm.drizzle.team/docs/drizzle-kit-check) | Checks migration history consistency within the scope supported by this version. Applied database state remains unverified. |
| Inspect an existing database | [pull](https://orm.drizzle.team/docs/drizzle-kit-pull) | Reads live schema and can write local definitions. Protect existing files and confirm schema scope. |
| Apply versioned migrations | [migrate](https://orm.drizzle.team/docs/drizzle-kit-migrate) | Changes the target using migration history. Confirm pending files, target and authorization. |
| Synchronize a live schema directly | [push](https://orm.drizzle.team/docs/drizzle-kit-push) | Can apply destructive SQL directly. Preserve the project's migration workflow. |

A request to generate, format or review a migration covers only that work.
Avoid force flags and automatic answers to prompts about data loss. On Kit
versions that emit structured hints, distinguish a missing rename decision
from a failed command. Confirm intent from the change or ask if it is
ambiguous. Follow the installed package's output and error guide.

## Trace the upgrade

1. Compare the last shared schema and migration history against both sides
   of the change. Inspect the selected schema paths, output folder, dialect,
   filters and migration log settings. On a PostgreSQL 0.x to 1.x transition,
   explicitly check which schemas push and pull cover. Review the
   [upgrade guide](https://orm.drizzle.team/docs/upgrade-v1) before converting
   metadata or running `up`.
2. Preserve already applied migrations. When branches diverge, identify the
   common snapshot, which migrations shipped, and their required order.
   Follow the installed Kit's conflict procedure for unpublished work.
   Recheck the combined history. Do not fix a conflict by deleting snapshots,
   reordering deployed SQL or inventing journal entries.
3. Review SQL for drops disguised as renames, narrowing conversions, changes
   to defaults or nullability, missing backfills, new uniqueness violations,
   foreign-key actions, long locks and unbounded writes. A model rename may
   only need a TypeScript alias with the physical name left intact.
4. If a physical name must change, choose a preserving rename when the
   deployment allows it. For overlapping application versions, consider
   adding the new column, synchronizing writes, backfilling in bounded
   batches, verifying parity, switching readers and retiring the old column
   in a later release. Record a recovery path before destructive changes.
5. When authorized to test, use a disposable database of the same dialect.
   State cleanup first. Test a fresh installation and an upgrade from the
   previous revision with representative rows. Verify counts, values, keys,
   constraints and a second migration run. Check the old and new application
   versions if they will coexist. A SQLite exercise cannot validate PostgreSQL
   locking or driver behavior.

Record any branch or target that was unavailable. Keep real data out of
fixtures and third-party tools.

## Further reading

The [official migration overview](https://orm.drizzle.team/docs/migrations)
describes the available workflows. [SchemaDock's review categories](https://gitlab.com/zhiyuanv/SchemaDock/-/blob/b86439bc0d10bc5375042cadb3faeeddedb624d2/SKILL.md)
are useful for a second look at SQL risks. This workflow requires no external
schema upload, database service or plugin.
