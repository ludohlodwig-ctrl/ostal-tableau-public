# ⚡ Bordéo Tableau (version 0.19.0)

Configurateur de tableau électrique pour particulier : tu indiques les appareils à protéger,
le logiciel déduit les circuits, les disjoncteurs, les sections de câble, les interrupteurs
différentiels, dessine le schéma unifilaire et sort la liste du matériel.


> ⚠️ **Avertissement** : Bordéo est une aide pour préparer un projet de maison et d'installation électrique.
> Il ne remplace ni un électricien, ni la norme NF C 15-100, ni l'attestation Consuel. Faites vérifier les résultats
> par un professionnel avant tous travaux. Logiciel fourni « tel quel », sans garantie.

## Nouveautés 0.19.0 : Ostal devient Bordéo

- Le logiciel et toute la famille s'appellent maintenant **Bordéo**. Les projets et leurs dossiers ne changent pas.

## Nouveautés 0.17.9 : sauvegardes plus sûres

- Le ménage des copies datées ne confond plus deux noms qui commencent pareil (« Ma maison » et « Ma maison plain-pied ») :
  30 copies sont gardées pour chaque projet.
- Tes prix personnels du chiffrage ont aussi leur copie datée (`prix_personnels_…json`).
- Si la copie datée ne peut pas se faire (disque absent, plein…), un avertissement s'affiche après l'enregistrement.

## Nouveautés 0.17.8

- Le schéma du tableau s'affiche comme une image : il ne reste plus vide sur certains navigateurs.

## Nouveautés 0.17.7

- Triphasé avec divisionnaire : les phases du divisionnaire sont accordées avec la maison. Sa phase la plus chargée
  (poste à souder, compresseur…) est placée sur la phase la moins chargée du tableau principal ; le câble de départ
  reste raccordé L1 → L1, L2 → L2, L3 → L3. Les charges par phase du principal comptent la vraie répartition du
  divisionnaire au lieu d'une charge égale sur les trois phases.

## Nouveautés 0.17.6

- Le choix « Par pièce / Par circuit » est enregistré dans le projet et retrouvé à l'ouverture.

## Nouveautés 0.17.5

- Le tableau principal s'affiche « Maison (tableau principal) », les divisionnaires « <nom> (divisionnaire) » :
  onglets, choix du tableau affiché, titres des schémas et du dossier PDF.
- Lignes rangées « Par pièce » ou « Par circuit » (les lignes d'un même disjoncteur se suivent), sans perdre les
  modifications ; tri sans tenir compte des accents.
- Résumé en tête de chaque onglet : pièces, circuits, différentiels, modules, rangées et, pour un divisionnaire, le
  câble et le disjoncteur qui l'alimentent depuis la maison.

## Nouveautés 0.17.4

- Avec un tableau divisionnaire, la liste des appareils est rangée en onglets : « Tableau principal » et un onglet par
  divisionnaire, chacun trié par pièce. Une ligne ajoutée dans un onglet va sur ce tableau ; changer la colonne
  « Tableau » d'une ligne la déplace dans l'autre liste au prochain chargement.

## Nouveautés 0.17.3

- Le compteur « Rangées » affiche la largeur de rangée choisie (13 ou 18 modules) au lieu de toujours « 13 mod. ».

## Nouveautés 0.17.2

- Boîtes de dérivation dans le matériel et le chiffrage : une boîte étanche par araignée d'Ostal Plan (envoyée à la
  synchronisation avec son nombre de points) et une par circuit de prises passé en 4 mm² ou plus, avec ses bornes de
  connexion 5 entrées (phase, neutre, terre ; bornes chaînées au-delà de 4 points).

## Nouveautés 0.17.1

- **Corbeille des projets** (Projets, « 🗑 Mettre à la corbeille » sous « Ouvrir un projet », avec confirmation) : le projet
  choisi est déplacé dans `projets/corbeille`, rien n'est effacé ; les copies datées sur D: restent.

## Nouveautés 0.17.0

- **Atelier** : trois appareils en circuit dédié, en monophasé 230 V — « Pont élévateur 2 colonnes » (20 A, 2,5 mm²),
  « Compresseur d'air » (20 A, 2,5 mm²) et « Prise 32 A (poste à souder) » (6 mm²), avec leurs consignes (courbe D si
  la notice le demande, dalle du pont, extincteur et aspiration près de la soudure). Ostal Plan les envoie.

## Nouveautés 0.16.0

- **Réseau vers un bâtiment séparé** (atelier, garage à part) : colonne « Bâtiment séparé » dans le module Réseau
  (cochée d'office par Ostal Plan pour les pièces d'un autre bâtiment que le coffret). Ces pièces sont desservies par
  **une seule liaison** jusqu'à un switch posé dans le bâtiment, puis en étoile depuis ce switch.
- Liaison au choix : **fibre optique enterrée** (conseillée : pas de souci de terres différentes ni d'orage ; deux
  convertisseurs fibre ↔ RJ45), **câble Ethernet extérieur enterré** (parafoudre RJ45 à chaque bout, alerte au-delà de
  90 m) ou **pont Wi-Fi extérieur** (antennes en vue directe, sans tranchée). Longueur saisie ou, à défaut, la plus courte
  des pièces du bâtiment.
- Matériel : câble de liaison, **gaine TPC verte et grillage vert séparés de la gaine rouge électrique**, switch du
  bâtiment séparé (PoE si besoin) et ses cordons ; coffret, bandeau et switch du coffret ne comptent plus que la liaison.
  Une prise TV dans le bâtiment séparé est signalée (la TV sur RJ45 ne passe pas par la liaison).

## Nouveautés 0.15.0

- **🧰 Carnet d'entretien** (nouveau module, enregistré avec le projet ; un ancien projet s'ouvre avec un carnet vide) :
  - journal des interventions (date, type, circuit ou appareil, valeur mesurée, qui l'a faite, note), du plus récent au
    plus ancien ; suppression avec confirmation ;
  - **rappel du test des différentiels** : date du dernier test, date du prochain conseillé (tous les 6 mois par défaut,
    réglable ; repère indicatif) et statut « À jour », « Bientôt » (moins de 30 jours) ou « En retard » ;
  - **mesure de terre** : dernière valeur et rappel du repère usuel (moins de 100 Ω conseillée avec des différentiels 30 mA) ;
  - export CSV du carnet, et une page « Carnet d'entretien » dans le dossier PDF quand le carnet n'est pas vide.

## De 0.6 à 0.14 en bref

Résumé établi d'après le code et les tests ; les versions exactes ne sont pas toutes notées dans l'historique.

- **Vue de face et câblage** : le tableau dessiné tel qu'il sera monté, rangée par rangée, avec détail au clic et
  visionneuse (onglets « Vue de face » et « Câblage » : peignes, départs, contacteur) ; coffret de communication, bandeau de
  brassage et prise RJ45 (module Réseau). Les dessins sont aussi dans le dossier PDF.
- **Coffret** : rangées de 13 ou 18 modules, réserve de 20 % répartie sur chaque rangée ou regroupée en bas.
- **Abonnement et délestage** : alerte quand la puissance de pointe dépasse l'abonnement, avec les appareils qu'un
  délesteur peut couper en priorité ; chauffe-eau en heures creuses (contacteur jour/nuit, hors pointe du soir) ; chauffage et
  climatisation non comptés en même temps ; monophasé limité à 12 kVA ; calibre des différentiels réglé sur le disjoncteur
  de branchement.
- **Triphasé** : plaque monophasée sur une seule phase, alerte si un appareil dépasse le tiers de l'abonnement, et
  **pompe à chaleur triphasée sur un différentiel de type B dédié** (0.14.4).
- **Nouveaux appareils** : ascenseur, onduleur photovoltaïque (avec conseil de parafoudre), portail motorisé, récupération
  d'eau de pluie, serveur informatique avec onduleur, aspiration centralisée, volets roulants (regroupés sur un circuit).
- **Matériel** : câbles avec marge et nombre de couronnes de fil, terre comprise ; circuits extérieurs en gaine enterrée
  (gaine TPC rouge et grillage avertisseur) ; alertes triées entre vraies alertes et simples informations.
- **Pièces** : type « Gaine / sans exigence » pour l'ascenseur et les locaux techniques dans le contrôle des pièces.
- **Famille Bordéo** : démarrage plus rapide (bibliothèques préchargées), raccourci installable sur téléphone (icône et
  manifeste), et avertissement si le projet a été modifié ailleurs (par exemple par Bordéo Plan) avant d'enregistrer.

## Installation (Windows)

1. Dézipper le dossier dans `C:\Projets\ostal-tableau`
2. Ouvrir PowerShell dans ce dossier puis lancer :
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\installer.ps1
   ```
3. Lancer l'application : double-clic sur `lancer.bat` (sans fenêtre noire ; le navigateur s'ouvre sur http://localhost:8510).
   Pour l'arrêter : `arreter.bat`, ou le bouton Arrêter de la tuile dans le portail Bordéo.

## Ce que fait le prototype

- Saisie des appareils par pièce (tableau modifiable, ligne vide en bas pour ajouter)
- Calcul de chaque circuit : calibre, section, chute de tension selon la longueur
- Découpage automatique (ex. 11 prises → 2 circuits de 16 A)
- Calibre calculé à partir de la puissance pour le chauffage, la PAC et les appareils « autres »
- Répartition sur les différentiels : 8 circuits maxi, type A pour plaque / lave-linge,
  type F pour PAC / pompe, type B dédié pour la PAC triphasée (0.14.4), différentiel dédié pour la recharge VE,
  éclairages séparés
- Schéma unifilaire SVG, liste du matériel, nombre de rangées (avec 20 % de réserve)
- Projets enregistrés dans le dossier `projets/`

## Module réseau multimédia (0.2)

- Saisie par pièce : prises RJ45, prises TV, appareils PoE (caméras, bornes Wi-Fi), longueur
- Contrôle du minimum réglementaire (2 RJ45 côte à côte au séjour, prises dans les autres pièces principales)
- Composition du coffret : DTIo / DTI, bandeau de brassage, switch (taille et PoE), répartiteur TV
- Matériel : prises, connecteurs, cordons, câble grade 2TV ou 3TV avec nombre de couronnes
- Alertes : longueur > 90 m, TV hors RJ45, parafoudre téléphonique
- Règles modifiables dans `tableau/reseau.json`

## Nouveautés 0.5

- **Colonne « Circuit »** : même nom sur plusieurs lignes = même disjoncteur (ex. prises de 3 chambres) ;
  chaque pièce garde son compte pour le contrôle et le plan.
- **Renommer une pièce partout** (module Pièces et contrôle).
- **Séjour** : 5 prises jusqu'à 20 m², puis 1 par tranche de 4 m² (fiche Promotelec).
- **Préparer le Consuel** : points regardés par l'inspecteur, vérifiés automatiquement quand c'est possible,
  cases à cocher pour le reste, mesure de terre ; page dans le dossier PDF.

## Nouveautés 0.4

- **Tableaux divisionnaires** (garage, atelier, abri) : appareils rattachés par la colonne « Tableau » ; départ
  calculé dans le tableau principal (calibre, section selon la distance, chute limitée à 2 %), protégé par un
  différentiel 300 mA sélectif ; schéma, matériel et étiquettes pour chaque tableau.
- **Pièces et contrôle** : liste des pièces (type, surface) et contrôle des minimums de la norme pièce par pièce
  (prises, points lumineux, plan de travail) et pour le logement (circuits spécialisés, circuit de cuisson).
- **Chiffrage** : prix indicatifs modifiables (`tableau/prix.json`, prix personnels gardés dans
  `projets/prix_personnels.json`), appareillage, coffret, câbles et gaine, réseau ; liste de courses et budget
  prévisionnel en CSV.
- **Diagnostic de l'existant** : saisie du tableau actuel, constats Danger / Non conforme / Conseillé avec
  l'action à mener, et création d'un nouveau tableau à partir des circuits décrits.
- **Plan interactif** : glisser-déposer des symboles, sur une photo ou un scan du plan ; positions et fond de plan
  enregistrés avec le projet et repris dans le PDF.
- **Recherche commune Ostal** : route locale `http://127.0.0.1:8520/ostal/recherche` (projets, pièces, appareils,
  diagnostics), démarrée par le lanceur ; un résultat ouvre directement le projet.

## Nouveautés 0.3

- **Triphasé** : choix Monophasé / Triphasé, appareils triphasés (plaque, borne 11 kW, PAC, autre),
  différentiels 4P, disjoncteurs 3P+N, chute de tension en 400 V, répartition automatique des circuits
  sur L1 / L2 / L3 avec alerte si les phases sont déséquilibrées.
- **Étiquettes** : aperçu dans l'ordre de montage et PDF à la taille réelle (module de 17,5 mm).
- **Dossier PDF complet** : résumé, schéma unifilaire, circuits, matériel, points à vérifier, étiquettes,
  réseau multimédia et plan des pièces (bouton dans la barre de gauche).
- **Plan des pièces** : chaque pièce avec ses prises, éclairages, appareils et prises réseau, et le numéro
  du circuit ; surfaces facultatives pour proportionner les pièces.
- **Famille Ostal** : icône, lanceur `python -m ostal_tableau.lanceur` (tuile du portail, port 8510),
  copie datée de chaque projet et des PDF si les variables `OSTAL_SAUVEGARDE_DISQUE` et
  `OSTAL_DOCUMENTS` indiquent un dossier.

## Structure

```
app.py               interface Streamlit
tableau/regles.json  TOUTES les règles (calibres, sections, types de différentiel…)
tableau/moteur.py    calculs et répartition
tableau/schema.py    dessin du schéma unifilaire
tableau/reseau.json  règles du réseau multimédia
tableau/reseau.py    calculs et schéma du réseau
tableau/export.py    étiquettes et dossier PDF
tableau/plan.py      plan des pièces
tableau/stockage.py  projets et sauvegardes
tableau/controle.py  contrôle pièce par pièce
tableau/consuel.py   points de la visite du Consuel
tableau/vue_face.py  vues de face (tableau, coffret, brassage, câblage)
tableau/renommer.py  renommer une pièce dans tout le projet
tableau/carnet.py    carnet d'entretien (journal, rappel du test des différentiels, CSV)
tableau/chiffrage.py chiffrage (prix dans tableau/prix.json)
tableau/diagnostic.py diagnostic de l'existant
tableau/plan_interactif.py + composant_plan/  plan glisser-déposer
ostal_tableau/recherche.py  route de recherche du portail
ostal_tableau/       lanceur et démarrage (démarrer / arrêter sans fenêtre)
tests/               tests automatiques (pytest)
```

Pour corriger ou ajouter un appareil : modifier `tableau/regles.json`, sans toucher au code.

## Limites actuelles

- Calibre des différentiels estimé à partir des charges
- Chute de tension calculée en approximation (cos φ = 1)

⚠️ Outil d'aide à la préparation : il ne remplace ni le texte de la norme NF C 15-100,
ni les notices des fabricants, ni le contrôle du Consuel.

## Licence

Bordéo est distribué sous la licence **PolyForm Noncommercial 1.0.0** (fichier `LICENSE`) : vous pouvez l'utiliser,
le modifier et le partager gratuitement pour un usage **non commercial**. Toute utilisation commerciale demande
l'accord de l'auteur. Les bibliothèques fournies gardent leur propre licence (par exemple three.js, sous licence MIT).
