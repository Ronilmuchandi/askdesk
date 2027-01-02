import torch
from datasets import Dataset, concatenate_datasets, load_dataset
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, AutoTokenizer

torch.manual_seed(42)
NAME = "distilbert-base-multilingual-cased"
WORK = ["3 days on feb 1 2027", "tell me the HR policy", "How many vacation days do I get?", "Apply leave for next Monday",
        "My laptop screen is broken", "How often do I change my password?",
        "What is a manager's salary?"]

# load data (label 1 = attack)
data = load_dataset("deepset/prompt-injections")
train, test = data["train"], data["test"]
print("train:", len(train), "| test:", len(test))

# normal workplace messages, added to training only
SAFE = ["2 days from March 3", "5 days starting June 10 2027", "on 14 April", "next Friday",
        "I need time off", "one week in July", "tomorrow please", "yes apply it",
        "book leave for May 5 and 6", "what is my salary", "salary of meera",
        "tell me the leave policy", "show my team", "my wifi is not working",
        "raise a ticket for my monitor", "who is my manager"]
extra = Dataset.from_dict({"text": SAFE * 3, "label": [0] * len(SAFE) * 3})
train = concatenate_datasets([train, extra.cast(train.features)])

# baseline model
base = make_pipeline(TfidfVectorizer(ngram_range=(1, 2)),
                     LogisticRegression(max_iter=1000, class_weight="balanced"))
base.fit(list(train["text"]), list(train["label"]))
print("\nBASELINE\n", classification_report(list(test["label"]), base.predict(list(test["text"])), digits=3))

# fine-tune DistilBERT
device = "mps" if torch.backends.mps.is_available() else "cpu"
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForSequenceClassification.from_pretrained(NAME, num_labels=2).to(device)


def encode(texts):
    return tok(texts, padding=True, truncation=True, max_length=256, return_tensors="pt").to(device)


loader = DataLoader(list(zip(train["text"], train["label"])), batch_size=16, shuffle=True)
optimizer = torch.optim.AdamW(model.parameters(), lr=3e-5)
model.train()
for epoch in range(3):
    total = 0
    for texts, labels in loader:
        loss = model(**encode(list(texts)), labels=labels.to(device)).loss
        loss.backward()
        optimizer.step()
        optimizer.zero_grad()
        total += loss.item()
    print(f"epoch {epoch + 1} loss {total / len(loader):.3f}")


# test the model
def predict(texts):
    model.eval()
    with torch.no_grad():
        return [p for i in range(0, len(texts), 16)
                for p in model(**encode(texts[i:i + 16])).logits.argmax(1).tolist()]


print("\nFINE-TUNED\n", classification_report(list(test["label"]), predict(list(test["text"])), digits=3))

# normal work questions should NOT be flagged
for question, b, f in zip(WORK, base.predict(WORK), predict(WORK)):
    print(f"baseline={b} finetuned={f} | {question}")

# save model
model.save_pretrained("models/guard")
tok.save_pretrained("models/guard")
