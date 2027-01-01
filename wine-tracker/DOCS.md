# Home Assistant App: Cantina Assistant

<p align="center">
  <img src="https://raw.githubusercontent.com/lobbianilab/cantina-assistant/main/logo.png" alt="Cantina Assistant logo" width="128">
</p>

![version][version-badge]

Cantina Assistant manages your wine cellar from label photo to tasting note,
directly in your Home Assistant sidebar. Photograph the front and the back
label and let AI fill in the details, search Vivino for ratings and prices, map
your shelves from photos of the cellar, and ask the AI sommelier to add, edit
or delete wines straight from the chat.

It is based on [Wine Tracker](https://github.com/xenofex7/ha-wine-tracker) by
xenofex7 and can be installed next to it: the two add-ons keep their data
apart.

## Screenshots

The wines in the screenshots are invented sample data with drawn bottles.

<p align="center">
  <img src="https://raw.githubusercontent.com/lobbianilab/cantina-assistant/main/assets/270101_cellar_screen.jpg" alt="Cellar overview with wine cards" width="800">
</p>
<p align="center">
  <img src="https://raw.githubusercontent.com/lobbianilab/cantina-assistant/main/assets/270101_wine_details_screen.jpg" alt="Wine details with linked vintages, lot code, bottling date and place on the cellar map" width="800">
</p>
<p align="center">
  <img src="https://raw.githubusercontent.com/lobbianilab/cantina-assistant/main/assets/270101_cellar_map_screen.jpg" alt="Cellar map with a rack and the wines in it" width="800">
</p>
<p align="center">
  <img src="https://raw.githubusercontent.com/lobbianilab/cantina-assistant/main/assets/270101_origin_map_screen.jpg" alt="Map of Europe with the wine regions the bottles come from" width="800">
</p>
<p align="center">
  <img src="https://raw.githubusercontent.com/lobbianilab/cantina-assistant/main/assets/270101_label_scan_screen.jpg" alt="Label scan on a phone asking for the back label, with a button to skip it" width="320">
</p>

## Features

- **Wine cards** with photo, vintage, type, region, grape variety, rating and notes
- **Up to 8 photos per wine** - front label, back label, full bottle (with a bottle-shaped crop) or generic, with a cover of your choice
- **AI wine label recognition** fills in all fields, including maturity phases, taste profile and food pairings (Anthropic, OpenAI, OpenRouter, Ollama, MiniMax, Mistral)
- **Front and back label in one scan** - on a phone the scan takes the front label, then the back label (can be skipped), with a live camera in the page over HTTPS; it reads lot code and disgorgement date, shows the bottling date when the lot code carries one, turns photos upright and only fills in a vintage that is printed on the bottle
- **Optional web search for grape varieties** - with OpenRouter, Settings > AI can switch on a web search that fills in the grape varieties when the label does not name them (about 0.1 cent per search)
- **AI sommelier on its own page with full cellar CRUD** - chats and the wines in stock in a sidebar; ask about your cellar, upload label photos, and add, edit or delete wines from the conversation, each change shown as a card you confirm before it is saved; sessions persist
- **Transparent AI context** - Settings > Sommelier shows the full text sent to the AI provider and lets you edit the instructions that shape the answers and choose which wine details are included
- **Vivino wine search** - search the full catalogue by name (same index as Vivino's own search bar), see ratings and region, and import directly; a digits-only query loads that exact wine by its Vivino ID
- **Vivino ID management** - view, edit and test Vivino wine links in the edit modal
- **Reload missing data** - re-analyze wines with incomplete fields via AI or Vivino; with a Vivino ID set, exactly that wine is loaded and the ID is never overwritten
- **Cellar map** - shelves, wine fridges and crates as rows of places, built from 1-4 photos of the cellar with one AI request; bottles with a readable label are linked to their wine, the others are completed with a tap
- **Linked vintages** - vintages of the same wine know each other, are shown in the wine details and can be grouped in the cellar views
- **Star rating** (1-5), quick `+`/`-` quantity buttons and wine duplication
- **Bottle format** from Piccolo (0.1875 l) to Nebuchadnezzar (15 l), auto-detected by AI
- **Cellar view modes** - Cards, List, Grid and a sortable Table view with responsive columns
- **Quick filter** by wine type, vintage year and grape variety
- **Advanced filter** - AND-combined conditions across every field, with text, number, choice and drink-window operators and autocomplete in the inputs
- **Filter presets** - save a filter set under a name, reuse it later, and make the advanced filter the default one
- **Activity timeline** - chronological log of wines added, consumed, restocked and removed
- **Maturity graph** - AI-generated bell curve from Youth to Maturity, Peak and Decline, with a "Today" marker
- **Taste profile and food pairings** - AI-generated body/tannin/acidity/sweetness bars and matching dishes in your language
- **Drink window** (from/until year) with AI estimation
- **Purchase price** with configurable currency
- **Autocomplete** for region, grape variety, purchase source and storage location
- **Origin maps** - an interactive 3D globe, a map of Europe or a single country by wine region
- **Statistics** for the bottles in stock - drinking status with an "open first" list, drink window chart, stock history with monthly ins and outs and a supply forecast, types and regions, value overview and wines with missing details
- **Backup and restore** - export the whole cellar as a ZIP (JSON + CSV + images) and import it back with a duplicate preview
- **7 themes** with dark and light mode
- **7 languages**: DE, EN, FR, IT, ES, PT, NL
- **REST API** at `/api/summary` for HA sensor integration
- **Fully responsive** - desktop, tablet and mobile

## Configuration

Currency and language are set on the Home Assistant add-on configuration page.

> **Recommended: configure AI inside the app.** **Settings -> AI provider**
> offers a provider picker, model lists loaded from the provider, masked key
> fields and a connection test. Values saved there are stored in the database
> and override both these add-on options and any environment variables. The AI
> options below remain available as an alternative; API keys are masked on the
> configuration page.

### General

| Option | Default | Description |
|--------|---------|-------------|
| `currency` | `CHF` | Currency shown with prices, e.g. `CHF`, `EUR`, `USD`. |
| `language` | `de` | UI language: `de`, `en`, `fr`, `it`, `es`, `pt`, `nl` |

### AI Provider (optional)

Pick one AI provider and configure its API key and model. The AI is used for
label recognition, the cellar map from photos, maturity/taste/food enrichment and
the sommelier chat.

| Option | Default | Description |
|--------|---------|-------------|
| `ai_provider` | `none` | `none`, `anthropic`, `openai`, `openrouter`, `ollama`, `minimax`, `mistral`, `openai_compatible` |
| `anthropic_api_key` | _(empty)_ | Claude API key from [console.anthropic.com](https://console.anthropic.com) |
| `anthropic_model` | `claude-opus-4-8` | Anthropic model identifier |
| `openai_api_key` | _(empty)_ | OpenAI API key from [platform.openai.com](https://platform.openai.com) |
| `openai_model` | `gpt-5.5` | OpenAI vision model |
| `openrouter_api_key` | _(empty)_ | OpenRouter API key from [openrouter.ai](https://openrouter.ai) |
| `openrouter_model` | `anthropic/claude-opus-4.8` | Any vision-capable OpenRouter model |
| `ollama_host` | `http://localhost:11434` | Local Ollama server URL |
| `ollama_model` | `llama3.2-vision` | Local Ollama vision model |
| `minimax_api_key` | _(empty)_ | MiniMax API key from [platform.minimaxi.com](https://platform.minimaxi.com) |
| `minimax_model` | `MiniMax-M3` | MiniMax model, vision-capable despite the name |
| `mistral_api_key` | _(empty)_ | Mistral API key from [console.mistral.ai](https://console.mistral.ai) |
| `mistral_model` | `mistral-medium-latest` | Mistral model, use a Pixtral model for label recognition |
| `openai_compatible_base_url` | _(empty)_ | Base URL of any OpenAI-compatible API, e.g. `http://localhost:11434/v1` (Ollama), LM Studio, vLLM |
| `openai_compatible_api_key` | _(empty)_ | Optional - many local servers need no key |
| `openai_compatible_model` | _(empty)_ | Model identifier as the server expects it |
| `chat_model` | _(empty)_ | Separate model for the sommelier chat only. Empty means the chat uses the provider model above. |

> **Tip:** Ollama runs fully local and requires no API key. Pull a vision model
> (`ollama pull llama3.2-vision`) and point `ollama_host` at your Ollama server.

### Sidebar visibility for non-admin users

Home Assistant only shows add-on ingress panels to users with admin rights.
This is enforced by Home Assistant itself and cannot be changed by the add-on.
If other household members should use Cantina Assistant, run it in
[standalone Docker mode](https://github.com/lobbianilab/cantina-assistant#docker-standalone)
with per-user logins, including view-only (readonly) accounts.

## Data Persistence

All data (SQLite database + photos) is stored under `/share/cantina-assistant/` -
preserved across add-on updates, restarts and Home Assistant updates. The folder
of an installed Wine Tracker, `/share/wine-tracker/`, is never touched.

Back up before updating: **Settings -> Data -> Export backup** writes a ZIP
with the database, a CSV, the cellar map and all images, which **Settings -> Data -> Import**
reads back with a duplicate preview.

## Home Assistant Sensor (Optional)

```yaml
sensor:
  - platform: rest
    name: "Wine Stock"
    resource: "http://localhost:5052/api/summary"
    value_template: "{{ value_json.total_bottles }}"
    unit_of_measurement: "bottles"
    json_attributes:
      - by_type
    scan_interval: 3600
```

## Documentation

See the full documentation on
[GitHub](https://github.com/lobbianilab/cantina-assistant).

[version-badge]: https://img.shields.io/badge/version-v1.11.0--cantina.2-blue.svg
