"""Authenticated Home Assistant sidebar and read-only history command."""
from pathlib import Path
from homeassistant.components import panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from . import DOMAIN
from .series import read_dashboard

from .shopping import STORE, Shopping, shopping_plan, search, tracked, web_search, find_products

JS_PATH = "/gvh-arfigyelo-static/panel-0.8.0.js"


async def register(hass):
    hass.data[STORE]=Shopping(hass)
    websocket_api.async_register_command(hass, shopping_plan)
    websocket_api.async_register_command(hass, search)
    websocket_api.async_register_command(hass, web_search)
    websocket_api.async_register_command(hass, find_products)
    await hass.http.async_register_static_paths([
        StaticPathConfig(JS_PATH, str(Path(__file__).with_name("panel.js")), False)
    ])
    websocket_api.async_register_command(hass, dashboard)
    await panel_custom.async_register_panel(
        hass, frontend_url_path="gvh-history", webcomponent_name="gvh-history-panel",
        sidebar_title="Árfigyelő", sidebar_icon="mdi:chart-line",
        module_url=JS_PATH, embed_iframe=False, require_admin=False)


@websocket_api.websocket_command({"type": "gvh_arfigyelo/history"})
@websocket_api.require_admin
@websocket_api.async_response
async def dashboard(hass, connection, msg):
    service = hass.data[STORE]
    report = await service.refresh()
    files = {(w["chain"], w["pid"]): w.get("file") for w in report["settings"]["watch"]}
    watches = [(files.get((chain, pid)) or f"g{n}", pid, chain, name, report["live"])
               for n, ((chain, pid), name) in enumerate(tracked(report, report["settings"]["watch"]).items())]
    response = await hass.async_add_executor_job(
        read_dashboard, Path(hass.config.path(DOMAIN)), watches)
    if service.history:
        response["items"]=[i for i in response["items"] if i["kind"]=="gvh"] + service.history
        response["skipped"]=0
    connection.send_result(msg["id"], response)
