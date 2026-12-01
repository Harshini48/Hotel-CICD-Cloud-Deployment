FROM python:3.10-slim AS builder

WORKDIR /build
COPY app/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    XDG_RUNTIME_DIR=/run/gunicorn

WORKDIR /srv/hotel
RUN groupadd --system web \
    && useradd --system --gid web --home-dir /srv/hotel --shell /usr/sbin/nologin web \
    && install -d --owner=web --group=web --mode=0700 /run/gunicorn

COPY --from=builder /install /usr/local
COPY --chown=web:web app/ ./app/
COPY database/init.sql ./database/init.sql

USER web
EXPOSE 5000

CMD ["gunicorn", "--bind", "0.0.0.0:5000", "app.app:app"]
