from nikon_utils import connect_camera, configure_camera, capture_image, get_next_shot_number, save_shot_number
from pathlib import Path
from metadati import site, variety

# ── Parametri camera ───────────────────────────────────────────────────
from camera_config import param


# ── Cartella di salvataggio locale ─────────────────────────────────────
save_fold = Path("/home/fattorinif/Documents/FEM/FLAVESCENZA_DORATA/NikonD80")



def run_acquisition():
    camera = None
 
    tipo = input(" 'c' per CALIBRAZIONE o 'invio' per campagna di acquisizione ").strip().lower()
    is_calib = (tipo == 'c')
 
    counter_file = Path("counter_calib.txt") if is_calib else Path('counter_session.txt')
    current_shot = get_next_shot_number(counter_file)
 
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
     
        save_shot_number(current_shot, counter_file)
     
    except Exception as e:
        print(f'-- Errore --> {e}')
     
    #finally:
    #    if camera:
    #        camera.exit()
    #        print('-- Connessione chiusa --')

if __name__ =='__main__':
    run_acquisition()