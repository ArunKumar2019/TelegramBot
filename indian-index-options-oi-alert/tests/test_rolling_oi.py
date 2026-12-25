import os
from datetime import date, datetime, timedelta, timezone

import pytest

from app.market.models import MarketSnapshot, OptionQuote, OptionSide
from app.settings import load_settings
from app.storage.snapshots import SnapshotStore


@pytest.mark.skipif(os.getenv("RUN_MYSQL_TESTS") != "1", reason="Requires local MySQL")
@pytest.mark.asyncio
async def test_mysql_windows():
    settings = load_settings()
    assert settings.db_host in ("localhost", "127.0.0.1")
    store = SnapshotStore(
        host=settings.db_host, port=settings.db_port, user=settings.db_user,
        password=settings.db_password, database=settings.db_name,
    )
    expiry = date(2026, 12, 29)
    now = datetime(2026, 12, 24, 6, tzinfo=timezone.utc)
    args = ("NIFTY", expiry.isoformat(), 25000, OptionSide.CE)
    try:
        await store.initialize(temporary=True)
        assert await store.rolling_oi_change(*args, 5) is None
        for minutes, oi in [(30, 0), (15, 150), (5, 100), (0, 120)]:
            await store.save(MarketSnapshot(
                "NIFTY", expiry, now - timedelta(minutes=minutes), 25000,
                [OptionQuote(25000, OptionSide.CE, oi, 0, 150, 100, 12)],
            ))
        for window, change, percent in [(5, 20, 20), (15, -30, -20), (30, 120, None)]:
            result = await store.rolling_oi_change(*args, window)
            assert result["current_timestamp"] == now
            assert result["baseline_timestamp"] == now - timedelta(minutes=window)
            assert result["change"] == change
            assert result["change_percent"] == percent
        assert await store.rolling_oi_change(*args, 31) is None
    finally:
        await store.close()
