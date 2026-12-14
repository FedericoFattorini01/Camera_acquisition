import gc
import subprocess
import gphoto2 as gp
from pathlib import Path
from datetime import datetime
from time import monotonic, sleep

def connect_camera():
    for name in ("camera", "camera_file", "cam_file"):
        obj = globals().pop(name, None)
        try:
            if hasattr(obj, "exit"):
                obj.exit()
        except Exception:
            pass
    
    try:
        mount_output = subprocess.run(["gio", "mount", "-l"], capture_output=True,
            text=True,
            check=False,
        ).stdout
        for line in mount_output.splitlines():
            if "-> gphoto2://" not in line:
                continue
            mount_uri = line.split("->", 1)[1].strip()
            subprocess.run(
                ["gio", "mount", "-u", mount_uri],
                capture_output=True,
                text=True,
                check=False,
            )
    except FileNotFoundError:
        pass

    gc.collect()
    sleep(0.5)

    camera_list = gp.Camera.autodetect()
    if camera_list.count() == 0:
        raise RuntimeError("Nessuna camera rilevata.")

    name = camera_list.get_name(0)
    port_path = camera_list.get_value(0)
    print(f"Camera rilevata -- {name} \nPorta numero -- {port_path}")

    port_info_list = gp.PortInfoList()
    port_info_list.load()

    camera = gp.Camera()
    camera.set_port_info(port_info_list[port_info_list.lookup_path(port_path)])

    try:
        camera.init()
    except gp.GPhoto2Error as e:
        usb_claim_code = getattr(gp, "GP_ERROR_IO_USB_CLAIM", -53)
        if getattr(e, "code", None) == usb_claim_code or "claim the USB device" in str(e):
            raise RuntimeError(
                "Impossibile acquisire la Nikon: il device USB e' gia' occupato.\n"
                "Chiudi eventuali programmi che usano la camera e, in notebook, prova con "
                "`camera.exit(); del camera; import gc; gc.collect()` prima di rilanciare."
            ) from e
        raise
    return camera


def configure_camera(camera, parameters):
    config = camera.get_config()

    print("Applicazione parametri:")
    for name, value in parameters.items():
        try:
            widget = config.get_child_by_name(name)
            widget.set_value(value)
            print(f"  -  {name:20s} -> {value}")
        except gp.GPhoto2Error as e:
            print(f"  x  {name:20s}   ERRORE: {e}")
  
    camera.set_config(config)
  
    #print("\nVerifica:")
    #config = camera.get_config()
    #for name, expected in parameters.items():
    #    try:
    #        actual = config.get_child_by_name(name).get_value()
    #        ok = str(actual) == str(expected)
    #        print(f"  {'✓' if ok else '≠'}  {name:20s}  atteso={expected!r:15s}  letto={actual!r}")
    #    except gp.GPhoto2Error:
    #        print(f"  ?  {name:20s}  impossibile leggere")


def capture_image(camera, save_dir: Path, shot_number: int, info_metadati: dict):
    """Scatta e salva i file generati dalla camera (es. NEF + JPG)."""
    save_dir.mkdir(parents=True, exist_ok=True)
 
    file_path = camera.capture(gp.GP_CAPTURE_IMAGE)
    folder = file_path.folder or "/"
    stem_orig = Path(file_path.name).stem 
 
    found_files = {(folder, file_path.name): "capture()"}
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
 
    site = info_metadati.get('site', 'X')
    variety = info_metadati.get('variety', 'UNK')
    prefix = "CALIB_" if info_metadati.get('is_calib') else ""
    base_name = f"{prefix}{timestamp}_{site}_{variety}_{shot_number:05d}" 
 
    print("-- Attendo i file generati dalla camera --")
    deadline = monotonic() + 5
    saw_event = False
    while monotonic() < deadline:
        event_type, event_data = camera.wait_for_event(1000)
        if event_type == gp.GP_EVENT_FILE_ADDED and event_data is not None:
            event_folder = event_data.folder or folder
            found_files.setdefault((event_folder, event_data.name), "wait_for_event")
            saw_event = True
        elif event_type == gp.GP_EVENT_TIMEOUT and saw_event:
            break
 
    try:
        for name, _ in camera.folder_list_files(folder):
            if Path(name).stem == stem_orig:
                found_files.setdefault((folder, name), "folder_list_files")
    except gp.GPhoto2Error as e:
        print(f"  ! Impossibile elencare i file nella cartella {folder}: {e}")
 
    saved_paths = []
    print("-- Download dei file --")
   
    for (folder, name), source in found_files.items():
        ext = Path(name).suffix.lower()
        if ext not in ['.jpg', '.nef']:
            continue
     
        destination = save_dir / f"{base_name}{ext}"
        #succes = False
     
        for attempt in range(1,6):
            try:
                if attempt > 1: 
                    sleep(0.5)
                 
                camera_file = camera.file_get(folder, name, gp.GP_FILE_TYPE_NORMAL)
                destination.write_bytes(camera_file.get_data_and_size())
                saved_paths.append(destination)
                break
            except gp.GPhoto2Error as e:
                print(f'-- Tentativo {attempt} fallito per {name}: {e}')
                #last_error = e
            finally:
                gc.collect()
        #if not succes:
        #    print(f"ERROR CRITICO: Impossibile scaricare {name}")

    return saved_paths

def get_next_shot_number(file_path=Path("last_shot.txt")):
    if file_path.exists():
        try:
            last_shot = int(file_path.read_text().strip())
            if last_shot < 0:
                raise ValueError
            return last_shot + 1
        except (OSError, ValueError):
            return 1
    return 1

def save_shot_number(number, file_path=Path("last_shot.txt")):
    temporary_file = file_path.with_suffix(f"{file_path.suffix}.tmp")
    temporary_file.write_text(str(number), encoding="utf-8")
    temporary_file.replace(file_path)
