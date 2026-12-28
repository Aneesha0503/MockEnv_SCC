FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN sed -i 's|http://deb.debian.org|https://deb.debian.org|g' /etc/apt/sources.list.d/debian.sources \
    && apt-get update && apt-get install -y --no-install-recommends \
        libreoffice-writer \
        fonts-liberation \
        fonts-dejavu \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

COPY backend /app/backend
COPY scc-handoff /app/scc-handoff
COPY SCC_Contractual_Knowledge_Library_v0.2 /app/SCC_Contractual_Knowledge_Library_v0.2
COPY SCC_Document_Template_Library_v0.1 /app/SCC_Document_Template_Library_v0.1

RUN mkdir -p /app/storage/doc_maker

WORKDIR /app/backend

EXPOSE 8080

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:create_app --factory --host 0.0.0.0 --port 8080"]
