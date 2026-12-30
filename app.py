from dotenv import load_dotenv
from google import genai

# load key
load_dotenv()
client = genai.Client()

# execute model
response = client.interactions.create(
    model="gemini-3.8-flash",
    input="Say hello to AskDesk in one line",
)
print(response.output_text)
