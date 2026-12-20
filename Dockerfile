FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && useradd --create-home appuser \
    && mkdir -p /data/chroma \
    && chown -R appuser:appuser /data
COPY --chown=appuser:appuser deskpilot deskpilot
COPY --chown=appuser:appuser policies policies
COPY --chown=appuser:appuser static static
COPY --chown=appuser:appuser scripts/evaluate.py scripts/evaluate.py
COPY --chown=appuser:appuser tests/__init__.py tests/cases.py tests/
USER appuser
EXPOSE 8000
CMD ["uvicorn", "deskpilot.api:app", "--host", "0.0.0.0", "--port", "8000"]
