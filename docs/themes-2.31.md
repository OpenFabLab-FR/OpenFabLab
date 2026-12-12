# Thèmes personnalisés : formats 1 et 2

Un ZIP décrit l’apparence de la borne. Il ne contient jamais de code ni de lien externe. OpenFabLab construit lui-même l’affichage ; aucune sélection, action de pointage ou durée de compte à rebours ne dépend du ZIP.

```text
theme.json
LICENSE.txt            (facultatif, texte UTF-8)
media/
  vignette.webp
  fond.webp
```

```json
{
  "format": 1,
  "id": "atelier-bleu",
  "name": "Atelier bleu",
  "version": "1.0",
  "min_app": "2.31",
  "author": "Atelier Exemple",
  "license": "CC0-1.0",
  "preview": "media/vignette.webp",
  "default": "calme",
  "ambiances": [
    {"id": "calme", "name": "Calme", "background": "media/fond.webp"}
  ]
}
```

- Écrivez le manifeste en UTF-8 sans clés répétées. `description` et `min_app` (par défaut 2.31) sont facultatifs. Les identifiants sont stables, en minuscules ASCII, jusqu’à 40 caractères, avec lettres, chiffres et traits d’union. Les neuf identifiants intégrés sont réservés, dont `autumn`. Versions : deux ou trois nombres séparés par un point. Une mise à jour conserve `id` et augmente `version`.
- Chaque thème propose entre une et huit ambiances. Le champ `default` référence l’une d’elles. Les ressources d’une ambiance sont facultatives : `background`, `foreground`, `panel_texture`, `gauge_tip`, `countdown_fill` (images), et `countdown_sound` (WAV PCM 16 bits, mono ou stéréo, 8 à 48 kHz, huit secondes maximum).
- La palette `colors` accepte des couleurs opaques `#RRGGBB` : `background`, `panel`, `text`, `primary`, `primary_text`, `secondary`, `secondary_text`, `header`, `footer`, `chrome_text`, `gauge`, `gauge_track`, `countdown`, `border`. La palette de base complète les clés omises. Les paires texte/panneau ou bouton et texte/bandeau sont vérifiées à 4,5:1. Laisser de l’espace derrière les commandes ; vérifier les logos, le contraste en conditions réelles et la tablette. Les logos de la structure et la police Libre Franklin ne sont pas remplacés.
- `decorations` permet huit couches au plus : chaque objet déclare `image`, `screen` (`home`, `identify`, `departure`), `layer` (`back` ou `front`, de part et d’autre du premier plan), `x` et `y` en pourcentage (0–100), `width` en pourcentage (1–35). Opacité facultative `opacity` (0–100). Un calque n’intercepte aucun geste et reste sous les commandes.
- Une couche peut avoir `duration_ms` (1 000–60 000), `delay_ms` (0–120 000), `cycle_ms` (durée ou plus, jusqu’à 120 000), `alternate` (booléen), `move_x` et `move_y` (−100 à 100 % du viewport), `rotate` (−360 à 360), `end_opacity` (0–100), `frames` (12 images supplémentaires maximum). Pour coordonner plusieurs objets, régler leurs délais et donner le même cycle. Pas de scripts, trajectoires complexes ou réaction des objets aux entrées ni à d’autres animations.
- Le compte à rebours natif peut colorer son anneau, faire monter une illustration et jouer un extrait autorisé par le réglage de la borne. Cela ne change ni la durée, ni l’arrivée, ni le départ. Les animations décoratives sont désactivables, suspendues quand la page est cachée et respectent la réduction des mouvements.
- Seuls PNG/JPEG/WebP statiques et WAV sont acceptés sous `media/`. Pas de SVG, CSS ou JavaScript. ZIP de 12 Mio maximum, 64 entrées, 32 Mio après décompression, résolution ≤4 096 px par dimension, 5 mégapixels par image et 20 mégapixels en tout. Les images sont réencodées sans métadonnées et le son ne conserve que les échantillons. Ne laissez pas de ressources inutilisées dans le ZIP.

Importation : **Réglages → Affichage → Gérer les thèmes personnalisés**. Vérifiez le ZIP, puis sélectionnez le même fichier pour confirmer. Une mise à jour est proposée avec le numéro installé et ne change pas l’ambiance active si elle existe toujours. L’export concerne seulement les fichiers du thème. Les modérateurs peuvent choisir un thème, pas importer, supprimer ou exporter. La suppression du thème actif rétablit Classique. Les thèmes se trouvent dans le stockage persistant : utilisez une sauvegarde complète pour les restaurer, pas l’export SQLite seul.

Précontrôle local, depuis les sources OpenFabLab et avec les dépendances usuelles : `python -m kiosk_themes MonTheme.zip`. La commande utilise exactement le même validateur que l’import, sans copier ni activer de thème.

## Capacités du format 2 (RC2 ou ultérieur)

Le format 1 reste compatible, y compris le WAV unique historique. Le format 2 ajoute des primitives déclaratives, jamais du code importé :

- `scenes` par écran (`home`, `identify`) : durée normale `normal_ms` et, facultativement, `special_ms` avec `every` (une fois toutes les 2 à 20 séquences). La scène est suspendue en arrière-plan et pendant le dialogue de départ.
- Une décoration peut employer `tracks.normal` et `tracks.special` (optionnel) avec 2 à 25 points sur la durée du cycle. Chaque point porte `at` en millisecondes et peut régler `x` et `y` en unités de viewport, `angle`, `opacity`, `scale_y`, et `pose` (index de l’image, ou `-1` pour boucler). `frame_ms` définit une cadence indépendante ; `loop_frames` limite la boucle aux poses ordinaires. `jitter_x` introduit une variation horizontale bornée, sans modifier la chronologie.
- Des ancrages déclaratifs positionnent les couches dans la voie basse, sur le compteur primaire ou au-dessus du bouton visiteur. Les ancrages d’interface servent aux images fixes. `chrome_style` ou `paper_style` choisissent des styles natifs ; ils n’acceptent aucun CSS.
- `countdown_steps` remplace `countdown_sound` pour une ambiance : deux à quatre WAV distincts, chacun compris entre 0,4 et 0,8 s. Le minuteur fournit les secondes ; un WAV maximum par seconde positive, aucun son supplémentaire à zéro. Un rappel annulé ou une page masquée arrête le son. En cas d’échec audio, le départ reste utilisable. On peut créditer la source avec `sound_credit` et `LICENSE.txt`.

Automne est illustré par Frida. L’enregistrement des pas est de Joseph Sardin, [LaSonothèque](https://lasonotheque.org/pas-dans-les-feuilles-s0137.html), CC0. L’archive importable `automne-frida` utilise les mêmes ressources, mais ne peut pas remplacer le thème officiel. La licence du son ne s’applique pas aux illustrations ; voir les crédits du paquet avant diffusion publique.
