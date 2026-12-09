"""Scène 3D (Ursina) : sol, obstacles, cases explorées, trajet pointillé, robot, destination, caméra."""
from math import atan2, degrees, sin

from ursina import Entity, Vec3, Vec4, camera, clamp, color, held_keys, mouse, time, window
from .config import C, HAUTEUR_OBSTACLE, TAILLE_BLOC
from .outils3d import ajouter_boite, ajouter_disque, ajouter_plat, maillage, rgb


def hexcol(h):
    return color.hex(h)


class Scene3D:
    def __init__(self, lignes, colonnes):
        self.L, self.N = lignes, colonnes
        self.obstacles = set()
        self.par_bloc = {}        # (bi, bj) -> {cases}
        self.blocs = {}           # (bi, bj) -> Entity
        self.sales = set()        # blocs à reconstruire
        self.position_cible = None
        self.cap_cible = 0.0
        self.vitesse = 60
        self.chemin = []          # dernier trajet dessiné (utile pour « Simuler un obstacle »)
        self.souris_dans_vue = lambda: True   # remplacé par la vue : la souris est-elle dans la zone 3D ?
        self._hf = None
        self.distance_defaut = self.N * 2.1
        window.color = hexcol(C["page"])

        self._construire_sol()
        self.explorees = Entity(model=None, double_sided=True)
        self.trajet = Entity(model=None, double_sided=True)
        self._construire_robot()
        self._construire_destination()
        self._construire_camera()

    # ---------- coordonnées ----------
    def monde(self, case, hauteur=0.0):
        l, c = case
        return Vec3(c + 0.5 - self.N / 2, hauteur, self.L / 2 - l - 0.5)

    def case_depuis_point(self, p):
        c = int(p.x + self.N / 2)
        l = int(self.L / 2 - p.z)
        if 0 <= l < self.L and 0 <= c < self.N:
            return l, c
        return None

    # ---------- construction ----------
    def _construire_sol(self):
        self.sol = Entity(model="cube", scale=(self.N, 0.4, self.L), position=(0, -0.2, 0),
                          color=hexcol(C["sol"]), collider="box")
        # socle visible autour de la grille
        Entity(model="cube", scale=(self.N + 3, 1.2, self.L + 3), position=(0, -1.0, 0),
               color=hexcol(C["carte"]))
        s, t, c = [], [], []
        base = rgb(C["grille"])
        pas = 1 if max(self.N, self.L) <= 40 else (5 if max(self.N, self.L) <= 100 else 10)
        demi = 0.04 if pas == 1 else 0.07
        for k in range(0, self.N + 1, pas):
            x = k - self.N / 2
            ajouter_plat(s, t, c, x - demi, -self.L / 2, x + demi, self.L / 2, 0.03, base)
        for k in range(0, self.L + 1, pas):
            z = k - self.L / 2
            ajouter_plat(s, t, c, -self.N / 2, z - demi, self.N / 2, z + demi, 0.03, base)
        # cadre autour de la grille
        cadre = rgb(C["bordure"])
        e = 0.18
        ajouter_plat(s, t, c, -self.N / 2 - e, -self.L / 2 - e, self.N / 2 + e, -self.L / 2, 0.04, cadre)
        ajouter_plat(s, t, c, -self.N / 2 - e, self.L / 2, self.N / 2 + e, self.L / 2 + e, 0.04, cadre)
        ajouter_plat(s, t, c, -self.N / 2 - e, -self.L / 2, -self.N / 2, self.L / 2, 0.04, cadre)
        ajouter_plat(s, t, c, self.N / 2, -self.L / 2, self.N / 2 + e, self.L / 2, 0.04, cadre)
        Entity(model=maillage(s, t, c), double_sided=True)

    def _construire_robot(self):
        """Petit robot bleu aux deux yeux, comme dans la maquette (l'avant est +z)."""
        self.robot = Entity(position=(0, 0, 0))
        corps, dessus, clair, noir = rgb("#2f6fe0"), rgb("#5b9cff"), rgb("#eaf2ff"), rgb("#0c1528")
        s, t, c = [], [], []
        ajouter_boite(s, t, c, -1.05, 0.0, -1.05, 1.05, 1.1, 1.05, corps)
        ajouter_boite(s, t, c, -0.85, 1.1, -0.85, 0.85, 1.3, 0.85, dessus)          # plaque du dessus
        ajouter_boite(s, t, c, -0.55, 1.3, 0.15, -0.2, 1.42, 0.55, clair)           # œil gauche
        ajouter_boite(s, t, c, 0.2, 1.3, 0.15, 0.55, 1.42, 0.55, clair)             # œil droit
        ajouter_boite(s, t, c, -0.45, 1.42, 0.3, -0.3, 1.47, 0.5, noir)             # pupilles
        ajouter_boite(s, t, c, 0.3, 1.42, 0.3, 0.45, 1.47, 0.5, noir)
        ajouter_boite(s, t, c, -0.06, 1.3, -0.6, 0.06, 1.9, -0.48, clair)           # antenne
        ajouter_boite(s, t, c, -0.16, 1.9, -0.66, 0.16, 2.2, -0.42, rgb(C["vert"]))
        Entity(parent=self.robot, model=maillage(s, t, c), double_sided=True)
        # halo bleu sous le robot
        s, t, c = [], [], []
        ajouter_disque(s, t, c, 0, 0, 1.9, 0.09, rgb(C["bleu"]), n=28)
        halo = Entity(parent=self.robot, model=maillage(s, t, c), double_sided=True)
        halo.color = Vec4(1, 1, 1, 0.28)

    def _construire_destination(self):
        """Cible verte : anneau, fond sombre, point central, halo qui pulse."""
        self.dest = Entity(position=(0, 0, 0))
        s, t, c = [], [], []
        ajouter_disque(s, t, c, 0, 0, 1.35, 0.08, rgb(C["vert"]), 32)
        ajouter_disque(s, t, c, 0, 0, 1.05, 0.14, rgb("#0b2a1f"), 32)
        ajouter_disque(s, t, c, 0, 0, 0.5, 0.20, rgb("#4ade80"), 24)
        Entity(parent=self.dest, model=maillage(s, t, c), double_sided=True)
        s, t, c = [], [], []
        ajouter_disque(s, t, c, 0, 0, 1.9, 0.06, rgb(C["vert"]), 32)
        self.halo = Entity(parent=self.dest, model=maillage(s, t, c), double_sided=True)
        self.halo.color = Vec4(1, 1, 1, 0.22)

    def _construire_camera(self):
        self.pivot = Entity(position=(0, 0, 0), rotation=(58, 0, 0))
        camera.parent = self.pivot
        camera.position = (0, 0, -self.N * 2.1)
        camera.rotation = (0, 0, 0)
        camera.clip_plane_far = 5000
        camera.clip_plane_near = 0.5
        self.distance = self.distance_defaut

    def reinitialiser_camera(self):
        self.pivot.position = Vec3(0, 0, 0)
        self.pivot.rotation = Vec3(58, 0, 0)
        self.distance = self.distance_defaut

    def cadrer(self, trou, aspect):
        """Centre la scène dans la zone visible `trou` = (gauche, droite, bas, haut) en unités de camera.ui.

        On décale le film de la caméra : tout le reste (clic sur le sol, rotation...) continue de marcher."""
        gauche, droite, bas, haut = trou
        nx = (gauche + droite) / aspect      # centre de la zone, en coordonnées écran -1..1
        ny = (bas + haut)
        film = camera.lens.getFilmSize()
        camera.lens.setFilmOffset(-nx * film[0] / 2, -ny * film[1] / 2)
        hf = clamp(haut - bas, 0.3, 1.0)     # part de la hauteur de la fenêtre occupée par la zone 3D
        if hf != self._hf:
            premiere_fois = self._hf is None
            self._hf = hf
            self.distance_defaut = self.N * 2.1 * 1.08 / hf
            if premiere_fois:
                self.distance = self.distance_defaut

    # ---------- obstacles (regroupés en blocs de cases) ----------
    def _bloc(self, case):
        return case[0] // TAILLE_BLOC, case[1] // TAILLE_BLOC

    def _marquer(self, case):
        l, c = case
        for dl, dc in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
            self.sales.add(self._bloc((l + dl, c + dc)))

    def poser_obstacle(self, case):
        if case in self.obstacles:
            return
        self.obstacles.add(case)
        self.par_bloc.setdefault(self._bloc(case), set()).add(case)
        self._marquer(case)

    def retirer_obstacle(self, case):
        if case not in self.obstacles:
            return
        self.obstacles.discard(case)
        self.par_bloc.get(self._bloc(case), set()).discard(case)
        self._marquer(case)

    def dessiner_obstacles(self, obstacles):
        self.obstacles = set(obstacles)
        self.par_bloc = {}
        for case in self.obstacles:
            self.par_bloc.setdefault(self._bloc(case), set()).add(case)
        self.sales |= set(self.par_bloc) | set(self.blocs)

    def _reconstruire(self):
        base = rgb(C["obstacle"])
        h = HAUTEUR_OBSTACLE
        m = 0.09                                 # marge : chaque obstacle est un bloc séparé, comme sur la maquette
        for cle in self.sales:
            cases = self.par_bloc.get(cle)
            ancien = self.blocs.pop(cle, None)
            if ancien is not None:
                ancien.disable()
                ancien.model = None
            if not cases:
                continue
            s, t, c = [], [], []
            for l, col in cases:
                x0, z1 = col - self.N / 2, self.L / 2 - l
                z0, x1 = z1 - 1, x0 + 1
                var = 0.95 + 0.05 * (((l * 7 + col * 13) % 5) / 4)
                ajouter_boite(s, t, c, x0 + m, 0, z0 + m, x1 - m, h, z1 - m, base, var)
            self.blocs[cle] = Entity(model=maillage(s, t, c), double_sided=True)
        self.sales.clear()

    # ---------- cases explorées et trajet ----------
    def dessiner_explorees(self, cases):
        par_ligne = {}
        for l, c in cases:
            par_ligne.setdefault(l, []).append(c)
        s, t, col = [], [], []
        base = rgb(C["explore"])
        for l, cols in par_ligne.items():
            cols.sort()
            debut = prec = cols[0]
            for c in cols[1:] + [None]:
                if c is not None and c == prec + 1:
                    prec = c
                    continue
                x0, x1 = debut - self.N / 2, prec + 1 - self.N / 2
                z1 = self.L / 2 - l
                ajouter_plat(s, t, col, x0, z1 - 1, x1, z1, 0.06, base)
                debut = prec = c
        self.explorees.model = maillage(s, t, col) if t else None

    def dessiner_trajet(self, chemin, position, destination):
        """Trajet en pointillés (un point par case), robot et destination."""
        self.chemin = list(chemin)
        if len(chemin) > 1:
            s, t, c = [], [], []
            base = rgb(C["chemin"])
            pas = max(1, len(chemin) // 2500)     # très long trajet : on allège le pointillé
            for case in chemin[1::pas]:
                p = self.monde(case)
                ajouter_disque(s, t, c, p.x, p.z, 0.2, 0.12, base, n=10)
            self.trajet.model = maillage(s, t, c)
        else:
            self.trajet.model = None
        self.dest.position = self.monde(destination)
        nouveau = self.monde(position)
        if self.position_cible is None:
            self.robot.position = nouveau
        else:
            dx, dz = nouveau.x - self.position_cible.x, nouveau.z - self.position_cible.z
            if abs(dx) + abs(dz) > 0.01:
                self.cap_cible = degrees(atan2(dx, dz))
        self.position_cible = nouveau

    # ---------- caméra et animation ----------
    def mettre_a_jour(self):
        dt = time.dt
        if self.sales:
            self._reconstruire()
        # robot : déplacement fluide + orientation dans le sens de la marche
        if self.position_cible is not None:
            k = min(1.0, dt * (8 + self.vitesse * 0.35))
            self.robot.position += (self.position_cible - self.robot.position) * k
            ecart = (self.cap_cible - self.robot.rotation_y + 180) % 360 - 180
            self.robot.rotation_y += ecart * min(1.0, dt * 12)
        # halo de la destination qui pulse
        self.halo.scale = 1 + 0.25 * sin(time.time() * 3)
        self._camera(dt)

    def _camera(self, dt):
        p = self.pivot
        v = mouse.velocity
        dedans = self.souris_dans_vue()
        if dedans and held_keys["right mouse"]:
            p.rotation_y += v[0] * 220
            p.rotation_x = clamp(p.rotation_x - v[1] * 220, 8, 90)
        if dedans and (held_keys["middle mouse"] or (held_keys["left shift"] and held_keys["left mouse"])):
            facteur = self.distance * 1.1
            p.position -= p.right * v[0] * facteur
            avant = Vec3(p.forward.x, 0, p.forward.z).normalized()
            p.position -= avant * v[1] * facteur * 1.4
        dx = held_keys["d"] + held_keys["right arrow"] - held_keys["a"] - held_keys["left arrow"]
        dz = held_keys["w"] + held_keys["up arrow"] - held_keys["s"] - held_keys["down arrow"]
        if dx or dz:
            avant = Vec3(p.forward.x, 0, p.forward.z).normalized()
            p.position += (p.right * dx + avant * dz) * dt * self.distance * 0.6
        camera.z = -self.distance
        # plan proche proportionnel à la distance : évite le scintillement des surfaces collées au sol
        proche = max(0.5, self.distance * 0.08)
        if abs(camera.clip_plane_near - proche) > 0.01:
            camera.clip_plane_near = proche

    def zoom(self, sens):
        self.distance = clamp(self.distance * (0.88 if sens > 0 else 1.14), 12, self.N * 7)