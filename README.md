# Protocollo Acquisizione Nikon D80

Repository per l'acquisizione di immagini da Nikon D80 tramite `gphoto2`, usato nel contesto FEM / Flavescenza Dorata.

Lo script principale configura la fotocamera, esegue lo scatto e salva i file prodotti con una nomenclatura coerente.

## Contenuto della cartella

- `shot.py`: entry point per l'acquisizione.
- `fun_4_shot.py`: funzioni di connessione, configurazione, scatto, download e gestione dei contatori.
- `nikon_utils.py`: utilita alternative/sperimentali per l'interazione con la camera.
- `parametri_possibili_NikonD80.yaml`: riferimento dei parametri configurabili.
- `nikon_d80_options.txt`: elenco opzioni lette dalla Nikon D80.
- `pyproject.toml`: metadati progetto e dipendenze Python.
- `uv.lock`: lockfile per ambiente riproducibile.

## Requisiti

- Linux
- Python `>=3.11`
- `gphoto2` disponibile sul sistema
- libreria Python `gphoto2`
- `uv` consigliato per creare e sincronizzare l'ambiente

## Setup locale

```bash
uv sync
uv run python shot.py
```

## Parametri da adattare prima dell'uso

Nel file `shot.py` ci sono alcuni valori locali da personalizzare in base alla postazione o alla campagna:

- `save_fold`: cartella in cui salvare le immagini
- `site`
- `variety`
- parametri camera nel dizionario `param`

## Note sui file locali

I file `counter_calib.txt` e `counter_session.txt` tengono traccia del progressivo degli scatti sulla macchina locale.

Non vengono versionati su GitHub per evitare di condividere stato temporaneo tra utenti diversi.

## Primo push su GitHub

Dopo aver creato su GitHub un repository vuoto, dalla cartella del progetto eseguire:

```bash
git add .
git commit -m "Initial project import"
git branch -M main
git remote add origin <URL_DEL_REPOSITORY>
git push -u origin main
```

Se `origin` esiste gia', usare:

```bash
git remote set-url origin <URL_DEL_REPOSITORY>
git push -u origin main
```

## Condivisione con i colleghi

Una volta pubblicato il repository, i colleghi possono clonarlo e ricreare l'ambiente con:

```bash
uv sync
```

Prima di usare la camera dovranno comunque verificare i percorsi locali e i parametri operativi presenti in `shot.py`.
