from nikon_utils import connect_camera, configure_camera, capture_image, get_next_shot_number, save_shot_number
from pathlib import Path

# ── Parametri camera ───────────────────────────────────────────────────
param = {
    "expprogram"            : "A",
    "f-number"              : "f/18",
    "iso"                   : "100",
    "imagequality"          : "NEF+Fine",  
    "capturetarget"         : "Internal RAM",
    "isoauto"               : "off",
    "autoiso"               : "off",
    "whitebalance"          : "Color Temperature 5000K",
    "exposurecompensation"  : "0",
    "exposurecompensation2" : "Off",
    "colormodel"            : "sRGB (nature)",
    "optimizeimage"         : "Normal",
    "sharpening"            : "None",
    "tonecompensation"      : "Normal",
    "saturation"            : "Normal",
    "focusmode"             : "Manual",
    "autofocusarea"         : "Centre",
    "exposuredelaymode"     : "Off",
    "exposurelock"          : "Off",
    "filenrsequencing"      : "On",
    "imagereview"           : "On",
    "exposuremetermode"     : "Center Weighted",
    "thumbsize"             : "large",
    "highisonr"             : "Off",
    "af-area-illumination"  : "Off",
    
}

# ── Cartella di salvataggio locale ─────────────────────────────────────
save_fold = Path("/home/fattorinif/Documents/FEM/FLAVESCENZA_DORATA/NikonD80")

# metadati
site = 3
variety= 'ECO1'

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