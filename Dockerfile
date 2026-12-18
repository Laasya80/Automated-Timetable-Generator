FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN useradd --create-home appuser && chown -R appuser:appuser /app
USER appuser
EXPOSE 5000
CMD ["sh", "-c", "flask --app app init-db && exec waitress-serve --host=0.0.0.0 --port=${PORT:-5000} --call app:create_app"]
