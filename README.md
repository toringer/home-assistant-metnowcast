[![home-assistant-metnowcast](https://img.shields.io/github/release/toringer/home-assistant-metnowcast.svg?1)](https://github.com/toringer/home-assistant-metnowcast)
[![Validate with hassfest](https://github.com/toringer/home-assistant-metnowcast/workflows/Validate%20with%20hassfest/badge.svg)](https://github.com/toringer/home-assistant-metnowcast/actions/workflows/hassfest.yaml)
[![HACS Validation](https://github.com/toringer/home-assistant-metnowcast/actions/workflows/validate_hacs.yaml/badge.svg)](https://github.com/toringer/home-assistant-metnowcast/actions/workflows/validate_hacs.yaml)
[![Maintenance](https://img.shields.io/maintenance/yes/2027.svg)](https://github.com/toringer/home-assistant-metnowcast)
[![home-assistant-metnowcast_downloads](https://img.shields.io/github/downloads/toringer/home-assistant-metnowcast/total)](https://github.com/toringer/home-assistant-metnowcast)
[![home-assistant-metnowcast_downloads](https://img.shields.io/github/downloads/toringer/home-assistant-metnowcast/latest/total)](https://github.com/toringer/home-assistant-metnowcast)

# Met.no Nowcast component for Home Assistant

Add precipitation nowcast to your Home Assistant. This component will add a weather sensor with data from the [met.no](https://www.met.no/) precipitation [nowcast](https://api.met.no/weatherapi/nowcast/2.0/documentation) service.

Only available for locations in the Nordic area with radar coverage.

## Entities

Each location gets:

| Entity | Description |
| --- | --- |
| Weather | Current weather, including what the temperature feels like and the UV index, and precipitation for every five minutes |
| Precipitation expected | On when there is precipitation now or in the next 90 minutes |
| Time to precipitation | Minutes until precipitation. 0 during precipitation, and unknown when none is expected |
| Time to dry | Minutes until the precipitation that is falling now stops, also for a short break. Unknown when it is dry, or when it does not stop in the next 90 minutes |
| Precipitation next 90 minutes | Total amount in mm, the same as on the card. Unknown when part of the forecast is missing |

Precipitation expected, time to precipitation, time to dry and precipitation next 90 minutes are made for automations and are updated every minute. They are unknown when there is no radar data.

The UV index is for a clear sky, as met.no does not take clouds into account.

The forecast is fetched from met.no every seven minutes. The `weather.get_forecasts` action returns precipitation as the amount in mm for each five minutes. The `forecast_json` attribute of the weather entity has the rate in mm/h.

## Installation

Requires Home Assistant 2026.3 or newer.

- Open the Marketplace in Home Assistant. Before Home Assistant 2026.11, install [HACS](https://hacs.xyz/) and use that instead.
- Add the URL of this repository as a custom repository, with the type integration.
- Search for and install the Met.no Nowcast integration.
- Restart Home Assistant if it asks you to.

## Configuration

[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=metnowcast)

Go to **Settings > Devices & services > Add integration**, search for **Met.no Nowcast**, and choose a name and a location on the map. Repeat this for every location you want.

To rename or move a location, select **Reconfigure** in its menu. It keeps its entities.

## Removal

- Go to **Settings > Devices & services > Met.no Nowcast** and delete every location.
- Remove the integration in the Marketplace, or in HACS, and restart Home Assistant.
- Remove the cards from your dashboards.

## Display precipitation

The integration includes a dashboard card that graphs precipitation for the next 90 minutes.

<img src="precipitation_card.png" alt="Precipitation card" width="336">

- Edit your dashboard, select **Add card** and search for **Met.no Nowcast precipitation**.
- If the card is not listed, reload the browser page. The card becomes available once you have added a location.

Or configure it in YAML. Replace `<entity_id>` with your entity id. `title` and `layout` are optional. The title is the name of the location if you leave it out.

```
type: custom:metnowcast-card
entity: <entity_id>
title: Precipitation
layout: graph
```

The heading also shows the total amount for the next 90 minutes. Hover over or tap the graph to see the exact time and rate.

### Compact layout

Choose **Compact** as the layout, or set `layout: compact` in YAML, for a smaller card with one block for every five minutes.

<img src="precipitation_card_compact.png" alt="Compact precipitation card" width="336">

The colour of a block shows the highest rate in those five minutes: below 0.5, from 0.5, from 2 and from 5 mm/h. Grey is dry, and a dashed outline means that data is missing.

## Demo data

Demo data makes it easier to build dashboards and test automations when the weather does not cooperate. Go to **Settings > Devices & services > Met.no Nowcast**, select the gear icon (**Configure**) on the location and choose:

| Option | Forecast |
| --- | --- |
| Off | Real data from met.no |
| Rain on the way | Dry now, rain in 20 minutes |
| Rain stopping | Rain now, stops in 30 minutes |
| Snow on the way | Dry now, snow in 20 minutes |
| Dry | No precipitation |
| Radar unavailable | No radar data |

The times are always counted from now. To trigger an automation, switch from one option to another, for example from **Dry** to **Rain on the way**.

The location keeps its entity, so nothing needs to be changed when you turn demo data off. Automations using the location will react to the demo data while it is on. The card then shows **Demo**, and the `demo_data` attribute holds the chosen option (`off` for real data).

Locations named `debug` used to get random data. They are switched to **Rain on the way** when you upgrade, and the name no longer has a special meaning.

## Data and license

The data comes from [MET Norway](https://www.met.no/en) and is licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The rate is converted to an amount in the forecast of the weather entity. See the [terms of service](https://api.met.no/doc/TermsOfService) of met.no.

This integration is not made or endorsed by MET Norway.
