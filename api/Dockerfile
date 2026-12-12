# CrossPrice API. Built by docker-compose (service "api"); build context is the project root.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt
# The assistant first, so a change in the rest of the API (main.py, db.py, ...) does not retrain the model.
COPY api/__init__.py api/__init__.py
COPY api/assistant ./api/assistant
# the assistant reads phone names with the same rules as Silver
COPY transform/cleaning.py ./transform/cleaning.py
# train the assistant model from scratch (fixed seed = same model every build; ~15 min since v3.19)
RUN python -m api.assistant.train > /tmp/assistant_train.log && tail -12 /tmp/assistant_train.log
COPY api/*.py ./api/
EXPOSE 8000
USER nobody
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
