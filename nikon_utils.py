import gc
import subprocess
import gphoto2 as gp
from pathlib import Path
from datetime import datetime
from time import monotonic, sleep, time, monotonic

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

def _drain_events(camera, timeout_ms: int = 100, max_rounds: int = 30) -> list:
    """Svuota gli eventi PTP pendenti e restituisce eventuali CameraFilePath aggiunti."""
    added_files = []
    for _ in range(max_rounds):
        event_type, event_data = camera.wait_for_event(timeout_ms)
        if event_type == gp.GP_EVENT_FILE_ADDED:
            added_files.append(event_data)
        elif event_type == gp.GP_EVENT_TIMEOUT:
            break
    return added_files

def configure_camera(camera, params: dict[str, str]) -> None:
    """Applica i parametri di configurazione e drena gli eventi PTP residui."""
    config = camera.get_config()
    for key, value in params.items():
        try:
            widget = config.get_child_by_name(key)
            widget.set_value(str(value))
        except gp.GPhoto2Error:
            # Ignora eventuali parametri non supportati o read-only sul modello corrente
            continue
    camera.set_config(config)
    _drain_events(camera, timeout_ms=100)

def _build_base_stem(shot_number: int, metadata: dict) -> str:
    """Costruisce il prefisso del nome file a partire dai metadati della GUI."""
    parts = []
    site = str(metadata.get("site") or "").strip()
    variety = str(metadata.get("variety") or "").strip()
    if site:
        parts.append(f"S{site}")
    if variety:
        parts.append(f"V{variety}")
    if metadata.get("is_calib"):
        parts.append("CALIB")
    parts.append(f"{shot_number:05d}")
    return "_".join(parts)

def capture_image(
    camera,
    staging_dir: Path,
    shot_number: int,
    metadata: dict,
) -> list[Path]:
    """
    Scatta e scarica tutti i file prodotti (CR2+JPG su Canon, NEF+JPG su Nikon)
    senza chiamare file_delete quando i file sono in Internal RAM.
    """
    staging_dir = Path(staging_dir)
    staging_dir.mkdir(parents=True, exist_ok=True)

    # Svuota eventuali eventi residui prima di scattare
    _drain_events(camera, timeout_ms=50)

    # Scatto principale: restituisce il primo file (es. .CR2 o .NEF)
    captured_paths = []
    try:
        camera.trigger_capture()
    except gp.GPhoto2Error:
        # Fallback per fotocamere che non supportano trigger_capture (es. Nikon D80)
        captured_paths.append(camera.capture(gp.GP_CAPTURE_IMAGE))

    expected_files = 2 if "+" in str(metadata.get("imageformat", "")) else 1
    deadline = monotonic() + 8.0
    while len(captured_paths) < expected_files and monotonic() < deadline:
        event_type, event_data = camera.wait_for_event(500)
        if event_type == gp.GP_EVENT_FILE_ADDED:
            if not any(
                p.folder == event_data.folder and p.name == event_data.name
                for p in captured_paths
            ):
                captured_paths.append(event_data)
        elif event_type == gp.GP_EVENT_CAPTURE_COMPLETE and captured_paths:
            extra = _drain_events(camera, timeout_ms=150, max_rounds=5)
            for item in extra:
                if not any(
                    p.folder == item.folder and p.name == item.name
                    for p in captured_paths
                ):
                    captured_paths.append(item)
            break

    stem = _build_base_stem(shot_number, metadata)
    saved_files: list[Path] = []

    for cam_file_path in captured_paths:
        suffix = Path(cam_file_path.name).suffix.lower()
        target = staging_dir / f"{stem}{suffix}"

        camera_file = camera.file_get(
            cam_file_path.folder,
            cam_file_path.name,
            gp.GP_FILE_TYPE_NORMAL,
        )
        camera_file.save(str(target))
        saved_files.append(target)

        # Elimina dalla fotocamera SOLO se salvato su scheda memoria (non Internal RAM)
        if "ram" not in cam_file_path.folder.lower() and "sdram" not in cam_file_path.folder.lower():
            try:
                camera.file_delete(cam_file_path.folder, cam_file_path.name)
            except gp.GPhoto2Error:
                pass

    # Drena eventuali eventi di chiusura post-download
    _drain_events(camera, timeout_ms=50, max_rounds=5)
    return saved_files

def get_next_shot_number(file_path=Path("last_shot.txt")):
    if file_path.exists():
        try:
            return int(file_path.read_text().strip()) + 1
        except ValueError:
            return 1  # noqa: E701
    return 1

def save_shot_number(number, file_path=Path("last_shot.txt")):
    file_path.write_text(str(number))
