# Home Assistant Add-on: Cantina Assistant

![version][version-badge]
![license][license-badge]

A wine cellar tracker that runs directly in your Home Assistant sidebar.

## About

Cantina Assistant manages your whole wine collection from within Home
Assistant. Photograph the front and the back label and let AI fill in the
details, search Vivino to import wines with ratings and pricing, or type
everything in yourself.

It is based on [Wine Tracker](https://github.com/xenofex7/ha-wine-tracker) by
xenofex7 and can be installed next to it.

**Key features:**

- AI label recognition from the front and the back label, with lot code and
  bottling date (Anthropic, OpenAI, OpenRouter, Ollama, MiniMax, Mistral or any
  OpenAI-compatible server)
- Cellar map of shelves, wine fridges and crates, built from photos of the
  cellar
- Up to 8 photos per wine and linked vintages of the same wine
- Vivino search with direct import and a regional fallback chain for
  country-specific labels
- AI sommelier page with image upload, persistent history, full cellar CRUD
  and editable AI instructions
- Maturity graph, taste profile and food pairings, auto-filled on every AI add
- Cellar view modes: Cards, List, Grid and a sortable Table view
- Advanced filter with AND-combined conditions over every field, saved as
  reusable presets
- Activity timeline of wines added, consumed, restocked and removed
- Statistics with donut charts, stock history, total liters and value overview
- Origin maps: a 3D globe, Europe or a single country by wine region
- Backup and restore as a ZIP with JSON, CSV and images
- Seven themes with dark and light mode, seven languages (DE, EN, FR, IT, ES,
  PT, NL)
- Bottle formats from Piccolo to Nebuchadnezzar, star ratings, drink windows
  and storage locations

Data is stored locally under `/share/cantina-assistant/` and preserved across
updates and restarts.

[version-badge]: https://img.shields.io/badge/version-v1.11.0--cantina.1-blue.svg
[license-badge]: https://img.shields.io/badge/license-MIT-green.svg
