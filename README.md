# Protocollo Acquisizione Nikon D80

Repository per l'acquisizione di immagini da Nikon D80 tramite `gphoto2`.

Lo script principale configura la fotocamera, esegue lo scatto e salva i file prodotti con una nomenclatura coerente.

## Contenuto della cartella

- `shot.py`: entry point per l'acquisizione.
- `nikon_uitilis.py`: file contenente le funzioni per :
    - Connettersi
    - Applicare i parametri di configurazione della camera 
    - Scattare (download e gestione dei contatori)
- `camera_config.py` : Paremetri modificati e ritenuti opportuni modificare 
- `metadati.py` : Elenco dei siti e delle varietà disponibili con la relativa nomenclatura
- `nikon_d80_options.txt`: elenco opzioni lette dalla Nikon D80.


## Setup locale

```bash
uv sync pyproject.toml
uv run python shot.py
```

## Interfaccia grafica

Avviare la GUI con:

```bash
uv run python gui.py
```

La GUI carica i campi da `fields.parquet` e le varietà da
`codici_registro_nazionale_var_vino_aggregate.csv`. Entrambi i menu restano
editabili per consentire l'inserimento manuale di un codice. Dopo lo scatto
viene mostrata l'anteprima JPEG: scegliendo **Salva NEF + JPEG** i file vengono
spostati nella cartella di destinazione e il contatore condiviso viene
aggiornato; scegliendo **Scarta** i file temporanei vengono eliminati e il
contatore resta invariato.

## Parametri da adattare prima dell'uso

Nel file `shot.py` ci sono alcuni valori locali da personalizzare in base alla postazione o alla campagna:

- `save_fold`: Cartella in cui salvare le immagini
- `site`     : Sito prelievo materiale da fotografare 
- `variety`  : Varietà del materiale da fotografare
- parametri camera nel dizionario `param`

## Contatore degli scatti

Il file locale `counter_session.txt` contiene l'ultimo progressivo usato ed è
condiviso fra calibrazione e campagna di acquisizione, in modo che ogni scatto
abbia un numero progressivo generico. Prima dello scatto lo script propone il
numero successivo: premere Invio per accettarlo oppure inserire manualmente un
altro intero positivo. Il contatore viene aggiornato solo dopo che almeno un
file è stato scaricato correttamente.
