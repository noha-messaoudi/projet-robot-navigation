# RUBON – Navigation intelligente d'un robot dans un environnement dynamique
 
Mini-projet d'**algorithmique avancée** – Master 1 ASR A2, Université de Béjaïa (2026–2027).
 
Simulation 3D (Python + Ursina) d'un robot qui doit rejoindre une destination sur une grille
de **200 × 200 cases**, en évitant des obstacles qui peuvent apparaître ou disparaître pendant
le déplacement. Le robot recalcule son chemin quand il est bloqué.
 
**Auteurs :** Messaoudi Noha, Slimani Nissette
**Encadrant :** Abdelhak Goutal
**Rapport :** `Rubon_projet.pdf` (dans la branche `main`)
 
 
 
## Fonctionnalités
 
- Grille 3D avec obstacles, robot, destination, cases explorées et chemin en pointillés.
- **5 algorithmes** de recherche de chemin :
  - **BFS** (parcours en largeur) ;
  - **Dijkstra** ;
  - **A\*** (heuristique de Manhattan) ;
  - **Hybride DP + A\* + Glouton pondéré** (algorithme personnalisé) ;
  - **Auto** : choisit l'algorithme selon la taille de la grille, la densité d'obstacles et le temps disponible.
- **Obstacles dynamiques** : probabilité `p` et nombre de cases modifiées par pas réglables,
  bouton « Simuler un obstacle ».
- **Replanification** : le chemin est recalculé depuis la position courante s'il est bloqué
  (ou à chaque changement de la grille avec le *mode optimal*).
- **Limite de temps** avec chemin partiel, par défaut la contrainte du prof
  `T(m) = 60 + m·ln(m/60)` ms (≈ 300,8 ms pour m = 200).
- **Statistiques** : longueur du chemin, cases explorées, temps de calcul, nombre de replanifications,
  temps moyen et verdict OK / DÉPASSÉ face à `T(m)`.
- **Comparaison** des algorithmes sur la même grille.
- Alerte « Aucun chemin trouvé » quand la destination est inaccessible.
