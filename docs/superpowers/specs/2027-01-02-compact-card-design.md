# Compact card and more values: design

**Why:** a card that can be read at a glance on phones and wall panels, and use of values met.no already sends.

## Behaviour
- The card has a layout option: Graph (default) or Compact.
- Compact shows one block for every five minutes of the next 90, coloured by the highest rate in the block.
- The headline adds the total amount in mm, in both layouts.
- The amount is left out when part of the forecast is missing. Missing blocks are outlined, never shown as dry.
- The weather entity has the feels like temperature and the UV index. They do not depend on the radar. They are not sensors, since Home Assistant has standard fields for them on weather entities.
- New sensor for each location: precipitation in the next 90 minutes in mm, calculated like the amount on the card.

## Non-goals
Changing how precipitation type or the limit for precipitation is decided; sensors for peak or dry period.

## Approaches
1. **Layout option on the existing card (picked):** shares texts, messages and tooltip.
2. Separate card: a second entry in the card picker and duplicated logic.

## Builder's calls
- Colour limits are 0.5, 2 and 5 mm/h, in one blue hue with separate steps for light and dark themes.
- The UV index is for a clear sky, since that is the only one met.no sends.
