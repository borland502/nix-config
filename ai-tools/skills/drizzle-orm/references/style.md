# Drizzle style and formatting

Use the owning package's formatter, ignore file, lint config, naming conventions
and nearest comparable schema. Limit formatting to changed source files.
When no local convention exists, use these defaults.

## TypeScript and database names

- Give TypeScript properties meaningful camelCase names and keep physical
  names consistent with the database. Map `displayName` to `display_name`
  explicitly when the project uses aliases. Reuse its
  [casing configuration](https://orm.drizzle.team/docs/sql-schema-declaration)
  when one exists. Check generated SQL before changing name mappings.
- Group identifiers and ownership columns first, then business data and
  timestamps. Keep keys, constraints and indexes easy to compare with the
  queries they support. Avoid incidental renames and column reordering.
- Derive read and insert types from the table when the application expects
  those exact shapes. Project the columns a caller needs. Keep runtime
  validation at trust boundaries.
- Name a complex predicate for the rule it enforces. Keep mandatory access
  conditions outside optional search filters. Let Prettier wrap chains.

```ts
const rows = await db
  .select({ id: accounts.id, displayName: accounts.displayName })
  .from(accounts)
  .where(and(eq(accounts.tenantId, tenantId), eq(accounts.id, id)));
```

## Formatting and linting

Use the project's pinned [Prettier](https://prettier.io/docs/configuration)
for TypeScript. Run its check on the specific files before and after edits.
Respect [ignored files](https://prettier.io/docs/ignore) and preserve the
project's choice about formatting on save.

- For [tagged SQL](https://orm.drizzle.team/docs/sql), format the surrounding
  TypeScript normally. Keep interpolated expressions intact. Put longer
  clauses on separate lines and indent nested queries. Bind values through
  the tag. Avoid inserting user input into raw SQL.
- If the project already formats embedded SQL, verify the dialect and test
  a tagged query containing column references and bound values. Compare the
  resulting SQL and parameter order. Keep a plugin change separate from a
  schema change. Avoid applying a standalone SQL formatter to a TypeScript
  template as plain text.
- For handwritten SQL, follow the repository's dialect and keyword style.
  Keep generated snapshots, migration journals, statement breakpoints and
  historical migration files out of general formatting sweeps.
- If ESLint is in use, consider the [official Drizzle plugin](https://orm.drizzle.team/docs/eslint-plugin)
  and its `drizzle/enforce-update-with-where` and
  `drizzle/enforce-delete-with-where` rules. Verify detection with the actual
  client and transaction variable names. A predicate can still match every
  row or omit tenant scope.

## Sources for additional examples

[Honra's Drizzle guide](https://github.com/honra-io/drizzle-best-practices/blob/c1bc07273a843190f5f9ce6e12b957864d93ee8f/SKILL.md)
compares relational APIs. [Drizzle best practices](https://github.com/ofershap/drizzle-best-practices/blob/27b44e006fd1194c5f5a906d11b8563043a42dc2/skills/drizzle-best-practices/SKILL.md)
includes query and type examples. Prefer the workspace's installed types
and versioned documentation when examples differ.
