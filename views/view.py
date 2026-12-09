"""Fenêtre Ursina : relie la scène 3D, l'interface 2D et le contrôleur."""
import random
from time import monotonic
from panda3d.core import loadPrcFileData
loadPrcFileData("", "audio-library-name null")
from ursina import Entity, Text, Ursina, held_keys, mouse, window
from .config import ALGOS, COLONNES, LIGNES, POLICE, POLICE_OK
from .interface3d import Interface, vitesse_effective
from .scene3d import Scene3D


class _Moteur(Entity):
    """Reçoit update() et input() d'Ursina et les transmet à la vue."""

    def __init__(self, vue):
        super().__init__()
        self.vue = vue

    def update(self):
        self.vue._image()

    def input(self, key):
        self.vue._touche(key)


class Vue:
    def __init__(self, lignes=LIGNES, colonnes=COLONNES, taille_case=None):
        self.lignes, self.colonnes = lignes, colonnes
        self.app = Ursina(title="RUBON – Navigation du robot (3D)", borderless=False, development_mode=False)
        for nom in ("exit_button", "fps_counter"):           # petits éléments par défaut d'Ursina
            try:
                getattr(window, nom).enabled = False
                getattr(window, nom).visible = False
            except AttributeError:
                pass
        if POLICE_OK:                                   # police Lato, plus claire que la police par défaut
            Text.default_font = POLICE
            Text.default_resolution = 1080 * Text.size   # texte plus net
        self.commandes: dict = {}
        self._taches: dict = {}
        self._compteur = 0
        self._derniere_case = None
        self._peint = False
        self.scene = Scene3D(lignes, colonnes)
        self.ui = Interface(self)
        self.scene.souris_dans_vue = self.ui.souris_dans_trou
        self.ui.txt_grille.text = f"Grille {colonnes} × {lignes}"
        self._moteur = _Moteur(self)

    # ---------- liaison avec le contrôleur ----------
    def lier(self, **commandes):
        self.commandes.update(commandes)

    def _appeler(self, nom, *args):
        fn = self.commandes.get(nom)
        return fn(*args) if fn else None

    def programmer(self, delai_ms, fonction):
        self._compteur += 1
        self._taches[self._compteur] = (monotonic() + delai_ms / 1000, fonction)
        return self._compteur

    def annuler(self, ident):
        self._taches.pop(ident, None)

    def mainloop(self):
        self.app.run()

    run = mainloop

    # ---------- lecture des contrôles ----------
    def mode(self): return self.ui.mode
    def algorithme_choisi(self): return ALGOS[self.ui.algo]
    def mode_optimal(self): return self.ui.optimal
    def limite_texte(self): return self.ui.ent_limite.text.strip()
    def obstacles_aleatoires(self): return self.ui.aleatoire
    def vitesse(self): return vitesse_effective(self.ui.vitesse)   # 1 à 60 pas par seconde

    def proba_obstacles(self):
        """Probabilité d'événement par pas, entre 0.0 et 1.0."""
        return float(max(0.0, min(1.0, self.ui.proba)))

    def nb_obstacles_dynamiques(self):
        """Nombre de cases modifiées par événement, au moins 1."""
        return max(1, int(self.ui.nb_obs))

    # ---------- bouton « Simuler un obstacle » ----------
    def simuler_obstacle(self):
        """Pose un obstacle sur le trajet du robot pour forcer un recalcul.
        Utilise la commande « simuler_obstacle » du contrôleur si elle existe, sinon passe par « clic »."""
        if "simuler_obstacle" in self.commandes:
            self._appeler("simuler_obstacle")
            return
        chemin = self.scene.chemin
        if len(chemin) < 4:
            self.afficher_statut("Calculez d'abord un chemin")
            return
        case = random.choice(chemin[2:-1])
        ancien = self.ui.mode
        self.ui.mode = "obstacle"
        self._appeler("clic", *case)
        self._appeler("relache")
        self.ui.mode = ancien

    # ---------- boucle d'animation et saisie ----------
    def _image(self):
        maintenant = monotonic()
        for ident, (heure, fn) in list(self._taches.items()):
            if heure <= maintenant:
                self._taches.pop(ident, None)
                fn()
        self.ui.mettre_a_jour()
        self.scene.cadrer(self.ui.trou, window.aspect_ratio)
        self.scene.mettre_a_jour()
        if self._peint and held_keys["left mouse"] and mouse.hovered_entity is self.scene.sol and mouse.world_point:
            case = self.scene.case_depuis_point(mouse.world_point)
            if case and case != self._derniere_case:
                self._derniere_case = case
                self._appeler("glisser", *case)

    def _sur_la_scene(self):
        """Vrai si la souris est sur le sol 3D (et non sur l'interface)."""
        e = mouse.hovered_entity
        return e is None or e is self.scene.sol

    def _touche(self, key):
        if key == "left mouse down" and mouse.hovered_entity is self.scene.sol and mouse.world_point \
                and not held_keys["left shift"]:
            case = self.scene.case_depuis_point(mouse.world_point)
            if case:
                self._peint, self._derniere_case = True, case
                self._appeler("clic", *case)
        elif key == "left mouse up":
            if self._peint:
                self._appeler("relache")
            self._peint = False
        elif key == "scroll up":
            if self._sur_la_scene():
                self.scene.zoom(1)
        elif key == "scroll down":
            if self._sur_la_scene():
                self.scene.zoom(-1)
        elif key == "r":
            self.scene.reinitialiser_camera()

    # ---------- affichage (appelé par le contrôleur) ----------
    def afficher_niveau(self, n): self.ui.afficher_niveau(n)
    def afficher_statut(self, texte, ok=True): self.ui.afficher_statut(texte, ok)

    def afficher_stats(self, longueur, explorees, temps_ms, replanifications):
        self.ui.afficher_stats(longueur, explorees, temps_ms, replanifications)

    def afficher_info_temps(self, tm_ms, moyenne_ms, respecte):
        self.ui.afficher_info_temps(tm_ms, moyenne_ms, respecte)

    def afficher_comparaison(self, lignes): self.ui.afficher_comparaison(lignes)
    def poser_obstacle(self, case): self.scene.poser_obstacle(case)
    def retirer_obstacle(self, case): self.scene.retirer_obstacle(case)
    def dessiner_obstacles(self, obstacles): self.scene.dessiner_obstacles(obstacles)
    def dessiner_explorees(self, cases): self.scene.dessiner_explorees(cases)

    def dessiner_trajet(self, chemin, position, destination):
        self.scene.dessiner_trajet(chemin, position, destination)