"""The best cart as a normal Home Assistant to-do list, so everyone at home can use it on the phone."""
from __future__ import annotations
from uuid import uuid4
from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.exceptions import HomeAssistantError
from .generic import GROUPS, HUNGARIAN, LEVELS, find, wish
from .shopping import STORE

UNITS = {"roll": "tekercs", "pack": "csomag"}
DONE, OPEN = TodoItemStatus.COMPLETED, TodoItemStatus.NEEDS_ACTION


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([ShoppingList(hass, entry)])


def number(value):
    return f"{value:g}".replace(".", ",")


def amount(line):
    if line["loose"] or (line["unit"] == "kg" and line["size"] == 1):
        return f"{number(line['actual'])} kg"
    return f"{number(line['count'])} ×"


class ShoppingList(TodoListEntity):
    _attr_icon = "mdi:cart-outline"
    _attr_should_poll = False
    _attr_supported_features = (TodoListEntityFeature.CREATE_TODO_ITEM | TodoListEntityFeature.UPDATE_TODO_ITEM |
                                TodoListEntityFeature.DELETE_TODO_ITEM)

    def __init__(self, hass, entry):
        self.service = hass.data[STORE]
        self.hungarian = HUNGARIAN
        self._attr_unique_id = f"{entry.unique_id}_list"
        self._attr_name = "Árfigyelő lista" if self.hungarian else "Árfigyelő list"
        self.ticked = {}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.service.listeners.add(self.async_write_ha_state)
        self.async_on_remove(lambda: self.service.listeners.discard(self.async_write_ha_state))

    @property
    def available(self):
        return self.service.report is not None

    @property
    def todo_items(self):
        report = self.service.report
        if not report:
            return None
        self.ticked = {k: v for k, v in self.ticked.items() if v[0] == report["day"]}
        hu, result, open_keys = self.hungarian, [], set()
        for stop in (report["best"] or {}).get("stops", []):
            for x in stop["lines"]:
                price = f"{x['cost']} Ft" + (f" ({x['card']})" if x.get("card") else "") + (" (legutóbbi ár)" if hu else " (last price)") * x["estimate"]
                open_keys.add(x["item"])
                result.append(TodoItem(uid=x["item"], status=OPEN,
                                       summary=f"{stop['chain']}: {x['name']}, {amount(x)}",
                                       description=" · ".join(filter(None, (GROUPS[x["group"]][0 if hu else 1], LEVELS[x["want"]][0 if hu else 1]
                                                                                    if x["want"] else "", price)))))
        # You asked for it, but it is in no shop of this cart: show it anyway, so that nothing gets lost.
        for x in report["groups"]:
            if x.get("added") and x["key"] not in open_keys:
                open_keys.add(x["key"])
                result.append(TodoItem(uid=x["key"], status=OPEN,
                                       summary=f"{x['fix']['shop'] + ': ' if x['fix'] and x['fix']['shop'] else ''}{x['label'] if hu else x['en']}, {number(x['quantity'])} {UNITS.get(x['unit'], x['unit']) if hu else x['unit']}",
                                       description=self.elsewhere(x)))
        result += [TodoItem(uid=x["uid"], summary=x["text"], status=DONE if x["done"] else OPEN)
                   for x in report["settings"]["own"]]
        return result + [TodoItem(uid=k, summary=text, status=DONE)
                         for k, (_, text) in self.ticked.items() if k not in open_keys]

    def elsewhere(self, item):
        if not item["offers"] and item["fix"]:
            return "Mai ára nincs" if self.hungarian else "No price today"
        if not item["offers"]:
            return "Ebben a minőségben ma sehol nincs ára" if self.hungarian else "No shop has a price at this quality today"
        o = item["offers"][0]
        few = f" ({o['shops']}/{o['all_shops']} {'üzlet' if self.hungarian else 'stores'})" if o["all_shops"] else ""
        if o["source"] == "web":
            few = " (webáruházi ár)" if self.hungarian else " (web shop price)"
        return f"{'Itt van' if self.hungarian else 'Available at'}: {o['chain']}{few}, {o['name']}, {o['cost']} Ft"

    async def change(self, **edit):
        try:
            await self.service.refresh(edit=edit)
        except (ValueError, OSError, TypeError) as exc:
            raise HomeAssistantError("A bevásárlólista mentése nem sikerült") from exc

    async def async_create_todo_item(self, item):
        # "2 kg sertéscomb magas" becomes a priced item in the right shop. Anything else stays plain text.
        clean, shop, words = wish(item.summary or "")
        if hit := find(clean):
            key, quantity, level = hit
            edit = dict(action="add", key=key, value=quantity or 0) | {a: b for a, b in (
                ("level", level), ("shop", shop), ("words", words)) if b}
            await self.change(**edit)
            self.ticked.pop(key, None)
            self.async_write_ha_state()
            return
        await self.change(action="own", key="own_" + uuid4().hex[:12], value=item.summary or "")

    async def async_update_todo_item(self, item):
        now = next((x for x in self.todo_items or [] if x.uid == item.uid), None)
        if now is None:
            raise HomeAssistantError("Ez a sor már nincs a listán")
        if item.uid.startswith("own_"):
            await self.change(action="own", key=item.uid, value=item.summary or now.summary, done=item.status == DONE)
        elif item.status is not None and item.status != now.status:
            # Set before the refresh, so that the ticked line does not vanish and come back.
            if item.status == DONE:
                self.ticked[item.uid] = (self.service.report["day"], now.summary)
            else:
                self.ticked.pop(item.uid, None)
            await self.change(action="bought", key=item.uid, value=item.status == DONE)

    async def async_delete_todo_items(self, uids):
        for uid in uids:
            if uid.startswith("own_"):
                await self.change(action="own", key=uid, value="")
            elif uid in self.ticked:
                self.ticked.pop(uid)      # "remove completed": the purchase stays recorded
                self.async_write_ha_state()
            else:
                await self.change(action="drop", key=uid, value=True)
