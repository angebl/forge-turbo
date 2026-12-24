# Forge Turbo

Extension Forge originale pour réduire le coût des previews, du polling VRAM, des barres de progression et du rendu de l’interface. Elle complète TeaCache au lieu de le remplacer.

## Installation

1. Fermer Forge.
2. Copier le dossier `forge-turbo` dans `Stable Diffusion WebUI Forge/extensions/`.
3. Relancer Forge depuis Stability Matrix.
4. Ouvrir le nouvel onglet **Turbo**.

L’extension est inactive au premier démarrage. Aucun profil n’est appliqué sans clic sur **Appliquer le profil**.

## Profils

- **Équilibré** : preview `Approx cheap` en JPEG, preview toutes les 4 étapes par défaut, rafraîchissement toutes les 1,5 s, polling VRAM réduit à 2 mesures/s et seconde barre de progression console désactivée.
- **Générations** : previews coupées pendant le calcul, aucune grille de preview, polling VRAM désactivé et rafraîchissement au minimum toutes les 2 s. Le résultat final reste généré normalement.
- **Interface** : previews moins fréquentes, compteurs de tokens coupés, titre de fenêtre sans progression et interface légère.
- **Personnalisé** : utilise les curseurs de fréquence des previews, de rafraîchissement et de polling VRAM.

Pour garantir l’absence de perte de qualité, l’extension ne modifie ni `batch_cond_uncond`, ni `persistent_cond_cache`, ni aucun autre paramètre de calcul. Les réglages globaux déjà présents sur la machine restent inchangés.

## Utilisation

1. Choisir un profil.
2. Cocher **Optimiser les générations** pour utiliser les réglages via `override_settings`, sans réécrire la configuration globale pour chaque image.
3. Cocher **Appliquer aussi les réglages interface globalement** si tu veux également modifier les réglages Forge persistants et activer le CSS léger.
4. Cliquer sur **Appliquer le profil**.
5. Pour revenir en arrière, cliquer sur **Tout restaurer**.

La première application de l’interface crée `restore-point.json` dans le dossier de l’extension. Ce fichier conserve les anciennes valeurs des réglages globaux concernés. Il n’est pas écrasé lorsqu’un autre profil est appliqué ; il est supprimé après une restauration réussie.

## Chrono intégré

Chaque génération est chronométrée, même lorsque Turbo est désactivé. Après une ou plusieurs générations, cliquer sur **Actualiser l’état** dans l’onglet **Turbo** pour afficher les huit derniers calculs, du plus récent au plus ancien.

Pour comparer deux profils, conserver identiques le modèle, le prompt, la seed, la résolution, les steps, le sampler, le scheduler, le CFG, le nombre d’images et les réglages TeaCache. Le chrono mesure le calcul Forge, hors écriture du fichier image. Il n’enregistre ni prompt ni image et se réinitialise au redémarrage de Forge.

## Réglages persistants

La page **Settings → Forge Turbo** contient les mêmes options principales. Pour appliquer une modification de l’interface, utiliser de préférence le panneau **Turbo**, qui gère aussi la sauvegarde et la restauration.

## Ce que l’extension ne fait pas

- Elle ne modifie ni le sampler, ni le scheduler, ni le CFG, ni les steps.
- Elle ne change aucun seuil ou paramètre `bc_*` de TeaCache.
- Elle n’installe aucun modèle, LoRA ou paquet Python.
- Elle n’active pas TF32 et ne change pas la précision des calculs.
- Elle ne promet pas un gain chiffré : le bénéfice dépend du modèle, de la résolution et des réglages. Il faut comparer les temps sur plusieurs générations identiques.
- Elle respecte les valeurs déjà présentes dans `p.override_settings` grâce à `setdefault`.

## Interface légère

Le JavaScript récupère uniquement les drapeaux non sensibles de `/forge-turbo/config`. Le CSS désactive les animations, transitions, défilements animés et certains effets `backdrop-filter`. Il ne modifie pas les images, les prompts ou les modèles.

## Désinstallation

1. Dans l’onglet **Turbo**, cliquer sur **Tout restaurer**.
2. Fermer Forge.
3. Supprimer le dossier `forge-turbo` de `extensions/`.
4. Relancer Forge.

## Vérification après installation

- L’onglet **Turbo** et la section **Settings → Forge Turbo** sont visibles.
- `/forge-turbo/config` répond en JSON local.
- Une génération avec le profil **Équilibré** fonctionne.
- Le profil **Générations** fonctionne sans preview pendant le calcul.
- **Tout restaurer** désactive l’extension et récupère les anciens réglages interface.
- TeaCache conserve ses réglages existants.
- State continue de mémoriser les valeurs sélectionnées.
