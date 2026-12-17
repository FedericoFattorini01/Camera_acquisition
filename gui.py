import csv
import shutil
import sys
import tempfile
from pathlib import Path

import duckdb
from PySide6.QtCore import (
    QEvent,
    QMetaObject,
    QObject,
    QStringListModel,
    Qt,
    QThread,
    Signal,
    Slot,
)
from PySide6.QtGui import QCloseEvent, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QCompleter,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from camera_config import param_nikon, param_canon
try :
    import gphoto2 as gp
except ImportError:
    gp = None
from metadati import site as default_site
from metadati import variety as default_variety
from nikon_utils import (
    capture_image,
    configure_camera,
    connect_camera,
    get_next_shot_number,
    save_shot_number,
)

BASE_DIR = Path(__file__).resolve().parent
COUNTER_FILE = BASE_DIR / "counter_session.txt"
VARIETIES_FILE = BASE_DIR / "codici_registro_nazionale_var_vino_aggregate.csv"
FIELDS_FILE = BASE_DIR / "fields.parquet"
DEFAULT_SAVE_DIR = Path("")
NIKON_OPTIONS = BASE_DIR / "nikon_d80_options.txt"
CANON_OPTIONS = BASE_DIR / "canon_40d_options.txt"

BRAND_DEFAULTS: dict[str, dict[str, str]] = {
    "nikon": param_nikon,
    "canon": param_canon,
}

def detect_camera_info(camera) -> tuple[str, str]:
    """Legge il nome della fotocamera da gphoto2 e restituisce (modello, brand)."""
    model_name = ""

    # 1. Prova tramite abilities di python-gphoto2
    try:
        abilities = camera.get_abilities()
        if getattr(abilities, "model", None):
            model_name = str(abilities.model).strip()
    except Exception:
        pass

    # 2. Fallback tramite summary di python-gphoto2
    if not model_name:
        try:
            summary = camera.get_summary()
            for line in getattr(summary, "text", "").splitlines():
                if line.lower().startswith("model:"):
                    model_name = line.split(":", 1)[1].strip()
                    break
        except Exception:
            pass

    # 3. Fallback tramite autodetect di gphoto2
    if not model_name and gp is not None:
        try:
            detected = gp.Camera.autodetect()
            if detected:
                model_name = str(detected[0][0]).strip()
        except Exception:
            pass

    lower_name = model_name.casefold()
    if "canon" in lower_name:
        brand = "canon"
    elif "nikon" in lower_name:
        brand = "nikon"
    else:
        brand = "unknown"

    return (model_name or "Fotocamera sconosciuta", brand)


def load_nikon_options(path: Path) -> dict[str, list[str]]:
    """Legge nikon_d80_options.txt nel formato 'PARAMETRO: nome' / '  - valore'."""
    options: dict[str, list[str]] = {}
    if not path.exists():
        return options

    current_key = None
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("PARAMETRO:"):
            current_key = line.split(":", 1)[1].strip()
            options.setdefault(current_key, [])
        elif line.startswith("- ") and current_key is not None:
            options[current_key].append(line[2:].strip())
    return options

class CameraWorker(QObject):
    connected = Signal(str)
    camera_detected = Signal(str, str, dict)  # (model_name, brand, active_params)
    captured = Signal(list)
    error = Signal(str)
    status = Signal(str)

    def __init__(self):
        super().__init__()
        self.camera = None
        self.configured = False
        self.brand = "nikon"
        self.model_name = "Nikon"
        self.params = dict(param_nikon)
        self.user_customized = False

    def _ensure_camera(self):
        if self.camera is None:
            self.status.emit("Connessione alla fotocamera...")
            self.camera = connect_camera()
            self.configured = False

            model_name, detected_brand = detect_camera_info(self.camera)
            self.model_name = model_name

            # Se riconosce Canon o Nikon, carica il relativo set di default
            # (mantenendo eventuali modifiche manuali già fatte per lo stesso brand)
            if detected_brand in BRAND_DEFAULTS and (
                not self.user_customized or detected_brand != self.brand
            ):
                self.brand = detected_brand
                self.params = dict(BRAND_DEFAULTS[detected_brand])
                self.user_customized = False

            self.camera_detected.emit(self.model_name, self.brand, dict(self.params))

        if not self.configured:
            self.status.emit(f"Applicazione configurazione ({self.model_name})...")
            configure_camera(self.camera, self.params)
            self.configured = True

    @Slot(dict)
    def update_params(self, new_params: dict):
        self.params = dict(new_params)
        self.user_customized = True
        self.configured = False
        if self.camera is not None:
            try:
                self._ensure_camera()
                self.connected.emit(f"{self.model_name} connessa e riconfigurata")
            except Exception as exc:  
                self._release_camera()
                self.error.emit(str(exc))

    @Slot()
    def connect_and_configure(self):
        try:
            self._ensure_camera()
            self.connected.emit(f"{self.model_name} connessa e configurata")
        except Exception as exc:  # noqa: BLE001
            self._release_camera()
            self.error.emit(str(exc))

    @Slot(str, int, dict)
    def acquire(self, staging_dir, shot_number, metadata):
        try:
            self._ensure_camera()
            self.connected.emit(f"{self.model_name} connessa e configurata")
            self.status.emit(f"Acquisizione dello scatto {shot_number}...")
            paths = capture_image(
                self.camera,
                Path(staging_dir),
                shot_number,
                metadata,
            )
            if not paths:
                raise RuntimeError("La fotocamera non ha restituito file scaricabili.")
            self.captured.emit([str(path) for path in paths])
        except Exception as exc:
            self._release_camera()
            self.error.emit(str(exc))

    def _release_camera(self):
        if self.camera is not None:
            try:
                self.camera.exit()
            except Exception:
                pass
        self.camera = None
        self.configured = False

    @Slot()
    def disconnect_camera(self):
        self._release_camera()


class MainWindow(QMainWindow):
    request_connect = Signal()
    request_capture = Signal(str, int, dict)
    request_disconnect = Signal()
    request_update_params = Signal(dict)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Acquisizione remota Camera")
        self.resize(1120, 720)
        self.pending_dir = None
        self.pending_files = []
        self.preview_pixmap = None
        self.busy = False
        self.skip_missing_metadata_warning = False
        self.varieties = []
        self.fields = []
        self.field_suggestions = None

        self._build_ui()
        self._load_metadata()
        self._build_worker()
        self._refresh_counter()

    def _build_ui(self):
        # Usa QTabWidget per avere due pagine
        self.tab_widget = QTabWidget()
        self.setCentralWidget(self.tab_widget)

        # Pagina 1: Acquisizione (existing)
        self._build_acquisition_tab()

        # Pagina 2: Configurazione camera (new)
        self._build_camera_config_tab()

    def _build_acquisition_tab(self):
        """Build the existing acquisition tab."""
        self.tab1 = QWidget()
        outer_layout = QVBoxLayout(self.tab1)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        outer_layout.addWidget(splitter, 1)

        controls = QWidget()
        controls_layout = QVBoxLayout(controls)
        form = QFormLayout()
        controls_layout.addLayout(form)

        self.connection_label = QLabel("Fotocamera non connessa")
        self.connect_button = QPushButton("Connetti e configura")
        self.connect_button.clicked.connect(self._connect_camera)
        connection_row = QHBoxLayout()
        connection_row.addWidget(self.connection_label, 1)
        connection_row.addWidget(self.connect_button)
        form.addRow("Fotocamera", connection_row)

        # Campo di ricerca con autocompletamento QCompleter
        field_search_layout = QHBoxLayout()
        self.field_search = QLineEdit()
        self.field_search.setPlaceholderText("Inserisci il codice campo (es. 1, 367)")
        self.field_search.setClearButtonEnabled(True)
        self.field_search.textChanged.connect(self._filter_fields)
        self.field_search.installEventFilter(self)

        self.field_combo = QComboBox()
        self.field_combo.setEditable(True)
        self.field_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.field_combo.setPlaceholderText("Seleziona il campo")
        self.field_combo.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        # Completer per il campo usando QStringListModel
        self.field_completer = QCompleter()
        self.field_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.field_completer.setCompletionMode(
            QCompleter.CompletionMode.PopupCompletion
        )
        self.field_search.setCompleter(self.field_completer)
        self.field_completer.activated.connect(self._on_field_selected)

        field_search_layout.addWidget(QLabel("🔍"))
        field_search_layout.addWidget(self.field_search, 1)
        field_search_layout.addWidget(self.field_combo)
        form.addRow("Campo", field_search_layout)

        self.variety_search = QLineEdit()
        self.variety_search.setPlaceholderText("Cerca per codice o nome...")
        self.variety_search.setClearButtonEnabled(True)
        self.variety_search.textChanged.connect(self._filter_varieties)
        self.variety_search.installEventFilter(self)
        search_row = QHBoxLayout()
        search_icon = QLabel("🔍")
        search_icon.setToolTip("Ricerca varietà")
        search_row.addWidget(search_icon)
        search_row.addWidget(self.variety_search, 1)
        self.variety_count_label = QLabel()
        search_row.addWidget(self.variety_count_label)
        form.addRow("Ricerca varietà", search_row)

        self.variety_combo = QComboBox()
        self.variety_combo.setEditable(True)
        self.variety_combo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.variety_combo.setPlaceholderText("Seleziona o inserisci il codice varietà")
        form.addRow("Varietà", self.variety_combo)

        self.calibration_check = QCheckBox("Scatto di calibrazione")
        form.addRow("Tipo", self.calibration_check)

        self.counter_spin = QSpinBox()
        self.counter_spin.setRange(1, 99999)
        self.counter_spin.setToolTip(
            "Progressivo proposto dal contatore condiviso; può essere modificato."
        )
        form.addRow("Progressivo", self.counter_spin)

        self.save_path = QLineEdit(str(DEFAULT_SAVE_DIR))
        browse_button = QPushButton("Sfoglia...")
        browse_button.clicked.connect(self._choose_directory)
        directory_row = QHBoxLayout()
        directory_row.addWidget(self.save_path, 1)
        directory_row.addWidget(browse_button)
        form.addRow("Destinazione", directory_row)

        self.capture_button = QPushButton("Acquisisci immagine")
        self.capture_button.setMinimumHeight(48)
        self.capture_button.clicked.connect(self._start_capture)
        controls_layout.addWidget(self.capture_button)

        self.status_label = QLabel("Pronta")
        self.status_label.setWordWrap(True)
        controls_layout.addWidget(self.status_label)
        controls_layout.addStretch(1)

        preview_panel = QWidget()
        preview_layout = QVBoxLayout(preview_panel)
        self.preview_label = QLabel(
            "Dopo l'acquisizione, qui verrà mostrata l'anteprima JPEG."
        )
        self.preview_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_label.setMinimumSize(500, 420)
        self.preview_label.setStyleSheet(
            "QLabel { background: #202124; color: #dddddd; padding: 12px; }"
        )
        preview_layout.addWidget(self.preview_label, 1)

        decision_row = QHBoxLayout()
        self.discard_button = QPushButton("Scarta")
        self.discard_button.clicked.connect(self._discard_capture)
        self.save_button = QPushButton("Salva NEF + JPEG")
        self.save_button.clicked.connect(self._save_capture)
        self.discard_button.setMinimumSize(180, 58)
        self.save_button.setMinimumSize(220, 58)
        self.discard_button.setStyleSheet(
            """
            QPushButton {
                background-color: #c62828;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 12px 22px;
                font-size: 16px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: #d32f2f; }
            QPushButton:pressed { background-color: #9f1f1f; }
            QPushButton:disabled {
                background-color: #765b5b;
                color: #d8d8d8;
            }
            """
        )
        self.save_button.setStyleSheet(
            """
            QPushButton {
                background-color: #2e7d32;
                color: white;
                border: none;
                border-radius: 7px;
                padding: 12px 22px;
                font-size: 16px;
                font-weight: 700;
            }
            QPushButton:hover { background-color: #388e3c; }
            QPushButton:pressed { background-color: #1f5c23; }
            QPushButton:disabled {
                background-color: #5d705e;
                color: #d8d8d8;
            }
            """
        )
        self.discard_button.setEnabled(False)
        self.save_button.setEnabled(False)
        decision_row.addStretch(1)
        decision_row.addWidget(self.discard_button)
        decision_row.addWidget(self.save_button)
        preview_layout.addLayout(decision_row)

        splitter.addWidget(controls)
        splitter.addWidget(preview_panel)
        splitter.setSizes([420, 700])

        self.variety_suggestions = QListWidget(self.tab1)
        self.variety_suggestions.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.variety_suggestions.setUniformItemSizes(True)
        self.variety_suggestions.setStyleSheet(
            """
            QListWidget {
                background: white;
                color: #202124;
                border: 1px solid #7a7a7a;
                border-radius: 4px;
                padding: 3px;
            }
            QListWidget::item {
                min-height: 28px;
                padding: 3px 7px;
            }
            QListWidget::item:selected {
                background-color: #2f70b7;
                color: white;
            }
            """
        )
        self.variety_suggestions.itemClicked.connect(self._select_variety_item)
        self.variety_suggestions.hide()

    def _build_camera_config_tab(self):
        """Scheda di configurazione camera con tabella dinamica per brand."""
        tab2 = QWidget()
        layout = QVBoxLayout(tab2)

        self.options_by_brand = {
            "nikon": load_nikon_options(NIKON_OPTIONS),
            "canon": load_nikon_options(CANON_OPTIONS),
        }
        self.current_brand = "nikon"
        self.current_camera_params: dict[str, str] = {}
        self.param_combos: dict[str, QComboBox] = {}

        self.detected_camera_label = QLabel(
            "Fotocamera non ancora rilevata (caricati parametri Nikon di default)"
        )
        layout.addWidget(self.detected_camera_label)

        self.params_table = QTableWidget(0, 2, tab2)
        self.params_table.setHorizontalHeaderLabels(["Parametro", "Valore"])
        self.params_table.verticalHeader().setVisible(False)
        self.params_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.params_table, 1)

        self._populate_params_table(param_nikon)

        btn_layout = QHBoxLayout()
        self.btn_apply_config = QPushButton("Applica configurazione")
        self.btn_apply_config.clicked.connect(self._apply_camera_config)
        self.btn_reset_config = QPushButton("Ripristina default")
        self.btn_reset_config.clicked.connect(self._reset_camera_config)
        btn_layout.addWidget(self.btn_apply_config)
        btn_layout.addWidget(self.btn_reset_config)
        layout.addLayout(btn_layout)

        self.config_status = QLabel(
            "Modifica i parametri e clicca 'Applica configurazione'."
        )
        self.config_status.setWordWrap(True)
        layout.addWidget(self.config_status)

        self.tab_widget.addTab(self.tab1, "Acquisizione")
        self.tab_widget.addTab(tab2, "Configurazione Camera")
    
    def _populate_params_table(self, params_dict: dict[str, str]):
        """Ricostruisce le righe della tabella in base al dizionario attivo."""
        self.current_camera_params = dict(params_dict)
        self.param_combos.clear()
        self.params_table.setRowCount(len(self.current_camera_params))

        options_map = self.options_by_brand.get(self.current_brand, {})

        for row, (key, current_val) in enumerate(self.current_camera_params.items()):
            key_item = QTableWidgetItem(key)
            key_item.setFlags(key_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.params_table.setItem(row, 0, key_item)

            combo = QComboBox(self.params_table)
            choices = list(options_map.get(key, []))

            # Se per Canon non esiste ancora canon_options.txt, rende modificabile il campo
            if not choices:
                combo.setEditable(True)

            matched = next(
                (c for c in choices if c.casefold() == str(current_val).casefold()),
                None,
            )
            if matched is None:
                choices.insert(0, str(current_val))
                selected = str(current_val)
            else:
                selected = matched

            combo.addItems(choices)
            combo.setCurrentText(selected)
            self.params_table.setCellWidget(row, 1, combo)
            self.param_combos[key] = combo

        self.params_table.resizeColumnToContents(0)

    @Slot(str, str, dict)
    def _on_camera_detected(self, model_name: str, brand: str, active_params: dict):
        """Aggiorna la UI quando il worker rileva una Canon o una Nikon."""
        self.setWindowTitle(f"Acquisizione remota — {model_name}")
        if brand in BRAND_DEFAULTS:
            self.current_brand = brand
        self.detected_camera_label.setText(
            f"Fotocamera rilevata: {model_name} (profilo: {self.current_brand.upper()})"
        )
        self._populate_params_table(active_params)
        self.config_status.setText(
            f"Caricati automaticamente i parametri per {model_name}."
        )

    def _create_fields_list(self):
        """Crea una lista di stringhe per il QCompleter dai campi disponibili."""
        return [f"{code} — {name}" for code, name in self.fields]

    def _apply_camera_config(self):
        """Invia al worker i parametri modificati senza toccare camera_config.py."""
        if self.busy:
            return
        self.current_camera_params = {
            key: combo.currentText() for key, combo in self.param_combos.items()
        }
        self.request_update_params.emit(dict(self.current_camera_params))
        self.config_status.setText(
            "Parametri aggiornati in memoria (verranno applicati alla fotocamera)."
        )

    def _reset_camera_config(self):
        """Ripristina in memoria i valori originali del brand rilevato (Canon o Nikon)."""
        if self.busy:
            return
        default_dict = BRAND_DEFAULTS.get(self.current_brand, param_nikon)
        self._populate_params_table(default_dict)
        self.request_update_params.emit(dict(self.current_camera_params))
        self.config_status.setText(
            f"Parametri ripristinati ai default {self.current_brand.upper()}."
        )

    def _build_worker(self):
        self.worker_thread = QThread(self)
        self.worker = CameraWorker()
        self.worker.moveToThread(self.worker_thread)
        self.request_connect.connect(self.worker.connect_and_configure)
        self.worker.camera_detected.connect(self._on_camera_detected)
        self.request_capture.connect(self.worker.acquire)
        self.request_disconnect.connect(self.worker.disconnect_camera)
        self.worker.connected.connect(self._camera_connected)
        self.worker.captured.connect(self._capture_ready)
        self.worker.error.connect(self._operation_failed)
        self.worker.status.connect(self._show_status)
        self.worker_thread.start()
        self.request_update_params.connect(self.worker.update_params)

    def _load_metadata(self):
        try:
            with VARIETIES_FILE.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.DictReader(stream))
                for row in rows:
                    # CSV columns: variety_code, variety_name
                    code = (row.get("variety_code") or "").strip()
                    name = (row.get("variety_name") or "").strip()
                    # Fallback to old column names for compatibility
                    if not code:
                        code = (row.get("Codice") or "").strip()
                    if not name:
                        name = (row.get("Varieta") or "").strip()
                    if code:
                        self.varieties.append((code, name))
            self._filter_varieties()
        except Exception as exc:
            self._metadata_warning("varietà", exc)

        try:
            connection = duckdb.connect()
            rows = connection.execute(
                "SELECT site_code, site_name "
                "FROM read_parquet(?) "
                "WHERE site_code IS NOT NULL "
                "ORDER BY site_code",
                [str(FIELDS_FILE)],
            ).fetchall()
            connection.close()
            for raw_code, raw_name in rows:
                try:
                    code_str = str(raw_code).strip()
                    if "." in code_str:
                        try:
                            f_val = float(code_str)
                            code = str(int(f_val)) if f_val.is_integer() else code_str
                        except ValueError:
                            code = code_str
                    else:
                        code = code_str

                    name = str(raw_name or "").strip()
                    self.fields.append((code, name))
                except Exception as e:
                    print(f"Error processing row {raw_code}: {e}")
                    continue
        except Exception as exc:
            self._metadata_warning("campi", exc)

        # Popola il campo combo con i campi disponibili
        for code, name in self.fields:
            self.field_combo.addItem(f"{code} — {name}", code)

        self.field_combo.setCurrentIndex(-1)
        self.variety_combo.setCurrentIndex(-1)
        self.field_combo.setEditText(str(default_site))
        self.variety_combo.setEditText(str(default_variety))

        # Inizializza il completer con la lista dei campi
        self.field_completer.setModel(self._create_filtered_model(""))

    # ... (rest of the methods continue as before)
    # I need to copy the remaining methods from the original file

    @Slot(str)
    def _select_variety_suggestion(self, suggestion):
        code = suggestion.split(" — ", 1)[0].strip()
        self.variety_search.setText(suggestion)
        for index in range(self.variety_combo.count()):
            if str(self.variety_combo.itemData(index)) == code:
                self.variety_combo.setCurrentIndex(index)
                break
        self.variety_suggestions.hide()
        self.variety_search.setFocus(Qt.FocusReason.OtherFocusReason)

    @Slot(QListWidgetItem)
    def _select_variety_item(self, item):
        self._select_variety_suggestion(item.text())

    @Slot(str)
    def _on_field_selected(self, text):
        """Handle field completer selection - set field_combo to the selected field."""
        self.field_combo.setCurrentText(text)
        self.field_search.clear()
        self.field_completer.popup().hide()

    @Slot()
    def _filter_fields(self):
        query = self.field_search.text().strip().casefold()
        model = self._create_filtered_model(query)

        self.field_completer.setModel(model)

        # Mostra suggerimenti se stiamo digitando
        if query:
            self.field_search.setStyleSheet("QLineEdit { border: 2px solid #2f70b7; }")
        else:
            self.field_search.setStyleSheet("QLineEdit { border: 1px solid #7a7a7a; }")

        # Mostra suggerimenti in una lista sotto il campo di ricerca
        if query:
            self._show_field_suggestions(query)
        else:
            if self.field_suggestions is not None:
                self.field_suggestions.hide()

    def _create_filtered_model(self, query):
        model = QStringListModel()
        all_items = self._create_fields_list()

        exact_matches = []
        partial_matches = []

        for item in all_items:
            # L'item è nel formato "code — name"
            parts = item.split(" — ", 1)
            code = parts[0] if len(parts) > 1 else parts[0]
            display = item.casefold()

            if not query:
                partial_matches.append(item)
            elif query in display:
                exact_matches.append(item)
            elif query in code:
                partial_matches.append(item)

        matches = exact_matches + partial_matches[:20]
        model.setStringList(matches)
        return model

    def _show_field_suggestions(self, query):
        """Show field suggestions in a list below the search field, like variety search."""
        if hasattr(self, "field_suggestions") and self.field_suggestions is not None:
            self.field_suggestions.deleteLater()

        self.field_suggestions = QListWidget(self.tab_widget)
        self.field_suggestions.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.field_suggestions.setUniformItemSizes(True)
        self.field_suggestions.setStyleSheet(
            """
            QListWidget {
                background: white;
                color: #202124;
                border: 1px solid #7a7a7a;
                border-radius: 4px;
                padding: 3px;
            }
            QListWidget::item {
                min-height: 28px;
                padding: 3px 7px;
            }
            QListWidget::item:selected {
                background-color: #2f70b7;
                color: white;
            }
            """
        )
        self.field_suggestions.itemClicked.connect(self._on_field_suggestion_clicked)
        self.field_suggestions.hide()

        # Cerca corrispondenze usando matching iniziale come le varietà
        matches = []
        for item in self._create_fields_list():
            parts = item.split(" — ", 1)
            code = parts[0] if len(parts) > 1 else parts[0]
            display = item.casefold()

            # Initial character matching: query all'inizio di code o display
            # O matching parziale ovunque nel code o display
            if query in display or query in code:
                matches.append(item)

        # Show up to 50 matches
        for item in matches[:50]:
            self.field_suggestions.addItem(item)

        # Position below the field search
        position = self.field_search.mapTo(
            self.tab_widget,
            self.field_search.rect().bottomLeft(),
        )
        width = min(self.field_search.width() + 20, 400)
        height = min(300, len(matches) * 35 + 8)
        self.field_suggestions.setGeometry(
            position.x(),
            position.y() + 2,
            width,
            height,
        )
        self.field_suggestions.show()
        self.field_suggestions.raise_()

    def _on_field_suggestion_clicked(self, item):
        """Handle field suggestion click - set field_search text and combo."""
        suggestion_text = item.text()
        self.field_search.setText(suggestion_text)
        # Also set the field_combo
        for index in range(self.field_combo.count()):
            if self.field_combo.itemText(index) == suggestion_text:
                self.field_combo.setCurrentIndex(index)
                break
        self.field_suggestions.hide()
        self.field_search.setFocus(Qt.FocusReason.OtherFocusReason)

    @Slot(str)
    def _filter_varieties(self):
        query = self.variety_search.text().strip().casefold()

        self.variety_combo.blockSignals(True)
        self.variety_combo.clear()

        matches = [
            (code, name)
            for code, name in self.varieties
            if not query or query in f"{code} — {name}".casefold()
        ]

        for code, name in matches:
            self.variety_combo.addItem(f"{code} — {name}", code)

        self.variety_combo.setCurrentIndex(-1)
        self.variety_combo.blockSignals(False)

        self.variety_count_label.setText(f"{len(matches)}/{len(self.varieties)}")
        self.variety_suggestions.clear()
        for code, name in matches[:50]:
            self.variety_suggestions.addItem(f"{code} — {name}")

        if query and matches and self.variety_search.hasFocus():
            self._show_variety_suggestions()
        else:
            self.variety_suggestions.hide()
    
    def _show_variety_suggestions(self):
        position = self.variety_search.mapTo(
            self.tab1,
            self.variety_search.rect().bottomLeft(),
        )
        width = max(self.variety_search.width(), 320)
        height = min(260, self.variety_suggestions.count() * 30 + 8)
        self.variety_suggestions.setGeometry(position.x(), position.y() + 2, width, height)
        self.variety_suggestions.show()
        self.variety_suggestions.raise_()

    def eventFilter(self, watched, event):
        variety_search = getattr(self, "variety_search", None)
        variety_suggestions = getattr(self, "variety_suggestions", None)
        if (
            variety_search is not None
            and variety_suggestions is not None
            and watched is variety_search
            and event.type() == QEvent.Type.KeyPress
            and variety_suggestions.isVisible()
        ):
            key = event.key()
            current = self.variety_suggestions.currentRow()
            if key == Qt.Key.Key_Down:
                last = self.variety_suggestions.count() - 1
                self.variety_suggestions.setCurrentRow(min(current + 1, last))
                return True
            if key == Qt.Key.Key_Up:
                self.variety_suggestions.setCurrentRow(max(current - 1, 0))
                return True
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                item = self.variety_suggestions.currentItem()
                if item is None and self.variety_suggestions.count():
                    item = self.variety_suggestions.item(0)
                if item is not None:
                    self._select_variety_suggestion(item.text())
                return True
            if key == Qt.Key.Key_Escape:
                self.variety_suggestions.hide()
                return True
        return super().eventFilter(watched, event)

    def _metadata_warning(self, dataset, exc):
        QMessageBox.warning(
            self,
            "Dati non disponibili",
            f"Impossibile caricare l'elenco {dataset}. "
            f"Resta possibile inserire il codice manualmente.\n\n{exc}",
        )

    @staticmethod
    def _combo_code(combo):
        index = combo.currentIndex()
        if index >= 0 and combo.currentText() == combo.itemText(index):
            return str(combo.itemData(index)).strip()
        return combo.currentText().strip()

    def _refresh_counter(self):
        self.counter_spin.setValue(get_next_shot_number(COUNTER_FILE))

    def _choose_directory(self):
        selected = QFileDialog.getExistingDirectory(
            self,
            "Scegli la cartella di destinazione",
            self.save_path.text(),
        )
        if selected:
            self.save_path.setText(selected)

    def _connect_camera(self):
        if self.busy:
            return
        self._set_busy(True)
        self.request_connect.emit()

    def _camera_connected(self, message):
        self.connection_label.setText(message)
        self._show_status("Fotocamera pronta.")
        self._set_busy(False)

    def _start_capture(self):
        if self.pending_files:
            QMessageBox.information(
                self,
                "Anteprima in attesa",
                "Salva o scarta l'acquisizione corrente prima di continuare.",
            )
            return

        site = self._combo_code(self.field_combo)
        variety = self._combo_code(self.variety_combo)
        destination = Path(self.save_path.text().strip()).expanduser()
        if (not site or not variety) and not self.skip_missing_metadata_warning:
            msg = QMessageBox(self)
            msg.setIcon(QMessageBox.Icon.Warning)
            msg.setWindowTitle("Metadati incompleti")
            msg.setText("Attenzione: non sono stati selezionati sito e varietà.")
            msg.setInformativeText("Vuoi procedere comunque con lo scatto?")

            dont_show_cb = QCheckBox("Non mostrare più", msg)
            msg.setCheckBox(dont_show_cb)

            continue_btn = msg.addButton(
                "Continua comunque", QMessageBox.ButtonRole.AcceptRole
            )
            msg.addButton("Annulla", QMessageBox.ButtonRole.RejectRole)
            msg.exec()

            if msg.clickedButton() != continue_btn:
                return

            if dont_show_cb.isChecked():
                self.skip_missing_metadata_warning = True
        if not self.save_path.text().strip():
            QMessageBox.warning(
                self,
                "Destinazione mancante",
                "Scegli la cartella in cui salvare le immagini.",
            )
            return

        try:
            destination.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            QMessageBox.critical(
                self,
                "Destinazione non accessibile",
                str(exc),
            )
            return

        self.pending_dir = Path(tempfile.mkdtemp(prefix="nikon_d80_"))
        metadata = {
            "site": site,
            "variety": variety,
            "is_calib": self.calibration_check.isChecked(),
            "imageformat": self.current_camera_params.get("imageformat") or self.current_camera_params.get("imagequality", "")
        }
        self._set_busy(True)
        self.preview_pixmap = None
        self.preview_label.setPixmap(QPixmap())
        self.preview_label.setText("Acquisizione in corso...")
        self.request_capture.emit(
            str(self.pending_dir),
            self.counter_spin.value(),
            metadata,
        )

    def _capture_ready(self, paths):
        self.pending_files = [Path(path) for path in paths]
        jpeg = next(
            (
                path
                for path in self.pending_files
                if path.suffix.lower() in {".jpg", ".jpeg"}
            ),
            None,
        )
        if jpeg is not None:
            pixmap = QPixmap(str(jpeg))
            if pixmap.isNull():
                self.preview_label.setText("JPEG acquisito, anteprima non leggibile.")
            else:
                self.preview_pixmap = pixmap
                self._update_preview()
        else:
            self.preview_label.setText(
                "Acquisizione completata senza JPEG. Il file può comunque essere salvato."
            )

        names = ", ".join(path.name for path in self.pending_files)
        self._show_status(f"Anteprima pronta: {names}")
        self.save_button.setEnabled(True)
        self.discard_button.setEnabled(True)
        self.capture_button.setEnabled(False)
        self._set_busy(False)

    def _save_capture(self):
        destination = Path(self.save_path.text().strip()).expanduser()
        destination.mkdir(parents=True, exist_ok=True)
        targets = [destination / path.name for path in self.pending_files]
        collisions = [path.name for path in targets if path.exists()]
        if collisions:
            QMessageBox.critical(
                self,
                "File già esistenti",
                "Il salvataggio è stato annullato per non sovrascrivere: "
                + ", ".join(collisions),
            )
            return

        try:
            partials = [target.with_name(f".{target.name}.part") for target in targets]
            committed = []
            for source, partial in zip(self.pending_files, partials):
                shutil.copy2(source, partial)
            for partial, target in zip(partials, targets):
                partial.replace(target)
                committed.append(target)
            save_shot_number(self.counter_spin.value(), COUNTER_FILE)
            saved = targets
        except Exception as exc:
            for partial in locals().get("partials", []):
                partial.unlink(missing_ok=True)
            for target in locals().get("committed", []):
                target.unlink(missing_ok=True)
            QMessageBox.critical(self, "Errore durante il salvataggio", str(exc))
            return

        self._clear_pending()
        self._refresh_counter()
        self._show_status("Salvati: " + ", ".join(str(path) for path in saved))

    def _discard_capture(self):
        answer = QMessageBox.question(
            self,
            "Scartare l'acquisizione?",
            "I file temporanei NEF/JPEG verranno eliminati e il contatore "
            "non verrà aggiornato.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._clear_pending()
            self._show_status("Acquisizione scartata; contatore invariato.")

    def _clear_pending(self):
        if self.pending_dir is not None:
            shutil.rmtree(self.pending_dir, ignore_errors=True)
        self.pending_dir = None
        self.pending_files = []
        self.preview_pixmap = None
        self.preview_label.setPixmap(QPixmap())
        self.preview_label.setText(
            "Dopo l'acquisizione, qui verrà mostrata l'anteprima JPEG."
        )
        self.save_button.setEnabled(False)
        self.discard_button.setEnabled(False)
        self.capture_button.setEnabled(True)

    def _set_busy(self, busy):
        self.busy = busy
        self.connect_button.setEnabled(not busy)
        self.capture_button.setEnabled(not busy and not self.pending_files)

    @Slot(str)
    def _show_status(self, message):
        self.status_label.setText(message)

    @Slot(str)
    def _operation_failed(self, message):
        self._set_busy(False)
        if self.pending_dir is not None and not self.pending_files:
            shutil.rmtree(self.pending_dir, ignore_errors=True)
            self.pending_dir = None
        self.preview_label.setText("Acquisizione non riuscita.")
        self._show_status(f"Errore: {message}")
        QMessageBox.critical(self, "Errore fotocamera", message)

    def _update_preview(self):
        if self.preview_pixmap is None:
            return
        available = self.preview_label.size()
        self.preview_label.setPixmap(
            self.preview_pixmap.scaled(
                available,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._update_preview()
        if self.variety_suggestions.isVisible():
            self._show_variety_suggestions()

    def closeEvent(self, event: QCloseEvent):
        if self.busy:
            QMessageBox.information(
                self,
                "Operazione in corso",
                "Attendi il termine dell'operazione prima di chiudere.",
            )
            event.ignore()
            return
        if self.pending_files:
            answer = QMessageBox.question(
                self,
                "Acquisizione non salvata",
                "Chiudendo la finestra l'acquisizione in anteprima verrà scartata. "
                "Continuare?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self._clear_pending()
        if self.worker_thread.isRunning():
            QMetaObject.invokeMethod(
                self.worker,
                "disconnect_camera",
                Qt.ConnectionType.BlockingQueuedConnection,
            )
        self.worker_thread.quit()
        self.worker_thread.wait(3000)
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Nikon D80 Remote Capture")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
