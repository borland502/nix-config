---
name: dbmate
description: Use when writing or reviewing dbmate SQL migrations, reconciling version collisions, evaluating rollback or checking dbmate-owned database changes alongside an ORM.
---

# dbmate migrations

## Establish ownership

Trace the actual migration runner in the repository, image or deployment
scripts. Check the pinned dbmate version, dialect, migrations directory,
history table, flags and target environment. Follow project guidance for
file naming, tests and release order. Keep connection strings and data out
of logs. A review or authoring request gives no authority to run migrations.

Where dbmate owns SQL and an ORM maps the same objects, keep one migration
history. Change physical objects through dbmate. Update ORM mappings,
relations and callers to match. A query, TypeScript alias or application
relation that leaves the database unchanged usually needs no migration.

## Review the version and SQL

1. List files in both branches and compare the leading digits of each
   basename. [dbmate](https://github.com/amacneil/dbmate#creating-migrations)
   records the version only. Different descriptions can collide. Check
   pending order and dependencies against the release base and authorized
   deployment evidence. Preserve applied files. Renumber only unpublished,
   unapplied work. If the same version shipped with different SQL, establish
   the actual state of each target and plan a forward repair. Never fabricate
   history rows.
2. Use the repository's version and naming convention. Put the forward SQL
   under `-- migrate:up` and recovery SQL under `-- migrate:down`. Check
   schema qualification, permissions, constraints, data preservation, locks
   and compatibility with overlapping application versions. Plan backfills
   and verify invariants before tightening constraints.
3. Check transaction support and statement restrictions on the target.
   Keep the transactional default when supported. For a statement that must
   execute outside a transaction, isolate it, verify the pinned version's
   `transaction:false` syntax for each affected section and describe partial
   failure, cleanup and retry. Review both directions independently.
4. Trace an existing row through both sections. A down section that drops a
   new column loses its new values. A no-op cannot undo a data correction.
   State any loss and document recovery or a forward fix. Never promise that
   rollback restores data without evidence.

## Verify

Use the project's pinned [command and options](https://github.com/amacneil/dbmate#commands).
Inspect wrappers before execution. `up` can create a database and apply pending
files. `migrate` applies to an existing database. `rollback` acts on the
most recent migration. Check dump settings before expecting a schema file.

For authorized tests, name the disposable target and cleanup first. Compare a
fresh install with a populated upgrade from the prior release. Check the
intended schema, data, application queries and pending versions after each.
Repeat the migration run to confirm no pending work. Exercise a safe rollback
and reapply only on disposable state. A migration list alone cannot prove the
schema or data is correct. Report exactly which paths were tested.
