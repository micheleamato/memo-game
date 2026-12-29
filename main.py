import os
import io
import math
import wave
import struct
import random
from PIL import Image as PILImage, ImageOps

from kivy.app import App
from kivy.clock import Clock
from kivy.core.audio import SoundLoader
from kivy.animation import Animation
from kivy.graphics import Color, RoundedRectangle, Rectangle
from kivy.storage.jsonstore import JsonStore
from kivy.utils import platform
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.uix.image import Image
from kivy.uix.modalview import ModalView
from kivy.uix.slider import Slider

try:
    from plyer import filechooser
except ImportError:
    filechooser = None

if platform == 'android':
    from android import activity
    from jnius import autoclass
    Intent = autoclass('android.content.Intent')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_VICTORY_MSG = "Complimenti! Hai trovato tutte le coppie!"

# Variabili globali inizializzate in sicurezza all'avvio dell'app (in MemoApp.build)
DEFAULT_PATH = ""
CONFIG_PATH = ""
SOUNDS_DIR = ""
VICTORY_WAV_PATH = ""
store = None


def init_app_paths(app_instance):
    """Inizializza tutti i percorsi scrivibili in sicurezza dopo l'avvio di Kivy/Android."""
    global DEFAULT_PATH, CONFIG_PATH, SOUNDS_DIR, VICTORY_WAV_PATH, store

    if platform == 'android':
        PythonActivity = autoclass('org.kivy.android.PythonActivity')
        context = PythonActivity.mActivity
        ext_dir = context.getExternalFilesDir(None)
        if ext_dir is not None:
            base_storage = ext_dir.getAbsolutePath()
        else:
            base_storage = app_instance.user_data_dir
    else:
        base_storage = os.path.join(os.path.expanduser("~"), "Downloads")

    DEFAULT_PATH = os.path.join(base_storage, "MemoPhotos")
    CONFIG_PATH = os.path.join(base_storage, "memo_config.json")
    SOUNDS_DIR = os.path.join(base_storage, "sounds")

    os.makedirs(DEFAULT_PATH, exist_ok=True)
    os.makedirs(SOUNDS_DIR, exist_ok=True)

    VICTORY_WAV_PATH = os.path.join(SOUNDS_DIR, "victory.wav")

    store = JsonStore(CONFIG_PATH)
    ensure_sounds()


def is_sound_enabled():
    """Restituisce True se i suoni sono attivi nelle impostazioni."""
    if store is not None and store.exists('settings'):
        return store.get('settings').get('sound_enabled', True)
    return True


def get_internal_photos():
    """Restituisce la lista ordinata dei percorsi delle foto nella galleria interna."""
    valid_extensions = ('.png', '.jpg', '.jpeg', '.webp')
    if not DEFAULT_PATH or not os.path.exists(DEFAULT_PATH):
        return []
    files = [
        os.path.join(DEFAULT_PATH, f)
        for f in os.listdir(DEFAULT_PATH)
        if f.lower().endswith(valid_extensions)
    ]
    files.sort()
    return files


def ensure_sounds():
    """Genera il file audio per la vittoria finale nella cartella scrivibile se non esiste ancora."""
    sample_rate = 44100

    # Fanfara per la vittoria finale
    if not os.path.exists(VICTORY_WAV_PATH):
        sequence = [
            ([523.25], 0.14),                    # Do5
            ([659.25], 0.14),                    # Mi5
            ([783.99], 0.14),                    # Sol5
            ([1046.50, 783.99, 659.25], 0.22),   # Do6 + accordo
            ([783.99], 0.14),                    # Sol5
            ([1046.50, 1318.51, 1567.98], 0.85)  # Gran finale (Do6 + Mi6 + Sol6)
        ]

        with wave.open(VICTORY_WAV_PATH, "w") as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)
            wav_file.setframerate(sample_rate)

            frames = bytearray()
            for freqs, dur in sequence:
                total_samples = int(sample_rate * dur)
                decay = 2.2 if dur > 0.5 else 4.5
                for i in range(total_samples):
                    t = i / sample_rate
                    env = min(1.0, i / 350.0) * math.exp(-decay * t)
                    val = 0.0
                    for f in freqs:
                        val += 0.75 * math.sin(2 * math.pi * f * t) + 0.25 * math.sin(2 * math.pi * (f * 2) * t)
                    val /= len(freqs)
                    sample = int(max(-1.0, min(1.0, val * env * 0.85)) * 32767)
                    frames.extend(struct.pack("<h", sample))
            wav_file.writeframes(frames)


class RoundedButton(Button):
    """Pulsante personalizzato ad alta leggibilità con angoli arrotondati ed effetto rilievo."""
    def __init__(self, bg_color=(0.18, 0.75, 0.42, 1), radius=25, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_down = ''
        self.background_color = (0, 0, 0, 0)
        self.bg_color = bg_color
        self.radius = [radius]
        self.bold = True
        self.halign = 'center'
        self.valign = 'middle'

        with self.canvas.before:
            self.shadow_color = Color(0, 0, 0, 0.35)
            self.shadow_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=self.radius)
            self.rect_color = Color(*self.bg_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=self.radius)

        self.bind(pos=self._update_graphics, size=self._update_graphics, state=self._update_state)

    def set_bg_color(self, new_color):
        self.bg_color = new_color
        self.rect_color.rgba = new_color
        self._update_graphics()

    def _update_graphics(self, *args):
        self.text_size = (self.width * 0.92, None)
        self.shadow_rect.pos = (self.x, self.y - 5)
        self.shadow_rect.size = self.size
        offset = -3 if self.state == 'down' else 0
        self.rect.pos = (self.x, self.y + offset)
        self.rect.size = self.size

    def _update_state(self, instance, value):
        if value == 'down':
            self.rect_color.rgba = (
                self.bg_color[0] * 0.8,
                self.bg_color[1] * 0.8,
                self.bg_color[2] * 0.8,
                1
            )
        else:
            self.rect_color.rgba = self.bg_color
        self._update_graphics()


class MainMenuScreen(Screen):
    """Schermata principale ad alta leggibilità."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation='vertical', padding=[35, 30, 35, 30], spacing=28)

        title = Label(
            text="MEMO GAME",
            font_size=52,
            bold=True,
            color=(0.95, 0.97, 1, 1),
            size_hint_y=0.30
        )
        layout.add_widget(title)

        btn_play = RoundedButton(
            text="GIOCA",
            font_size=40,
            size_hint_y=0.30,
            bg_color=(0.15, 0.78, 0.42, 1),
            radius=30
        )
        btn_play.bind(on_press=self.start_game)
        layout.add_widget(btn_play)

        btn_options = RoundedButton(
            text="OPZIONI",
            font_size=30,
            size_hint_y=0.20,
            bg_color=(0.22, 0.55, 0.92, 1),
            radius=24
        )
        btn_options.bind(on_press=self.go_to_options)
        layout.add_widget(btn_options)

        self.error_label = Label(
            text="",
            font_size=22,
            bold=True,
            color=(1, 0.4, 0.4, 1),
            halign='center',
            size_hint_y=0.20
        )
        self.error_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width * 0.95, None)))
        layout.add_widget(self.error_label)

        self.add_widget(layout)

    def on_enter(self):
        self.error_label.text = ""

    def start_game(self, instance):
        images = get_internal_photos()

        if len(images) < 2:
            self.error_label.text = f"Trovate solo {len(images)} foto.\nVai in OPZIONI e importa almeno 2 foto!"
            return

        game_screen = self.manager.get_screen('game')
        game_screen.setup_game(images)
        self.manager.current = 'game'

    def go_to_options(self, instance):
        self.manager.current = 'options'


class InternalGalleryScreen(Screen):
    """Schermata per sfogliare le foto della galleria interna ed eliminare quelle indesiderate."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        main_layout = BoxLayout(orientation='vertical', padding=[20, 18, 20, 18], spacing=14)

        self.header_label = Label(
            text="GALLERIA INTERNA (0 foto)",
            font_size=30,
            bold=True,
            color=(0.95, 0.97, 1, 1),
            size_hint_y=0.10
        )
        main_layout.add_widget(self.header_label)

        self.scroll = ScrollView(size_hint_y=0.76, do_scroll_x=False)
        self.grid = GridLayout(cols=2, spacing=16, padding=[5, 5, 5, 5], size_hint_y=None)
        self.grid.bind(minimum_height=self.grid.setter('height'))
        self.scroll.add_widget(self.grid)
        main_layout.add_widget(self.scroll)

        btn_back = RoundedButton(
            text="TORNA ALLE OPZIONI",
            font_size=26,
            size_hint_y=0.14,
            bg_color=(0.22, 0.55, 0.92, 1),
            radius=22
        )
        btn_back.bind(on_press=self.go_back)
        main_layout.add_widget(btn_back)

        self.add_widget(main_layout)

    def on_enter(self):
        self.refresh_gallery()

    def refresh_gallery(self):
        self.grid.clear_widgets()
        photos = get_internal_photos()
        count = len(photos)
        self.header_label.text = f"GALLERIA INTERNA ({count} foto)"

        if count == 0:
            self.grid.cols = 1
            empty_lbl = Label(
                text="Nessuna foto presente nella galleria interna.\nTorna indietro e premi 'Importa Nuove Foto'.",
                font_size=24,
                bold=True,
                halign='center',
                color=(0.8, 0.85, 0.95, 1),
                size_hint_y=None,
                height=220
            )
            empty_lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width * 0.9, None)))
            self.grid.add_widget(empty_lbl)
            return

        self.grid.cols = 2
        for photo_path in photos:
            card = BoxLayout(
                orientation='vertical',
                padding=10,
                spacing=10,
                size_hint_y=None,
                height=260
            )
            with card.canvas.before:
                Color(0.16, 0.24, 0.38, 1)
                bg_rect = RoundedRectangle(pos=card.pos, size=card.size, radius=[18])
            card.bind(
                pos=lambda inst, val, r=bg_rect: setattr(r, 'pos', inst.pos),
                size=lambda inst, val, r=bg_rect: setattr(r, 'size', inst.size)
            )

            img_widget = Image(source=photo_path, fit_mode="contain", size_hint_y=0.72)
            btn_delete = RoundedButton(
                text="ELIMINA",
                font_size=22,
                size_hint_y=0.28,
                bg_color=(0.85, 0.25, 0.25, 1),
                radius=14
            )
            btn_delete.bind(on_press=lambda inst, p=photo_path: self.confirm_delete(p))

            card.add_widget(img_widget)
            card.add_widget(btn_delete)
            self.grid.add_widget(card)

    def confirm_delete(self, photo_path):
        """Mostra una finestra di conferma con scritte grandi prima di cancellare la foto."""
        modal = ModalView(size_hint=(0.90, 0.72), background_color=(0, 0, 0, 0.80), auto_dismiss=False)
        box = BoxLayout(orientation='vertical', padding=22, spacing=16)

        with box.canvas.before:
            Color(0.14, 0.22, 0.36, 1)
            bg_rect = RoundedRectangle(pos=box.pos, size=box.size, radius=[24])
        box.bind(
            pos=lambda inst, val: setattr(bg_rect, 'pos', inst.pos),
            size=lambda inst, val: setattr(bg_rect, 'size', inst.size)
        )

        lbl_title = Label(
            text="Vuoi eliminare questa foto?",
            font_size=28,
            bold=True,
            color=(1, 0.9, 0.3, 1),
            halign='center',
            size_hint_y=0.18
        )
        lbl_title.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width * 0.95, None)))

        preview = Image(source=photo_path, fit_mode="contain", size_hint_y=0.52)

        btn_row = BoxLayout(orientation='horizontal', spacing=16, size_hint_y=0.30)

        btn_cancel = RoundedButton(
            text="ANNULLA",
            font_size=24,
            bg_color=(0.45, 0.50, 0.58, 1),
            radius=18
        )
        btn_cancel.bind(on_press=lambda inst: modal.dismiss())

        btn_yes = RoundedButton(
            text="ELIMINA",
            font_size=24,
            bg_color=(0.85, 0.25, 0.25, 1),
            radius=18
        )

        def do_delete(inst):
            modal.dismiss()
            if os.path.exists(photo_path):
                try:
                    os.remove(photo_path)
                except Exception as e:
                    print(f"Errore rimozione file: {e}")
            self.refresh_gallery()

        btn_yes.bind(on_press=do_delete)

        btn_row.add_widget(btn_cancel)
        btn_row.add_widget(btn_yes)

        box.add_widget(lbl_title)
        box.add_widget(preview)
        box.add_widget(btn_row)
        modal.add_widget(box)
        modal.open()

    def go_back(self, instance):
        self.manager.current = 'options'


class OptionsScreen(Screen):
    """Schermata Opzioni con conteggio foto ben visibile, toggle suoni e accesso alla galleria interna."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.sound_enabled = True

        layout = BoxLayout(orientation='vertical', padding=[25, 14, 25, 14], spacing=10)

        layout.add_widget(Label(text="OPZIONI", font_size=32, bold=True, size_hint_y=0.08))

        count_box = BoxLayout(padding=[12, 6, 12, 6], size_hint_y=0.09)
        with count_box.canvas.before:
            Color(0.16, 0.26, 0.42, 1)
            self.count_bg = RoundedRectangle(pos=count_box.pos, size=count_box.size, radius=[16])
        count_box.bind(
            pos=lambda inst, val: setattr(self.count_bg, 'pos', inst.pos),
            size=lambda inst, val: setattr(self.count_bg, 'size', inst.size)
        )

        self.gallery_count_label = Label(
            text="Foto nella galleria: 0",
            font_size=24,
            bold=True,
            color=(0.35, 0.95, 0.55, 1)
        )
        count_box.add_widget(self.gallery_count_label)
        layout.add_widget(count_box)

        btn_import = RoundedButton(
            text="Importa Nuove Foto",
            font_size=24,
            size_hint_y=0.11,
            bg_color=(0.18, 0.72, 0.35, 1),
            radius=18
        )
        btn_import.bind(on_press=self.open_gallery)
        layout.add_widget(btn_import)

        btn_manage = RoundedButton(
            text="Gestisci / Elimina Foto",
            font_size=23,
            size_hint_y=0.11,
            bg_color=(0.90, 0.52, 0.16, 1),
            radius=18
        )
        btn_manage.bind(on_press=self.open_internal_gallery)
        layout.add_widget(btn_manage)

        self.btn_sound = RoundedButton(
            text="Suoni: ATTIVI",
            font_size=23,
            size_hint_y=0.11,
            bg_color=(0.18, 0.68, 0.45, 1),
            radius=18
        )
        self.btn_sound.bind(on_press=self.toggle_sound)
        layout.add_widget(self.btn_sound)

        self.pairs_label = Label(
            text="Coppie: 8 (16 carte)",
            font_size=23,
            bold=True,
            size_hint_y=0.06
        )
        layout.add_widget(self.pairs_label)

        self.pairs_slider = Slider(min=2, max=12, value=8, step=1, size_hint_y=0.08)
        self.pairs_slider.bind(value=self.on_pairs_change)
        layout.add_widget(self.pairs_slider)

        layout.add_widget(Label(text="Messaggio di vittoria:", font_size=21, bold=True, size_hint_y=0.05))
        self.victory_msg_input = TextInput(multiline=False, font_size=21, size_hint_y=0.09)
        layout.add_widget(self.victory_msg_input)

        btn_save = RoundedButton(
            text="Salva Impostazioni",
            font_size=24,
            size_hint_y=0.11,
            bg_color=(0.20, 0.58, 0.95, 1),
            radius=18
        )
        btn_save.bind(on_press=self.save_settings)
        layout.add_widget(btn_save)

        btn_back = RoundedButton(
            text="Torna al Menu",
            font_size=24,
            size_hint_y=0.11,
            bg_color=(0.45, 0.50, 0.58, 1),
            radius=18
        )
        btn_back.bind(on_press=self.go_back)
        layout.add_widget(btn_back)

        self.status_label = Label(text="", font_size=19, bold=True, size_hint_y=0.07, halign='center')
        self.status_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width * 0.95, None)))
        layout.add_widget(self.status_label)

        self.on_enter()
        self.add_widget(layout)

    def _update_sound_button_ui(self):
        if self.sound_enabled:
            self.btn_sound.text = "Suoni: ATTIVI"
            self.btn_sound.set_bg_color((0.18, 0.68, 0.45, 1))
        else:
            self.btn_sound.text = "Suoni: DISATTIVATI"
            self.btn_sound.set_bg_color((0.55, 0.35, 0.38, 1))

    def toggle_sound(self, instance):
        self.sound_enabled = not self.sound_enabled
        self._update_sound_button_ui()
        if store is not None:
            current_msg = self.victory_msg_input.text.strip() or DEFAULT_VICTORY_MSG
            num_pairs = int(self.pairs_slider.value)
            store.put(
                'settings',
                folder_path=DEFAULT_PATH,
                victory_msg=current_msg,
                num_pairs=num_pairs,
                sound_enabled=self.sound_enabled
            )

    def on_pairs_change(self, instance, value):
        num_pairs = int(value)
        self.pairs_label.text = f"Coppie: {num_pairs} ({num_pairs * 2} carte)"
        if store is not None:
            current_msg = self.victory_msg_input.text.strip() or DEFAULT_VICTORY_MSG
            store.put(
                'settings',
                folder_path=DEFAULT_PATH,
                victory_msg=current_msg,
                num_pairs=num_pairs,
                sound_enabled=self.sound_enabled
            )

    def on_enter(self):
        self.status_label.text = ""
        self.update_photo_count()
        if store is not None and store.exists('settings'):
            settings = store.get('settings')
            self.victory_msg_input.text = settings.get('victory_msg', DEFAULT_VICTORY_MSG)
            saved_pairs = settings.get('num_pairs', 8)
            self.pairs_slider.value = saved_pairs
            self.pairs_label.text = f"Coppie: {saved_pairs} ({saved_pairs * 2} carte)"
            self.sound_enabled = settings.get('sound_enabled', True)
        else:
            self.victory_msg_input.text = DEFAULT_VICTORY_MSG
            self.pairs_slider.value = 8
            self.sound_enabled = True
        self._update_sound_button_ui()

    def update_photo_count(self):
        count = len(get_internal_photos())
        self.gallery_count_label.text = f"Foto nella galleria: {count}"
        if count < 2:
            self.gallery_count_label.color = (1, 0.45, 0.45, 1)
        else:
            self.gallery_count_label.color = (0.35, 0.95, 0.55, 1)

    def open_internal_gallery(self, instance):
        self.manager.current = 'internal_gallery'

    def open_gallery(self, instance):
        if platform == 'android':
            try:
                activity.unbind(on_activity_result=self._on_android_activity_result)
                activity.bind(on_activity_result=self._on_android_activity_result)

                # ACTION_OPEN_DOCUMENT è lo standard raccomandato da Android 10+
                intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
                intent.setType("image/*")
                intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, True)
                intent.addCategory(Intent.CATEGORY_OPENABLE)
                # Concede esplicitamente il permesso di lettura temporaneo sull'URI
                intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)

                PythonActivity = autoclass('org.kivy.android.PythonActivity')
                chooser = Intent.createChooser(intent, "Seleziona le foto")
                PythonActivity.mActivity.startActivityForResult(chooser, 1001)
            except Exception as e:
                self.status_label.color = (1, 0.3, 0.3, 1)
                self.status_label.text = f"Errore galleria: {e}"
        else:
            try:
                filechooser.open_file(
                    on_selection=self.handle_selection,
                    multiple=True,
                    filters=[["Immagini", "*.png", "*.jpg", "*.jpeg", "*.webp"]]
                )
            except Exception as e:
                self.status_label.color = (1, 0.3, 0.3, 1)
                self.status_label.text = f"Errore galleria: {e}"

    def _on_android_activity_result(self, request_code, result_code, intent):
        if request_code != 1001:
            return
        activity.unbind(on_activity_result=self._on_android_activity_result)

        # RESULT_OK su Android vale -1
        if result_code != -1 or intent is None:
            return

        uris = []
        clip_data = intent.getClipData()
        if clip_data is not None:
            count = clip_data.getItemCount()
            for i in range(count):
                uri = clip_data.getItemAt(i).getUri()
                if uri is not None:
                    uris.append(uri.toString())
        elif intent.getData() is not None:
            uris.append(intent.getData().toString())

        if uris:
            self.handle_selection(uris)

    def handle_selection(self, selection):
        self.status_label.color = (1, 0.9, 0.3, 1)
        self.status_label.text = "Importazione foto in corso..."
        Clock.schedule_once(lambda dt: self._copy_selected_files(selection), 0.05)

    def _open_image_any_platform(self, src_path):
        src_str = str(src_path)
        if platform == 'android':
            Uri = autoclass('android.net.Uri')
            File = autoclass('java.io.File')
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            resolver = PythonActivity.mActivity.getContentResolver()

            # Converte anche eventuali percorsi file:// o assoluti in Uri valido
            if src_str.startswith('content://') or src_str.startswith('file://'):
                uri = Uri.parse(src_str)
            else:
                uri = Uri.fromFile(File(src_str))

            input_stream = resolver.openInputStream(uri)
            if input_stream is None:
                raise IOError("Impossibile aprire lo stream dell'immagine")

            try:
                # Lettura sicura compatibile con Pyjnius su Android 10
                baos = autoclass('java.io.ByteArrayOutputStream')()
                buf = [0] * 8192
                while True:
                    n = input_stream.read(buf)
                    if n <= 0:
                        break
                    baos.write(buf, 0, n)
                raw_bytes = bytes(baos.toByteArray())
            finally:
                input_stream.close()

            return PILImage.open(io.BytesIO(raw_bytes))
        else:
            return PILImage.open(src_str)

    def _copy_selected_files(self, selection):
        if not selection:
            return

        copied = 0
        errors = 0
        last_error = ""
        for src_path in selection:
            filename = f"foto_{random.randint(10000, 99999)}.jpg"
            dst_path = os.path.join(DEFAULT_PATH, filename)
            try:
                with self._open_image_any_platform(src_path) as img:
                    img = ImageOps.exif_transpose(img)
                    if img.mode in ("RGBA", "P"):
                        img = img.convert("RGB")
                    resample_filter = getattr(PILImage, "Resampling", PILImage).LANCZOS
                    img.thumbnail((600, 600), resample_filter)
                    img.save(dst_path, "JPEG", quality=85)
                copied += 1
            except Exception as e:
                errors += 1
                last_error = str(e)

        self.update_photo_count()
        if copied > 0:
            self.status_label.color = (0.3, 1, 0.3, 1)
            self.status_label.text = f"Aggiunte {copied} nuove foto!"
        elif errors > 0:
            self.status_label.color = (1, 0.3, 0.3, 1)
            self.status_label.text = f"Errore: {last_error}"

    def save_settings(self, instance):
        victory_msg = self.victory_msg_input.text.strip() or DEFAULT_VICTORY_MSG
        num_pairs = int(self.pairs_slider.value)
        if store is not None:
            store.put(
                'settings',
                folder_path=DEFAULT_PATH,
                victory_msg=victory_msg,
                num_pairs=num_pairs,
                sound_enabled=self.sound_enabled
            )
        self.status_label.color = (0.3, 1, 0.3, 1)
        self.status_label.text = "Impostazioni salvate!"

    def go_back(self, instance):
        self.manager.current = 'menu'


class MemoryButton(Button):
    def __init__(self, image_path, **kwargs):
        super().__init__(**kwargs)
        self.image_path = image_path
        self.is_flipped = False
        self.is_matched = False
        self.text = "?"
        self.font_size = 48
        self.bold = True
        self.background_normal = ''
        self.background_color = (0.22, 0.32, 0.48, 1)

        self.card_img = Image(
            source=self.image_path,
            fit_mode="contain",
            opacity=0
        )
        self.add_widget(self.card_img)
        self.bind(pos=self._update_img_layout, size=self._update_img_layout)

    def _update_img_layout(self, *args):
        padding = 6
        self.card_img.pos = (self.x + padding, self.y + padding)
        self.card_img.size = (max(0, self.width - padding * 2), max(0, self.height - padding * 2))

    def flip(self):
        if not self.is_flipped and not self.is_matched:
            self.is_flipped = True
            self.text = ""
            self.background_color = (0.95, 0.95, 0.95, 1)
            self.card_img.opacity = 1
            return True
        return False

    def hide(self):
        self.is_flipped = False
        self.text = "?"
        self.background_color = (0.22, 0.32, 0.48, 1)
        self.card_img.opacity = 0

    def set_matched(self):
        self.is_matched = True
        self.background_color = (0.2, 0.78, 0.42, 1)
        self.card_img.opacity = 1


class GameScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.main_layout = BoxLayout(orientation='vertical', padding=12, spacing=12)

        top_bar = BoxLayout(orientation='horizontal', size_hint_y=0.12, spacing=15)

        btn_back = RoundedButton(
            text="MENU",
            font_size=26,
            size_hint_x=0.35,
            bg_color=(0.45, 0.50, 0.58, 1),
            radius=18
        )
        btn_back.bind(on_press=self.go_back)

        self.score_label = Label(text="Tentativi: 0", font_size=28, bold=True)

        top_bar.add_widget(btn_back)
        top_bar.add_widget(self.score_label)
        self.main_layout.add_widget(top_bar)

        self.grid = GridLayout(cols=4, spacing=12, size_hint_y=0.88)
        self.main_layout.add_widget(self.grid)

        self.add_widget(self.main_layout)

        self.first_selected = None
        self.second_selected = None
        self.attempts = 0
        self.total_pairs = 0
        self.matched_pairs = 0
        self.current_images = []

    def setup_game(self, image_list):
        self.current_images = image_list
        self.grid.clear_widgets()
        self.attempts = 0
        self.matched_pairs = 0
        self.score_label.text = "Tentativi: 0"
        self.first_selected = None
        self.second_selected = None

        desired_pairs = int(self.manager.get_screen('options').pairs_slider.value)
        self.total_pairs = min(desired_pairs, len(image_list))
        selected_images = random.sample(image_list, self.total_pairs)

        game_cards = selected_images * 2
        random.shuffle(game_cards)

        total_cards = len(game_cards)
        if total_cards <= 4:
            self.grid.cols = 2
        elif total_cards <= 12:
            self.grid.cols = 3
        else:
            self.grid.cols = 4

        for img_path in game_cards:
            card = MemoryButton(image_path=img_path)
            card.bind(on_press=self.on_card_click)
            self.grid.add_widget(card)

    def on_card_click(self, card):
        if self.first_selected and self.second_selected:
            return

        if card.flip():
            if not self.first_selected:
                self.first_selected = card
            elif card != self.first_selected:
                self.second_selected = card
                self.attempts += 1
                self.score_label.text = f"Tentativi: {self.attempts}"
                Clock.schedule_once(self.check_match, 0.8)

    def show_matched_preview(self, image_path, is_last_pair):
        """Mostra la foto indovinata quando si trova una coppia."""
        modal = ModalView(
            size_hint=(0.90, 0.80),
            background_color=(0, 0, 0, 0.78),
            auto_dismiss=False
        )

        box = BoxLayout(orientation='vertical', padding=18, spacing=14)
        with box.canvas.before:
            Color(0.14, 0.22, 0.36, 1)
            bg_rect = RoundedRectangle(pos=box.pos, size=box.size, radius=[24])
        box.bind(
            pos=lambda inst, val: setattr(bg_rect, 'pos', inst.pos),
            size=lambda inst, val: setattr(bg_rect, 'size', inst.size)
        )

        big_img = Image(source=image_path, fit_mode="contain", size_hint_y=0.80)
        hint_lbl = Label(
            text="Coppia trovata!\nTocca per continuare",
            font_size=26,
            bold=True,
            halign='center',
            color=(0.3, 1, 0.5, 1),
            size_hint_y=0.20
        )
        hint_lbl.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width * 0.95, None)))

        box.add_widget(big_img)
        box.add_widget(hint_lbl)
        modal.add_widget(box)

        closed = {"done": False}

        def close_modal(instance, touch):
            if closed["done"]:
                return True
            closed["done"] = True
            modal.dismiss()
            if is_last_pair:
                Clock.schedule_once(self.trigger_victory, 0.15)
            return True

        modal.bind(on_touch_down=close_modal)
        modal.open()

    def check_match(self, dt):
        if not self.first_selected or not self.second_selected:
            return

        try:
            if self.first_selected.image_path == self.second_selected.image_path:
                matched_img = self.first_selected.image_path
                self.first_selected.set_matched()
                self.second_selected.set_matched()
                self.matched_pairs += 1

                is_last = (self.matched_pairs == self.total_pairs)
                self.show_matched_preview(matched_img, is_last)
            else:
                self.first_selected.hide()
                self.second_selected.hide()
        finally:
            self.first_selected = None
            self.second_selected = None

    def trigger_victory(self, dt):
        victory_screen = self.manager.get_screen('victory')
        victory_screen.set_results(self.attempts, self.current_images)
        self.manager.current = 'victory'

    def go_back(self, instance):
        self.manager.current = 'menu'


class VictoryScreen(Screen):
    """Schermata finale con fanfara di vittoria, coriandoli e scritte grandi."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.images_cache = []
        self.confetti_particles = []
        self.confetti_event = None
        self.victory_sound = SoundLoader.load(VICTORY_WAV_PATH)

        layout = BoxLayout(orientation='vertical', padding=30, spacing=22)

        self.banner_box = BoxLayout(padding=20, size_hint_y=0.42)
        with self.banner_box.canvas.before:
            Color(1, 0.84, 0.15, 0.9)
            self.border_rect = RoundedRectangle(pos=self.banner_box.pos, size=self.banner_box.size, radius=[28])
            Color(0.14, 0.22, 0.36, 1)
            self.bg_rect = RoundedRectangle(pos=self.banner_box.pos, size=self.banner_box.size, radius=[25])

        self.banner_box.bind(pos=self._update_banner, size=self._update_banner)

        self.message_label = Label(
            text=DEFAULT_VICTORY_MSG,
            font_size=38,
            bold=True,
            color=(1, 0.88, 0.2, 1),
            halign='center',
            valign='middle',
            opacity=0
        )
        self.message_label.bind(size=self._update_text_width)
        self.banner_box.add_widget(self.message_label)
        layout.add_widget(self.banner_box)

        self.stats_label = Label(
            text="",
            font_size=26,
            bold=True,
            color=(0.8, 0.95, 1, 1),
            halign='center',
            size_hint_y=0.16
        )
        self.stats_label.bind(size=self._update_text_width)
        layout.add_widget(self.stats_label)

        btn_replay = RoundedButton(
            text="GIOCA ANCORA",
            font_size=30,
            size_hint_y=0.21,
            bg_color=(0.15, 0.78, 0.42, 1),
            radius=25
        )
        btn_replay.bind(on_press=self.play_again)
        layout.add_widget(btn_replay)

        btn_menu = RoundedButton(
            text="TORNA AL MENU",
            font_size=28,
            size_hint_y=0.19,
            bg_color=(0.22, 0.55, 0.92, 1),
            radius=22
        )
        btn_menu.bind(on_press=self.go_to_menu)
        layout.add_widget(btn_menu)

        self.add_widget(layout)

    def _update_banner(self, instance, value):
        self.border_rect.pos = instance.pos
        self.border_rect.size = instance.size
        self.bg_rect.pos = (instance.x + 4, instance.y + 4)
        self.bg_rect.size = (max(0, instance.width - 8), max(0, instance.height - 8))

    def _update_text_width(self, instance, value):
        instance.text_size = (instance.width * 0.94, None)

    def set_results(self, attempts, images):
        self.images_cache = images
        self.stats_label.text = f"Partita completata in {attempts} tentativi!"

        if store is not None and store.exists('settings'):
            custom_msg = store.get('settings').get('victory_msg', DEFAULT_VICTORY_MSG)
        else:
            custom_msg = DEFAULT_VICTORY_MSG

        self.message_label.text = custom_msg

    def on_enter(self):
        if self.victory_sound and is_sound_enabled():
            self.victory_sound.stop()
            self.victory_sound.play()

        self.message_label.opacity = 0
        self.message_label.font_size = 24
        anim = Animation(opacity=1, font_size=40, duration=0.45, t='out_back')
        anim.start(self.message_label)

        self.start_confetti()

    def on_leave(self):
        if self.victory_sound:
            self.victory_sound.stop()
        self.stop_confetti()

    def start_confetti(self):
        self.stop_confetti()
        palette = [
            (1.0, 0.25, 0.35, 1),
            (1.0, 0.84, 0.15, 1),
            (0.20, 0.85, 0.45, 1),
            (0.25, 0.70, 1.0, 1),
            (0.95, 0.40, 0.90, 1),
            (1.0, 0.55, 0.15, 1),
        ]
        w = max(self.width, 400)
        h = max(self.height, 700)

        with self.canvas.after:
            for _ in range(70):
                color = Color(*random.choice(palette))
                x = random.uniform(0, w)
                y = random.uniform(h * 0.6, h * 1.4)
                cw = random.uniform(8, 16)
                ch = random.uniform(10, 20)
                rect = Rectangle(pos=(x, y), size=(cw, ch))
                self.confetti_particles.append({
                    "rect": rect,
                    "color": color,
                    "x": x,
                    "y": y,
                    "vy": random.uniform(140, 320),
                    "sway_speed": random.uniform(2.0, 5.0),
                    "sway_amp": random.uniform(15, 45),
                    "phase": random.uniform(0, math.pi * 2),
                    "time": 0.0
                })

        self.confetti_event = Clock.schedule_interval(self._update_confetti, 1 / 60.0)

    def _update_confetti(self, dt):
        w = max(self.width, 400)
        h = max(self.height, 700)
        for p in self.confetti_particles:
            p["time"] += dt
            p["y"] -= p["vy"] * dt
            offset_x = math.sin(p["time"] * p["sway_speed"] + p["phase"]) * p["sway_amp"]
            p["rect"].pos = (p["x"] + offset_x, p["y"])

            if p["y"] < -30:
                p["y"] = h + random.uniform(10, 120)
                p["x"] = random.uniform(0, w)

    def stop_confetti(self):
        if self.confetti_event:
            self.confetti_event.cancel()
            self.confetti_event = None
        for p in self.confetti_particles:
            self.canvas.after.remove(p["color"])
            self.canvas.after.remove(p["rect"])
        self.confetti_particles.clear()

    def play_again(self, instance):
        game_screen = self.manager.get_screen('game')
        game_screen.setup_game(self.images_cache)
        self.manager.current = 'game'

    def go_to_menu(self, instance):
        self.manager.current = 'menu'


class MemoApp(App):
    def build(self):
        init_app_paths(self)
        sm = ScreenManager()
        sm.add_widget(MainMenuScreen(name='menu'))
        sm.add_widget(OptionsScreen(name='options'))
        sm.add_widget(InternalGalleryScreen(name='internal_gallery'))
        sm.add_widget(GameScreen(name='game'))
        sm.add_widget(VictoryScreen(name='victory'))
        return sm

    def on_start(self):
        if platform == 'android':
            from android.permissions import request_permissions, Permission
            BuildVersion = autoclass('android.os.Build$VERSION')

            if BuildVersion.SDK_INT >= 33:
                request_permissions([Permission.READ_MEDIA_IMAGES])
            else:
                request_permissions([Permission.READ_EXTERNAL_STORAGE])


if __name__ == '__main__':
    MemoApp().run()
