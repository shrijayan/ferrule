---

status: Proposed
date: 2026-12-11
deciders: Ferrule maintainers
---

# 0024. Name the SDK config `ferrule.yml`, keep reading `stainless.yml`

## Context and problem statement

Ferrule's SDK config is a `stainless.yml`: the same schema Stainless uses (resources, method
names, pagination, auth, models), so a team leaving Stainless points Ferrule at the file it
already has. `ferrule.yml` exists only for Ferrule-original settings, such as `targets.rust`
(ADR 0019).

SDKs that never used Stainless, such as opencode-python-sdk (ADR 0020), still had to call their
config `stainless.yml`. The name says the project depends on a product it does not use, and it
confuses readers who have never heard of Stainless. Which file name should Ferrule expect?

## Decision drivers

- A migrating team must keep its `stainless.yml` unchanged (plan §8: Stainless output is the spec).
- An SDK that starts on Ferrule should not need a file named after another product.
- One config file per SDK, one schema: no second format to learn or keep in step.
- Fail fast: never guess between two configs.

## Considered options

1. Keep `stainless.yml` as the only name.
2. A new Ferrule schema in `ferrule.yml`, translated from `stainless.yml` on migration.
3. `ferrule.yml` as the default name with the same schema plus Ferrule's sections; `stainless.yml`
   still read when it is the file a repository has.

## Decision outcome

Chosen option: 3. `ferrule.yml` is the SDK config's name. It uses the `stainless.yml` schema, and
Ferrule's own sections (such as `targets.rust`) may sit in the same file. Where a command looks
for a config by itself (`ferrule adopt` without `--config`), it reads `ferrule.yml`, else
`stainless.yml`. A repository with both fails with FER4012, naming both files, because Ferrule
cannot tell which one is meant. `--config` still takes any path.

### Consequences

- Good: a migrating team changes nothing; a new SDK's repository no longer names Stainless.
- Good: one schema, so the converter, its JSON schema and every fixture stay as they are.
- Bad: two accepted names. Docs must say once, plainly, that they hold the same schema.
- Neutral: `ferrule-gen --ferrule-config` keeps reading `targets.rust`; pointing it at the same
  `ferrule.yml` as `--config` works.

## More information

ADR 0019 (`ferrule.yml` for Rust settings), ADR 0020 (adopting SDKs without Stainless history).
