import os
import io
import math
import wave
import struct
import shutil
import random
from kivy.uix.image import Image
from PIL import Image as PILImage, ImageOps
from kivy.app import App
from kivy.uix.screenmanager import ScreenManager, Screen
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput
from kivy.clock import Clock
from kivy.storage.jsonstore import JsonStore
from kivy.utils import platform
from kivy.core.audio import SoundLoader
from kivy.animation import Animation
from kivy.graphics import Color, RoundedRectangle, Rectangle
from kivy.utils import platform
from kivy.uix.modalview import ModalView



try:
    from plyer import filechooser
except ImportError:
    filechooser = None
from kivy.graphics import Color, RoundedRectangle
from kivy.uix.slider import Slider




# Calcola il percorso sicuro senza bisogno di permessi su Android 10+
if platform == 'android':
    from jnius import autoclass
    PythonActivity = autoclass('org.kivy.android.PythonActivity')
    context = PythonActivity.mActivity
    external_files_dir = context.getExternalFilesDir(None).getAbsolutePath()
    DEFAULT_PATH = os.path.join(external_files_dir, "MemoPhotos")
else:
    DEFAULT_PATH = os.path.join(os.path.expanduser("~"), "Downloads", "MemoPhotos")

# Crea la cartella se non esiste ancora
os.makedirs(DEFAULT_PATH, exist_ok=True)

DEFAULT_VICTORY_MSG = "Complimenti! Hai trovato tutte le coppie!"
if platform == 'android':
    CONFIG_PATH = os.path.join(external_files_dir, "memo_config.json")
else:
    CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memo_config.json")

store = JsonStore(CONFIG_PATH)
TADA_WAV_PATH = os.path.join(os.path.dirname(CONFIG_PATH), "tada.wav")

def ensure_tada_sound():
    """Genera un breve accordo festoso tipo 'Ta-da!' (Do5 -> Mi5 + Sol5 + Do6)."""
    if os.path.exists(TADA_WAV_PATH):
        return
    sample_rate = 44100
    notes = [
        (523.25, 0.14),   # "Ta" (Do5)
        (659.25, 0.55),   # "Da!" (accordo maggiore: Mi5 + Sol5 + Do6)
    ]
    chord_freqs = [659.25, 783.99, 1046.50]

    with wave.open(TADA_WAV_PATH, "w") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(sample_rate)

        frames = bytearray()
        for idx, (freq, dur) in enumerate(notes):
            total_samples = int(sample_rate * dur)
            for i in range(total_samples):
                t = i / sample_rate
                # Invelloppo morbido per evitare click audio
                env = min(1.0, i / 400.0) * math.exp(-3.2 * t)
                if idx == 0:
                    val = math.sin(2 * math.pi * freq * t)
                else:
                    val = sum(math.sin(2 * math.pi * f * t) for f in chord_freqs) / len(chord_freqs)
                sample = int(max(-1.0, min(1.0, val * env * 0.85)) * 32767)
                frames.extend(struct.pack("<h", sample))
        wav_file.writeframes(frames)

ensure_tada_sound()


class RoundedButton(Button):
    """Pulsante personalizzato con angoli arrotondati ed effetto rilievo."""
    def __init__(self, bg_color=(0.18, 0.75, 0.42, 1), radius=25, **kwargs):
        super().__init__(**kwargs)
        self.background_normal = ''
        self.background_down = ''
        self.background_color = (0, 0, 0, 0)  # Rende trasparente lo sfondo standard
        self.bg_color = bg_color
        self.radius = [radius]
        self.bold = True

        with self.canvas.before:
            # Ombra inferiore per dare profondità 3D
            self.shadow_color = Color(0, 0, 0, 0.35)
            self.shadow_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=self.radius)
            # Colore principale del pulsante
            self.rect_color = Color(*self.bg_color)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=self.radius)

        self.bind(pos=self._update_graphics, size=self._update_graphics, state=self._update_state)

    def _update_graphics(self, *args):
        # L'ombra resta leggermente spostata verso il basso
        self.shadow_rect.pos = (self.x, self.y - 5)
        self.shadow_rect.size = self.size
        # Se il tasto è premuto si abbassa leggermente per simulare il click
        offset = -3 if self.state == 'down' else 0
        self.rect.pos = (self.x, self.y + offset)
        self.rect.size = self.size

    def _update_state(self, instance, value):
        if value == 'down':
            # Scurisce leggermente il colore alla pressione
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
    """Schermata principale pulita con avvio rapido e accesso alle opzioni."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation='vertical', padding=[40, 30, 40, 30], spacing=25)
        
        # Titolo più grande e in grassetto
        title = Label(
            text="MEMO GAME", 
            font_size=44, 
            bold=True,
            color=(0.95, 0.97, 1, 1),
            size_hint_y=0.32
        )
        layout.add_widget(title)
        
        # Tasto GIOCA grande, arrotondato e con simbolo play
        btn_play = RoundedButton(
            text="GIOCA", 
            font_size=32, 
            size_hint_y=0.28, 
            bg_color=(0.15, 0.78, 0.42, 1),
            radius=30
        )
        btn_play.bind(on_press=self.start_game)
        layout.add_widget(btn_play)
        
        # Tasto Opzioni coordinato ma più compatto
        btn_options = RoundedButton(
            text="Opzioni", 
            font_size=22, 
            size_hint_y=0.16, 
            bg_color=(0.22, 0.55, 0.92, 1),
            radius=22
        )
        btn_options.bind(on_press=self.go_to_options)
        layout.add_widget(btn_options)
        
        self.error_label = Label(
            text="", 
            color=(1, 0.35, 0.35, 1), 
            halign='center',
            size_hint_y=0.18
        )       
        self.error_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width * 0.9, None)))
        layout.add_widget(self.error_label)
        
        self.add_widget(layout)

    def on_enter(self):
        self.error_label.text = ""

    def get_saved_path(self):
        if store.exists('settings'):
            saved = store.get('settings').get('folder_path', DEFAULT_PATH)
            if os.path.exists(saved):
                return saved
        return DEFAULT_PATH

    def start_game(self, instance):
        folder_path = self.get_saved_path()
        os.makedirs(folder_path, exist_ok=True)
            
        valid_extensions = ('.png', '.jpg', '.jpeg', '.webp')
        images = [
            os.path.join(folder_path, f) 
            for f in os.listdir(folder_path) 
            if f.lower().endswith(valid_extensions)
        ]
        
        if len(images) < 2:
            self.error_label.text = f"Trovate solo {len(images)} foto.\nVai in Opzioni e importa almeno 4 foto!"
            return
            
        game_screen = self.manager.get_screen('game')
        game_screen.setup_game(images)
        self.manager.current = 'game'

    def go_to_options(self, instance):
        self.manager.current = 'options'


class OptionsScreen(Screen):
    """Schermata dedicata all'importazione foto e al messaggio di vittoria."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        layout = BoxLayout(orientation='vertical', padding=25, spacing=12)
        
        layout.add_widget(Label(text="Opzioni", font_size=28, size_hint_y=0.12))
        
        # Pulsante per aprire la Galleria
        btn_import = Button(
            text="Importa Foto dalla Galleria", 
            font_size=18,
            size_hint_y=0.15, 
            background_color=(0.2, 0.7, 0.3, 1)
        )
        btn_import.bind(on_press=self.open_gallery)
        layout.add_widget(btn_import)

        # Pulsante per cancellare le foto attuali
        btn_clear = Button(
            text="Svuota Foto Caricate", 
            font_size=16,
            size_hint_y=0.11, 
            background_color=(0.8, 0.3, 0.3, 1)
        )
        btn_clear.bind(on_press=self.clear_photos)
        layout.add_widget(btn_clear)
        self.pairs_label = Label(text="Numero di coppie (foto): 8", size_hint_y=0.08)
        layout.add_widget(self.pairs_label)

        self.pairs_slider = Slider(min=2, max=12, value=8, step=1, size_hint_y=0.1)
        self.pairs_slider.bind(value=self.on_pairs_change)
        layout.add_widget(self.pairs_slider)

        layout.add_widget(Label(text="Messaggio di vittoria:", size_hint_y=0.08))
        self.victory_msg_input = TextInput(multiline=False, size_hint_y=0.12)
        layout.add_widget(self.victory_msg_input)
        
        btn_save = Button(
            text="Salva Impostazioni", 
            size_hint_y=0.13, 
            background_color=(0.2, 0.6, 1, 1)
        )
        btn_save.bind(on_press=self.save_settings)
        layout.add_widget(btn_save)

        btn_back = Button(text="Torna al Menu", size_hint_y=0.13)
        btn_back.bind(on_press=self.go_back)
        layout.add_widget(btn_back)
        
        self.status_label = Label(text="", size_hint_y=0.16, halign='center')
        self.status_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width * 0.9, None)))
        layout.add_widget(self.status_label)
        self.on_enter()

        self.add_widget(layout)

    def on_pairs_change(self, instance, value):
        num_pairs = int(value)
        self.pairs_label.text = f"Numero di coppie (foto): {num_pairs} ({num_pairs * 2} carte)"
        current_msg = store.get('settings').get('victory_msg', DEFAULT_VICTORY_MSG) if store.exists('settings') else DEFAULT_VICTORY_MSG
        store.put('settings', folder_path=DEFAULT_PATH, victory_msg=current_msg, num_pairs=num_pairs)

    def on_enter(self):
        self.update_photo_count()
        if store.exists('settings'):
            settings = store.get('settings')
            self.victory_msg_input.text = settings.get('victory_msg', DEFAULT_VICTORY_MSG)
            saved_pairs = settings.get('num_pairs', 8)
            self.pairs_slider.value = saved_pairs
            self.on_pairs_change(self.pairs_slider, saved_pairs)
        else:
            self.victory_msg_input.text = DEFAULT_VICTORY_MSG
            self.pairs_slider.value = 8




    def update_photo_count(self):
        valid_extensions = ('.png', '.jpg', '.jpeg', '.webp')
        count = len([f for f in os.listdir(DEFAULT_PATH) if f.lower().endswith(valid_extensions)])
        self.status_label.color = (0.8, 0.9, 1, 1)
        self.status_label.text = f"Foto pronte per il gioco: {count}"

    def open_gallery(self, instance):
        try:
            kwargs = {
                "on_selection": self.handle_selection,
                "multiple": True
            }
            if platform != 'android':
                kwargs["filters"] = [["Immagini", "*.png", "*.jpg", "*.jpeg", "*.webp"]]
            filechooser.open_file(**kwargs)
        except Exception as e:
            self.status_label.color = (1, 0.3, 0.3, 1)
            self.status_label.text = f"Errore apertura galleria: {e}"


    def handle_selection(self, selection):
        # Plyer esegue questo callback su un thread secondario: usiamo Clock per aggiornare la UI
        Clock.schedule_once(lambda dt: self._copy_selected_files(selection), 0)

    # 1. Sostituisci _open_image_any_platform dentro OptionsScreen
    def _open_image_any_platform(self, src_path):
        """Apre un'immagine sia da percorso standard sia da URI content:// su Android."""
        src_str = str(src_path)
        if platform == 'android' and src_str.startswith('content://'):
            from jnius import autoclass
            Uri = autoclass('android.net.Uri')
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            resolver = PythonActivity.mActivity.getContentResolver()
            input_stream = resolver.openInputStream(Uri.parse(src_str))

            # Legge byte per byte o tramite buffer Java nativo compatibile con Pyjnius
            baos = autoclass('java.io.ByteArrayOutputStream')()
            data = input_stream.read()
            while data != -1:
                baos.write(data)
                data = input_stream.read()
            input_stream.close()

            raw_bytes = bytes(baos.toByteArray())
            return PILImage.open(io.BytesIO(raw_bytes))
        else:
            return PILImage.open(src_str)


    def _copy_selected_files(self, selection):
        if not selection:
            return
            
        copied = 0
        errors = 0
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
                print(f"Errore elaborazione {src_path}: {e}")
                    
        self.update_photo_count()
        if copied > 0:
            self.status_label.color = (0.3, 1, 0.3, 1)
            self.status_label.text = f"Importate {copied} nuove foto!\n" + self.status_label.text
        elif errors > 0:
            self.status_label.color = (1, 0.3, 0.3, 1)
            self.status_label.text = f"Errore: {last_error}"
            #self.status_label.text = f"Errore importazione ({errors} file). Controlla i log."
            

    def clear_photos(self, instance):
        removed = 0
        for f in os.listdir(DEFAULT_PATH):
            file_path = os.path.join(DEFAULT_PATH, f)
            if os.path.isfile(file_path):
                os.remove(file_path)
                removed += 1
        self.status_label.color = (1, 0.8, 0.3, 1)
        self.status_label.text = f"Rimosse {removed} foto. Ora ce ne sono 0."

    def save_settings(self, instance):
        victory_msg = self.victory_msg_input.text.strip()
        if not victory_msg:
            victory_msg = DEFAULT_VICTORY_MSG

        num_pairs = int(self.pairs_slider.value)
        store.put('settings', folder_path=DEFAULT_PATH, victory_msg=victory_msg, num_pairs=num_pairs)
        self.status_label.color = (0.3, 1, 0.3, 1)
        self.status_label.text = "Impostazioni salvate con successo!"

    def go_back(self, instance):
        self.manager.current = 'menu'


class MemoryButton(Button):
    def __init__(self, image_path, **kwargs):
        super().__init__(**kwargs)
        self.image_path = image_path
        self.is_flipped = False
        self.is_matched = False
        self.text = "?"
        self.font_size = 36
        self.bold = True
        self.background_normal = ''
        self.background_color = (0.22, 0.32, 0.48, 1)  # Colore elegante del dorso carta

        # Widget Image interno per mostrare la foto senza deformarla
        self.card_img = Image(
            source=self.image_path,
            fit_mode="contain",  # Mantiene le proporzioni originali senza tagliare
            opacity=0            # Nascosta finché la carta è coperta
        )
        self.add_widget(self.card_img)
        self.bind(pos=self._update_img_layout, size=self._update_img_layout)

    def _update_img_layout(self, *args):
        # Lascia un piccolo margine di 6px intorno alla foto
        padding = 6
        self.card_img.pos = (self.x + padding, self.y + padding)
        self.card_img.size = (max(0, self.width - padding * 2), max(0, self.height - padding * 2))

    def flip(self):
        if not self.is_flipped and not self.is_matched:
            self.is_flipped = True
            self.text = ""
            self.background_color = (0.95, 0.95, 0.95, 1)  # Sfondo chiaro dietro la foto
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
        self.main_layout = BoxLayout(orientation='vertical', padding=10, spacing=10)
        
        top_bar = BoxLayout(orientation='horizontal', size_hint_y=0.1)
        self.score_label = Label(text="Tentativi: 0", font_size=18)
        
        btn_back = Button(text="Menu", size_hint_x=0.3)
        btn_back.bind(on_press=self.go_back)
        
        top_bar.add_widget(btn_back)
        top_bar.add_widget(self.score_label)
        self.main_layout.add_widget(top_bar)
        
        self.grid = GridLayout(cols=4, spacing=10, size_hint_y=0.9)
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
        
                # Legge direttamente il numero scelto nello slider delle Opzioni
        desired_pairs = int(self.manager.get_screen('options').pairs_slider.value)
        self.total_pairs = min(desired_pairs, len(image_list))
        selected_images = random.sample(image_list, self.total_pairs)
        
        game_cards = selected_images * 2
        random.shuffle(game_cards)
        
        # Adatta le colonne della griglia in base a quante carte ci sono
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
        """Mostra la foto indovinata in primo piano finché l'utente non tocca lo schermo."""
        modal = ModalView(
            size_hint=(0.88, 0.78),
            background_color=(0, 0, 0, 0.75),
            auto_dismiss=False  # Disattiviamo la chiusura automatica doppia
        )

        box = BoxLayout(orientation='vertical', padding=16, spacing=12)
        with box.canvas.before:
            Color(0.14, 0.22, 0.36, 1)
            bg_rect = RoundedRectangle(pos=box.pos, size=box.size, radius=[24])
        box.bind(
            pos=lambda inst, val: setattr(bg_rect, 'pos', inst.pos),
            size=lambda inst, val: setattr(bg_rect, 'size', inst.size)
        )

        big_img = Image(source=image_path, fit_mode="contain", size_hint_y=0.88)
        hint_lbl = Label(
            text="Coppia trovata! Tocca per continuare",
            font_size=20,
            bold=True,
            color=(0.3, 1, 0.5, 1),
            size_hint_y=0.12
        )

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
    """Schermata mostrata al completamento della partita con coriandoli e suono Ta-da!"""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.images_cache = []
        self.confetti_particles = []
        self.confetti_event = None
        self.tada_sound = SoundLoader.load(TADA_WAV_PATH)

        layout = BoxLayout(orientation='vertical', padding=30, spacing=20)
        
        # Contenitore evidenziato per il messaggio di vittoria
        self.banner_box = BoxLayout(padding=20, size_hint_y=0.45)
        with self.banner_box.canvas.before:
            Color(1, 0.84, 0.15, 0.9)  # Bordo oro
            self.border_rect = RoundedRectangle(pos=self.banner_box.pos, size=self.banner_box.size, radius=[28])
            Color(0.14, 0.22, 0.36, 1)  # Interno card
            self.bg_rect = RoundedRectangle(pos=self.banner_box.pos, size=self.banner_box.size, radius=[25])
            
        self.banner_box.bind(pos=self._update_banner, size=self._update_banner)

        self.message_label = Label(
            text=DEFAULT_VICTORY_MSG,
            font_size=34,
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
            font_size=22,
            bold=True,
            color=(0.8, 0.95, 1, 1),
            size_hint_y=0.15
        )
        layout.add_widget(self.stats_label)
        
        btn_replay = RoundedButton(
            text="Gioca Ancora",
            font_size=24,
            size_hint_y=0.18,
            bg_color=(0.15, 0.78, 0.42, 1),
            radius=25
        )
        btn_replay.bind(on_press=self.play_again)
        layout.add_widget(btn_replay)
        
        btn_menu = RoundedButton(
            text="Torna al Menu",
            font_size=20,
            size_hint_y=0.15,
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
        instance.text_size = (instance.width * 0.92, None)

    def set_results(self, attempts, images):
        self.images_cache = images
        self.stats_label.text = f"Partita completata in {attempts} tentativi!"
        
        if store.exists('settings'):
            custom_msg = store.get('settings').get('victory_msg', DEFAULT_VICTORY_MSG)
        else:
            custom_msg = DEFAULT_VICTORY_MSG
            
        self.message_label.text = custom_msg

    def on_enter(self):
        # 1. Riproduce il suono Ta-da!
        if self.tada_sound:
            self.tada_sound.stop()
            self.tada_sound.play()

        # 2. Animazione pop del messaggio
        self.message_label.opacity = 0
        self.message_label.font_size = 20
        anim = Animation(opacity=1, font_size=36, duration=0.45, t='out_back')
        anim.start(self.message_label)

        # 3. Avvia i coriandoli
        self.start_confetti()

    def on_leave(self):
        self.stop_confetti()

    def start_confetti(self):
        self.stop_confetti()
        palette = [
            (1.0, 0.25, 0.35, 1),  # Rosso
            (1.0, 0.84, 0.15, 1),  # Oro
            (0.20, 0.85, 0.45, 1), # Verde
            (0.25, 0.70, 1.0, 1),  # Azzurro
            (0.95, 0.40, 0.90, 1), # Magenta
            (1.0, 0.55, 0.15, 1),  # Arancione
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

            # Riporta il coriandolo in alto quando esce dal fondo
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
        sm = ScreenManager()
        sm.add_widget(MainMenuScreen(name='menu'))
        sm.add_widget(OptionsScreen(name='options'))
        sm.add_widget(GameScreen(name='game'))
        sm.add_widget(VictoryScreen(name='victory'))
        return sm

    def on_start(self):
        if platform == 'android':
            from android.permissions import request_permissions, Permission
            from jnius import autoclass
            BuildVersion = autoclass('android.os.Build$VERSION')
            
            perms = [
                Permission.READ_EXTERNAL_STORAGE,
                Permission.WRITE_EXTERNAL_STORAGE
            ]
            # READ_MEDIA_IMAGES esiste solo da Android 13 (API 33) in poi
            if BuildVersion.SDK_INT >= 33:
                perms.append(Permission.READ_MEDIA_IMAGES)
                
            request_permissions(perms)

if __name__ == '__main__':
    MemoApp().run()
	
