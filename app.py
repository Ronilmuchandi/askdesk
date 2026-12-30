from dotenv import load_dotenv
from google import genai
from google.genai import errors

# load key and rules
load_dotenv()
client = genai.Client(http_options={"timeout": 30000})
RULES = open("prompts/system.txt").read()
MODELS = ["gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.8-flash"]

# chat memory
history = []


def ask(question):
    message = {"role": "user", "parts": [{"text": question}]}
    for model in MODELS:
        try:
            response = client.models.generate_content(
                model=model,
                contents=history + [message],
                config={"system_instruction": RULES},
            )
            history.extend([message, {"role": "model", "parts": [{"text": response.text}]}])
            return response.text
        except errors.APIError as e:
            print(f"{model} failed ({e.code}), trying next one")
    return "All models are busy. Try again in a bit."


# execute model
while True:
    q = input("You: ")
    if q == "exit":
        break
    print("AskDesk:", ask(q))
