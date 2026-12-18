---
name: drizzle-orm
description: Use when working with Drizzle ORM schemas, relations, TypeScript queries, transactions, Drizzle Kit migrations, version upgrades or Drizzle-specific formatting and linting.
---

# Drizzle ORM

## Establish the local contract

Find the workspace that owns the schema and the code that opens the database.
Check its package scripts, lockfile, installed `drizzle-orm` and `drizzle-kit`
versions, dialect, driver and selected config. A monorepo root may resolve a
different Kit. Use the project's existing runner and avoid downloading a newer
CLI to inspect an older project. Reading ORM code alone needs no Kit install.

If the installed package exposes `drizzle-kit/skills/drizzle/SKILL.md`, use
its relevant topic files for that exact Kit release. If a project already
loads the vendor skill, use that copy once. Keep older projects on their
existing workflow. The [vendor installer](https://orm.drizzle.team/docs/drizzle-kit-skills)
can fetch tools and replace project files. Leave installation to an explicit
request.

Identify who owns each database object's migration history before choosing
a command. Follow trusted project guidance such as a `drizzle-dbmate` skill.
For clients without project skill discovery, check approved project skill
directories for `drizzle-dbmate/references/project.md`.

- For dbmate-owned changes, use the [dbmate skill](../dbmate/SKILL.md) for
  SQL, history, deployment and rollback. Use Drizzle for application mappings,
  queries and tests. Avoid Kit generation, migration and push for those objects.
- For Kit-managed migrations, introspection or upgrades, read
  [migration review](references/migrations.md).
- For naming, query layout, Prettier, SQL and linting, read
  [the style guide](references/style.md).

## Check the data model and query

1. Establish what one row represents and who may access it. Trace primary,
   foreign and unique keys, nullability, defaults and indexes through the
   schema, generated SQL and callers. [Relations](https://orm.drizzle.team/docs/relations)
   describe navigation. Database constraints enforce integrity.
2. Check the API in use. A 0.x project using `relations()` and callback
   filters should keep that API unless an upgrade is in scope. When adopting
   [relational queries v2](https://orm.drizzle.team/docs/relations-v1-v2),
   verify `defineRelations`, client initialization and each relational filter
   against the installed types. SQL-like `db.select().from(...).where(...)`
   still takes a SQL expression. Preserve parameter binding and allowlist
   dynamic column or sort choices.
3. Trace filters through every join, correlated subquery and mutation. Test
   the same business key under two tenants, an absent child and duplicate
   matches. Check that pagination has a stable tie-breaker. Check driver
   decoding of timestamps, decimals, big integers and nulls. A TypeScript
   annotation alone cannot convert a database value.
4. For writes, verify the scope even when optional filters are absent. Confirm
   the affected row count or returned keys before emitting dependent records.
   Use the [transaction handle](https://orm.drizzle.team/docs/transactions)
   for every atomic operation, including helpers. Exercise rollback on a
   controlled failure. Confirm transaction support in the selected driver.
5. For [AWS Data API PostgreSQL](https://orm.drizzle.team/docs/connect-aws-data-api-pg),
   follow the actual driver and existing credential provider. Keep identifiers
   and parameters private. Check result shapes with the deployed driver
   before relying on behavior observed through a different adapter.

## Verify and report

Use the owning package's type check, focused tests and migration checks.
Inspect emitted SQL without logging sensitive parameters. Use the target
dialect for integration evidence. Report the versions, checks run, observed
results and remaining uncertainty. Distinguish a reviewed SQL file, a tested
upgrade on a disposable database and an applied deployment.

For a delegated review, the `drizzle-reviewer` role can assess a supplied
diff and evidence without database access. Follow the active delegation policy.
