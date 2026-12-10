FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install .
RUN useradd -m sentinel && mkdir -p /app/data && chown sentinel /app/data
USER sentinel
EXPOSE 8501
CMD ["streamlit", "run", "src/sentinel/ui/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
