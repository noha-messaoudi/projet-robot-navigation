"""Constantes partagées : taille de la grille, couleurs, polices, algorithmes, modes."""
LIGNES = 200
COLONNES = 200

# Palette RUBON (thème sombre bleu nuit)
C = dict(
    page="#0a1222",        # fond de la fenêtre
    entete="#0c1628",      # barre du haut
    carte="#101b2f",       # fond des cartes
    carte2="#0b1525",      # fond des sous-éléments (tuiles, lignes)
    survol="#16263f",      # survol des boutons discrets
    bordure="#1f2f4d",     # contour des cartes
    texte="#ffffff",       # texte principal : blanc
    discret="#c3cee4",     # texte secondaire : gris-bleu clair (lisible)
    titre="#9cc2ff",       # petits titres bleus
    bleu="#3b82f6",
    bleu_h="#2f6fd8",
    bleu_fond="#12284d",   # ligne sélectionnée
    vert="#22c55e",
    vert_fond="#0f2d22",
    rouge="#f87171",
    rouge_fond="#35161a",
    orange="#f59e0b",
    # --- scène 3D ---
    fond="#0a1222",
    sol="#0e1b33",
    panneau2="#142240",
    grille="#1a2c4c",
    explore="#173a78",
    obstacle="#8190a6",
    chemin="#5b9cff",
    selection="#2b57a8",
)

# nom affiché -> identifiant utilisé par le modèle
ALGOS = {
    "A* (recommandé)": "astar",
    "Dijkstra": "dijkstra",
    "BFS": "bfs",
    "Hybride / Personnalisé": "hybride",
    "Auto (Dynamique)": "auto",
}

# nom affiché -> (titre de la ligne, description, badge)
ALGO_INFOS = {
    "A* (recommandé)": ("A* (A-star)", "Rapide et optimal avec heuristique", "Recommandé"),
    "Dijkstra": ("Dijkstra", "Optimal, explore uniformément", ""),
    "BFS": ("BFS (largeur)", "Plus court chemin, explore par couches", ""),
    "Hybride / Personnalisé": ("Hybride DP + Glouton", "A* + mémoïsation + poids glouton", "Perso"),
    "Auto (Dynamique)": ("Auto (dynamique)", "Choisit l'algorithme selon la situation", "Niveau 3"),
}

MODES = {"Obstacle": "obstacle", "Départ": "depart", "Destination": "destination"}

NIVEAUX = {1: "Facile", 2: "Moyen", 3: "Difficile"}

HAUTEUR_OBSTACLE = 1.3   # hauteur des blocs d'obstacle (1 case = 1 unité)
TAILLE_BLOC = 25         # les obstacles sont regroupés en blocs de 25 x 25 cases (mise à jour rapide)

# Polices : Ursina cherche les polices dans le dossier "fonts" placé à côté du fichier lancé (main.py)
from ursina import application

POLICE = "Lato-Regular.ttf"
POLICE_GRAS = "Lato-Bold.ttf"
POLICE_OK = (application.fonts_folder / POLICE).exists() and (application.fonts_folder / POLICE_GRAS).exists()