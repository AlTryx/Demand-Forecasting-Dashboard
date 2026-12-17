# Scheduling the weekly forecast

`python manage.py schedule_forecast` keeps running and calls `run_forecast`
every Monday at 03:00 UTC, when the previous Monday-to-Sunday week is complete.
Change the time with `--weekday 0-6` (0 is Monday) and `--hour 0-23`.

```bash
python manage.py schedule_forecast
python manage.py schedule_forecast --weekday 2 --hour 5
```

## When a run fails

- A business that raises an error is logged and skipped, the others still run,
  and `run_forecast` exits with status 1.
- The scheduler logs the failure and waits for the next week. It does not stop.
- Forecasts and inventory figures are saved in one transaction per business, so
  a failed run leaves the previous forecasts exactly as they were.

## Other ways to run it

The command is plain `run_forecast`, so any scheduler works:

```bash
# Linux/macOS cron: Monday 03:00
0 3 * * 1  cd /path/to/backend && python manage.py run_forecast
```

On Windows use Task Scheduler with the same command. Prefer these over
`schedule_forecast` when the platform already restarts and monitors jobs for
you. `schedule_forecast` is for a container or process that has no scheduler.

## Limits

- `schedule_forecast` keeps its timer in memory. If the process is down at the
  scheduled time, that week is skipped. Run `run_forecast` by hand to catch up.
- Run only one scheduler per database. Two schedulers would just forecast twice,
  which is harmless (one forecast per product and week), but wasteful.
