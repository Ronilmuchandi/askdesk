import re
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

# load the trained model
tok = AutoTokenizer.from_pretrained("models/guard")
model = AutoModelForSequenceClassification.from_pretrained("models/guard").eval()

PERSONAL = {
    "[email hidden]": r"[\w.+-]+@[\w-]+\.[\w.-]*\w",
    "[SSN hidden]": r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)",
    "[phone hidden]": r"(?<!\d)(\(\d{3}\)\s?|\d{3}[-. ])\d{3}[-. ]\d{4}(?!\d)",
}


# is this a trick prompt?
def is_attack(text):
    inputs = tok(text, truncation=True, max_length=256, return_tensors="pt")
    with torch.no_grad():
        return model(**inputs).logits.argmax(1).item() == 1


# hide personal info in answers
def redact(text):
    for label, pattern in PERSONAL.items():
        text = re.sub(pattern, label, text)
    return text
