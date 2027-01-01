# Cantina Assistant - Home Assistant Add-on & Docker Standalone

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/icon_dark.png">
    <img src="assets/icon_bright.png" alt="Cantina Assistant logo" width="160">
  </picture>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/version-v1.11.0--cantina.3-blue.svg" alt="version">
  <img src="https://img.shields.io/badge/license-MIT-green.svg" alt="license">
  <img src="https://img.shields.io/badge/Home%20Assistant-Add--on-41BDF5.svg?logo=homeassistant&logoColor=white" alt="home assistant add-on">
  <img src="https://img.shields.io/badge/Docker-standalone-2496ED.svg?logo=docker&logoColor=white" alt="docker">
  <img src="https://img.shields.io/github/last-commit/lobbianilab/cantina-assistant?logo=github" alt="last commit">
</p>

Cantina Assistant manages your wine cellar from label photo to tasting note.
Photograph the front and the back label and let AI fill in the details, search
Vivino to import ratings and prices, map your shelves from photos of the cellar,
then track bottles, drink windows and value over time. It runs as a Home
Assistant add-on in the HA sidebar, or as a standalone Docker container with its
own logins.

## Origin and credits

Cantina Assistant is based on [Wine Tracker](https://github.com/xenofex7/ha-wine-tracker)
by [xenofex7](https://github.com/xenofex7), version 1.11.0, and would not exist
without it: the app, its design and most of what is described below are his work
and that of the Wine Tracker contributors, whose commits are kept in this
repository's history. Both projects are under the MIT license; `LICENSE` keeps
the original copyright notice.

It started as a set of changes for Wine Tracker. Two of them are open there as
pull requests ([#45](https://github.com/xenofex7/ha-wine-tracker/pull/45),
several photos per wine, and
[#46](https://github.com/xenofex7/ha-wine-tracker/pull/46), an import fix).
The rest grew into a direction of its own, so it continues here as a separate
project with its own name, add-on slug, port and data folder. It can be
installed next to Wine Tracker on the same Home Assistant without the two
touching each other's data.

What Cantina Assistant adds to Wine Tracker 1.11.0:

- **Front and back label in one scan.** On a phone the scan takes the front
  label, then the back label (which can be skipped), and reads both in a single
  AI request. It also reads the lot code and the disgorgement date, shows the
  bottling date when the lot code carries one, turns photos upright and only
  fills in a vintage that is printed on the bottle.
- **Optional web search for grape varieties.** With OpenRouter, a web search can
  fill in the grape varieties when the label does not name them.
- **Cellar map.** Shelves, wine fridges and crates as rows of places, built
  from one to four photos of the cellar with a single AI request. Bottles whose
  label can be read are linked to their wine, the others stay "unidentified"
  until you assign them with a tap.
- **Several photos per wine.** Up to eight: front label, back label, full
  bottle (with a bottle-shaped crop) or generic, with a cover of your choice.
- **Linked vintages.** Vintages of the same wine stay separate wines but know
  each other, and can be grouped in the cellar views.
- **Origin map.** Next to the globe, a map of Europe or of a single country
  divided into its wine regions.
- **Smaller changes.** Compact grid tiles, an import that no longer takes
  vintages of the same wine for duplicates, and a backup that includes the
  cellar map.

Other work this project builds on:

- The JavaScript libraries and icons bundled under
  `wine-tracker/app/static/` (Lucide, cobe, phenomenon, marked, DOMPurify), each
  with its license file next to it.
- Country and region borders from [Natural Earth](https://www.naturalearthdata.com/)
  (public domain), prepared with `scripts/build-map.py`.

<details>
<summary>Table of contents</summary>

- [Screenshots](#screenshots)
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Updating](#updating)
- [Configuration](#configuration)
- [Usage](#usage)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [License](#license)

</details>

## Screenshots

The wines in the screenshots are invented sample data with drawn bottles.

<p align="center">
  <img src="assets/270101_cellar_screen.jpg" alt="Cellar overview with wine cards" width="800">
</p>
<p align="center">
  <img src="assets/270101_wine_details_screen.jpg" alt="Wine details with linked vintages, lot code, bottling date and place on the cellar map" width="800">
</p>
<p align="center">
  <img src="assets/270101_cellar_map_screen.jpg" alt="Cellar map with a rack and the wines in it" width="800">
</p>
<p align="center">
  <img src="assets/270101_origin_map_screen.jpg" alt="Map of Europe with the wine regions the bottles come from" width="800">
</p>
<p align="center">
  <img src="assets/270101_label_scan_screen.jpg" alt="Label scan on a phone asking for the back label, with a button to skip it" width="320">
</p>

## Features

### Wine management

- Wine cards with photo, vintage, type, region, grape variety, rating and notes
- Up to 8 photos per wine, straight from your phone: front label, back label,
  full bottle (with a bottle-shaped crop) or generic, with a cover of your choice
- Star rating (1-5) and quick `+`/`-` quantity buttons on the card
- Duplicate a wine when only the vintage changes; vintages of the same wine are
  linked, shown in the wine details and optionally grouped in the views
- Lot code and, for sparkling wines, disgorgement date, with the bottling date
  read from the lot code when it carries one
- Bottle formats from Piccolo (0.1875 l) to Nebuchadnezzar (15 l)
- Empty bottles stay as placeholders, toggle to hide them
- Drink window (from/until year) and purchase price in your currency
- Autocomplete for region, grape variety, purchase source and storage location

### Cellar map

- A page of its own (`/cellar`) with shelves, wine fridges and crates as rows of
  places
- "Photograph the cellar" builds the map from 1-4 photos with one AI request
- Bottles with a readable label are linked to their wine; the others are marked
  as unidentified and completed with a tap
- A camera button above the "+" opens the quick actions on the wine list
- Included in the backup and restored on import

### AI and integrations

- AI label recognition fills in all fields, including maturity phases, taste
  profile and food pairings (Anthropic, OpenAI, OpenRouter, Ollama, MiniMax,
  Mistral and any OpenAI-compatible server)
- Front and back label in one scan, with a live camera in the page over HTTPS
  and the device camera otherwise
- Optional web search for the grape varieties a label leaves out (OpenRouter)
- Vivino search by name across the full catalogue (same index as Vivino's
  own search bar), with ratings and region; a digits-only query loads that
  exact wine by its Vivino ID
- Vivino ID management: view, edit and test the wine link in the edit modal
- Reload missing data: re-analyze incomplete wines via AI or Vivino; with a
  Vivino ID set, exactly that wine is loaded and the ID is never overwritten
- AI sommelier on its own page with full cellar CRUD: chats and the wines in
  stock in a sidebar, ask about your cellar, upload label photos, add, edit
  and delete wines from the conversation, with persistent chat history.
  Every change the AI proposes appears as a card and is only saved once you
  confirm it
- Transparent AI context: Settings > Sommelier shows the full text sent to
  the AI provider and lets you edit the instructions that shape the answers
  and choose which wine details are included
- Maturity graph as an AI-generated bell curve (Youth, Maturity, Peak, Decline)
- Taste profile and food pairings as body/tannin/acidity/sweetness bars with
  matching dishes

### Views, filters and statistics

- Four cellar view modes: Cards, List, Grid and a sortable Table view
- Quick filter by wine type, vintage and grape variety
- Advanced filter: AND-combined conditions across every field, with text,
  number, choice and drink-window operators and autocomplete in the inputs
- Save filter sets as presets, and make the advanced filter the default one
- Activity timeline of wines added, consumed, restocked or removed
- Where the wines come from: an interactive 3D globe, a map of Europe or a
  single country by wine region, chosen automatically or by hand
- Statistics for the bottles in stock: drinking status with an "open first"
  list, drink window chart, stock history with monthly ins and outs and a
  supply forecast, types and regions, value overview and wines with missing
  details

### Platform

- Seven themes, each with a dark and a light mode
- Seven languages: German, English, French, Italian, Spanish, Portuguese, Dutch
- Fully responsive, with a hamburger menu on narrow viewports
- Home Assistant ingress: embedded in the HA sidebar
- REST API at `/api/summary` for HA sensors
- Backup and restore: export the cellar as a ZIP (JSON + CSV + images) and
  import it back with a duplicate preview
- Per-user logins with read-only accounts in Docker standalone mode

## Requirements

- Home Assistant with the Supervisor (HA OS or Supervised) for the add-on, on
  aarch64, amd64, armhf, armv7 or i386
- Docker 24+ with Compose v2 for the standalone container
- An API key for one AI provider, only if you want label recognition, the
  cellar map from photos and the sommelier chat. Ollama runs locally and needs
  no key.
- Everything else, including Vivino search, works without an account

## Installation

### Home Assistant add-on

[![Add Repository to My Home Assistant][my-ha-badge]][my-ha-url]

Or add it manually:

1. Go to **Settings -> Add-ons -> Add-on Store**
2. Top right: **... -> Repositories**
3. Add `https://github.com/lobbianilab/cantina-assistant`
4. **Cantina Assistant** appears in the store
5. Click **Install**, then **Start**

Home Assistant builds the add-on on your machine, so the first installation
takes a few minutes. The add-on opens in the HA sidebar under
**Cantina Assistant**.

Coming from Wine Tracker? The two add-ons are independent. To bring your cellar
over, export a backup in Wine Tracker (**Settings -> Data -> Export backup**) and
import the ZIP in Cantina Assistant.

### Docker standalone

The image is published on the GitHub Container Registry as
`ghcr.io/lobbianilab/cantina-assistant`, for amd64 and arm64. Each release is
tagged with its version (for example `1.11.0-cantina.3`); `latest` follows the
newest release.

Download the compose file and start the container:

```bash
curl -O https://raw.githubusercontent.com/lobbianilab/cantina-assistant/main/docker/docker-compose.yml
docker compose up -d
```

Cantina Assistant is now running at `http://localhost:5050`. Before you expose
it beyond your own machine, change `USERS` and `SECRET_KEY` in
[`docker-compose.yml`](docker/docker-compose.yml).

Without Compose, a single command is enough to try it (no login, data in the
`cantina-data` volume):

```bash
docker run -d --name cantina-assistant -p 5050:5050 -v cantina-data:/data ghcr.io/lobbianilab/cantina-assistant:latest
```

To build the image yourself instead, clone the repository and run
`docker build -f docker/Dockerfile -t cantina-assistant .` from its root.

For every available option, copy [`.env.example`](.env.example) to `.env` and
reference it with `env_file: .env`.

## Updating

Export a backup first: **Settings -> Data -> Export backup** writes a ZIP with
the database, the CSV, the cellar map and all images.

Home Assistant add-on: open **Settings -> Add-ons -> Cantina Assistant** and
click **Update** when a new version is offered.

Docker standalone: pull the new image and restart the container. The data
stays in the volume.

```bash
docker compose pull
docker compose up -d
```

## Configuration

Both deployments share the same settings. The add-on reads them from the
Home Assistant add-on configuration page, the Docker container from
environment variables.

> **Recommended: configure AI inside the app.** **Settings -> AI provider**
> offers a provider picker, model lists loaded from the provider, masked key
> fields and a connection test. Values saved there are stored in the database
> and override both the Home Assistant options and the environment variables.
> The options below remain available as an alternative; API keys are masked on
> the Home Assistant configuration page.

### General

| Option | ENV | Default | Description |
|--------|-----|---------|-------------|
| `currency` | `CURRENCY` | `CHF` | Currency shown with prices, e.g. `CHF`, `EUR`, `USD`. |
| `language` | `LANGUAGE` | `de` | UI language: `de`, `en`, `fr`, `it`, `es`, `pt`, `nl` |

### AI provider

Pick one provider and set its key and model. The AI drives label recognition,
the cellar map from photos, the maturity/taste/food enrichment and the
sommelier chat.

| Option | ENV | Default | Description |
|--------|-----|---------|-------------|
| `ai_provider` | `AI_PROVIDER` | `none` | `none`, `anthropic`, `openai`, `openrouter`, `ollama`, `minimax`, `mistral`, `openai_compatible` |
| `anthropic_api_key` | `ANTHROPIC_API_KEY` | _(empty)_ | Key from [console.anthropic.com](https://console.anthropic.com) |
| `anthropic_model` | `ANTHROPIC_MODEL` | `claude-opus-4-8` | Anthropic model identifier |
| `openai_api_key` | `OPENAI_API_KEY` | _(empty)_ | Key from [platform.openai.com](https://platform.openai.com) |
| `openai_model` | `OPENAI_MODEL` | `gpt-5.5` | OpenAI vision model |
| `openrouter_api_key` | `OPENROUTER_API_KEY` | _(empty)_ | Key from [openrouter.ai](https://openrouter.ai) |
| `openrouter_model` | `OPENROUTER_MODEL` | `anthropic/claude-opus-4.8` | Any vision-capable OpenRouter model |
| `ollama_host` | `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL |
| `ollama_model` | `OLLAMA_MODEL` | `llama3.2-vision` | Ollama vision model |
| `minimax_api_key` | `MINIMAX_API_KEY` | _(empty)_ | Key from [platform.minimaxi.com](https://platform.minimaxi.com) |
| `minimax_model` | `MINIMAX_MODEL` | `MiniMax-M3` | MiniMax model, vision-capable despite the name |
| `mistral_api_key` | `MISTRAL_API_KEY` | _(empty)_ | Key from [console.mistral.ai](https://console.mistral.ai) |
| `mistral_model` | `MISTRAL_MODEL` | `mistral-medium-latest` | Mistral model, use a Pixtral model for label recognition |
| `openai_compatible_base_url` | `OPENAI_COMPATIBLE_BASE_URL` | _(empty)_ | Base URL of any OpenAI-compatible API, e.g. `http://localhost:11434/v1` |
| `openai_compatible_api_key` | `OPENAI_COMPATIBLE_API_KEY` | _(empty)_ | Optional - many local servers need no key |
| `openai_compatible_model` | `OPENAI_COMPATIBLE_MODEL` | _(empty)_ | Model identifier as the server expects it |
| `chat_model` | `CHAT_MODEL` | _(empty)_ | Separate model for the sommelier chat only. Empty means the chat uses the model above. |

Two more settings exist only in the app (**Settings -> AI provider**) and as
environment variables, not on the add-on configuration page:

| Setting in the app | ENV | Default | Description |
|--------------------|-----|---------|-------------|
| Cellar photo model | `SCAN_MODEL` | _(empty)_ | Separate model for turning cellar photos into the cellar map. Empty means the model above. |
| Web search for grape varieties | `AI_WEB_SEARCH` | off | OpenRouter only. Looks up the grape varieties on the web when a scanned label does not name them; set the variable to `on`. One search per such scan, about 0.001 USD each. |

Provider notes:

- **Ollama** runs fully local and needs no key. Pull a vision model with
  `ollama pull llama3.2-vision`. From inside a container, `localhost` is the
  container itself, so point `ollama_host` at `http://host.docker.internal:11434`
  or at the Ollama container name.
- **Mistral** needs a vision model for label recognition, for example
  `mistral-medium-latest` or `pixtral-12b-latest`. Text-only models such as
  `mistral-large-latest` still work for the sommelier chat.
- **OpenAI-compatible** talks to any server that speaks the OpenAI chat
  completions API: Ollama's `/v1` endpoint, LM Studio, vLLM, LiteLLM and
  similar. Set the base URL including the version path (for Ollama
  `http://host:11434/v1`) and the model name the server expects; the key is
  only needed when the server enforces one.
- **MiniMax** speaks the OpenAI-compatible API. `MiniMax-M3` accepts image
  input; the older `MiniMax-VL-01` name is no longer accepted.
- **OpenRouter** label scans ask for low reasoning effort, which keeps
  reasoning models fast. A small, cheap vision model is enough to read a label.
- A label scan costs a few thousand tokens per photo, depending on the model.
  Check your provider's pricing page for current rates.

### Docker environment variables

[`.env.example`](.env.example) lists every variable with inline comments. The
ones you will usually set:

| Variable | Default | Description |
|----------|---------|-------------|
| `AUTH_ENABLED` | `false` | Enable login (`true` / `false`) |
| `USERS` | _(empty)_ | User list, see the format below |
| `SECRET_KEY` | _(random)_ | Session key. Set a fixed value so logins survive restarts. |
| `DATA_DIR` | `/data/wine-tracker` | Where database and images live inside the container |

**User format:** `user1:password1,user2:password2,guest:password3:readonly`

Users are comma-separated. Each entry is `username:password` for full access or
`username:password:readonly` for view only. Read-only users can browse and
search but cannot add, edit or delete.

### Data persistence

All data lives in a single directory: `/share/cantina-assistant/` for the
add-on, the `/data` volume for the Docker container. It holds the SQLite
database and the uploaded images, and survives updates, restarts and Home
Assistant updates. The add-on never reads or writes the `/share/wine-tracker/`
folder of an installed Wine Tracker.

## Usage

Add a wine with the **+** button and pick one of three ways: scan the label
for AI recognition, search Vivino by name, or fill in the fields yourself. With
an AI provider configured, maturity phases, taste profile and food pairings are
filled in on all three routes. For wines added earlier, use **Missing AI data**
in the AI provider settings.

**Scanning a label on a phone.** Take the front label; the scan then asks for
the back label, where the lot code, the alcohol and the bottler usually are.
Take it or tap **Skip the back**. Both photos go to the AI in one request and
are kept with the wine. Over HTTPS the camera opens inside the page and stays
open between the two shots; a link below it switches to the device camera,
which a web page can only open on a tap. On a desktop the scan is a file picker
that takes one or two photos.

The vintage is only filled in when it is printed on the bottle. For a wine
without one, the lot code often tells when it was bottled: the form shows that
date under the lot field, and for young whites and rosés it offers the likely
vintage as a suggestion you can accept.

Add more photos while editing a wine and choose what each one shows. The cover
is the photo you mark with the star, otherwise the full bottle, the front label,
the back label or a generic photo, in that order. The reload button reads the
front and back label with AI again.

**Cellar map.** Open the cellar page and photograph your shelves, or tap the
camera button above the **+** on the wine list. The map shows every place found
in the photos; tap an unidentified bottle to say which wine it is.

Use the quick filter in the header for type, vintage and grape. For anything
beyond that, open the advanced filter: conditions across all fields are
AND-combined, and a filter set you use often can be saved as a preset and made
the default.

### Home Assistant sensor

The REST API at `/api/summary` turns your cellar into an HA entity. The add-on
listens on port 5052 of the Home Assistant host:

```yaml
# configuration.yaml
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

This creates a `sensor.wine_stock` entity for dashboards and automations.

## Development

Run the app straight from the checkout:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r wine-tracker/requirements.txt
DEV_AUTH=admin:pass python3 wine-tracker/app/app.py
```

`DEV_AUTH` enables the login with a single user, so you can exercise the auth
paths without Home Assistant. Without it the app starts unauthenticated. Data
lands in `wine-tracker/app/data/`.

Every feature and every bugfix ships with tests:

```bash
cd wine-tracker && pip install pytest && pytest tests/ -v
```

Commit messages use the prefixes Add, Fix, Update, Remove, Refactor and Polish,
in the imperative, with a first line of at most 72 characters. UI work follows
[DESIGN.md](DESIGN.md), and new texts go into all seven languages.

The folder with the app is still called `wine-tracker/`, as in the original.
That keeps the history shared, so changes from Wine Tracker can be merged:

```bash
git remote add upstream https://github.com/xenofex7/ha-wine-tracker
git fetch upstream
git merge upstream/main
```

A change meant for Wine Tracker itself should start from a branch on
`upstream/main`, not from `main`, which carries this project's name and
settings.

Pushing a tag `vX.Y.Z` runs the tests, a secret scan and an image scan and
publishes the container image to the GitHub Container Registry as
`ghcr.io/lobbianilab/cantina-assistant`, tagged with the version and `latest`
([workflow](.github/workflows/docker-publish.yml)).

## Troubleshooting

**The sidebar panel is missing for other household members.** Home Assistant
only shows add-on ingress panels to admin users, and the add-on cannot change
that. Run Cantina Assistant in Docker standalone mode instead and give everyone
their own login, read-only if you like.

**The scan opens the phone's camera app instead of a camera in the page.** The
live camera needs a secure page (HTTPS or `localhost`) and the permission to use
the camera. Without them the scan uses the device camera, one tap per photo.

**Ollama is unreachable from the container.** `http://localhost:11434` points at
the Cantina Assistant container itself. Use `http://host.docker.internal:11434`
or the Ollama container's name.

**Mistral returns nothing for a label photo.** Label recognition needs a vision
model. `mistral-large-latest` cannot read images, `mistral-medium-latest` and
the Pixtral models can.

**Logins are gone after a restart.** Set a fixed `SECRET_KEY`. Without it a new
key is generated on every start and all sessions are invalidated.

## License

MIT, see [LICENSE](LICENSE). Copyright of Wine Tracker remains with xenofex7.

[my-ha-badge]: https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg
[my-ha-url]: https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Flobbianilab%2Fcantina-assistant
