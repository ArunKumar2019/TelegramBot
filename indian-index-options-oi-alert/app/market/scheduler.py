import asyncio
import logging
import time
from datetime import datetime

from app.market.models import OptionSide
from app.market.provider import MarketDataProvider
from app.market.registry import INDEX_REGISTRY
from app.storage.snapshots import SnapshotStore
from app.alerts.engine import AlertEngine
from app.alerts.rules import AlertRule

logger = logging.getLogger(__name__)


class MarketScheduler:
    def __init__(
            self,
            provider: MarketDataProvider,
            store: SnapshotStore,
            interval_minutes: int,
            alert_engine: AlertEngine,
            alert_rules: list[AlertRule],
    ) -> None:
        self.provider = provider
        self.store = store
        self.interval_seconds = interval_minutes * 60
        self.alert_engine = alert_engine
        self.alert_rules = alert_rules
        self.last_saved: dict[str, datetime] = {}

    async def run_forever(self) -> None:
        while True:
            cycle_started = time.monotonic()

            for index in INDEX_REGISTRY.values():
                try:
                    expiries = await self.provider.get_expiries(index)
                    if not expiries:
                        logger.warning("No expiries returned for %s", index.code)
                        continue

                    snapshot = await self.provider.get_snapshot(
                        index,
                        expiries[0],
                    )
                    await self.store.save(snapshot)
                    self.last_saved[index.code] = snapshot.timestamp
                    await self.alert_engine.evaluate(snapshot, self.alert_rules)

                    logger.info(
                        "Saved mock snapshot: index=%s expiry=%s "
                        "spot=%.2f pcr=%s options=%d",
                        index.code,
                        snapshot.expiry,
                        snapshot.spot,
                        (
                            f"{snapshot.pcr():.3f}"
                            if snapshot.pcr() is not None
                            else "unavailable"
                        ),
                        len(snapshot.options),
                    )

                    atm_strike = round(
                        snapshot.spot / index.strike_step
                    ) * index.strike_step

                    for window in (5, 15, 30):
                        change = await self.store.rolling_oi_change(
                            index_code=index.code,
                            expiry=snapshot.expiry.isoformat(),
                            strike=atm_strike,
                            side=OptionSide.CE,
                            window_minutes=window,
                        )
                        if change is not None:
                            logger.info(
                                "Rolling OI: index=%s strike=%s CE "
                                "window=%sm change=%s (%s%%)",
                                index.code,
                                atm_strike,
                                window,
                                change["change"],
                                (
                                    f'{change["change_percent"]:.2f}'
                                    if change["change_percent"] is not None
                                    else "n/a"
                                ),
                            )

                except Exception:
                    logger.exception(
                        "Snapshot cycle failed for index=%s",
                        index.code,
                    )

            elapsed = time.monotonic() - cycle_started
            await asyncio.sleep(max(1, self.interval_seconds - elapsed))