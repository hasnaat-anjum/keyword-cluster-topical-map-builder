"""Rule-based, explainable search-intent classification.

Order matters: local and navigational signals win first, then transactional,
then commercial, then informational. Every result reports the modifier that
matched so a human can audit (and override) the decision.
"""
from __future__ import annotations

INTENTS = ("informational", "commercial", "transactional", "navigational", "local")

# (intent, modifiers) checked in this order. Multi-word phrases first inside
# each list so "near me" beats a stray single token.
RULES: list[tuple[str, tuple[str, ...]]] = [
    ("local", ("near me", "nearby", "open now", "directions", "in my area",
               "local", "store near", "shop near")),
    ("navigational", ("login", "log in", "sign in", "sign up", "official site",
                      "official website", "homepage", "home page", "website",
                      "customer service", "contact number", "app download")),
    ("transactional", ("buy", "purchase", "order", "shop", "for sale", "price",
                       "pricing", "cost", "cheap", "affordable", "budget", "discount", "coupon",
                       "deal", "deals", "offer", "sale", "free shipping",
                       "in stock", "checkout")),
    ("commercial", ("best", "top", "vs", "versus", "review", "reviews",
                    "comparison", "compare", "alternative", "alternatives",
                    "recommended", "worth it", "pros and cons")),
    ("informational", ("how", "what", "why", "when", "where", "which", "who",
                       "guide", "tutorial", "tips", "meaning", "definition",
                       "examples", "example", "checklist", "ideas", "learn",
                       "explained", "difference between", "benefits", "recipe", "chart")),
]


def classify_intent(keyword: str) -> tuple[str, str]:
    """Return (intent, matched_modifier). Modifier is '' for the default."""
    text = " " + " ".join(keyword.lower().split()) + " "
    for intent, modifiers in RULES:
        for modifier in modifiers:
            if f" {modifier} " in text or text.strip().startswith(modifier + " "):
                return intent, modifier
    # Bare product/category phrases ("espresso machine") behave commercially
    # in SERPs; a single bare noun is usually informational.
    words = keyword.split()
    if len(words) >= 2:
        return "commercial", ""
    return "informational", ""
