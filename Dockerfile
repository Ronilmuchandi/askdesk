FROM python:3.11-slim
WORKDIR /app

# install CPU-only PyTorch first (much smaller)
COPY requirements.txt .
RUN pip install --no-cache-dir "$(grep '^torch==' requirements.txt)" --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt

# copy the app and run as a normal user
COPY . .
RUN useradd --create-home appuser && chown -R appuser /app
USER appuser

EXPOSE 8501
CMD ["streamlit", "run", "web.py", "--server.address=0.0.0.0", "--server.headless=true"]
