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

## Parametri da adattare prima dell'uso

Nel file `shot.py` ci sono alcuni valori locali da personalizzare in base alla postazione o alla campagna:

- `save_fold`: Cartella in cui salvare le immagini
- `site`     : Sito prelievo materiale da fotografare 
- `variety`  : Varietà del materiale da fotografare
- parametri camera nel dizionario `param`

## Note sui file locali

All'avvio del codice vengono creati i file `counter_calib.txt` e `counter_session.txt`, i quali tengono traccia del progressivo degli scatti sulla macchina locale, tramite i quali è possibile modificare il numero dello scatto in base alla sessione (calibrazione o acquisizione), nel caso fosse necessario, altrimenti aumenterà in modo progressivo insieme al numero di scatti.