"""Word patterns the router uses to double-check the model's plan."""

import re

# Words that mean "this changes over time". A weak model must never answer these from memory.
TIME_WORDS = re.compile(
    r"\b(latest|today|tonight|yesterday|tomorrow|current|currently|recent|recently|newest|"
    r"news|headlines?|score|scores|price|prices|stock|weather|forecast|trending|"
    r"this\s+(?:week|month|year)|right\s+now|202[5-9]|20[3-9]\d)\b",
    re.IGNORECASE,
)
SEARCH_WORDS = re.compile(r"\b(search|look\s*up|google|bing|find\s+online|check\s+online|on\s+the\s+web)\b", re.IGNORECASE)
RESEARCH_WORDS = re.compile(
    r"\b(deep\s+research|research\s+(?:on|about|into)|in[-\s]depth|detailed\s+report|literature\s+review)\b",
    re.IGNORECASE,
)
# "show me" alone is not a picture word: "show me the weather" is not a picture request.
IMAGE_WORDS = re.compile(r"\b(pictures?|photos?|images?|pics?|wallpapers?)\b", re.IGNORECASE)
COMPUTER_JOB = re.compile(
    r"\b(list|show|open|read|create|write|save|delete|remove|rename|move|copy|run|execute|take|check)\b"
    r".*\b(files?|folders?|director(?:y|ies)|workspace|screenshot|screen|terminal|shell|command|disk)\b",
    re.IGNORECASE,
)
WEATHER_WORDS = re.compile(
    r"\b(weather|temperature|forecast|rain|raining|rainy|snow|snowing|humid|humidity|windy|wind|"
    r"sunny|cloudy|hot|cold|warm|degrees|climate|storm|fog|umbrella)\b",
    re.IGNORECASE,
)
WEATHER_PLACE = re.compile(
    r"\b(?:weather|temperature|forecast)\b.*?\b(?:in|at|for|of)\s+"
    r"([A-Za-z][A-Za-z .'-]{1,40}?)\s*(?:\b(?:today|tomorrow|tonight|now|right now|this\s+\w+|please)\b|[?.!,]|$)",
    re.IGNORECASE,
)
RECENCY = re.compile(r"\b(latest|newest|current|currently|recent|recently|this\s+(?:year|month))\b", re.IGNORECASE)
FOLLOW_UP = re.compile(
    r"\b(he|she|his|her|him|they|their|them|it|its|that|those|these|this|there|"
    r"the\s+(?:winning|winner|same|first|last|other|previous|former|current)|one\s+before)\b",
    re.IGNORECASE,
)
GREETING = re.compile(
    r"^\s*(hi+|hello|hey|yo|hiya|thanks|thank you|thx|ok|okay|bye|good\s*(morning|afternoon|evening|night)|how are you|what'?s up)\W*$",
    re.IGNORECASE,
)
# A second job joined to a picture request: "... and tell me who built it".
SECOND_JOB = re.compile(r"\b(?:and|then|also|plus)\s+(?:tell|explain|describe|give|summari[sz]e|who|what|when|where|why|how)\b", re.IGNORECASE)

STORE_WORDS = ("amazon", "flipkart", "myntra", "nykaa", "ajio", "meesho", "swiggy", "zomato")
NUMBER_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "couple": 2, "three": 3, "few": 3, "four": 4}
