FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend backend
COPY ai_engine ai_engine
COPY frontend/dist frontend/dist
RUN mkdir runtime && chown -R 65532:65532 runtime
USER 65532:65532
ENV AMIRA_MODE=demo
EXPOSE 8765
CMD ["python","-m","uvicorn","backend.app:app","--host","0.0.0.0","--port","8765","--workers","1","--no-access-log"]
