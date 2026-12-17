# Remote Capture Nikon D80

Interfaccia grafica (GUI) per l'acquisizione automatizzata di immagini da fotocamere Nikon D80 tramite `gphoto2`. Progettato per campagne di acquisizione che richiedono metadati strutturati (sito, varietà) e una nomenclatura dei file rigorosa.

## Caratteristiche principali

- **Gestione Metadati**: Caricamento automatico di siti da file Parquet e varietà da CSV.
- **Ricerca Intelligente**: Filtro per varietà di vite (Registron Nazionale varietà ITA) e campi con suggerimenti in tempo reale.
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
- `nikon_utils.py`: Funzioni base per connessione, configurazione, scatto e contatore.
- `camera_config.py`: Parametri della fotocamera (ISO, diaframma, tempi, etc.).
- `metadati.py`: Definizioni di default per siti e varietà.
- `codici_registro_nazionale_var_vino_aggregate.csv`: Database delle varietà di vite.
- `fields.parquet`: Database dei campi di acquisizione.

## Interfaccia grafica

<img src="img/interface_config.png" width='800' center>

### Primi passi
---
1. **Avviare** una connessione con la camera *Connetti e configura*

    1.1 Attendere che la appaiano le scritte *Nikon D80 connessa e riconfigurata* e *Fotocamera pronta*
2. **Selezione** dei codici, campo e varietà (*opzionabile*)

    2.1 **Campi --** La ricerca per campi è collegata ad una tabella contenente **codici** e **nomi** dei **campi**, quindi digitando un numero o una lettera del campo di appartenenza verrà aperto un menù interattivo dal quale di può scegliere.

    ![Esempio motore di ricerca campi](img/example_fields.png)

    2.2 **Varietà --** Anche per la ricerca varietale la procedura è pressocchè la medesima

    ![Esempio motore di ricerca campi](img/example_variety.png)

    | per lettera | per numero |
    | :--: | :--: |
    | <img src="img/example_variety.png" width="640"> | <img src="img/esample_variety2.png" width="640"> |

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
