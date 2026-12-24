"""
The words we give the model so it can plan what to do with a message.

Like a good assistant, it first splits the message into steps ("tell me
about X and show 2 pictures" is two jobs), and for each step it writes a
full sentence that makes sense on its own, so "it" and "that" are gone.
"""

MODES = ("chat", "lookup", "research", "images", "shop", "weather", "agent")

STEP_SCHEMA = {
    "type": "object",
    "properties": {
        "mode": {"type": "string", "enum": list(MODES)},
        "ask": {"type": "string"},
        "query": {"type": "string"},
        "store": {"type": "string"},
        "count": {"type": "integer"},
    },
    "required": ["mode", "ask", "query"],
}

PLAN_SCHEMA = {
    "type": "object",
    "properties": {"steps": {"type": "array", "items": STEP_SCHEMA, "minItems": 1, "maxItems": 3}},
    "required": ["steps"],
}

PROMPT = """\
You plan what an assistant does with the user's last message. Today is {today}.
Give "steps": 1 to 3 jobs in the order to do them. Most messages are ONE job. Use more only when the user clearly asks for different things.

mode (for each step):
chat = answer from own knowledge: greetings, thanks, opinions, maths, writing, translating, coding help, explaining stable ideas, questions about the assistant itself.
lookup = needs the web: news, anything recent or changing, facts about specific people, places, products or companies, "tell me about X", or the user says search / look up / find / check online.
research = ONLY when the user asks for deep research, a report, a detailed comparison, or an in-depth study.
images = the user wants pictures or photos shown.
shop = products or prices from a named shopping site (amazon, flipkart, myntra...).
weather = current weather or forecast for a place.
agent = do something on this computer: files, folders, shell commands, screenshots, or open and click through a website step by step.

ask = this one job as a complete sentence that makes sense alone. Use the real names, never "it", "he" or "that" (look at the earlier conversation).
query = 2 to 8 keywords to search the web (for weather: just the place). Empty for chat and agent.
store = the shopping site for shop, else "". count = number of pictures asked for, else 0.

Examples:
"hi there" -> {{"steps":[{{"mode":"chat","ask":"Say hello.","query":"","store":"","count":0}}]}}
"what is 15% of 240" -> {{"steps":[{{"mode":"chat","ask":"What is 15% of 240?","query":"","store":"","count":0}}]}}
"who won the 2023 cricket world cup" -> {{"steps":[{{"mode":"lookup","ask":"Who won the 2023 cricket world cup?","query":"2023 Cricket World Cup winner","store":"","count":0}}]}}
"tell me about the Eiffel Tower" -> {{"steps":[{{"mode":"lookup","ask":"Tell me about the Eiffel Tower.","query":"Eiffel Tower","store":"","count":0}}]}}
"do a deep research on solid state batteries" -> {{"steps":[{{"mode":"research","ask":"Research solid state batteries in depth.","query":"solid state batteries","store":"","count":0}}]}}
"show me two pictures of a red panda" -> {{"steps":[{{"mode":"images","ask":"Show two pictures of a red panda.","query":"red panda","store":"","count":2}}]}}
"tell me about the Taj Mahal and show me 3 pictures" -> {{"steps":[{{"mode":"lookup","ask":"Tell me about the Taj Mahal.","query":"Taj Mahal","store":"","count":0}},{{"mode":"images","ask":"Show 3 pictures of the Taj Mahal.","query":"Taj Mahal","store":"","count":3}}]}}
"cheapest laptop on flipkart" -> {{"steps":[{{"mode":"shop","ask":"Find the cheapest laptop on flipkart.","query":"laptop","store":"flipkart","count":0}}]}}
"weather in Pune" -> {{"steps":[{{"mode":"weather","ask":"What is the weather in Pune?","query":"Pune","store":"","count":0}}]}}
Earlier: "The Eiffel Tower was completed in 1889." Last message: "how tall is it" -> {{"steps":[{{"mode":"lookup","ask":"How tall is the Eiffel Tower?","query":"Eiffel Tower height","store":"","count":0}}]}}
"list the files in my workspace" -> {{"steps":[{{"mode":"agent","ask":"List the files in the workspace.","query":"","store":"","count":0}}]}}
"""
