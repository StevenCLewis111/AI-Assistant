"""fun.py: the fun skill packs from the Downloads tab: weather, jokes, facts, trivia, Wikipedia, dictionary, NASA's
picture of the day, currency, dice and coins. They use free web services that need no account or key."""
import json, html, random, urllib.parse, urllib.request, urllib.error
import config as C
from router import tool

def get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "Scarlett/1.0 (personal desktop assistant; github.com/StevenCLewis111/AI-Assistant)",
                                               "Accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=15) as r: return json.loads(r.read().decode("utf-8"))

def q(s): return urllib.parse.quote(str(s).strip())

# ---------------------------------------------------------------- weather (Open-Meteo)
SKY = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "icy fog", 51: "light drizzle", 53: "drizzle",
       55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
       66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains",
       80: "rain showers", 81: "rain showers", 82: "violent rain showers", 85: "snow showers", 86: "heavy snow showers",
       95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with hail"}

@tool("weather", "The weather now and for the next few days in a place (city name, e.g. Denver).",
      {"place": "a city or town", "days": "how many days ahead, 1-7 (default 3)"}, addon="fun-weather")
def weather(place, days="3"):
    found = get(f"https://geocoding-api.open-meteo.com/v1/search?name={q(place)}&count=1&language=en&format=json").get("results") or []
    if not found: return f"I couldn't find a place called {place}."
    p = found[0]; metric = C.get("units") == "metric"
    try: days = max(1, min(7, int(days)))
    except ValueError: days = 3
    url = (f"https://api.open-meteo.com/v1/forecast?latitude={p['latitude']}&longitude={p['longitude']}&timezone=auto&forecast_days={days}"
           "&current=temperature_2m,apparent_temperature,weather_code,wind_speed_10m,relative_humidity_2m"
           "&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"
           + ("" if metric else "&temperature_unit=fahrenheit&wind_speed_unit=mph"))
    w = get(url); cur, d = w["current"], w["daily"]; deg, wind = ("°C", "km/h") if metric else ("°F", "mph")
    where = ", ".join(x for x in (p.get("name"), p.get("admin1"), p.get("country")) if x)
    lines = [f"{where} right now: {SKY.get(cur['weather_code'], 'unknown sky')}, {cur['temperature_2m']:.0f}{deg} "
             f"(feels like {cur['apparent_temperature']:.0f}{deg}), wind {cur['wind_speed_10m']:.0f} {wind}, humidity {cur['relative_humidity_2m']}%."]
    for i, day in enumerate(d["time"]):
        lines.append(f"{day}: {SKY.get(d['weather_code'][i], '?')}, {d['temperature_2m_min'][i]:.0f}–{d['temperature_2m_max'][i]:.0f}{deg}, "
                     f"{d['precipitation_probability_max'][i] or 0}% chance of rain or snow.")
    return "\n".join(lines)

# ---------------------------------------------------------------- jokes and facts
@tool("tell_joke", "Tell a (clean, family-friendly) dad joke.", addon="fun-jokes")
def tell_joke():
    return get("https://icanhazdadjoke.com/")["joke"]

@tool("random_fact", "A random fun fact.", addon="fun-jokes")
def random_fact():
    return get("https://uselessfacts.jsph.pl/api/v2/facts/random?language=en")["text"]

# ---------------------------------------------------------------- trivia (Open Trivia DB)
@tool("trivia_question", "Get a multiple-choice trivia question to quiz the user. Ask it, wait for their guess, then say if they were right.",
      {"difficulty": "easy, medium or hard (optional)"}, addon="fun-trivia")
def trivia_question(difficulty=""):
    d = difficulty.lower().strip() if difficulty and difficulty.lower().strip() in ("easy", "medium", "hard") else ""
    r = get("https://opentdb.com/api.php?amount=1&type=multiple" + (f"&difficulty={d}" if d else ""))["results"][0]
    answers = [html.unescape(a) for a in r["incorrect_answers"]] + [html.unescape(r["correct_answer"])]
    random.shuffle(answers)
    return (f"Category: {html.unescape(r['category'])} ({r['difficulty']})\nQuestion: {html.unescape(r['question'])}\n"
            + "\n".join(f"{'ABCD'[i]}) {a}" for i, a in enumerate(answers))
            + f"\n(Correct answer, keep it secret until they guess: {html.unescape(r['correct_answer'])})")

# ---------------------------------------------------------------- Wikipedia and the dictionary
@tool("wikipedia", "A short summary of a topic, person, place or thing from Wikipedia.", {"topic": "what to look up"}, addon="fun-wiki")
def wikipedia(topic):
    hits = get(f"https://en.wikipedia.org/w/api.php?action=opensearch&limit=1&namespace=0&format=json&search={q(topic)}")
    if not hits[1]: return f"Wikipedia has nothing called {topic}."
    r = get("https://en.wikipedia.org/w/api.php?action=query&format=json&formatversion=2&prop=extracts|info&exintro=1&explaintext=1"
            "&exsentences=5&inprop=url&redirects=1&titles=" + q(hits[1][0]))
    page = (r.get("query", {}).get("pages") or [{}])[0]
    if page.get("missing") or not page.get("extract"): return f"Wikipedia has nothing called {topic}."
    return f"{page['title']}: {page['extract'].strip()}\n{page.get('fullurl', '')}"

@tool("define_word", "What a word means (dictionary definitions, with an example).", {"word": "the word"}, addon="fun-wiki")
def define_word(word):
    try: entries = get(f"https://api.dictionaryapi.dev/api/v2/entries/en/{q(word)}")
    except urllib.error.HTTPError: return f"I couldn't find {word} in the dictionary."
    out = []
    for m in entries[0]["meanings"][:3]:
        d = m["definitions"][0]
        out.append(f"({m['partOfSpeech']}) {d['definition']}" + (f'  e.g. "{d["example"]}"' if d.get("example") else ""))
    return f"{entries[0]['word']}: " + "\n".join(out)

# ---------------------------------------------------------------- space
@tool("space_picture", "NASA's astronomy picture of the day (title, what it shows); opens it if the user wants to see it.",
      {"open_it": "yes to open the picture in the browser (optional)"}, addon="fun-space")
def space_picture(open_it=""):
    key = C.env("NASA_API_KEY") or "DEMO_KEY"
    try: p = get(f"https://api.nasa.gov/planetary/apod?api_key={key}")
    except urllib.error.HTTPError as e:
        if e.code in (429, 403):
            return ("NASA's free shared key has hit its limit for now (about 30 an hour). Try again later, or get your own free key at "
                    "api.nasa.gov and put NASA_API_KEY=… in config\\.env.")
        raise
    if str(open_it).lower().startswith(("y", "t")):
        import webbrowser; webbrowser.open(p.get("hdurl") or p.get("url"))
    return f"{p['title']} ({p['date']}): {p['explanation'][:900]}\n{p.get('hdurl') or p.get('url')}"

# ---------------------------------------------------------------- money
@tool("convert_currency", "Convert money between currencies at today's rate (e.g. 50 EUR to USD).",
      {"amount": "how much", "from_currency": "3-letter code, e.g. EUR", "to_currency": "3-letter code, e.g. USD"}, addon="fun-money")
def convert_currency(amount, from_currency, to_currency):
    try: amount = float(str(amount).replace(",", ""))
    except ValueError: return "That amount isn't a number."
    f, t = from_currency.upper().strip()[:3], to_currency.upper().strip()[:3]
    if f == t: return f"{amount:,.2f} {f} is {amount:,.2f} {t}."
    try: r = get(f"https://api.frankfurter.dev/v1/latest?amount={amount}&from={f}&to={t}")
    except urllib.error.HTTPError as e:
        if e.code in (400, 404, 422): return f"I don't have a rate for {f} to {t} (the European Central Bank covers about 30 main currencies)."
        raise
    if t not in (r.get("rates") or {}): return f"I don't have a rate for {f} to {t}."
    return f"{amount:,.2f} {f} = {r['rates'][t]:,.2f} {t} (rate from {r['date']}, European Central Bank)."

# ---------------------------------------------------------------- games
@tool("roll_dice", "Roll dice, e.g. 2d6 or d20.", {"dice": "like 1d6, 2d6, d20 (default 1d6)"}, addon="fun-games")
def roll_dice(dice="1d6"):
    try:
        n, _, sides = dice.lower().replace(" ", "").partition("d"); n, sides = int(n or 1), int(sides or 6)
        n, sides = max(1, min(n, 20)), max(2, min(sides, 1000))
    except ValueError: n, sides = 1, 6
    rolls = [random.randint(1, sides) for _ in range(n)]
    return f"Rolled {n}d{sides}: {', '.join(map(str, rolls))}" + (f" (total {sum(rolls)})" if n > 1 else "")

@tool("flip_coin", "Flip a coin.", addon="fun-games")
def flip_coin(): return random.choice(["Heads!", "Tails!"])

@tool("pick_for_me", "Pick one of the user's options at random.", {"options": "the choices, separated by commas or 'or'"}, addon="fun-games")
def pick_for_me(options):
    import re
    opts = [o.strip() for o in re.split(r",|\bor\b", options) if o.strip()]
    return f"I pick: {random.choice(opts)}" if opts else "Give me a few options to pick from."
