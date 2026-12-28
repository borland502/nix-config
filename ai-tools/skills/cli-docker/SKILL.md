---
name: cli-docker
description: Use when validating Docker Compose services, diagnosing container readiness, or scoping Docker cleanup and its impact on stored data.
---

# Inspect a Docker Compose project

Start with the intended project directory and a trusted Compose file.
Check the Docker context and any `DOCKER_HOST` override before contacting
a daemon. Keep remote or shared environments within the authorized scope.

```sh
docker context show
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
```

The two `config` commands validate the model and list service names without
starting containers. Use the same project name, profiles, and override files
as the intended deployment. Full configuration output may include secrets.

## Diagnose startup

Inspect `docker compose ps --all` in the confirmed project. Compare the
failing service's state with its dependencies. For example, a database
container can start before it accepts connections. When startup depends
on readiness, use a meaningful health check and the `service_healthy`
condition. Test the check inside the intended image. Limit log output to
the affected service and redact sensitive values.

## Scope cleanup

Identify the exact project and objects first. Stopping a service preserves
its container. Removing a container loses its writable layer. A Compose
teardown with `--volumes` can delete stored data. Identify what the command
would remove and verify authorization for that scope. Avoid global pruning
for a project-local problem.

See Docker's [Compose guidance](https://github.com/docker/skills/blob/main/skills/docker-compose-patterns/SKILL.md)
and [cleanup guidance](https://github.com/docker/skills/blob/main/skills/docker-destructive-guardrails/SKILL.md).
