from __future__ import annotations

import html
from datetime import date
from typing import Any

from .utils import format_currency

# --------------------------------------------------------------------------- venues
VENUES: list[dict[str, Any]] = [
    {
        "name": "Home or family house", "kind": "home", "min_people": 6, "max_people": 80,
        "cost_per_head": 150, "indoor": True, "occasions": ["birthday", "festival", "house party", "anniversary", "baby shower", "farewell"],
        "vibe": "cozy and personal", "tips": "Potluck or a home caterer, clear sitting space and keep a backup for weather.",
    },
    {
        "name": "Terrace / rooftop", "kind": "rooftop", "min_people": 10, "max_people": 80,
        "cost_per_head": 450, "indoor": False, "occasions": ["birthday", "house party", "new year", "christmas", "farewell", "reunion"],
        "vibe": "festive under fairy lights", "tips": "Book a covered area, check noise rules and add heaters for winter nights.",
    },
    {
        "name": "Cafe or restaurant private room", "kind": "restaurant", "min_people": 8, "max_people": 60,
        "cost_per_head": 750, "indoor": True, "occasions": ["birthday", "anniversary", "engagement", "corporate", "farewell"],
        "vibe": "easy, no clean-up", "tips": "Ask for a fixed menu, a cake-cutting slot and the minimum headcount for a private room.",
    },
    {
        "name": "Banquet hall", "kind": "banquet", "min_people": 50, "max_people": 500,
        "cost_per_head": 1100, "indoor": True, "occasions": ["wedding", "reception", "engagement", "birthday", "anniversary", "corporate"],
        "vibe": "formal and spacious", "tips": "Confirm decor, parking, power backup and per-plate pricing in writing.",
    },
    {
        "name": "Resort or farmhouse", "kind": "resort", "min_people": 40, "max_people": 350,
        "cost_per_head": 1800, "indoor": True, "occasions": ["wedding", "reception", "festival", "reunion", "corporate", "new year"],
        "vibe": "weekend getaway", "tips": "Book stay + event together, confirm transport and check the music curfew.",
    },
    {
        "name": "Community hall / clubhouse", "kind": "community", "min_people": 20, "max_people": 200,
        "cost_per_head": 350, "indoor": True, "occasions": ["festival", "birthday", "anniversary", "reunion", "farewell", "corporate"],
        "vibe": "budget-friendly and flexible", "tips": "Check the deposit, cleaning fee, lift access and allowed vendor list.",
    },
    {
        "name": "Park or garden", "kind": "outdoor", "min_people": 10, "max_people": 120,
        "cost_per_head": 250, "indoor": False, "occasions": ["birthday", "festival", "picnic", "reunion", "kids party"],
        "vibe": "open and casual", "tips": "Reserve a picnic spot, carry a canopy and a rain plan.",
    },
    {
        "name": "Office common area / co-working event room", "kind": "office", "min_people": 10, "max_people": 100,
        "cost_per_head": 300, "indoor": True, "occasions": ["corporate", "farewell", "festival", "secret santa"],
        "vibe": "informal office celebration", "tips": "Check booking rules, keep food simple and set up a gift table.",
    },
    {
        "name": "Virtual / video call", "kind": "virtual", "min_people": 4, "max_people": 200,
        "cost_per_head": 0, "indoor": True, "occasions": ["corporate", "reunion", "birthday", "festival"],
        "vibe": "for people in different cities", "tips": "Send the link and a simple game plan, and keep the slot under 90 minutes.",
    },
]

# --------------------------------------------------------------------------- themes
THEMES: list[dict[str, Any]] = [
    {
        "name": "Winter Wonderland", "occasions": ["christmas", "new year", "festival", "birthday"],
        "vibe": "cosy and sparkling", "palette": ["#0B2A6B", "#B8E0FF", "#FFFFFF", "#C0C0C0"],
        "decor": "Fairy lights, fake snow, pine cones, candles, a hot chocolate station.",
        "dress_code": "Cosy whites, silver, navy; add a scarf or reindeer ears.",
        "music": "Christmas classics, acoustic covers and soft pop.",
    },
    {
        "name": "Bollywood Retro", "occasions": ["birthday", "festival", "new year", "reunion", "sangeet"],
        "vibe": "loud, colourful and nostalgic", "palette": ["#FF2E63", "#FFD166", "#08D9D6", "#252A34"],
        "decor": "Retro posters, marquee lights, a dance floor and a selfie corner.",
        "dress_code": "70s/90s Bollywood — bell bottoms, polka dots, sunglasses, bright colours.",
        "music": "Retro Bollywood, disco and a DJ-led dance block.",
    },
    {
        "name": "Masquerade Night", "occasions": ["new year", "birthday", "anniversary", "prom"],
        "vibe": "mysterious and dressy", "palette": ["#1A1A2E", "#E94560", "#F5C542", "#FFFFFF"],
        "decor": "Masks, gold balloons, candle centrepieces, low warm lighting.",
        "dress_code": "Formal or cocktail with a mask.",
        "music": "Jazz, lounge and light dance music.",
    },
    {
        "name": "Desi Festive Utsav", "occasions": ["diwali", "navratri", "holi", "festival", "engagement", "wedding"],
        "vibe": "traditional and vibrant", "palette": ["#FF8A00", "#C2185B", "#FFD700", "#2E7D32"],
        "decor": "Diya or fairy lights, marigold strings, rangoli, torans and cushions.",
        "dress_code": "Ethnic festive — kurta, saree, lehenga or bandhani.",
        "music": "Garba, dhol, Bollywood festive and folk.",
    },
    {
        "name": "Neon Glow Party", "occasions": ["birthday", "new year", "farewell", "reunion"],
        "vibe": "high-energy", "palette": ["#00F5D4", "#F15BB5", "#9B5DE5", "#FEE440"],
        "decor": "UV/black lights, glow sticks, neon tape, a photo wall.",
        "dress_code": "Neon or black-light responsive whites.",
        "music": "EDM, pop remixes and 90s dance.",
    },
    {
        "name": "Cozy Cabin / Hot Chocolate", "occasions": ["christmas", "birthday", "anniversary", "house party"],
        "vibe": "warm and intimate", "palette": ["#7B3F00", "#FFF4E6", "#2E4A3B", "#C62828"],
        "decor": "Blankets, fairy lights, candles, a s'mores or hot chocolate bar.",
        "dress_code": "Comfy sweaters, plaid, flannel and socks.",
        "music": "Acoustic, lo-fi and gentle holiday songs.",
    },
    {
        "name": "Garden Picnic", "occasions": ["birthday", "baby shower", "anniversary", "kids party", "festival"],
        "vibe": "fresh and relaxed", "palette": ["#A8D5BA", "#FFF1B6", "#F4A6B8", "#FFFFFF"],
        "decor": "Baskets, gingham sheets, fresh flowers, paper lanterns.",
        "dress_code": "Pastels, florals and comfortable shoes.",
        "music": "Indie, acoustic and easy pop.",
    },
    {
        "name": "Minimal Monochrome", "occasions": ["corporate", "farewell", "anniversary", "engagement"],
        "vibe": "sleek and modern", "palette": ["#111111", "#F5F5F5", "#BDBDBD", "#C8A951"],
        "decor": "Clean tables, single-colour balloons, warm spotlights, a simple cake table.",
        "dress_code": "Formal in black, white or grey with a gold accent.",
        "music": "Lounge, house and light jazz.",
    },
    {
        "name": "Board Game Cafe Night", "occasions": ["birthday", "house party", "reunion", "secret santa", "corporate"],
        "vibe": "playful and low-key", "palette": ["#3A5A40", "#DAD7CD", "#FFB703", "#FB5607"],
        "decor": "Game stations, scoreboard, snacks and a hot chocolate/coffee corner.",
        "dress_code": "Smart casual — pick a team colour.",
        "music": "Low background music, or none so people can talk.",
    },
    {
        "name": "Winter Carnival", "occasions": ["christmas", "festival", "kids party", "reunion", "new year"],
        "vibe": "playful and busy", "palette": ["#D62828", "#003049", "#FCBF49", "#EAE2B7"],
        "decor": "Stall games, candy cane lane, a photo booth, snowflake cut-outs.",
        "dress_code": "Red, white or green with a festive accessory.",
        "music": "Upbeat holiday pop and carnival tunes.",
    },
]

# ----------------------------------------------------------------------------- food
CUISINES: list[dict[str, Any]] = [
    {
        "name": "North Indian", "per_head": 320, "veg": True,
        "menu": ["Paneer butter masala", "Dal makhani", "Jeera rice", "Butter naan", "Boondi raita", "Gulab jamun"],
        "tags": ["family", "festival", "wedding", "birthday", "comfort"],
    },
    {
        "name": "South Indian", "per_head": 220, "veg": True,
        "menu": ["Idli / dosa counter", "Sambar", "Coconut chutney", "Medu vada", "Lemon rice", "Payasam"],
        "tags": ["family", "festival", "breakfast", "budget", "pongal"],
    },
    {
        "name": "Mughlai / Awadhi", "per_head": 520, "veg": False,
        "menu": ["Chicken biryani", "Mutton korma", "Galouti kebab", "Roomali roti", "Shahi tukda"],
        "tags": ["wedding", "reception", "eid", "dinner", "formal"],
    },
    {
        "name": "Indo-Chinese", "per_head": 300, "veg": True,
        "menu": ["Veg hakka noodles", "Chilli paneer", "Manchurian", "Spring rolls", "Fried rice", "Honey chilli potato"],
        "tags": ["birthday", "kids", "house party", "reunion", "budget"],
    },
    {
        "name": "Street Food Chaat", "per_head": 180, "veg": True,
        "menu": ["Pani puri counter", "Bhel puri", "Dahi puri", "Aloo tikki", "Vada pav", "Kulfi"],
        "tags": ["festival", "holi", "evening", "budget", "house party", "kids"],
    },
    {
        "name": "Pan-Asian", "per_head": 650, "veg": True,
        "menu": ["Veg/Chicken sushi", "Dim sum", "Thai green curry", "Pad thai", "Mango sticky rice"],
        "tags": ["corporate", "anniversary", "dinner", "formal", "new year"],
    },
    {
        "name": "Italian", "per_head": 480, "veg": True,
        "menu": ["Bruschetta", "Wood-fired pizza", "Pasta in arrabbiata", "Lasagna", "Tiramisu"],
        "tags": ["birthday", "anniversary", "reunion", "kids", "dinner"],
    },
    {
        "name": "Barbecue / Grill", "per_head": 550, "veg": False,
        "menu": ["Paneer tikka", "Chicken malai tikka", "Veg/chicken seekh", "Grilled veggies", "Mint chutney", "Brownie"],
        "tags": ["new year", "rooftop", "outdoor", "reunion", "birthday"],
    },
    {
        "name": "Continental", "per_head": 500, "veg": True,
        "menu": ["Soup", "Garlic bread", "Herb chicken / veg au gratin", "Mashed potato", "Chocolate mousse"],
        "tags": ["christmas", "formal", "dinner", "anniversary", "corporate"],
    },
    {
        "name": "Jain / Satvik", "per_head": 260, "veg": True,
        "menu": ["Jain paneer sabzi (no onion/garlic)", "Dal", "Steamed rice", "Rotli", "Salad", "Fruit custard"],
        "tags": ["festival", "family", "religious", "jain", "satvik"],
    },
]

# ---------------------------------------------------------------------------- games
GAMES: list[dict[str, Any]] = [
    {"name": "Antakshari", "for": ["family", "adults", "festival"], "venue": ["any"], "group": "4+", "minutes": 20, "desc": "Two teams, a letter and a song for every round."},
    {"name": "Dumb Charades", "for": ["family", "friends", "adults"], "venue": ["indoor", "outdoor"], "group": "4+", "minutes": 25, "desc": "Act movie names or phrases; keep teams mixed."},
    {"name": "Housie / Tambola", "for": ["family", "adults", "kids", "corporate"], "venue": ["indoor", "virtual"], "group": "6+", "minutes": 30, "desc": "Low-prep and works for large groups; print tickets or use an app."},
    {"name": "Secret Santa exchange", "for": ["friends", "corporate", "family"], "venue": ["indoor", "virtual"], "group": "6+", "minutes": 20, "desc": "Set a small gift cap and draw names before the party."},
    {"name": "Rapid Fire Quiz", "for": ["friends", "corporate", "family"], "venue": ["indoor", "virtual"], "group": "4+", "minutes": 20, "desc": "Mix festival trivia, music and general knowledge."},
    {"name": "Musical Chairs", "for": ["kids", "family"], "venue": ["indoor", "outdoor"], "group": "5+", "minutes": 15, "desc": "Classic, simple, and needs only chairs and music."},
    {"name": "Scavenger Hunt", "for": ["kids", "friends", "family"], "venue": ["outdoor", "indoor"], "group": "4+", "minutes": 30, "desc": "Make a short list of things around the house or park."},
    {"name": "Karaoke", "for": ["friends", "family", "corporate"], "venue": ["indoor", "rooftop"], "group": "3+", "minutes": 30, "desc": "Set a queue and keep songs to one chorus for fairness."},
    {"name": "Pictionary / Skribbl", "for": ["friends", "family", "corporate"], "venue": ["indoor", "virtual"], "group": "4+", "minutes": 25, "desc": "Paper or online, two teams, whiteboard and marker."},
    {"name": "Garba / Dandiya circle", "for": ["family", "friends", "festival"], "venue": ["indoor", "outdoor"], "group": "8+", "minutes": 45, "desc": "A playlist and a clear circle; beginners can join the outer ring."},
    {"name": "Cinema / Bollywood Trivia", "for": ["friends", "family", "adults"], "venue": ["indoor", "virtual"], "group": "4+", "minutes": 20, "desc": "Guess dialogues, songs and movie frames."},
    {"name": "Minute to Win It challenges", "for": ["kids", "friends", "corporate"], "venue": ["indoor"], "group": "4+", "minutes": 20, "desc": "Three 60-second challenges with cups, paper and spoons."},
    {"name": "Two Truths and a Lie", "for": ["friends", "corporate", "adults"], "venue": ["indoor", "virtual"], "group": "4+", "minutes": 15, "desc": "Great icebreaker for mixed groups."},
    {"name": "Treasure Hunt for kids", "for": ["kids"], "venue": ["indoor", "outdoor"], "group": "3+", "minutes": 25, "desc": "Clue cards leading to a small prize."},
]

# ---------------------------------------------------------------------------- gifts
GIFTS: dict[str, list[dict[str, Any]]] = {
    "kids": [
        {"name": "Story book + activity kit", "min": 250, "max": 500},
        {"name": "Small building-block set", "min": 400, "max": 800},
        {"name": "Colouring set with crayons", "min": 200, "max": 400},
        {"name": "Mini puzzle or board game", "min": 300, "max": 600},
        {"name": "Personalised water bottle", "min": 350, "max": 700},
    ],
    "friends": [
        {"name": "Scented candle / fairy lights", "min": 200, "max": 500},
        {"name": "Mug + hot chocolate kit", "min": 300, "max": 600},
        {"name": "Desk plant / mini succulent", "min": 250, "max": 500},
        {"name": "Polaroid-style photo prints", "min": 150, "max": 400},
        {"name": "Board game or card game", "min": 400, "max": 1000},
        {"name": "Skincare travel set", "min": 500, "max": 1200},
    ],
    "family": [
        {"name": "Dry fruits / festive sweets box", "min": 300, "max": 700},
        {"name": "Diya set or decor piece", "min": 250, "max": 600},
        {"name": "Photo frame with a family picture", "min": 300, "max": 800},
        {"name": "Kitchen utility / spice box", "min": 400, "max": 900},
        {"name": "Indoor plant in a ceramic pot", "min": 350, "max": 800},
    ],
    "colleagues": [
        {"name": "Desk calendar + pen set", "min": 200, "max": 450},
        {"name": "Coffee/tea sampler", "min": 300, "max": 600},
        {"name": "Mini plant or air-purifying plant", "min": 250, "max": 500},
        {"name": "Notebook + gel pen combo", "min": 180, "max": 400},
        {"name": "Gift card / voucher", "min": 300, "max": 1000},
    ],
    "adults": [
        {"name": "Chocolate box", "min": 250, "max": 600},
        {"name": "Candle or diffuser", "min": 400, "max": 900},
        {"name": "Coffee/tea hamper", "min": 450, "max": 900},
        {"name": "Diary + pen combo", "min": 300, "max": 650},
        {"name": "Indoor plant", "min": 300, "max": 700},
    ],
}

DRESS_CODES: list[dict[str, Any]] = [
    {"name": "Festive ethnic", "occasions": ["diwali", "navratri", "holi", "festival", "engagement", "wedding", "eid"], "desc": "Kurta, saree, lehenga or salwar with a festive accessory.", "notes": "Keep it light and comfortable for dancing and sitting on the floor."},
    {"name": "Winter cosy", "occasions": ["christmas", "new year", "festival"], "desc": "Sweaters, jackets, scarves, plaid and warm colours.", "notes": "Add a layer for outdoor or rooftop plans."},
    {"name": "Smart casual", "occasions": ["birthday", "house party", "farewell", "reunion", "corporate"], "desc": "Jeans or chinos with a smart shirt or top.", "notes": "Comfortable shoes; keep it neutral with one bright accent."},
    {"name": "Formal / cocktail", "occasions": ["wedding", "reception", "anniversary", "corporate"], "desc": "Suits, blazers, dresses or sarees in evening tones.", "notes": "Check the venue's dress advisory and carry a light layer."},
    {"name": "Bollywood retro", "occasions": ["birthday", "festival", "new year", "reunion"], "desc": "Bell bottoms, polka dots, bright colours, sunglasses.", "notes": "Pick one statement piece so you can still move around."},
    {"name": "Neon / black-light", "occasions": ["birthday", "new year", "farewell"], "desc": "Neon shades or plain white that glows under UV.", "notes": "Avoid heavy whites if the venue uses coloured lights."},
    {"name": "All white", "occasions": ["birthday", "new year", "festival", "picnic"], "desc": "White or off-white outfits with gold or silver accents.", "notes": "Keep food-friendly options in mind for kids."},
    {"name": "Traditional meets modern", "occasions": ["sangeet", "engagement", "festival"], "desc": "Fusion wear — ethnic prints with a modern cut.", "notes": "Coordinate colours with the theme for group photos."},
]

TEMPLATES = {
    "festive": {
        "palette": ["#0B2A6B", "#F5C542", "#FFFFFF", "#B8E0FF"],
        "eyebrow": "You're invited",
    },
    "elegant": {
        "palette": ["#1A1A2E", "#C8A951", "#F5F5F5", "#E94560"],
        "eyebrow": "Request the pleasure of your company",
    },
    "playful": {
        "palette": ["#FB5607", "#FFBE0B", "#8338EC", "#FFFFFF"],
        "eyebrow": "Let's celebrate!",
    },
    "minimal": {
        "palette": ["#111111", "#C8A951", "#F7F7F7", "#6B6B6B"],
        "eyebrow": "Join us",
    },
}


def _occasions_match(tags: list[str], occasion: str) -> bool:
    needle = (occasion or "").lower()
    if not needle:
        return False
    return any(tag in needle or needle in tag for tag in tags)


def suggest_venues(
    city: str = "",
    headcount: int = 30,
    budget: int | None = None,
    occasion: str = "",
    indoor: bool | None = None,
    online: bool | None = None,
) -> dict[str, Any]:
    budget = int(budget or 0)
    candidates = []
    for venue in VENUES:
        if online:
            if venue["kind"] != "virtual":
                continue
        elif venue["kind"] == "virtual":
            # Only offer a video call when the user asked for something online.
            continue
        if indoor is not None and venue["indoor"] != indoor:
            continue
        if headcount > venue["max_people"] * 1.5:
            continue
        if headcount < venue["min_people"] * 0.5 and venue["kind"] != "home":
            continue
        estimated = int(venue["cost_per_head"] * headcount)
        in_budget = budget <= 0 or estimated <= budget * 0.45
        match = _occasions_match(venue["occasions"], occasion)
        score = (
            (3 if match else 0)
            + (2 if in_budget else 0)
            + (1 if headcount <= venue["max_people"] else 0)
            + (0.5 if venue["cost_per_head"] == 0 and headcount > 20 else 0)
        )
        candidates.append(
            {
                "name": venue["name"],
                "kind": venue["kind"],
                "vibe": venue["vibe"],
                "fits": f"{venue['min_people']}-{venue['max_people']} guests",
                "indoor": venue["indoor"],
                "estimated_cost": estimated,
                "estimated_cost_label": format_currency(estimated),
                "matches_occasion": match,
                "tips": venue["tips"],
                "score": score,
            }
        )
    candidates.sort(key=lambda item: (-item["score"], item["estimated_cost"]))
    top = candidates[:3]
    if not top:
        return {
            "ok": True,
            "city": city,
            "headcount": headcount,
            "options": [],
            "note": "No venue type matched those filters; try changing indoor/outdoor or headcount.",
        }
    return {
        "ok": True,
        "city": city,
        "headcount": headcount,
        "budget": budget or None,
        "options": top,
        "note": "Costs are planning estimates for the city you named, not live venue quotes.",
    }


def suggest_themes(occasion: str = "", audience: str = "", budget: int | None = None) -> dict[str, Any]:
    audience_lower = (audience or "").lower()
    candidates = []
    for theme in THEMES:
        score = 2 if _occasions_match(theme["occasions"], occasion) else 0
        if "kid" in audience_lower and theme["name"] in {"Winter Carnival", "Garden Picnic", "Board Game Cafe Night"}:
            score += 2
        if "corporate" in audience_lower and theme["name"] in {"Minimal Monochrome", "Board Game Cafe Night", "Masquerade Night"}:
            score += 2
        if "family" in audience_lower and theme["name"] in {"Desi Festive Utsav", "Winter Wonderland", "Cozy Cabin / Hot Chocolate"}:
            score += 1
        candidates.append({**theme, "score": score})
    candidates.sort(key=lambda item: -item["score"])
    return {
        "ok": True,
        "options": candidates[:3],
        "note": "Pick one theme and repeat its palette in decor, invitations and dress code.",
    }


def suggest_food(
    headcount: int = 20,
    budget: int | None = None,
    cuisine: str = "",
    dietary: str = "",
    occasion: str = "",
) -> dict[str, Any]:
    dietary_lower = (dietary or "").lower()
    food_budget = int((budget or 0) * 0.35 / max(1, headcount)) if budget else 0
    candidates = []
    for item in CUISINES:
        if dietary_lower in {"veg", "vegetarian"} and not item["veg"]:
            continue
        if "jain" in dietary_lower and item["name"] not in {"Jain / Satvik", "Street Food Chaat"}:
            continue
        if "non" in dietary_lower and not item["veg"] and item["name"] not in {"Barbecue / Grill", "Mughlai / Awadhi"}:
            pass
        score = 0
        if cuisine and cuisine.lower() in item["name"].lower():
            score += 5
        if occasion and _occasions_match(item["tags"], occasion):
            score += 2
        if dietary_lower and any(word in item["name"].lower() or word in item["tags"] for word in dietary_lower.split()):
            score += 1
        within = food_budget <= 0 or item["per_head"] <= food_budget
        if within:
            score += 2
        if budget and not within:
            score -= 3
        candidates.append(
            {
                "name": item["name"],
                "per_head": item["per_head"],
                "per_head_label": format_currency(item["per_head"]),
                "total_estimate": item["per_head"] * headcount,
                "total_estimate_label": format_currency(item["per_head"] * headcount),
                "veg": item["veg"],
                "menu": item["menu"],
                "within_food_budget": within,
                "score": score,
            }
        )
    candidates.sort(key=lambda item: (-item["score"], item["per_head"]))
    top = candidates[:3]
    return {
        "ok": True,
        "headcount": headcount,
        "food_budget_per_head": food_budget or None,
        "options": top,
        "note": (
            "Keep 1-2 budget-friendly dishes, one crowd favourite and a clearly labelled Jain/veg option."
            if top else "No cuisine matched those filters; try relaxing the dietary filter."
        ),
    }


def suggest_games(
    occasion: str = "",
    audience: str = "",
    venue: str = "",
    headcount: int = 20,
) -> dict[str, Any]:
    audience_lower = (audience or "").lower()
    venue_lower = (venue or "").lower()
    candidates = []
    for game in GAMES:
        score = 0
        if _occasions_match(game["for"], occasion):
            score += 2
        if any(word in audience_lower for word in ["kid", "child"]) and "kids" in game["for"]:
            score += 3
        if "adult" in audience_lower and "adults" in game["for"]:
            score += 1
        if "family" in audience_lower and "family" in game["for"]:
            score += 2
        if "corporate" in audience_lower and ("corporate" in game["for"] or "friends" in game["for"]):
            score += 2
        if any(word in venue_lower for word in ["park", "garden", "outdoor", "rooftop"]) and "outdoor" in game["venue"]:
            score += 1
        if headcount and headcount > 20 and any(word in game["name"] for word in ["Housie", "Quiz", "Karaoke", "Antakshari"]):
            score += 1
        candidates.append({**game, "score": score})
    candidates.sort(key=lambda item: -item["score"])
    top = candidates[:5]
    return {
        "ok": True,
        "options": top,
        "icebreaker": "Start with Two Truths and a Lie or a quick quiz so people mix before teams form.",
        "note": "Pick two active and one calm game; keep prizes small and simple.",
    }


def suggest_gifts(
    occasion: str = "",
    headcount: int = 20,
    budget: int | None = None,
    audience: str = "",
) -> dict[str, Any]:
    audience_lower = (audience or "").lower()
    if any(word in audience_lower for word in ["kid", "child"]):
        group = "kids"
    elif any(word in audience_lower for word in ["colleague", "office", "corporate", "team"]):
        group = "colleagues"
    elif any(word in audience_lower for word in ["family", "relative", "parents"]):
        group = "family"
    elif "friend" in audience_lower:
        group = "friends"
    else:
        group = "adults"
    gift_budget = int((budget or 0) * 0.10) if budget else 0
    per_gift = int(gift_budget / max(1, headcount)) if gift_budget else 0
    pool = GIFTS.get(group, GIFTS["adults"])
    if per_gift:
        affordable = [gift for gift in pool if gift["min"] <= per_gift]
        if not affordable:
            affordable = sorted(pool, key=lambda item: item["min"])[:2]
    else:
        affordable = pool
    picks = [
        {
            "name": gift["name"],
            "price_range": f"{format_currency(gift['min'])}-{format_currency(gift['max'])}",
            "total_if_per_gift": format_currency(gift["min"] * headcount),
        }
        for gift in affordable[:4]
    ]
    return {
        "ok": True,
        "audience_group": group,
        "return_gift_budget": format_currency(gift_budget) if gift_budget else None,
        "per_gift_budget": format_currency(per_gift) if per_gift else None,
        "options": picks,
        "note": "Return gifts are optional; if the budget is tight, a handwritten note with sweets works well.",
    }


def suggest_dress_code(occasion: str = "", theme: str = "") -> dict[str, Any]:
    theme_lower = (theme or "").lower()
    options = []
    for item in DRESS_CODES:
        score = 3 if _occasions_match(item["occasions"], occasion) else 0
        if theme and any(word in theme_lower for word in item["name"].lower().split()):
            score += 3
        options.append({**item, "score": score})
    options.sort(key=lambda item: -item["score"])
    return {
        "ok": True,
        "options": options[:3],
        "note": "Put the dress code on the invitation so guests can plan ahead.",
    }


def budget_breakdown(
    total: int,
    headcount: int = 1,
    occasion: str = "",
    venue_kind: str = "venue",
    currency: str = "INR",
) -> dict[str, Any]:
    total = max(0, int(total))
    occ = (occasion or "").lower()
    if any(word in occ for word in ["wedding", "reception", "sangeet", "engagement"]):
        shares = {"Food and catering": 0.32, "Venue": 0.25, "Decor": 0.13, "Gifts": 0.05, "Invitations": 0.05, "Entertainment": 0.06, "Photography": 0.06, "Miscellaneous": 0.08}
    elif any(word in occ for word in ["festival", "diwali", "christmas", "holi", "eid", "navratri"]):
        shares = {"Food and sweets": 0.38, "Decor and lights": 0.16, "Gifts": 0.18, "Activities and games": 0.10, "Travel": 0.08, "Miscellaneous": 0.10}
    elif any(word in occ for word in ["corporate", "office", "farewell"]):
        shares = {"Food and beverages": 0.32, "Venue": 0.25, "Gifts": 0.15, "Decor": 0.08, "Invitations": 0.04, "AV and activities": 0.08, "Miscellaneous": 0.08}
    else:
        shares = {"Food and cake": 0.36, "Venue": 0.24, "Decor": 0.12, "Gifts": 0.10, "Invitations": 0.04, "Games and entertainment": 0.07, "Miscellaneous": 0.07}
    if venue_kind.lower() in {"home", "virtual"}:
        # No venue hire cost: move it to food and decor.
        shares["Food and cake" if "Food and cake" in shares else "Food and catering"] = shares.get("Food and cake", shares.get("Food and catering", 0.3)) + shares.pop("Venue", 0.2) * 0.6
        shares["Decor"] = shares.get("Decor", 0) + 0.08
        shares["Miscellaneous"] = shares.get("Miscellaneous", 0) + 0.04
    categories = []
    for label, share in shares.items():
        categories.append({"category": label, "share_percent": round(share * 100), "amount": int(round(total * share)), "amount_label": format_currency(total * share, currency)})
    return {
        "total": total,
        "total_label": format_currency(total, currency),
        "headcount": headcount,
        "per_head": round(total / max(1, headcount)),
        "per_head_label": format_currency(total / max(1, headcount), currency),
        "categories": categories,
        "note": "Starting split to adjust, not a rule.",
    }


def _template_for(occasion: str) -> str:
    occ = (occasion or "").lower()
    if any(word in occ for word in ["kid", "birthday", "holi", "party"]):
        return "playful"
    if any(word in occ for word in ["wedding", "reception", "anniversary", "engagement", "corporate", "farewell"]):
        return "elegant"
    if any(word in occ for word in ["christmas", "new year", "diwali", "festival", "navratri", "eid"]):
        return "festive"
    return "minimal"


def generate_invitation(
    occasion: str = "Celebration",
    date: str = "",
    time: str = "",
    venue: str = "",
    host: str = "",
    theme: str = "",
    dress_code: str = "",
    message: str = "",
    rsvp: str = "",
    template: str = "",
) -> dict[str, Any]:
    template_name = template if template in TEMPLATES else _template_for(occasion)
    palette = TEMPLATES[template_name]["palette"]
    accent, highlight, light, secondary = palette
    eyebrow = TEMPLATES[template_name]["eyebrow"]
    occasion_text = occasion or "Celebration"
    host_line = f"Hosted by {host}" if host else "Hosted with love"
    when_parts = [part for part in [date, time] if part]
    when_line = " · ".join(when_parts) if when_parts else "Date to be confirmed"
    venue_line = venue or "Venue to be confirmed"
    theme_line = f"Theme: {theme}" if theme else ""
    dress_line = f"Dress code: {dress_code}" if dress_code else ""
    message_line = message or "Join us for an evening of good food, great company and happy memories."
    rsvp_line = f"RSVP: {rsvp}" if rsvp else "RSVP to confirm your seat"
    text = "\n".join(
        [
            f"{eyebrow.upper()}",
            "",
            occasion_text.upper(),
            "",
            message_line,
            "",
            f"When: {when_line}",
            f"Where: {venue_line}",
            theme_line,
            dress_line,
            "",
            host_line,
            rsvp_line,
            "",
        ]
    )
    text = "\n".join(line for line in text.split("\n") if line is not None)
    escaped = {key: html.escape(str(value or "")) for key, value in {
        "eyebrow": eyebrow, "occasion": occasion_text, "host_line": host_line,
        "when_line": when_line, "venue_line": venue_line, "theme_line": theme_line,
        "dress_line": dress_line, "message_line": message_line, "rsvp_line": rsvp_line,
    }.items()}
    html_card = f"""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escaped['occasion']} invitation</title></head>
<body style="margin:0;background:#0f1115;font-family:Georgia,'Times New Roman',serif;color:{light};">
  <div style="max-width:560px;margin:24px auto;padding:40px 32px;border-radius:24px;background:linear-gradient(160deg,{accent} 0%,#10131a 70%);border:1px solid {highlight}66;text-align:center;">
    <div style="letter-spacing:3px;text-transform:uppercase;font-size:12px;color:{highlight};">{escaped['eyebrow']}</div>
    <h1 style="margin:14px 0 6px;font-size:42px;line-height:1.05;color:{light};">{escaped['occasion']}</h1>
    <div style="width:64px;height:2px;background:{highlight};margin:16px auto 22px;"></div>
    <p style="font-size:16px;line-height:1.6;color:{light};opacity:.9;margin:0 0 26px;">{escaped['message_line']}</p>
    <div style="display:block;text-align:left;background:rgba(0,0,0,.25);border-radius:16px;padding:20px 22px;font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.7;color:{light};">
      <div><strong style="color:{highlight};">When</strong> &nbsp;{escaped['when_line']}</div>
      <div><strong style="color:{highlight};">Where</strong> &nbsp;{escaped['venue_line']}</div>
      {f'<div><strong style="color:{highlight};">Theme</strong> &nbsp;{escaped["theme_line"].replace("Theme: ", "")}</div>' if theme_line else ''}
      {f'<div><strong style="color:{highlight};">Dress code</strong> &nbsp;{escaped["dress_line"].replace("Dress code: ", "")}</div>' if dress_line else ''}
    </div>
    <p style="margin:26px 0 4px;font-size:15px;color:{highlight};">{escaped['host_line']}</p>
    <p style="margin:0;font-family:Arial,Helvetica,sans-serif;font-size:13px;letter-spacing:.5px;color:{light};opacity:.75;">{escaped['rsvp_line']}</p>
  </div>
</body>
</html>"""
    return {
        "ok": True,
        "template": template_name,
        "palette": palette,
        "text": text,
        "html": html_card,
        "note": "Text and HTML can be shared on WhatsApp/email or rendered in the app.",
    }


def build_plan_draft(
    occasion: str,
    date_str: str,
    headcount: int,
    budget: int,
    venue: str | None,
    city: str,
    audience: str,
    indoor: bool | None,
    theme: str | None,
    dress_code: str | None,
    cuisine: str | None,
    dietary: str | None,
    notes: str,
    currency: str = "INR",
    host: str = "",
    online: bool | None = None,
) -> dict[str, Any]:
    """Assemble a complete plan using deterministic suggestions. Used by create_plan."""
    venue_options = []
    if not venue:
        result = suggest_venues(city=city, headcount=headcount, budget=budget, occasion=occasion, indoor=indoor, online=online)
        venue_options = result["options"]
        chosen_venue = venue_options[0]["name"] if venue_options else "Venue to be confirmed"
        venue_kind = venue_options[0]["kind"] if venue_options else "venue"
        venue_status = "suggested"
    else:
        chosen_venue = venue
        venue_kind = _venue_kind(venue)
        venue_status = "confirmed"
    theme_result = suggest_themes(occasion=occasion, audience=audience, budget=budget)
    chosen_theme = theme or (theme_result["options"][0] if theme_result["options"] else {"name": "Classic"})
    if isinstance(chosen_theme, dict):
        theme_obj = chosen_theme
        theme_name = theme_obj.get("name", "Classic")
    else:
        theme_name = str(chosen_theme)
        theme_obj = next((item for item in THEMES if item["name"].lower() == theme_name.lower()), None)
    food_result = suggest_food(headcount=headcount, budget=budget, cuisine=cuisine or "", dietary=dietary or "", occasion=occasion)
    food_choice = food_result["options"][0] if food_result["options"] else {"name": "Mixed menu", "menu": [], "per_head": 0, "total_estimate": 0}
    games_result = suggest_games(occasion=occasion, audience=audience, venue=venue_kind, headcount=headcount)
    gifts_result = suggest_gifts(occasion=occasion, headcount=headcount, budget=budget, audience=audience or occasion)
    dress_result = suggest_dress_code(occasion=occasion, theme=theme_name)
    chosen_dress = dress_code or (theme_obj or {}).get("dress_code") or (dress_result["options"][0]["desc"] if dress_result["options"] else "Smart casual")
    breakdown = budget_breakdown(total=budget, headcount=headcount, occasion=occasion, venue_kind=venue_kind, currency=currency)
    invitation = generate_invitation(
        occasion=occasion, date=date_str, time="", venue=chosen_venue, host=host,
        theme=theme_name, dress_code=chosen_dress,
        message=f"{notes}" if notes else "", rsvp="",
    )
    checklist = [
        "Confirm guest list and collect RSVPs",
        "Book venue (if outside) and pay deposit",
        "Finalise menu and confirm headcount with caterer",
        "Order cake, decor and return gifts",
        "Send invitations with RSVP date",
        "Plan games, music playlist and prizes",
        "Confirm travel/pickup for out-of-town guests",
        "Share final schedule with helpers",
    ]
    timeline = [
        {"when": "30 days before", "items": ["Lock date, venue and basic budget", "Draft guest list"]},
        {"when": "14 days before", "items": ["Order decor, gifts and cake", "Send invitations"]},
        {"when": "7 days before", "items": ["Confirm headcount, menu and timings", "Assign day-of helpers"]},
        {"when": "1 day before", "items": ["Collect essentials and decorate", "Charge cameras/speakers and confirm vendors"]},
        {"when": "Day of event", "items": ["Set up 2 hours early", "Keep a checklist and a small cash float"]},
    ]
    return {
        "occasion": occasion,
        "date": date_str,
        "headcount": headcount,
        "budget": budget,
        "currency": currency,
        "city": city,
        "venue": chosen_venue,
        "venue_status": venue_status,
        "venue_suggestions": venue_options,
        "venue_kind": venue_kind,
        "theme": theme_name,
        "theme_details": theme_obj if isinstance(theme_obj, dict) else {},
        "theme_suggestions": theme_result["options"],
        "dress_code": chosen_dress,
        "dress_options": dress_result["options"],
        "cuisine": food_choice.get("name", "Mixed menu"),
        "food": food_result,
        "menu": food_choice.get("menu", []),
        "dietary": dietary or "",
        "games": games_result["options"],
        "return_gifts": gifts_result,
        "invitation": invitation,
        "timeline": timeline,
        "checklist": checklist,
        "budget_breakdown": breakdown,
        "audience": audience,
        "notes": notes,
    }


def _venue_kind(venue: str) -> str:
    lower = (venue or "").lower()
    for keyword, kind in {
        "home": "home", "house": "home", "terrace": "rooftop", "rooftop": "rooftop",
        "restaurant": "restaurant", "cafe": "restaurant", "banquet": "banquet",
        "resort": "resort", "farmhouse": "resort", "community": "community",
        "clubhouse": "community", "park": "outdoor", "garden": "outdoor", "office": "office", "virtual": "virtual",
    }.items():
        if keyword in lower:
            return kind
    return "venue"
