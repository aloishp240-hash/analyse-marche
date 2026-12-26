#!/usr/bin/env bash
# Utilisé uniquement par les étapes Git des deux workflows. Ne jamais ajouter la boîte locale.
set -euo pipefail
cible="${1:?dossier ou fichier à enregistrer}"
case "$cible" in
  agent|copie|agent/telegram-attente.fernet|copie/telegram-attente.fernet) ;;
  *) exit 2 ;;
esac
if [[ -z "$(git status --porcelain -- "$cible")" ]]; then exit 0; fi
git add -A -- "$cible"
if git ls-files --error-unmatch agent/a-envoyer.json >/dev/null 2>&1; then
  echo "Boîte locale détectée dans l'index. Enregistrement annulé." >&2
  exit 1
fi
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git commit --only -m "$2 $(date -u +%F)" -- "$cible"

# Fournir le jeton uniquement à Git pour github.com, sans l'écrire dans le dépôt.
export GIT_CONFIG_COUNT=1
export GIT_CONFIG_KEY_0=credential.https://github.com.helper
export GIT_CONFIG_VALUE_0='!f() { if [ "$1" = get ]; then printf "username=x-access-token\npassword=%s\n" "$GH_TOKEN"; fi; }; f'
for essai in 1 2 3; do
  git pull --rebase && git push && exit 0
  git rebase --abort 2>/dev/null || true
  sleep 10
done
echo "Enregistrement de l'état impossible après 3 essais" >&2
exit 1
