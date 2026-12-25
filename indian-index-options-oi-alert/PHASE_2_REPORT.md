# Phase 2 report — Telegram alerts for NIFTY and BANKNIFTY

**25 December 2026 | Telegram delivery verified with simulated market data**

The bot successfully sent alerts to a private Telegram chat. The recipient
could check when the bot last updated its information and received fresh
values after a 20-minute waiting period.

**The Telegram messages were real. The market figures were simulated.**
The bot still needs a connection to a broker before it can report actual
market movements. It only sends alerts and cannot place trades.

## What the user received

At 5:14 PM India time, three alerts arrived. Each message showed the rule
that triggered it, the current value, the time and the option expiry date.
All three messages were labelled `[MOCK MARKET DATA]`.

| What the bot checked | Alert rule | Value received |
|---|---|---:|
| NIFTY put-call ratio, which compares open put and call contracts | Above 1.05 | About 1.100 |
| Open interest, or the number of outstanding NIFTY 25,000 call contracts | Above 10,00,000 | 10,01,000 |
| Last traded price of the BANKNIFTY 52,000 call option | Above ₹150 | ₹220 |

## Why the bot checks every minute but sends fewer messages

The bot checks the data every minute. After sending an alert, it waits
20 minutes before it can repeat that same alert. Each rule has its own
timer. If the condition has cleared when the timer expires, the bot stays
silent until the condition is met again.

The Telegram screenshots show how this worked during the test.

| Time in India | What happened |
|---|---|
| 5:14 PM | The first three alerts arrived. NIFTY open interest was 10,01,000. |
| 5:19 PM | The user sent `/status`. The bot reported a one-minute refresh interval and showed both indices updated at 5:19:02 PM. |
| 5:34 PM | The NIFTY open interest alert returned with a new value of 10,21,000. The put-call ratio alert also returned at about 1.096. |

Open interest rose by **20,000** in the simulated data. The second alert
showed the latest reading. The screenshot confirms repeat delivery for the
two NIFTY alerts. It shows only the initial BANKNIFTY alert.

## How to use the bot

- Send `/start` to confirm the connection and see a short introduction.
- Send `/status` to check the refresh interval and the last saved update
  for each index. This is useful when no new alerts have arrived.

The bot accepts these commands only from the configured private chat.
The three demonstration rules are preset. Managing rules through Telegram
is planned for a later phase.

## What we verified

The user confirmed message delivery in Telegram. Separately, **all eight
automated tests passed**. These checks covered alert rules, waiting periods,
stored market readings, private chat access, chat setup and how the bot
handles delivery failures and Telegram message limits.

## What remains before everyday use

The bot currently runs on a local computer. If the application stops or
the computer sleeps, monitoring stops. Restarting clears the waiting periods,
so qualifying alerts may appear again immediately.

**Phase 3 will connect a broker's live market data.** Once access is
available, the next step is to compare NIFTY and BANKNIFTY readings with
the broker's figures during market hours and verify that matching conditions
produce the correct Telegram alerts.

Later work includes running the bot on an always-on server, saving user
settings across restarts and testing for two full trading days.

---

## Technical notes for the development team

### How a snapshot becomes a Telegram alert

1. [main.py](app/main.py) loads settings, initializes MySQL and builds the
   three demo rules. It always selects the simulated market provider.
   `TELEGRAM_ENABLED` selects the delivery channel only.
2. [commands.py](app/bot/commands.py) checks the bot token with Telegram
   and runs command polling alongside the market scheduler. Both tasks
   stop together if either exits.
3. [scheduler.py](app/market/scheduler.py) takes the first available expiry
   for each index and saves its snapshot through [snapshots.py](app/storage/snapshots.py).
   It then records the snapshot timestamp for `/status` and evaluates the rules.
   A failed database write skips alert evaluation for that index on that cycle.
4. [engine.py](app/alerts/engine.py) checks the index, optional expiry,
   strike and option side where applicable. Comparisons are strict. A value
   equal to a `>` or `<` threshold does not trigger an alert.
5. [sender.py](app/bot/sender.py) adds the mock-data label and sends the
   message through Aiogram. After a successful send, the engine records
   the snapshot time against the rule ID in memory.

The two contract rules use fixed strikes of 25,000 and 52,000. They do
not follow the nearest strike as the index moves. The put-call ratio
uses the contracts in the selected snapshot, so its coverage depends on
the strikes and expiry supplied by the provider.

### Configuration reference

Keep credentials in the local `.env` file. Use [.env.example](.env.example)
as a template. Never include real tokens or database passwords in reports.

| Setting | Effect in Phase 2 |
|---|---|
| `TELEGRAM_ENABLED` | Defaults to `false` for console output. Set to `true` for private Telegram delivery and command polling. |
| `TELEGRAM_BOT_TOKEN` | Token issued by BotFather. Required for chat discovery and Telegram delivery. |
| `TELEGRAM_CHAT_ID` | Positive numeric ID for the authorized private chat. Both the sender ID and chat ID must match for commands. |
| `REFRESH_INTERVAL_MINUTES` | Controls the scheduler interval from 1 to 5 minutes. The manual test used 1 minute. |
| `DEFAULT_COOLDOWN_MINUTES` | Settings load this value, but the demo rules currently use the 20-minute default in [rules.py](app/alerts/rules.py). Changing this setting alone has no effect on those rules. |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Connection details for the MySQL snapshot store. |

### Reproduce the automated checks

Run from the repository root in a separate PowerShell terminal. Use a
local MySQL account with permission to create temporary tables.

```powershell
Set-Location .\indian-index-options-oi-alert
$env:RUN_MYSQL_TESTS = "1"
..\.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider --tb=short
```

The Phase 2 verification run passed **8 tests in 2.98 seconds**. The test
suite simulates Telegram calls. The screenshots provide separate evidence
of real message delivery.

| Test file | Count | Coverage |
|---|---:|---|
| [test_telegram.py](tests/test_telegram.py) | 5 | Settings, private command access, failed sends, rate limits and chat ID discovery |
| [test_alerts.py](tests/test_alerts.py) | 2 | Thresholds, filters, formatting, retry eligibility and cooldown boundaries |
| [test_rolling_oi.py](tests/test_rolling_oi.py) | 1 | Temporary MySQL table, 5/15/30-minute changes, missing history and zero baseline |

### Repeat the private chat test

1. Stop any existing bot instance. If the chat ID is unknown, run
   `..\.venv\Scripts\python.exe -m app.bot.chat_id` from the project folder.
   Send only the random code to the bot within 90 seconds. Save the numeric
   ID printed by the terminal in `.env`.
2. Enable Telegram and run `..\.venv\Scripts\python.exe -m app.main`.
   This sends real messages to the configured chat and writes simulated
   snapshots to the configured database.
3. Check the three initial alerts. Send `/status` twice, more than one
   refresh interval apart. Verify that both snapshot timestamps advance.
4. Leave the process running. For each rule, compare the first alert with
   the next eligible reading at or after 20 minutes. A condition that has
   cleared should produce no repeat. Stop with Ctrl+C when finished.

### Troubleshooting and follow-up

| Symptom | What to check |
|---|---|
| The bot replies but no new alerts arrive | Check both snapshot times with `/status`. Fresh snapshots indicate successful saves. Check the threshold, cooldown and delivery logs next. |
| Snapshot times are stale or show `waiting` | Check scheduler logs and MySQL connectivity. The status command reports the last successful save in the current process. |
| A Telegram send fails | The failure leaves the rule eligible on the next qualifying cycle. Other rules continue. A rate-limit response pauses alert sends for Telegram's requested delay. Missed messages are not queued. |
| Several welcome messages appear at startup | Earlier `/start` commands may still be waiting for processing. The welcome messages are independent of market alert cooldowns. |
| PCR displays many decimal places | The report rounds PCR for readability. Format the displayed value to three decimals in a future change while keeping full precision for rule comparisons. |

### Phase 3 integration checks

- Keep the simulated provider for repeatable tests. Add explicit provider
  selection and derive the Telegram data label from the active provider.
- Separate simulated and live snapshot histories before enabling live
  calculations. The current snapshot table has no data-source column.
- Verify broker timestamps, expiry selection, strike coverage, OI, premium
  and PCR against the broker's own readings for both indices.
- Extend `/status` with broker latency and data freshness. A successful
  database save alone cannot confirm that the broker supplied fresh prices.
