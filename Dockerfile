FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN SECRET_KEY=build DATABASE_URL=postgres://x:x@localhost/x python manage.py collectstatic --noinput
RUN useradd --no-create-home app
USER app
EXPOSE 4565
CMD ["python", "serve.py"]
