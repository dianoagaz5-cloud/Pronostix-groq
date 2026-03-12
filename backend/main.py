from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import httpx
import os
from datetime import datetime, date
from typing import Optional
import json
import asyncio

app = FastAPI(title="PronostiX API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

FOOTBALL_API_KEY = os.getenv("FOOTBALL_API_KEY", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
FOOTBALL_API_BASE = "https://v3.football.api-sports.io"

# Serve frontend static files
app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/")
async def serve_frontend():
    return FileResponse("frontend/index.html")


async def fetch_football_data(endpoint: str, params: dict) -> dict:
    """Call API-Football"""
    headers = {
        "x-rapidapi-host": "v3.football.api-sports.io",
        "x-rapidapi-key": FOOTBALL_API_KEY,
    }
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(f"{FOOTBALL_API_BASE}/{endpoint}", headers=headers, params=params)
        r.raise_for_status()
        return r.json()


async def get_todays_fixtures() -> list:
    """Get all fixtures for today"""
    today = date.today().strftime("%Y-%m-%d")
    data = await fetch_football_data("fixtures", {"date": today})
    fixtures = data.get("response", [])
    # Filter: not yet started (NS = Not Started)
    not_started = [f for f in fixtures if f["fixture"]["status"]["short"] in ("NS", "TBD")]
    return not_started


async def get_team_form(team_id: int, league_id: int, season: int) -> dict:
    """Get last 5 matches for a team"""
    data = await fetch_football_data("teams/statistics", {
        "team": team_id,
        "league": league_id,
        "season": season,
    })
    return data.get("response", {})


async def get_head_to_head(team1: int, team2: int) -> list:
    """Get H2H between two teams"""
    data = await fetch_football_data("fixtures/headtohead", {
        "h2h": f"{team1}-{team2}",
        "last": 10,
    })
    return data.get("response", [])


async def get_injuries(team_id: int, fixture_id: int) -> list:
    """Get injuries/suspensions for a match"""
    data = await fetch_football_data("injuries", {
        "fixture": fixture_id,
    })
    return data.get("response", [])


async def get_standings(league_id: int, season: int) -> list:
    """Get standings for a league"""
    data = await fetch_football_data("standings", {
        "league": league_id,
        "season": season,
    })
    return data.get("response", [])


async def collect_match_data(fixture: dict) -> dict:
    """Collect all relevant data for one match"""
    fix = fixture["fixture"]
    league = fixture["league"]
    teams = fixture["teams"]
    goals = fixture.get("goals", {})

    home_id = teams["home"]["id"]
    away_id = teams["away"]["id"]
    league_id = league["id"]
    season = league["season"]
    fixture_id = fix["id"]

    # Run requests in parallel
    tasks = [
        get_head_to_head(home_id, away_id),
        get_injuries(home_id, fixture_id),
        get_standings(league_id, season),
    ]

    try:
        h2h, injuries, standings = await asyncio.gather(*tasks, return_exceptions=True)
    except Exception:
        h2h, injuries, standings = [], [], []

    # Handle exceptions in gather
    if isinstance(h2h, Exception): h2h = []
    if isinstance(injuries, Exception): injuries = []
    if isinstance(standings, Exception): standings = []

    return {
        "fixture": {
            "id": fixture_id,
            "date": fix["date"],
            "venue": fix.get("venue", {}).get("name", ""),
        },
        "league": {
            "id": league_id,
            "name": league["name"],
            "country": league["country"],
            "season": season,
            "round": league.get("round", ""),
        },
        "teams": {
            "home": {"id": home_id, "name": teams["home"]["name"]},
            "away": {"id": away_id, "name": teams["away"]["name"]},
        },
        "h2h": h2h[:10] if h2h else [],
        "injuries": injuries if injuries else [],
        "standings": standings,
    }


def format_match_data_for_ai(match_data: dict) -> str:
    """Format match data as text for Claude"""
    home = match_data["teams"]["home"]["name"]
    away = match_data["teams"]["away"]["name"]
    league = match_data["league"]["name"]
    country = match_data["league"]["country"]
    round_ = match_data["league"]["round"]

    lines = [
        f"MATCH: {home} vs {away}",
        f"Compétition: {league} ({country}) - {round_}",
        f"Lieu: {match_data['fixture']['venue']}",
        "",
    ]

    # H2H
    if match_data["h2h"]:
        lines.append("CONFRONTATIONS DIRECTES (H2H - 10 derniers matchs):")
        h2h_results = []
        for m in match_data["h2h"][:10]:
            t = m.get("teams", {})
            g = m.get("goals", {})
            h_name = t.get("home", {}).get("name", "?")
            a_name = t.get("away", {}).get("name", "?")
            h_goals = g.get("home", "?")
            a_goals = g.get("away", "?")
            match_date = m.get("fixture", {}).get("date", "")[:10]
            h2h_results.append(f"  {match_date}: {h_name} {h_goals}-{a_goals} {a_name}")
        lines.extend(h2h_results)
        lines.append("")

    # Standings
    if match_data["standings"]:
        lines.append("CLASSEMENT:")
        try:
            standing_data = match_data["standings"]
            if isinstance(standing_data, list) and len(standing_data) > 0:
                league_standings = standing_data[0].get("league", {}).get("standings", [[]])[0]
                for team in league_standings[:20]:
                    t_name = team.get("team", {}).get("name", "")
                    rank = team.get("rank", "?")
                    pts = team.get("points", "?")
                    played = team.get("all", {}).get("played", "?")
                    form = team.get("form", "")
                    if t_name in [home, away]:
                        lines.append(f"  ★ #{rank} {t_name} - {pts} pts ({played} matchs) - Forme: {form}")
                    else:
                        lines.append(f"  #{rank} {t_name} - {pts} pts ({played} matchs) - Forme: {form}")
        except Exception:
            pass
        lines.append("")

    # Injuries
    if match_data["injuries"]:
        lines.append("BLESSÉS / SUSPENDUS:")
        for inj in match_data["injuries"][:10]:
            player = inj.get("player", {}).get("name", "?")
            team = inj.get("team", {}).get("name", "?")
            reason = inj.get("player", {}).get("reason", "?")
            lines.append(f"  {team} - {player}: {reason}")
        lines.append("")

    return "\n".join(lines)


async def generate_pronostics_with_claude(matches_data: list) -> list:
    """Use Groq (Llama 3.3 70B) to generate expert pronostics for all matches"""

    all_matches_text = ""
    for i, md in enumerate(matches_data, 1):
        all_matches_text += f"\n{'='*60}\nMATCH #{i}\n{'='*60}\n"
        all_matches_text += format_match_data_for_ai(md)

    system_prompt = """Tu es un expert analyste sportif spécialisé dans les paris sportifs football avec 20 ans d'expérience. 
Tu analyses les données comme un professionnel : forme récente, confrontations directes, classements, blessures, enjeux, statistiques.

Tes pronostics doivent être RÉALISTES et FIABLES - privilégie les paris à haute probabilité plutôt que les cotes élevées.
Tu proposes des paris qu'on peut trouver sur des bookmakers comme 1xBet.

TYPES DE PARIS DISPONIBLES:
- 1X2 (Victoire domicile / Nul / Victoire extérieur)  
- Double chance (1X, X2, 12)
- BTTS (Les deux équipes marquent: Oui/Non)
- Plus/Moins de 2.5 buts
- Plus/Moins de 1.5 buts
- Mi-temps/Fin de match (ex: Domicile/Domicile)
- Score exact (pour les matchs prévisibles)
- Asian Handicap
- Première équipe à marquer

Pour CHAQUE match, réponds UNIQUEMENT en JSON avec ce format exact:
{
  "match_id": <numéro du match>,
  "home_team": "<nom équipe domicile>",
  "away_team": "<nom équipe extérieur>",
  "league": "<compétition>",
  "pronostics": [
    {
      "type": "<type de pari ex: 1X2>",
      "selection": "<ta sélection ex: Victoire Domicile>",
      "confidence": <pourcentage 0-100>,
      "cote_estimee": "<fourchette ex: 1.60-1.80>",
      "raisonnement": "<explication détaillée en 3-5 phrases>",
      "facteurs_cles": ["<facteur 1>", "<facteur 2>", "<facteur 3>"]
    }
  ],
  "analyse_globale": "<analyse générale du match en 2-3 phrases>",
  "risque": "<FAIBLE|MOYEN|ELEVE>",
  "pari_recommande": "<le meilleur pari unique pour ce match>"
}

Génère 2-4 pronostics par match selon les meilleures opportunités identifiées.
Réponds UNIQUEMENT avec un tableau JSON valide contenant tous les matchs, sans texte avant ou après: [{ match 1 }, { match 2 }, ...]"""

    user_message = f"""Voici les données pour les matchs du jour. Analyse chaque match comme un expert et génère les pronostics les plus fiables.

{all_matches_text}

Génère les pronostics pour tous ces matchs en JSON."""

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            response = await client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": "llama-3.3-70b-versatile",
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_message},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 8000,
                }
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]

        # Extract JSON array from response
        start = content.find('[')
        end = content.rfind(']') + 1
        if start != -1 and end > start:
            json_str = content[start:end]
            pronostics = json.loads(json_str)
            return pronostics
        else:
            raise ValueError("Aucun tableau JSON trouvé dans la réponse")

    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"Erreur parsing JSON Groq: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erreur Groq API: {str(e)}")


@app.get("/api/pronostics/today")
async def get_todays_pronostics(limit: Optional[int] = 20):
    """Main endpoint: get pronostics for today's matches"""
    if not FOOTBALL_API_KEY:
        raise HTTPException(status_code=500, detail="FOOTBALL_API_KEY non configurée")
    if not GROQ_API_KEY:
        raise HTTPException(status_code=500, detail="GROQ_API_KEY non configurée")

    # 1. Get today's fixtures
    fixtures = await get_todays_fixtures()
    if not fixtures:
        return {"status": "no_matches", "message": "Aucun match prévu aujourd'hui", "pronostics": [], "date": date.today().isoformat()}

    # Limit to avoid API rate limits
    fixtures = fixtures[:limit]

    # 2. Collect data for each match (in parallel batches)
    batch_size = 5
    all_match_data = []
    for i in range(0, len(fixtures), batch_size):
        batch = fixtures[i:i+batch_size]
        tasks = [collect_match_data(f) for f in batch]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for r in results:
            if not isinstance(r, Exception):
                all_match_data.append(r)
        if i + batch_size < len(fixtures):
            await asyncio.sleep(1)  # Rate limit

    if not all_match_data:
        raise HTTPException(status_code=500, detail="Impossible de récupérer les données des matchs")

    # 3. Generate pronostics with Claude
    pronostics = await generate_pronostics_with_claude(all_match_data)

    return {
        "status": "success",
        "date": date.today().isoformat(),
        "total_matches": len(all_match_data),
        "pronostics": pronostics,
        "generated_at": datetime.now().isoformat(),
    }


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "football_api": bool(FOOTBALL_API_KEY),
        "groq_api": bool(GROQ_API_KEY),
        "date": date.today().isoformat(),
    }
