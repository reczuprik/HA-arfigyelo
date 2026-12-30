"""GVH Árfigyelő Home Assistant integration."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from time import monotonic
from homeassistant.util.dt import async_get_time_zone

from aiohttp import ClientError, ClientTimeout
from homeassistant.const import Platform
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import UpdateFailed

from .prices import MAX_BYTES, URL, parse

DOMAIN = "gvh_arfigyelo"
PLATFORMS = [Platform.SENSOR, Platform.TODO]
_LOGGER = logging.getLogger(__name__)


class Feed:
    """One daily download shared by all entries and setup dialogs."""

    def __init__(self, hass):
        self.hass = hass
        self.lock = asyncio.Lock()
        self.catalog = None
        self.retry_after = 0

    async def get(self):
        async with self.lock:
            now = datetime.now(await async_get_time_zone("Europe/Budapest"))
            today = now.date()
            earliest = today - timedelta(days=int(now.hour < 6))
            if self.catalog and self.catalog.day == today:
                return self.catalog
            if monotonic() < self.retry_after or (now.hour < 4 and self.catalog):
                if self.catalog and earliest <= self.catalog.day <= today:
                    return self.catalog
                raise UpdateFailed("Waiting to retry the GVH download")
            self.retry_after = monotonic() + 900
            try:
                session = async_get_clientsession(self.hass)
                for url in (URL, f"{URL}?date={today}"):
                    async with session.get(url, timeout=ClientTimeout(total=60)) as response:
                        response.raise_for_status()
                        body = bytearray()
                        async for chunk in response.content.iter_chunked(65536):
                            body.extend(chunk)
                            if len(body) > MAX_BYTES:
                                raise ValueError("GVH workbook too large")
                    data = await self.hass.async_add_executor_job(parse, bytes(body))
                    if data.day >= earliest:
                        break
                if not earliest <= data.day <= today:
                    raise ValueError(f"Unexpected GVH date {data.day}")
                self.catalog = data
                return data
            except (ClientError, TimeoutError, ValueError, OSError) as exc:
                raise UpdateFailed(f"GVH download failed: {exc}") from exc


def feed(hass):
    if DOMAIN not in hass.data:
        hass.data[DOMAIN] = Feed(hass)
    return hass.data[DOMAIN]


async def async_setup(hass, config):
    from .panel import register
    await register(hass)
    if not any(e.data.get("basket") for e in hass.config_entries.async_entries(DOMAIN)):
        # Everything lives in one entry. Create it once when an older version is upgraded.
        hass.async_create_task(hass.config_entries.flow.async_init(DOMAIN, context={"source": "import"}, data={}))
    return True


async def async_setup_entry(hass, entry):
    from .shopping import STORE
    service = hass.data[STORE]
    if not entry.data.get("basket"):
        # Version 1 made one entry and one sensor per product. Keep the product and its saved
        # prices as a line in the price history, and remove the separate entry.
        await service.adopt(entry)
        hass.async_create_task(hass.config_entries.async_remove(entry.entry_id))
        return True
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await service.attach(entry)
    return True


async def async_unload_entry(hass, entry):
    from .shopping import STORE
    if not entry.data.get("basket"):
        return True
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[STORE].detach(entry)
        return True
    return False
