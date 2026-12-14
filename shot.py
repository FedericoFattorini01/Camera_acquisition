from nikon_utils import connect_camera, configure_camera, capture_image, get_next_shot_number, save_shot_number
from pathlib import Path
from metadati import site, variety

# ── Parametri camera ───────────────────────────────────────────────────
from camera_config import param


# ── Cartella di salvataggio locale ─────────────────────────────────────
save_fold = Path("/media/fattorinif/SSD_2T/flavescenza_dorata/2.rilievi/CAMPIONAMENTI/muller_thurgau/foto")

def run_acquisition():
    camera = None
 
    tipo = input(" 'c' per CALIBRAZIONE o 'invio' per campagna di acquisizione ").strip().lower()
    is_calib = (tipo == 'c')
 
    counter_file = Path('counter_session.txt')
    suggested_shot = get_next_shot_number(counter_file)
    while True:
        value = input(f"Numero progressivo [{suggested_shot}]: ").strip()
        if not value:
            current_shot = suggested_shot
            break
        try:
            current_shot = int(value)
            if current_shot < 1:
                raise ValueError
            break
        except ValueError:
            print("-- Inserire un numero intero maggiore di zero --")
 
    metadati = {
        'site' : site,
        
        'variety' : variety,
        'is_calib' : is_calib
    }
   
    try:
        print('-- Tentativo di connessione --')
        camera = connect_camera()
        print('\n\n-- Camera connessa --')
     
        configure_camera(camera, param)
        print('-- Parametri configurati --')
     
        print(f"\n-- AVVIO {'CALIBRAZIONE' if is_calib else 'SESSIONE'} --")
        print(f'-- Scatto n. {current_shot} --')
        
        files = capture_image(camera, save_fold, current_shot, metadati)
     
        for f in files:
            print(f"-- File salvato --> {f}")

        if not files:
            raise RuntimeError(
                "Lo scatto non ha prodotto file scaricabili: contatore non aggiornato."
            )

        save_shot_number(current_shot, counter_file)
        print(f"-- Contatore aggiornato: ultimo progressivo {current_shot} --")

    except Exception as e:
        print(f'-- Errore --> {e}')

if __name__ =='__main__':
    run_acquisition()
