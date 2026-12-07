# keyword-watch

Veille de mots-clés sur le web **sans clé API payante**, avec une interface web.
Chaque mention est affichée avec son **origine** : plateforme, média / subreddit, domaine, auteur, date et lien.

## Sources (toutes gratuites, sans clé)

DuckDuckGo, Google News (RSS), Bing News (RSS), Reddit, Hacker News, Mastodon, Wikipedia, StackOverflow, GitHub.
Optionnel : une instance **SearXNG** (variable `SEARXNG_URL`) pour interroger des dizaines de moteurs.

## Lancement rapide

```bash
git clone https://github.com/ArmandLenglet/keyword-watch.git
cd keyword-watch
docker compose up -d --build
```

Interface : http://localhost:8140

## Fonctionnalités

- Ajout / suppression de mots-clés depuis l'interface
- Scan automatique périodique (`SCAN_INTERVAL`, 900 s par défaut) + scan manuel
- Dédoublonnage des mentions (SQLite persistant dans le volume `/data`)
- Filtres par mot-clé, source et texte libre
- Export CSV : `/api/export.csv`
- Statistiques : mentions par source et par domaine d'origine

## Configuration

| Variable | Défaut | Rôle |
|---|---|---|
| `SCAN_INTERVAL` | `900` | Secondes entre deux scans automatiques |
| `SEARXNG_URL` | vide | URL d'une instance SearXNG (JSON activé) |
| `DATA_DIR` | `/data` | Dossier de la base SQLite |

## API

- `GET /api/keywords`, `POST /api/keywords {"keyword": "..."}`, `DELETE /api/keywords/{id}`
- `GET /api/mentions?keyword=&source=&q=&limit=`
- `POST /api/scan` : lance un scan immédiat
- `GET /api/stats`, `GET /api/export.csv`

## Limites

- Le web entier n'est pas couvert : X/Twitter, Facebook, Instagram, LinkedIn, TikTok ne sont pas accessibles gratuitement.
- DuckDuckGo est interrogé via sa page HTML : peut casser ou limiter le débit. SearXNG est plus robuste.
- Respectez les conditions d'utilisation de chaque source et gardez un intervalle raisonnable.

## Sécurité

L'interface n'a **pas d'authentification**. Ne l'exposez pas telle quelle sur Internet : placez-la derrière un reverse proxy avec authentification (ex. Nginx Proxy Manager + Access List) ou un VPN.

## Licence

MIT
