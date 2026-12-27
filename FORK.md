# Cantina Assistant

Fork di [ha-wine-tracker](https://github.com/xenofex7/ha-wine-tracker) di xenofex7, licenza MIT (vedi `LICENSE`).

## Differenze dall'originale

- [PR 45](https://github.com/xenofex7/ha-wine-tracker/pull/45): più foto per vino, con tipo e copertina.
- [PR 46](https://github.com/xenofex7/ha-wine-tracker/pull/46): l'import non confonde più le annate dello stesso vino.
- Vista griglia: quantità compatta ("x 1") e annata a due cifre nelle tile.
- Annate dello stesso vino: restano vini indipendenti ma collegati (`vintages.py`). Il dettaglio mostra le altre annate; in Impostazioni si può scegliere di raggrupparle nelle viste.
- Mappa delle origini nelle statistiche: oltre al mappamondo, l'Europa e i singoli paesi divisi per regione del vino (`wine_regions.py`, `static/origin-map.js`). La vista si sceglie da sola in base alle bottiglie; si cambia sulla mappa o in Impostazioni. I confini vengono da Natural Earth (pubblico dominio) con `scripts/build-map.py`.
- Mappa della cantina (`/cellar`): scaffali, cantinette e casse come file di posti. Un tasto fotocamera sopra il "+" apre le azioni rapide; "Fotografa la cantina" ricava la mappa da 1-4 foto con una sola richiesta AI e collega ai vini solo le bottiglie di cui legge l'etichetta, le altre restano "non identificate" e si completano con un tocco. Modello dedicato opzionale (`scan_model`, `SCAN_MODEL`). Logica in `cellar_map.py`. Il backup la contiene (`cellar.json`) e l'import la ripristina.
- Scansione AI con fronte e retro (ramo `scansione-ai`): su telefono la scansione chiede l'etichetta davanti e poi quella dietro, che si può saltare, e le legge in una sola richiesta. Raddrizza le foto, salva lotto e sboccatura e mostra la data di imbottigliamento quando il lotto la contiene. L'annata viene compilata solo se è stampata in etichetta. Con OpenRouter, dalle impostazioni AI si può accendere una ricerca web che trova i vitigni quando l'etichetta non li indica.
- Nome, slug (`cantina_assistant`), porta (5052) e cartella dati (`/share/cantina-assistant`) propri, per convivere con l'originale in Home Assistant. I dati si portano di qua con export e import.

`wine-tracker-dev/` è rimasta quella dell'originale: non contiene queste modifiche.

## Prendere gli aggiornamenti dell'originale

    git fetch upstream
    git merge upstream/main

Le funzioni da proporre all'originale partono da un branch su `upstream/main`, non da `main`, che contiene il nome del fork.

## Stato: progetto a parte, privato (deciso il 27 dicembre 2026)

Cantina Assistant è un progetto nuovo, nato da Wine Tracker e per ora non pubblicato. L'app rimanda solo al profilo GitHub dell'autore, https://github.com/lobbianilab (`AUTHOR_URL` in `wine-tracker/app/app.py`, più `wine-tracker/config.yaml` e `repository.yaml`): nessun file deve contenere l'indirizzo del repository privato. `LICENSE` conserva il copyright di xenofex7, come chiede la licenza MIT.

Su GitHub resta solo `lobbianilab/ha-wine-tracker`, che ospita le PR 45 e 46: non cancellarlo finché sono aperte.
