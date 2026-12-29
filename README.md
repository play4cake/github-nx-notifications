<p align="center"><img src="docs/banner.png" alt="github-nx-notifications" width="100%"></p>

<p align="center">
  <a href="https://github.com/play4cake/github-nx-notifications/releases"><img src="https://img.shields.io/github/v/release/play4cake/github-nx-notifications?style=flat-square&amp;color=7cc4ff&amp;labelColor=231b4a" alt="Release"></a>
  <a href="https://github.com/play4cake/github-nx-notifications/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/play4cake/github-nx-notifications/ci.yml?branch=main&amp;label=CI&amp;style=flat-square&amp;labelColor=231b4a" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/play4cake/github-nx-notifications?style=flat-square&amp;color=a99be0&amp;labelColor=231b4a" alt="License: MIT"></a>
  <img src="docs/badges/github.svg" alt="GitHub events">
  <img src="docs/badges/nextcloud.svg" alt="Nextcloud activity">
  <img src="docs/badges/telegram.svg" alt="Telegram messages">
  <img src="docs/badges/prometheus.svg" alt="Prometheus metrics">
  <a href="https://github.com/play4cake/github-nx-notifications/pkgs/container/github-nx-notifications"><img src="docs/badges/container-image.svg" alt="Container image: Docker, Podman"></a>
</p>

# github-nx-notifications

<p align="center"><a href="#english">🇬🇧 English</a> · <a href="#russian">🇷🇺 Русский</a></p>

<a id="english"></a>
## English

One container image for two small Telegram notifiers, plus a daily check of local git repositories.

| Service | What it does | Runs as |
|---|---|---|
| **github-notify** | GitHub events of your repositories → Telegram cards (stars, forks, issues, PRs, releases, CI, security alerts, followers), weekly summary | `run` (default command) |
| **github-exporter** | Prometheus metrics of the same repositories | `exporter` |
| **nextcloud-notify** | Nextcloud activity → Telegram: uploads, changes, deletions, viruses found by files_antivirus | `--entrypoint python3 … -I /app/nextcloud/notify.py` |
| **repo-check** (host, not in the image) | daily: uncommitted changes, extra branches, `main` ahead/behind `origin/main`, published copies lagging behind | systemd timer |

github-notify is the code of [play4cake/github-notify](https://github.com/play4cake/github-notify) 1.4.1; its README
lists every setting. Everything is Python / Bash standard library only. All tests run during the build: a failing
test means no image.

<p align="center"><img src="docs/architecture.png" alt="How it works: GitHub API, Nextcloud and local git repositories on the left; one image with github-exporter, github-notify and nextcloud-notify, and repo-check on the host; Prometheus, the optional alert gateway and Telegram on the right" width="100%"></p>

<p align="center"><img src="docs/github-chat-en.png" alt="Telegram chat: a new issue, a merged PR, a failed CI run and a Dependabot alert, each with a button" width="70%"><br><sub>github-notify: a new issue, a merged PR, a failed CI run, a Dependabot alert. Example data.</sub></p>

<p align="center"><img src="docs/weekly-en.png" alt="Telegram message «GitHub this week»: PRs, issues, stars, comments, CI, contributions and totals" width="70%"><br><sub>The weekly summary (Sunday 12:00 by default).</sub></p>

### Build

```sh
podman build --format docker -t localhost/github-nx-notifications:0.1.2 .
# or
docker build -t localhost/github-nx-notifications:0.1.2 .
```

`--format docker` keeps the `HEALTHCHECK` instruction (podman's default OCI format drops it).

**Ready image.** Each release is also published to the GitHub Container Registry:
`ghcr.io/play4cake/github-nx-notifications:<version>` (and `:latest`). No login is needed. To skip the build, pull it
(`podman pull ghcr.io/play4cake/github-nx-notifications:0.1.2` or `docker pull …`) and use that name instead of
`localhost/github-nx-notifications:0.1.2` in the commands below.

**Signed image.** Since 0.1.2 every published image carries a signed build provenance attestation (SLSA): it proves that the image was built by this repository's release workflow from the tagged commit. To check it, run `gh attestation verify oci://ghcr.io/play4cake/github-nx-notifications:0.1.2 --repo play4cake/github-nx-notifications` (GitHub CLI; the image digest is checked against the attestation).

### Run

```sh
# GitHub events -> Telegram
podman run -d --name github-notify -v ./data:/data:Z \
  -e GITHUB_TOKEN=... -e GITHUB_USER=<you> -e TG_BOT_TOKEN=... -e TG_CHAT_ID=... \
  localhost/github-nx-notifications:0.1.2 run

# metrics for Prometheus on :9887
podman run -d --name github-exporter -p 127.0.0.1:9887:9887 \
  -e GITHUB_TOKEN=... -e GITHUB_USER=<you> -e STATUS_PORT=9887 \
  localhost/github-nx-notifications:0.1.2 exporter

# Nextcloud activity -> Telegram (app password of a Nextcloud user)
podman run -d --name nextcloud-notify -v ./state:/state:Z \
  -e NC_URL=http://nextcloud -e NC_PUBLIC_URL=https://cloud.example.com -e NC_USER=... -e NC_APP_PASSWORD=... \
  -e TG_BOT_TOKEN=... -e TG_CHAT_ID=... -e UI_LANG=en \
  --health-cmd 'wget -q -O /dev/null http://127.0.0.1:8080/health' \
  --entrypoint python3 localhost/github-nx-notifications:0.1.2 -I /app/nextcloud/notify.py
```

The image's own healthcheck belongs to github-notify, so nextcloud-notify gets `--health-cmd` (its `/health` answers
200 while polls succeed).

<p align="center"><img src="docs/terminal-github.svg" alt="Animated terminal: send-test, start of github-notify, its log with the first pass, and the messages sent the next day" width="90%"><br><sub>github-notify: a test message, the start (old events are only remembered), messages of the next day. A still frame: <a href="docs/terminal-github.png">terminal-github.png</a>.</sub></p>

<p align="center"><img src="docs/terminal-exporter.png" alt="Terminal: health and a part of the Prometheus metrics of github-exporter: CI, issues, PRs, release, stars, traffic, security alerts, Pull Shark" width="90%"><br><sub>github-exporter: a part of the metrics. Example data.</sub></p>

nextcloud-notify settings (environment):

| Variable | Default | Meaning |
|---|---|---|
| `NC_URL` | `http://nextcloud` | where the container reaches Nextcloud |
| `NC_HOST` | – | `Host` header, if `NC_URL` is not in `trusted_domains` |
| `NC_PUBLIC_URL` | `https://cloud.example.com` | base of the links in messages |
| `NC_USER`, `NC_APP_PASSWORD` | – | the user whose activity stream is read, and its app password |
| `TG_BOT_TOKEN`, `TG_CHAT_ID` | – | Telegram bot and chat |
| `UI_LANG` | `en` | message language: `en` or `ru` |
| `HOST_LABEL` | `nextcloud` | name in the message footer |
| `POLL_SEC`, `MAX_WAIT_SEC` | `30`, `300` | poll interval; the longest a growing batch waits before it is sent |
| `STATE_DIR`, `HEALTH_PORT` | `/state`, `8080` | cursor file; health endpoint |
| `DRY_RUN=1` | – | print messages instead of sending |

<p align="center"><img src="docs/nextcloud-chat-en.png" alt="Telegram chat: three uploaded files with sizes, changed and deleted files in one silent message, and a virus alert with sound" width="70%"><br><sub>nextcloud-notify: one silent message for a batch of changes, a virus comes with sound. Example data.</sub></p>

Optional alert gateway for both notifiers: `TV_URL`, `TV_TOKEN`, `TV_FALLBACK_AFTER` (seconds before falling back to
the bot directly, default 600). Messages go to `POST {TV_URL}/v1/send`; without these variables they go straight to
the bot.

### repo-check

```sh
sudo REPO_USER=<owner of the repositories> bash repo-check/install.sh
sudoedit /etc/p4c-repo-check/repos.conf        # roots, pair|work|public copies, check|name|command import checks
sudoedit /etc/p4c-repo-check/telegram.env      # TG_BOT_TOKEN=, TG_CHAT_ID=
p4c-repo-check --print                          # summary only, sends nothing
systemctl start p4c-repo-check.service          # run now; the timer runs it daily at 10:00
```

- Read-only: `git --no-optional-locks`, no `fetch`, `ProtectSystem=strict`. "Newer on GitHub" is counted against
  `origin/main` as of your last fetch.
- A message is sent only when the summary changes, and one "all clean" message after problems are gone.
- Sending: Telegram Bot API with `TG_BOT_TOKEN` / `TG_CHAT_ID` (the unit passes `telegram.env` via `LoadCredential`,
  the token never appears on a command line), or `SEND_CMD` — any command that reads the message (Telegram HTML)
  from stdin. A failed send is retried on the next run.
- Remove: `sudo bash repo-check/install.sh --uninstall`.

<p align="center"><img src="docs/terminal-repo-check.png" alt="Terminal: p4c-repo-check --print lists five problems; the service sends the summary once and does not repeat an unchanged one" width="90%"><br><sub><code>--print</code>, then two runs of the service: the second one has nothing new to send.</sub></p>

<p align="center"><img src="docs/repo-check-message.png" alt="Telegram message: repositories on workstation, 5 problems, one line for each" width="70%"><br><sub>The same summary in Telegram. Example repositories.</sub></p>

### Tests

```sh
cd src && python3 -m unittest discover -s tests -t .
python3 -m unittest discover -s tests_nx -t .
bash repo-check/tests/test-repo-check.sh repo-check/p4c-repo-check "$(mktemp -d)"
```

<a id="russian"></a>
## Русский

Один образ для двух маленьких уведомителей в Telegram и ежедневная сверка локальных git-репо.

| Служба | Что делает | Запуск |
|---|---|---|
| **github-notify** | события ваших репо GitHub → карточки в Telegram (звёзды, форки, issues, PR, релизы, CI, алерты безопасности, подписчики), сводка за неделю | `run` (по умолчанию) |
| **github-exporter** | метрики тех же репо для Prometheus | `exporter` |
| **nextcloud-notify** | активность Nextcloud → Telegram: загрузки, изменения, удаления, вирусы (files_antivirus) | `--entrypoint python3 … -I /app/nextcloud/notify.py` |
| **repo-check** (на хосте, не в образе) | раз в день: незакоммиченное, лишние ветки, `main` впереди/позади `origin/main`, отставшие публичные копии | таймер systemd |

github-notify — это код [play4cake/github-notify](https://github.com/play4cake/github-notify) 1.4.1, все его настройки
описаны там. Только стандартная библиотека Python / Bash. Все тесты идут при сборке: упал тест — образа нет.

<p align="center"><img src="docs/architecture.png" alt="Как устроено: слева GitHub API, Nextcloud и локальные git-репо; один образ с github-exporter, github-notify и nextcloud-notify и repo-check на хосте; справа Prometheus, необязательный шлюз алертов и Telegram" width="100%"><br><sub>Схема (подписи на английском)</sub></p>

<p align="center"><img src="docs/github-chat-ru.png" alt="Чат Telegram: новый issue, влитый PR, упавший CI и алерт Dependabot, у каждого кнопка" width="70%"><br><sub>github-notify: новый issue, влитый PR, упавший CI, алерт Dependabot (<code>UI_LANG=ru</code>). Данные вымышленные.</sub></p>

<p align="center"><img src="docs/weekly-ru.png" alt="Сообщение «GitHub за неделю»: PR, issues, звёзды, комментарии, CI, вклад и итоги" width="70%"><br><sub>Сводка за неделю (по умолчанию в воскресенье в 12:00).</sub></p>

<p align="center"><img src="docs/nextcloud-chat-ru.png" alt="Чат Telegram: три загруженных файла с размерами, изменённые и удалённые в одном тихом сообщении и вирус со звуком" width="70%"><br><sub>nextcloud-notify: пачка изменений одним тихим сообщением, вирус — со звуком. Данные вымышленные.</sub></p>

- **Готовый образ:** каждый релиз публикуется в GitHub Container Registry —
  `ghcr.io/play4cake/github-nx-notifications:<версия>` (и `:latest`), входить в реестр не нужно. Чтобы не собирать,
  скачайте его (`podman pull ghcr.io/play4cake/github-nx-notifications:0.1.2`) и подставьте это имя в команды запуска.
- **Подпись образа.** Начиная с 0.1.2 у каждого опубликованного образа есть подписанная аттестация происхождения сборки (SLSA): она подтверждает, что образ собран процессом релиза этого репозитория из коммита с тегом. Проверка: `gh attestation verify oci://ghcr.io/play4cake/github-nx-notifications:0.1.2 --repo play4cake/github-nx-notifications` (GitHub CLI; дайджест образа сверяется с аттестацией).
- **Сборка и запуск** — команды в разделе English. У образа свой healthcheck от github-notify, поэтому для
  nextcloud-notify указан `--health-cmd` (его `/health` отвечает 200, пока опросы проходят).
- **nextcloud-notify:** язык сообщений — `UI_LANG=ru` (по умолчанию `en`), остальные переменные — в таблице выше.
- **Необязательный шлюз алертов** для обоих уведомителей: `TV_URL`, `TV_TOKEN`, `TV_FALLBACK_AFTER` (через сколько
  секунд слать напрямую ботом, по умолчанию 600). Без них сообщения идут напрямую ботом.
- **repo-check:** `sudo REPO_USER=<владелец репо> bash repo-check/install.sh`, затем заполнить
  `/etc/p4c-repo-check/repos.conf` и `/etc/p4c-repo-check/telegram.env` (`TG_BOT_TOKEN=`, `TG_CHAT_ID=`).
  `p4c-repo-check --print` — только сводка, без отправки; таймер запускает проверку раз в день в 10:00.
  Только чтение (`git --no-optional-locks`, без `fetch`). Сообщение уходит, лишь когда сводка изменилась.
  Вместо Telegram можно задать `SEND_CMD` — команду, которая читает сообщение со stdin. Не отправилось — повтор
  при следующем запуске.

<p align="center"><img src="docs/terminal-github.svg" alt="Анимированный терминал: send-test, запуск github-notify, журнал первого прохода и сообщения следующего дня" width="90%"><br><sub>github-notify: проверочное сообщение, запуск (старые события только запоминаются), сообщения следующего дня. Статичный кадр: <a href="docs/terminal-github.png">terminal-github.png</a>.</sub></p>

<p align="center"><img src="docs/terminal-exporter.png" alt="Терминал: health и часть метрик github-exporter: CI, issues, PR, релиз, звёзды, посещения, алерты безопасности, Pull Shark" width="90%"><br><sub>github-exporter: часть метрик. Данные вымышленные.</sub></p>

<p align="center"><img src="docs/terminal-repo-check.png" alt="Терминал: p4c-repo-check --print показывает пять проблем; служба шлёт сводку один раз и не повторяет её без изменений" width="90%"><br><sub>repo-check: <code>--print</code> и два запуска службы — во второй раз слать нечего.</sub></p>

<p align="center"><img src="docs/repo-check-message.png" alt="Сообщение в Telegram: репозитории на workstation, 5 проблем, по строке на каждую" width="70%"><br><sub>Та же сводка в Telegram (сообщения repo-check на английском).</sub></p>

## License

MIT
