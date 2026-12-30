"""One entry for the whole shopping planner. Products are managed on the Árfigyelő page."""
from homeassistant import config_entries

from . import DOMAIN

TITLE = "Árfigyelő · Kosár"


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_import(self, data):
        """Started by the integration itself when an older version is upgraded."""
        return await self.create()

    async def async_step_user(self, user_input=None):
        await self.async_set_unique_id("shopping_basket")
        self._abort_if_unique_id_configured()
        if user_input is None:
            return self.async_show_form(step_id="user")
        return await self.create()

    async def create(self):
        await self.async_set_unique_id("shopping_basket")
        self._abort_if_unique_id_configured()
        return self.async_create_entry(title=TITLE, data={"basket": True})
