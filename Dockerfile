# EN: One image for github-notify (notifier + exporter) and nextcloud-notify.
#   Build:
#     podman build --format docker -t localhost/github-nx-notifications:<version> .
#   --format docker keeps the HEALTHCHECK instruction (OCI images drop it).
#   The tests of both services run during the build: a failing test means no image.
#   Run:
#     github-notify:    the default command `run`, or `exporter`
#     nextcloud-notify: --entrypoint python3 ... -I /app/nextcloud/notify.py
# RU: Один образ для github-notify (уведомления и экспортёр) и nextcloud-notify.
#   Сборка:
#     podman build --format docker -t localhost/github-nx-notifications:<версия> .
#   --format docker сохраняет инструкцию HEALTHCHECK (в образах OCI она теряется).
#   Тесты обеих служб идут во время сборки: упавший тест означает, что образа не будет.
#   Запуск:
#     github-notify:    команда по умолчанию `run` или `exporter`
#     nextcloud-notify: --entrypoint python3 ... -I /app/nextcloud/notify.py
FROM docker.io/library/python:3.15-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TZ=UTC

WORKDIR /app
COPY src/github_notify ./github_notify
COPY src/nextcloud ./nextcloud
COPY src/tests ./tests
COPY tests_nx ./tests_nx
COPY VERSION ./
RUN python -m unittest discover -q -s tests -t . \
 && python -m unittest discover -q -s tests_nx -t . \
 && rm -rf tests tests_nx \
 && mkdir /data /state && chown 65534:65534 /data /state

LABEL org.opencontainers.image.title="github-nx-notifications" \
      org.opencontainers.image.description="github-notify and nextcloud-notify: Telegram notifiers for GitHub and Nextcloud in one image" \
      org.opencontainers.image.source="https://github.com/play4cake/github-nx-notifications" \
      org.opencontainers.image.licenses="MIT"

# EN: 65534 = nobody. It writes only to /data (github-notify) or /state (nextcloud-notify), both volumes.
# RU: 65534 = nobody. Пишет только в /data (github-notify) или /state (nextcloud-notify), это тома.
USER 65534:65534
EXPOSE 8080/tcp
VOLUME ["/data", "/state"]
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s --retries=3 \
    CMD ["python", "-m", "github_notify", "healthcheck"]
ENTRYPOINT ["python", "-m", "github_notify"]
CMD ["run"]
