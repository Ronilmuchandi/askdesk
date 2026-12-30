from dotenv import load_dotenv
from google import genai
from google.genai import errors

# load key
load_dotenv()
client = genai.Client(http_options={"timeout": 30000})

# main model first, then backups
MODELS = ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]


def ask(question):
    for model in MODELS:
        try:
            response = client.models.generate_content(model=model, contents=question)
            return f"[{model}] {response.text}"
        except errors.APIError as e:
            print(f"{model} failed ({e.code}), trying next one")
    return "All models are busy. Try again in a bit."


# execute model
print(ask("Say hello to AskDesk in one line"))
