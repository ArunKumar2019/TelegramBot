# Phase 1 report — Testing NIFTY and BANKNIFTY alerts locally

**25 December 2026 | Local checks passed with simulated market data**

The bot saved sample option prices and contract counts, compared them with
earlier readings and displayed alerts on the computer. All three automated
checks passed. This gave us a way to check the alert rules before connecting
Telegram.

**Phase 1 used simulated prices and displayed messages locally.** The bot
does not place trades. The [Phase 2 report](PHASE_2_REPORT.md) covers the
later test of delivery to a private Telegram chat.

## What appeared on the computer

The first local run showed three alerts at 4:56 PM India time. Each included
the condition, current reading, time and option expiry date.

| What the bot checked | Alert rule | Sample reading |
|---|---|---:|
| NIFTY put-call ratio, which compares open put and call contracts | Above 1.05 | About 1.100 |
| Open interest, or the number of outstanding NIFTY 25,000 call contracts | Above 10,00,000 | 10,01,000 |
| Last traded price of the BANKNIFTY 52,000 call option | Above ₹150 | ₹220 |

## How the bot measures change

The bot can compare the latest number of open contracts with earlier
readings. In a separate test, the latest count was 120. Five minutes
earlier it was 100, so the count had risen by 20%. Fifteen minutes
earlier it was 150, so the same current reading represented a 20% fall
over that longer period.

The bot recorded these comparisons for review. The three alerts above
used fixed limits. Alerts based on percentage changes remained future work.

## How the bot avoids repeated messages

Each rule has its own 20-minute waiting period. In the test, the bot
suppressed a repeat after 19 minutes and allowed it after 20 minutes
because the condition still held. A failed delivery did not start the
waiting period, so the bot could try again at the next check.

## What remained after Phase 1

The next milestone was to deliver the same alerts to a private Telegram
chat. Live prices, automatic recovery after a restart and two full trading
days of uninterrupted operation still needed separate verification.

---

## Technical notes for the development team

### How the local alert check works

1. [main.py](app/main.py) reads [settings.py](app/settings.py), prepares the
   MySQL store and passes the three demo rules to the scheduler.
2. [scheduler.py](app/market/scheduler.py) requests the first available expiry
   for each index from [mock_provider.py](app/market/mock_provider.py).
   The local run generated 22 option quotes per index.
3. [snapshots.py](app/storage/snapshots.py) stores quotes with UTC timestamps.
   After a successful save, [engine.py](app/alerts/engine.py) evaluates the rules.
   In console mode, [MockAlertSender](app/bot/sender.py) prints matching alerts.
4. The scheduler logs 5-, 15- and 30-minute open interest (OI) changes for
   the call strike nearest the index price. For each window, the store uses
   the latest reading at or before the cutoff for the same index, expiry,
   strike and option side. Gaps can make the baseline older than the window.

### Implementation changes

| Area | Changes and verification |
|---|---|
| Dependencies | Added `aiomysql` and `tzdata`. Application imports succeeded and `pip check` found no broken dependencies in the project environment. |
| Local configuration | Confirmed that `.env` remains on disk and is absent from the Git index. Git ignores `.env`, `.venv/` and `__pycache__/`. |
| Database | Added temporary-table support for MySQL integration tests. Verified snapshot writes, retrieval and rolling open interest (OI) calculations. |
| Alert delivery | The engine starts the cooldown after a successful send. A failed send leaves the rule eligible for the next evaluation. |
| Message formatting | Added expiry and Indian digit grouping. Verified IST timestamps and removed the repeated index name from PCR alerts. |
| Startup and scheduler | Moved database initialization inside the cleanup block and removed an unnecessary trailing comma from the snapshot save call. |

### Phase 1 test results

The original verification run used Windows, Python 3.9.6, pytest 8.4.2 and
local MySQL 8.4. **Three tests passed in 0.29 seconds**, with no skips or failures.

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

### Configuration reference

| Setting | Purpose |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | MySQL connection settings in the local `.env`. The integration test accepts only `localhost` or `127.0.0.1`. |
| `REFRESH_INTERVAL_MINUTES` | Controls polling from 1 to 5 minutes. The demo rules have a separate 20-minute cooldown. |
| `RUN_MYSQL_TESTS` | Set to `1` to include the temporary-table test. |
| `TELEGRAM_ENABLED` | Added in Phase 2. Set to `false` to reproduce the Phase 1 console workflow on the current code. |

### Reproduce the automated checks

Run these PowerShell commands from the repository root in a separate terminal with the existing
virtual environment and local MySQL service available. The configured database
account needs permission to create temporary tables.

```powershell
Set-Location .\indian-index-options-oi-alert
$env:TELEGRAM_ENABLED = "false"
$env:RUN_MYSQL_TESTS = "1"
..\.venv\Scripts\python.exe -B -m pytest tests/test_alerts.py tests/test_rolling_oi.py -v -p no:cacheprovider --tb=short
..\.venv\Scripts\python.exe -B -m pip check
```

Expect three passing tests. Without `RUN_MYSQL_TESTS=1`, pytest skips the
database test. The two alert tests use a simulated sender.

### Repeat the manual console test

1. Stop any other scheduler writing to the same database. Use a development
   database because this run saves simulated quotes to the regular table.
2. In the same PowerShell terminal, run `..\.venv\Scripts\python.exe -m app.main`.
3. Check for saved snapshots for both indices and the three initial demo
   alerts. With one-minute polling and an empty history, allow about 31 minutes
   to see all three rolling windows. Check that qualifying rules repeat only
   after their cooldown expires.
4. Press Ctrl+C to stop. Close the test terminal so its console-only setting
   does not override your normal Telegram configuration on the next run.

### Troubleshooting and follow-up

| Symptom | What to check |
|---|---|
| Two tests pass and one is skipped | Set `RUN_MYSQL_TESTS=1` in the terminal running pytest. |
| MySQL reports that the table already exists | If saves continue, initialization found the existing table. Keep it intact. |
| No rolling OI appears | Check for an older reading of the same contract. A change in the nearest strike can leave too little history. |
| An alert repeats immediately after restart | Cooldowns are held in memory and reset when the process stops. |

### Handoff to Phase 2

- Removing `.env` from the Git index leaves earlier commits unchanged. Review
  prior exposure and rotate any credentials that were shared.
- Verify private chat authorization, simulated-data labels and duplicate
  suppression during Telegram delivery. See the [Phase 2 results](PHASE_2_REPORT.md)
  for the completed checks.
- Client acceptance still requires two full trading days without a crash,
  three correctly triggered conditions, saved Telegram settings after reboot
  and clean structured logs.
