from kivy.uix.floatlayout import FloatLayout
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup
from kivy.uix.spinner import Spinner
from kivy.uix.scrollview import ScrollView
from kivy.uix.checkbox import CheckBox
from kivy.uix.label import Label
from kivy.uix.image import Image
from kivy.resources import resource_find
from pathlib import Path
from kivy.graphics import Color, Rectangle, Line, RoundedRectangle, Mesh, Ellipse
from kivy.uix.textinput import TextInput
from kivy.uix.behaviors import ButtonBehavior
from kivy.metrics import dp
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Rotate, PushMatrix, PopMatrix

import math
from math import atan2, degrees

# Style commun à la fenêtre d’édition de l’événement.
VERT = (.15, .65, .35, 1)
TEXTE = (.1, .1, .15, 1)
ECHELLE_MAILLOT = 0.95  # < 1.0 pour réduire, > 1.0 pour agrandir

def fond_arrondi(widget, couleur, rayon=15):
    with widget.canvas.before:
        Color(*couleur)
        rectangle = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[dp(rayon)])
    def ajuster(*_):
        rectangle.pos = widget.pos
        rectangle.size = widget.size
    widget.bind(pos=ajuster, size=ajuster)
    return widget

class CaseVisible(CheckBox):
    """Case contrastée, indépendante des textures blanches du thème Kivy."""
    def __init__(self, **kwargs):
        kwargs.update(background_checkbox_normal='', background_checkbox_down='',
                      color=(0, 0, 0, 0))
        super().__init__(**kwargs)
        with self.canvas.after:
            self.couleur_case = Color(1, 1, 1, 1)
            self.case = RoundedRectangle(pos=(0, 0), size=(0, 0), radius=[dp(3)])
            self.couleur_bord = Color(.22, .30, .25, 1)
            self.bord_case = Line(rectangle=(0, 0, 1, 1), width=1.2)
            self.couleur_coche = Color(1, 1, 1, 0)
            self.coche = Line(points=[0, 0, 1, 1], width=1.7)
        self.bind(pos=self.dessiner_case, size=self.dessiner_case, active=self.dessiner_case)
        self.dessiner_case()

    def dessiner_case(self, *_):
        d = min(dp(22), self.width * .75, self.height * .75)
        x, y = self.center_x - d/2, self.center_y - d/2
        self.couleur_case.rgba = VERT if self.active else (1, 1, 1, 1)
        self.case.pos, self.case.size = (x, y), (d, d)
        self.bord_case.rectangle = (x, y, d, d)
        self.couleur_coche.rgba = (1, 1, 1, 1 if self.active else 0)
        self.coche.points = [x+.20*d, y+.51*d, x+.43*d, y+.27*d, x+.81*d, y+.75*d]

class BoutonStyle(Button):
    def __init__(self, couleur=VERT, **kwargs):
        kwargs.setdefault('background_normal', '')
        kwargs.setdefault('background_down', '')
        kwargs.setdefault('background_color', (0, 0, 0, 0))
        kwargs.setdefault('color', (1, 1, 1, 1))
        kwargs.setdefault('bold', True)
        super().__init__(**kwargs)
        fond_arrondi(self, couleur, 9)

def popup_style(titre, contenu, size_hint, auto_dismiss=True,padding_popup=15, spacing_popup=10, auto_height=False):
    cadre = BoxLayout(orientation='vertical',padding=dp(padding_popup),spacing=dp(spacing_popup))
    fond_arrondi(cadre, (1, 1, 1, 1))
    entete = BoxLayout(size_hint_y=None,height=dp(60),spacing=dp(2))
    label = Label(
        text='[b]' + titre + '[/b]',
        markup=True,
        font_size=dp(18),
        color=TEXTE,
        halign='left',
        valign='middle'
    )
    label.bind(size=lambda obj, val: setattr(obj, 'text_size', val))
    entete.add_widget(label)
    cadre.add_widget(entete)
    cadre.add_widget(contenu)
    popup_kwargs = dict(
        title='',
        title_size=0,
        content=cadre,
        separator_height=0,
        background='',
        background_color=(0, 0, 0, 0),
        auto_dismiss=auto_dismiss
    )
    if auto_height:
        largeur_hint = size_hint[0] if isinstance(size_hint, (tuple, list)) else .92
        max_ratio = size_hint[1] if isinstance(size_hint, (tuple, list)) and len(size_hint) > 1 else .88
        popup_kwargs.update(size_hint=(largeur_hint, None), height=dp(600))
        popup = Popup(**popup_kwargs)
        popup._hauteur_max_ratio = max_ratio
    else:
        popup_kwargs['size_hint'] = size_hint
        popup = Popup(**popup_kwargs)
    return popup

# Les lignes vont du gardien vers les attaquants.
FORMATIONS = {"4-4-2": (4,4,2), "4-3-3": (4,3,3),
              "4-2-3-1": (4,2,3,1), "3-5-2": (3,5,2),
              "3-4-3": (3,4,3), "5-3-2": (5,3,2),
              "5-4-1": (5,4,1), "4-5-1": (4,5,1)}

FORMATIONS_8 = {"3-3-1": (3,3,1), "3-2-2": (3,2,2),
                "2-3-2": (2,3,2), "2-4-1": (2,4,1),
                "3-1-3": (3,1,3), "2-2-3": (2,2,3),
                "4-2-1": (4,2,1), "4-1-2": (4,1,2),
                "1-4-2": (1,4,2), "1-3-3": (1,3,3)}

FORMATIONS_5 = {
    "2-2": (2, 2),
    "1-2-1": (1, 2, 1),
    "2-1-1": (2, 1, 1),
    "1-3": (1, 3),
    "3-1": (3, 1),
}

class Terrain(FloatLayout):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        with self.canvas.before:
            Color(.42, .72, .46, 1)
            self.bg = Rectangle(pos=self.pos, size=self.size)
            # Légère alternance de bandes de pelouse pour plus de relief
            self.bandes_couleur = Color(.55, .80, .55, .55)
            self.bandes = [Rectangle(pos=(0, 0), size=(0, 0)) for _ in range(6)]
            # Lignes blanches bien visibles
            Color(1, 1, 1, .95)
            w_ligne = dp(1.6)
            self.contour = Line(rectangle=(0, 0, 1, 1), width=w_ligne)
            self.ligne_mediane = Line(points=[0, 0, 1, 1], width=w_ligne)
            self.rond_central = Line(circle=(0, 0, 1), width=w_ligne)
            self.point_central = Ellipse(pos=(0, 0), size=(0, 0))
            # Surface de réparation basse (gardien)
            self.surf_bas = Line(rectangle=(0, 0, 1, 1), width=w_ligne)
            self.six_m_bas = Line(rectangle=(0, 0, 1, 1), width=w_ligne)
            self.point_pen_bas = Ellipse(pos=(0, 0), size=(0, 0))
            self.arc_bas = Line(circle=(0, 0, 1, 0, 360), width=w_ligne)
            # Surface de réparation haute (adversaire)
            self.surf_haut = Line(rectangle=(0, 0, 1, 1), width=w_ligne)
            self.six_m_haut = Line(rectangle=(0, 0, 1, 1), width=w_ligne)
            self.point_pen_haut = Ellipse(pos=(0, 0), size=(0, 0))
            self.arc_haut = Line(circle=(0, 0, 1, 0, 360), width=w_ligne)
        self.bind(pos=self.draw, size=self.draw)
        self.draw()

    def draw(self, *args):
        x, y = self.pos
        w, h = self.size
        self.bg.pos = self.pos
        self.bg.size = self.size
        m = min(w, h) * .035
        a, b, c, d = x + m, y + m, w - 2 * m, h - 2 * m
        if c <= 0 or d <= 0:
            return
        # Bandes horizontales de tonte
        h_bande = d / len(self.bandes)
        for idx, rect in enumerate(self.bandes):
            rect.pos = (a, b + idx * h_bande)
            rect.size = (c, h_bande if idx % 2 == 0 else 0)
        cx = a + c / 2
        cy = b + d / 2
        rayon_central = min(c, d) * .13
        r_point = max(dp(2.5), min(c, d) * .012)
        self.contour.rectangle = (a, b, c, d)
        self.ligne_mediane.points = [a, cy, a + c, cy]
        self.rond_central.circle = (cx, cy, rayon_central)
        self.point_central.pos = (cx - r_point, cy - r_point)
        self.point_central.size = (2 * r_point, 2 * r_point)
        # Grande surface & petite surface (bas)
        surf_w = c * .56
        surf_h = d * .17
        surf_x = cx - surf_w / 2
        self.surf_bas.rectangle = (surf_x, b, surf_w, surf_h)
        six_w = c * .26
        six_h = d * .065
        self.six_m_bas.rectangle = (cx - six_w / 2, b, six_w, six_h)
        pen_y_bas = b + d * .115
        self.point_pen_bas.pos = (cx - r_point, pen_y_bas - r_point)
        self.point_pen_bas.size = (2 * r_point, 2 * r_point)
        # Arc du bas : orienté vers le haut (autour de 0° dans Kivy)
        r_arc = min(c * .16, d * .11)
        dy_bas = (b + surf_h) - pen_y_bas
        if 0 < dy_bas < r_arc:
            alpha = math.degrees(math.acos(dy_bas / r_arc))
            self.arc_bas.circle = (cx, pen_y_bas, r_arc, 360 - alpha, 360 + alpha)
        else:
            self.arc_bas.circle = (cx, pen_y_bas, 0, 0, 0)
        # Grande surface & petite surface (haut)
        self.surf_haut.rectangle = (surf_x, b + d - surf_h, surf_w, surf_h)
        self.six_m_haut.rectangle = (cx - six_w / 2, b + d - six_h, six_w, six_h)
        pen_y_haut = b + d - d * .115
        self.point_pen_haut.pos = (cx - r_point, pen_y_haut - r_point)
        self.point_pen_haut.size = (2 * r_point, 2 * r_point)
        # Arc du haut : orienté vers le bas (autour de 180° dans Kivy)
        dy_haut = pen_y_haut - (b + d - surf_h)
        if 0 < dy_haut < r_arc:
            alpha_h = math.degrees(math.acos(dy_haut / r_arc))
            self.arc_haut.circle = (cx, pen_y_haut, r_arc, 180 - alpha_h, 180 + alpha_h)
        else:
            self.arc_haut.circle = (cx, pen_y_haut, 0, 0, 0)

class Maillot(ButtonBehavior, FloatLayout):
    """Maillot vectoriel cliquable, avec numéro, nom et indicateurs."""
    def __init__(self, nom='', numero='', carton='', buts=0, blesse=False,poste='', capitaine=False, echelle=ECHELLE_MAILLOT, **kwargs):
        super().__init__(**kwargs)
        self._custom_norm_pos = None
        self.echelle = float(echelle)
        self.nom, self.numero, self.poste = nom, numero, poste
        self.carton, self.buts, self.blesse = carton, buts, blesse
        self.capitaine = bool(capitaine)
        with self.canvas.before:
            self.encre = Color(.13,.35,.72,1) if nom else Color(.36,.48,.39,1)
            self.tissu = Mesh(vertices=[], indices=[], mode='triangles')
            self.contour = Color(1,1,1,.9)
            self.bord = Line(points=[0,0,1,1], width=1)
        with self.canvas.after:
            self.badge_color = Color(1, .82, .05, 0)
            self.carte = RoundedRectangle(pos=(0,0), size=(0,0), radius=[dp(2)])
            self.rouge_couleur = Color(.9,.12,.12,0)
            self.rouge_moitie = Rectangle(pos=(0,0), size=(0,0))
        with self.canvas.after:
            self.blessure_fond_couleur = Color(.9, .08, .08, 0)
            self.blessure_fond = Rectangle(pos=(0,0), size=(0,0))
            self.croix_couleur = Color(1, 1, 1, 0)
            self.croix_h = Line(points=[0,0,1,1], width=1)
            self.croix_v = Line(points=[0,0,1,1], width=1)
        self.num = Label(text=str(numero) if numero else ('+' if not nom else ''), bold=True, color=(1,1,1,1), size_hint=(None,None))
        # Affichage de l'initiale et du prénom
        if nom:
            morceaux = nom.strip().split()
            if len(morceaux) >= 2:
                initiale = morceaux[0][0].upper() + "."
                prenom = morceaux[-1]
                if poste == 'GB':
                    # Gardien : une seule ligne
                    texte_nom = f"{initiale} {prenom}"
                else:
                    # Joueurs de champ : deux lignes
                    texte_nom = f"{initiale}\n{prenom}"
            else:
                texte_nom = nom
        else:
            texte_nom = poste
        self.nom_label = Label(
            text=texte_nom,
            color=(0, 0, 0, 1),
            size_hint=(None, None),
            halign='center',
            valign='middle',
            font_size=dp(10),
            bold=True
        )
        self.icones = Label(text='', color=(1,1,1,1), size_hint=(None,None), bold=True)
        chemin = resource_find('assets/icons/ball_compo.png') or str(Path(__file__).resolve().parent / 'assets' / 'icons' / 'ball_compo.png')
        # Jusqu'à 3 ballons pour les buts marqués
        self.ballons = [
            Image(
                source=chemin,
                size_hint=(None, None),
                allow_stretch=True,
                keep_ratio=True,
                opacity=0
            )
            for _ in range(3)
        ]
        self.double_jaune = Label(text='2', color=(.1,.1,.1,1), size_hint=(None,None), bold=True)
        self.nb_buts = Label(
            text='',
            color=(0, 0, 0, 1),
            size_hint=(None, None),
            bold=True,
            halign='center',
            valign='middle'
        )
        self.capitaine_label = Label(text='C',bold=True,color=(.15, .10, 0, 1),size_hint=(None, None),halign='center',valign='middle')
        # Brassard doré du capitaine
        with self.canvas.before:
            self.brassard_push = PushMatrix()
            self.brassard_rot = Rotate(angle=0,origin=(0, 0))
            # Contour sombre du brassard
            self.brassard_contour_couleur = Color(.45, .27, .02, 0)
            self.brassard_contour = RoundedRectangle(pos=(0, 0),size=(0, 0),radius=[dp(1)])
            # Tissu doré
            self.brassard_couleur = Color(1, .78, .08, 0)
            self.brassard_rect = RoundedRectangle( pos=(0, 0),size=(0, 0),radius=[dp(1)] )
            # Fine bande lumineuse
            self.brassard_reflet_couleur = Color(1, .94, .55, 0)
            self.brassard_reflet = Rectangle(pos=(0, 0),size=(0, 0))
            self.brassard_pop = PopMatrix()
        # Rotation du C avec le brassard
        with self.capitaine_label.canvas.before:
            self.c_push = PushMatrix()
            self.c_rot = Rotate(angle=0, origin=(0, 0))
        
        with self.capitaine_label.canvas.after:
            self.c_pop = PopMatrix()
        for w in (
            self.num, self.nom_label, self.icones,
            *self.ballons,
            self.nb_buts, self.double_jaune,
            self.capitaine_label
        ):
            self.add_widget(w)
        self.bind(pos=self.dessiner,size=self.dessiner)
        self.dessiner()

    def activer_deplacement(self, terrain, callback):
        self._custom_mode = True
        self._terrain = terrain
        self._position_callback = callback
        self._drag_touch = None
        self._drag_start = None
        self._dragged = False

    def on_touch_down(self, touch):
        if getattr(self, "_custom_mode", False) and self.collide_point(*touch.pos):
            self._drag_touch = touch
            self._drag_start = touch.pos
            self._dragged = False
            touch.grab(self)
            return True
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        if getattr(self, "_custom_mode", False) and touch.grab_current is self:
            dx = touch.x - self._drag_start[0]
            dy = touch.y - self._drag_start[1]
            if abs(dx) + abs(dy) > dp(5):
                self._dragged = True
            terrain = self._terrain
            if terrain.width > self.width and terrain.height > self.height:
                cx = min(max(touch.x, terrain.x + self.width / 2),
                         terrain.right - self.width / 2)
                cy = min(max(touch.y, terrain.y + self.height / 2),
                         terrain.top - self.height / 2)
                self.center = (cx, cy)
                nx = (cx - terrain.x) / terrain.width
                ny = (cy - terrain.y) / terrain.height
                
                nx = max(0.0, min(1.0, nx))
                ny = max(0.0, min(1.0, ny))
                if self._position_callback:
                    self._position_callback(nx, ny)
            return True
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        if getattr(self, "_custom_mode", False) and touch.grab_current is self:
            touch.ungrab(self)
            if not self._dragged:
                self.dispatch("on_release")
            self._drag_touch = None
            return True
        return super().on_touch_up(touch)

    def dessiner(self, *_):
        bx, by = self.pos
        bw, bh = self.size
        # Boîte réduite et centrée dans la zone cliquable du widget.
        s = max(0.5, min(1.0, self.echelle))
        w = bw * s
        h = bh * s
        x = bx + (bw - w) / 2
        y = by + (bh - h) / 2
        # Couleur du maillot selon le poste
        if self.poste == 'GB':
            self.encre.rgba = (1, .45, .05, 1)
        elif self.nom:
            self.encre.rgba = (.13, .35, .72, 1)
        else:
            self.encre.rgba = (.36, .48, .39, 1)
        self.capitaine_label.opacity = 1 if self.capitaine else 0
        # Brassard de capitaine intégré à la manche
        if self.capitaine:
            # Dimensions du brassard
            bw_arm = .19 * w
            bh_arm = .075 * h
            # Position sur la manche gauche
            cx_arm = x + .135 * w
            cy_arm = y + .685 * h
            bx_arm = cx_arm - bw_arm / 2
            by_arm = cy_arm - bh_arm / 2
            # Inclinaison parallèle au bas de la manche
            angle = degrees(atan2(-.11 * h, .18 * w))
            # Rotation du brassard
            self.brassard_rot.origin = (cx_arm, cy_arm)
            self.brassard_rot.angle = angle
            # Contour du brassard
            marge = min(.008 * w, .008 * h)
            self.brassard_contour_couleur.rgba = ( .45, .27, .02, 1)
            self.brassard_contour.pos = ( bx_arm - marge, by_arm - marge)
            self.brassard_contour.size = (bw_arm + 2 * marge,bh_arm + 2 * marge)
            # Tissu doré
            self.brassard_couleur.rgba = ( 1, .78, .08, 1)
            self.brassard_rect.pos = (bx_arm, by_arm)
            self.brassard_rect.size = (bw_arm, bh_arm)
            # Reflet sur le haut du brassard
            self.brassard_reflet_couleur.rgba = ( 1, .94, .55, 1)
            self.brassard_reflet.pos = (bx_arm + .01 * w,by_arm + bh_arm * .78)
            self.brassard_reflet.size = ( bw_arm - .02 * w, bh_arm * .12 )
            # Lettre C centrée et inclinée
            self.capitaine_label.text = 'C'
            self.capitaine_label.color = (.15, .09, 0, 1)
            self.capitaine_label.opacity = 1
            self.capitaine_label.pos = (bx_arm, by_arm)
            self.capitaine_label.size = (bw_arm, bh_arm)
            self.capitaine_label.text_size = (bw_arm, bh_arm)
            self.capitaine_label.font_size = bh_arm * 1.5
            self.c_rot.origin = (cx_arm, cy_arm)
            self.c_rot.angle = angle
        else:
            # Masquer complètement le brassard
            self.brassard_contour_couleur.rgba = ( .45, .27, .02, 0 )
            self.brassard_couleur.rgba = (1, .78, .08, 0)
            self.brassard_reflet_couleur.rgba = (1, .94, .55, 0 )
            self.brassard_contour.size = (0, 0)
            self.brassard_rect.size = (0, 0)
            self.brassard_reflet.size = (0, 0)
            self.capitaine_label.opacity = 0
        # Silhouette du maillot, avec manches et col (sens anti-horaire).
        pts = [
            (0.32, 0.96),  # 0 : épaule gauche
            (0.15, 0.88),  # 1 : haut manche gauche
            (0.02, 0.63),  # 2 : bas manche gauche (ext.)
            (0.20, 0.52),  # 3 : bas manche gauche (int.)
            (0.27, 0.65),  # 4 : aisselle gauche
            (0.27, 0.25),  # 5 : bas gauche
            (0.73, 0.25),  # 6 : bas droit
            (0.73, 0.65),  # 7 : aisselle droite
            (0.80, 0.52),  # 8 : bas manche droite (int.)
            (0.98, 0.63),  # 9 : bas manche droite (ext.)
            (0.85, 0.88),  # 10 : haut manche droite
            (0.68, 0.96),  # 11 : épaule droite
            (0.59, 0.87),  # 12 : col droit
            (0.41, 0.87),  # 13 : col gauche
        ]
        verts = []
        for a, b in pts:
            # (x, y, u, v) : u/v normalisés évitent les artefacts si tu ajoutes une texture
            verts.extend([x + a * w, y + b * h, a, b])
        self.tissu.vertices = verts
        # Décomposition en triangles sans traverser l'échancrure du col (13 -> 12).
        self.tissu.indices = [
            # Torse principal (5, 6, 7, 4)
            5, 6, 7,   5, 7, 4,
            # Manche gauche (1, 2, 3, 4)
            1, 2, 3,   1, 3, 4,
            # Épaule / haut gauche autour du col (0, 1, 4, 13)
            0, 1, 4,   0, 4, 13,
            # Manche droite (7, 8, 9, 10)
            7, 8, 9,   7, 9, 10,
            # Épaule / haut droit autour du col (12, 7, 10, 11)
            12, 7, 10, 12, 10, 11,
            # Pont sous le col (4, 7, 12, 13)
            4, 7, 12,  4, 12, 13,
        ]
        self.bord.close = True
        self.bord.points = [v for a, b in pts for v in (x + a * w, y + b * h)]
        self.num.pos = (x + .27 * w, y + .36 * h)
        self.num.size = (.46 * w, .40 * h)
        self.num.font_size = max(dp(8), h * .27)
        # Initiale du nom et prénom sous le maillot
        if self.poste == 'GB':
            # Gardien : une seule ligne, remontée légèrement
            self.nom_label.pos = (bx - .50 * bw, y - .12 * h)
            self.nom_label.size = (2.00 * bw, .25 * h)
        else:
            # Joueurs de champ : deux lignes
            self.nom_label.pos = (bx - .35 * bw,y - .25 * h - dp(8))
            self.nom_label.size = (1.70 * bw, .50 * h)
        self.nom_label.text_size = self.nom_label.size
        self.nom_label.halign = 'center'
        self.nom_label.valign = 'middle'
        self.nom_label.font_size = max(dp(12), min(dp(15), h * .20))
        self.nom_label.bold = True
        # Carton (haut droite)
        self.badge_color.rgba = (
            (1, .82, .05, 1) if self.carton in ('jaune', 'double')
            else (.9, .12, .12, 1)
        ) if self.carton else (1, 1, 1, 0)
        self.carte.pos = (x + .80 * w, y + .75 * h)
        self.carte.size = (.13 * w, .17 * h) if self.carton else (0, 0)
        self.rouge_couleur.rgba = (.9, .12, .12, 1 if self.carton == 'double' else 0)
        carte_x, carte_y = self.carte.pos
        carte_w, carte_h = self.carte.size
        self.rouge_moitie.pos = (carte_x + carte_w / 2, carte_y)
        self.rouge_moitie.size = (carte_w / 2, carte_h) if self.carton == 'double' else (0, 0)
        self.double_jaune.opacity = 0
        self.double_jaune.pos = self.carte.pos
        self.double_jaune.size = self.carte.size
        self.double_jaune.font_size = max(dp(7), h * .12)
        # Blessure (haut gauche)
        self.icones.text = ''
        cx, cy = x + .13 * w, y + .83 * h
        r = min(.105 * w, .095 * h)
        self.blessure_fond_couleur.rgba = (.9, .08, .08, 1 if self.blesse else 0)
        self.blessure_fond.pos = (cx - r, cy - r)
        self.blessure_fond.size = (2 * r, 2 * r) if self.blesse else (0, 0)
        self.croix_couleur.rgba = (1, 1, 1, 1 if self.blesse else 0)
        longueur = r * .52
        self.croix_h.points = [cx - longueur, cy, cx + longueur, cy]
        self.croix_v.points = [cx, cy - longueur, cx, cy + longueur]
        self.croix_h.width = dp(1.05)
        self.croix_v.width = dp(1.05)
        # Buts marqués (bas droite)
        try:
            buts = max(0, int(self.buts or 0))
        except (ValueError, TypeError):
            buts = 0
        # Masquer tous les ballons par défaut
        for ballon in self.ballons:
            ballon.opacity = 0
            ballon.size = (0, 0)
        self.nb_buts.text = ''
        self.nb_buts.opacity = 0
        if buts > 0:
            # Ballons légèrement plus gros
            taille = min(.20 * w, .22 * h)
            espace = taille * .05
            if buts <= 3:
                # Afficher autant de ballons que de buts
                nombre = buts
                largeur = (
                    nombre * taille
                    + (nombre - 1) * espace
                )
                # Alignement à droite du maillot
                depart_x = x + .96 * w - largeur
                position_y = y + .27 * h
                for i in range(nombre):
                    ballon = self.ballons[i]
                    ballon.pos = (depart_x + i * (taille + espace),position_y)
                    ballon.size = (taille, taille)
                    ballon.opacity = 1
            else:
                # Plus de 3 buts : un seul ballon + le nombre
                ballon = self.ballons[0]
                ballon.pos = (x + .60 * w, y + .27 * h )
                ballon.size = (taille, taille)
                ballon.opacity = 1
                # Nombre de buts en noir
                self.nb_buts.text = str(buts)
                self.nb_buts.color = (0, 0, 0, 1)
                self.nb_buts.opacity = 1
                self.nb_buts.pos = (x + .60 * w + taille,y + .25 * h)
                self.nb_buts.size = (.20 * w,.22 * h)
                self.nb_buts.text_size = self.nb_buts.size
                self.nb_buts.halign = 'center'
                self.nb_buts.valign = 'middle'
                self.nb_buts.font_size = max(dp(9),min(dp(13), h * .16) )

def ouvrir_composition(joueurs, selection, formation, positions, on_valider, details=None):
    """Ouvre la composition graphique."""
    details = {
        str(k): (dict(v) if isinstance(v, dict) else v)
        for k, v in (details or {}).items()
    }
    custom_positions = dict(details.get("__custom_positions__", {}))
    if formation == "Custom":
        format_jeu = int(details.get("__format_jeu__", 11))
    elif formation in FORMATIONS_5:
        format_jeu = 5
    elif formation in FORMATIONS_8:
        format_jeu = 8
    else:
        format_jeu = 11
    noms = sorted(set(
        (str(j.get('nom', '')).strip().upper() + ' ' +
         str(j.get('prenom', '')).strip()).strip()
        for j in joueurs if isinstance(j, dict)
    ))
    noms = [n for n in noms if n]
    # Conserver aussi les joueurs manuels déjà convoqués.
    noms = sorted(set(noms) | set(selection) | set(positions.values()))
    choisis = dict(positions)
    # Joueurs sélectionnés initialement pour le match
    selectionnes = set(selection)
    # Joueurs déjà affectés au banc
    banc = set(details.get("__banc__", [])) & selectionnes
    banc -= set(choisis.values())
    # Joueurs sélectionnés mais pas encore affectés
    disponibles = selectionnes - set(choisis.values()) - banc
    formations = (
        FORMATIONS_5 if format_jeu == 5 else
        FORMATIONS_8 if format_jeu == 8 else
        FORMATIONS
    )
    formation_defaut = (
        "2-2" if format_jeu == 5 else
        "2-3-2" if format_jeu == 8 else
        "4-4-2"
    )
    f = formation if formation == 'Custom' or formation in formations else formation_defaut
    root = BoxLayout(orientation='vertical', spacing=dp(6), padding=dp(8))
    top = BoxLayout(size_hint_y=None,height=dp(44),spacing=dp(5))
    format_select = Spinner(background_normal='',background_color=VERT,text=f'Foot à {format_jeu}',values=('Foot à 5', 'Foot à 8', 'Foot à 11'),size_hint_x=.3)
    top.add_widget(format_select)
    choix = Spinner(background_normal='', background_color=VERT, text=f, values=tuple(formations) + ('Custom',), size_hint_x=.3)
    top.add_widget(choix)
    compteur = Label(size_hint_x=.4, color=TEXTE, bold=True)
    top.add_widget(compteur)
    root.add_widget(top)
    terrain = Terrain()
    root.add_widget(terrain)
    ligne_banc = BoxLayout(size_hint_y=None,height=dp(42),spacing=dp(6))
    banc_header = BoutonStyle(text='Banc de touche : 0')
    dispos_header = BoutonStyle(text='Joueurs dispos : 0',couleur=(.18, .45, .75, 1))
    ligne_banc.add_widget(banc_header)
    ligne_banc.add_widget(dispos_header)
    root.add_widget(ligne_banc)

    def modifier_banc(*_):
        titulaires = set(choisis.values())
        contenu = BoxLayout(orientation='vertical', spacing=dp(5), padding=dp(8))
        defilement = ScrollView(bar_width=0)
        liste_banc = BoxLayout(orientation='vertical', size_hint_y=None, spacing=dp(3))
        liste_banc.bind(minimum_height=liste_banc.setter('height'))
        cases = {}
        for nom in noms:
            if nom in titulaires:
                continue
            ligne = BoxLayout(size_hint_y=None, height=dp(38))
            case = CaseVisible(active=nom in banc, size_hint_x=None, width=dp(42))
            ligne.add_widget(case)
            ligne.add_widget(Label(text=nom, halign='left', color=TEXTE))
            liste_banc.add_widget(ligne)
            cases[nom] = case
        defilement.add_widget(liste_banc)
        contenu.add_widget(defilement)
        actions = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(5))
        ann = BoutonStyle(text='Annuler', couleur=(.45,.48,.5,1))
        ok = BoutonStyle(text='Valider le banc')
        actions.add_widget(ann)
        actions.add_widget(ok)
        contenu.add_widget(actions)
        p = popup_style('Choisir les remplaçants', contenu, (.9,.75))
        def valider_banc(*_):
            banc.clear()
            banc.update(
                n for n, case in cases.items()
                if case.active
            )
            selectionnes.update(banc)
            p.dismiss()
            afficher()
        ann.bind(on_release=lambda *_: p.dismiss())
        ok.bind(on_release=valider_banc)
        p.open()
    banc_header.bind(on_release=modifier_banc)
    def afficher_disponibles(*_):
        contenu = BoxLayout(orientation='vertical', spacing=dp(6),padding=dp(8))
        defilement = ScrollView(bar_width=dp(0))
        liste = BoxLayout(orientation='vertical',size_hint_y=None,spacing=dp(4))
        liste.bind(minimum_height=liste.setter('height'))
        # Uniquement les joueurs non affectés
        joueurs_dispos = sorted(
            selectionnes
            - set(choisis.values())
            - banc
        )
        if not joueurs_dispos:
            liste.add_widget(Label(
                text='Aucun joueur disponible',
                color=TEXTE,
                size_hint_y=None,
                height=dp(45)
            ))
        for nom in joueurs_dispos:
            ligne = Label(
                text=nom,
                color=TEXTE,
                size_hint_y=None,
                height=dp(40),
                halign='left',
                valign='middle'
            )
            ligne.bind(
                size=lambda obj, val: setattr(
                    obj, 'text_size', val
                )
            )
            liste.add_widget(ligne)
        defilement.add_widget(liste)
        contenu.add_widget(defilement)
        fermer = BoutonStyle(text='Fermer',size_hint_y=None,height=dp(44))
        contenu.add_widget(fermer)
        p = popup_style(
            f'Joueurs disponibles ({len(joueurs_dispos)})',
            contenu,
            (.9, .75)
        )
        fermer.bind(on_release=lambda *_: p.dismiss())
        p.open()
    dispos_header.bind(on_release=afficher_disponibles)
    bas = BoxLayout(size_hint_y=None,height=dp(46),spacing=dp(6))
    annuler = BoutonStyle(text='Annuler', couleur=(.45,.48,.5,1))
    valider = BoutonStyle(text='Valider')
    bas.add_widget(annuler)
    bas.add_widget(valider)
    root.add_widget(bas)
    popup = popup_style('Composition graphique', root, (.96,.94), auto_dismiss=False)
    maillots_actifs = {}
    def repositionner_custom(*_):
        if not terrain.width or not terrain.height:
            return
        for widget in maillots_actifs.values():
            position = getattr(widget, "_custom_norm_pos", None)
            if position is None:
                continue
            nx, ny = position
            # On applique la position après le calcul des dimensions
            # définitives du maillot par FloatLayout.
            widget.center = (terrain.x + nx * terrain.width, terrain.y + ny * terrain.height)
    def planifier_repositionnement(*_):
        # Évite de positionner les maillots pendant le calcul du layout.
        Clock.schedule_once(repositionner_custom, 0)
    terrain.bind(pos=planifier_repositionnement,
                 size=planifier_repositionnement)

    def initialiser_positions_custom(lignes):
        index = 0
        for rang, nombre in enumerate(lignes):
            for col in range(nombre):
                cle = str(index)
                custom_positions.setdefault(
                    cle,
                    ((col + 1) / (nombre + 1),
                     .10 + .80 * rang / max(1, len(lignes) - 1))
                )
                index += 1

    def afficher(*args):
        terrain.clear_widgets()
        maillots_actifs.clear()
        est_custom = f == 'Custom'
        if est_custom:
            total = format_jeu
            lignes = (
                (1, 1, 2, 1) if format_jeu == 5 else
                (1, 3, 3, 1) if format_jeu == 8 else
                (1, 4, 4, 2)
            )
            initialiser_positions_custom(lignes)
        else:
            lignes = (1,) + formations[f]
            total = sum(lignes)
        for k in list(choisis):
            if not k.isdigit() or int(k) >= total:
                if choisis[k]:
                    banc.add(choisis[k])
                del choisis[k]
        i = 0
        for rang, nombre in enumerate(lignes):
            for col in range(nombre):
                if i >= total:
                    break
                cle = str(i)
                nom = choisis.get(cle, '')
                poste = 'GB' if rang == 0 else (
                    'DEF' if rang == 1 else (
                        'ATT' if rang == len(lignes) - 1 else 'MIL'))
                info = details.get(nom, {}) if nom else {}
                bouton = Maillot(
                    nom=nom,
                    numero=info.get('numero', ''),
                    carton=info.get('carton', ''),
                    buts=info.get('buts', 0),
                    blesse=info.get('blesse', False),
                    capitaine=info.get('capitaine', False),
                    poste=poste,
                    size_hint=(min(.15, .62 / nombre), .145)
                )
                if est_custom:
                    nx, ny = custom_positions.get(
                        cle, ((col + 1) / (nombre + 1),
                              .10 + .80 * rang / max(1, len(lignes) - 1))
                    )
                    bouton.pos_hint = {}
                    bouton._custom_norm_pos = (float(nx), float(ny))
                    def memoriser_position(px, py, key=cle, widget=bouton):
                        position = (round(px, 6), round(py, 6))
                        custom_positions[key] = position
                        widget._custom_norm_pos = position
                    bouton.activer_deplacement(terrain, memoriser_position)
                    terrain.add_widget(bouton)
                    # Repositionner également lorsque la taille du maillot change.
                    bouton.bind(size=planifier_repositionnement)
                else:
                    bouton.pos_hint = {
                        'center_x': (col + 1) / (nombre + 1),
                        'center_y': .10 + .80 * rang / max(1, len(lignes) - 1)
                    }
                    terrain.add_widget(bouton)
                bouton.bind(on_release=lambda b, k=cle: editer(k))
                maillots_actifs[cle] = bouton
                i += 1
        disponibles = (
            selectionnes
            - set(choisis.values())
            - banc
        )
        compteur.text = f'{len(choisis)}/{format_jeu} titulaires'
        banc_header.text = f'Banc de touche : {len(banc)}'
        dispos_header.text = f'Joueurs dispos : {len(disponibles)}'

    def _carte_section(spacing=dp(6), padding=dp(10)):
        carte = BoxLayout(orientation='vertical',size_hint_y=None,spacing=spacing, padding=padding,)
        carte.bind(minimum_height=carte.setter('height'))
        with carte.canvas.before:
            Color(.965, .978, .972, 1)
            rect = RoundedRectangle(pos=carte.pos, size=carte.size, radius=[dp(10)])
            Color(.84, .89, .86, 1)
            bord = Line(rounded_rectangle=(carte.x, carte.y, carte.width, carte.height, dp(10)), width=1)
        def _maj(*_):
            rect.pos = carte.pos
            rect.size = carte.size
            bord.rounded_rectangle = (carte.x, carte.y, carte.width, carte.height, dp(10))
        carte.bind(pos=_maj, size=_maj)
        return carte

    def _champ_label(texte):
        lbl = Label(
            text=texte,
            color=(.32, .38, .35, 1),
            font_size=dp(12),
            bold=True,
            size_hint_y=None,
            height=dp(18),
            halign='left',
            valign='middle',
        )
        lbl.bind(size=lambda obj, val: setattr(obj, 'text_size', val))
        return lbl

    def _input_style(**kwargs):
        kwargs.setdefault('multiline', False)
        kwargs.setdefault('background_normal', '')
        kwargs.setdefault('background_active', '')
        kwargs.setdefault('background_color', (1, 1, 1, 1))
        kwargs.setdefault('foreground_color', TEXTE)
        kwargs.setdefault('cursor_color', VERT)
        kwargs.setdefault('padding', [dp(10), dp(11)])
        kwargs.setdefault('font_size', dp(14))
        kwargs.setdefault('size_hint_y', None)
        kwargs.setdefault('height', dp(42))
        ti = TextInput(**kwargs)
        with ti.canvas.after:
            Color(.76, .82, .79, 1)
            bord = Line(rectangle=(ti.x, ti.y, ti.width, ti.height), width=1)
        def _maj(*_):
            bord.rectangle = (ti.x, ti.y, ti.width, ti.height)
        ti.bind(pos=_maj, size=_maj)
        return ti

    def _spinner_style(**kwargs):
        kwargs.setdefault('background_normal', '')
        kwargs.setdefault('background_down', '')
        kwargs.setdefault('background_color', (1, 1, 1, 1))
        kwargs.setdefault('color', TEXTE)
        kwargs.setdefault('font_size', dp(14))
        kwargs.setdefault('size_hint_y', None)
        kwargs.setdefault('height', dp(42))
        sp = Spinner(**kwargs)
        with sp.canvas.after:
            Color(.76, .82, .79, 1)
            bord = Line(rectangle=(sp.x, sp.y, sp.width, sp.height), width=1)
        def _maj(*_):
            bord.rectangle = (sp.x, sp.y, sp.width, sp.height)
        sp.bind(pos=_maj, size=_maj)
        return sp

    def editer(cle):
        conteneur = BoxLayout( orientation='vertical',spacing=dp(8), padding=[dp(2), dp(2), dp(2), dp(2)])
        conteneur.size_hint_y = None
        conteneur.bind(minimum_height=conteneur.setter('height'))
        boite = BoxLayout(orientation='vertical',spacing=dp(8),padding=[dp(2), dp(2), dp(2), dp(2)],)
        boite.bind(minimum_height=boite.setter('height'))
        boite.size_hint_y = None
        # Boutons placés immédiatement sous le titre.
        actions = BoxLayout(size_hint_y=None,height=dp(44),spacing=dp(8),)
        fermer = BoutonStyle(text='Annuler',couleur=(.45, .48, .5, 1),size_hint_x=.30)
        retirer = BoutonStyle(text='Vider',couleur=(.75, .28, .25, 1),size_hint_x=.30)
        ok = BoutonStyle(text='Affecter',size_hint_x=.40)
        actions.add_widget(fermer)
        actions.add_widget(retirer)
        actions.add_widget(ok)
        conteneur.add_widget(actions)
        conteneur.add_widget(boite)
        # 1) Identité & Maillot
        carte_joueur = _carte_section(spacing=dp(5), padding=dp(8))
        carte_joueur.add_widget(_champ_label('Joueur affecté'))
        liste = _spinner_style(
            text=choisis.get(cle, 'Choisir un joueur'),
            values=tuple(noms),
            height=dp(38),
        )
        carte_joueur.add_widget(liste)
        ligne_num_buts = BoxLayout(size_hint_y=None, height=dp(56), spacing=dp(8))
        col_num = BoxLayout(orientation='vertical', spacing=dp(2))
        col_num.add_widget(_champ_label('Numéro'))
        numero = _input_style(
            text=str(details.get(choisis.get(cle, ''), {}).get('numero', '')),
            hint_text='Ex. 9',
            input_filter='int',
            height=dp(38),
        )
        col_num.add_widget(numero)
        col_buts = BoxLayout(orientation='vertical', spacing=dp(2))
        col_buts.add_widget(_champ_label('Buts'))
        buts = _input_style(text='0', hint_text='0', input_filter='int', height=dp(38))
        col_buts.add_widget(buts)
        ligne_num_buts.add_widget(col_num)
        ligne_num_buts.add_widget(col_buts)
        carte_joueur.add_widget(ligne_num_buts)
        boite.add_widget(carte_joueur)
        # 2) Discipline & Statuts
        carte_statuts = _carte_section(spacing=dp(5), padding=dp(8))
        carte_statuts.add_widget(_champ_label('Carton'))
        carton = _spinner_style(
            text='Aucun',
            values=('Aucun', 'Jaune', 'Rouge', 'Double jaune'),
            height=dp(38),
        )
        carte_statuts.add_widget(carton)

        def _ligne_option(widget_case, titre, sous_titre=''):
            ligne = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(8))
            widget_case.size_hint = (None, None)
            widget_case.size = (dp(36), dp(40))
            ligne.add_widget(widget_case)
            col = BoxLayout(orientation='vertical')
            lbl = Label(text=titre, color=TEXTE, font_size=dp(14), bold=True,halign='left', valign='middle',)
            lbl.bind(size=lambda obj, val: setattr(obj, 'text_size', val))
            col.add_widget(lbl)
            if sous_titre:
                sub = Label(text=sous_titre, color=(.45, .50, .48, 1), font_size=dp(11),halign='left', valign='top',)
                sub.bind(size=lambda obj, val: setattr(obj, 'text_size', val))
                col.add_widget(sub)
            ligne.add_widget(col)
            return ligne
        blesse = CaseVisible()
        capitaine = CaseVisible()
        carte_statuts.add_widget(_ligne_option(blesse, 'Blessé', 'Affiche la croix médicale sur le maillot'))
        carte_statuts.add_widget(_ligne_option(capitaine, 'Capitaine de l’équipe', 'Maillot doré et badge C'))
        boite.add_widget(carte_statuts)
        # Message d'erreur toujours visible sous la case Capitaine.
        message = Label(
            text='',
            color=(.75, .15, .15, 1),
            font_size=dp(13),
            bold=True,
            size_hint_y=None,
            height=dp(24),
            opacity=0,
            halign='center',
            valign='middle',
        )
        message.bind(size=lambda obj, val: setattr(obj, 'text_size', val))
        boite.add_widget(message)
        codes = {'Aucun': '', 'Jaune': 'jaune', 'Rouge': 'rouge', 'Double jaune': 'double'}
        p = popup_style(
            f'Modifier le poste · #{int(cle) + 1}' if cle.isdigit() else 'Modifier le poste',
            conteneur,
            (.92, .92),
            padding_popup=12,
            spacing_popup=6,
            auto_height=True,
        )
        
        def _ajuster_hauteur_popup(*_):
            Clock.schedule_once(_calculer_hauteur, 0)
        
        def _calculer_hauteur(*_):
            hauteur_contenu = (
                actions.height
                + boite.height
                + conteneur.spacing
                + conteneur.padding[1]
                + conteneur.padding[3]
            )
            # Hauteur du titre, des marges et de l'espace entre titre et contenu.
            hauteur_fixe = dp(60 + 24 + 6 + 18)
            hauteur_max = Window.height - dp(30)
            conteneur.height = hauteur_contenu
            p.height = min(hauteur_contenu + hauteur_fixe,hauteur_max)

        def _planifier_ajustement(*_):
            Clock.schedule_once(_ajuster_hauteur_popup, 0)

        def _detacher_listeners(*_):
            Window.unbind(height=_planifier_ajustement)

        def _set_erreur(texte):
            message.text = texte
            message.opacity = 1 if texte else 0

        def charger_infos(*_):
            _set_erreur('')
            d = details.get(liste.text, {})
            numero.text = str(d.get('numero', ''))
            carton.text = next((k for k, v in codes.items() if v == d.get('carton', '')), 'Aucun')
            buts.text = str(d.get('buts', 0))
            blesse.active = bool(d.get('blesse', False))
            capitaine.active = bool(d.get('capitaine', False))
        liste.bind(text=charger_infos)
        charger_infos()
        Window.bind(height=_planifier_ajustement)
        p.bind(on_dismiss=_detacher_listeners)

        def affecter(*_):
            n = liste.text
            if n not in noms:
                _set_erreur('Sélectionnez un joueur valide.')
                return
            if any(v == n and k != cle for k, v in choisis.items()):
                _set_erreur('Joueur déjà placé sur le terrain.')
                return
            num = numero.text.strip()
            if num:
                for autre in set(choisis.values()) | banc:
                    if autre == n:
                        continue
                    attribue = str(details.get(autre, {}).get('numero', '')).strip()
                    if attribue and attribue.isdigit() and int(attribue) == int(num):
                        _set_erreur('Numéro déjà attribué à ' + autre)
                        return
            ancien = choisis.get(cle)
            if ancien and ancien != n:
                selectionnes.add(ancien)
                banc.discard(ancien)
                infos_ancien = details.get(ancien)
                if isinstance(infos_ancien, dict):
                    infos_ancien['capitaine'] = False
            banc.discard(n)
            selectionnes.add(n)
            choisis[cle] = n
            if capitaine.active:
                for nom_joueur, infos in details.items():
                    if not str(nom_joueur).startswith("__") and isinstance(infos, dict):
                        infos['capitaine'] = False
            details[n] = {
                'numero': numero.text.strip(),
                'carton': codes.get(carton.text, ''),
                'buts': int(buts.text or 0),
                'blesse': blesse.active,
                'capitaine': capitaine.active,
            }
            p.dismiss()
            afficher()

        def vider(*_):
            ancien = choisis.pop(cle, None)
            if ancien:
                banc.discard(ancien)
                infos_ancien = details.get(ancien)
                if isinstance(infos_ancien, dict):
                    infos_ancien['capitaine'] = False
            p.dismiss()
            afficher()
        ok.bind(on_release=affecter)
        retirer.bind(on_release=vider)
        fermer.bind(on_release=lambda *_: p.dismiss())
        p.open()
        _planifier_ajustement()

    def changer(_, valeur):
        nonlocal f
        f=valeur
        afficher()

    def changer_format(_, valeur):
        nonlocal format_jeu, formations, f
        nouveau = {
            'Foot à 5': 5,
            'Foot à 8': 8,
            'Foot à 11': 11
        }.get(valeur, 11)
        if nouveau == format_jeu:
            return
        format_jeu = nouveau
        formations = (
            FORMATIONS_5 if format_jeu == 5 else
            FORMATIONS_8 if format_jeu == 8 else
            FORMATIONS
        )
        f = (
            '2-2' if format_jeu == 5 else
            '2-3-2' if format_jeu == 8 else
            '4-4-2'
        )
        choix.values = tuple(formations) + ('Custom',)
        choix.text = f
        afficher()
    choix.bind(text=changer)
    format_select.bind(text=changer_format)
    def enregistrer(*_):
        resultat = sorted(
            selectionnes
            | banc
            | set(choisis.values())
        )
        details["__banc__"] = sorted(banc)
        details["__custom_positions__"] = dict(custom_positions)
        details["__format_jeu__"] = format_jeu
        on_valider(f,dict(choisis),resultat,details)
        popup.dismiss()
    annuler.bind(on_release=lambda *_:popup.dismiss())
    valider.bind(on_release=enregistrer)
    afficher()
    popup.open()
    # Le Popup et le terrain ont maintenant la possibilité
    # de terminer leur premier calcul de dimensions.
    Clock.schedule_once(repositionner_custom, 0)
    return popup
