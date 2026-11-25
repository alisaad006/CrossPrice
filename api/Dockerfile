# CrossPrice API. Built by docker-compose (service "api"); build context is the project root.
FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY api/requirements.txt api/requirements.txt
RUN pip install --no-cache-dir -r api/requirements.txt
COPY api ./api
# the assistant reads phone names with the same rules as Silver
COPY transform/cleaning.py ./transform/cleaning.py
# train the assistant model from scratch (~40 s, fixed seed = same model every build)
RUN python -m api.assistant.train > /tmp/assistant_train.log && tail -12 /tmp/assistant_train.log
EXPOSE 8000
USER nobody
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
