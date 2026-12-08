# Runs PilotProof as one ordinary web server, e.g. on a Hugging Face Space (Docker) or any container host.
# No keys needed: without GEMINI_API_KEY / GROQ_API_KEY the app replays data/cache and falls back to rules.
FROM python:3.12-slim

RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /home/user/app

COPY --chown=user requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

COPY --chown=user . .

# Hosts like Render pass the port in $PORT; 7860 otherwise.
EXPOSE 7860
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860}"]
