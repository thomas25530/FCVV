# -*- coding: utf-8 -*-
from kivy.app import App
from kivy.uix.screenmanager import ScreenManager
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.widget import Widget
from kivy.uix.image import Image
from kivy.uix.button import ButtonBehavior, Button
from kivy.graphics import Color, Rectangle
from kivy.utils import get_color_from_hex
from kivy.uix.label import Label # Assure-être d'avoir cet import
from kivy.graphics import Rotate, PushMatrix, PopMatrix
from kivy.animation import Animation
from kivy.clock import Clock
from kivy.metrics import Metrics, dp
from kivy.utils import platform
from kivy.core.window import Window
from kivy.uix.scrollview import ScrollView

from kivy.clock import mainthread
from kivy.uix.label import Label
from kivy.uix.popup import Popup

import threading
import ssl
import os, hashlib

#import urllib3
from datetime import datetime, timedelta

from constants import LANGUAGES

from kivy.utils import platform

from core.NotificationManager import NotificationManager
from core.DebugPopup import DebugPopup

# Bloc conditionnel pour éviter l'erreur "Unable to find JAVA_HOME" sur Windows
if platform == 'android':
    from jnius import autoclass, PythonJavaClass, java_method

    class OnCompleteListener(PythonJavaClass):
        __javainterfaces__ = ['com/google/android/gms/tasks/OnCompleteListener']
        
        def __init__(self, callback=None):
            super().__init__()
            self.callback = callback

        @java_method('(Lcom/google/android/gms/tasks/Task;)V')
        def onComplete(self, task):
            if task.isSuccessful():
                token = task.getResult()
                print(f"[FCM SUCCESS] Token recupere : {token}")
            else:
                print("[FCM ERROR] Echec de la recuperation du token")
else:
    # Simule la classe pour ne pas casser le code sur Windows
    class OnCompleteListener:
        def __init__(self, callback=None):
            pass

# Ajoute ceci juste après :
if platform == 'android':
    from android.runnable import run_on_ui_thread
else:
    # Pour éviter une erreur sur PC
    def run_on_ui_thread(func):
        return func

is_mobile = (platform == 'android' or platform == 'ios')

if is_mobile:
    Metrics.density = 2  # force un scaling type mobile

# --- AJOUT POUR FORCER LES CERTIFICATS ---
# --- CONFIGURATION SSL ET ENVIRONNEMENT ---
try:
    import certifi
    os.environ['SSL_CERT_FILE'] = certifi.where()
    ca_bundle = certifi.where()
except ImportError:
    ca_bundle = True # Fallback sur les certifs système

if not is_mobile:
    # Configuration PC (Taille et SSL)
    Window.size = (360, 640)
    try:
        # Tente de créer un contexte sécurisé par défaut
        ssl._create_default_https_context = ssl._create_default_context
    except Exception:
        # En cas d'échec critique sur de vieilles machines/OS
        ssl._create_default_https_context = ssl._create_unverified_context


def _(key):
    app = App.get_running_app()
    # Langue par défaut
    lang = 'Francais'
    if app and hasattr(app, 'config'):
        try:
            lang = app.config.get('User', 'langue')
        except:
            pass
            
    # On récupère le dictionnaire de la langue choisie
    dict_lang = LANGUAGES.get(lang, LANGUAGES['Francais'])
    # On renvoie la traduction, ou la clé brute si elle n'existe pas
    return dict_lang.get(key, key)

YELLOW = "#F7EC3F"
BLUE = "#1E3A8A"

config_file_Id_tournoi = "14V5epxHOUIqBDHPOQpTtAIaRRyKeFRLw"
config_file_Id_fcvv = "161ngxPQz66QumHjG_us6qqyAtA0GPX2x"

# On force la couleur de fond de la fenêtre pour éviter le noir
Window.clearcolor = get_color_from_hex(BLUE)

class IconButton(ButtonBehavior, Image):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            PushMatrix()
            self.rot = Rotate(angle=0, origin=self.center)
        with self.canvas.after:
            PopMatrix()
        self.bind(pos=self._update_rot_origin, size=self._update_rot_origin)

    def _update_rot_origin(self, *args):
        self.rot.origin = self.center

class MenuRow(ButtonBehavior, BoxLayout):
    def __init__(self, icon_source, text,  badge_text=None, **kwargs):  
        # 1. AJUSTEMENT DES DIMENSIONS DE LA LIGNE
        h_val = dp(85) if is_mobile else 70  # On passe de 72 à 85dp
        p_val = dp(15) if is_mobile else 10
        super().__init__(
            orientation="horizontal",
            size_hint_y=None,
            height=h_val,
            padding=(dp(20), p_val, dp(10), p_val),
            spacing=dp(25), # Plus d'espace entre l'icône et le texte
            **kwargs
        )
        # 2. L'ICÔNE (Plus grande)
        icon_size = dp(45) if is_mobile else dp(40) # On passe de 36 à 45dp
        icon_container = FloatLayout( size_hint=(None, None),size=(icon_size + dp(4), icon_size + dp(8)))
        icon = Image( source=icon_source,size_hint=(None, None),size=(icon_size, icon_size),pos_hint={"center_x": 0.5, "center_y": 0.45})
        icon_container.add_widget(icon)
        self.add_widget(icon_container)
        
        # 3. RÉCUPÉRATION DES PARAMÈTRES
        app = App.get_running_app()
        is_dark = False
        user_font_size = 20
        if app and hasattr(app, 'config') and app.config.has_section('User'):
            try:
                is_dark = app.config.getboolean('User', 'dark_mode')
                user_font_size = app.config.getint('User', 'font_size_factor')
            except Exception:
                pass
        self.text_color = get_color_from_hex("#F7EC3F") if is_dark else (0.2, 0.2, 0.5, 1)
        # 4. LE LABEL (Plus grand)
        # On ajoute un boost de +4sp au lieu de +2sp
        fs = f"{user_font_size + 4}sp" if is_mobile else f"{user_font_size}sp"
        self.label = Label(
            text=text,
            color=self.text_color,
            font_size=fs,
            bold=True, # Ajout du gras pour plus de visibilité
            halign='left',
            valign='middle',
            size_hint_x=1
        )
        self.label.bind(size=self._update_text_size)
        self.add_widget(self.label)
        self.label.size_hint_x = 1
        self.badge_text = badge_text
        if badge_text:
            from kivy.graphics import Color, RoundedRectangle
            badge_value = str(badge_text)
            badge_size = dp(24)
            badge_width = badge_size
            self.badge = Label( text=badge_value, color=(1, 1, 1, 1),bold=True, font_size="12sp", size_hint=(None, None), size=(badge_width, badge_size), halign="center", valign="middle", )
            with self.badge.canvas.before:
                Color(0.9, 0.1, 0.1, 0.8)
                self.badge_bg = RoundedRectangle(pos=self.badge.pos,size=self.badge.size,radius=[badge_size / 2],)
            self.badge.bind(pos=lambda inst, pos: setattr(self.badge_bg, "pos", pos),size=lambda inst, size: setattr(self.badge_bg, "size", size), )
            self.badge.pos_hint = { "right": 1.0,"top": 1.0}
            icon_container.add_widget(self.badge)

    def _update_text_size(self, instance, value):
        instance.text_size = (instance.width, None)
        
    def on_press(self):
        self.opacity = 0.6

    def on_release(self):
        self.opacity = 1
        
class SubMenuItem(ButtonBehavior, BoxLayout):
    def __init__(self, text, screen_name, **kwargs):
        super().__init__(orientation="horizontal", size_hint_y=None, height=dp(45), opacity=0, **kwargs)
        self.screen_name = screen_name
        self.padding = [dp(60), 0, 0, 0] 
        # --- RÉCUPÉRATION DE LA TAILLE DE POLICE ---
        app = App.get_running_app()
        user_font_size = 20  # Valeur par défaut
        if app and hasattr(app, 'config') and app.config.has_section('User'):
            try:
                user_font_size = app.config.getint('User', 'font_size_factor')
            except Exception:
                pass
        # Adaptation de la taille de police
        fs = f"{user_font_size - 2}sp" if is_mobile else f"{user_font_size - 4}sp"
        self.label = Label(
            text=text,
            color=(0.4, 0.4, 0.7, 1),
            font_size=fs,
            halign='left',
            valign='middle',
            size_hint_x=1
        )
        self.add_widget(self.label)
        self.bind(size=lambda inst, val: setattr(self.label, 'text_size', (inst.width, None)))

    def on_press(self):
        # Effet visuel au toucher
        self.opacity = 0.5

    def on_release(self):
        # On remet l'opacité à 1 (ou l'opacité cible de l'animation de l'accordéon)
        self.opacity = 1
        # ACTION : On change d'écran
        app = App.get_running_app()
        # app.root est l'instance de ton RootLayout
        if app.root:
            app.root.switch_screen(self.screen_name)

class AccordionGroup(BoxLayout):
    def __init__(self, title, icon, sub_items, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, **kwargs)
        self.opened = False
        self.sub_widgets = []
        # 1. En-tête principal
        self.header = MenuRow(icon_source=icon, text=title)
        self.header.bind(on_release=self.toggle)
        self.add_widget(self.header)
        # 2. Création et ajout immédiat des sous-onglets (cachés)
        for text, screen in sub_items:
            w = SubMenuItem(text=text, screen_name=screen)
            # On force la taille à 0 et l'opacité à 0 dès le départ
            w.height = 0
            w.opacity = 0
            w.size_hint_y = None # Très important pour pouvoir animer la hauteur
            self.sub_widgets.append(w)
            self.add_widget(w)
        self.height = self.header.height

    def toggle(self, *args):
        self.opened = not self.opened
        # On calcule la hauteur cible pour chaque sous-élément et pour le groupe
        target_height_sub = dp(45) if self.opened else 0
        target_opacity = 1 if self.opened else 0
        target_height_group = self.header.height + (len(self.sub_widgets) * target_height_sub)
        # Animation fluide de la hauteur du groupe total
        Animation(height=target_height_group, d=0.25, t='out_quad').start(self)
        # Animation simultanée de chaque sous-élément
        for w in self.sub_widgets:
            anim = Animation(height=target_height_sub, opacity=target_opacity, d=0.25, t='out_quad')
            anim.start(w)

class MenuSeparator(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height = dp(2)
        with self.canvas.before:
            self.color = Color(0.8, 0.8, 0.8, 1)
            self.rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size
        
        
class RootLayout(FloatLayout):
    def __init__(self, safe_area_top=0, **kwargs):
        super().__init__(**kwargs)
        self.safe_area_top = safe_area_top
        self.menu_open = False
        if is_mobile:
            self.menu_width = int(Window.width * 0.75)
        else:
            self.menu_width = 260
        self.main_ui = BoxLayout(orientation="vertical",size_hint=(1, 1))
        if is_mobile:
            if platform == "ios":
                safe_top = self.safe_area_top
            else:
                safe_top = 0
            # Hauteur normale de ta barre.
            self.top_bar = BoxLayout(
                orientation="horizontal",
                size_hint_y=None,
                height=dp(56) + safe_top,
                padding=[dp(10), safe_top, dp(10), 0],
                spacing=dp(5)
            )

        else:
            self.top_bar = BoxLayout(size_hint_y=None,height=50)
        with self.top_bar.canvas.before:
            Color(*get_color_from_hex(YELLOW))
            self.rect = Rectangle(pos=self.top_bar.pos,size=self.top_bar.size)
        self.top_bar.bind(pos=self.update_rects,size=self.update_rects)
        
        # Bouton Menu (Ajustement de center_y pour le descendre un peu si nécessaire)
        if is_mobile:
            self.menu_btn = IconButton(
                source="assets/icons/menu.png",
                size_hint=(None, None),
                size=(int(Window.height * 0.045), int(Window.height * 0.045)),
                pos_hint={'center_y': 0.5} 
            )
        else:
            self.menu_btn = IconButton(
                source="assets/icons/menu.png",
                size_hint=(None, None),
                size=(40, 40),
                pos_hint={'center_y': 0.5}
            )
        self.menu_btn.bind(on_release=self.open_menu)
        self.top_bar.add_widget(self.menu_btn)
        self.top_bar.add_widget(Widget(size_hint_x=None, width=10))
        
        # Titre
        self.title_label = Label(
            text=_("home"),
            color=(0.1, 0.1, 0.4, 1),
            font_size='22sp' if is_mobile else '24sp',
            bold=True,
            size_hint_x=1,
            halign='left',
            valign='middle',
            text_size=(self.width, None),
            max_lines=2,
            shorten=False,
        )
        self.title_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (inst.width, None)))
        self.top_bar.add_widget(self.title_label)
        self.top_bar.add_widget(Widget()) 
        
        # Label MAJ
        self.maj_label = Label(
            text="", 
            color=(0.1, 0.1, 0.4, 1),
            font_size='11sp',
            size_hint_x=None,
            width=0,            
            size_hint_y=None,   
            height=0,           
            halign='center',
            valign='middle',
            markup=True,
            opacity=0,          
            disabled=True       
        )
        self.maj_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], val[1])))
        self.top_bar.add_widget(self.maj_label)
        
        # Bouton Reload
        if is_mobile:
            reload_size = int(Window.height * 0.045)
            reload_pos_y = 0.5  # Descendu au même niveau que le menu
        else:
            reload_size = 40
            reload_pos_y = 0.5
            
        self.btn_reload = IconButton(
            source="assets/icons/reload.png",
            size_hint=(None, None),
            size=(reload_size, reload_size),
            pos_hint={'center_y': reload_pos_y},
            opacity=0,
            disabled=True
        )
        self.btn_reload.bind(on_release=self.trigger_soirees_reload)
        self.top_bar.add_widget(self.btn_reload)
        self.top_bar.add_widget(Widget(size_hint_x=None, width=10))
        self.main_ui.add_widget(self.top_bar)
        
        # Screen Manager
        # Dictionnaire pour le Lazy Loading
        self.screen_map = {
            "home": ("ui.screens.home", "HomeScreen"),
            "agenda": ("ui.screens.agenda", "AgendaScreen"),
            "resultats": ("ui.screens.resultat", "ResultatScreen"),
            "classements": ("ui.screens.classement", "ClassementScreen"),
            #"effectifs": ("ui.screens.effectif", "EffectifScreen"),
            "organigramme": ("ui.screens.organigramme", "OrganigrammeScreen"),
            "divers": ("ui.screens.divers", "DiversScreen"),
            "presentation": ("ui.screens.presentation", "PresentationScreen"),
            "inscriptions": ("ui.screens.inscription", "InscriptionsScreen"),
            "soirees": ("ui.screens.soirees", "SoireesScreen"),
            "restauration": ("ui.screens.restauration", "RestaurationScreen"),
            "login_benevoles": ("ui.screens.login_benevoles","BenevolesLoginScreen"),
            "benevoles": ("ui.screens.benevoles", "BenevolesScreen"),
            "boutique": ("ui.screens.boutique", "BoutiqueScreen"),
            "partenaires": ("ui.screens.partenaires", "PartenairesScreen"),
            "info": ("ui.screens.info", "InfoScreen"),
            "settings": ("ui.screens.settings", "SettingsScreen"),
            "about": ("ui.screens.about", "AboutScreen"),
            "notifications": ("ui.screens.notifications", "NotificationsScreen"),
            "login_vestiaire": ("ui.screens.login", "LoginScreen"),
            "vestiaire": ("ui.screens.vestiaire", "VestiaireScreen"),
        }
        self.sm = ScreenManager()
        Clock.schedule_once(lambda dt: self.load_initial_screen(),0)
        self.main_ui.add_widget(self.sm)
        self.add_widget(self.main_ui)
        # Overlay
        self.overlay = FloatLayout(size_hint=(1, 1),opacity=0)
        with self.overlay.canvas.before:
            self.overlay_color = Color(0, 0, 0, 0)
            self.overlay_rect = Rectangle(pos=(0, 0),size=Window.size)
        self.overlay.bind(pos=lambda *x: setattr(self.overlay_rect, "pos", self.overlay.pos),size=lambda *x: setattr(self.overlay_rect, "size", self.overlay.size))
        self.add_widget(self.overlay)
        # --- MENU SCROLLABLE ---
        self.menu_scroll = ScrollView(
            size_hint=(None, 1),
            width=self.menu_width,
            x=-self.menu_width,
            do_scroll_x=False,
            bar_width=0
        )
        self.menu_panel = BoxLayout(
            orientation="vertical", 
            size_hint_y=None,
            width=self.menu_width
        )
        # On lie la hauteur au contenu MAIS avec un minimum égal à la hauteur du ScrollView
        self.menu_panel.bind(minimum_height=self._update_panel_height)
        self.menu_scroll.bind(height=self._update_panel_height) # Important pour les changements d'orientation
        self.menu_scroll.add_widget(self.menu_panel)
        self.add_widget(self.menu_scroll)
        self.menu_built = False
        #self.build_menu()
        #Clock.schedule_once(lambda dt: self.switch_screen("home"))

    def update_ios_safe_area(self, safe_top):
        from kivy.utils import platform
        if platform != "ios":
            return

        self.safe_area_top = max(0, safe_top)

        if self.safe_area_top <= 0:
            self.safe_area_top = dp(60)

        if not hasattr(self, "top_bar"):
            return

        self.top_bar.height = dp(56) + self.safe_area_top

        self.top_bar.padding = [
            dp(10),
            self.safe_area_top,
            dp(10),
            0
        ]

        self.top_bar.do_layout()
    
    def load_initial_screen(self):
        from ui.screens.home import HomeScreen
        self.sm.add_widget(HomeScreen(name="home"))
        self.sm.current = "home"
    
    def _update_panel_height(self, *args):
        # La hauteur est le maximum entre le contenu et la taille de l'écran
        self.menu_panel.height = max(self.menu_scroll.height, self.menu_panel.minimum_height)

    def update_rects(self, instance, value):
        if instance == self.top_bar:
            self.rect.pos = instance.pos
            self.rect.size = instance.size
        elif instance == self.overlay:
            self.overlay_rect.pos = instance.pos
            self.overlay_rect.size = instance.size
            
    def trigger_soirees_reload(self, instance):
        soirees_screen = self.sm.get_screen("soirees")
        soirees_screen.manual_reload(instance)

    def switch_screen(self, screen_name):
        self.close_menu()
        target_cat = None
        # Si la cible est sous la forme "vestiaire:U11"
        if str(screen_name).startswith("vestiaire:"):
            parts = screen_name.split(":", 1)
            screen_name = parts[0]  # "vestiaire"
            target_cat = parts[1]   # "U11"
        # 1. Logique de redirection vers le login si vestiaire vide
        if screen_name == "vestiaire":
            app = App.get_running_app()
            if not app.authorized_vestiaires:
                screen_name = "login_vestiaire"
        # 2. Chargement dynamique si l'écran n'existe pas
        if not self.sm.has_screen(screen_name):
            if screen_name in self.screen_map:
                try:
                    module_path, class_name = self.screen_map[screen_name]
                    module = __import__(module_path, fromlist=[class_name])
                    screen_class = getattr(module, class_name)
                    self.sm.add_widget(screen_class(name=screen_name))
                except Exception as e:
                    print(f"[ERROR] Impossible de charger l'ecran {screen_name}: {e}")
                    return
            else:
                print(f"[ERROR] L'ecran {screen_name} n'est pas dans screen_map.")
                return
        # 3. Basculement d'écran
        self.sm.current = screen_name
        self.title_label.text = _(screen_name)
        # 🟢 AJOUT / MODIFICATION ICI : Actualiser l'interface du vestiaire
        if screen_name == "vestiaire" and self.sm.has_screen("vestiaire"):
            vestiaire_screen = self.sm.get_screen("vestiaire")
            if target_cat:
                vestiaire_screen._pending_navigation = (target_cat,"CALENDRIER")
            if target_cat and getattr(vestiaire_screen, "_vestiaire_ready", False):
                vestiaire_screen.set_category(target_cat)
        # Gestion visuelle spécifique (soirees...)
        if screen_name == "soirees":
            self.btn_reload.opacity = 1
            self.btn_reload.disabled = False
            self.maj_label.opacity = 1
            self.maj_label.disabled = False
            self.maj_label.width = dp(80)
            self.maj_label.size_hint_y = 1
            self.maj_label.text = "[size=11sp]MAJ[/size]\n[b]--h--[/b]"
        else:
            self.btn_reload.opacity = 0
            self.btn_reload.disabled = True
            self.maj_label.opacity = 0
            self.maj_label.disabled = True
            self.maj_label.width = 0
            self.maj_label.size_hint_y = None
            self.maj_label.height = 0
            self.maj_label.text = ""

    def rebuild_menu(self):
        """Force la reconstruction du menu (à appeler lors d'une connexion/déconnexion)."""
        self.menu_built = False
        self.build_menu()

    def build_menu(self):
        self.menu_panel.clear_widgets()
        app = App.get_running_app()
        is_dark = False
        if app and hasattr(app, 'config'):
            try: 
                is_dark = app.config.getboolean('User', 'dark_mode')
            except Exception: 
                pass

        bg_color = (0.15, 0.15, 0.2, 1) if is_dark else (1, 1, 1, 1)
        self.menu_panel.canvas.before.clear()
        with self.menu_panel.canvas.before:
            Color(*bg_color)
            self.menu_bg = Rectangle(pos=self.menu_panel.pos, size=self.menu_panel.size)
        self.menu_panel.bind(pos=self._update_menu_rect, size=self._update_menu_rect)
        header_img = Image(source="assets/menu_top.png",size_hint=(1, None),fit_mode="contain")
        header_img.bind(width=lambda inst, val: setattr(inst, 'height', val * 0.66))
        self.menu_panel.add_widget(header_img)
        # Accueil
        row_home = MenuRow(icon_source="assets/icons/home.png", text="Accueil")
        row_home.bind(on_release=lambda x: self.switch_screen("home"))
        self.menu_panel.add_widget(row_home)

        # Groupes Club & Tournoi
        self.menu_panel.add_widget(AccordionGroup(
            title="Club", 
            icon="assets/icons/fcvv.png", 
            sub_items=[
                ("Agenda", "agenda"), 
                ("Résultats", "resultats"), 
                ("Classements", "classements"), 
                ("Organigramme", "organigramme"),
                ("Divers", "divers")
            ]
        ))
        self.menu_panel.add_widget(AccordionGroup(
            title="Tournoi Vercel", 
            icon="assets/icons/tournoi.png", 
            sub_items=[
                ("Présentation", "presentation"), 
                ("Inscriptions", "inscriptions"),
                ("Soirées", "soirees"), 
                ("Restauration", "restauration"),
                ("Espace Bénévoles", "login_benevoles")
            ]
        ))
        # Autres options
        others = [
            ("Boutique", "boutique", "assets/icons/boutique.png"),
            ("Info/Contact", "info", "assets/icons/contact.png"),
            ("Partenaires", "partenaires", "assets/icons/partenaires.png"),
            ("Paramètres", "settings", "assets/icons/settings.png"),
            ("À Propos", "about", "assets/icons/about.png")
        ]
        for text, screen, icon in others:
            row = MenuRow(icon_source=icon, text=text)
            row.bind(on_release=lambda x, s=screen: self.switch_screen(s))
            self.menu_panel.add_widget(row)
        # --- Séparateur ---
        self.menu_panel.add_widget(MenuSeparator())
        # --- Notifications
        unread_count = 0
        try:
            unread_count = ( app.notification_manager.get_unread_count() )
        except Exception:
            pass
        texte_notifications = "Notifications"
        if unread_count > 0:
            texte_notifications += f" ({unread_count})"
        unread_count = (app.notification_manager.get_unread_count())
        row_notifications = MenuRow( icon_source="assets/icons/notification.png",text="Notifications",badge_text=(str(unread_count) if unread_count > 0 else None))
        row_notifications.bind( on_release=lambda x:self.switch_screen("notifications"))
        self.menu_panel.add_widget(row_notifications)
        # =====================================
        # BOUTON DEBUG (ACCÈS SECRET)
        # Visible uniquement si les 3 conditions sont réunies
        # =====================================
        try:
            debug_mode_enabled = (
                app.config.getboolean("User", "dark_mode", fallback=False)
                and app.config.getint("User", "refresh_interval", fallback=5) == 15
                and app.config.getint("User", "news_period", fallback=15) == 60
            )
        except Exception:
            debug_mode_enabled = False
        if debug_mode_enabled:
            btn_debug = Button(text="OUVRIR DEBUG",size_hint_y=None,height=dp(45),background_color=(0.8, 0.2, 0.2, 1),color=(1, 1, 1, 1))
            def ouvrir_debug(*args):
                self.close_menu()
                app.debug_popup.afficher()
            btn_debug.bind(on_release=ouvrir_debug)
            self.menu_panel.add_widget(btn_debug)
        # --- GESTION DU VESTIAIRE DYNAMIQUE ---
        categories_autorisees = getattr(app, "authorized_vestiaires", [])
        if len(categories_autorisees) > 1:
            # PLUSIEURS CATÉGORIES : Accordéon avec uniquement le nom de la catégorie
            sub_items_vestiaire = [
                (f"{cat}", f"vestiaire:{cat}") 
                for cat in categories_autorisees
            ]
            accordion_vestiaire = AccordionGroup(
                title="Mon Vestiaire", 
                icon="assets/icons/vestiaire.png", 
                sub_items=sub_items_vestiaire
            )
            self.menu_panel.add_widget(accordion_vestiaire)
            self.menu_panel.add_widget(
                Widget(size_hint_y=None, height=dp(20))
            )
        else:
            # 0 OU 1 CATÉGORIE : Bouton standard simple
            row_vestiaire = MenuRow(icon_source="assets/icons/vestiaire.png", text="Mon Vestiaire")
            row_vestiaire.bind(on_release=lambda x: self.switch_screen("vestiaire"))
            self.menu_panel.add_widget(row_vestiaire)
        self.menu_panel.add_widget(Widget(size_hint_y=None, height=dp(90)))
        self.menu_built = True

    def _update_menu_rect(self, instance, value):
        if hasattr(self, 'menu_bg'):
            self.menu_bg.pos = instance.pos
            self.menu_bg.size = instance.size

    def open_menu(self, *args):
        # On ne reconstruit le menu que s'il n'existe pas encore
        # Cela permet de garder l'état (ouvert/fermé) des accordéons
        if not self.menu_built:
            Clock.schedule_once(lambda dt: self.build_menu(), 0)
        self.menu_open = True
        self.overlay.size_hint = (1, 1)
        self.overlay.pos = self.pos
        self.overlay.size = self.size
        self.overlay.opacity = 1
        Animation(a=0.7, d=0.2).start(self.overlay_color)
        Animation(x=0,d=0.25,t='out_quad').start(self.menu_scroll)

    def close_menu(self, *args):
        self.menu_open = False
        Animation(a=0, d=0.2).start(self.overlay_color)
        anim = Animation(x=-self.menu_width,d=0.25,t='out_quad')
        anim.bind(on_complete=self._disable_overlay)
        anim.start(self.menu_scroll)

    def _disable_overlay(self, *args):
        if not self.menu_open:
            self.overlay.opacity = 0
            self.overlay.size_hint = (None, None)
            self.overlay.size = (0, 0)

    def on_touch_down(self, touch):
        # On vérifie la collision avec le ScrollView
        if self.menu_open and not self.menu_scroll.collide_point(*touch.pos):
            self.close_menu()
            return True
        return super().on_touch_down(touch)

#===============================================================================
def customize_android_bars():
    # Sécurité absolue pour iOS et PC
    if platform != 'android':
        return

    @run_on_ui_thread
    def _set_bars_colors():
        try:
            from jnius import autoclass
            PythonActivity = autoclass('org.kivy.android.PythonActivity')
            Color = autoclass('android.graphics.Color')
            View = autoclass('android.view.View')
            LayoutParams = autoclass('android.view.WindowManager$LayoutParams')
            activity = PythonActivity.mActivity
            window = activity.getWindow()
            window.addFlags(LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS)
            window.clearFlags(LayoutParams.FLAG_TRANSLUCENT_STATUS)
            window.clearFlags(LayoutParams.FLAG_TRANSLUCENT_NAVIGATION)
            window.setStatusBarColor(Color.parseColor("#F7EC3F"))      # Jaune
            window.setNavigationBarColor(Color.parseColor("#1E3A8A"))  # Bleu
            decorView = window.getDecorView()
            vis = View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
            vis |= View.SYSTEM_UI_FLAG_LAYOUT_STABLE
            decorView.setSystemUiVisibility(vis)
        except Exception as e:
            print(f"[ANDROID] Erreur bars: {e}")
            
    _set_bars_colors()
#===============================================================================

class MyApp(App):
    name = "fcvv" 
    org = "org.fcvv"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # SYSTEME DE DEBUG
        self.debug_popup = DebugPopup()
        self.debug_popup.installer()
        ############################
        self._notifications_lock = threading.RLock()
        self._notifications_sync_generation = 0
        self._notifications_sync_lock = threading.Lock()
        self._ = _
        self.use_kivy_settings = False
        self.config = self.load_config() 
        self.app_config = {}
        self.is_fetching_remote = False
        self.images_currently_downloading = set()
        self.last_config_hash = None
        self.home_initialized = False
        self.authorized_vestiaires = []
        self.cache_images_dir = os.path.join(self.user_data_dir, "cache_images")
        self.notifier = None
        self.notification_manager = NotificationManager(self)

    def is_debug_mode(self):
        try:
            return (
                self.config.getboolean("User", "dark_mode", fallback=False)
                and self.config.getint("User", "refresh_interval", fallback=5) == 15
                and self.config.getint("User", "news_period", fallback=15) == 60
            )
        except Exception:
            return False
    
    def get_application_config(self):
        return os.path.join(self.user_data_dir, 'fcvv.ini')

    def get_ios_safe_area_top(self):
        """Récupère la Safe Area iOS via UIKit."""
        if platform != "ios":
            return 0
        try:
            from pyobjus import autoclass
            UIApplication = autoclass("UIApplication")
            app = UIApplication.sharedApplication()
            window = app.keyWindow
            if not window:
                windows = app.windows
                if windows and len(windows) > 0:
                    window = windows[0]
            if not window:
                print("[iOS SAFE AREA] Fenetre introuvable")
                return 0
            top = float(window.safeAreaInsets.top)
            print(f"[iOS SAFE AREA] top={top}")
            return top
        except Exception as e:
            print(f"[iOS SAFE AREA] Erreur : {e}")
            return 0
    
    def build(self):
        if platform == "ios":
            safe_top = self.get_ios_safe_area_top()
            if safe_top <= 0:
                print("[iOS SAFE AREA] Fallback 44")
                safe_top = dp(60)
        else:
            safe_top = 0
        print(f"[SAFE AREA] top={safe_top}")
        print(f"[WINDOW SIZE] {Window.size}")
        return RootLayout(safe_area_top=safe_top)
    
    def clean_key(self, text):
        """Normalise une catégorie pour son stockage dans le .ini."""
        import unicodedata
        if text is None:
            return ""
        text = str(text).strip()
        return (
            unicodedata
            .normalize("NFKD", text)
            .encode("ASCII", "ignore")
            .decode("ASCII")
            .replace(" ", "_")
            .lower()
        )
    
    def add_authorized_vestiaire(self, category_name, role, password_hash, save=True):
        """
        Ajoute une catégorie et stocke le rôle + hash pour la persistance.
        :param save: Booléen pour autoriser ou non l'écriture immédiate sur le disque.
        """
        # 1. Assurer l'existence des sections nécessaires (sécurité)
        if not self.config.has_section('Roles'):
            self.config.add_section('Roles')
        if not self.config.has_section('User'):
            self.config.add_section('User')
        # 2. Mise à jour de la liste en mémoire (évite les doublons)
        if category_name not in self.authorized_vestiaires:
            self.authorized_vestiaires.append(category_name)
        # 3. Sauvegarde sécurisée (Rôle + Hash)
        self.set_vestiaire_role(category_name, role)
        # Puis dans add_authorized_vestiaire :
        key = self.clean_key(category_name)
        self.config.set('Roles', f'{key}_hash', password_hash)
        # 4. Mise à jour des paramètres globaux
        self.config.set('User', 'authorized_list', ','.join(self.authorized_vestiaires))
        self.config.set('User', 'vestiaire_auth', '1')
        # 5. Persistance sur disque conditionnelle
        if save:
            try:
                self.config.write()
                print(f"[AUTH] {category_name} ajoutee et sauvegardee avec role {role}")
            except Exception as e:
                print(f"[ERROR] Impossible d'ecrire la configuration : {e}")
        else:
            print(f"[AUTH] {category_name} ajoutee en memoire (sauvegarde differee)")
    
    def is_access_still_valid(self, cat):
        # Récupère le hash stocké localement
        key = self.clean_key(cat)
        stored_hash = self.config.get("Roles",f"{key}_hash",fallback="")
        # Récupère le hash actuel depuis votre config/API
        vestiaires = self.app_config.get("fcvv", {}).get("appli", {}).get("vestiaire", [])
        current_info = next((item for item in vestiaires if item.get("categorie") == cat), None)
        if not current_info: return False
        # Si le hash stocké est égal à l'un des deux hashs officiels, l'accès est valide
        return stored_hash in [current_info.get("password_hash"), current_info.get("password_admin_hash")]

    def check_vestiaire_password(self, category_name, password):
        """Vérifie le mot de passe et retourne le rôle ('ADMIN' ou 'USER') si valide."""
        import hashlib
        # Récupération de la liste des vestiaires
        vestiaires = self.app_config.get("fcvv", {}).get("appli", {}).get("vestiaire", [])
        # Hash du mot de passe fourni
        entered_hash = hashlib.sha256(password.encode()).hexdigest()
        for item in vestiaires:
            if item.get("categorie") == category_name:
                # 1. Vérification ADMIN (Priorité haute)
                if entered_hash == item.get("password_admin_hash"):
                    return "ADMIN"
                # 2. Vérification STANDARD
                elif entered_hash == item.get("password_hash"):
                    return "USER"
        return None
    
    def is_auth_still_valid(self, category_name):
        """Vérifie si la catégorie existe toujours dans la config distante."""
        vestiaires = self.app_config.get("fcvv", {}).get("appli", {}).get("vestiaire", [])
        return any(item.get("categorie") == category_name for item in vestiaires)

    def verify_and_clean_auths(self, *args):
        if not self.app_config: return
        vestiaires = self.app_config.get("fcvv", {}).get("appli", {}).get("vestiaire", [])
        valid_auths = []
        needs_update = False

        for cat in self.authorized_vestiaires:
            remote_item = next((item for item in vestiaires if item.get("categorie") == cat), None)
            # Lecture du hash depuis la section [Roles]
            key = self.clean_key(cat)
            local_hash = self.config.get("Roles",f"{key}_hash",fallback="")
            # Condition : catégorie existe ET hash correspond (soit standard soit admin)
            if remote_item and local_hash in [remote_item.get("password_hash"), remote_item.get("password_admin_hash")]:
                valid_auths.append(cat)
            else:
                needs_update = True

        if needs_update:
            self.authorized_vestiaires = valid_auths
            if not valid_auths:
                self.config.set('User', 'vestiaire_auth', '0')
            self.config.write()

    def build_config(self, config):
        # Configuration des paramètres utilisateur
        config.setdefaults('User', {
            'dark_mode': '0',
            'font_size_factor': '24',
            'langue': 'Francais',
            'refresh_interval': '5',
            'news_period': '15',
            'vestiaire_auth': '0',
            'authorized_list': '',
            'nom_parent': '',
            'vestiaire_cgu_accept': '0'
        })
        # Initialisation de la section 'Roles' pour éviter les erreurs lors du premier démarrage
        config.setdefaults('Roles', {})
        config.setdefaults('Notifications', {})
        
    def set_vestiaire_role(self, cat, role):
        """Sauvegarde le rôle d'une catégorie dans le fichier .ini."""
        if not self.config.has_section("Roles"):
            self.config.add_section("Roles")
        key = self.clean_key(cat)
        role = str(role).strip().upper()
        if role not in ("ATTENTE", "PARENT", "ADMIN", "EXCLU"):
            print(f"[ROLE] Role invalide refuse : {role} pour {cat}")
            return False
        self.config.set("Roles", key, role)
        try:
            # IMPORTANT :
            # self.config est un kivy.config.ConfigParser.
            # Son write() ne prend pas de fichier en argument.
            self.config.write()
            return True
        except Exception as e:
            print(f"[ROLE ERROR] Impossible d'ecrire le .ini : {e}")
            return False
        
    def set_joueur_associe_pour_cat(self, cat, nom_joueur):
        """Sauvegarde localement les joueurs associés à une catégorie."""
        if not self.config.has_section("Roles"):
            self.config.add_section("Roles")
        cat_key = self.clean_key(cat)
        self.config.set("Roles",f"{cat_key}_joueur",str(nom_joueur))
        try:
            # self.config est un kivy.config.ConfigParser
            self.config.write()
            return True
        except Exception as e:
            print(f"[ERROR] Impossible d'ecrire les joueurs associes : {e}")
            return False

    def get_joueur_associe_pour_cat(self, cat):
        """Récupère les joueurs associés stockés localement."""
        if not self.config.has_section("Roles"):
            return ""
        cat_key = self.clean_key(cat)
        return self.config.get("Roles",f"{cat_key}_joueur",fallback="")
    
    def rafraichir_donnees(self):
        try:
            # Supposons que ton RootLayout stocke le ScreenManager dans une variable 'sm' ou 'screen_manager'
            # Adapte 'sm' selon le nom de l'attribut dans ton RootLayout
            screen_manager = getattr(self.root, 'sm', None) or getattr(self.root, 'screen_manager', None)
            if screen_manager and hasattr(screen_manager, 'current'):
                current_screen = screen_manager.get_screen(screen_manager.current)
                if hasattr(current_screen, 'rafraichir'):
                    current_screen.rafraichir()
                elif hasattr(current_screen, 'charger_donnees'):
                    current_screen.charger_donnees()
            else:
                print("[ATTENTION] Impossible de trouver le ScreenManager dans le RootLayout.")
        except Exception as e:
            print(f"[ERREUR] echec du rafraichissement : {e}")

    def get_role_for_cat(self, cat):
        """Récupère le rôle local d'une catégorie."""
        if not self.config.has_section("Roles"):
            return "ATTENTE"
        key = self.clean_key(cat)
        if self.config.has_option("Roles", key):
            role = self.config.get("Roles", key, fallback="ATTENTE")
            return str(role).strip().upper()
        return "ATTENTE"
    
    def synchroniser_role(self, cat, role_api):
        """Synchronise le rôle reçu du backend avec le .ini."""
        role_api = str(role_api).strip().upper()
        if role_api not in ("ATTENTE","PARENT","ADMIN","EXCLU"):
            print(f"[ROLE] Role inconnu recu : {role_api}")
            return False
    
        role_local = self.get_role_for_cat(cat)
        if role_local == role_api:
            print(
                f"[ROLE SYNC] {cat} : role deja a jour "
                f"({role_api})"
            )
            return False
        print(
            f"[ROLE SYNC] {cat} : "
            f"{role_local} -> {role_api}"
        )
        return self.set_vestiaire_role(cat, role_api)
    
    def synchroniser_role_backend(self, cat):
        """Récupère le rôle réel depuis l'API et synchronise le .ini."""
        import requests
        from kivy.utils import platform
        try:
            nom_parent = self.get_current_user_name()
            if not nom_parent:
                print(f"[ROLE API] Aucun nom_parent pour {cat}")
                return self.get_role_for_cat(cat)
            url = "https://fcvv-api.onrender.com/users/role"
            params = {"categorie": cat}
            headers = {"nom_parent": nom_parent}
            is_windows = (platform == "win")
            response = requests.get(url,params=params,headers=headers,timeout=10,verify=not is_windows)
            print(
                f"[ROLE API] {cat} -> "
                f"HTTP {response.status_code}"
            )
            if response.status_code != 200:
                print(
                    f"[ROLE API] Echec recuperation role : "
                    f"{response.text}"
                )
                return self.get_role_for_cat(cat)
            data = response.json()
            role_api = str(data.get("role", "ATTENTE")).strip().upper()
            print(
                f"[ROLE API] {cat} -> role recu : "
                f"{role_api}"
            )
            if role_api not in ("ATTENTE","PARENT","ADMIN","EXCLU"):
                print(
                    f"[ROLE API] Role inconnu recu : "
                    f"{role_api}"
                )
                return self.get_role_for_cat(cat)
            self.synchroniser_role(cat,role_api)
            return role_api
    
        except Exception as e:
            print(f"[ROLE API ERROR] {cat} : {e}")
            return self.get_role_for_cat(cat)

    
    def synchroniser_badge_ios(self):
        """
        Lit le compteur Firestore et met à jour le badge iOS.
        """
        if platform != "ios":
            return
        nom_parent = self.get_current_user_name()
        if not nom_parent:
            return
        def worker():
            try:
                import requests
                response = requests.get(
                    "https://fcvv-api.onrender.com/notifications/badge",
                    headers={"nom_parent": nom_parent},
                    timeout=10
                )
                if response.status_code != 200:
                    return
                badge = int(response.json().get("badge", 0))
                Clock.schedule_once(lambda dt: self.set_ios_badge(badge),0)
            except Exception as e:
                print(f"[BADGE SYNC ERROR] {e}")
        threading.Thread(target=worker,daemon=True).start()    
    
    def synchroniser_badge_ios_depuis_centre(self):
        """Synchronise le badge iOS avec les notifications locales non lues."""
        if platform != "ios":
            return
        manager = getattr(self, "notification_manager", None)
        if manager is None:
            print("[BADGE IOS] Gestionnaire de notifications indisponible")
            return
        try:
            nombre_non_lues = sum(
                1 for notif in manager.notifications
                if not notif.get("lue", False)
            )
            self.set_ios_badge(nombre_non_lues)
            print(
                f"[BADGE IOS] Badge synchronise depuis le centre : "
                f"{nombre_non_lues}"
            )
        except Exception as e:
            print(f"[BADGE IOS ERROR] Synchronisation locale : {e}")
    
    def set_ios_badge(self, count):
        if platform != "ios":
            return
        try:
            from pyobjus import autoclass
            UIApplication = autoclass("UIApplication")
            app = UIApplication.sharedApplication()
            app.setApplicationIconBadgeNumber_(int(max(0, count)))
            print(
                f"[BADGE IOS] "
                f"badge={count}"
            )
        except Exception as e:
            print(f"[BADGE IOS ERROR] {e}")
    
    def decrementer_badge_depuis_api(self):
        import threading
        import requests
        nom_parent = self.get_current_user_name()
        if not nom_parent:
            return
        def worker():
            try:
                response = requests.post(
                    "https://fcvv-api.onrender.com/notifications/decrement",
                    headers={
                        "nom_parent": nom_parent
                    },
                    timeout=10
                )
                if response.status_code != 200:
                    print("[BADGE] Echec decrement")
                    return
                badge = int(response.json().get("badge", 0))
                Clock.schedule_once(lambda dt:self.set_ios_badge(badge),0)
                print(f"[BADGE] Nouveau badge={badge}")
            except Exception as e:
                print(f"[BADGE ERROR] {e}")
    
        threading.Thread(target=worker,daemon=True).start()
            
    def remettre_zero_badge_depuis_api(self):
        import threading
        import requests
        nom_parent = self.get_current_user_name()
        if not nom_parent:
            return
        def worker():
            try:
                response = requests.post(
                    "https://fcvv-api.onrender.com/notifications/badge/reset",
                    headers={
                        "nom_parent": nom_parent
                    },
                    timeout=10
                )
                if response.status_code != 200:
                    print(
                        f"[BADGE ZERO] echec remise a zero : "
                        f"{response.status_code} - {response.text}"
                    )
                    return
                # Le compteur serveur a été remis à zéro.
                Clock.schedule_once(lambda dt: self.set_ios_badge(0), 0 )
                print("[BADGE ZERO] Compteur et badge iOS remis a zero")
            except Exception as e:
                print(f"[BADGE ZERO ERROR] {e}")
    
        threading.Thread(target=worker, daemon=True).start()
    
    def verifier_validation_windows(self):
        """
        Windows ne possède pas de token FCM.
        On vérifie donc périodiquement auprès de l'API
        si une demande ATTENTE est devenue PARENT ou ADMIN.
        """
        import requests
        from kivy.utils import platform
        if platform != "win":
            return
        try:
            if not self.config.has_section("User"):
                return
            nom = self.config.get("User","nom_parent",fallback="").strip()
            if not nom:
                return
            categories = list(self.authorized_vestiaires)
            if not categories:
                return
            def verifier_sur_thread():
                changements = []
                for categorie in categories:
                    try:
                        url = "https://fcvv-api.onrender.com/users/role"
                        is_windows = (platform == 'win')
                        response = requests.get(
                            url,
                            params={
                                "nom": nom,
                                "categorie": categorie
                            },
                            timeout=15, verify=not is_windows
                        )
                        if response.status_code != 200:
                            print(
                                f"[WINDOWS ROLE] "
                                f"{categorie} -> HTTP {response.status_code}"
                            )
                            continue
                        data = response.json()
                        role_serveur = str(data.get("role", "EXCLU")).strip().upper()
                        role_local = self.get_role_for_cat(categorie)
                        print(
                            f"[WINDOWS ROLE] "
                            f"{categorie} : local={role_local} "
                            f"serveur={role_serveur}"
                        )
                        if (
                            role_serveur in ("PARENT", "ADMIN")
                            and role_local != role_serveur
                        ):
                            changements.append((categorie, role_serveur))
                    except Exception as e:
                        print(
                            f"[WINDOWS ROLE ERROR] "
                            f"{categorie} : {e}"
                        )
                if changements:
                    Clock.schedule_once(lambda dt: self.appliquer_validations_windows(changements),0)
            threading.Thread(target=verifier_sur_thread,daemon=True).start()
        except Exception as e:
            print(
                f"[WINDOWS ROLE ERROR] "
                f"Surveillance impossible : {e}"
            )
            
    def appliquer_validations_windows(self, changements):
        """
        Applique localement les validations confirmées par le serveur.
        Le serveur reste la source de vérité.
        """
        for categorie, role in changements:
            print(
                f"[WINDOWS VALIDATION] "
                f"{categorie} : ATTENTE -> {role}"
            )
            try:
                # Mise à jour du rôle local
                self.set_vestiaire_role(categorie,role)
                # Ajout / mise à jour de l'autorisation locale
                auth_actuelles = list(self.authorized_vestiaires)
                if categorie not in auth_actuelles:
                    auth_actuelles.append(categorie)
                self.authorized_vestiaires = auth_actuelles
                # Mise à jour du .ini
                self.config.set("User","authorized_list",",".join(auth_actuelles))
                self.config.set("User","vestiaire_auth","1")
                self.config.write()
                print(
                    f"[WINDOWS VALIDATION] "
                    f"{categorie} maintenant autorisee."
                )
    
            except Exception as e:
                print(
                    f"[WINDOWS VALIDATION ERROR] "
                    f"{categorie} : {e}"
                )
        # Rafraîchissement éventuel de l'écran courant
        try:
            self.active_label.text = (
                f"Connecté : "
                f"{', '.join(self.authorized_vestiaires)}"
            )
        except Exception:
            pass
    
    def synchroniser_token_fcm(self):
        """
        Synchronise le token FCM de l'utilisateur actuellement enregistré
        avec Firestore via l'API.
        """
        import requests
        if not self.config.has_section("User"):
            print("[FCM TOKEN] Section User absente.")
            return
        nom = self.config.get("User","nom_parent",fallback="").strip()
        if not nom:
            print("[FCM TOKEN] Aucun nom utilisateur enregistre.")
            return
        if not getattr(self, "notifier", None):
            print("[FCM TOKEN] NotificationManager absent.")
            return
        try:
            fcm_token = self.notifier.get_fcm_token()
        except Exception as e:
            print(f"[FCM TOKEN ERROR] Recuperation du token : {e}")
            return
        if not fcm_token:
            print("[FCM TOKEN] Token FCM pas encore disponible.")
            return
        fcm_token = str(fcm_token).strip()
        print(
            f"[FCM TOKEN] Synchronisation pour {nom} : "
            f"{fcm_token[:25]}..."
        )
        def _thread_sync():
            url = "https://fcvv-api.onrender.com/users/fcm-token"
            payload = {"nom": nom,"fcm_token": fcm_token}
            try:
                r = requests.post(url,json=payload,timeout=15)
                print(f"[FCM TOKEN] API : HTTP {r.status_code} - {r.text}")
            except Exception as e:
                print(f"[FCM TOKEN ERROR] Erreur synchronisation : {e}")
        threading.Thread(target=_thread_sync,daemon=True).start()

    def get_or_create_notification_installation_id(self):
        import uuid
        if not self.config.has_section("User"):
            self.config.add_section("User")
        identifiant = self.config.get(
            "User",
            "id_installation_notifications",
            fallback=""
        ).strip()
        if not identifiant:
            identifiant = uuid.uuid4().hex
            self.config.set(
                "User",
                "id_installation_notifications",
                identifiant
            )
            self.config.write()
        return identifiant
    
    def get_or_create_date_premiere_synchronisation(self):
        from datetime import datetime, timezone
        if not self.config.has_section("User"):
            self.config.add_section("User")
        date_premiere = self.config.get(
            "User",
            "date_premiere_synchronisation",
            fallback=""
        ).strip()
        if not date_premiere:
            date_premiere = datetime.now(timezone.utc).isoformat()
            self.config.set(
                "User",
                "date_premiere_synchronisation",
                date_premiere
            )
            self.config.write()
            print(
                "[NOTIFICATIONS] Date de premiere synchronisation enregistree : "
                f"{date_premiere}"
            )
    
        return date_premiere
    
    def _synchroniser_notifications_thread(self):
        import requests
        from datetime import datetime, timezone
        from kivy.utils import platform
        from kivy.clock import Clock
        try:
            # --------------------------------------------------
            # CAPTURER LA GÉNÉRATION ET LA DATE DE DÉBUT
            # --------------------------------------------------
            with self._notifications_lock:
                generation = self._notifications_sync_generation
            # Date de référence provisoire, capturée AVANT la requête API.
            date_debut_sync = datetime.now(timezone.utc)
            # --------------------------------------------------
            # IDENTIFIER L'UTILISATEUR
            # --------------------------------------------------
            nom_parent = (self.get_current_user_name() or "").strip()
            visiteur_anonyme = not bool(nom_parent)
            if visiteur_anonyme:
                nom_parent = "visiteur_anonyme"
                print(
                    "[NOTIFICATIONS] Synchronisation en mode "
                    "visiteur anonyme."
                )
            id_installation = ( self.get_or_create_notification_installation_id())
            # --------------------------------------------------
            # APPEL API
            # --------------------------------------------------
            response = requests.get(
                "https://fcvv-api.onrender.com/notifications/synchroniser",
                headers={
                    "nom_parent": nom_parent,
                    "id_installation": id_installation,
                },
                timeout=15,
                verify=(platform != "win"),
            )
            if response.status_code != 200:
                print(
                    f"[NOTIFICATIONS] Erreur API : "
                    f"{response.status_code} - {response.text}"
                )
                return
            notifications = response.json().get("notifications", [])
            manager = getattr(self, "notification_manager", None)
            if manager is None:
                print("[NOTIFICATIONS] Gestionnaire introuvable.")
                return
            # --------------------------------------------------
            # DATE LIMITE DE PREMIÈRE SYNCHRONISATION ANONYME
            # --------------------------------------------------
            date_limite = None
            enregistrer_date_premiere_sync = False
            if visiteur_anonyme:
                date_premiere = self.config.get(
                    "User",
                    "date_premiere_synchronisation",
                    fallback=""
                ).strip()
                if date_premiere:
                    try:
                        date_limite = datetime.fromisoformat(
                            date_premiere.replace("Z", "+00:00")
                        )
                        if date_limite.tzinfo is None:
                            date_limite = date_limite.replace(
                                tzinfo=timezone.utc
                            )
                        date_limite = date_limite.astimezone(timezone.utc)
                    except (ValueError, TypeError):
                        print(
                            "[NOTIFICATIONS] Date de premiere "
                            "synchronisation invalide. "
                            "Nouvelle date de reference utilisee."
                        )
                        date_limite = date_debut_sync
                        enregistrer_date_premiere_sync = True
                else:
                    # Première synchronisation de cette installation.
                    date_limite = date_debut_sync
                    enregistrer_date_premiere_sync = True
                # Filtrer les notifications antérieures à la date limite.
                notifications_filtrees = []
                for item in notifications:
                    date_notification = item.get("date")
                    if not date_notification:
                        continue
                    try:
                        date_notif = datetime.fromisoformat(
                            str(date_notification).replace(
                                "Z", "+00:00"
                            )
                        )
                        if date_notif.tzinfo is None:
                            date_notif = date_notif.replace(
                                tzinfo=timezone.utc
                            )
                        date_notif = date_notif.astimezone(timezone.utc)
                        if date_notif >= date_limite:
                            notifications_filtrees.append(item)
                    except (ValueError, TypeError):
                        print(
                            "[NOTIFICATIONS] Date serveur invalide : "
                            f"{date_notification}"
                        )
                print(
                    "[NOTIFICATIONS] Filtrage anonyme : "
                    f"{len(notifications_filtrees)} notification(s) "
                    f"conservee(s) sur {len(notifications)}."
                )
                notifications = notifications_filtrees
            # --------------------------------------------------
            # FILTRAGE DES NOTIFICATIONS BENEVOLE
            # --------------------------------------------------
            authenticated_benevoles = self.config.getboolean("Benevoles","authenticated", fallback=False)
            if not authenticated_benevoles:
                avant = len(notifications)
                notifications = [
                    item for item in notifications
                    if str(item.get("categorie") or "").strip().casefold()
                    != "benevole".casefold()
                ]
                print(
                    "[NOTIFICATIONS] Filtrage Benevole : "
                    f"{avant - len(notifications)} notification(s) "
                    "ignoree(s) car utilisateur non authentifie."
                )
            else:
                print("[NOTIFICATIONS] Acces Benevole autorise : utilisateur authentifie.")
            # --------------------------------------------------
            # FILTRAGE DES ANCIENNES NOTIFICATIONS BENEVOLE
            # --------------------------------------------------
            if authenticated_benevoles:
                date_connexion = self.config.get("Benevoles","date_connexion",fallback="").strip()
                if date_connexion:
                    try:
                        date_connexion = datetime.fromisoformat(date_connexion.replace("Z", "+00:00"))
                        if date_connexion.tzinfo is None:
                            date_connexion = date_connexion.replace(tzinfo=timezone.utc)
                        date_connexion = date_connexion.astimezone(timezone.utc)
                        notifications_filtrees = []
                        for item in notifications:
                            categorie = str(item.get("categorie") or "").strip().casefold()
                            # Les autres catégories ne sont pas concernées
                            if categorie != "benevole":
                                notifications_filtrees.append(item)
                                continue
                            date_notification = item.get("date")
                            if not date_notification:
                                continue
                            try:
                                date_notif = datetime.fromisoformat(str(date_notification).replace("Z", "+00:00"))
                                if date_notif.tzinfo is None:
                                    date_notif = date_notif.replace(tzinfo=timezone.utc)
                                date_notif = date_notif.astimezone(timezone.utc)
                                if date_notif >= date_connexion:
                                    notifications_filtrees.append(item)
                            except (ValueError, TypeError):
                                print(
                                    "[NOTIFICATIONS] Date Benevole invalide : "
                                    f"{date_notification}"
                                )
                        print(
                            "[NOTIFICATIONS] Filtrage connexion Benevole : "
                            f"{len(notifications) - len(notifications_filtrees)} "
                            "ancienne(s) notification(s) ignoree(s)."
                        )
                        notifications = notifications_filtrees
                    except (ValueError, TypeError):
                        print("[NOTIFICATIONS] Date de connexion Benevole invalide.")
            # --------------------------------------------------
            # NOUVEAU FILTRE : EXCLUSION DE SES PROPRES MESSAGES BÉNÉVOLES
            # --------------------------------------------------
            prenom_chat = self.config.get("Benevoles", "prenom_chat", fallback="").strip().casefold()
            if prenom_chat:
                avant_excl = len(notifications)
                notifications_filtrees = []
                for item in notifications:
                    categorie = str(item.get("categorie") or "").strip().casefold()
                    if categorie == "benevole":
                        corps_notif = str(item.get("corps") or "").strip().casefold()
                        # Si le corps commence par le prénom de l'utilisateur suivi de ":" (ex: "thomas: ...")
                        if corps_notif.startswith(f"{prenom_chat}:"):
                            continue  # On ignore notre propre message
                    notifications_filtrees.append(item)
                notifications = notifications_filtrees
                exclus_count = avant_excl - len(notifications)
                if exclus_count > 0:
                    print(f"[NOTIFICATIONS] Auto-exclusion : {exclus_count} propre(s) message(s) ignore(s).")
            # --------------------------------------------------
            # LECTURE DES ASSOCIATIONS ANDROID
            # --------------------------------------------------
            preferences = None
            if platform == "android":
                try:
                    from jnius import autoclass
                    PythonActivity = autoclass("org.kivy.android.PythonActivity" )
                    activity = PythonActivity.mActivity
                    preferences = activity.getSharedPreferences("fcvv_notification_ids", 0,)
                except Exception as e:
                    print(
                        "[NOTIFICATIONS] Lecture des android_id "
                        f"indisponible : {e}"
                    )
            nouvelles = 0
            associations_ajoutees = 0
            # --------------------------------------------------
            # AJOUT DES NOTIFICATIONS
            # --------------------------------------------------
            with self._notifications_lock:
                # Vérifier que le vidage n'a pas invalidé la requête.
                if generation != self._notifications_sync_generation:
                    print(
                        "[NOTIFICATIONS] Synchronisation ignoree : "
                        "un vidage a eu lieu pendant la requete."
                    )
                    return
                # Enregistrer la date seulement après avoir vérifié
                # que cette synchronisation est toujours valide.
                if (
                    visiteur_anonyme
                    and enregistrer_date_premiere_sync
                ):
                    if not self.config.has_section("User"):
                        self.config.add_section("User")
    
                    self.config.set(
                        "User",
                        "date_premiere_synchronisation",
                        date_limite.isoformat()
                    )
                    self.config.write()
                    print(
                        "[NOTIFICATIONS] Date de premiere "
                        "synchronisation enregistree : "
                        f"{date_limite.isoformat()}"
                    )
                for item in notifications:
                    source_id = item.get("source_id")
                    if not source_id:
                        continue
                    ios_identifier = str(source_id).strip() if platform == "ios" else None
                    # Vérifier si la notification existe déjà.
                    existante = next(
                        (
                            n for n in manager.notifications
                            if n.get("source_id") == source_id
                        ),
                        None,
                    )
                    # Retrouver l'identifiant Android associé.
                    android_id = None
                    if preferences is not None:
                        try:
                            valeur = preferences.getInt(
                                "source:" + str(source_id),
                                0,
                            )
    
                            if valeur > 0:
                                android_id = valeur
                        except Exception as e:
                            print(
                                "[NOTIFICATIONS] Erreur lecture "
                                f"android_id pour {source_id} : {e}"
                            )
                    categorie = item.get("categorie") or None
                    match_id = item.get("match_id")
                    notif_locale = manager.ajouter_notification(
                        titre=item.get("titre", ""),
                        message=item.get("corps", ""),
                        categorie=categorie,
                        match_id=match_id,
                        notif_type=item.get("notif_type", "home"),
                        payload={
                            "categorie": categorie,
                            "match_id": match_id,
                            "source": item.get("source"),
                        },
                        source_id=source_id,
                        ios_identifier=ios_identifier,
                        android_id=android_id,
                        date_creation=item.get("date"),
                    )
    
                    if existante is None:
                        nouvelles += 1
                    if (
                        notif_locale
                        and android_id is not None
                        and str(notif_locale.get("android_id"))
                        == str(android_id)
                    ):
                        associations_ajoutees += 1
                    if android_id is not None:
                        print(
                            "[NOTIFICATIONS] Association retrouvee : "
                            f"source_id={source_id}, "
                            f"android_id={android_id}"
                        )
            # --------------------------------------------------
            # FIN DE SYNCHRONISATION
            # --------------------------------------------------
            print(
                f"[NOTIFICATIONS] Synchronisation terminee : "
                f"{nouvelles} nouvelle(s), "
                f"{associations_ajoutees} association(s) Android."
            )
            if nouvelles:
                def actualiser_menu(dt):
                    if (
                        self.root
                        and hasattr(self.root, "rebuild_menu")
                    ):
                        self.root.rebuild_menu()
                Clock.schedule_once(actualiser_menu, 0)
        except Exception as e:
            print(f"[NOTIFICATIONS] Erreur de synchronisation : {e}")
            
    def lancer_synchronisation_notifications(self, dt=0):
        import threading
        # Vérifier qu'une synchronisation n'est pas déjà en cours
        if not self._notifications_sync_lock.acquire(blocking=False):
            print( "[NOTIFICATIONS] Synchronisation deja en cours. Nouvelle demande ignoree.")
            return
        def lancer():
            try:
                self._synchroniser_notifications_thread()
            except Exception as e:
                print( f"[NOTIFICATIONS] Erreur synchronisation : {e}")
            finally:
                # Toujours libérer le verrou, même en cas d'erreur
                self._notifications_sync_lock.release()
        threading.Thread(target=lancer,daemon=True).start()

    def verifier_redirection_notification(self):
        """
        Vérifie si l'application a été ouverte depuis une notification.
        """
        if platform == "android":
            self.verifier_redirection_notification_android()
        elif platform == "ios":
            self.verifier_redirection_notification_ios()
            
    def verifier_redirection_notification_ios(self):
        """
        Vérifie si l'application iOS a été ouverte depuis une notification.
        Convertit correctement les objets Objective-C en Python,
        ajoute la notification au centre, la marque comme traitée
        et effectue la redirection habituelle.
        """
        print("\n========== [IOS DEBUG] DEBUT VERIFICATION ==========")
        print(f"[IOS DEBUG] Platform = {platform}")
        if platform != "ios":
            print("[IOS DEBUG] Plateforme differente de iOS : abandon.")
            return
        try:
            from pyobjus import autoclass
            from ctypes import c_void_p, c_char_p
            NSUserDefaults = autoclass("NSUserDefaults")
            defaults = NSUserDefaults.standardUserDefaults()
            # --------------------------------------------------
            # 1. CONVERSION OBJECTIVE-C -> PYTHON
            # --------------------------------------------------
            def objc_to_str(value):
                """
                Convertit NSString / objets Objective-C en str Python.
                Evite les affichages __NSCFString object at ...
                """
                if value is None:
                    return ""
                # Cas d'une chaine Python deja convertie
                if isinstance(value, str):
                    return value
                # Conversion NSString via UTF8String
                try:
                    utf8 = value.UTF8String()
                    if utf8 is not None:
                        if isinstance(utf8, bytes):
                            return utf8.decode("utf-8", errors="replace")
                        if isinstance(utf8, str):
                            return utf8
                        # Certaines versions de PyObjus retournent
                        # un pointeur C au lieu de bytes.
                        if isinstance(utf8, int):
                            raw = c_char_p(utf8).value
                            if raw:
                                return raw.decode("utf-8", errors="replace")
                except Exception:
                    pass
                # Dernier recours : conversion Python
                try:
                    result = str(value)
                    if "object at 0x" not in result:
                        return result
                except Exception:
                    pass
                return ""
            # --------------------------------------------------
            # 2. VERIFICATION NOTIFICATION EN ATTENTE
            # --------------------------------------------------
            pending = defaults.objectForKey_("FCVV_NOTIFICATION_PENDING")
            print(f"[IOS DEBUG] FCVV_NOTIFICATION_PENDING = {pending!r}")
            if pending is None:
                print("[iOS FCM] Aucune notification en attente.")
                print("========== [IOS DEBUG] FIN VERIFICATION ==========\n")
                return
            try:
                pending_value = bool(pending.boolValue())
            except Exception:
                pending_value = bool(pending)
            if not pending_value:
                print("[iOS FCM] Notification non active.")
                print("========== [IOS DEBUG] FIN VERIFICATION ==========\n")
                return
            print("[iOS FCM] Notification en attente detectee.")
            # --------------------------------------------------
            # 3. LECTURE SECURISEE DES DONNEES
            # --------------------------------------------------
            def _get_str(key):
                try:
                    val = defaults.objectForKey_(key)
                    result = objc_to_str(val).strip()
                except Exception as e:
                    print(f"[IOS DEBUG] Erreur lecture {key} : {e!r}")
                    result = ""
                print(f"[IOS DEBUG] {key} = {result!r}")
                return result
            titre = _get_str("FCVV_NOTIFICATION_TITLE")
            message = _get_str("FCVV_NOTIFICATION_BODY")
            categorie = _get_str("FCVV_NOTIFICATION_TOPIC")
            match_id = _get_str("FCVV_NOTIFICATION_MATCH_ID")
            source_id = _get_str("FCVV_NOTIFICATION_SOURCE_ID")
            ios_identifier = source_id
            notif_type = _get_str("FCVV_NOTIFICATION_TYPE")
            if not notif_type:
                notif_type = _get_str("FCVV_NOTIFICATION_TYPE_ALT")
            nt = notif_type.strip().lower()
            print("[IOS DEBUG] -------- RECAPITULATIF --------")
            print(f"[IOS DEBUG] Titre = {titre!r}")
            print(f"[IOS DEBUG] Message present = {bool(message)}")
            print(f"[IOS DEBUG] Categorie = {categorie!r}")
            print(f"[IOS DEBUG] Match ID = {match_id!r}")
            print(f"[IOS DEBUG] Source ID = {source_id!r}")
            print(f"[IOS DEBUG] Notification type = {notif_type!r}")
            print(
                f"[IOS DEBUG] Notification manager disponible = "
                f"{bool(self.notification_manager)}"
            )
            # --------------------------------------------------
            # 4. AJOUT DANS LE CENTRE DE NOTIFICATIONS
            # --------------------------------------------------
            notif_locale = None
            if titre and message and self.notification_manager:
                payload = {
                    "categorie": categorie,
                    "match_id": match_id or None,
                    "source_id": source_id,
                    "ios_identifier": ios_identifier,
                }
                print(f"[IOS DEBUG] Payload AVANT ajout = {payload!r}")
                notif_locale = self.notification_manager.ajouter_notification(
                    titre=titre,
                    message=message,
                    categorie=categorie or None,
                    match_id=match_id or None,
                    notif_type=notif_type or None,
                    payload=payload,
                    source_id=source_id or None,
                    ios_identifier=ios_identifier or None,
                )
                print(
                    f"[IOS DEBUG] Resultat ajouter_notification = "
                    f"{notif_locale!r}"
                )
                if notif_locale and notif_locale.get("id"):
                    notif_id = notif_locale["id"]
                    print(
                        f"[IOS DEBUG] Payload APRES ajout = "
                        f"{notif_locale.get('payload')!r}"
                    )
                    # Marquer comme lue et traitee
                    self.notification_manager.marquer_comme_traitee(notif_id)
                    print(
                        f"[iOS FCM] Notification ajoutee, lue et traitee : "
                        f"{notif_id}"
                    )
                else:
                    print( "[IOS DEBUG] Ajouter_notification a retourne un resultat invalide.")
            else:
                print("[IOS DEBUG] Ajout ignore : titre, message ou notification_manager manquant.")
            # --------------------------------------------------
            # 5. DECREMENTATION BADGE SERVEUR
            # --------------------------------------------------
            print(
                f"[IOS DEBUG] Categorie avant decrementation badge = "
                f"{categorie!r}"
            )
            if categorie and categorie != "TournoiVercel":
                print("[IOS DEBUG] Appel decrementer_badge_depuis_api()")
                try:
                    self.decrementer_badge_depuis_api()
                except Exception as e:
                    print(f"[IOS DEBUG] Erreur decrementation badge : {e!r}")
            else:
                print("[IOS DEBUG] Decrementation badge ignoree pour categorie vide ou TournoiVercel.")
            # --------------------------------------------------
            # 6. REDIRECTION
            # --------------------------------------------------
            categorie_norm = (categorie or "").strip().lower()
            if nt in ("manual", "home") or categorie_norm == "generale" or not categorie:
                print("[iOS FCM] Redirection -> HOME")
                Clock.schedule_once(lambda dt: self.executer_redirection_home(), 0.5)
            elif categorie_norm == "tournoivercel":
                print("[iOS FCM] Redirection -> SOIREES")
                Clock.schedule_once(lambda dt: self.executer_redirection_soirees(),0.5)
            elif categorie_norm == "benevole":
                print("[iOS FCM] Redirection -> BENEVOLES")
                Clock.schedule_once(lambda dt: self.executer_redirection_benevoles(), 0.5)
            else:
                print(f"[iOS FCM] Redirection -> VESTIAIRE ({categorie})")
                Clock.schedule_once(lambda dt: self.executer_redirection_vestiaire(categorie,match_id if match_id else None,notif_type if notif_type else None),0.5)
            # -------------------------------------------------
            # 7. ACTUALISATION MENU
            # --------------------------------------------------
            if (
                notif_locale
                and self.root
                and hasattr(self.root, "rebuild_menu")
            ):
                print("[IOS DEBUG] Planification actualisation du menu.")
                Clock.schedule_once(lambda dt: self.root.rebuild_menu(),0)
            # --------------------------------------------------
            # 8. NETTOYAGE NSUSERDEFAULTS
            # --------------------------------------------------
            keys_to_clean = [
                "FCVV_NOTIFICATION_PENDING",
                "FCVV_NOTIFICATION_TITLE",
                "FCVV_NOTIFICATION_BODY",
                "FCVV_NOTIFICATION_TOPIC",
                "FCVV_NOTIFICATION_MATCH_ID",
                "FCVV_NOTIFICATION_TYPE",
                "FCVV_NOTIFICATION_SOURCE_ID",
                "FCVV_NOTIFICATION_TYPE_ALT",
            ]
            print("[IOS DEBUG] Nettoyage des cles NSUserDefaults :")
            for key in keys_to_clean:
                print(f"[IOS DEBUG] Suppression de {key}")
                defaults.removeObjectForKey_(key)
            defaults.synchronize()
            print("[iOS FCM] Cles NSUserDefaults purgees avec succes.")
        except Exception as e:
            print(f"[iOS FCM ERROR] Echec lors de la verification : {e!r}")
            import traceback
            traceback.print_exc()
        print("========== [IOS DEBUG] FIN VERIFICATION ==========\n")
    
    def verifier_redirection_notification_android(self):
        if platform != "android":
            return
        try:
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = PythonActivity.mActivity
            intent = activity.getIntent()
            open_page = intent.getStringExtra("open_page")
            categorie = intent.getStringExtra("categorie")
            match_id = intent.getStringExtra("match_id")
            notif_type = ( intent.getStringExtra("notif_type") or intent.getStringExtra("type") )
            # Informations de la notification Android
            android_notif_id = intent.getIntExtra( "notification_id", 0 )
            if android_notif_id == 0:
                android_notif_id = intent.getIntExtra("android_id", 0)
            title = intent.getStringExtra("title")
            body = intent.getStringExtra("body")
            source_id = intent.getStringExtra("source_id")
            # Ajouter la notification à l'historique local
            # et conserver sa référence pour mettre à jour son état.
            notif_locale = None
            if title and body and self.notification_manager:
                notif_locale = self.notification_manager.ajouter_notification(
                    titre=title,
                    message=body,
                    categorie=categorie,
                    match_id=match_id,
                    notif_type=notif_type,
                    payload={
                        "categorie": categorie,
                        "match_id": match_id
                    },
                    source_id=source_id,
                    android_id=android_notif_id if android_notif_id != 0 else None
                )
                if notif_locale:
                    self.notification_manager.marquer_comme_traitee( notif_locale["id"])
                    print(
                        "[FCM ANDROID] Notification ajoutee, lue et traitee : "
                        f"{notif_locale['id']}"
                    )
            # Retirer la notification de la barre d'état Android
            if android_notif_id != 0 and self.notification_manager:
                self.notification_manager.annuler_notification_barre({"android_id": android_notif_id})
            # Redirection habituelle, conservée à l'identique
            categorie_norm = (categorie or "").strip().lower()
            if (open_page == "home" or notif_type in ("manual", "home") or categorie_norm == "generale"):
                print("[FCM ANDROID] Redirection -> HOME")
                Clock.schedule_once(lambda dt: self.executer_redirection_home(),0.5)
            elif categorie_norm == "tournoivercel":
                print("[FCM ANDROID] Redirection -> SOIREES")
                Clock.schedule_once(lambda dt: self.executer_redirection_soirees(),0.5)
            elif categorie_norm == "benevole":
                print("[FCM ANDROID] Redirection -> BENEVOLES")
                Clock.schedule_once(lambda dt: self.executer_redirection_benevoles(),0.5)
            elif open_page == "vestiaire" and categorie:
                print(f"[FCM ANDROID] Redirection -> VESTIAIRE ({categorie})")
                Clock.schedule_once(lambda dt: self.executer_redirection_vestiaire(categorie,match_id,notif_type),0.5)
            # Actualiser le menu si celui-ci affiche les compteurs
            if ( notif_locale  and self.root and hasattr(self.root, "rebuild_menu")):
                Clock.schedule_once( lambda dt: self.root.rebuild_menu(), 0)
            # Nettoyer les extras pour éviter un retraitement
            keys_to_clean = (
                "open_page",
                "categorie",
                "match_id",
                "notif_type",
                "type",
                "notification_id",
                "android_id",
                "title",
                "body",
                "source_id"
            )
            for key in keys_to_clean:
                if intent.hasExtra(key):
                    intent.removeExtra(key)
            activity.setIntent(intent)
        except Exception as e:
            print(f"[FCM ERROR] Lecture Intent : {e}")
    
    def executer_redirection_soirees(self):
        try:
            if not self.root:
                return
            if hasattr(self.root, "switch_screen"):
                self.root.switch_screen("soirees")
            elif hasattr(self.root, "sm"):
                self.root.sm.current = "soirees"
            print("[FCM REDIRECT] -> soirees")
        except Exception as e:
            print(f"[FCM REDIRECT ERROR] Soirees : {e}")
    
    def executer_redirection_benevoles(self):
        try:
            if not self.root:
                return
            if hasattr(self.root, "switch_screen"):
                self.root.switch_screen("benevoles")
            elif hasattr(self.root, "sm"):
                self.root.sm.current = "benevoles"
            print("[FCM REDIRECT] -> benevoles")
        except Exception as e:
            print(f"[FCM REDIRECT ERROR] Benevoles : {e}")
        
    def executer_redirection_home(self):
        try:
            if not self.root:
                print("[FCM REDIRECT] RootLayout introuvable")
                return
            if hasattr(self.root, "switch_screen"):
                self.root.switch_screen("home")
            elif hasattr(self.root, "sm"):
                self.root.sm.current = "home"
            else:
                print("[FCM REDIRECT] ScreenManager introuvable")
                return
        except Exception as e:
            print(f"[FCM REDIRECT ERROR] Home : {e}")
    
    def executer_redirection_vestiaire(self,categorie,match_id=None,notif_type=None):
        try:
            if not self.root or not hasattr(self.root, "sm"):
                print("[FCM REDIRECT] ScreenManager introuvable")
                return
    
            # ==================================================
            # FORCER L'ABONNEMENT AU TOPIC DE LA CATEGORIE
            # ==================================================
            try:
                if self.notifier and categorie:
                    role = self.recuperer_role_fcm(categorie)
    
                    if role in ("PARENT", "ADMIN"):
                        print(
                            f"[FCM REDIRECT] Abonnement force : "
                            f"{categorie}"
                        )
                        self.notifier.subscribe_to_topic(categorie)
                        current_user = self.get_current_user_name()
                        if current_user:
                            user_clean = (current_user.replace(" ", "_").lower())
                            self.notifier.subscribe_to_topic(f"{categorie}_exclure_{user_clean}")
            except Exception as e:
                print(f"[FCM REDIRECT] Erreur abonnement : {e}")
                
            nt = (notif_type or "").strip().lower()
            sous_onglet = (
                "CHAT" if nt == "echange"
                else "MESSAGES" if nt in (
                    "chat",
                    "message",
                    "messages",
                    "nouveau_message"
                )
                else "CALENDRIER" if nt in (
                    "evenement",
                    "événement",
                    "event",
                    "creation_evenement",
                    "evenement_creation"
                )
                else "CALENDRIER"
            )
    
            if hasattr(self.root, "switch_screen"):
                self.root.switch_screen("vestiaire")
            else:
                self.root.sm.current = "vestiaire"
            screen = self.root.sm.get_screen("vestiaire")
            def charger(dt):
                screen.charger_categorie(categorie,sous_onglet=sous_onglet)
            Clock.schedule_once(charger, 0.2)
            if match_id and hasattr(screen, "ouvrir_match"):
                Clock.schedule_once(
                    lambda dt: (
                        print(
                            f"[FCM TRACE] >>> ouvrir_match "
                            f"{match_id!r}"
                        ),
                        screen.ouvrir_match(match_id),
                        print(
                            "[FCM TRACE] <<< ouvrir_match"
                        )
                    ),
                    0.5,
                )
        except Exception as e:
            print(f"[FCM REDIRECT ERROR] Vestiaire : {e}")

    def get_local_image_path(self, url):
        """Optimise : Evite os.listdir(). Teste directement les extensions courantes."""
        img_hash = hashlib.md5(url.encode()).hexdigest()
        for ext in ['jpg', 'jpeg', 'png']:
            path = os.path.join(self.cache_images_dir, f"img_{img_hash}.{ext}")
            if os.path.exists(path):
                return path
        return None

    def download_news_images(self):
        """Telecharge les images uniquement si necessaire."""
        import requests
        try: news_period = int(self.config.get('User', 'news_period'))
        except: news_period = 15
        date_limite = datetime.now() - timedelta(days=news_period)
        news_list = []
        for key in ["fcvv", "tournoi"]:
            found = self.app_config.get(key, {}).get("appli", {}).get("news", [])
            if found: news_list.extend(found)
        if not news_list: return
        session = requests.Session()
        for item in news_list:
            try:
                actu_date = datetime.strptime(item.get("date", "").strip(), "%d/%m/%Y")
                if actu_date < date_limite: continue
            except: pass
            urls = item.get("images") or item.get("image") or []
            if isinstance(urls, str): urls = [urls]
            # Suppression des doublons d'URL a la volee
            unique_urls = list(dict.fromkeys([u for u in urls if u]))
            local_paths = []
            for url in unique_urls:
                if not url.startswith("http"):
                    local_paths.append(url)
                    continue   
                img_hash = hashlib.md5(url.encode()).hexdigest()
                ext = url.split('.')[-1].split('?')[0].lower()
                ext = ext if ext in ['jpg', 'jpeg', 'png'] else 'jpg'
                filename = f"img_{img_hash}.{ext}"
                local_path = os.path.join(self.cache_images_dir, filename)
                if os.path.exists(local_path):
                    local_paths.append(local_path)
                else:
                    if url in self.images_currently_downloading:
                        print(f"[IMAGES SKIP] Deja en cours de telechargement (memoire) : {filename}")
                        local_paths.append(local_path)
                        continue
                    try:
                        self.images_currently_downloading.add(url)
                        print(f"[IMAGES] Telechargement : {filename}")
                        r = session.get(url, timeout=10, verify=False)
                        if r.status_code == 200:
                            with open(local_path, "wb") as f: f.write(r.content)
                            local_paths.append(local_path)
                        else:
                            local_paths.append(url)
                    except Exception as e:
                        print(f"[IMAGES ERROR] {e}")
                        local_paths.append(url)
                    finally:
                        self.images_currently_downloading.discard(url)
            if "images" in item or isinstance(item.get("images"), list):
                item["images"] = local_paths
            else:
                item["image"] = local_paths[0] if local_paths else ""

    def cleanup_unused_images(self):
        """Nettoyage en tache de fond leger."""
        print("[CLEANUP] Verification des images inutilisees...")
        try:
            needed_hashes = set()
            for key in ["fcvv", "tournoi"]:
                news_list = self.app_config.get(key, {}).get("appli", {}).get("news", [])
                for item in news_list:
                    img_vals = item.get("images") or item.get("image") or []
                    if isinstance(img_vals, str): img_vals = [img_vals]
                    for iv in img_vals:
                        if not iv: continue
                        if iv.startswith("http"):
                            needed_hashes.add(hashlib.md5(iv.encode()).hexdigest())
                        elif "img_" in iv:
                            needed_hashes.add(os.path.basename(iv)[4:].split(".")[0])             
            if not needed_hashes:
                print("[CLEANUP] Alerte : Aucune image trouvee dans la config. Annulation par securite.")
                return
            deleted_count = 0
            for filename in os.listdir(self.cache_images_dir):
                if not filename.startswith("img_"): continue
                hash_part = filename[4:].split(".")[0]
                if hash_part not in needed_hashes:
                    try: 
                        os.remove(os.path.join(self.cache_images_dir, filename))
                        print(f"[CLEANUP] Supprime : {filename}")
                        deleted_count += 1
                    except: 
                        print(f"[CLEANUP SKIP] Impossible de supprimer {filename}")
            print(f"[CLEANUP] Termine. {deleted_count} image(s) supprimee(s).")
        except Exception as e:
            print(f"[CLEANUP ERROR] {e}")

    def start_network_tasks(self):
        if getattr(self, 'is_fetching_remote', False): 
            print("[CONFIG] Flag reseau deja actif. Annulation du doublon.")
            return
        self.is_fetching_remote = True
        threading.Thread(target=self.load_remote_config, daemon=True).start()

    def on_start(self):
        threading.Thread(target=self.warmup_server,daemon=True).start()
        auth_str = self.config.get("User","authorized_list",fallback="")
        self.authorized_vestiaires = [
            c.strip()
            for c in auth_str.split(",")
            if c.strip()
        ]
        from core.NotificationManager import get_notification_manager
        self.notifier = get_notification_manager()
        if self.notifier:
            # Initialiser le stockage local des notifications
            self.notifier.app = self
            self.notifier.file_path = os.path.join(self.user_data_dir,"notifications.json")
            self.notifier.notifications = []
            self.notifier.charger_notifications()
            # Le même gestionnaire sert aux notifications locales et FCM
            self.notification_manager = self.notifier
        if platform in ("android", "ios"):
            if self.notifier:
                try:
                    self.notifier.request_permissions()
                    self.notifier.init_service()
                    Clock.schedule_once(self.lancer_synchronisation_notifications,3)
                    # Tout le monde reçoit les notifications générales
                    Clock.schedule_once(lambda dt: self.notifier.subscribe_to_topic("TournoiVercel"),5.0)
                    Clock.schedule_once(lambda dt: self.notifier.subscribe_to_topic("Generale"),5.5)
                    # Synchronisation du token FCM
                    Clock.schedule_once(lambda dt: self.synchroniser_token_fcm(),6.0)
                    Clock.schedule_once(lambda dt: self.synchroniser_token_fcm(),12.0)
                    Clock.schedule_once(lambda dt: self.synchroniser_token_fcm(),20.0)
                    Clock.schedule_once(lambda dt: self.synchroniser_badge_ios(),8)
                    # Synchronisation des topics de catégories
                    # Synchronisation des topics de catégories (uniquement celles dont le switch est actif)
                    if self.authorized_vestiaires:
                        # On filtre pour ne garder que les catégories avec une notification active (True par défaut)
                        abonnements_actifs = [
                            cat for cat in self.authorized_vestiaires
                            if self.config.getboolean('Notifications', cat, fallback=True)
                        ]
                        Clock.schedule_once(lambda dt: self.gerer_abonnements_fcm(abonnements_actifs), 8.0)
                except Exception as e:
                    print(f"[FCM ERROR] Initialisation : {e}")
        else:
            print("[FCM TRACE] Desktop : FCM ignore")
        # ============================================================
        # WINDOWS : surveillance de la validation du compte
        # ============================================================
        if platform == "win":
            print("[WINDOWS] FCM desactive : activation de la surveillance du role.")
            Clock.schedule_once(lambda dt: self.verifier_validation_windows(),5.0)
            Clock.schedule_interval(lambda dt: self.verifier_validation_windows(),5.0)
            # Synchronisation notifications
            Clock.schedule_once(self.lancer_synchronisation_notifications, 3)
            Clock.schedule_once(self.lancer_synchronisation_notifications, 60)

        if platform == "android" and "customize_android_bars" in globals():
            Clock.schedule_once(lambda dt: customize_android_bars(), 1)
        
        try:
            os.makedirs(self.cache_images_dir, exist_ok=True)
        except Exception:
            pass
        from kivy.core.window import Window
        
        if platform == "ios":
            #Window.softinput_mode = "below_target"
            Window.softinput_mode = ""
            # ============================================================
            # Tentative de forcer l'affichage de la Status Bar iOS
            # ============================================================
            try:
                from pyobjus import autoclass
                UIApplication = autoclass("UIApplication")
                app = UIApplication.sharedApplication()
                try:
                    print(f"[IOS] statusBarHidden avant = {app.isStatusBarHidden()}")
                except Exception as e:
                    print(f"[IOS] Lecture statusBarHidden impossible : {e}")
                try:
                    app.setStatusBarHidden_(False)
                    print("[IOS] Demande affichage Status Bar")
                except Exception as e:
                    print(f"[IOS] Impossible de modifier Status Bar : {e}")
            except Exception as e:
                print(f"[IOS] Erreur UIApplication : {e}")
            def update_ios_safe_area(dt):
                try:
                    safe_top = self.get_ios_safe_area_top()
                    if safe_top <= 0:
                        print("[IOS] Safe Area indisponible -> fallback 44dp")
                        safe_top = dp(60)
                    print(f"[iOS SAFE AREA] Mise a jour : top = {safe_top}")
                    if hasattr(self, "root") and self.root:
                        if hasattr(self.root, "update_ios_safe_area"):
                            self.root.update_ios_safe_area(safe_top)
                except Exception as e:
                    print(f"[iOS SAFE AREA] Mise a jour impossible : {e}")
            def check_status_bar(dt):
                try:
                    from pyobjus import autoclass
                    UIApplication = autoclass("UIApplication")
                    app = UIApplication.sharedApplication()
                    try:
                        print(
                            f"[IOS] statusBarHidden apres demarrage = "
                            f"{app.isStatusBarHidden()}"
                        )
                    except Exception as e:
                        print(
                            f"[IOS] Lecture statusBarHidden apres demarrage impossible : {e}"
                        )
                except Exception as e:
                    print(f"[IOS] check status bar erreur : {e}")
        
            # Première récupération
            Clock.schedule_once(update_ios_safe_area, 0.5)
            Clock.schedule_once(update_ios_safe_area, 1.0)
            Clock.schedule_once(update_ios_safe_area, 2.0)
        
            # Vérification après démarrage complet
            Clock.schedule_once(check_status_bar, 3.0)
        else:
            Window.softinput_mode = "below_target"

        Window.bind(on_keyboard=self.on_back_button)
        Clock.schedule_once(lambda dt: self.start_network_tasks(), 1)
        if platform in ("android", "ios"):
            print("[IOS DEBUG] Planification verifier_redirection_notification dans 2 secondes")
            Clock.schedule_once(lambda dt: self.verifier_redirection_notification(),2.0)
    
    def on_resume(self):
        """Retour de l'application au premier plan."""
        print("[APP RESUME] Retour au premier plan")
        if platform == "ios":
            Clock.schedule_once(lambda dt: self.synchroniser_badge_ios(), 0.5)
        if platform in ("android", "ios", "win"):
            Clock.schedule_once(lambda dt: self.verifier_redirection_notification(),0.5)
            Clock.schedule_once( self.lancer_synchronisation_notifications,1)
        # Laisser Kivy restaurer l'affichage avant de relancer le réseau.
        Clock.schedule_once(self._refresh_home_on_resume, 0.8)
        return True
    
    def _refresh_home_on_resume(self, dt=None):
        """Relance la vérification réseau sans bloquer l'interface."""
        print("[APP RESUME] Verification de la configuration")
        if getattr(self, "is_fetching_remote", False):
            print("[APP RESUME] Telechargement deja en cours")
            return
        # IMPORTANT : start_network_tasks lance load_remote_config
        # dans un thread secondaire.
        self.start_network_tasks()
        
    def _update_home_screen(self, dt=None):
        """Notifie Home après application de la configuration distante."""
        if not self.root or not hasattr(self.root, "sm"):
            return
        sm = self.root.sm
        if not sm.has_screen("home"):
            return
        home = sm.get_screen("home")
        print("[UI] Synchronisation terminee : verification de la signature")
        # Comparaison normale : pas de reconstruction si les données
        # affichées correspondent déjà à la configuration.
        home.update_ui_from_config(force=False)
    
    def load_remote_config(self):
        """Optimise : Telecharge intelligemment sans bloquer l'interface et ne chaine les preloads que si necessaire."""
        import yaml
        YamlLoader = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
        print(f"[CONFIG PERF] YAML Loader : {YamlLoader.__name__}")
        import requests
        import hashlib
        import os
        import threading
        from kivy.clock import Clock
        from kivy.utils import platform
        self.is_fetching_remote = True
        try:
            data_dir = self.user_data_dir
            configs = [
                ("config_tournoi.yaml", config_file_Id_tournoi, "tournoi"),
                ("config_fcvv.yaml", config_file_Id_fcvv, "fcvv"),
            ]
            is_first_run = not any(os.path.exists(os.path.join(data_dir, f[0])) for f in configs)
            # 1. Chargement rapide du cache local existant (Accès mémoire immédiat)
            cached_data = {}
            for filename, _, key in configs:
                cache_path = os.path.join(data_dir, filename)
                if os.path.exists(cache_path):
                    try:
                        with open(cache_path, "r", encoding="utf-8") as f:
                            cached_data[key] = yaml.load(f, Loader=YamlLoader) or {}
                    except Exception as e:
                        print(f"[CACHE ERROR] {filename}: {e}")
            if cached_data:
                self.app_config.update(cached_data)
                # Notifier Home dès que le cache local est disponible.
                Clock.schedule_once(self._update_home_screen, 0)
            #===================================================================
            # if getattr(self, "last_config_hash", None) is None:
            #     news_data = (self.app_config.get("fcvv", {}).get("appli", {}).get("news", []))
            #     self.last_config_hash = hashlib.md5(str(news_data).encode()).hexdigest()
            #     print(
            #         f"[UI] Hash initial initialise: "
            #         f"{self.last_config_hash[:8]}"
            #     )
            #===================================================================
            # Gestion sécurisée du certificat SSL
            is_windows = (platform == 'win')

            # 2. Requêtes réseau optimisées
            session = requests.Session()
            tournoi_changed = False
            fcvv_changed = False
            updated_data = {}
            # Timeout adaptatif : si le cache existe, on ne bloque pas plus de 3 secondes
            timeout_val = 5 if is_first_run else 3
            try:
                for filename, fid, key in configs:
                    cache_path = os.path.join(data_dir, filename)
                    url = f"https://docs.google.com/uc?id={fid}&export=download"
                    print(f"[CONFIG] Verification {filename}...")
                    
                    try:
                        response = session.get(
                            url, 
                            headers={"User-Agent": "Mozilla/5.0"}, 
                            timeout=timeout_val, 
                            verify=not is_windows
                        )
                        if response.status_code != 200:
                            print(f"[CONFIG ERROR] HTTP {response.status_code} pour {filename}")
                            continue
                        content = response.content
                        if b"<html" in content[:100].lower():
                            print(f"[CONFIG ERROR] HTML recu (page de confirmation Drive) pour {filename}")
                            continue
                        # Comparaison SHA256 directe
                        old_content = b""
                        if os.path.exists(cache_path):
                            with open(cache_path, "rb") as f:
                                old_content = f.read()
                        if hashlib.sha256(content).hexdigest() != hashlib.sha256(old_content).hexdigest():
                            # Fichier modifié sur le serveur
                            with open(cache_path, "wb") as f:
                                f.write(content)
                            parsed_yaml = yaml.load(content.decode("utf-8", errors="ignore"),Loader=YamlLoader) or {}
                            updated_data[key] = parsed_yaml
                            if key == "tournoi":
                                tournoi_changed = True
                            if key == "fcvv":
                                fcvv_changed = True
                            print(f"[CONFIG] {filename} mis a jour avec succes.")
                        else:
                            print(f"[CONFIG] {filename} inchange.")
                    except Exception as e:
                        print(f"[CONFIG WARNING] Impossible de joindre Drive pour {filename} ({e})")
            finally:
                session.close()  # Libère les sockets Windows immédiatement

            # 3. Application ciblée des changements sur le thread UI
            def finalize(dt):
                try:
                    if fcvv_changed or tournoi_changed:
                        self.app_config.update(updated_data)
                        if self.app_config:
                            self.verify_and_clean_auths()
                        if fcvv_changed:
                            threading.Thread(target=self.download_news_images, daemon=True).start()
                            if not is_first_run: 
                                threading.Thread(target=self.cleanup_unused_images, daemon=True).start()    
                        if tournoi_changed and hasattr(self, "preload_latest_tournament"):
                            threading.Thread(target=self.preload_latest_tournament, daemon=True).start()
                        
                        # UNIQUEMENT si un fichier a changé, on met à jour l'UI
                        if hasattr(self, "_update_home_screen"):
                            Clock.schedule_once(self._update_home_screen, 0.1)
                    else:
                        print("[CONFIG] Aucun changement distant detecte. UI inchangee.")
                finally:
                    self.is_fetching_remote = False
            Clock.schedule_once(finalize, 0)

        except Exception as e:
            print(f"[CONFIG FATAL ERROR] {e}")
            self.is_fetching_remote = False

    def on_back_button(self, window, key, *args):
        if key == 27: 
            if self.root and getattr(self.root, 'menu_open', False):
                self.root.close_menu()
                return True
            if self.root and hasattr(self.root, 'sm') and self.root.sm.current != 'home':
                self.root.switch_screen('home')
                return True
        return False
        
    def preload_latest_tournament(self, target_url=None):
        """Telecharge le tournoi cible de maniere isolee."""
        import requests
        tournois = self.app_config.get("tournoi", {}).get("tournois", [])
        if not tournois and not target_url: return
        try:
            if target_url:
                file_id = target_url.split("id=")[-1].split("&")[0]
                nom_cible = "selectionne"
            else:
                valid_years = [int(t.get("annee")) for t in tournois if str(t.get("annee", "")).strip().isdigit()]
                if not valid_years: return
                latest_year_str = str(max(valid_years))
                noms_annee = sorted(list(set([str(t.get("nom")).strip() for t in tournois if str(t.get("annee")).strip() == latest_year_str])))
                if not noms_annee: return
                nom_cible = noms_annee[0]
                target = next((t for t in tournois if str(t.get("nom")).strip() == nom_cible and str(t.get("annee")).strip() == latest_year_str and t.get("type") == "save"), None)
                if not target: target = next((t for t in tournois if str(t.get("nom")).strip() == nom_cible and str(t.get("annee")).strip() == latest_year_str), None)
                if not target: return
                file_id = target.get("url", "").split("id=")[-1].split("&")[0]
            download_url = f"https://drive.google.com/uc?export=download&id={file_id}"
            print(f"[PRELOAD] Telechargement de {nom_cible}...")
            r = requests.get(download_url, timeout=15, verify=False)
            if r.status_code == 200:
                ext = "json" if r.content.strip().startswith(b"{") else "yaml"
                filename = f"tournoi_{file_id}.{ext}"
                local_path = os.path.join(self.user_data_dir, filename)
                with open(local_path, "wb") as f: f.write(r.content)
                print(f"[PRELOAD] Succes : {filename} sauvegarde.")
                if target_url: Clock.schedule_once(self._update_home_screen, 0)
            else:
                print(f"[PRELOAD] Echec telechargement, code: {r.status_code}")
        except Exception as e:
            print(f"[PRELOAD ERROR] : {e}")
    
    def refresh_ui_theme(self):
        if self.root:
            if hasattr(self.root, 'build_menu'):
                self.root.build_menu()
            if hasattr(self.root, 'sm') and hasattr(self.root, 'title_label'):
                current_screen = self.root.sm.current
                self.root.title_label.text = self._(current_screen)
    
    def get_current_user_name(self):
        """Récupère le nom du parent enregistré dans le fichier .ini"""
        if self.config.has_section('User'):
            return self.config.get('User', 'nom_parent', fallback='').strip()
        return ""
    
    def recuperer_role_fcm(self, categorie):
        """
        Récupère le rôle réel de l'utilisateur pour une catégorie.
        Retourne ATTENTE, PARENT, ADMIN ou EXCLU.
        """
        import requests
        from kivy.utils import platform
        try:
            nom = self.get_current_user_name()
            if not nom:
                print(f"[FCM ROLE] Aucun utilisateur pour {categorie}")
                return "EXCLU"
            url = "https://fcvv-api.onrender.com/users/role"
            params = {"nom": nom,"categorie": categorie}
            is_windows = (platform == 'win')
            response = requests.get(url,params=params,timeout=15, verify=not is_windows)
            if response.status_code != 200:
                print(
                    f"[FCM ROLE] API HTTP {response.status_code} "
                    f"pour {categorie}"
                )
                return "EXCLU"
            data = response.json()
            role = str(data.get("role", "EXCLU")).strip().upper()
            print(f"[FCM ROLE] {categorie} -> {role}")
            return role
    
        except Exception as e:
            print(
                f"[FCM ROLE ERROR] Impossible de recuperer "
                f"le role {categorie} : {e}"
            )
            return "EXCLU"
    
    def gerer_abonnements_fcm(self, nouvelles_categories, anciennes_categories=None):
        from kivy.clock import Clock
        # On délègue l'exécution à _execute_fcm_subscription
        # Le délai est conservé pour garantir que l'initialisation du manager est terminée
        Clock.schedule_once(lambda dt: self._execute_fcm_subscription(nouvelles_categories, anciennes_categories), 3.0)

    def _execute_fcm_subscription(self, nouvelles, anciennes=None):
        if getattr(self, 'notifier', None) is None:
            return
        from kivy.clock import Clock
        # On vérifie que le manager existe bien
        if not hasattr(self, 'notifier') or self.notifier is None:
            print("[FCM ERROR] NotificationManager non initialise.")
            return
        def do_fcm_work(*args):
            try:
                # 1. Lecture config sécurisée et récupération du nom d'utilisateur actuel
                if anciennes is None:
                    anciennes_str = self.config.get('User', 'authorized_list', fallback='')
                    anciennes_utilisees = [c.strip() for c in anciennes_str.split(',') if c.strip()]
                else:
                    anciennes_utilisees = anciennes
                current_user = self.get_current_user_name()
                # Si l'utilisateur a saisi "Pierre DUPONT" dans LoginScreen,
                # user_clean devient "pierre_dupont"
                user_clean = current_user.replace(" ", "_").lower() if current_user else ""
                print(f"[FCM DEBUG] Synchro : {nouvelles} | Anciennes : {anciennes_utilisees} | User: {user_clean}")
                # 2. Désabonnement (Topics généraux + Sous-topics d'exclusion)
                for cat in anciennes_utilisees:
                    if cat not in nouvelles:
                        print(f"[FCM] Desabonnement : {cat}")
                        self.notifier.unsubscribe_from_topic(cat)
                        if user_clean:
                            exclusion_topic = f"{cat}_exclure_{user_clean}"
                            print(f"[FCM] Desabonnement exclusion : {exclusion_topic}")
                            self.notifier.unsubscribe_from_topic(exclusion_topic)
                # 3. ABONNEMENT FORCÉ (Topics généraux + Sous-topics d'exclusion)
                for cat in nouvelles:
                    role = self.recuperer_role_fcm(cat)
                    if role in ("PARENT", "ADMIN"):
                        print(
                            f"[FCM] {cat} -> {role} : "
                            f"abonnement au topic"
                        )
                        self.notifier.subscribe_to_topic(cat)
                    else:
                        print(
                            f"[FCM] {cat} -> {role} : "
                            f"PAS d'abonnement au topic"
                        )
                        # Sécurité : si le téléphone était déjà abonné,
                        # on le retire.
                        self.notifier.unsubscribe_from_topic(cat)
                    # ==================================================
                    # SYSTEME D'EXCLUSION : ON NE TOUCHE PAS A CETTE PARTIE
                    # ==================================================
                    if user_clean:
                        exclusion_topic = f"{cat}_exclure_{user_clean}"
                        self.notifier.subscribe_to_topic(exclusion_topic)
                # 4. Global
                self.notifier.subscribe_to_topic("TournoiVercel")
                self.notifier.subscribe_to_topic("Generale")
                print("[FCM] Abonnement force : TournoiVercel + Generale")
            except Exception as e:
                print(f"[FCM ERROR] Erreur lors de la synchro FCM : {e}")
        # On déclenche sur le thread principal
        Clock.schedule_once(do_fcm_work, 0.5)
    
    def warmup_server(self):
        """Reveille le serveur API Render en arriere-plan."""
        import requests
        from kivy.utils import platform  # Garantit l'import du composant Kivy
        url = "https://fcvv-api.onrender.com/" 
        try:
            print("[WARMUP] Ping de reveil envoye au serveur...")
            # Kivy définit 'platform' comme une chaîne ("win", "android", "ios", etc.)
            is_windows = (platform == 'win')
            response = requests.get(url, timeout=35, verify=not is_windows)
            if response.status_code == 200:
                print("[WARMUP] Serveur Render eveille et pret !")
            else:
                print(f"[WARMUP] Reponse serveur avec statut : {response.status_code}")
        except Exception as e:
            print(f"[WARMUP] Attente de demarrage ou indisponibilite : {e}")

if __name__ == "__main__":
    MyApp().run()
