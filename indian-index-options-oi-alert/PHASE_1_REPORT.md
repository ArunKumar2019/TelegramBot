# Phase 1 report for the Indian Index Options OI Alert Bot

**25 December 2026 · Backend stabilization · Passed**

All three automated tests passed in 0.29 seconds with local MySQL enabled.
No tests failed or were skipped. The backend is ready for Phase 2 Telegram
integration. Live market alerts still require a broker feed and Telegram delivery.

## Work completed

| Area | Changes and verification |
|---|---|
| Dependencies | Added `aiomysql` and `tzdata`. Application imports succeeded and `pip check` found no broken dependencies in the project environment. |
| Local configuration | Confirmed that `.env` remains on disk and is absent from the Git index. Git ignores `.env`, `.venv/` and `__pycache__/`. |
| Database | Added temporary-table support for MySQL integration tests. Verified snapshot writes, retrieval and rolling open interest (OI) calculations. |
| Alert delivery | The engine starts the cooldown after a successful send. A failed send leaves the rule eligible for the next evaluation. |
| Message formatting | Added expiry and Indian digit grouping. Verified IST timestamps and removed the repeated index name from PCR alerts. |
| Startup and scheduler | Moved database initialization inside the cleanup block and removed an unnecessary trailing comma from the snapshot save call. |

## Test results

The verification run used Windows, Python 3.9.6, pytest 8.4.2 and local MySQL 8.4.

| Automated test | What passed |
|---|---|
| [test_failed_send_retries_and_cooldown_expires](tests/test_alerts.py) | After a simulated failure, the next evaluation sent the OI alert. The engine suppressed a duplicate at 19 minutes and allowed another at 20 minutes. The message matched the expected format. |
| [test_thresholds_and_filters](tests/test_alerts.py) | The engine applied strict PCR and LTP thresholds, excluded mismatched indices and expiries, and formatted the matching alerts. |
| [test_mysql_windows](tests/test_rolling_oi.py) | A temporary MySQL table stored and returned synthetic NIFTY 25000 CE snapshots. The test checked timestamps, changes, percentages and missing history. |

### Rolling OI results

The test compared the latest OI of 120 with each historical reading.

| Window | Baseline OI | Change | Percentage change |
|---|---:|---:|---:|
| 5 minutes | 100 | +20 | +20% |
| 15 minutes | 150 | -30 | -20% |
| 30 minutes | 0 | +120 | Undefined because the baseline was zero |

An empty table and a 31-minute window with insufficient history both returned
no result. A zero baseline still produced an absolute change.

## Reproduce the checks

Run these PowerShell commands from the repository root with the existing
virtual environment and local MySQL service available. The configured database
account needs permission to create temporary tables.

```powershell
Set-Location .\indian-index-options-oi-alert
$env:RUN_MYSQL_TESTS = "1"
..\.venv\Scripts\python.exe -B -m pytest -v -p no:cacheprovider --tb=short
..\.venv\Scripts\python.exe -B -m pip check
```

Expect three passing tests. Without `RUN_MYSQL_TESTS=1`, pytest skips the
database test. The two alert tests use a simulated sender.

## Remaining risks and next milestone

- Removing `.env` from the Git index leaves earlier commits unchanged. Review
  prior exposure and rotate any credentials that were shared.
- Continuous scheduling, live broker data, real Telegram delivery and
  recovery after a server reboot remain unverified.
- Phase 2 should deliver a clearly labelled mock-market alert to an authorized
  private Telegram chat and confirm duplicate suppression there.
- Client acceptance still requires two full trading days without a crash,
  three correctly triggered conditions, saved Telegram settings after reboot
  and clean structured logs.
