# Precipitation card: design

**Why:** show the nowcast as a graph right after installing the integration, without a separate chart card and pasted code.

## Behaviour
- Filled area graph of precipitation rate (mm/h) for the forecast period (about 90 minutes), with labelled value and time axes.
- Hover or tap shows the exact time and rate.
- Headline: "Rain in 15 min", "Stops in 20 min", or "No precipitation next 90 minutes".
- When dry, the card keeps the same size.
- The value scale has a minimum range, so drizzle does not look like a downpour.
- "Radar unavailable" replaces the graph when radar coverage is down. Missing data is never drawn as zero.
- Follows the light or dark theme. Tapping the headline opens the weather entity.
- Listed in the card picker. Visual editor for entity and title only.
- README leads with this card; the apexcharts example stays as an alternative.

## Non-goals
Graphing temperature, wind or humidity; changing how the forecast is fetched.

## Approaches
1. **Card shipped inside the integration (picked):** one install, versions always match. The integration must serve and load the script.
2. Separate HACS dashboard repository: conventional for cards, but a second install.
3. Only document third-party chart cards: no code, but that is today's problem.

## Builder's calls
Plain JavaScript with hand-drawn SVG: no build step and no dependencies. Data comes from the entity's existing attributes.
