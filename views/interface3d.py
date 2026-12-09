"""Interface 2D (design RUBON) superposée à la scène 3D.

Disposition (comme la maquette) :
  - barre du haut : logo, nom, onglets de niveau, pastille « Simulation active » ;
  - grande carte « Environnement de simulation » (la scène 3D est visible dans son ouverture) ;
  - colonne de droite : Algorithme, Performances, Obstacles dynamiques ;
  - fenêtre d'alerte (triangle de warning) quand aucun chemin n'existe.

Toutes les coordonnées sont en unités de camera.ui : x de -aspect/2 à +aspect/2, y de -0.5 à +0.5.
Dans un groupe, (0, 0) est le coin haut-gauche et y est négatif vers le bas.
"""
from math import cos, pi, sin
from time import monotonic

from ursina import Button, Entity, InputField, Mesh, Text, Vec3, Vec4, camera, color, mouse, window

from .config import ALGOS, ALGO_INFOS, C, MODES, NIVEAUX, POLICE_GRAS, POLICE_OK

K = 1.2   # facteur général de taille du texte (mettre 1.0 pour revenir à la taille d'avant)


def hexcol(h):
    return color.hex(h) if isinstance(h, str) else h


def vitesse_effective(v):
    """Curseur 1..100 -> vitesse réelle 1..60 pas par seconde (échelle exponentielle :
    chaque cran du curseur change vraiment la vitesse, du très lent au plus rapide possible)."""
    return max(1, round(60 ** (v / 100)))


def est_visible(e):
    """Vrai si l'entité et tous ses parents sont activés (donc affichés)."""
    while e is not None and e is not camera.ui:
        if not e.enabled:
            return False
        e = e.parent
    return True


# ======================================================================
# Petits outils de dessin 2D
# ======================================================================
def maillage_rect(w, h, r=0.0, coins=(1, 1, 1, 1), seg=6):
    """Rectangle (éventuellement arrondi) de w x h. Origine = coin haut-gauche, y vers le bas.
    coins = (haut-gauche, haut-droit, bas-droit, bas-gauche) : 1 = arrondi, 0 = angle droit."""
    r = max(0.0, min(r, w / 2, h / 2))
    tl, tr, br, bl = coins
    pts = []

    def arc(cx, cy, a0, a1):
        for k in range(seg + 1):
            a = (a0 + (a1 - a0) * k / seg) * pi / 180
            pts.append((cx + r * cos(a), cy + r * sin(a)))

    # sens trigonométrique : haut-gauche, bas-gauche, bas-droit, haut-droit
    if tl and r:
        arc(r, -r, 90, 180)
    else:
        pts.append((0, 0))
    if bl and r:
        arc(r, -h + r, 180, 270)
    else:
        pts.append((0, -h))
    if br and r:
        arc(w - r, -h + r, 270, 360)
    else:
        pts.append((w, -h))
    if tr and r:
        arc(w - r, -r, 0, 90)
    else:
        pts.append((w, 0))
    verts = [Vec3(x, y, 0) for x, y in pts]
    tris = [(0, i, i + 1) for i in range(1, len(verts) - 1)]
    return Mesh(vertices=verts, triangles=tris, mode="triangle")


def maillage_disque(rayon, n=20):
    verts = [Vec3(0, 0, 0)] + [Vec3(rayon * cos(2 * pi * k / n), rayon * sin(2 * pi * k / n), 0) for k in range(n)]
    tris = [(0, 1 + k, 1 + (k + 1) % n) for k in range(n)]
    return Mesh(vertices=verts, triangles=tris, mode="triangle")


def maillage_triangle(cx, cy, demi_base, hauteur):
    """Triangle pointe en haut (icône de warning), centré sur (cx, cy)."""
    verts = [Vec3(cx - demi_base, cy - hauteur / 2, 0), Vec3(cx + demi_base, cy - hauteur / 2, 0),
             Vec3(cx, cy + hauteur / 2, 0)]
    return Mesh(vertices=verts, triangles=[(0, 1, 2)], mode="triangle")


def rect(parent, x, y, w, h, coul, r=0.0, coins=(1, 1, 1, 1), z=0.0, collider=False):
    """Rectangle arrondi dont le coin haut-gauche est en (x, y) dans le parent."""
    e = Entity(parent=parent, model=maillage_rect(w, h, r, coins), position=(x, y, z), double_sided=True)
    e.color = hexcol(coul)
    if collider:
        e.collider = "box"
    return e


def disque(parent, x, y, rayon, coul, z=0.0, n=20):
    e = Entity(parent=parent, model=maillage_disque(rayon, n), position=(x, y, z), double_sided=True)
    e.color = hexcol(coul)
    return e


def _creer_text(gras, **kw):
    """Crée un Text en police grasse (ou normale). La police se choisit à la création du texte."""
    ancien = Text.default_font
    if gras and POLICE_OK:
        Text.default_font = POLICE_GRAS
    try:
        return Text(**kw)
    finally:
        Text.default_font = ancien


def larg(t):
    """Largeur réellement affichée d'un Text (Text.width ne tient pas compte de l'échelle)."""
    return t.width * t.scale_x


def texte(parent, s, x, y, taille=0.6, coul="texte", origine=(-0.5, 0), z=-0.1, gras=False):
    """Texte aligné à gauche et centré verticalement sur y (origine=(0.5, 0) : aligné à droite)."""
    t = _creer_text(gras, parent=parent, text=s, scale=taille * K, origin=origine)
    t.position = (x, y, z)
    t.color = hexcol(C[coul]) if coul in C else hexcol(coul)
    return t


def bouton(parent, s, x, y, w, h, action, coul="carte2", survol="survol", taille=0.6, rayon=0.3):
    """Bouton arrondi ; texte BLANC et GRAS. (x, y) = coin haut-gauche dans le parent."""
    ancien = Text.default_font
    if POLICE_OK:
        Text.default_font = POLICE_GRAS
    try:
        b = Button(parent=parent, text=s, scale=(w, h), position=(x + w / 2, y - h / 2, -0.1),
                   color=hexcol(C.get(coul, coul)), on_click=action, text_size=taille * 1.1, radius=rayon)
    finally:
        Text.default_font = ancien
    b.text_color = hexcol("#ffffff")
    b.highlight_color = hexcol(C.get(survol, survol))
    b.pressed_color = hexcol(C["bleu_h"]) if coul == "bleu" else hexcol(C["survol"])
    return b


# ======================================================================
# Composants
# ======================================================================
class Carte(Entity):
    """Carte arrondie avec contour. Origine = coin haut-gauche. `niveau` = niveau minimal d'affichage."""

    def __init__(self, parent, largeur, hauteur, niveau=1, rayon=0.014, bord=0.0025):
        super().__init__(parent=parent)
        self.largeur, self.hauteur, self.niveau, self.rayon, self.bord = largeur, hauteur, niveau, rayon, bord
        self.contour = Entity(parent=self, double_sided=True)
        self.fond = Entity(parent=self, double_sided=True)
        self._dessiner()

    def _dessiner(self):
        b, w, h, r = self.bord, self.largeur, self.hauteur, self.rayon
        self.contour.model = maillage_rect(w + 2 * b, h + 2 * b, r + b)
        self.contour.color = hexcol(C["bordure"])
        self.contour.position = (-b, b, 0.02)
        self.fond.model = maillage_rect(w, h, r)
        self.fond.color = hexcol(C["carte"])

    def redimensionner(self, hauteur):
        if abs(hauteur - self.hauteur) > 1e-6:
            self.hauteur = hauteur
            self._dessiner()


class Pilule:
    """Pastille arrondie avec un point de couleur et un texte (gras), ancrée à droite."""

    def __init__(self, parent, x_droit, y_centre, hauteur=0.03, taille=0.52):
        self.parent, self.x_droit, self.y, self.h = parent, x_droit, y_centre, hauteur
        self.contour = Entity(parent=parent, double_sided=True)
        self.fond = Entity(parent=parent, double_sided=True)
        self.point = Entity(parent=parent, model=maillage_disque(0.005, 14), double_sided=True)
        self.texte = _creer_text(True, parent=parent, text=" ", scale=taille * K, origin=(-0.5, 0))
        self._dernier = (" ", "carte2", "bordure", "texte")
        self.maj(*self._dernier)

    def ancrer(self, x_droit):
        self.x_droit = x_droit
        self.maj(*self._dernier)

    def maj(self, s, fond, bord, coul):
        self._dernier = (s, fond, bord, coul)
        self.texte.text = s
        lt = larg(self.texte)
        w = lt + 0.056
        h, x0, y = self.h, self.x_droit - lt - 0.056, self.y
        self.contour.model = maillage_rect(w + 0.004, h + 0.004, (h + 0.004) / 2)
        self.contour.color = hexcol(C.get(bord, bord))
        self.contour.position = (x0 - 0.002, y + h / 2 + 0.002, 0.02)
        self.fond.model = maillage_rect(w, h, h / 2)
        self.fond.color = hexcol(C.get(fond, fond))
        self.fond.position = (x0, y + h / 2, 0.0)
        self.point.color = hexcol(C.get(coul, coul))
        self.point.position = (x0 + 0.019, y, -0.05)
        self.texte.color = hexcol(C.get(coul, coul))
        self.texte.position = (x0 + 0.034, y, -0.05)


class Interrupteur:
    """Petit interrupteur (comme sur la maquette) : piste arrondie + pastille blanche."""

    def __init__(self, parent, x, y, action, actif=False, w=0.046, h=0.024):
        self.w, self.h, self.actif = w, h, actif
        self.piste = Button(parent=parent, scale=(w, h), position=(x + w / 2, y - h / 2, -0.1),
                            color=hexcol(C["bordure"]), on_click=action, radius=0.5)
        self.piste.highlight_color = self.piste.color
        self.piste.pressed_color = self.piste.color
        self.bouton = disque(parent, x + h / 2, y - h / 2, h / 2 - 0.003, "#ffffff", z=-0.2)
        self.x, self.y = x, y
        self.maj(actif)

    def maj(self, actif):
        self.actif = actif
        couleur = hexcol(C["bleu"] if actif else C["bordure"])
        self.piste.color = couleur
        self.piste.highlight_color = couleur
        self.piste.pressed_color = couleur
        self.bouton.x = self.x + (self.w - self.h / 2 if actif else self.h / 2)


class Curseur:
    """Curseur horizontal : piste fine + partie remplie + poignée ronde.
    (x, y) = début de la piste, y = milieu vertical. Se manipule en glissant la souris."""

    def __init__(self, parent, x, y, largeur, mini, maxi, valeur, pas, on_change):
        self.mini, self.maxi, self.pas, self.largeur = mini, maxi, pas, largeur
        self.on_change = on_change
        self.x, self.y = x, y
        self.piste = rect(parent, x, y + 0.0035, largeur, 0.007, C["bordure"], r=0.0035, z=-0.1)
        self.rempli = Entity(parent=parent, double_sided=True)
        self.rempli.color = hexcol(C["bleu"])
        self.rempli.position = (x, y + 0.0035, -0.12)
        self.poignee = disque(parent, x, y, 0.0085, "#ffffff", z=-0.2)
        self.zone = Entity(parent=parent, model="quad", scale=(largeur + 0.02, 0.03), color=color.clear,
                           position=(x + largeur / 2, y, -0.3), collider="box")
        self.valeur = None
        self.definir(valeur)

    def definir(self, v):
        v = max(self.mini, min(self.maxi, v))
        v = round(v / self.pas) * self.pas
        v = max(self.mini, min(self.maxi, v))
        if v == self.valeur:
            return
        self.valeur = v
        t = (v - self.mini) / (self.maxi - self.mini)
        self.poignee.x = self.x + t * self.largeur
        self.rempli.model = maillage_rect(max(0.0005, t * self.largeur), 0.007, 0.0035) if t > 0 else None
        self.rempli.color = hexcol(C["bleu"])
        self.on_change(v)

    def contient(self):
        """Vrai si la souris est sur la zone du curseur (repère de camera.ui, le même que mouse.x / mouse.y)."""
        p = self.zone.get_position(camera.ui)
        return abs(mouse.x - p.x) <= (self.largeur + 0.02) / 2 and abs(mouse.y - p.y) <= 0.02

    def suivre(self):
        """Place la valeur selon la position de la souris (appelée tant que le bouton est enfoncé)."""
        centre = self.zone.get_position(camera.ui).x      # attention : world_x serait ~20 fois trop grand
        t = (mouse.x - (centre - self.largeur / 2)) / self.largeur
        self.definir(self.mini + t * (self.maxi - self.mini))


# ======================================================================
# Interface
# ======================================================================
class Interface:
    PW = 0.40            # largeur de la colonne de droite
    M = 0.02             # marge extérieure
    PAD = 0.016          # marge intérieure des cartes
    HC, BC = 0.40, -0.48  # haut et bas de la carte principale (et de la colonne de droite)

    def __init__(self, vue):
        self.vue = vue
        self.niveau = 3
        self.mode = "obstacle"
        self.algo = "A* (recommandé)"
        self.optimal = True
        self.aleatoire = False
        self.proba = 0.3        # probabilité qu'un événement ait lieu à chaque pas
        self.nb_obs = 1         # nombre de cases modifiées par événement
        self.vitesse = 70
        self.aspect = None
        self.trou = (-0.5, 0.5, -0.3, 0.3)     # zone où la 3D est visible (gauche, droite, bas, haut)
        self.curseurs = []
        self._curseur_actif = None
        self._etait_appuye = False
        self._alerte_signalee = False
        self._alerte_fin = 0.0
        self._dernier_statut = None

        self.racine = Entity(parent=camera.ui)
        self._construire_cadres()
        self._construire_entete()
        self._construire_carte()
        self._construire_panneau()
        self._construire_popups()
        self.afficher_niveau(3)

    # ------------------------------------------------------------------
    # Cadres opaques autour de l'ouverture 3D
    # ------------------------------------------------------------------
    def _construire_cadres(self):
        """Quatre rectangles qui cachent la 3D partout sauf dans l'ouverture de la carte principale."""
        self.cadres = [Entity(parent=self.racine, model="quad", collider="box") for _ in range(4)]
        for e in self.cadres:
            e.color = hexcol(C["page"])
        self.barre = Entity(parent=self.racine, model="quad")
        self.barre.color = hexcol(C["entete"])
        self.barre_ligne = Entity(parent=self.racine, model="quad")
        self.barre_ligne.color = hexcol(C["bordure"])
        # morceaux de la carte principale (autour de l'ouverture)
        self.carte_haut = Entity(parent=self.racine, double_sided=True)
        self.carte_bas = Entity(parent=self.racine, double_sided=True)
        self.carte_gauche = Entity(parent=self.racine, double_sided=True)
        self.carte_droite = Entity(parent=self.racine, double_sided=True)
        self.contour_haut = Entity(parent=self.racine, double_sided=True)
        self.contour_bas = Entity(parent=self.racine, double_sided=True)
        self.contour_gauche = Entity(parent=self.racine, double_sided=True)
        self.contour_droite = Entity(parent=self.racine, double_sided=True)
        self.lignes_trou = [Entity(parent=self.racine, model="quad") for _ in range(4)]
        for e in self.lignes_trou:
            e.color = hexcol(C["bordure"])

    def _poser_quad(self, e, gauche, droite, bas, haut, z):
        e.scale = (max(0.0001, droite - gauche), max(0.0001, haut - bas))
        e.position = ((gauche + droite) / 2, (bas + haut) / 2, z)

    def _poser_morceau(self, e, couleur, x, y, w, h, r, coins, z):
        e.model = maillage_rect(w, h, r, coins)
        e.color = hexcol(couleur)
        e.position = (x, y, z)

    # ------------------------------------------------------------------
    # Barre du haut : logo, onglets de niveau, état de la simulation
    # ------------------------------------------------------------------
    def _construire_entete(self):
        self.g_hg = Entity(parent=self.racine)       # ancré en haut à gauche
        self.g_hd = Entity(parent=self.racine)       # ancré en haut à droite
        # logo : carré bleu avec deux yeux
        rect(self.g_hg, 0.025, -0.014, 0.042, 0.042, C["bleu"], r=0.012, z=-0.1)
        disque(self.g_hg, 0.025 + 0.015, -0.014 - 0.019, 0.0045, "#eaf2ff", z=-0.2)
        disque(self.g_hg, 0.025 + 0.027, -0.014 - 0.019, 0.0045, "#eaf2ff", z=-0.2)
        texte(self.g_hg, "RUBON", 0.078, -0.025, 0.95, "texte", gras=True)
        texte(self.g_hg, "Robot for Urban Navigation and Barrier Obstacle Navigation", 0.078, -0.052, 0.45, "discret")
        self.pilule_entete = Pilule(self.g_hd, -0.025, -0.035, hauteur=0.036, taille=0.55)
        self.pilule_entete.maj("Prêt", "vert_fond", "#1b5a3b", "vert")

        # onglets de niveau (à gauche de la pastille)
        largeur, hauteur, droite = 0.33, 0.052, -0.26
        rect(self.g_hd, droite - largeur, -0.009, largeur, hauteur, C["carte"], r=0.012, z=0.05)
        w = (largeur - 0.012 - 0.008) / 3
        self.onglets = {}
        for i in (1, 2, 3):
            x = droite - largeur + 0.006 + (i - 1) * (w + 0.004)
            b = bouton(self.g_hd, "", x, -0.0135, w, 0.043, lambda n=i: self.afficher_niveau(n),
                       coul="carte", survol="survol", rayon=0.25)
            texte(self.g_hd, f"Niveau {i}", x + w / 2, -0.0285, 0.55, "texte", origine=(0, 0), z=-0.3, gras=True)
            texte(self.g_hd, NIVEAUX[i], x + w / 2, -0.0465, 0.4, "discret", origine=(0, 0), z=-0.3)
            self.onglets[i] = b

    # ------------------------------------------------------------------
    # Carte principale : en-tête, légende, commandes
    # ------------------------------------------------------------------
    def _construire_carte(self):
        g = self.g_carte = Entity(parent=self.racine)
        CH = self.HC - self.BC
        # --- en-tête ---
        rect(g, 0.018, -0.017, 0.04, 0.04, C["bordure"], r=0.011, z=-0.1)
        for dx in (0.010, 0.022):
            for dy in (0.010, 0.022):
                rect(g, 0.018 + dx, -0.017 - dy, 0.008, 0.008, C["titre"], r=0.002, z=-0.2)
        texte(g, "Environnement de simulation", 0.07, -0.027, 0.85, "texte", gras=True)
        self.sous_titre = texte(g, "", 0.07, -0.053, 0.48, "discret")
        self.pilule_carte = Pilule(g, 1.0, -0.0375, hauteur=0.036, taille=0.55)
        self.pilule_carte.maj("Prêt", "carte2", "bordure", "discret")

        # --- légende : les trois premières puces servent aussi à choisir l'outil ---
        y_leg = -(CH - 0.095)
        y_cmd = -(CH - 0.0375)
        self.puces = {}
        x = 0.02
        for nom, ident, coul in (("Robot", "depart", C["bleu"]), ("Destination", "destination", C["vert"]),
                                 ("Obstacle", "obstacle", C["obstacle"])):
            t = texte(g, nom, 0, y_leg, 0.5, "discret", z=-0.3)
            largeur = larg(t) + 0.046
            b = bouton(g, "", x, y_leg + 0.016, largeur, 0.032, lambda i=ident: self._choisir_outil(i),
                       coul="carte", survol="survol", rayon=0.3)
            disque(g, x + 0.017, y_leg, 0.0048, coul, z=-0.25)
            t.x = x + 0.03
            self.puces[ident] = b
            x += largeur + 0.006
        # échantillon « Chemin calculé »
        for k in range(3):
            rect(g, x + 0.012 + k * 0.011, y_leg + 0.0015, 0.007, 0.003, C["chemin"], z=-0.2)
        texte(g, "Chemin calculé", x + 0.052, y_leg, 0.5, "discret")
        self.txt_grille = texte(g, "", 1.0, y_leg, 0.5, "discret", origine=(0.5, 0))
        self.btn_effacer = bouton(g, "Effacer", 0, y_leg + 0.016, 0.08, 0.032, self._appeler("effacer"),
                                  coul="carte2", taille=0.5)
        self.btn_generer = bouton(g, "Générer", 0, y_leg + 0.016, 0.085, 0.032, self._appeler("generer"),
                                  coul="carte2", taille=0.5)

        # --- commandes ---
        h = 0.047
        top = y_cmd + h / 2
        self.btn_lancer = bouton(g, "Lancer le robot", 0, top, 0.19, h, self._appeler("demarrer"), coul="bleu",
                                 survol="bleu_h", taille=0.6)
        self.icone_lancer = Entity(parent=g, model=maillage_triangle(0, 0, 0.0055, 0.014), double_sided=True)
        self.icone_lancer.color = hexcol("#ffffff")
        self.btn_pause = bouton(g, "Pause", 0, top, 0.10, h, self._appeler("pause"), taille=0.6)
        self.btn_pas = bouton(g, "Pas à pas", 0, top, 0.13, h, self._appeler("pas"), taille=0.6)
        self.btn_calculer = bouton(g, "Calculer le chemin", 0, top, 0.18, h, self._appeler("calculer"), taille=0.6)
        self.btn_reinit = bouton(g, "Réinitialiser", 0, top, 0.15, h, self._appeler("reinitialiser"), taille=0.6)
        self.lbl_vitesse = texte(g, "Vitesse", 0, y_cmd, 0.55, "discret", gras=True)
        self.txt_vitesse = texte(g, "70", 0, y_cmd, 0.6, "texte", origine=(0.5, 0), gras=True)   # avant le curseur
        self.cur_vitesse = Curseur(g, 0, y_cmd, 0.16, 1, 100, 70, 1, self._regler_vitesse)
        self.curseurs.append(self.cur_vitesse)
        self.y_cmd, self.y_leg = y_cmd, y_leg

    # ------------------------------------------------------------------
    # Colonne de droite
    # ------------------------------------------------------------------
    def _construire_panneau(self):
        self.g_panneau = Entity(parent=self.racine)
        P, W = self.PAD, self.PW
        lw = W - 2 * P
        # ---------- Algorithme ----------
        a = self.carte_algo = Carte(self.g_panneau, W, 0.325, niveau=1)
        texte(a, "CONFIGURATION", P, -0.019, 0.42, "titre", z=-0.1, gras=True)
        texte(a, "Algorithme", P, -0.043, 0.9, "texte", z=-0.1, gras=True)
        self.rangs = {}
        haut = 0.038
        for i, nom in enumerate(ALGOS):
            titre, desc, badge = ALGO_INFOS[nom]
            y = -0.07 - i * 0.042
            yc = y - haut / 2
            bord = rect(a, P - 0.002, y + 0.002, lw + 0.004, haut + 0.004, C["bordure"], r=0.012, z=-0.05)
            b = bouton(a, "", P, y, lw, haut, lambda n=nom: self._choisir_algo(n), coul="carte2", survol="survol", rayon=0.3)
            anneau = disque(a, P + 0.019, yc, 0.0075, C["discret"], z=-0.3)
            centre = disque(a, P + 0.019, yc, 0.0047, C["carte2"], z=-0.35)
            t1 = texte(a, titre, P + 0.039, yc + 0.0085, 0.6, "texte", z=-0.3, gras=True)
            t2 = texte(a, desc, P + 0.039, yc - 0.0085, 0.4, "discret", z=-0.3)
            pastille = None
            if badge:
                tb = texte(a, badge, 0, 0, 0.36, "titre", origine=(0, 0), z=-0.4, gras=True)
                wb = larg(tb) + 0.02
                xb = P + lw - 0.012 - wb
                fond_b = rect(a, xb, yc + 0.0095, wb, 0.019, C["bleu_fond"], r=0.0095, z=-0.3)
                tb.position = (xb + wb / 2, yc, -0.4)
                pastille = (fond_b, tb)
            self.rangs[nom] = dict(bord=bord, bouton=b, anneau=anneau, centre=centre, pastille=pastille,
                                   textes=(t1, t2))
        y_opt = -0.07 - 5 * 0.042 - 0.012                      # centre de la ligne « mode optimal / limite »
        txt = texte(a, "Mode optimal", P, y_opt, 0.52, "discret", gras=True)
        self.sw_optimal = Interrupteur(a, P + 0.108, y_opt + 0.012, self._basculer_optimal, actif=self.optimal)
        t_lim = texte(a, "Limite (ms)", P + 0.175, y_opt, 0.52, "discret", gras=True)
        self.ent_limite = InputField(parent=a, scale=(0.09, 0.032), position=(W - P - 0.045, y_opt, -0.1),
                                     default_value="", character_limit=7, limit_content_to="0123456789.,")
        self.ent_limite.color = hexcol(C["carte2"])
        self.optionnel_algo = [txt, t_lim, self.ent_limite, self.sw_optimal.piste, self.sw_optimal.bouton]

        # ---------- Performances ----------
        p = self.carte_perf = Carte(self.g_panneau, W, 0.252, niveau=1)
        texte(p, "RÉSULTATS EN DIRECT", P, -0.019, 0.42, "titre", gras=True)
        texte(p, "Performances", P, -0.043, 0.9, "texte", gras=True)
        self.tuiles = {}
        w = (lw - 2 * 0.008) / 3
        for i, (cle, lib, coul) in enumerate((("longueur", "Longueur", C["bleu"]),
                                              ("explorees", "Explorées", C["orange"]),
                                              ("temps", "Temps", C["vert"]))):
            x = P + i * (w + 0.008)
            rect(p, x, -0.068, w, 0.08, C["carte2"], r=0.01, z=-0.05)
            disque(p, x + 0.014, -0.082, 0.0048, coul, z=-0.1)
            texte(p, lib, x + 0.026, -0.082, 0.42, "discret")
            valeur = texte(p, "–", x + 0.012, -0.108, 1.0, "texte", gras=True)
            unite = texte(p, ("cases", "cases", "ms")[i], x + 0.012, -0.136, 0.4, "discret")
            self.tuiles[cle] = (valeur, unite, x + 0.012)
        self.bande_temps = rect(p, P, -0.156, lw, 0.038, C["carte2"], r=0.01, z=-0.05)
        self.txt_temps = texte(p, "T(m) : –", P + 0.012, -0.175, 0.5, "discret", gras=True)
        self.txt_verdict = texte(p, " ", W - P - 0.012, -0.175, 0.55, "vert", origine=(0.5, 0), gras=True)
        self.btn_comparer = bouton(p, "Comparer les algorithmes", P, -0.2, lw, 0.038, self._appeler("comparer"),
                                   coul="carte2", taille=0.5)
        self.optionnel_perf = [self.bande_temps, self.txt_temps, self.txt_verdict, self.btn_comparer]

        # ---------- Obstacles dynamiques ----------
        d = self.carte_dyn = Carte(self.g_panneau, W, 0.23, niveau=2)
        texte(d, "NIVEAUX 2 & 3", P, -0.019, 0.42, "titre", gras=True)
        texte(d, "Obstacles dynamiques", P, -0.043, 0.9, "texte", gras=True)
        self.sw_alea = Interrupteur(d, W - P - 0.046, -0.016, self._basculer_alea, actif=self.aleatoire)
        texte(d, "Bloque une case du trajet pour forcer un recalcul.", P, -0.072, 0.42, "discret")
        texte(d, "Probabilité p", P, -0.102, 0.5, "discret", gras=True)
        self.txt_proba = texte(d, "0,30", W - P, -0.102, 0.55, "texte", origine=(0.5, 0), gras=True)
        self.cur_proba = Curseur(d, P + 0.12, -0.102, lw - 0.12 - 0.055, 0.0, 1.0, 0.3, 0.01, self._regler_proba)
        texte(d, "Nb par pas", P, -0.134, 0.5, "discret", gras=True)
        self.txt_nb = texte(d, "1", W - P, -0.134, 0.55, "texte", origine=(0.5, 0), gras=True)
        self.cur_nb = Curseur(d, P + 0.12, -0.134, lw - 0.12 - 0.055, 1, 30, 1, 1, self._regler_nb)
        self.curseurs += [self.cur_proba, self.cur_nb]
        bouton(d, "Simuler un obstacle", P, -0.152, lw, 0.038, self._simuler_obstacle, coul="carte2", taille=0.55)
        texte(d, ">", W - P - 0.016, -0.171, 0.7, "texte", z=-0.3, gras=True)
        texte(d, "Recalculs effectués", P, -0.212, 0.5, "discret", gras=True)
        self.txt_recalculs = texte(d, "0", W - P, -0.212, 0.6, "texte", origine=(0.5, 0), gras=True)
        self._regler_proba(0.3)

    # ------------------------------------------------------------------
    # Fenêtres : alerte « aucun chemin » et comparaison
    # ------------------------------------------------------------------
    def _construire_popups(self):
        # --- alerte avec triangle de warning ---
        self.alerte = Entity(parent=self.racine, z=-2)
        W, H = 0.54, 0.18
        self.alerte_w = W
        rect(self.alerte, -0.003, 0.003, W + 0.006, H + 0.006, C["orange"], r=0.02, z=0.02)
        rect(self.alerte, 0, 0, W, H, "#131f36", r=0.017)
        self.icone_alerte = Entity(parent=self.alerte, position=(0.065, -0.09, -0.1))
        tri = Entity(parent=self.icone_alerte, model=maillage_triangle(0, 0, 0.042, 0.075), double_sided=True)
        tri.color = hexcol(C["orange"])
        texte(self.icone_alerte, "!", 0, -0.008, 1.5, "#1a1205", origine=(0, 0), z=-0.1, gras=True)
        texte(self.alerte, "Aucun chemin trouvé", 0.13, -0.04, 0.95, "texte", gras=True)
        texte(self.alerte, "Le robot ne peut pas atteindre la destination :", 0.13, -0.077, 0.5, "discret")
        texte(self.alerte, "elle est entourée d'obstacles. Retirez-en un", 0.13, -0.097, 0.5, "discret")
        texte(self.alerte, "ou déplacez la destination.", 0.13, -0.117, 0.5, "discret")
        bouton(self.alerte, "Compris", W - 0.11, -H + 0.011 + 0.036, 0.098, 0.036, self._fermer_alerte,
               coul="bleu", survol="bleu_h", taille=0.55)
        bouton(self.alerte, "x", W - 0.038, -0.008, 0.03, 0.03, self._fermer_alerte, coul="carte2", taille=0.55)
        self.alerte.enabled = False

        # --- comparaison ---
        self.compar = Entity(parent=self.racine, z=-2)
        W2, H2 = 0.72, 0.28
        self.compar_w, self.compar_h = W2, H2
        rect(self.compar, -0.003, 0.003, W2 + 0.006, H2 + 0.006, C["bordure"], r=0.02, z=0.02)
        rect(self.compar, 0, 0, W2, H2, "#131f36", r=0.017)
        texte(self.compar, "Comparaison des algorithmes", 0.02, -0.032, 0.85, "texte", gras=True)
        bouton(self.compar, "x", W2 - 0.042, -0.014, 0.03, 0.03, self._fermer_comparaison, coul="carte2", taille=0.55)
        xs = (0.02, 0.37, 0.47, 0.60)
        self.cellules = []
        for i in range(6):
            rang = []
            for j in range(4):
                libelle = ("Algorithme", "Long.", "Explorées", "ms")[j] if i == 0 else ""
                t = texte(self.compar, libelle, xs[j], -0.078 - i * 0.032, 0.5,
                          "discret" if i == 0 else "texte", gras=(i == 0))
                rang.append(t)
            self.cellules.append(rang)
        self.compar.enabled = False

    # ------------------------------------------------------------------
    # Fabrique de commandes
    # ------------------------------------------------------------------
    def _appeler(self, nom):
        return lambda: self.vue._appeler(nom)

    # ------------------------------------------------------------------
    # Réglages et état
    # ------------------------------------------------------------------
    def _choisir_outil(self, ident):
        self.mode = ident
        for i, b in self.puces.items():
            b.color = hexcol(C["bleu_fond"] if i == ident else C["carte"])
        self.sous_titre.text = {
            "obstacle": "Cliquez sur une case pour ajouter ou retirer un obstacle",
            "depart": "Cliquez sur une case libre pour placer le départ du robot",
            "destination": "Cliquez sur une case libre pour placer la destination",
        }[ident]

    def _choisir_algo(self, nom):
        self.algo = nom
        for n, r in self.rangs.items():
            actif = n == nom
            r["bord"].color = hexcol(C["bleu"] if actif else C["bordure"])
            r["bouton"].color = hexcol(C["bleu_fond"] if actif else C["carte2"])
            r["bouton"].highlight_color = hexcol(C["bleu_fond"] if actif else C["survol"])
            r["anneau"].color = hexcol(C["bleu"] if actif else C["discret"])
            r["centre"].color = hexcol(C["bleu"] if actif else C["carte2"])
        self.vue._appeler("options")

    def _basculer_optimal(self):
        self.optimal = not self.optimal
        self.sw_optimal.maj(self.optimal)
        self.vue._appeler("options")

    def _basculer_alea(self):
        self.aleatoire = not self.aleatoire
        self.sw_alea.maj(self.aleatoire)

    def _regler_proba(self, v):
        self.proba = round(v, 2)
        self.txt_proba.text = f"{self.proba:.2f}".replace(".", ",")

    def _regler_nb(self, v):
        self.nb_obs = int(v)
        self.txt_nb.text = str(self.nb_obs)

    def _regler_vitesse(self, v):
        self.vitesse = int(v)
        self.txt_vitesse.text = str(self.vitesse)
        if hasattr(self.vue, "scene"):
            self.vue.scene.vitesse = vitesse_effective(self.vitesse)

    def _simuler_obstacle(self):
        self.vue.simuler_obstacle()

    # ------------------------------------------------------------------
    # Niveaux et disposition
    # ------------------------------------------------------------------
    def afficher_niveau(self, n):
        self.niveau = n
        for i, b in self.onglets.items():
            b.color = hexcol(C["bleu_fond"] if i == n else C["carte"])
            b.highlight_color = hexcol(C["bleu_fond"] if i == n else C["survol"])
        self._choisir_outil(self.mode)
        self._choisir_algo(self.algo)
        self._disposer()

    def _disposer(self):
        A = window.aspect_ratio
        self.aspect = A
        M, PW = self.M, self.PW
        hc, bc = self.HC, self.BC                         # haut / bas de la carte principale
        gc, dc = -A / 2 + M, A / 2 - 2 * M - PW           # bords gauche / droit de la carte principale
        cw = dc - gc
        l, r = gc + 0.01, dc - 0.01                        # ouverture 3D
        t, b = hc - 0.075, bc + 0.115
        self.trou = (l, r, b, t)

        # --- cadres qui cachent la 3D autour de l'ouverture ---
        self._poser_quad(self.cadres[0], -A / 2, A / 2, t, 0.5, 2.5)
        self._poser_quad(self.cadres[1], -A / 2, A / 2, -0.5, b, 2.5)
        self._poser_quad(self.cadres[2], -A / 2, l, b, t, 2.5)
        self._poser_quad(self.cadres[3], r, A / 2, b, t, 2.5)
        self._poser_quad(self.barre, -A / 2, A / 2, 0.43, 0.5, 2.2)
        self._poser_quad(self.barre_ligne, -A / 2, A / 2, 0.4285, 0.43, 2.1)

        # --- carte principale, en quatre morceaux + contours ---
        e = 0.0025
        rd = 0.016
        self._poser_morceau(self.carte_haut, C["carte"], gc, hc, cw, hc - t, rd, (1, 1, 0, 0), 0.1)
        self._poser_morceau(self.carte_bas, C["carte"], gc, b, cw, b - bc, rd, (0, 0, 1, 1), 0.1)
        self._poser_morceau(self.carte_gauche, C["carte"], gc, t, l - gc, t - b, 0, (0, 0, 0, 0), 0.1)
        self._poser_morceau(self.carte_droite, C["carte"], r, t, dc - r, t - b, 0, (0, 0, 0, 0), 0.1)
        self._poser_morceau(self.contour_haut, C["bordure"], gc - e, hc + e, cw + 2 * e, hc - t + e, rd + e, (1, 1, 0, 0), 0.2)
        self._poser_morceau(self.contour_bas, C["bordure"], gc - e, b, cw + 2 * e, b - bc + e, rd + e, (0, 0, 1, 1), 0.2)
        self._poser_morceau(self.contour_gauche, C["bordure"], gc - e, t, l - gc + e, t - b, 0, (0, 0, 0, 0), 0.2)
        self._poser_morceau(self.contour_droite, C["bordure"], r, t, dc - r + e, t - b, 0, (0, 0, 0, 0), 0.2)
        ep = 0.002
        self._poser_quad(self.lignes_trou[0], l, r, t - ep, t, 0.05)
        self._poser_quad(self.lignes_trou[1], l, r, b, b + ep, 0.05)
        self._poser_quad(self.lignes_trou[2], l, l + ep, b, t, 0.05)
        self._poser_quad(self.lignes_trou[3], r - ep, r, b, t, 0.05)

        # --- groupes ancrés ---
        self.g_hg.position = (-A / 2, 0.5, 0)
        self.g_hd.position = (A / 2, 0.5, 0)
        self.g_carte.position = (gc, hc, 0)
        self.g_panneau.position = (A / 2 - M - PW, hc, 0)
        self.pilule_carte.ancrer(cw - 0.02)

        # --- légende : partie droite ---
        self.txt_grille.x = cw - 0.02
        self.btn_generer.enabled = self.niveau >= 3
        fin = cw - 0.02 - larg(self.txt_grille) - 0.02          # bord gauche de « Grille 200 × 200 » moins une marge
        if self.niveau >= 3:
            self.btn_generer.x = fin - 0.085 / 2
            self.btn_effacer.x = fin - 0.085 - 0.006 - 0.08 / 2
        else:
            self.btn_effacer.x = fin - 0.08 / 2

        # --- commandes : « Lancer le robot » existe à tous les niveaux ---
        boutons = [(self.btn_lancer, 0.19), (self.btn_calculer, 0.18), (self.btn_reinit, 0.15)]
        if self.niveau >= 2:
            boutons = [(self.btn_lancer, 0.19), (self.btn_pause, 0.10), (self.btn_pas, 0.13),
                       (self.btn_calculer, 0.18), (self.btn_reinit, 0.15)]
        for bt in (self.btn_lancer, self.btn_pause, self.btn_pas, self.btn_calculer, self.btn_reinit):
            bt.enabled = any(bt is x for x, _ in boutons)
        x = 0.02
        for bt, w in boutons:
            bt.x = x + w / 2
            x += w + 0.008
        self.icone_lancer.position = (0.02 + 0.026, self.y_cmd, -0.3)

        # --- vitesse : à droite de la barre de commandes (à tous les niveaux) ---
        libre = cw - x - 0.02 - 0.12
        largeur = max(0.06, min(0.18, libre))
        self.cur_vitesse.largeur = largeur
        gauche = cw - 0.02 - 0.04 - largeur - 0.01
        self.cur_vitesse.x = gauche
        self.cur_vitesse.piste.model = maillage_rect(largeur, 0.007, 0.0035)
        self.cur_vitesse.piste.color = hexcol(C["bordure"])
        self.cur_vitesse.piste.position = (gauche, self.y_cmd + 0.0035, -0.1)
        self.cur_vitesse.rempli.position = (gauche, self.y_cmd + 0.0035, -0.12)
        self.cur_vitesse.zone.scale = (largeur + 0.02, 0.03)
        self.cur_vitesse.zone.position = (gauche + largeur / 2, self.y_cmd, -0.3)
        self.cur_vitesse.zone.collider = "box"
        self.cur_vitesse.valeur = None
        self.cur_vitesse.definir(self.vitesse)
        self.lbl_vitesse.position = (gauche - larg(self.lbl_vitesse) - 0.012, self.y_cmd, -0.1)
        self.lbl_vitesse.enabled = self.lbl_vitesse.x > x + 0.01       # fenêtre étroite : on masque « Vitesse »
        self.txt_vitesse.position = (cw - 0.02, self.y_cmd, -0.1)

        # --- colonne de droite : empilement selon le niveau ---
        n3 = self.niveau >= 3
        for e in self.optionnel_algo:
            e.enabled = n3
        for e in self.optionnel_perf:
            e.enabled = n3
        for nom, rang in self.rangs.items():
            visible = n3 or nom in ("A* (recommandé)", "Dijkstra", "BFS")
            for k in ("bord", "bouton", "anneau", "centre"):
                rang[k].enabled = visible
            for e in rang["textes"]:
                e.enabled = visible
            if rang["pastille"]:
                for e in rang["pastille"]:
                    e.enabled = visible
        self.carte_algo.redimensionner(0.325 if n3 else 0.07 + 2 * 0.042 + 0.038 + 0.014)
        self.carte_perf.redimensionner(0.252 if n3 else 0.162)
        y = 0.0
        for carte in (self.carte_algo, self.carte_perf, self.carte_dyn):
            carte.enabled = carte.niveau <= self.niveau
            if carte.enabled:
                carte.position = (0, y, 0)
                y -= carte.hauteur + 0.012
        # --- fenêtres centrées sur l'ouverture 3D ---
        cx, cy = (l + r) / 2, (t + b) / 2
        self.alerte.position = (cx - self.alerte_w / 2, t - 0.02, -2)
        self.compar.position = (cx - self.compar_w / 2, cy + self.compar_h / 2, -2)

    # ------------------------------------------------------------------
    # Mise à jour à chaque image
    # ------------------------------------------------------------------
    def souris_dans_trou(self):
        l, r, b, t = self.trou
        return l <= mouse.x <= r and b <= mouse.y <= t

    def mettre_a_jour(self):
        if window.aspect_ratio != self.aspect:
            self._disposer()
        # curseurs : le glissement commence au clic sur la piste et continue même si la souris sort de la piste
        appuye = bool(mouse.left)
        if not appuye:
            self._curseur_actif = None
        elif not self._etait_appuye:                       # le clic vient de commencer
            for c in self.curseurs:
                if est_visible(c.zone) and c.contient():
                    self._curseur_actif = c
                    break
        self._etait_appuye = appuye
        if self._curseur_actif is not None:
            self._curseur_actif.suivre()
        # alerte : petite pulsation du triangle et fermeture automatique
        if self.alerte.enabled:
            self.icone_alerte.scale = 1 + 0.06 * cos(monotonic() * 5)
            if monotonic() > self._alerte_fin:
                self.alerte.enabled = False

    # ------------------------------------------------------------------
    # Affichage (appelé par la vue)
    # ------------------------------------------------------------------
    def afficher_statut(self, texte_statut, ok=True):
        if (texte_statut, ok) == self._dernier_statut:
            return
        self._dernier_statut = (texte_statut, ok)
        if ok:
            self.pilule_carte.maj(texte_statut, "vert_fond", "#1b5a3b", "vert")
        else:
            self.pilule_carte.maj(texte_statut, "rouge_fond", "#6b2a30", "rouge")
        # pastille du haut : état de la simulation
        if texte_statut in ("En route", "Replanification"):
            self.pilule_entete.maj("Simulation active", "vert_fond", "#1b5a3b", "vert")
        elif texte_statut == "En pause":
            self.pilule_entete.maj("En pause", "#2d2410", "#6b5420", "orange")
        elif not ok:
            self.pilule_entete.maj("Aucun chemin", "rouge_fond", "#6b2a30", "rouge")
        else:
            self.pilule_entete.maj("Prêt", "carte", "bordure", "discret")
        # fenêtre d'alerte : un clic sur « Calculer » la réaffiche toujours, la répétition des pas la montre une fois
        if not ok:
            repetition = "pour l'instant" in texte_statut
            if not (repetition and self._alerte_signalee):
                self.afficher_alerte()
            self._alerte_signalee = True
        else:
            self._alerte_signalee = False
            self.alerte.enabled = False

    def afficher_alerte(self):
        self.compar.enabled = False
        self.alerte.enabled = True
        self._alerte_fin = monotonic() + 8.0

    def _fermer_alerte(self):
        self.alerte.enabled = False

    def _fermer_comparaison(self):
        self.compar.enabled = False

    def afficher_stats(self, longueur, explorees, temps_ms, replanifications):
        def fmt(v, f="{}"):
            return "–" if v is None else f.format(v)
        valeurs = {"longueur": fmt(longueur), "explorees": fmt(explorees), "temps": fmt(temps_ms, "{:.2f}")}
        for cle, (val, unite, x) in self.tuiles.items():
            val.text = valeurs[cle]
        self.txt_recalculs.text = str(replanifications)

    def afficher_info_temps(self, tm_ms, moyenne_ms, respecte):
        """tm_ms = limite théorique T(m), moyenne_ms = temps moyen mesuré, respecte = bool."""
        if tm_ms is None:
            self.txt_temps.text, self.txt_verdict.text = "T(m) : –", " "
            return
        if moyenne_ms is None:
            self.txt_temps.text = f"T(m) {tm_ms:.1f} ms · moy –"
            self.txt_verdict.text = " "
            return
        self.txt_temps.text = f"T(m) {tm_ms:.1f} ms · moy {moyenne_ms:.2f} ms"
        self.txt_verdict.text = "OK" if respecte else "DÉPASSÉ"
        self.txt_verdict.color = hexcol(C["vert"] if respecte else C["rouge"])

    def afficher_comparaison(self, lignes):
        for i in range(1, 6):
            valeurs = lignes[i - 1] if i - 1 < len(lignes) else ("",) * 4
            for j, v in enumerate(valeurs):
                self.cellules[i][j].text = str(v)
        self.alerte.enabled = False
        self.compar.enabled = True