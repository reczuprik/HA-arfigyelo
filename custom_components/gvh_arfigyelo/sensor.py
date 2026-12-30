"""One sensor for the whole planner. Single products never get their own entity."""
from homeassistant.components.sensor import SensorEntity
from .generic import HUNGARIAN
from .shopping import STORE


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([CartSensor(hass, entry)])


class CartSensor(SensorEntity):
    """The cart you picked: its lowest cost today, with the shops in the attributes."""
    _attr_native_unit_of_measurement = "HUF"
    _attr_icon = "mdi:cart-check"
    _attr_should_poll = False
    _attr_attribution = "GVH Árfigyelő"

    def __init__(self, hass, entry):
        self.service = hass.data[STORE]
        self._attr_unique_id = f"{entry.unique_id}_best"
        self._attr_name = "Árfigyelő legjobb kosár" if HUNGARIAN else "Árfigyelő best cart"

    async def async_added_to_hass(self):
        self.service.listeners.add(self.async_write_ha_state)
        self.async_on_remove(lambda: self.service.listeners.discard(self.async_write_ha_state))

    @property
    def available(self):
        return self.service.report is not None

    @property
    def native_value(self):
        best = (self.service.report or {}).get("best")
        return best["total"] if best else 0 if self.service.report else None

    @property
    def extra_state_attributes(self):
        report = self.service.report or {}
        if not report:
            return {}
        best = report["best"] or {"shops": [], "count": 0, "net": 0, "estimates": 0}
        trip = report["deals"][0] if report["alert"] else {"chain": None, "net": 0}
        daily = next(iter(report.get("suggestions", [])), {})
        return {"suggested_shop": daily.get("chain"), "suggested_total_huf": daily.get("total"),
                "suggested_saving_huf": daily.get("net"), "suggested_items": len(daily.get("lines", [])),
                "shops": best["shops"], "items": best["count"], "saving_huf": best["net"],
                "without_todays_price": best["estimates"], "worth_a_trip": trip["chain"],
                "trip_saving_huf": trip["net"], "prices_are_current": report["live"]}
