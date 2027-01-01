# Demo data: design

**Why:** building dashboards and automations is easier with data to look at. Today a location must be named `debug`, which gives random rates that change on every update and never show dry weather, a countdown or a radar outage.

## Behaviour
- Each location has a **Demo data** option under Configure: Off (default), Rain on the way (in 20 min), Rain stopping (in 30 min), Snow on the way (in 20 min), Dry, Radar unavailable.
- The same entity is used, so dashboards and automations need no changes when demo data is turned off.
- Values are fixed and relative to now. Condition and `has_precipitation` follow the scenario.
- The entity has a `demo_data` attribute, and the card shows "Demo".
- Existing locations named `debug` are moved to "Rain on the way" once. The name then has no special meaning.

## Approaches
1. **Option on each location (picked).** Downside: real automations on that location also react while it is on.
2. Separate demo location: real data is never affected, but entities must be swapped afterwards.
3. Action that sets demo data for a limited time: turns itself off, but is hard to discover.

## Builder's calls
- `demo.py` returns data in Met.no's format and the coordinator uses it instead of calling the API, so everything after that is shared with real data.
- Demo data refreshes every minute, so the countdown stays close to fixed.
