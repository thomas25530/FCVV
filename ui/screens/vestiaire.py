# -*- coding: utf-8 -*-
from datetime import datetime
import hashlib
import json
import logging
import os
import configparser
from kivy.utils import platform
import sys
import threading
import webbrowser
from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.text import Label as CoreLabel
from kivy.core.window import Window
from kivy.graphics import Color, Rectangle, RoundedRectangle, Ellipse
from kivy.uix.image import AsyncImage
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.checkbox import CheckBox
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner, SpinnerOption
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import escape_markup
from kivy.uix.image import Image
from kivy.core.window import Window
import requests
import yaml
from kivy.uix.modalview import ModalView

from core.calendrier_view import EventCard
from core.event_manager import EventManager

def get_user_font_size():
    app = App.get_running_app()
    return (
        app.config.getint('User', 'font_size_factor', fallback=18)
        if hasattr(app, 'config')
        else 18
    )

class StatChampSaisie(BoxLayout):
    """Ligne de saisie avec label et champ numérique pour la modale d'édition."""
    def __init__(self, titre, valeur_initiale=0, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.size_hint_y = None
        self.height = dp(36)
        self.spacing = dp(8)
        lbl = Label(text=titre,font_size="13sp",bold=True,color=(0.2, 0.2, 0.2, 1),halign="left",valign="middle",size_hint_x=0.65)
        lbl.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        self.input = TextInput(text=str(valeur_initiale),input_filter="int",multiline=False,font_size="14sp",size_hint_x=0.35,halign="center")
        self.add_widget(lbl)
        self.add_widget(self.input)

    def get_value(self):
        val = self.input.text.strip()
        return int(val) if val.isdigit() else 0

class ModifierStatsPopup(ModalView):
    """Popup de modification des performances sportives d'un joueur."""
    def __init__(self, joueur, callback_sauvegarde=None, **kwargs):
        super().__init__(**kwargs)
        self.joueur = joueur or {}
        self.callback_sauvegarde = callback_sauvegarde
        self.size_hint = (0.85, None)
        self.auto_dismiss = True
        content = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10), size_hint_y=None)
        content.bind(minimum_height=content.setter('height'))
        with content.canvas.before:
            Color(1, 1, 1, 1)
            self.bg_rect = RoundedRectangle(pos=content.pos, size=content.size, radius=[dp(10)])
        content.bind(pos=self._update_bg, size=self._update_bg)
        # Titre
        nom_j = str(self.joueur.get("nom", "Joueur")).upper()
        lbl_title = Label(text=f"[b]ÉDITION : {nom_j}[/b]",markup=True,font_size="16sp",color=(30 / 255, 58 / 255, 138 / 255, 1),size_hint_y=None,height=dp(26),halign="center")
        lbl_title.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        content.add_widget(lbl_title)
        # Champs de saisie
        self.field_buts = StatChampSaisie("Buts", self.joueur.get("buts", 0))
        self.field_passes = StatChampSaisie("Passes décisives", self.joueur.get("passes_decisives", 0))
        self.field_titu = StatChampSaisie("Titularisations", self.joueur.get("titularisations", 0))
        self.field_min = StatChampSaisie("Minutes jouées", self.joueur.get("minutes_jouees", 0))
        self.field_cj = StatChampSaisie("Cartons jaunes", self.joueur.get("cartons_jaunes", 0))
        self.field_cr = StatChampSaisie("Cartons rouges", self.joueur.get("cartons_rouges", 0))
        self.field_lavage = StatChampSaisie("Lavage maillot",self.joueur.get("lavage_maillot", 0))
        self.field_collation = StatChampSaisie("Collation",self.joueur.get("collation", 0))
        content.add_widget(self.field_buts)
        content.add_widget(self.field_passes)
        content.add_widget(self.field_titu)
        content.add_widget(self.field_min)
        content.add_widget(self.field_cj)
        content.add_widget(self.field_cr)
        content.add_widget(self.field_lavage)
        content.add_widget(self.field_collation)
        # Boutons de validation / annulation
        box_btn = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(40))
        btn_cancel = Button(text="ANNULER",background_normal="",background_color=(0.6, 0.6, 0.6, 1),color=(1, 1, 1, 1),bold=True)
        btn_cancel.bind(on_release=self.dismiss)
        btn_save = Button(text="ENREGISTRER",background_normal="",background_color=(34 / 255, 197 / 255, 94 / 255, 1),color=(1, 1, 1, 1),bold=True)
        btn_save.bind(on_release=self.sauvegarder)
        box_btn.add_widget(btn_cancel)
        box_btn.add_widget(btn_save)
        content.add_widget(box_btn)
        self.add_widget(content)
        content.bind(height=lambda inst, val: setattr(self, 'height', val))

    def _update_bg(self, instance, value):
        self.bg_rect.pos = instance.pos
        self.bg_rect.size = instance.size

    def sauvegarder(self, instance):
        payload = {
            "joueur_id": self.joueur.get("id") or self.joueur.get("nom", "").strip().replace(" ", "_").lower(),
            "buts": self.field_buts.get_value(),
            "passes_decisives": self.field_passes.get_value(),
            "titularisations": self.field_titu.get_value(),
            "minutes_jouees": self.field_min.get_value(),
            "cartons_jaunes": self.field_cj.get_value(),
            "cartons_rouges": self.field_cr.get_value(),
            "lavage_maillot": self.field_lavage.get_value(),
            "collation": self.field_collation.get_value()
        }
        # Mise à jour locale du dictionnaire joueur
        self.joueur.update(payload)
        # Appel du callback parent pour synchronisation API
        if self.callback_sauvegarde:
            self.callback_sauvegarde(self.joueur, payload)
        self.dismiss()

class StatBoxBlue(BoxLayout):
    """Rectangle bleu foncé avec texte blanc."""
    def __init__(self, titre, valeur, **kwargs):
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.padding = [dp(6), dp(6)]
        self.spacing = dp(2)
        self.size_hint_y = None
        self.height = dp(60)
        with self.canvas.before:
            Color(30 / 255, 58 / 255, 138 / 255, 1)
            self.rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(8)])
        self.bind(pos=self._update_rect, size=self._update_rect)
        self.lbl_val = Label(text=str(valeur),font_size="18sp",bold=True,color=(1, 1, 1, 1),halign="center",valign="middle")
        lbl_titre = Label(text=str(titre).upper(),font_size="11sp",bold=True,color=(1, 1, 1, 0.9),halign="center",valign="middle")
        self.lbl_val.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        lbl_titre.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        self.add_widget(self.lbl_val)
        self.add_widget(lbl_titre)

    def update_valeur(self, nouvelle_valeur):
        self.lbl_val.text = str(nouvelle_valeur)

    def _update_rect(self, instance, value):
        self.rect.pos = instance.pos
        self.rect.size = instance.size

class JoueurStatsPopup(ModalView):
    """ModalView de consultation des statistiques avec option d'édition."""
    def __init__(self, joueur, app_reference=None, **kwargs):
        super().__init__(**kwargs)
        self.joueur = joueur or {}
        self.app_reference = app_reference
        self.size_hint = (0.9, None)
        self.auto_dismiss = True
        content = BoxLayout(orientation="vertical", padding=dp(16), spacing=dp(12), size_hint_y=None)
        content.bind(minimum_height=content.setter('height'))
        with content.canvas.before:
            Color(1, 1, 1, 1)
            self.bg_rect = RoundedRectangle(pos=content.pos, size=content.size, radius=[dp(12)])
        content.bind(pos=self._update_bg, size=self._update_bg)
        # EN-TÊTE
        header = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(2))
        header.bind(minimum_height=header.setter('height'))
        nom_joueur = str(self.joueur.get("nom", "Joueur Inconnu")).upper()
        rang = self.joueur.get("rang", "-")
        equipe = self.joueur.get("equipe", "Équipe Principale")
        lbl_nom = Label(text=f"[b]{nom_joueur}[/b]",markup=True,font_size="22sp",color=(0, 0, 0, 1),size_hint_y=None,height=dp(28),halign="left")
        lbl_nom.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        lbl_sub = Label(text=f"Rang #{rang}  |  {equipe}",font_size="15sp",bold=True,color=(0, 0, 0, 0.75),size_hint_y=None,height=dp(20),halign="left")
        lbl_sub.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        header.add_widget(lbl_nom)
        header.add_widget(lbl_sub)
        content.add_widget(header)
        # GRILLE DE STATS PERFORMANCES
        self.grid_stats = GridLayout(cols=2, spacing=dp(8), size_hint_y=None)
        self.grid_stats.bind(minimum_height=self.grid_stats.setter('height'))
        self.box_buts = StatBoxBlue("Buts", self.joueur.get("buts", 0))
        self.box_passes = StatBoxBlue("Passes Decisives", self.joueur.get("passes_decisives", 0))
        self.box_titu = StatBoxBlue("Titularisations", self.joueur.get("titularisations", 0))
        self.box_min = StatBoxBlue("Minutes Jouees", f"{self.joueur.get('minutes_jouees', 0)}'")
        self.box_cj = StatBoxBlue("Cartons Jaunes", self.joueur.get("cartons_jaunes", 0))
        self.box_cr = StatBoxBlue("Cartons Rouges", self.joueur.get("cartons_rouges", 0))
        self.box_lavage = StatBoxBlue("Lavage Maillot",self.joueur.get("lavage_maillot", 0))
        self.box_collation = StatBoxBlue("Collation",self.joueur.get("collation", 0))
        self.grid_stats.add_widget(self.box_buts)
        self.grid_stats.add_widget(self.box_passes)
        self.grid_stats.add_widget(self.box_titu)
        self.grid_stats.add_widget(self.box_min)
        self.grid_stats.add_widget(self.box_cj)
        self.grid_stats.add_widget(self.box_cr)
        self.grid_stats.add_widget(self.box_lavage)
        self.grid_stats.add_widget(self.box_collation)
        
        
        content.add_widget(self.grid_stats)
        # BLOC ASSIDUITÉ
        box_assiduite = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(4), size_hint_y=None)
        box_assiduite.bind(minimum_height=box_assiduite.setter('height'))

        with box_assiduite.canvas.before:
            Color(30 / 255, 58 / 255, 138 / 255, 1)
            self.rect_ass = RoundedRectangle(pos=box_assiduite.pos, size=box_assiduite.size, radius=[dp(8)])
        box_assiduite.bind(pos=self._update_ass_rect, size=self._update_ass_rect)
        e_pres = self.joueur.get("entrainements", 0)
        e_tot = self.joueur.get("entrainements_total", 0)
        pct_e = int((e_pres / e_tot * 100)) if e_tot > 0 else 0
        m_pres = self.joueur.get("matchs", 0)
        m_tot = self.joueur.get("matchs_total_equipe", self.joueur.get("matchs_total", 0))
        pct_m = int((m_pres / m_tot * 100)) if m_tot > 0 else 0
        taux_global = int(self.joueur.get("taux_assiduite", 0) * 100)
        lbl_ass_title = Label(text=f"[b]ASSIDUITE GLOBALE : {taux_global}%[/b]",markup=True,font_size="14sp",color=(1, 1, 1, 1),size_hint_y=None,height=dp(20),halign="left")
        lbl_ass_title.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        lbl_entr = Label(text=f"Entraînements : {e_pres} / {e_tot} ({pct_e}%)",font_size="13sp",bold=True,color=(1, 1, 1, 1),size_hint_y=None,height=dp(18),halign="left")
        lbl_entr.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        lbl_match = Label(text=f"Matchs Convoqués/Joués : {m_pres} / {m_tot} ({pct_m}%)",font_size="13sp",bold=True,color=(1, 1, 1, 1),size_hint_y=None,height=dp(18),halign="left")
        lbl_match.bind(size=lambda l, sz: setattr(l, "text_size", sz))
        box_assiduite.add_widget(lbl_ass_title)
        box_assiduite.add_widget(lbl_entr)
        box_assiduite.add_widget(lbl_match)
        content.add_widget(box_assiduite)
        # BARRE D'ACTIONS : BOUTON MODIFIER & BOUTON FERMER
        box_actions = BoxLayout(orientation="horizontal", spacing=dp(8), size_hint_y=None, height=dp(42))
        btn_edit = Button(text="MODIFIER PERFS",size_hint_x=0.5,background_normal="",background_color=(234 / 255, 88 / 255, 12 / 255, 1),color=(1, 1, 1, 1),bold=True,font_size="13sp")
        btn_edit.bind(on_release=self.ouvrir_modification)
        btn_close = Button(text="FERMER",size_hint_x=0.5,background_normal="",background_color=(30 / 255, 58 / 255, 138 / 255, 1),color=(1, 1, 1, 1),bold=True,font_size="13sp")
        btn_close.bind(on_release=self.dismiss)
        box_actions.add_widget(btn_edit)
        box_actions.add_widget(btn_close)
        content.add_widget(box_actions)
        self.add_widget(content)
        content.bind(height=lambda inst, val: setattr(self, 'height', val))

    def ouvrir_modification(self, instance):
        edit_popup = ModifierStatsPopup(joueur=self.joueur, callback_sauvegarde=self.rafraichir_affichage)
        edit_popup.open()

    def rafraichir_affichage(self, dictionnaire_joueur, payload):
        """Met à jour l'affichage local et sauvegarde les performances via VestiaireScreen."""
        self.joueur.update(payload)
        self.box_buts.update_valeur(payload["buts"])
        self.box_passes.update_valeur(payload["passes_decisives"])
        self.box_titu.update_valeur(payload["titularisations"])
        self.box_min.update_valeur(f"{payload['minutes_jouees']}'")
        self.box_cj.update_valeur(payload["cartons_jaunes"])
        self.box_cr.update_valeur(payload["cartons_rouges"])
        self.box_lavage.update_valeur(payload["lavage_maillot"])
        self.box_collation.update_valeur(payload["collation"])
        
        if not self.app_reference:
            print(
                "[PERF API ERROR] "
                "VestiaireScreen introuvable."
            )
            return
        if not hasattr(self.app_reference,"envoyer_update_performance"):
            print(
                "[PERF API ERROR] "
                "envoyer_update_performance() "
                "introuvable sur VestiaireScreen."
            )
            return
        categorie = str(self.joueur.get("equipe", "")).strip()
        if not categorie:
            print(
                "[PERF API ERROR] "
                "equipe/categorie absente pour le joueur."
            )
            return
        print(
            f"[PERF API] Sauvegarde des performances "
            f"| joueur={self.joueur.get('nom', '')} "
            f"| categorie={categorie} "
            f"| payload={payload}"
        )
        self.app_reference.envoyer_update_performance(categorie=categorie,payload=dict(payload))

    def _update_bg(self, instance, value):
        self.bg_rect.pos = instance.pos
        self.bg_rect.size = instance.size

    def _update_ass_rect(self, instance, value):
        self.rect_ass.pos = instance.pos
        self.rect_ass.size = instance.size

class StatsTableRow(BoxLayout):
    def __init__(self, joueur=None, fs=13, header=False, **kwargs):
        super().__init__(**kwargs)
        self.joueur = joueur or {}
        self.header = header
        self.orientation = "horizontal"
        self.size_hint = (1, None)
        self.height = dp(44 if header else 40)
        # RANG | JOUEUR | ENTR. | MATCHS | TOTAL
        self.col_weights = [0.10, 0.30, 0.20, 0.20, 0.20]
        with self.canvas.before:
            if header:
                Color(30 / 255, 58 / 255, 138 / 255, 1)  # Bleu FCVV foncé
            else:
                Color(45 / 255, 85 / 255, 180 / 255, 0.35)  # Bleu intermédiaire
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(3)])
        self.bind(pos=self._update_rect, size=self._update_rect)

        if header:
            values = ["#", "JOUEUR", "ENTR.", "MATCH", "TOTAL"]
        else:
            rang = self.joueur.get("rang", "")
            entr = self.joueur.get("entrainements", 0)
            entr_t = self.joueur.get("entrainements_total", 0)
            mat = self.joueur.get("matchs", 0)
            mat_t = self.joueur.get("matchs_total_equipe", self.joueur.get("matchs_total", 0))
            tot = self.joueur.get("total_present", 0)
            tot_t = self.joueur.get("total_evenements", 0)
            values = [str(rang),str(self.joueur.get("nom", "")),f"{entr}/{entr_t}",f"{mat}/{mat_t}",f"{tot}/{tot_t}"]

        for i, value in enumerate(values):
            lbl = Label(
                text=value,
                font_size=f"{fs}sp",
                bold=header,
                size_hint=(self.col_weights[i], 1),
                color=(1, 1, 1, 1),
                halign="center" if i != 1 else "left",
                valign="middle",
                shorten=(i == 1),
                shorten_from="right",
                padding=(dp(4), 0)
            )
            lbl.bind(size=lambda l, sz: setattr(l, "text_size", sz))
            self.add_widget(lbl)

    def _update_rect(self, instance, value):
        self.bg_rect.pos = instance.pos
        self.bg_rect.size = instance.size

    def on_touch_down(self, touch):
        """Ouvre le popup des statistiques lors du clic."""
        if self.collide_point(*touch.pos):
            if self.header or not self.joueur:
                return super().on_touch_down(touch)
            # Récupération de l'écran VestiaireScreen
            vestiaire_screen = self.parent
            while vestiaire_screen is not None:
                if isinstance(vestiaire_screen, VestiaireScreen):
                    break
                vestiaire_screen = getattr(vestiaire_screen, "parent", None)
            popup = JoueurStatsPopup(joueur=self.joueur,app_reference=vestiaire_screen)
            popup.open()
            return True
        return super().on_touch_down(touch)

# ==============================================================================
# BUBBLE & CHAT VIEW
# ==============================================================================
class MessageBubble(BoxLayout):
    def __init__(self,msg_data,is_me,show_author=True,est_admin=False,can_delete=False,on_delete=None,font_size=15,**kwargs,):
        self.on_reply = kwargs.pop("on_reply", None)
        super().__init__(orientation="vertical",size_hint_y=None,padding=[dp(10) if is_me else dp(60),0,dp(60) if is_me else dp(10),0,],**kwargs,)
        self.msg_data = msg_data
        self.can_delete = can_delete
        self.bind(minimum_height=self.setter("height"))
        # Couleurs selon le rôle
        if est_admin:
            bg = (0.8, 0.5, 0, 1)
            name_c = (1, 1, 1, 1)
        elif is_me:
            bg = (0.1, 0.55, 1, 1)
            name_c = (0.85, 0.93, 1, 1)
        else:
            bg = (0.22, 0.22, 0.22, 1)
            name_c = (1, 0.85, 0.4, 1)
        self.bubble = BoxLayout(orientation="vertical",spacing=dp(4),padding=[dp(12), dp(8)],size_hint=(None, None),)
        # Fond arrondi
        with self.bubble.canvas.before:
            Color(*bg)
            self.bubble.rect = RoundedRectangle(pos=self.bubble.pos, size=self.bubble.size, radius=[dp(16)])
        self.bubble.bind(pos=lambda _, v: setattr(self.bubble.rect, "pos", v),size=lambda _, v: setattr(self.bubble.rect, "size", v),)
        reply = msg_data.get("reply_to")
        if reply:
            reply_text = reply.get("contenu", "")
            if len(reply_text) > 60:
                reply_text = reply_text[:60] + "..."
            quote = Label(
                text=f"[b]{reply.get('auteur', '')}[/b]\n{reply_text}",
                markup=True,
                size_hint=(None, None),
                color=(0.8, 0.8, 0.8, 1),
                font_size=f"{max(8, font_size - 4)}sp",
                text_size=(Window.width * 0.55, None),
                halign="left",
                valign="middle"
            )
            quote.texture_update()
            quote.size = (quote.texture_size[0] + dp(10),quote.texture_size[1] + dp(10))
            self.bubble.add_widget(quote)
        # Auteur & Contenu
        if show_author:
            auth_text = f"[b]{'[!] ' if est_admin else ''}{escape_markup(msg_data.get('auteur', ''))}[/b]"
            self.author = Label(text=auth_text,markup=True,color=name_c,font_size=f"{max(10, font_size - 3)}sp",size_hint=(None, None),)
            self.bubble.add_widget(self.author)

        self.content = Label(text=msg_data.get("contenu", ""),markup=True,font_size=f"{max(10, font_size - 2)}sp",size_hint=(None, None),halign="left",valign="top",text_size=(Window.width * 0.7 - dp(40), None),)
        self.bubble.add_widget(self.content)
        
        # Datetime parsing
        ts_str = ""
        if ts_raw := msg_data.get("timestamp"):
            try:
                ts_str = (
                    datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
                    .astimezone()
                    .strftime("%H:%M")
                )
            except Exception as e:
                print(f"Erreur de parsing date: {e}")
        # Ligne basse (Timestamp & Suppression)
        bottom_row = BoxLayout(orientation="horizontal",size_hint=(1, None),height=dp(24),spacing=dp(8),)
        self.timestamp = Label(text=(f"[color={'FFFFFF' if is_me or est_admin else 'AAAAAA'}]{ts_str}[/color]"),markup=True,size_hint_x=1,halign="right",valign="middle",)
        self.timestamp.bind(size=lambda inst, v: setattr(inst, "text_size", v))
        bottom_row.add_widget(self.timestamp)
        self.bubble.add_widget(bottom_row)
        Clock.schedule_once(self.finalize_layout, 0)
        self.add_widget(self.bubble)
        self._long_press_event = None
        self.bubble.bind(on_touch_down=self._on_touch_down,on_touch_up=self._on_touch_up)
        self.on_delete = on_delete
    
    # =============================================================
    # MEME FONCTION QUE WHATSAPP - COPIER SUPPRIMER REPONDRE
    # =============================================================
    def _on_touch_down(self, widget, touch):
        if self.bubble.collide_point(*touch.pos):
            self._long_press_event = Clock.schedule_once(
                lambda dt: self.show_context_menu(),
                0.6
            )
        return False
    
    def _on_touch_up(self, widget, touch):
        if self._long_press_event:
            self._long_press_event.cancel()
            self._long_press_event = None
        return False
    
    def show_context_menu(self):
        content = BoxLayout(orientation="vertical",spacing=dp(10),padding=dp(10) )
        btn_copy = Button(text="Copier",size_hint_y=None, height=dp(50))
        btn_cancel = Button(text="Annuler",size_hint_y=None,height=dp(50) )
        btn_reply = Button(text="Répondre",size_hint_y=None,height=dp(50))
        content.add_widget(btn_copy)
        content.add_widget(btn_reply)
        if self.can_delete:
            btn_delete = Button(text="Supprimer",size_hint_y=None,height=dp(50))
            content.add_widget(btn_delete)
        content.add_widget(btn_cancel)
        popup_height = dp(240) if self.can_delete else dp(190)
        popup = Popup( title="Message",content=content,size_hint=(0.8, None),height=popup_height)
        btn_copy.bind(on_release=lambda *_: self.copy_message(popup) )
        btn_cancel.bind(on_release=popup.dismiss)
        btn_reply.bind(on_release=lambda *_: self.reply_message(popup))
        if self.can_delete:
            btn_delete.bind(on_release=lambda *_: self.delete_current_message(popup))
        popup.open()
    
    def copy_message(self, popup):
        texte = self.msg_data.get("contenu", "")
        Clipboard.copy(texte)
        popup.dismiss()
        print("Message copie")
    
    def reply_message(self, popup):
        popup.dismiss()
        if self.on_reply:
            self.on_reply(self.msg_data)
    
    def delete_current_message(self, popup):
        popup.dismiss()
        msg_id = self.msg_data.get("id") or self.msg_data.get("_id")
        if self.on_delete and msg_id:
            self.on_delete(msg_id)
    # =============================================================
    # DIMENSIONS
    # =============================================================
    def finalize_layout(self, *args):
        self.content.text_size = (self.content.text_size[0], None)
        self.content.size = self.content.texture_size
        self.timestamp.size = self.timestamp.texture_size
        has_author = hasattr(self, "author")
        if has_author:
            self.author.size = self.author.texture_size
        h_auth = self.author.height if has_author else 0
        min_bottom_w = self.timestamp.width + (dp(32) if self.can_delete else 0)
        max_w = max(self.content.width,min_bottom_w,self.author.width if has_author else 0,)
        bottom_row_height = dp(24)
        self.bubble.size = (max_w + dp(40),self.content.height + h_auth + bottom_row_height + dp(25),)
        
class EchangeBubble(BoxLayout):
    def __init__(self, msg_data, is_me, show_author=True, est_admin=False, can_delete=False, on_delete=None, font_size=15, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, padding=[dp(10) if is_me else dp(60), 0, dp(60) if is_me else dp(10), 0], **kwargs)
        self.msg_data = msg_data
        self.can_delete = can_delete
        self.bind(minimum_height=self.setter("height"))

        # Correction des couleurs selon le rôle (séparation propre pour éviter le tuple imbriqué)
        if est_admin:
            bg = (0.8, 0.5, 0, 1)
            name_c = (1, 1, 1, 1)
        elif is_me:
            bg = (0.1, 0.55, 1, 1)
            name_c = (0.85, 0.93, 1, 1)
        else:
            bg = (0.22, 0.22, 0.22, 1)
            name_c = (1, 0.85, 0.4, 1)

        self.bubble = BoxLayout(orientation="vertical", spacing=dp(4), padding=[dp(12), dp(8)], size_hint=(None, None))
        
        # Fond arrondi
        with self.bubble.canvas.before:
            Color(*bg)
            self.bubble.rect = RoundedRectangle(pos=self.bubble.pos, size=self.bubble.size, radius=[dp(16)])
        self.bubble.bind(pos=lambda _, v: setattr(self.bubble.rect, "pos", v), size=lambda _, v: setattr(self.bubble.rect, "size", v))

        # Auteur & Contenu
        if show_author:
            auth_text = f"[b]{'[!] ' if est_admin else ''}{escape_markup(msg_data.get('auteur', ''))}[/b]"
            self.author = Label(text=auth_text, markup=True, color=name_c, font_size=f"{max(10, font_size - 3)}sp", size_hint=(None, None))
            self.bubble.add_widget(self.author)

        self.content = Label(text=msg_data.get("contenu", ""), markup=True, font_size=f"{max(10, font_size - 2)}sp", size_hint=(None, None), halign="left", valign="top", text_size=(Window.width * 0.7 - dp(40), None))
        self.bubble.add_widget(self.content)

        # Datetime parsing
        ts_str = ""
        if ts_raw := msg_data.get("timestamp"):
            try:
                ts_str = datetime.fromisoformat(ts_raw.replace("Z", "+00:00")).astimezone().strftime("%H:%M")
            except Exception as e:
                print(f"Erreur de parsing date: {e}")

        # Ligne basse (Timestamp & Suppression) propre et alignée
        bottom_row = BoxLayout(orientation="horizontal", size_hint=(1, None), height=dp(24), spacing=dp(8))
        self.timestamp = Label(text=f"[color={'FFFFFF' if is_me or est_admin else 'AAAAAA'}]{ts_str}[/color]", markup=True, size_hint_x=1, halign="right", valign="middle")
        self.timestamp.bind(size=lambda inst, v: setattr(inst, "text_size", v))
        bottom_row.add_widget(self.timestamp)

        if can_delete:
            del_btn = Button(text="×", size_hint=(None, None), size=(dp(24), dp(24)), font_size=f"{max(12, font_size - 2)}sp", background_normal="", background_color=(0, 0, 0, 0))
            with del_btn.canvas.before:
                Color(0, 0, 0, 0.3)
                del_btn.circle = Ellipse(pos=del_btn.pos, size=del_btn.size)
            
            del_btn.bind(pos=lambda inst, v: setattr(inst.circle, "pos", v), size=lambda inst, v: setattr(inst.circle, "size", v))
            if on_delete:
                del_btn.bind(on_release=lambda *_: on_delete(msg_data.get("id")))
            bottom_row.add_widget(del_btn)
        self.bubble.add_widget(bottom_row)
        Clock.schedule_once(self.finalize_layout, 0)
        self.add_widget(self.bubble)
    # =============================================================
    # DIMENSIONS
    # =============================================================
    def finalize_layout(self, *args):
        self.content.text_size = (self.content.text_size[0], None)
        self.content.size = self.content.texture_size
        self.timestamp.size = self.timestamp.texture_size
        has_author = hasattr(self, "author")
        if has_author:
            self.author.size = self.author.texture_size
        h_auth = self.author.height if has_author else 0
        min_bottom_w = self.timestamp.width + (dp(32) if hasattr(self, 'can_delete' ) and self.can_delete else 0)
        max_w = max(self.content.width, min_bottom_w, self.author.width if has_author else 0)
        bottom_row_height = dp(24)
        self.bubble.size = (max_w + dp(40), self.content.height + h_auth + bottom_row_height + dp(25))

class ChatView(BoxLayout):
    def __init__(self, categorie, screen_instance=None, **kwargs):
        # On augmente le padding du bas à dp(80) pour surélever largement le tout au-dessus des boutons système Android
        if "padding" not in kwargs:
            kwargs["padding"] = [0, 0, 0, dp(80)]
        else:
            p = kwargs["padding"]
            kwargs["padding"] = [p[0], p[1], p[2], dp(80) if len(p) > 3 else dp(80)]
            
        super().__init__(orientation="vertical", spacing=dp(5), **kwargs)
        self.categorie, self.cached_messages, self.limit = categorie, [], 25
        self.last_hash = None
        self.opacity = 0
        cat_data = {}
        if screen_instance:
            cat_data = getattr(screen_instance, "_cache_data", {}).get(self.categorie, {})
        app = App.get_running_app()
        self.is_admin_only = cat_data.get("chat_admin_only", False)
        self.user_role = (
            app.get_role_for_cat(self.categorie)
            if hasattr(app, "get_role_for_cat")
            else "PARENT"
        )
        self.scroll = ScrollView(bar_width=0, do_scroll_x=False)
        self.msg_container = BoxLayout(orientation="vertical", size_hint_y=None)
        self.msg_container.bind(minimum_height=self.msg_container.setter("height"))
        fs = (
            app.config.getint("User", "font_size_factor", fallback=18)
            if hasattr(app, "config")
            else 18
        )
        self.empty_label = Label(text="Aucun message pour le moment.\nSoyez le premier à écrire !",halign="center",valign="middle",color=(0.7, 0.7, 0.7, 1),size_hint_y=None,height=0,font_size=f"{fs + 4}sp",)
        self.empty_label.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))
        self.msg_container.add_widget(self.empty_label)
        self.scroll.add_widget(self.msg_container)
        self.add_widget(self.scroll)
        if not self.is_admin_only or self.user_role == "ADMIN":
            # On garde l'input_box à sa taille normale d'origine avec un espacement ajusté
            self.input_box = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10), padding=dp(5))
            self.reply_label = Label(text="",markup=True,size_hint_y=None,height=0,halign="left",valign="middle")
            self.reply_label.bind(size=lambda inst, val: setattr(inst, "text_size", val))
            self.add_widget(self.reply_label)
            self.input_field = TextInput(hint_text="Message...",multiline=True,size_hint_y=None,height=dp(40),font_size=f"{fs + 2}sp",padding=[dp(10), dp(8)],)

            def ajuster_hauteur(instance, min_height):
                nouvelle_hauteur = max(dp(40), min(min_height, dp(220)))
                instance.height = nouvelle_hauteur
                # On ajuste la boîte pour laisser de la marge en bas
                self.input_box.height = nouvelle_hauteur + dp(10)

            self.input_field.bind(minimum_height=ajuster_hauteur)
            send_btn = Button(text="Envoyer",size_hint_x=0.25,font_size=f"{fs}sp",bold=True,)
            send_btn.bind(on_release=self.send_message)
            self.input_box.add_widget(self.input_field)
            self.input_box.add_widget(send_btn)
            self.add_widget(self.input_box)
        else:
            self.add_widget(
                Label(
                    text=(
                        "[color=888888]Chat en mode lecture seule (Staff"
                        " uniquement)[/color]"
                    ),
                    markup=True,
                    size_hint_y=None,
                    height=dp(50),
                )
            )

        # 1. Chargement immédiat du cache local (silencieux et instantané)
        self.load_cache()
        # 2. Appel Firebase / API en arrière-plan
        self.fetch_messages()
        self.refresh_event = Clock.schedule_interval(self.fetch_messages, 5)
        self.reply_to = None

    def reply_to_message(self, msg):
        if not hasattr(self, "reply_label"):
            return
        self.reply_to = {
            "auteur": msg.get("auteur"),
            "contenu": msg.get("contenu")
        }
        auteur = msg.get("auteur", "")
        contenu = msg.get("contenu", "")
        if len(contenu) > 50:
            contenu = contenu[:50] + "..."
        self.reply_label.text = (f"[b]Réponse à {auteur}[/b]\n{contenu}")
        self.reply_label.height = dp(50)
        self.input_field.focus = True

    def scroll_smart_position(self, *args):
        self.msg_container.canvas.ask_update()

        def _adjust_scroll(dt):
            content_height = self.msg_container.height
            viewport_height = self.scroll.height

            if content_height <= viewport_height:
                self.scroll.scroll_y = 1
            else:
                self.scroll.scroll_y = 0

        Clock.schedule_once(_adjust_scroll, 0.05)
        Clock.schedule_once(_adjust_scroll, 0.15)

    def render_messages(self, scroll_trigger=True):
        self.msg_container.clear_widgets()

        if not self.cached_messages:
            self.empty_label.height = dp(200)
            self.empty_label.opacity = 1
            self.msg_container.add_widget(self.empty_label)
        else:
            self.empty_label.height = 0
            self.empty_label.opacity = 0
            self.msg_container.add_widget(self.empty_label)

        app = App.get_running_app()
        mon_nom = (
            app.config.get("User", "nom_parent", fallback="Inconnu")
            if hasattr(app, "config")
            else "Inconnu"
        )
        fs = (
            app.config.getint("User", "font_size_factor", fallback=15)
            if hasattr(app, "config")
            else 15
        )

        if len(self.cached_messages) > self.limit:
            btn = Button(
                text="Charger plus...", size_hint_y=None, height=dp(40)
            )
            btn.bind(
                on_release=lambda x: self._load_more_and_preserve_scroll()
            )
            self.msg_container.add_widget(btn)

        last_author = None
        last_date = None

        for msg in self.cached_messages[-self.limit :]:
            try:
                msg_ts = msg.get("timestamp", "")
                dt = datetime.fromisoformat(
                    msg_ts.replace("Z", "+00:00")
                ).astimezone()
                current_date = dt.strftime("%d/%m/%Y")
            except Exception:
                current_date = None

            if current_date and current_date != last_date:
                sep = Label(
                    text=f"[b]{current_date}[/b]",
                    markup=True,
                    size_hint_y=None,
                    height=dp(40),
                    color=(0.7, 0.7, 0.7, 1),
                )
                self.msg_container.add_widget(sep)
                last_date = current_date

            auteur = msg.get("auteur", "")
            est_moi = auteur.strip().lower() == mon_nom.strip().lower()
            est_admin = msg.get("role") == "ADMIN"
            can_delete = est_moi

            self.msg_container.add_widget(
                MessageBubble(
                    msg_data=msg,
                    is_me=est_moi,
                    show_author=(auteur != last_author),
                    est_admin=est_admin,
                    can_delete=can_delete,
                    on_delete=self.delete_message,
                    on_reply=self.reply_to_message,
                    font_size=fs,
                )
            )
            last_author = auteur

        self.msg_container.do_layout()

        if scroll_trigger:
            self.scroll_smart_position()

        if self.opacity == 0:
            Clock.schedule_once(lambda dt: setattr(self, "opacity", 1), 0.1)

    def _load_more_and_preserve_scroll(self):
        old_scroll = self.scroll.scroll_y
        self.limit += 25
        self.render_messages(scroll_trigger=False)
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", old_scroll), 0.1)

    def fetch_messages(self, *args):
        threading.Thread(target=self._fetch_messages_thread, daemon=True).start()

    def _fetch_messages_thread(self):
        try:
            mon_nom = self._get_user()
            headers = {"nom_parent": mon_nom}

            is_windows = platform == "win"
            r = requests.get(
                f"https://fcvv-api.onrender.com/chat/{self.categorie}",
                headers=headers,
                timeout=10,
                verify=not is_windows,
            )

            if r.status_code == 200:
                data = r.json()
                new_hash = hashlib.md5(str(data).encode()).hexdigest()

                if new_hash != self.last_hash:
                    self.last_hash = new_hash
                    self.cached_messages = data
                    self.save_cache()

                    is_at_bottom = self.scroll.scroll_y <= 0.15
                    Clock.schedule_once(
                        lambda dt: self.render_messages(
                            scroll_trigger=is_at_bottom
                        )
                    )
        except Exception as e:
            print(f"Erreur fetch: {e}")

    def save_cache(self):
        try:
            with open(self.get_cache_path(), "w", encoding="utf-8") as f:
                json.dump(self.cached_messages[-100:], f)
        except Exception as e:
            print(f"Erreur sauvegarde cache: {e}")

    def load_cache(self):
        path = self.get_cache_path()
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    self.cached_messages = json.load(f)
                    self.last_hash = hashlib.md5(
                        str(self.cached_messages).encode()
                    ).hexdigest()
                    self.render_messages(scroll_trigger=True)
            except Exception as e:
                print(f"Erreur lecture cache: {e}")

    def send_message(self, *args):
        if self.is_admin_only and self.user_role != "ADMIN":
            return
        text = self.input_field.text.strip()
        if text:
            app = App.get_running_app()
            user_role = (
                app.get_role_for_cat(self.categorie)
                if hasattr(app, "get_role_for_cat")
                else "PARENT"
            )
            mon_nom = self._get_user()
            threading.Thread(target=self._send_message_thread,args=(mon_nom, text, user_role),daemon=True,).start()
            self.input_field.text = ""
            #self.input_field.height = dp(40)
            #self.input_box.height = dp(50)

    def clear_reply(self):
        self.reply_label.text = ""
        self.reply_label.height = 0
    
    def _send_message_thread(self, mon_nom, text, user_role):
        try:
            reply_data = None
            if self.reply_to:
                reply_data = {
                    "auteur": self.reply_to.get("auteur"),
                    "contenu": self.reply_to.get("contenu")
                }
            headers = {"nom_parent": mon_nom}
            is_windows = platform == "win"
            requests.post(
                f"https://fcvv-api.onrender.com/chat/{self.categorie}",
                headers=headers,
                json={"auteur": mon_nom, "contenu": text, "role": user_role,"reply_to": reply_data},
                timeout=10,
                verify=not is_windows,
            )
            Clock.schedule_once(lambda dt: self.fetch_messages())
            self.reply_to = None
            Clock.schedule_once(lambda dt: self.clear_reply())
        except Exception as e:
            print(f"Erreur envoi message: {e}")

    # =============================================================
    # SUPPRESSION
    # =============================================================
    def delete_message(self, message_id):
        if message_id:
            threading.Thread(
                target=self._delete_message_thread,
                args=(self._get_user(), message_id),
                daemon=True,
            ).start()

    def _delete_message_thread(self, mon_nom, message_id):
        try:
            is_windows = platform == "win"
            r = requests.delete(
                f"https://fcvv-api.onrender.com/chat/{self.categorie}/{message_id}",
                headers={"nom_parent": mon_nom},
                timeout=10,
                verify=not is_windows,
            )
            if r.status_code == 200:
                Clock.schedule_once(lambda dt: self.fetch_messages())
            else:
                print(f"Erreur suppression chat HTTP {r.status_code}: {r.text}")
        except Exception as e:
            print(f"Erreur suppression message chat: {e}")

    def get_cache_path(self):
        app = App.get_running_app()
        data_dir = app.user_data_dir if hasattr(app, "user_data_dir") else "."
        return os.path.join(data_dir, f"chat_{self.categorie}.json")

    def _get_user(self):
        app = App.get_running_app()
        return (
            app.config.get("User", "nom_parent", fallback="Inconnu")
            if hasattr(app, "config")
            else "Inconnu"
        )

    def on_parent(self, *args):
        if (
            not self.parent
            and hasattr(self, "refresh_event")
            and self.refresh_event
        ):
            self.refresh_event.cancel()

class EchangeView(BoxLayout):
    def __init__(self, categorie, screen_instance=None, **kwargs):
        # Augmentation du padding bas à dp(80) pour surélever l'ensemble au-dessus des boutons Android
        if "padding" not in kwargs:
            kwargs["padding"] = [0, 0, 0, dp(80)]
        else:
            p = kwargs["padding"]
            kwargs["padding"] = [p[0], p[1], p[2], dp(80) if len(p) > 3 else dp(80)]

        super().__init__(orientation="vertical", spacing=dp(5), **kwargs)
        self.categorie, self.cached_messages, self.limit, self.last_hash, self.opacity = categorie, [], 25, None, 0
        
        app = App.get_running_app()
        self.mon_nom = self._get_user()
        self.user_role = app.get_role_for_cat(self.categorie) if hasattr(app, "get_role_for_cat") else "PARENT"
        fs = app.config.getint("User", "font_size_factor", fallback=18) if hasattr(app, "config") else 18

        # Scroll & Messages
        self.scroll = ScrollView(bar_width=0, do_scroll_x=False)
        self.msg_container = BoxLayout(orientation="vertical", size_hint_y=None)
        self.msg_container.bind(minimum_height=self.msg_container.setter("height"))

        self.empty_label = Label(text="Aucun message pour le moment.\nSoyez le premier à écrire !", halign="center", valign="middle", color=(0.7, 0.7, 0.7, 1), size_hint_y=None, height=0, font_size=f"{fs + 4}sp")
        self.empty_label.bind(size=lambda i, v: setattr(i, "text_size", (v[0], None)))
        self.msg_container.add_widget(self.empty_label)
        self.scroll.add_widget(self.msg_container)
        self.add_widget(self.scroll)

        # Zone de saisie
        self.input_box = BoxLayout(size_hint_y=None, height=dp(50), spacing=dp(10), padding=dp(5))
        self.input_field = TextInput(hint_text="Écrire un message...", multiline=True, size_hint_y=None, height=dp(40), font_size=f"{fs + 2}sp", padding=[dp(10), dp(8)])
        def debug_height(inst, h):
            inst.height = max(dp(40), min(h, dp(220)))
            self.input_box.height = inst.height + dp(10)
        
        self.input_field.bind(minimum_height=debug_height)

        self.send_btn = Button(text="Envoyer", size_hint_x=0.25, font_size=f"{fs}sp", bold=True, on_release=self.send_message)
        self.input_box.add_widget(self.input_field)
        self.input_box.add_widget(self.send_btn)
        self.add_widget(self.input_box)

        # Initialisation
        self.load_cache()
        self.fetch_messages()
        self.refresh_event = Clock.schedule_interval(self.fetch_messages, 5)
    # =============================================================
    # SCROLL INTELLIGENT
    # =============================================================
    def scroll_smart_position(self, *args):
        self.msg_container.canvas.ask_update()
    
        def adjust(_):
            self.scroll.scroll_y = 1 if self.msg_container.height <= self.scroll.height else 0
    
        for delay in (0.05, 0.15, 0.30, 0.50):
            Clock.schedule_once(adjust, delay)
    # =============================================================
    # RENDU DES MESSAGES
    # =============================================================
    def render_messages(self, scroll_trigger=True):
        self.msg_container.clear_widgets()
        
        # Message vide
        has_msgs = bool(self.cached_messages)
        self.empty_label.height, self.empty_label.opacity = (0, 0) if has_msgs else (dp(200), 1)
        self.msg_container.add_widget(self.empty_label)
    
        app = App.get_running_app()
        fs = app.config.getint("User", "font_size_factor", fallback=15) if hasattr(app, "config") else 15
    
        # Bouton Charger plus
        if len(self.cached_messages) > self.limit:
            self.msg_container.add_widget(Button(text="Charger plus...", size_hint_y=None, height=dp(40), on_release=lambda x: self._load_more_and_preserve_scroll()))
    
        # Rendu des messages et séparateurs de date
        last_author = last_date = None
        for msg in self.cached_messages[-self.limit:]:
            try:
                cur_date = datetime.fromisoformat(msg.get("timestamp", "").replace("Z", "+00:00")).astimezone().strftime("%d/%m/%Y")
            except Exception:
                cur_date = None
    
            if cur_date and cur_date != last_date:
                self.msg_container.add_widget(Label(text=f"[b]{cur_date}[/b]", markup=True, size_hint_y=None, height=dp(40), color=(0.7, 0.7, 0.7, 1)))
                last_date = cur_date
    
            auteur = msg.get("auteur", "")
            est_moi = auteur.strip().lower() == self.mon_nom.strip().lower()
            
            self.msg_container.add_widget(EchangeBubble(
                msg_data=msg, is_me=est_moi, show_author=(auteur != last_author),
                est_admin=(msg.get("role") == "ADMIN"), can_delete=(est_moi or self.user_role == "ADMIN"),
                on_delete=self.delete_message, font_size=fs
            ))
            last_author = auteur
    
        self.msg_container.do_layout()
        if scroll_trigger: self.scroll_smart_position()
        if self.opacity == 0: Clock.schedule_once(lambda dt: setattr(self, "opacity", 1), 0.1)
    # =============================================================
    # CHARGER PLUS
    # =============================================================
    def _load_more_and_preserve_scroll(self):
        old_scroll = self.scroll.scroll_y
        self.limit += 25
        self.render_messages(scroll_trigger=False)
        Clock.schedule_once(lambda dt: setattr(self.scroll, "scroll_y", old_scroll), 0.1)
    # =============================================================
    # FETCH
    # =============================================================
    def fetch_messages(self, *args):
        threading.Thread(target=self._fetch_messages_thread, daemon=True).start()
    
    def _fetch_messages_thread(self):
        try:
            r = requests.get(f"https://fcvv-api.onrender.com/echange/{self.categorie}", headers={"nom_parent": self._get_user()}, timeout=10, verify=(platform != "win"))
            if r.status_code == 200:
                data = r.json()
                new_hash = hashlib.md5(str(data).encode()).hexdigest()
                if new_hash != self.last_hash:
                    self.last_hash, self.cached_messages = new_hash, data
                    self.save_cache()
                    is_at_bottom = self.scroll.scroll_y <= 0.15
                    Clock.schedule_once(lambda dt: self.render_messages(scroll_trigger=is_at_bottom))
        except Exception as e:
            print(f"Erreur fetch echange: {e}")
    # =============================================================
    # ENREGISTREMENT CACHE
    # =============================================================
    def save_cache(self):
        try:
            with open(self.get_cache_path(), "w", encoding="utf-8") as f:
                json.dump(self.cached_messages[-100:], f)
        except Exception as e:
            print(f"Erreur sauvegarde cache echange: {e}")
    
    def load_cache(self):
        path = self.get_cache_path()
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    self.cached_messages = json.load(f)
                self.last_hash = hashlib.md5(str(self.cached_messages).encode()).hexdigest()
                self.render_messages(scroll_trigger=True)
            except Exception as e:
                print(f"Erreur lecture cache echange: {e}")
    # =============================================================
    # ENVOI
    # =============================================================
    def send_message(self, *args):
        if not (text := self.input_field.text.strip()):
            return
    
        threading.Thread(target=self._send_message_thread,args=(self._get_user(), text),daemon=True).start()
        self.input_field.text = ""
    
    def _send_message_thread(self, mon_nom, text):
        try:
            r = requests.post(f"https://fcvv-api.onrender.com/echange/{self.categorie}", headers={"nom_parent": mon_nom}, json={"contenu": text}, timeout=10, verify=(platform != "win"))
            if r.status_code == 200:
                Clock.schedule_once(lambda dt: self.fetch_messages())
            else:
                print(f"Erreur envoi echange HTTP {r.status_code}: {r.text}")
        except Exception as e:
            print(f"Erreur envoi message echange: {e}")
    # =============================================================
    # SUPPRESSION
    # =============================================================
    def delete_message(self, message_id):
        if message_id:
            threading.Thread(target=self._delete_message_thread, args=(self._get_user(), message_id), daemon=True).start()
    
    def _delete_message_thread(self, mon_nom, message_id):
        try:
            r = requests.delete(f"https://fcvv-api.onrender.com/echange/{self.categorie}/{message_id}", headers={"nom_parent": mon_nom}, timeout=10, verify=(platform != "win"))
            if r.status_code == 200:
                Clock.schedule_once(lambda dt: self.fetch_messages())
            else:
                print(f"Erreur suppression echange HTTP {r.status_code}: {r.text}")
        except Exception as e:
            print(f"Erreur suppression message echange: {e}")
    # =============================================================
    # CACHE PATH
    # =============================================================
    def get_cache_path(self):
        app = App.get_running_app()
        return os.path.join(getattr(app, "user_data_dir", "."), f"echange_{self.categorie}.json")
    
    def _get_user(self):
        app = App.get_running_app()
        return app.config.get("User", "nom_parent", fallback="Inconnu") if hasattr(app, "config") else "Inconnu"
    
    def on_parent(self, *args):
        if not self.parent and getattr(self, "refresh_event", None):
            self.refresh_event.cancel()
# ==============================================================================
# CARDS & ITEMS (Façon SportEasy)
# ==============================================================================
class StyledCard(BoxLayout):
    def __init__(self, bg_color=(1, 1, 1, 0.1), **kwargs):
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.padding = dp(15)
        self.spacing = dp(10)
        self.size_hint_y = None
        self.bind(minimum_height=self.setter("height"))
        with self.canvas.before:
            Color(*bg_color)
            self.rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(15)]
            )
        self.bind(pos=self._update_rect, size=self._update_rect)

    def _update_rect(self, *args):
        self.rect.pos = self.pos
        self.rect.size = self.size

class InfoCard(StyledCard):
    def __init__(self, text, **kwargs):
        super().__init__(bg_color=(0.1, 0.3, 0.5, 0.2), **kwargs)
        fs = get_user_font_size()
        self.add_widget(
            Label(
                text="[b]NOTE DU COACH[/b]",
                markup=True,
                font_size=f"{fs}sp",
                color=(0.97, 0.92, 0.24, 1),
                size_hint_y=None,
                height=dp(35),
            )
        )
        lbl = Label(
            text=text,
            markup=True,
            halign="left",
            valign="top",
            font_size=f"{fs-2}sp",
            size_hint_y=None,
        )
        lbl.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
        lbl.bind(texture_size=lambda i, v: setattr(i, "height", v[1]))
        self.add_widget(lbl)

class JoueurItem(BoxLayout):
    def __init__(self, nom, statut="", index=None, couleur_texte=(1, 1, 1, 1), **kwargs):
        super().__init__(**kwargs)
        fs = get_user_font_size()
        self.orientation = "horizontal"
        self.size_hint_y = None
        self.spacing = dp(8)
        self.padding = [dp(10), dp(5)]
        self.index_label = Label(
            text=f"{index}." if index else "•",
            font_size=f"{fs}sp",
            bold=True,
            color=couleur_texte,
            size_hint=(None, None),
            width=dp(38),
            halign="right",
        )
        self.index_label.bind(size=lambda i, s: setattr(i, "text_size", s))
        self.add_widget(self.index_label)
        self.name_label = Label(
            text=nom,
            markup=True,
            font_size=f"{fs}sp",
            color=couleur_texte,
            halign="left",
            valign="top",
            size_hint=(1, None),
        )
        self.name_label.bind(
            width=lambda i, w: setattr(i, "text_size", (w, None))
        )
        self.name_label.bind(texture_size=self._sync_layout)
        self.add_widget(self.name_label)
        if statut and statut.strip():
            status = Label(
                text=statut,
                color=(0.2, 1, 0.2, 1),
                font_size=f"{fs-2}sp",
                markup=True,
                bold=True,
                size_hint=(None, None),
                width=dp(90),
                halign="right",
                valign="top",
            )
            status.bind(size=lambda i, s: setattr(i, "text_size", s))
            self.add_widget(status)
        Clock.schedule_once(lambda dt: self._sync_layout())

    def _sync_layout(self, *args):
        text_h = self.name_label.texture_size[1]
        font_h = self.name_label.font_size
        mono_ligne = text_h < font_h * 1.6
        if mono_ligne:
            row_h = dp(42)
            self.index_label.valign = "middle"
            vertical_offset = 0
        else:
            row_h = text_h + dp(8)
            self.index_label.valign = "top"
            vertical_offset = dp(5)
        self.height = row_h
        self.name_label.height = row_h
        self.index_label.height = row_h
        self.index_label.text_size = (
            self.index_label.width,
            row_h - vertical_offset,
        )

class JoueurCardItem(BoxLayout):
    def __init__(self, joueur_data, index=None, callback_clic=None, **kwargs):
        super().__init__(**kwargs)
        try:
            fs = get_user_font_size()
        except NameError:
            fs = 14
        self.orientation = "horizontal"
        self.size_hint_y = None
        self.spacing = dp(10)
        self.padding = [dp(12), dp(10)]
        self.joueur_data = joueur_data
        self.callback_clic = callback_clic
        # Fond de la carte
        with self.canvas.before:
            Color(0.96, 0.96, 0.98, 1)
            self.bg_rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(10)])
        self.bind(pos=lambda obj, val: setattr(self.bg_rect, 'pos', val),
                  size=lambda obj, val: setattr(self.bg_rect, 'size', val))
        # Numéro / Index
        self.index_label = Label(
            text=f"{index}." if index else "•",
            font_size=f"{fs}sp",
            bold=True,
            color=(0.3, 0.3, 0.35, 1),
            size_hint=(None, None),
            width=dp(42),
            halign="right",
            valign="middle",
            shorten=False,
            mipmap=True
        )
        self.index_label.bind(size=lambda i, s: setattr(i, "text_size", s))
        self.add_widget(self.index_label)
        # Photo de profil avec gestion du cache local
        photo_url = joueur_data.get('photo_url') or joueur_data.get('photo', '')
        initial_source = 'assets/default_user.png'
        if photo_url and photo_url.startswith("http"):
            app = App.get_running_app()
            cache_dir = os.path.join(app.user_data_dir, "joueur_cache")
            url_hash = hashlib.md5(photo_url.encode("utf-8")).hexdigest()
            local_path = os.path.join(cache_dir, f"joueur_{url_hash}.png")
            if os.path.exists(local_path) and os.path.getsize(local_path) > 0:
                initial_source = local_path
        self.avatar = Image(
            source=initial_source, 
            size_hint=(None, None), 
            size=(dp(45), dp(45)),
            fit_mode="contain"
        )
        avatar_container = BoxLayout(size_hint=(None, None), size=(dp(45), dp(45)), pos_hint={"center_y": 0.5})
        avatar_container.add_widget(self.avatar)
        self.add_widget(avatar_container)
        if photo_url and photo_url.startswith("http") and initial_source == 'assets/default_user.png':
            self.load_joueur_image(photo_url)
        # Informations principales
        nom_complet = f"{joueur_data.get('nom', '').upper()} {joueur_data.get('prenom', '')}"
        licence = joueur_data.get('licence', 'N/C')
        date_nais = joueur_data.get('date_naissance') or joueur_data.get('naissance') or 'N/C'
        texte_infos = (
            f"[b][color=1a1a24]{nom_complet}[/color][/b]\n"
            f"[size={int(fs*0.75)}sp][color=666670]Licence : {licence}\nNé(e) le : {date_nais}[/color][/size]"
        )
        self.name_label = Label(
            text=texte_infos,
            markup=True,
            font_size=f"{fs*0.9}sp",
            halign="left",
            valign="middle",
            size_hint=(1, None)
        )
        self.name_label.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
        self.name_label.bind(texture_size=self._sync_layout)
        self.add_widget(self.name_label)
        # Flèche indicative
        arrow_label = Label(
            text=">",
            font_size=f"{fs}sp",
            bold=True,
            color=(0.6, 0.6, 0.65, 1),
            size_hint=(None, None),
            size=(dp(25), dp(40)),
            halign="center",
            valign="middle"
        )
        arrow_label.bind(size=lambda i, s: setattr(i, "text_size", s))
        self.add_widget(arrow_label)

    def load_joueur_image(self, url):
        """Télécharge l'image de manière asynchrone si elle n'est pas en cache."""
        app = App.get_running_app()
        cache_dir = os.path.join(app.user_data_dir, "joueur_cache")
        if not os.path.exists(cache_dir):
            os.makedirs(cache_dir, exist_ok=True)
        url_hash = hashlib.md5(url.encode("utf-8")).hexdigest()
        local_path = os.path.join(cache_dir, f"joueur_{url_hash}.png")

        def fetch():
            try:
                is_windows = (platform == 'win')
                r = requests.get(url, timeout=10, verify=not is_windows)
                if r.status_code == 200:
                    with open(local_path, "wb") as f:
                        f.write(r.content)
                    Clock.schedule_once(lambda dt: self._apply_img(local_path), 0)
            except Exception as e:
                print(f"Erreur de telechargement image joueur : {e}")
        threading.Thread(target=fetch, daemon=True).start()

    def _apply_img(self, path):
        """Met à jour l'image si la carte est toujours attachée au DOM Kivy."""
        if self.parent and self.avatar.source != path:
            self.avatar.source = path

    def _sync_layout(self, *args):
        text_h = self.name_label.texture_size[1]
        row_h = max(dp(65), text_h + dp(20))
        if self.height != row_h:
            self.height = row_h
        if self.name_label.height != row_h:
            self.name_label.height = row_h
        if self.index_label.height != row_h:
            self.index_label.height = row_h

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos):
            if self.callback_clic:
                self.callback_clic(self.joueur_data)
            return True
        return super().on_touch_down(touch)

# ==============================================================================
# VESTIAIRE SCREEN PRINCIPAL
# ==============================================================================
class FloatingButton(Button):
    def on_touch_down(self, touch):
        if self.disabled or self.opacity == 0:
            return super().on_touch_down(touch)
        if self.collide_point(*touch.pos):
            self._touch_started_inside = True
            return True
        return super().on_touch_down(touch)

    def on_touch_up(self, touch):
        if getattr(self, "_touch_started_inside", False):
            self._touch_started_inside = False
            if self.collide_point(*touch.pos):
                self.dispatch("on_release")
            return True
        return super().on_touch_up(touch)

class VestiaireScreen(Screen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.current_cat = None
        self.current_sub_tab = "CALENDRIER"
        # Navigation demandée depuis une notification pendant le démarrage
        self._pending_navigation = None
        self._reset_sub_scroll_after_category = False
        self._vestiaire_ready = False
        
        self.stats_data = None
        self._stats_fetching = False
        self._stats_loaded = False
        
        self._cache_data = {}
        self._vestiaire_session_id = 0
        self.KIVY_BLUE = (30 / 255, 58 / 255, 138 / 255, 1)
        self.YELLOW = (247 / 255, 236 / 255, 63 / 255, 1)
        with self.canvas.before:
            Color(*self.KIVY_BLUE)
            self.rect_bg = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._update_rect, size=self._update_rect)
        # Utilisation d'un FloatLayout pour pouvoir superposer le bouton flottant par-dessus le contenu
        self.root_layout = FloatLayout()
        self.add_widget(self.root_layout)
        self.main_layout = BoxLayout(orientation="vertical", size_hint=(1, 1))
        self.root_layout.add_widget(self.main_layout)
        # Barre supérieure des catégories d'équipes
        self.cat_scroll = ScrollView(size_hint_y=None, height=dp(70), do_scroll_x=True, do_scroll_y=False, bar_width=0)
        self.cat_bar = BoxLayout(size_hint_x=None, height=dp(70), spacing=dp(8), padding=[dp(10), dp(10)])
        self.cat_bar.bind(minimum_width=self.cat_bar.setter("width"))
        self.cat_scroll.add_widget(self.cat_bar)
        # Barre des sous-onglets façon SportEasy
        self.sub_scroll = ScrollView(size_hint_y=None, height=dp(60), do_scroll_x=True, do_scroll_y=False, bar_width=0)
        self.sub_bar = BoxLayout(size_hint_x=None, height=dp(60), spacing=dp(2), padding=[dp(10), dp(5)])
        self.sub_bar.bind(minimum_width=self.sub_bar.setter("width"))
        self.sub_scroll.add_widget(self.sub_bar)
        self.scroll_content = ScrollView(bar_width=0)
        self.main_layout.add_widget(self.cat_scroll)
        self.main_layout.add_widget(self.sub_scroll)
        self.main_layout.add_widget(self.scroll_content)
        # Création du Bouton Flottant (FAB) sécurisé avec la classe FloatingButton
        self.fab_button = FloatingButton(
            text="+",
            font_size=sp(70),  # Augmenté de 32 à 42 pour grossir le "+"
            bold=True,
            color=(0, 0, 0, 1),
            size_hint=(None, None),
            size=(dp(100), dp(100)),  # Taille augmentée à 75dp x 75dp
            pos_hint={"right": 0.93, "y": 0.12},
            background_normal="",
            background_color=(0, 0, 0, 0),
        )
        # Fond arrondi jaune pour le bouton flottant (le radius doit être la moitié de la taille pour faire un cercle parfait : 75 / 2 = 37.5)
        with self.fab_button.canvas.before:
            Color(0.97, 0.93, 0.25, 1)  # Jaune
            self.fab_bg = RoundedRectangle(pos=self.fab_button.pos, size=self.fab_button.size, radius=[dp(37.5)])
        self.fab_button.bind(pos=lambda i, v: setattr(self.fab_bg, "pos", v),size=lambda i, v: setattr(self.fab_bg, "size", v),)
        # Action au clic : s'ouvre uniquement si l'utilisateur est ADMIN
        self.fab_button.bind(on_release=self.verifier_et_ouvrir_admin)
        # On l'ajoute au root_layout pour qu'il flotte par-dessus le reste
        self.root_layout.add_widget(self.fab_button)
        # Masqué par défaut (sera affiché uniquement sur l'onglet Calendrier si Admin)
        self.fab_button.opacity = 0
        self.fab_button.disabled = True

    def _update_rect(self, instance, value):
        self.rect_bg.pos = instance.pos
        self.rect_bg.size = instance.size
    
    def check_fab_visibility(self):
        app = App.get_running_app()
        role = (
            app.get_role_for_cat(self.current_cat)
            if hasattr(app, "get_role_for_cat")
            else "PARENT"
        )
        # FAB uniquement dans CALENDRIER pour un ADMIN
        visible = (self.current_sub_tab == "CALENDRIER" and role == "ADMIN")
        self.fab_button.opacity = 1 if visible else 0
        self.fab_button.disabled = not visible

    def verifier_et_ouvrir_admin(self, *args):
        calendrier = self._cache_data.get(self.current_cat, {}).get("calendrier", {})
        content = BoxLayout(orientation="vertical", padding=dp(15), spacing=dp(10))
        with content.canvas.before:
            Color(0.95, 0.95, 0.97, 1)
            content.bg_rect = RoundedRectangle(pos=content.pos, size=content.size, radius=[dp(15)])
        content.bind(pos=lambda o, v: setattr(content.bg_rect, 'pos', v), size=lambda o, v: setattr(content.bg_rect, 'size', v))
        btn_add = Button(text="[b]+ Ajouter un événement[/b]", markup=True, size_hint_y=None, height=dp(45), background_normal="", background_color=(0.15, 0.65, 0.35, 1), color=(1, 1, 1, 1))
        btn_close = Button(text="Fermer", size_hint_y=None, height=dp(40), background_normal="", background_color=(0.7, 0.7, 0.73, 1), color=(0.2, 0.2, 0.25, 1), bold=True)
        content.add_widget(Label(text="[b]Gestion des événements[/b]", markup=True, size_hint_y=None, height=dp(35), font_size=dp(18), color=(0.1, 0.1, 0.15, 1), halign="center"))
        content.add_widget(btn_add)
        scroll = ScrollView(size_hint=(1, 1), bar_width=0)
        grid = GridLayout(cols=1, size_hint_y=None, spacing=dp(8), padding=dp(2))
        grid.bind(minimum_height=grid.setter("height"))
        if not calendrier:
            grid.add_widget(Label(text="Aucun événement enregistré.", size_hint_y=None, height=dp(40), color=(0.4, 0.4, 0.45, 1), halign="center"))
        else:
            def extraire_date(item):
                ts_str = item[1].get("timestamp_action", "")
                try:
                    # Convertit "23/08/2026 à 09:33" en objet date/heure exploitable
                    return datetime.strptime(ts_str, "%d/%m/%Y à %H:%M")
                except (ValueError, TypeError):
                    # Si le champ est vide ou mal formaté, on le place tout en bas/haut
                    return datetime.min

            # Tri par ordre chronologique (du plus ancien au plus récent)
            # Ajoutez reverse=True si vous voulez les plus récents en premier
            items_tries = sorted(calendrier.items(), key=extraire_date,reverse=True) # Mettez False si vous préférez l'ancien en premier)

            for nom_match, match_info in items_tries:
                vrai_titre = match_info.get("titre") or match_info.get("adversaire") or match_info.get("nom") or str(nom_match)
                type_ev, date_ev = match_info.get("type", "ÉVÉNEMENT").upper(), match_info.get("date", "")
                box = BoxLayout(size_hint_y=None, height=dp(45), spacing=dp(8))
                with box.canvas.before:
                    Color(1, 1, 1, 1)
                    box.bg_rect = RoundedRectangle(pos=box.pos, size=box.size, radius=[dp(8)])
                box.bind(pos=lambda o, v, bg=box.bg_rect: setattr(bg, 'pos', v), size=lambda o, v, bg=box.bg_rect: setattr(bg, 'size', v))
                lbl = Label(text=f"[b]{vrai_titre}[/b] ({type_ev})" + (f" - {date_ev}" if date_ev else ""), markup=True, color=(0.15, 0.15, 0.2, 1), halign="left", padding=(dp(10), 0))
                lbl.bind(size=lambda s, w: setattr(s, 'text_size', w))
                btn_edit = Button(text="Modifier", size_hint_x=None, width=dp(85), background_normal="", background_color=(0.2, 0.5, 0.8, 1), color=(1, 1, 1, 1), bold=True)
                btn_del = Button(text="X", size_hint_x=None, width=dp(40), background_normal="", background_color=(0.8, 0.2, 0.2, 1), color=(1, 1, 1, 1), bold=True)
                btn_edit.bind(on_release=lambda _, s=nom_match, i=match_info: [self.convoc_admin_popup.dismiss(), self.ouvrir_gestion_convocations(s, i)])
                btn_del.bind(on_release=lambda _, s=nom_match: self.supprimer_convocation(s))
                box.add_widget(lbl); box.add_widget(btn_edit); box.add_widget(btn_del)
                grid.add_widget(box)
        scroll.add_widget(grid)
        content.add_widget(scroll)
        content.add_widget(btn_close)
        self.convoc_admin_popup = Popup(title="", title_size=0, content=content, size_hint=(0.92, 0.88), separator_height=0, background="", background_color=(0, 0, 0, 0.6))
        btn_close.bind(on_release=lambda _: self.convoc_admin_popup.dismiss())
        btn_add.bind(on_release=lambda _: [self.convoc_admin_popup.dismiss(), self.ouvrir_gestion_convocations("Nouvel événement", {})])
        self.convoc_admin_popup.open()
    
    def charger_categorie(self, categorie, sous_onglet="CALENDRIER"):
        sous_onglet = (sous_onglet or "CALENDRIER").upper()
        if not self._vestiaire_ready:
            self._pending_navigation = (categorie, sous_onglet)
            return
        app = App.get_running_app()
        cats = getattr(app, "authorized_vestiaires", [])
        if categorie in cats:
            self.current_cat = categorie
        elif cats:
            self.current_cat = cats[0]
        else:
            print("[VESTIAIRE TRACE] Aucune categorie autorisee")
            return
        valides = {"CALENDRIER", "MESSAGES", "CHAT", "SAISON", "EQUIPE","STATS", "DOCS", "MEMBRES", "PROFIL"}
        if sous_onglet not in valides:
            sous_onglet = "CALENDRIER"
        role = app.get_role_for_cat(self.current_cat) if hasattr(app, "get_role_for_cat") else "USER"
        if sous_onglet in ("EQUIPE", "STATS") and role != "ADMIN":
            sous_onglet = "CALENDRIER"
        # Si on arrive directement sur STATS,
        # on force un nouveau chargement.
        if sous_onglet == "STATS":
            self.invalidate_stats()
        self.current_sub_tab = sous_onglet
        Clock.schedule_once(lambda dt: self.update_ui(),0)

    def fetch_convocations_from_firebase(self, data, silent=False):
        if getattr(self, "_fetching_in_progress", False):
            return
        self._fetching_in_progress = True
        requested_cat = self.current_cat
        requested_tab = self.current_sub_tab
        # N'afficher le message de chargement que si l'écran est vide et non silencieux
        if not silent:
            self.scroll_content.clear_widgets()
            self.scroll_content.opacity = 1
            self.scroll_content.do_scroll_y = True
            self.scroll_content.add_widget(
                Label(
                    text="Chargement des événements...",
                    color=(1, 1, 1, 0.65),
                    font_size=f"{get_user_font_size()}sp",
                    halign="center",
                    valign="middle",
                    size_hint_y=None,
                    height=dp(60),
                )
            )
        url = f"https://fcvv-api.onrender.com/convocations/{requested_cat}"
        def normaliser_convocations(convocs):
            if not isinstance(convocs, dict):
                return {}
            resultat = {}
            for event_id, event in convocs.items():
                if isinstance(event, dict):
                    evt = dict(event)
                    evt.pop("categorie", None)
                    resultat[event_id] = evt
                else:
                    resultat[event_id] = event
            return resultat
        def apply_result(convocations):
            self._fetching_in_progress = False
            convocs_dict = convocations if isinstance(convocations, dict) else {}
            if requested_cat == self.current_cat and requested_tab == self.current_sub_tab:
                ancien = data.get("calendrier", {})
                calendrier_modifie = (normaliser_convocations(ancien) != normaliser_convocations(convocs_dict))
                # Met à jour le cache même si convocations est vide ({})
                data["calendrier"] = convocs_dict
                if ((calendrier_modifie or not silent) and self.manager.current == "vestiaire" and self.current_sub_tab == "CALENDRIER"):
                    self.render_content(data)
        def do_request():
            try:
                is_windows = platform == "win"
                headers = self.get_user_header()
                response = requests.get(url, headers=headers, timeout=10, verify=not is_windows)
                convs = response.json() if response.status_code == 200 else {}
            except Exception as e:
                print(f"[CONVOC ERROR] {e}")
                convs = {}
            Clock.schedule_once(lambda dt: apply_result(convs), 0)
        threading.Thread(target=do_request, daemon=True).start()


    
    def _start_new_vestiaire_session(self):
        self._vestiaire_session_id += 1
        print(f"[VESTIAIRE SESSION] Nouvelle session : {self._vestiaire_session_id}")
    
        if getattr(self, "_populate_event", None):
            try:
                self._populate_event.cancel()
            except Exception:
                pass
            self._populate_event = None
    
        self._fetching_in_progress = False
    
        self.joueurs_par_categorie = None
        self.cache_membres_list = None
    
        # Ne pas réinitialiser current_sub_tab ici :
        # une notification peut demander CHAT ou MESSAGES.

    
    def synchroniser_role_depuis_api(self):
        app = App.get_running_app()
        print("\n")
        print("====================================================")
        print("[ROLE TRACE] >>> DEBUT synchroniser_role_depuis_api")
        print("====================================================")
        print(f"[ROLE TRACE] authorized_vestiaires = {getattr(app, 'authorized_vestiaires', None)}")
        if not getattr(app, "authorized_vestiaires", None):
            print("[ROLE TRACE] STOP : aucune categorie autorisee")
            return
    
        def faire_requete(cat):
            try:
                is_windows = (platform == "win")
                headers = self.get_user_header()
                url = "https://fcvv-api.onrender.com/users/role"
                params = {"categorie": cat}
                # Etat AVANT requête
                try:
                    role_avant = app.get_role_for_cat(cat)
                except Exception as e:
                    role_avant = f"ERREUR: {e}"
                r = requests.get(url, params=params, headers=headers, timeout=10, verify=not is_windows)
                if r.status_code != 200:
                    print(f"[ROLE TRACE] STOP : API retourne HTTP {r.status_code}")
                    return
                try:
                    data = r.json()
                except Exception as e:
                    print(f"[ROLE TRACE] ERREUR JSON = {e}")
                    return
                role_api = str(data.get("role", "")).strip().upper()
                if role_api not in ("ATTENTE", "PARENT", "ADMIN", "EXCLU"):
                    print(f"[ROLE TRACE] STOP : role inconnu '{role_api}'")
                    return
                # --------------------------------------------------
                # ROLE LOCAL AVANT ECRITURE
                # --------------------------------------------------
                role_local = app.get_role_for_cat(cat)
                print(
                    f"[ROLE TRACE] COMPARAISON : "
                    f"local='{role_local}' / API='{role_api}'"
                )
                if str(role_local).strip().upper() != role_api:
                    try:
                        resultat_write = app.set_vestiaire_role(cat, role_api)
                        print(
                            f"[ROLE TRACE] <<< RETOUR set_vestiaire_role = "
                            f"{resultat_write}"
                        )
                    except Exception as e:
                        print(
                            f"[ROLE TRACE] EXCEPTION dans "
                            f"set_vestiaire_role = {e}"
                        )
                        import traceback
                        traceback.print_exc()
                        return
                    # --------------------------------------------------
                    # VERIFICATION APRES APPEL
                    # --------------------------------------------------
                    try:
                        role_apres = app.get_role_for_cat(cat)
                    except Exception as e:
                        role_apres = f"ERREUR: {e}"
                    print(
                        f"[ROLE TRACE] role local APRES set_vestiaire_role "
                        f"= {role_apres}"
                    )
                    # --------------------------------------------------
                    # VERIFICATION DIRECTE DU FICHIER
                    # --------------------------------------------------
                    try:
                        ini_path = app.get_application_config()
                        print(f"[ROLE TRACE] chemin fichier INI = {ini_path}")
                        print(
                            f"[ROLE TRACE] fichier existe = "
                            f"{os.path.exists(ini_path)}"
                        )
                        if os.path.exists(ini_path):
                            print(
                                f"[ROLE TRACE] taille INI = "
                                f"{os.path.getsize(ini_path)} octets"
                            )
                            config_test = configparser.ConfigParser()
                            config_test.read(ini_path, encoding="utf-8")
                            print(
                                f"[ROLE TRACE] sections fichier = "
                                f"{config_test.sections()}"
                            )
                            if config_test.has_section("Roles"):
                                print(
                                    f"[ROLE TRACE] options [Roles] = "
                                    f"{config_test.options('Roles')}"
                                )
                                key = cat.lower().replace(" ", "_")
                                print(f"[ROLE TRACE] recherche cle = '{key}'")
                                valeur_fichier = config_test.get("Roles", key, fallback="ABSENT")
                                print(
                                    f"[ROLE TRACE] VALEUR PHYSIQUE DU FICHIER "
                                    f"= '{valeur_fichier}'"
                                )
                            else:
                                print(
                                    "[ROLE TRACE] ERREUR : section [Roles] "
                                    "absente du fichier"
                                )
                    except Exception as e:
                        print(f"[ROLE TRACE] ERREUR lecture directe INI = {e}")
                        import traceback
                        traceback.print_exc()
                    # --------------------------------------------------
                    # RAFRAICHISSEMENT UI
                    # --------------------------------------------------
                    print("[ROLE TRACE] programmation update_ui()")
                    Clock.schedule_once(lambda dt: self.update_ui(), 0)
                else:
                    print(
                        f"[ROLE TRACE] {cat} : role deja a jour "
                        f"({role_api})"
                    ) 
                print(f"[ROLE TRACE] FIN categorie = {cat}")
    
            except Exception as e:
                print(f"[ROLE TRACE] ERREUR GENERALE pour {cat} : {e}")
                import traceback
                traceback.print_exc()

        # ----------------------------------------------------------
        # Une requête par catégorie autorisée
        # ----------------------------------------------------------
        for cat in app.authorized_vestiaires:
            threading.Thread(target=faire_requete, args=(cat,), daemon=True).start()

        # ----------------------------------------------------------
        # Synchronisation FCM globale via l'App
        # ----------------------------------------------------------
        print("[ROLE TRACE] Lancement de la synchro FCM globale via l'App")
        app.gerer_abonnements_fcm(app.authorized_vestiaires)
    
    def show_popup(self, titre, message):
        content = BoxLayout(orientation='vertical', padding=dp(15), spacing=dp(15))
        # Label avec retour à la ligne automatique
        msg_label = Label(text=message,halign='center',valign='middle',font_size='14sp')
        # On lie la largeur du texte à la largeur disponible du label
        msg_label.bind(size=lambda inst, val: setattr(inst, 'text_size', (val[0], None)))
        content.add_widget(msg_label)
        btn = Button(text="OK", size_hint_y=None, height=dp(45), bold=True)
        content.add_widget(btn)
        popup = Popup(title=titre,content=content,size_hint=(0.8, 0.4),auto_dismiss=True)
        btn.bind(on_release=popup.dismiss)
        popup.open()
    
    def on_enter(self, *args):
        self.invalidate_stats()
        app = App.get_running_app()
        # VERIFICATION CGU - bug
        accepte = app.config.get("User","vestiaire_cgu_accept",fallback="0")
        if accepte != "1":
            self.show_popup("Conditions obligatoires","Vous devez accepter les CGU avant d'accéder au vestiaire.")
            Clock.schedule_once(lambda dt: app.root.switch_screen("login_vestiaire"),0)
            return
        if not getattr(app, "authorized_vestiaires", None):
            if hasattr(getattr(app, "root", None), "switch_screen"):
                app.root.switch_screen("login_vestiaire")
            return
        self._start_new_vestiaire_session()
        Clock.schedule_once(lambda dt: self.synchroniser_role_depuis_api(),0.2)
        self._vestiaire_ready = True
        if self._pending_navigation:
            categorie, sous_onglet = self._pending_navigation
            self._pending_navigation = None
            self.current_cat = None
            Clock.schedule_once(lambda dt: setattr(self.sub_scroll, "scroll_x", 0),0.1)
            Clock.schedule_once(lambda dt: self.charger_categorie(categorie, sous_onglet), 0)
            Clock.schedule_once(lambda dt: self.verifier_toutes_les_categories(), 0.2)
            return
        if self.current_cat and self.scroll_content.children:
            # On reconstruit d'abord l'UI
            Clock.schedule_once(lambda dt: self.update_ui(), 0)
            # Puis on force le scroll à gauche après reconstruction/layout
            Clock.schedule_once(lambda dt: self.reset_sub_scroll(), 0.15)
            Clock.schedule_once(lambda dt: self.reset_sub_scroll(), 0.30)
            Clock.schedule_once(lambda dt: self.verifier_toutes_les_categories(),0.1)
            return
        self.current_cat = app.authorized_vestiaires[0]
        if not self.current_sub_tab:
            self.current_sub_tab = "CALENDRIER"
        Clock.schedule_once(lambda dt: self.update_ui(), 0)
        # Reset APRES reconstruction des boutons
        Clock.schedule_once(lambda dt: self.reset_sub_scroll(), 0.15)
        Clock.schedule_once(lambda dt: self.reset_sub_scroll(), 0.30)
        Clock.schedule_once(lambda dt: self.verifier_toutes_les_categories(),0.1)

    def verifier_toutes_les_categories(self):
        app = App.get_running_app()
        vest_cfg = app.app_config.get("fcvv", {}).get("appli", {}).get("vestiaire", []) if hasattr(app, "app_config") else []
        for cat in getattr(app, "authorized_vestiaires", []):
            if cat != self.current_cat and (cat_info := next((i for i in vest_cfg if i.get("categorie") == cat), None)):
                path = os.path.join(getattr(app, "user_data_dir", "."), f"data_{cat}.yaml")
                session_id = self._vestiaire_session_id
                threading.Thread(
                    target=self._verifier_et_charger_silencieux,
                    args=(cat_info,path,cat,session_id),daemon=True).start()

    def _verifier_et_charger_silencieux(self, cat_info, path, target_cat,session_id):
        url = f"https://docs.google.com/uc?id={cat_info.get('file_id')}&export=download"
        try:
            is_windows = (platform == 'win')
            r = requests.get(url, timeout=10, verify=not is_windows)
            if r.status_code == 200:
                if not os.path.exists(path) or hashlib.md5(open(path, "rb").read()).hexdigest() != hashlib.md5(r.content).hexdigest():
                    with open(path, "wb") as f: f.write(r.content)
                else:
                    print(f"[VESTIAIRE DEBUG] Fichier YAML inchange pour {target_cat}")
        except Exception as e:
            print(f"[VESTIAIRE DEBUG] Erreur telechargement pour {target_cat}: {e}")
        data = cat_info.copy()
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f: data.update(yaml.safe_load(f) or {})
            except Exception as e:
                print(f"[VESTIAIRE DEBUG] Erreur YAML pour {target_cat}: {e}")
        if session_id != self._vestiaire_session_id:
            print(
                f"[VESTIAIRE SESSION] "
                f"Ancien prechargement ignore : {target_cat}"
            )
            return
        self._cache_data[target_cat] = data
        if target_cat == self.current_cat:
            Clock.schedule_once(lambda dt: self.fetch_convocations_from_firebase(data) if self.current_sub_tab == "CALENDRIER" else self.render_content(data), 0)
    
    def fetch_stats_async(self, mark_loaded=None):
        app = App.get_running_app()
        categorie = self.current_cat
        headers = self.get_user_header()
        def _worker():
            stats = {}
            request_ok = False
            try:
                is_windows = (platform == "win")
                url = f"https://fcvv-api.onrender.com/stats/{categorie}"
                r = requests.get(url,headers=headers,timeout=15,verify=not is_windows)
                if r.status_code == 200:
                    stats = r.json()
                    request_ok = True
                else:
                    print(
                        f"[STATS] Erreur API HTTP "
                        f"{r.status_code}: {r.text}"
                    )
            except Exception as e:
                print(f"[STATS] Erreur recuperation statistiques : {e}")
    
            def _update_ui(dt):
                self._stats_fetching = False
                # ------------------------------------------
                # Résultat de la requête
                # ------------------------------------------
                if mark_loaded is True and request_ok:
                    self._stats_loaded = True
                # ------------------------------------------
                # L'utilisateur a changé de catégorie
                # ou d'onglet pendant la requête.
                # On abandonne le rafraîchissement UI.
                # ------------------------------------------
                if (self.current_cat != categorie or self.current_sub_tab != "STATS"):
                    return
                # ------------------------------------------
                # Stockage des données
                # ------------------------------------------
                self.stats_data = stats
                cached_data = self._cache_data.get(categorie,{})
                if not cached_data and hasattr(self, "data"):
                    cached_data = self.data
                self.render_content(cached_data or {})
            Clock.schedule_once(_update_ui,0)
        threading.Thread(target=_worker,daemon=True).start()
    
    def update_ui(self):
        app = App.get_running_app()
        if not getattr(app, "authorized_vestiaires", None):
            print("[VESTIAIRE TRACE] update_ui ABORT | aucune categorie")
            return
        if not self.current_cat:
            self.current_cat = app.authorized_vestiaires[0]
        fs = get_user_font_size()
        self.cat_bar.clear_widgets()
        for cat in app.authorized_vestiaires:
            active = self.current_cat == cat
            role = (
                app.get_role_for_cat(cat)
                if hasattr(app, "get_role_for_cat")
                else "PARENT"
            )
            disp = (
                f"{cat} "
                f"[size={int((fs + 2) * .7)}sp]"
                f"[color=888888](ADMIN)[/color][/size]"
                if role == "ADMIN"
                else cat
            )
            btn = Button(
                text=disp,
                markup=True,
                size_hint=(None, 1),
                font_size=f"{fs + 2}sp",
                background_normal="",
                background_color=(0, 0, 0, 0),
                bold=True,
                color=(0, 0, 0, 1) if active else (1, 1, 1, 1)
            )
            btn.bind(texture_size=lambda i, v: setattr(i,"width",max(dp(100), v[0] + dp(30))))
            with btn.canvas.before:
                Color(
                    0.97, 0.93, 0.25, 1
                ) if active else Color(
                    1, 1, 1, .15
                )
                btn.bg = RoundedRectangle(pos=btn.pos,size=btn.size,radius=[dp(8)])
            btn.bind(pos=lambda i, v: setattr(i.bg, "pos", v),size=lambda i, v: setattr(i.bg, "size", v),on_release=lambda _, c=cat: self.set_category(c))
            self.cat_bar.add_widget(btn)
        self.sub_bar.clear_widgets()
        role_actuel = (
            app.get_role_for_cat(self.current_cat)
            if hasattr(app, "get_role_for_cat")
            else "PARENT"
        )
        sous_onglets = ("CALENDRIER","MESSAGES","STATS","EQUIPE","CHAT","SAISON","MEMBRES","DOCS","PROFIL")
            
        for sub in sous_onglets:
            if sub in ("EQUIPE", "STATS") and role_actuel != "ADMIN":
                continue
            active = self.current_sub_tab == sub
            btn = Button(text=sub.capitalize(),size_hint=(None, 1),font_size=f"{fs - 2}sp",background_normal="",background_color=(0, 0, 0, 0),bold=active,color=(0, 0, 0, 1) if active else (1, 1, 1, 1))
            btn.bind(texture_size=lambda i, v: setattr(i,"width",max(dp(90), v[0] + dp(20))))
            with btn.canvas.before:
                Color(
                    0.97, 0.93, 0.25, 1
                ) if active else Color(
                    1, 1, 1, .1
                )
                btn.bg = Rectangle(pos=btn.pos,size=btn.size)
            btn.bind(pos=lambda i, v: setattr(i.bg, "pos", v),size=lambda i, v: setattr(i.bg, "size", v),on_release=lambda _, s=sub: self.set_sub_tab(s))
            self.sub_bar.add_widget(btn)
            
        if self._reset_sub_scroll_after_category:
            self._reset_sub_scroll_after_category = False
            Clock.schedule_once(lambda dt: self.reset_sub_scroll(),0)
            Clock.schedule_once(lambda dt: self.reset_sub_scroll(),0.15)
            
        if (self.current_sub_tab == "EQUIPE" and role_actuel != "ADMIN"):
            self.current_sub_tab = "CALENDRIER"
            
        self.scroll_content.clear_widgets()
        data = self._cache_data.get(self.current_cat, {})
        is_cal = self.current_sub_tab == "CALENDRIER"
        
        if self.current_sub_tab == "STATS":
            self.render_content(data)
            return
            
        if data:
            self.render_content(data)
            if (
                is_cal
                and not getattr(
                    self,
                    "_fetching_in_progress",
                    False
                )
            ):
                self.fetch_convocations_from_firebase(data,silent=True)
    
        else:
            self.scroll_content.add_widget(
                Label(
                    text=(
                        "Chargement des événements..."
                        if is_cal
                        else
                        "Chargement des données de l'équipe..."
                    ),
                    color=(1, 1, 1, 0.65),
                    font_size=f"{get_user_font_size()}sp",
                    halign="center",
                    valign="middle",
                    size_hint_y=None,
                    height=dp(60),
                )
            )
            vest_cfg = (
                app.app_config
                .get("fcvv", {})
                .get("appli", {})
                .get("vestiaire", [])
                if hasattr(app, "app_config")
                else []
            )
            cat_info = next(
                (
                    i for i in vest_cfg
                    if i.get("categorie") == self.current_cat
                ),
                None
            )
            if cat_info:
                path = os.path.join(
                    getattr(app, "user_data_dir", "."),
                    f"data_{self.current_cat}.yaml"
                )
                session_id = self._vestiaire_session_id
                target_cat = self.current_cat
                threading.Thread(target=self.verify_and_load,args=(cat_info,path,target_cat,session_id),daemon=True).start()
    
        self.check_fab_visibility()
    
    def reset_sub_scroll(self, *args):
        try:
            # Stoppe l'inertie éventuelle
            self.sub_scroll.effect_x.stop()
        except Exception:
            pass
        try:
            self.sub_scroll.effect_x.value = 0
        except Exception:
            pass
        self.sub_scroll.scroll_x = 0
        try:
            self.sub_scroll.update_from_scroll()
        except Exception:
            pass
        Clock.schedule_once(self._force_sub_scroll_left,0)
    
    def _force_sub_scroll_left(self, *args):
        try:
            self.sub_scroll.effect_x.stop()
        except Exception:
            pass
        try:
            self.sub_scroll.effect_x.value = 0
        except Exception:
            pass
        self.sub_scroll.scroll_x = 0
        try:
            self.sub_scroll.update_from_scroll()
        except Exception:
            pass

    def invalidate_stats(self):
        self.stats_data = None
        self._stats_loaded = False
    
    def set_category(self, cat):
        if self.current_cat == cat:
            return
        if hasattr(self, "joueurs_par_categorie"):
            self.joueurs_par_categorie = None
        if hasattr(self, "cache_membres_list"):
            self.cache_membres_list = None
        # Les statistiques appartiennent à la catégorie précédente.
        # On les invalide avant de changer de catégorie.
        self.invalidate_stats()
        self.scroll_content.clear_widgets()
        self.current_cat = cat
        self.current_sub_tab = "CALENDRIER"
        self._reset_sub_scroll_after_category = True
        anim = Animation(opacity=0,duration=0.1)
        def on_complete(*args):
            self.update_ui()
            self.scroll_content.opacity = 0
            Animation(opacity=1,duration=0.15).start(self.scroll_content)
        anim.bind(on_complete=on_complete)
        anim.start(self.scroll_content)

    def set_sub_tab(self, sub):
        sub = str(sub or "").upper()
    
        if sub == "NOTIFICATIONS":
            sub = "CALENDRIER"
        if self.current_sub_tab == sub:
            return
        ancien_sub_tab = self.current_sub_tab
        # ------------------------------------------
        # Changement vers STATS
        # ------------------------------------------
        if sub == "STATS" and ancien_sub_tab != "STATS":
            self.invalidate_stats()
        self.current_sub_tab = sub
        anim = Animation(opacity=0,duration=0.1)
        def on_complete(*args):
            self.update_ui()
            Animation(opacity=1,duration=0.1).start(self.scroll_content)
        anim.bind(on_complete=on_complete)
        anim.start(self.scroll_content)

    def verify_and_load(self, cat_info, path, target_cat, session_id):
        url = (
            f"https://docs.google.com/uc?"
            f"id={cat_info.get('file_id')}&export=download"
        )
        try:
            is_windows = (platform == "win")
            r = requests.get(url,timeout=10,verify=not is_windows)
            if r.status_code == 200:
                if (
                    not os.path.exists(path)
                    or hashlib.md5(
                        open(path, "rb").read()
                    ).hexdigest()
                    != hashlib.md5(r.content).hexdigest()
                ):
                    with open(path, "wb") as f:
                        f.write(r.content)
    
        except Exception as e:
            logging.error(f"Erreur telechargement: {e}")
        data = cat_info.copy()
        if os.path.exists(path):
            try:
                with open(path,"r",encoding="utf-8") as f:
                    yaml_data = yaml.safe_load(f) or {}
                data.update(yaml_data)
            except Exception as e:
                logging.error(f"Erreur YAML: {e}")
        
        if session_id != self._vestiaire_session_id:
            return
    
        self._cache_data[target_cat] = data
        if target_cat == self.current_cat:
            Clock.schedule_once(
                lambda dt: (
                    self.fetch_convocations_from_firebase(data)
                    if self.current_sub_tab == "CALENDRIER"
                    else self.render_content(data)
                ),
                0
            )
    
    def fetch_membres_async(self, on_success_callback=None):
        """Charge les données des membres et met à jour le profil & les rôles en arrière-plan."""
        app = App.get_running_app()
        nom_connecte = str(app.config.get("User", "nom_parent", fallback="")).strip().lower() if (app and hasattr(app, "config")) else ""
        cat = self.current_cat
        headers = self.get_user_header() if hasattr(self, "get_user_header") else {}
    
        def _worker():
            joueurs_cat = {}
            membres_list = []
            role_mis_a_jour = None
            try:
                url = "https://fcvv-api.onrender.com/users"
                params = {"categorie": cat}
                r = requests.get(url, params=params, headers=headers, timeout=10, verify=(platform != "win"))
                if r.status_code == 200:
                    data = r.json()
                    membres_list = data if isinstance(data, list) else data.get("users", []) if isinstance(data, dict) else []
                    for membre in membres_list:
                        if isinstance(membre, dict) and str(membre.get("nom", "")).strip().lower() == nom_connecte:
                            joueurs = membre.get("joueurs_par_categorie", {})
                            joueurs_cat = joueurs if isinstance(joueurs, dict) else {}
                            
                            # Récupérer également le rôle actualisé retourné par le serveur
                            role_mis_a_jour = membre.get("role", None)
                            break
            except Exception as e:
                print(f"Erreur API async: {e}")
    
            def _update_ui(dt):
                self.joueurs_par_categorie = joueurs_cat
                self.cache_membres_list = membres_list
                # Mise à jour synchronisée du rôle de l'utilisateur dans l'application si disponible
                if app and role_mis_a_jour and hasattr(app, "set_role_for_cat"):
                    app.set_role_for_cat(cat, role_mis_a_jour)
                if on_success_callback:
                    on_success_callback(membres_list)
            Clock.schedule_once(_update_ui, 0)
        threading.Thread(target=_worker, daemon=True).start()
    
    def envoyer_update_performance(self, categorie, payload):
        """Envoie les performances mises à jour vers FastAPI puis Firestore."""
        app = App.get_running_app()
        nom_parent = ""
        if app and hasattr(app, "config"):
            try:
                nom_parent = app.config.get("User","nom_parent",fallback="")
            except Exception:
                nom_parent = ""
        # Fallback sur les attributs existants de l'application
        if not nom_parent and app:
            nom_parent = getattr(app, "nom_parent", "") or ""
        if not nom_parent:
            nom_parent = getattr(self, "nom_parent_actuel", "") or ""
        nom_parent = str(nom_parent).strip()
        categorie = str(categorie or "").strip()
        if not categorie:
            print(
                "[PERF API ERROR] Categorie/equipe absente. "
                "Sauvegarde annulee."
            )
            return
        if not nom_parent:
            print(
                "[PERF API ERROR] nom_parent absent. "
                "Impossible d'identifier l'utilisateur connecte."
            )
            return
        if not isinstance(payload, dict):
            print(
                f"[PERF API ERROR] Payload invalide : "
                f"{type(payload).__name__}"
            )
            return
        # ---------------------------------------------------------
        # Copie du payload pour éviter toute modification concurrente
        # ---------------------------------------------------------
        payload = dict(payload)
    
        def task():
            url = (
                "https://fcvv-api.onrender.com/"
                f"stats/performance/{categorie}"
            )
    
            headers = {"nom_parent": nom_parent,"Content-Type": "application/json",}
            try:
                is_windows = (platform == "win")
                print(f"[PERF API] POST {url}")
                res = requests.post(url,json=payload,headers=headers,timeout=10,verify=not is_windows)
                print(
                    f"[PERF API] Reponse serveur : "
                    f"{res.status_code} - {res.text}"
                )
                if res.status_code == 200:
                    print(
                        "[PERF API SUCCESS] "
                        "Performances enregistrees dans Firestore."
                    )
                else:
                    print(
                        f"[PERF API ERROR] "
                        f"{res.status_code} - {res.text}"
                    )
            except requests.exceptions.Timeout:
                print(
                    "[PERF API ERROR] Timeout lors de la connexion "
                    "au serveur FastAPI."
                )
            except requests.exceptions.RequestException as e:
                print(f"[PERF API REQUEST EXCEPTION] {e}")
            except Exception as e:
                print(f"[PERF API EXCEPTION] {e}")
    
        threading.Thread(target=task,daemon=True).start()
    
    def open_url(self, url):
        Clock.schedule_once(lambda dt: self._open_url(url))

    def _open_url(self, target_url):
        try:
            if platform == "ios":
                from pyobjus import autoclass

                UIApplication = autoclass("UIApplication")
                NSURL = autoclass("NSURL")
                
                nsurl = NSURL.URLWithString_(target_url)
                app_instance = UIApplication.sharedApplication()
                
                # Méthode moderne recommandée pour iOS
                app_instance.openURL_options_completionHandler_(nsurl, None, None)
            else:
                webbrowser.open(target_url)

        except Exception as e:
            print(f"Erreur ouverture URL : {e}")
    
    def on_leave(self):
        if platform == "ios":
            Window.softinput_mode = ""
    
    
    def render_content(self, data):
        if platform == "ios":
            if self.current_sub_tab in ("MESSAGES", "CHAT"):
                Window.softinput_mode = "below_target"
            else:
                Window.softinput_mode = ""
        self.scroll_content.clear_widgets()
        self.scroll_content.scroll_y = 1
        fs = get_user_font_size()
        stats_debug = getattr(self, "stats_data", None)
        def EtatLabel(text, **kwargs):
            # Dictionnaire des valeurs par défaut
            params = {"italic": True,"font_size": f"{fs}sp","color": (1, 1, 1, 0.65),"halign": "center","valign": "middle","size_hint_y": None,"height": dp(60),}
            # Les arguments passés à l'appel écrasent ou complètent les défauts
            params.update(kwargs)
            return Label(text=text, **params)
        
        def SectionTitle(text, **kwargs):
            params = {"text": f"[b]{text}[/b]","markup": True,"color": self.YELLOW,"size_hint_y": None,"height": dp(45),"font_size": f"{fs + 4}sp",}
            params.update(kwargs)
            return Label(**params)

        if self.current_sub_tab == "MESSAGES":
            self.scroll_content.do_scroll_y = False
            self.scroll_content.add_widget(ChatView(categorie=self.current_cat, screen_instance=self, size_hint=(1, 1)))
            if hasattr(self, "check_fab_visibility"): self.check_fab_visibility()
            return

        if self.current_sub_tab == "CHAT":
            self.scroll_content.do_scroll_y = False
            self.scroll_content.add_widget(EchangeView(categorie=self.current_cat, screen_instance=self, size_hint=(1, 1)))
            if hasattr(self, "check_fab_visibility"): self.check_fab_visibility()
            return

        self.scroll_content.do_scroll_y = True
        layout = BoxLayout(orientation="vertical", padding=dp(20), spacing=dp(20), size_hint_y=None, opacity=0)
        layout.bind(minimum_height=layout.setter("height"))
        app = App.get_running_app()
        role = app.get_role_for_cat(self.current_cat) if hasattr(app, "get_role_for_cat") else "PARENT"

        if self.current_sub_tab == "CALENDRIER":
            active_cat = self.current_cat
            if getattr(self, "_populate_event", None):
                self._populate_event.cancel()
                self._populate_event = None
            if not (calendrier := data.get("calendrier", {})):
                layout.add_widget(
                    InfoCard(text="Aucun événement à venir pour le moment."))
            else:
                aujourd_hui = datetime.now().date()
                evenements_a_venir = []
                evenements_passes = {}
                mois_fr = ["","JANVIER","FEVRIER","MARS","AVRIL","MAI","JUIN","JUILLET","AOUT","SEPTEMBRE","OCTOBRE","NOVEMBRE","DECEMBRE"]
                for match_id, match_info in calendrier.items():
                    raw_date = str(match_info.get("date", "")).strip()
                    parsed_dt = None
                    for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"):
                        try:
                            parsed_dt = datetime.strptime(raw_date,fmt).date()
                            break
                        except ValueError:
                            continue
                    if parsed_dt:
                        if parsed_dt >= aujourd_hui:
                            evenements_a_venir.append((parsed_dt, match_id, match_info))
                        else:
                            cle_mois = (
                                f"{mois_fr[parsed_dt.month]} "
                                f"{parsed_dt.year}"
                            )
                            evenements_passes.setdefault(cle_mois,[]).append((parsed_dt, match_id, match_info))
                    else:
                        evenements_a_venir.append((datetime.max.date(), match_id, match_info))
        
                contenu_a_afficher = []
        
                if evenements_a_venir:
                    contenu_a_afficher.append(("TITLE", "À venir..."))
        
                    for _, m_id, m_info in sorted(evenements_a_venir,key=lambda x: x[0]):
                        contenu_a_afficher.append(("EVENT", m_id, m_info))
        
                for mois_annee in sorted(evenements_passes.keys(),reverse=True):
                    contenu_a_afficher.append(("TITLE", mois_annee))
                    for _, m_id, m_info in sorted(evenements_passes[mois_annee],key=lambda x: x[0],reverse=True):
                        contenu_a_afficher.append(("EVENT", m_id, m_info))
        
                def stream_calendrier(items, batch_size=4):
                    total = len(items)
                    def add_batch(index, *args):
                        if self.current_sub_tab != "CALENDRIER":
                            self._populate_event = None
                            return
                        fin = min(index + batch_size, total)
                        for i in range(index, fin):
                            item = items[i]
                            if item[0] == "TITLE":
                                layout.add_widget(SectionTitle(item[1]))
                            else:
                                _, m_id, m_info = item
                                layout.add_widget(EventCard(match_id=m_id,match_data=m_info,categorie=active_cat))
        
                        if fin < total:
                            self._populate_event = (Clock.schedule_once(lambda dt: add_batch(fin),0))
                        else:
                            layout.add_widget(Widget(size_hint_y=None, height=dp(80)))
                            self._populate_event = None
                    self._populate_event = (Clock.schedule_once(lambda dt: add_batch(0),0))
                stream_calendrier(contenu_a_afficher,batch_size=4)

        elif self.current_sub_tab == "SAISON":
            layout.add_widget(SectionTitle("CALENDRIER & CLASSEMENT"))
            if not (calendrier_saison := data.get("calendrier_saison", {})):
                layout.add_widget(EtatLabel("Aucune donnée saison trouvée."))
            else:
                for nom_eq, infos_eq in calendrier_saison.items():
                    layout.add_widget(Label(text=f"[b]{nom_eq.upper()}[/b]", markup=True, size_hint_y=None, height=dp(40), font_size=f"{fs-2}sp"))
                    for label, url_key in [("Calendrier", "calendrier"), ("Classement", "classement")]:
                        if (url := infos_eq.get("liens_fff", {}).get(url_key)) and url.startswith("http"):
                            btn = Button(text=label, size_hint_y=None, height=dp(50), font_size=f"{fs*0.8}sp")
                            # Utilisation de self.open_url pour le routage sécurisé iOS/Android/Desktop
                            btn.bind(on_release=lambda _, u=url: self.open_url(u))
                            layout.add_widget(btn)

            # 🔥 AJOUT DE L'ESPACE DE SÉCURITÉ EN FIN DE LISTE SAISON
            layout.add_widget(Widget(size_hint_y=None, height=dp(80)))

        elif self.current_sub_tab == "EQUIPE":
            layout.add_widget(SectionTitle("EFFECTIF COMPLET"))
            joueurs = sorted(data.get("tous_les_joueurs", []), key=lambda j: (j.get("nom", "").strip().upper(), j.get("prenom", "").strip().upper()))
            if not joueurs:
                layout.add_widget(EtatLabel("Aucun joueur enregistré."))
            else:
                if hasattr(self, "_populate_event") and self._populate_event: self._populate_event.cancel()

                def stream_joueurs(joueurs_list, batch_size=5):
                    total = len(joueurs_list)
                    def add_batch(index_actuel, *args):
                        if self.current_sub_tab != "EQUIPE":
                            self._populate_event = None; return
                        fin = min(index_actuel + batch_size, total)
                        for idx in range(index_actuel, fin):
                            layout.add_widget(JoueurCardItem(joueur_data=joueurs_list[idx], index=idx + 1, callback_clic=self.ouvrir_details_joueur))
                        
                        if fin < total:
                            self._populate_event = Clock.schedule_once(lambda dt: add_batch(fin), 0)
                        else:
                            # 🔥 FIN DU CHARGEMENT DE TOUS LES JOUEURS : On ajoute l'espace de sécurité en bas
                            from kivy.uix.widget import Widget
                            layout.add_widget(Widget(size_hint_y=None, height=dp(80)))
                            self._populate_event = None

                    self._populate_event = Clock.schedule_once(lambda dt: add_batch(0), 0)
                stream_joueurs(joueurs)


        elif self.current_sub_tab == "STATS":
            stats = getattr(self, "stats_data", None)
            if (
                stats is None
                and not getattr(self, "_stats_fetching", False)
                and not getattr(self, "_stats_loaded", False)
            ):
                self._stats_fetching = True
                self.fetch_stats_async(mark_loaded=True)
            if stats is None:
                etat = EtatLabel(text="Chargement des statistiques...",size_hint_y=None,height=dp(60),font_size=f"{fs}sp")
                etat.bind(size=lambda l, sz: setattr(l, "text_size", sz))
                layout.add_widget(etat)
                layout.opacity = 1
                self.scroll_content.add_widget(layout)
                return
            tot_e = stats.get("nombre_entrainements", 0)
            tot_m = stats.get("nombre_matchs", 0)
            # Sécurité si les valeurs arrivent sous forme de None
            tot_e = tot_e or 0
            tot_m = tot_m or 0
            total_evenements = tot_e + tot_m
            
            stats_dict = {
                str(j.get("nom", "")).strip().lower(): j
                for j in stats.get("joueurs", [])
            }

            
            joueurs_stats = []
            for j_eq in data.get("tous_les_joueurs", []):
            
                # Exclure les dirigeants du tableau des statistiques
                if not isinstance(j_eq, dict):
                    continue
            
                poste = str(j_eq.get("poste", "")).strip().casefold()
                if poste == "dirigeant":
                    continue
            
                nom = str(j_eq.get("nom", "")).strip()
                prenom = str(j_eq.get("prenom", "")).strip()
                nom_complet = (
                    f"{nom} {prenom}".strip()
                    or nom
                    or "Inconnu"
                )
                
                # ID potentiel du joueur pour la correspondance
                j_id = j_eq.get("id") or nom_complet.lower().replace(" ", "_")

                # Recherche des statistiques existantes dans stats_dict (par nom complet, nom simple ou ID)
                joueur_stats = (
                    stats_dict.get(nom_complet.lower())
                    or stats_dict.get(nom.lower())
                    or next((s for s in stats.get("joueurs", []) if s.get("joueur_id") == j_id), None)
                )

                # <--- LA SOLUTION : Si le joueur n'a aucune stat renvoyée par l'API, on crée une structure de base vide --->
                if not joueur_stats:
                    joueur_stats = {
                        "id": j_id,
                        "nom": nom_complet,
                        "entrainements": 0,
                        "matchs": 0,
                        "buts": 0,
                        "passes_decisives": 0,
                        "titularisations": 0,
                        "minutes_jouees": 0,
                        "cartons_jaunes": 0,
                        "cartons_rouges": 0,
                        "lavage_maillot": 0,
                        "collation": 0
                    }

                # BASE OFFICIELLE : On part de j_eq pour ne perdre aucun joueur (même sans parent)
                joueur = dict(j_eq)
                
                # On met à jour avec les stats trouvées ou créées par défaut
                joueur.update(joueur_stats)
                
                # S'assurer que le nom et l'équipe/catégorie sont toujours présents
                joueur["nom"] = nom_complet
                
                # C'EST ICI QU'ON FORCE LA CATEGORIE GLOBALE SI ELLE EST ABSENTE
                categorie_globale = data.get("categorie") or "Principal"
                if not joueur.get("equipe"):
                    joueur["equipe"] = categorie_globale
                if not joueur.get("categorie"):
                    joueur["categorie"] = categorie_globale

                # Si le joueur n'a pas de stats de présence, on initialise à 0
                joueur["entrainements"] = joueur.get("entrainements", 0) or 0
                joueur["matchs"] = joueur.get("matchs", 0) or 0
                
                # S'assurer que les performances numériques existent
                for champ in ["buts", "passes_decisives", "titularisations", "minutes_jouees", "cartons_jaunes", "cartons_rouges","lavage_maillot","collation"]:
                    joueur[champ] = joueur.get(champ, 0) or 0

                joueur["entrainements_total"] = tot_e
                joueur["matchs_total"] = tot_m
                joueur["total_present"] = (joueur["entrainements"] + joueur["matchs"])
                joueur["total_evenements"] = total_evenements
                
                if total_evenements > 0:
                    joueur["taux_assiduite"] = (joueur["total_present"] / total_evenements)
                else:
                    joueur["taux_assiduite"] = 0
                    
                joueurs_stats.append(joueur)
                
            layout.add_widget(SectionTitle(text="STATISTIQUES DE PRÉSENCE"))
            resume = Label(
                text=(
                    f"Entraînements : [b]{tot_e}[/b]"
                    f"    •    "
                    f"Matchs : [b]{tot_m}[/b]"
                ),
                markup=True,
                size_hint_y=None,
                height=dp(45),
                font_size=f"{fs}sp",
                color=(1, 1, 1, 1),
                halign="left",
                valign="middle"
            )
        
            resume.bind(size=lambda l, sz: setattr(l, "text_size", sz))
            layout.add_widget(resume)
            if not joueurs_stats:
                etat_vide = EtatLabel(text="Aucune statistique disponible.",size_hint_y=None,height=dp(60),font_size=f"{fs}sp")
                etat_vide.bind(size=lambda l, sz: setattr(l, "text_size", sz))
                layout.add_widget(etat_vide)
                layout.opacity = 1
                self.scroll_content.add_widget(layout)
                return
        
            sorted_joueurs = sorted(joueurs_stats,key=lambda x: (-x.get("taux_assiduite", 0),-x.get("total_present", 0),str(x.get("nom", "")).lower()))
            for rang, joueur in enumerate(sorted_joueurs, start=1):
                joueur["rang"] = rang
            layout.add_widget(StatsTableRow(joueur={},fs=fs,header=True))
            for joueur in sorted_joueurs:
                layout.add_widget(StatsTableRow(joueur=joueur,fs=fs,header=False))
            
            layout.add_widget(Widget(size_hint_y=None, height=dp(80)))
            
            layout.opacity = 1
            # Le ScrollView PRINCIPAL de la page gère maintenant
            # le défilement de toute la liste.
            self.scroll_content.add_widget(layout)
            if hasattr(self, "check_fab_visibility"): self.check_fab_visibility()
            return
        
        elif self.current_sub_tab == "DOCS":
            layout.add_widget(SectionTitle("DOCUMENTS UTILES"))
            if not (docs := [d for d in data.get("documents", []) if d.get("nom")]):
                layout.add_widget(EtatLabel("Aucun document disponible pour le moment."))
            else:
                for doc in docs:
                    btn = Button(text=doc.get("nom"), size_hint_y=None, height=dp(60), font_size=f"{fs*0.8}sp")
                    if url := doc.get("url"): 
                        # Utilisation de self.open_url pour le routage sécurisé iOS/Android/Desktop
                        btn.bind(on_release=lambda _, u=url: self.open_url(u))
                    else: 
                        btn.disabled = True
                        btn.text += " (Lien invalide)"
                    layout.add_widget(btn)

        elif self.current_sub_tab == "MEMBRES":
            layout.add_widget(SectionTitle("LISTE DES MEMBRES"))
            if getattr(self, "_populate_event", None):
                self._populate_event.cancel()
                self._populate_event = None

            # Si le cache des membres n'est pas encore présent, on le charge de manière asynchrone
            if not getattr(self, "cache_membres_list", None):
                layout.add_widget(EtatLabel("Chargement des membres..."))
                self.fetch_membres_async(on_success_callback=lambda m: self.render_content(data) if self.current_sub_tab == "MEMBRES" else None)
                self.scroll_content.add_widget(layout)
                layout.opacity = 1
                return

            membres_list = getattr(self, "cache_membres_list", [])
            if not membres_list:
                layout.add_widget(EtatLabel("Aucun membre trouvé pour cette catégorie."))
            else:
                def create_membre_card(membre, idx):
                    nom_parent, role_membre = membre.get("nom", "Inconnu"), membre.get("role", "PARENT")
                    joueurs_cat = membre.get("joueurs_par_categorie", {}).get(self.current_cat, []) if isinstance(membre.get("joueurs_par_categorie", {}), dict) else []
                    joueurs_cat = [str(j).strip() for j in (joueurs_cat if isinstance(joueurs_cat, list) else []) if j]
                    joueurs_str = ", ".join(joueurs_cat) if joueurs_cat else "Aucun joueur associé"
                    
                    card = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(5), size_hint_y=None)
                    with card.canvas.before:
                        Color(0.95, 0.95, 0.95, 1)
                        card.bg_rect = RoundedRectangle(pos=card.pos, size=card.size, radius=[dp(8)])
                    card.bind(pos=lambda c, p: setattr(c.bg_rect, "pos", p), size=lambda c, s: setattr(c.bg_rect, "size", s))
                    
                    role_display = f" - {role_membre}" if str(role_membre).upper() == "ADMIN" else ""
                    lbl_membre = Label(text=f"[color=111111][b]{idx}. {nom_parent}[/b]{role_display}\n[size={fs - 2}sp]Joueur(s) : {joueurs_str}[/size][/color]", markup=True, font_size=f"{fs}sp", halign="left", valign="middle", size_hint_y=None)
                    card.add_widget(lbl_membre)
        
                    def update_card_height(card_widget, width):
                        if width > 0:
                            lbl_membre.text_size = (max(1, width - dp(24)), None)
                            lbl_membre.texture_update()
                            lbl_membre.height = lbl_membre.texture_size[1]
                            card_widget.height = lbl_membre.height + dp(24)
        
                    card.bind(width=update_card_height)
                    Clock.schedule_once(lambda dt: update_card_height(card, card.width), 0)
                    return card
        
                def stream_membres(membres, batch_size=5):
                    total = len(membres)
                    def add_batch(index_actuel, *args):
                        if self.current_sub_tab != "MEMBRES":
                            self._populate_event = None
                            return
                        fin = min(index_actuel + batch_size, total)
                        for idx in range(index_actuel, fin):
                            layout.add_widget(create_membre_card(membres[idx], idx + 1))
                        
                        if fin < total:
                            self._populate_event = Clock.schedule_once(lambda dt: add_batch(fin), 0)
                        else:
                            # 🔥 FIN DU CHARGEMENT DE TOUS LES MEMBRES : On ajoute l'espace de sécurité en bas
                            layout.add_widget(Widget(size_hint_y=None, height=dp(80)))
                            self._populate_event = None

                    self._populate_event = Clock.schedule_once(lambda dt: add_batch(0), 0)
                stream_membres(membres_list, batch_size=5)

        elif self.current_sub_tab == "PROFIL":
            layout.add_widget(SectionTitle("MON PROFIL"))
            # 1. Si la donnée n'a JAMAIS été chargée
            if not hasattr(self, "joueurs_par_categorie") or self.joueurs_par_categorie is None:
                layout.add_widget(EtatLabel("Chargement des données du profil..."))
                
                def _on_profil_recupere(membres):
                    if self.current_sub_tab == "PROFIL":
                        self.render_content(data)

                self.fetch_membres_async(on_success_callback=_on_profil_recupere)
                self.scroll_content.add_widget(layout)
                layout.opacity = 1
                return

            # 2. Rendu de la carte profil une fois synchronisée
            mon_nom = app.config.get("User", "nom_parent", fallback="Inconnu") if hasattr(app, "config") else "Inconnu"
            joueurs_par_cat = getattr(self, "joueurs_par_categorie", {})
            if not isinstance(joueurs_par_cat, dict):
                joueurs_par_cat = {}
            joueurs_cat = joueurs_par_cat.get(self.current_cat, [])
            if not isinstance(joueurs_cat, list):
                joueurs_cat = []
            joueurs_cat = [str(j).strip() for j in joueurs_cat if str(j).strip()]
            # Détection COACH
            joueurs_normalises = [str(j).strip().upper() for j in joueurs_cat]
            est_coach = any(j == "COACH" or j.startswith("COACH_") for j in joueurs_normalises)
            # Enfants
            enfants = [j for j in joueurs_cat if not (str(j).strip().upper() == "COACH" or str(j).strip().upper().startswith("COACH_"))]
            # Rôle affiché
            role_affiche = {"PARENT": "NORMAL","ATTENTE": "ATTENTE","EXCLU": "EXCLU","ADMIN": "ADMIN"}.get(role.upper(), role)
            # Bloc d'affichage
            bloc_enfants = (
                "[b]Joueur associé :[/b] Aucun" if not enfants
                else f"[b]Joueur associé :[/b] {enfants[0]}" if len(enfants) == 1
                else "[b]Joueurs associés :[/b]\n" + "\n".join([f"  • {e}" for e in enfants])
            )
            hauteur_label = dp(140) if len(enfants) <= 1 else dp(140) + (len(enfants) * dp(20))
            layout.add_widget(
                Label(
                    text=(
                        f"[b]Utilisateur :[/b] {mon_nom}\n"
                        f"[b]Rôle principal :[/b] {role_affiche}\n"
                        f"[b]Catégorie active :[/b] {self.current_cat}\n"
                        f"{bloc_enfants}\n"
                        f"[b]Statut Coach :[/b] {'Oui' if est_coach else 'Non'}"
                    ),
                    markup=True,
                    font_size=f"{fs}sp",
                    size_hint_y=None,
                    height=hauteur_label
                )
            )
            layout.add_widget(Widget(size_hint_y=None, height=dp(25)))
            btn_logout = Button(
                text="Déconnexion de la catégorie",
                size_hint_y=None,
                height=dp(50),
                background_color=(0.8, 0.2, 0.2, 1),
                background_normal=""
            )
            btn_logout.bind(on_release=lambda _: self.logout_user())
            layout.add_widget(btn_logout)

        self.scroll_content.add_widget(layout)
        layout.opacity = 1
        if hasattr(self, "check_fab_visibility"): self.check_fab_visibility()
        Clock.schedule_once(lambda dt: self.scroll_content.canvas.ask_update(), 0.1)
        
    def ouvrir_details_joueur(self, joueur):
        fs = get_user_font_size()
        content = BoxLayout(orientation="vertical", padding=dp(20), spacing=dp(15))
        with content.canvas.before:
            Color(0.95, 0.95, 0.97, 1)
            content.bg_rect = RoundedRectangle(pos=content.pos, size=content.size, radius=[dp(15)])
        content.bind(pos=lambda o, v: setattr(content.bg_rect, 'pos', v), size=lambda o, v: setattr(content.bg_rect, 'size', v))
        nom_complet = f"{joueur.get('nom', '').upper()} {joueur.get('prenom', '')}"
        content.add_widget(Label(text=f"[b]{nom_complet}[/b]", markup=True, size_hint_y=None, height=dp(35), font_size=f"{fs+4}sp", color=(0.1, 0.1, 0.15, 1), halign="center"))
        avatar_source = 'assets/default_user.png'
        if (photo_url := joueur.get('photo_url') or joueur.get('photo', '')) and photo_url.startswith("http"):
            cache_dir = os.path.join(App.get_running_app().user_data_dir, "joueur_cache")
            local_path = os.path.join(cache_dir, f"joueur_{hashlib.md5(photo_url.encode('utf-8')).hexdigest()}.png")
            if os.path.exists(local_path) and os.path.getsize(local_path) > 0:
                avatar_source = local_path

        img_container = BoxLayout(size_hint=(None, None), size=(dp(120), dp(120)), pos_hint={"center_x": 0.5})
        img_container.add_widget(Image(source=avatar_source, fit_mode="contain"))
        content.add_widget(img_container)

        scroll = ScrollView(size_hint=(1, 1), bar_width=0)
        details_layout = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10), padding=dp(5))
        details_layout.bind(minimum_height=details_layout.setter("height"))

        licence = joueur.get('licence', 'Non renseignée')
        date_nais = joueur.get('date_naissance') or joueur.get('naissance') or 'Non renseignée'
        telephone = joueur.get('telephone') or joueur.get('tel') or 'Non renseigné'
        email = joueur.get('email') or 'Non renseigné'
        adresse = joueur.get('adresse') or 'Non renseignée'
        poste = joueur.get('poste') or joueur.get('position') or 'Non spécifié'
        lbl_details = Label(
            text=f"[b]Informations sportives :[/b]\n• Poste : {poste}\n• Numéro de licence : {licence}\n\n"
                 f"[b]Informations personnelles :[/b]\n• Date de naissance : {date_nais}\n• Adresse : {adresse}\n\n"
                 f"[b]Contacts :[/b]\n• Téléphone : {telephone}\n• Email : {email}",
            markup=True, font_size=f"{fs}sp", color=(0.2, 0.2, 0.25, 1), halign="left", valign="top", size_hint_y=None
        )
        lbl_details.bind(width=lambda s, w: setattr(s, 'text_size', (w, None)), texture_size=lambda s, t: setattr(s, 'height', t[1]))
        
        details_layout.add_widget(lbl_details)
        scroll.add_widget(details_layout)
        content.add_widget(scroll)

        btn_close = Button(text="Fermer", size_hint_y=None, height=dp(45), background_normal="", background_color=(0.15, 0.5, 0.8, 1), color=(1, 1, 1, 1), bold=True)
        content.add_widget(btn_close)

        self.joueur_popup = Popup(title="", title_size=0, content=content, size_hint=(0.9, 0.85), separator_height=0, background="", background_color=(0, 0, 0, 0.6))
        btn_close.bind(on_release=lambda _: self.joueur_popup.dismiss())
        self.joueur_popup.open()
    
    def logout_user(self):
        app = App.get_running_app()
        if not app or not (cat_id := str(self.current_cat or "").strip()): return
        anciennes_categories, joueurs_a_retirer = list(getattr(app, "authorized_vestiaires", [])), []
        if hasattr(app, "get_joueur_associe_pour_cat") and (res := app.get_joueur_associe_pour_cat(cat_id)):
            joueurs_a_retirer.extend(res if isinstance(res, list) else [x.strip() for x in str(res).split(",") if x.strip()])
        if not joueurs_a_retirer and hasattr(app, "roles") and isinstance(app.roles, dict):
            if isinstance(cat_role := app.roles.get(cat_id, {}) or app.roles.get(cat_id.lower(), {}), dict):
                v = cat_role.get("joueur", "") or cat_role.get("joueurs", "")
                joueurs_a_retirer.extend(v if isinstance(v, list) else [x.strip() for x in str(v).split(",") if x.strip()])
        if not joueurs_a_retirer and hasattr(app, "config") and app.config:
            for k in [f"{cat_id.lower()}_joueur", f"{cat_id}_joueur", f"joueur_{cat_id.lower()}", f"joueur_{cat_id}"]:
                val = app.config.get("Roles", k, fallback="") if app.config.has_option("Roles", k) else app.config.get("User", k, fallback="") if app.config.has_option("User", k) else ""
                if val:
                    joueurs_a_retirer.extend([x.strip() for x in val.split(",") if x.strip()]); break
        if not joueurs_a_retirer and hasattr(self, "get_joueurs_associes_pour_parent") and isinstance(res := self.get_joueurs_associes_pour_parent(), list):
            joueurs_a_retirer.extend([str(x).strip() for x in res if x])
        joueurs_a_retirer = list(set(str(j).strip() for j in joueurs_a_retirer if str(j).strip()))
        if hasattr(app, "authorized_vestiaires") and isinstance(app.authorized_vestiaires, list):
            app.authorized_vestiaires = [v for v in app.authorized_vestiaires if str(v).strip() != cat_id]
        if hasattr(app, "roles") and isinstance(app.roles, dict): app.roles.pop(cat_id, None)
        # 🟢 AJOUT : Nettoyer aussi la catégorie dans joueurs_par_categorie si elle existe
        if hasattr(app, "joueurs_par_categorie") and isinstance(app.joueurs_par_categorie, dict):
            app.joueurs_par_categorie.pop(cat_id, None)
        if hasattr(app, "config") and app.config:
            if app.config.has_section("Roles"):
                cat_lower, pfx = cat_id.lower(), f"{cat_id.lower()}_"
                for opt in list(app.config.options("Roles")):
                    if opt.lower() == cat_lower or opt.lower().startswith(pfx): app.config.remove_option("Roles", opt)

            for k in [f"joueur_{cat_id.lower()}", f"joueur_{cat_id}", f"{cat_id.lower()}_joueur", f"{cat_id}_joueur"]:
                if app.config.has_option("User", k): app.config.remove_option("User", k)
            if app.config.has_section("User"): app.config.set("User", "authorized_list", ",".join(getattr(app, "authorized_vestiaires", [])))
            app.config.write()

        if hasattr(app, "gerer_abonnements_fcm"):
            try: app.gerer_abonnements_fcm(getattr(app, "authorized_vestiaires", []), anciennes_categories)
            except Exception as e: print(f"[DEBUG] Erreur desabonnement FCM : {e}")

        def _sync_firebase_unregister():
            try:
                user_nom = ""
                if hasattr(app, "config") and app.config:
                    user_nom = app.config.get("User", "nom_parent", fallback="") or app.config.get("User", "nom", fallback="")
                if not user_nom and hasattr(app, "user_nom"): user_nom = app.user_nom
                if not user_nom: return print("[FIREBASE] Annulation : Aucun nom d'utilisateur trouve pour la desinscription.")

                headers = self.get_user_header() if hasattr(self, "get_user_header") else {"Content-Type": "application/json"}
                is_windows = (platform == 'win')
                res = requests.post("https://fcvv-api.onrender.com/users/unregister", json={"nom": user_nom, "categorie": cat_id, "joueurs_a_retirer": joueurs_a_retirer}, headers=headers, timeout=10, verify=not is_windows)
                print(f"[FIREBASE] Succes unregister : {res.json()}" if res.status_code == 200 else f"[FIREBASE] Erreur unregister ({res.status_code}) : {res.text}")
            except Exception as e: print(f"[FIREBASE] Erreur lors de l'appel /users/unregister : {e}")
        threading.Thread(target=_sync_firebase_unregister, daemon=True).start()
        self.current_cat = None

        def _changer_ecran(dt):
            try:
                # 🟢 AJOUT : Reconstruire le menu dynamique avec les catégories restantes
                if hasattr(app, "root") and hasattr(app.root, "rebuild_menu"):
                    app.root.rebuild_menu()
                # Redirection vers l'écran approprié
                if hasattr(app, "root") and hasattr(app.root, "switch_screen"):
                    app.root.switch_screen("home" if getattr(app, "authorized_vestiaires", []) else "login_vestiaire")
            except Exception as e: 
                print(f"[ERROR] Impossible de changer d'ecran ou reconstruire le menu : {e}")
        Clock.schedule_once(_changer_ecran, 0)

    def get_joueurs_associes_pour_parent(self, categorie_cible=None):
        app = App.get_running_app()
        cat = categorie_cible or self.current_cat
        # 1. On récupère en priorité le joueur associé enregistré localement pour cette catégorie
        joueur_stocke = app.get_joueur_associe_pour_cat(cat) if hasattr(app, "get_joueur_associe_pour_cat") else ""
        if joueur_stocke:
            # Si c'est une chaîne avec des virgules (ex: "Enfant 1, Enfant 2"), on la découpe pour voir si c'est ça qui bloque
            if isinstance(joueur_stocke, str) and "," in joueur_stocke:
                liste_decoupee = [j.strip() for j in joueur_stocke.split(",") if j.strip()]
                return liste_decoupee
            return [joueur_stocke]
        # 2. Fallback de sécurité si l'admin n'a pas d'enfant direct lié mais le rôle ADMIN
        role = app.get_role_for_cat(self.current_cat) if hasattr(app, "get_role_for_cat") else "PARENT"
        if role == "ADMIN":
            cat_data = self._cache_data.get(self.current_cat, {})
            tous_les_joueurs = cat_data.get("tous_les_joueurs", [])
            admin_joueurs = [f"{j.get('nom', '').upper()} {j.get('prenom', '')}" for j in tous_les_joueurs]
            return admin_joueurs
        return []
    
    def get_user_header(self):
        app = App.get_running_app()
        nom = app.config.get("User", "nom_parent", fallback="").strip() if hasattr(app, "config") else ""
        return {"nom_parent": nom or "anonymous"}

    def ouvrir_gestion_convocations(self, match_id, match_info):
        # Fait le lien avec l'Event Manager propre
        EventManager.ouvrir_formulaire(self, match_id, match_info)

    def supprimer_convocation(self, nom_match):
        target_cat = self.current_cat
        def do_delete():
            try:
                is_windows = (platform == "win")
                headers = self.get_user_header()
                api_url = "https://fcvv-api.onrender.com"
                try:
                    res_stats = requests.delete(
                        f"{api_url}/stats/historique/evenement/{target_cat}/{nom_match}",
                        headers=headers,
                        timeout=10,
                        verify=not is_windows
                    )
                    if res_stats.status_code == 200:
                        print(
                            f"[STATS] Historique sauvegarde avant suppression : "
                            f"{target_cat}/{nom_match}"
                        )
                    else:
                        print(
                            f"[STATS] Impossible de sauvegarder la suppression "
                            f"({res_stats.status_code}) : {res_stats.text}"
                        )
                except Exception as e:
                    print(
                        f"[STATS] Erreur historique suppression : {e}"
                    )
                # ---------------------------------------------------------
                # 2. Suppression EXISTANTE de la convocation
                # ---------------------------------------------------------
                res = requests.delete(f"{api_url}/convocations/delete/{target_cat}/{nom_match}",headers=headers,timeout=10,verify=not is_windows)
                if res.status_code == 200:
                    cat_data = self._cache_data.get(target_cat,{})
                    cat_data.get("calendrier",{}).pop(nom_match, None)
    
                    def actualiser(dt):
                        if popup := getattr(self,"convoc_admin_popup",None):
                            try:
                                popup.dismiss()
                            except Exception:
                                pass
                        if self.current_cat == target_cat:
                            self.fetch_convocations_from_firebase(cat_data)
                            self.verifier_et_ouvrir_admin()
                    Clock.schedule_once(actualiser)
                else:
                    print(
                        f"Erreur suppression ({res.status_code}) : "
                        f"{res.text}"
                    )
            except Exception as e:
                print(f"Erreur suppression : {e}")
    
        threading.Thread(target=do_delete,daemon=True).start()

    def sauvegarder_tout_match(self,match_id,fields,checkboxes,popup_instance=None):
        if not (nom_equipe := match_id.strip()):
            return
        date_val = fields["Date"].text.strip()
        try:
            datetime.strptime(date_val,"%d/%m/%Y")
        except ValueError:
            return Popup(
                title="Erreur",
                content=Label(
                    text=(
                        "Format de date invalide !\n"
                        "Utilisez JJ/MM/AAAA"
                    )
                ),
                size_hint=(0.7, 0.3)
            ).open()
    
        liste_joueurs = [
            {
                "nom": cb.nom_joueur,
                "prenom": cb.prenom_joueur,
                "est_manuel": False
            }
            for cb in checkboxes
            if cb.active
        ]
        data = {
            "adversaire": fields["Adversaire"].text.strip(),
            "date": date_val,
            "heure_rdv": fields["Heure RDV"].text.strip(),
            "heure_match": fields["Heure Match"].text.strip(),
            "lieu": fields["Lieu"].text.strip(),
            "entraineurs": fields["Entraineurs"].text.strip(),
            "joueurs_convoques": liste_joueurs,
            "sondage_actif": True
        }
    
        target_cat = self.current_cat
        def do_save():
            try:
                is_windows = (platform == "win")
                headers = self.get_user_header()
                api_url = "https://fcvv-api.onrender.com"
                # ---------------------------------------------------------
                # 1. Fonctionnement EXISTANT
                # ---------------------------------------------------------
                res = requests.put(
                    f"{api_url}/convocations/update/"
                    f"{target_cat}/{nom_equipe}",
                    json=data,
                    headers=headers,
                    timeout=10,
                    verify=not is_windows
                )
                if res.status_code != 200:
                    print(
                        f"Erreur sauvegarde match "
                        f"({res.status_code}) : {res.text}"
                    )
                    return
                print(
                    f"[CONVOCATION] Sauvegarde reussie : "
                    f"{target_cat}/{nom_equipe}"
                )
                # ---------------------------------------------------------
                # 2. NOUVEAU : sauvegarde de l'événement dans l'historique
                # ---------------------------------------------------------
                try:
                    res_stats = requests.post(
                        f"{api_url}/stats/historique/evenement/"
                        f"{target_cat}/{nom_equipe}",
                        headers=headers,
                        timeout=10,
                        verify=not is_windows
                    )
                    if res_stats.status_code == 200:
                        print(
                            f"[STATS] Evenement archive : "
                            f"{target_cat}/{nom_equipe}"
                        )
                    else:
                        print(
                            f"[STATS] Erreur archivage evenement "
                            f"({res_stats.status_code}) : "
                            f"{res_stats.text}"
                        )
                except Exception as e:
                    print(f"[STATS] Erreur appel historique evenement : {e}")
                # ---------------------------------------------------------
                # 3. Rafraîchissement EXISTANT
                # ---------------------------------------------------------
                Clock.schedule_once(lambda dt:self.fetch_convocations_from_firebase(self._cache_data.get(target_cat,{})))
                if popup_instance:
                    Clock.schedule_once(lambda dt: popup_instance.dismiss())
    
            except Exception as e:
                print(f"Erreur sauvegarde match : {e}")
    
        threading.Thread(target=do_save,daemon=True).start()
