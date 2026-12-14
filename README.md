# Remote Capture Nikon D80

Interfaccia grafica (GUI) per l'acquisizione automatizzata di immagini da fotocamere Nikon D80 tramite `gphoto2`. Progettato per campagne di acquisizione che richiedono metadati strutturati (sito, varietà) e una nomenclatura dei file rigorosa.

## Caratteristiche principali

- **Interfaccia Intuitiva**: Sviluppata in PySide6.
- **Gestione Metadati**: Caricamento automatico di siti da file Parquet e varietà da CSV.
- **Ricerca Intelligente**: Filtro dinamico per varietà e campi con suggerimenti in tempo reale.
- **Anteprima Live**: Visualizzazione immediata dello scatto JPEG per validazione rapida.
- **Salvataggio Strutturato**: Gestione di file NEF + JPEG con nomi file standardizzati.
- **Contatori Sessione**: Tracciamento separato e persistente dei progressivi di scatto.

## Requisiti

- Sistema **Linux** con `gphoto2` installato.
- **Python** >= 3.11
- Fotocamera **Nikon D80** collegata via **USB** e impostasta su protocollo **PTP** (Pictrure Transefer Protocol)

## Setup e Installazione

Il progetto utilizza `uv` per la gestione delle dipendenze:

```bash
# Sincronizza l'ambiente e installa le dipendenze
git clone https://github.com/FedericoFattorini01/Camera_acquisition.git && 
cd Camera_acquisition &&
uv sync && 

# Esegui l'interfaccia grafica
uv run python gui.py
```

## Struttura del Progetto

- `gui.py`: Script principale dell'interfaccia grafica.
- `nikon_utils.py`: Funzioni di basso livello per connessione, configurazione e scatto.
- `camera_config.py`: Parametri tecnici della fotocamera (ISO, diaframma, tempi, etc.).
- `metadati.py`: Definizioni di default per siti e varietà.
- `codici_registro_nazionale_var_vino_aggregate.csv`: Database delle varietà di vite.
- `fields.parquet`: Database dei campi di acquisizione.

## Interfaccia grafica

![Interfaccia grafica](img/Screenshot%20From%202026-12-14%2017-28-14.png)

## Configurazione Fotocamera

I parametri di scatto sono definiti in `camera_config.py`. Attualmente configurati per:
- **Modalità**: Manuale (M)
- **Diaframma**: f/16
- **Tempo**: 0.05s
- **ISO**: 100
- **Qualità**: NEF + Fine

## Note Tecniche

- **Contatore**: Il file `counter_session.txt` mantiene lo stato del progressivo locale.
- **Nomenclatura**: I file vengono salvati seguendo lo standard definito nel protocollo di acquisizione.

---
