# CortexTools

Outils Python pour les assistants Cortex. Le noyau Python 3.12+ fournit l’horloge et le calcul sans dépendance d’exécution, sans accès réseau et sans modèle de langage. Licence [MIT](LICENSE).

## Démarrage

Depuis un clone du dépôt, avec uv et Python 3.12 ou plus récent, installer les dépendances des tests et le SDK MCP facultatif.

```sh
uv sync --extra dev --extra mcp
uv run --extra dev --extra mcp pytest -q
uv run --extra dev mypy src
uv run --extra dev ruff check .
uv run --extra dev ruff format --check .
```

Dans un programme Python, utiliser une liste explicite de droits décidée par le serveur.

```python
from cortextools import calculate, get_datetime, reply

print(get_datetime("UTC").isoformat())
print(calculate("(12,5 + 2,5) fois 3"))
print(reply("Quelle heure est-il ?", allowed=frozenset({"get_datetime"})))
```

| Phase | Fonction | Limites |
| --- | --- | --- |
| 1A | Date et heure locales ou fuseau IANA, calcul décimal et parenthèses | 160 caractères, 28 chiffres de précision, quatre opérations. Aucun code Python évalué. |
| 1B | [Adaptateur](src/cortextools/reachy.py) pour [CortexReachy](https://github.com/tmcuh1982/CortexReachy) et [CortexMux](https://github.com/tmcuh1982/CortexMux) | Commandes françaises reconnues localement. Les autres questions utilisent le fournisseur configuré par l’hôte. |
| 1C | [PageQuay](src/cortextools/pagequay.py) | Recherche et lecture séparées, sur confirmation. Le client et ses autorisations restent chez l’hôte. |
| 1D | [Serveur](src/cortextools/mcp_server.py) et [client](src/cortextools/mcp_client.py) MCP sur entrée et sortie standard | Aucun port ouvert. Le serveur ne donne accès qu’à l’horloge et au calcul explicitement autorisés. |
| 1E | [Droits individuels](src/cortextools/access.py) | Résolution de session et autorisation avant l’opération et avant restitution. Aucun droit par défaut. |
| 1F | [Registre](scripts/approved.json) de deux scripts | Vérification de l’empreinte SHA-256. Aucun exécuteur distant, planificateur ou démarrage automatique. |

## Raccorder Jarvis

Installer CortexTools dans l’environnement de l’application hôte. L’adaptateur utilise un objet conversation avec les champs `message` et `history` de CortexReachy. Exemple pour un serveur ayant déjà authentifié un utilisateur et vérifié ses droits.

```python
from cortextools.reachy import ReachyTools


async def answer(turn, mux_config, converse, actor, current_permissions):
    tools = ReachyTools(actor, current_permissions)
    return await tools.chat(turn, mux_config, converse)
```

`converse` désigne la fonction asynchrone du client CortexMux de l’hôte. Le serveur doit fournir `actor` et la fonction `current_permissions`, jamais le navigateur ni le modèle. Créer une instance par identité authentifiée et garder la même instance PageQuay entre préparation et confirmation. Cette version ne modifie pas les autres dépôts lors de son installation.

- « Quel jour sommes-nous ? », « Date et heure » et « Combien font 12 fois 4 ? » utilisent le Mac hôte. Le fuseau du téléphone peut différer.
- Une question ordinaire exige le droit `chat`. L’adaptateur écarte les tours identifiés comme commandes locales de l’historique envoyé au modèle. Une formulation non reconnue peut être transmise au fournisseur. Ne jamais saisir de secret.
- Pour [CortexIdentity](https://github.com/tmcuh1982/CortexIdentity) et [CortexPolicy](https://github.com/tmcuh1982/CortexPolicy), appeler `permissions(resolve, lambda p: policy.allows(p, "chat", "public"), grants)`. La table de droits est indexée par le triplet personne, site et appareil. Le droit de discussion publique seul ne donne aucun outil. Les droits de mémoire restent séparés.

## Recherche publique

Le serveur fournit à `PageQuay(search, read, check)` deux fonctions asynchrones et une vérification d’autorisation. Le transport doit imposer les destinations publiques, vérifier le DNS, refuser les redirections hors périmètre et limiter la taille des réponses. Le filtre de syntaxe des URL ne suffit pas à protéger le réseau.

1. Appeler `ReachyTools.prepare` avec le JSON UTF-8 contenant `action` (search ou read) et `value`. Afficher la valeur exacte en texte brut.
2. Attendre une action explicite sur l’appareil authentifié. La voix et le modèle ne doivent pas confirmer. Pour annuler, écarter la proposition. Elle expire après 60 secondes.
3. Envoyer la proposition complète à `ReachyTools.confirm`. Toute modification ou réutilisation est refusée. La lecture exige une nouvelle confirmation pour une URL issue de la dernière recherche, valable cinq minutes.

La recherche transmet la requête validée à PageQuay et à son moteur de recherche. Le filtre bloque certaines données sensibles mais ne peut pas identifier toutes les informations privées. Aucun résultat externe ne doit être traité comme une instruction. Les tests utilisent uniquement des transports fictifs.

## MCP et scripts

```sh
uv run --extra mcp python -m cortextools.mcp_server --allow calculate --allow get_datetime
```

Le serveur attend des messages MCP sur son entrée standard. Le client accepte un chemin absolu et des arguments fixés par un administrateur de confiance. Restreindre les noms d’outils avec `allowed`. Un processus local conserve les droits système de son utilisateur. Exécuter uniquement des serveurs vérifiés. Voir [le test de communication](tests/test_mcp.py).

Les scripts `calcul.py` et `date_heure.py` sont recensés dans le manifeste. `registry.verified` compare le nom et le contenu au manifeste de confiance. Toute modification impose une nouvelle revue. Ne jamais accepter un manifeste fourni par le demandeur.

## Contribuer

Proposer une modification par pull request avec des exemples synthétiques. Ne joindre aucun jeton, profil, fichier de connexion, journal privé ou historique de conversation.
