# One-command local environment

```bash
docker compose up --build
```

| Service  | URL                          | Notes                                         |
| -------- | ---------------------------- | --------------------------------------------- |
| frontend | http://localhost:3000        | Next.js dev server, source mounted for reload |
| backend  | http://localhost:8000        | runs `migrate` on every start                 |
| API docs | http://localhost:8000/api/docs/ |                                            |
| database | localhost:5434               | PostgreSQL 17, data kept in a Docker volume   |

The database is published on **5434**, not 5433, so it does not clash with an
existing `demand-postgres` container. Change it with `DB_HOST_PORT`.

Settings come from your shell or a `.env` file next to `docker-compose.yml`
(`SECRET_KEY`, `POSTGRESQL_DB_NAME`, `POSTGRESQL_DB_PASSWORD`). Without them the
compose file uses development-only defaults. Never use those defaults on a real
server.

## First run

```bash
docker compose exec backend python manage.py createsuperuser
docker compose exec backend python manage.py seed_superstore dataset/train.csv
docker compose exec backend python manage.py run_forecast
```

The backend folder is mounted into the container, so `dataset/train.csv` is
there even though the image itself leaves it out.

## Reset

```bash
docker compose down -v      # also deletes the database
```

## Continuous integration

`.github/workflows/ci.yml` runs on every push to `main` and on every pull
request:

- **backend**: ruff (syntax errors and undefined names), `makemigrations
  --check`, then the test suite against PostgreSQL 17. The tests include the API
  docs check, so an undocumented endpoint fails the build.
- **frontend**: `pnpm lint`, `pnpm typecheck`, `pnpm build`, with
  `--frozen-lockfile`. pnpm is the only package manager; `pnpm-lock.yaml` is the
  only lockfile.
- **compose**: `docker compose config` checks the compose file.

There are no frontend tests yet, so the frontend job does not run any.
