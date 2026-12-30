<p align="center"><img src="docs/banner.png" alt="github-nx-notifications" width="100%"></p>

<p align="center"><a href="#english">🇬🇧 English</a> · <a href="#russian">🇷🇺 Русский</a></p>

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

<a id="contents"></a>

## 📖 Contents · Содержание

| 🇬🇧 English | 🇷🇺 Русский |
| --- | --- |
| [Build](#en-build) | [Сборка](#ru-build) |
| [Run](#en-run) | [Запуск](#ru-run) |
| [Settings](#en-settings) | [Настройки](#ru-settings) |
| [repo-check](#en-repo-check) | [repo-check](#ru-repo-check) |
| [Tests](#en-tests) | [Тесты](#ru-tests) |
| [License](#en-license) | [Лицензия](#ru-license) |

<a id="english"></a>
# ☁️ github-nx-notifications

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

<a id="en-build"></a>
## Build

With Podman:

```sh
podman build --format docker -t localhost/github-nx-notifications:0.1.2 .
```

With Docker:

```sh
docker build -t localhost/github-nx-notifications:0.1.2 .
```

- `--format docker` keeps the `HEALTHCHECK` instruction. The default format of Podman drops it.
- The tests of both services run during the build. If one fails, there is no image.

**Ready image.** You can skip the build. Every release is published to the GitHub Container Registry, no login needed:

```sh
podman pull ghcr.io/play4cake/github-nx-notifications:0.1.2
```

Then use `ghcr.io/play4cake/github-nx-notifications:0.1.2` instead of `localhost/github-nx-notifications:0.1.2` in the commands below. The tag `:latest` works too.

**Signed image.** Since 0.1.2 every published image has a signed build provenance attestation (SLSA). It proves that the
release workflow of this repository built the image from the tagged commit. Check it with GitHub CLI:

```sh
gh attestation verify oci://ghcr.io/play4cake/github-nx-notifications:0.1.2 \
  --repo play4cake/github-nx-notifications
```

<a id="en-run"></a>
## Run

The commands are for Podman. With Docker, write `docker` instead of `podman`.

**1. Folders.** The container runs as user 65534 (nobody) and needs write access to them:

```sh
mkdir -p data state
sudo chown 65534:65534 data state
```

With rootless Podman use `podman unshare chown 65534:65534 data state` instead of the second command.

**2. github-notify:** GitHub events to Telegram.

```sh
podman run -d --name github-notify -v ./data:/data:Z \
  -e GITHUB_TOKEN=... -e GITHUB_USER=<you> \
  -e TG_BOT_TOKEN=... -e TG_CHAT_ID=... \
  localhost/github-nx-notifications:0.1.2 run
```

<p align="center"><img src="docs/terminal-github.svg" alt="Animated terminal: send-test, start of github-notify, its log with the first pass, and the messages sent the next day" width="90%"><br><sub>github-notify: a test message, the start (old events are only remembered), messages of the next day. A still frame: <a href="docs/terminal-github.png">terminal-github.png</a>.</sub></p>

**3. github-exporter:** metrics for Prometheus on port 9887.

```sh
podman run -d --name github-exporter -p 127.0.0.1:9887:9887 \
  -e GITHUB_TOKEN=... -e GITHUB_USER=<you> -e STATUS_PORT=9887 \
  localhost/github-nx-notifications:0.1.2 exporter
```

<p align="center"><img src="docs/terminal-exporter.png" alt="Terminal: health and a part of the Prometheus metrics of github-exporter: CI, issues, PRs, release, stars, traffic, security alerts, Pull Shark" width="90%"><br><sub>github-exporter: a part of the metrics. Example data.</sub></p>

**4. nextcloud-notify:** Nextcloud activity to Telegram.

```sh
podman run -d --name nextcloud-notify -v ./state:/state:Z \
  -e NC_URL=http://nextcloud -e NC_PUBLIC_URL=https://cloud.example.com \
  -e NC_USER=... -e NC_APP_PASSWORD=... \
  -e TG_BOT_TOKEN=... -e TG_CHAT_ID=... -e UI_LANG=en \
  --health-cmd 'wget -q -O /dev/null http://127.0.0.1:8080/health' \
  --entrypoint python3 localhost/github-nx-notifications:0.1.2 \
  -I /app/nextcloud/notify.py
```

- `NC_APP_PASSWORD` is an app password: Nextcloud → Personal settings → Security.
- The healthcheck inside the image belongs to github-notify, so this service gets its own `--health-cmd`. Its `/health`
  answers 200 while the polls succeed.

<p align="center"><img src="docs/nextcloud-chat-en.png" alt="Telegram chat: three uploaded files with sizes, changed and deleted files in one silent message, and a virus alert with sound" width="70%"><br><sub>nextcloud-notify: one silent message for a batch of changes, a virus comes with sound. Example data.</sub></p>

**5. Check** that everything works:

```sh
podman ps
podman logs github-notify
curl -s http://127.0.0.1:9887/metrics | head
```

Start only the services you need, they don't depend on each other.

<a id="en-settings"></a>
## Settings

All settings of github-notify and github-exporter are in the
[README of github-notify](https://github.com/play4cake/github-notify#readme). Settings of nextcloud-notify:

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

Both notifiers can send through an optional alert gateway (`POST {TV_URL}/v1/send`). Without these variables the
messages go straight to the bot:

| Variable | Default | Meaning |
|---|---|---|
| `TV_URL`, `TV_TOKEN` | – | address of the gateway and the key |
| `TV_FALLBACK_AFTER` | `600` | after how many seconds without the gateway to send directly by the bot |

<a id="en-repo-check"></a>
## repo-check

This one runs on the host, not in the container. Install it and fill in two files:

```sh
sudo REPO_USER=<owner of the repositories> bash repo-check/install.sh
sudoedit /etc/p4c-repo-check/repos.conf
sudoedit /etc/p4c-repo-check/telegram.env
```

- `repos.conf`: the root folders, pairs of working and public copies, your own check commands.
- `telegram.env`: `TG_BOT_TOKEN=` and `TG_CHAT_ID=`.

Look at the summary without sending it, then run the service once:

```sh
p4c-repo-check --print
sudo systemctl start p4c-repo-check.service
```

<p align="center"><img src="docs/terminal-repo-check.png" alt="Terminal: p4c-repo-check --print lists five problems; the service sends the summary once and does not repeat an unchanged one" width="90%"><br><sub><code>--print</code>, then two runs of the service: the second one has nothing new to send.</sub></p>

- The timer runs the check every day at 10:00.
- It only reads: `git --no-optional-locks`, no `fetch`, `ProtectSystem=strict`. "Newer on GitHub" is counted against
  `origin/main` as of your last fetch.
- A message is sent only when the summary changes. When the problems are gone, you get one "all clean" message.
- The unit gets `telegram.env` through `LoadCredential`, so the token never appears on a command line.
- Instead of Telegram you can set `SEND_CMD`: any command that reads the message (Telegram HTML) from stdin.
- A failed send is repeated on the next run.

<p align="center"><img src="docs/repo-check-message.png" alt="Telegram message: repositories on workstation, 5 problems, one line for each" width="70%"><br><sub>The same summary in Telegram. Example repositories.</sub></p>

Remove it, together with its settings and state:

```sh
sudo bash repo-check/install.sh --uninstall
```

<a id="en-tests"></a>
## Tests

The tests need only Python 3, Bash, Git and curl. They use a fake GitHub, Nextcloud and Telegram, nothing is sent anywhere.
Run each command from the root of the repository.

github-notify and github-exporter:

```sh
cd src
python3 -m unittest discover -s tests -t .
```

nextcloud-notify:

```sh
python3 -m unittest discover -s tests_nx -t .
```

repo-check, on temporary repositories:

```sh
bash repo-check/tests/test-repo-check.sh repo-check/p4c-repo-check "$(mktemp -d)"
```

The same tests run in CI on every pull request.

<a id="en-license"></a>
## License

MIT, see [LICENSE](LICENSE).

<a id="russian"></a>
# ☁️ github-nx-notifications

Один образ для двух маленьких уведомителей в Telegram и ежедневная сверка локальных git-репо.

| Служба | Что делает | Запуск |
|---|---|---|
| **github-notify** | события ваших репо GitHub → карточки в Telegram (звёзды, форки, issues, PR, релизы, CI, алерты безопасности, подписчики), сводка за неделю | `run` (по умолчанию) |
| **github-exporter** | метрики тех же репо для Prometheus | `exporter` |
| **nextcloud-notify** | активность Nextcloud → Telegram: загрузки, изменения, удаления, вирусы (files_antivirus) | `--entrypoint python3 … -I /app/nextcloud/notify.py` |
| **repo-check** (на хосте, не в образе) | раз в день: незакоммиченное, лишние ветки, `main` впереди/позади `origin/main`, отставшие публичные копии | таймер systemd |

github-notify: код проекта [play4cake/github-notify](https://github.com/play4cake/github-notify) 1.4.1, все его
настройки описаны там. Только стандартная библиотека Python / Bash. Все тесты идут при сборке:
упал тест, значит, образа нет.

<p align="center"><img src="docs/architecture.png" alt="Как устроено: слева GitHub API, Nextcloud и локальные git-репо; один образ с github-exporter, github-notify и nextcloud-notify и repo-check на хосте; справа Prometheus, необязательный шлюз алертов и Telegram" width="100%"><br><sub>Схема (подписи на английском)</sub></p>

<p align="center"><img src="docs/github-chat-ru.png" alt="Чат Telegram: новый issue, влитый PR, упавший CI и алерт Dependabot, у каждого кнопка" width="70%"><br><sub>github-notify: новый issue, влитый PR, упавший CI, алерт Dependabot (<code>UI_LANG=ru</code>). Данные вымышленные.</sub></p>

<p align="center"><img src="docs/weekly-ru.png" alt="Сообщение «GitHub за неделю»: PR, issues, звёзды, комментарии, CI, вклад и итоги" width="70%"><br><sub>Сводка за неделю (по умолчанию в воскресенье в 12:00).</sub></p>

<a id="ru-build"></a>
## Сборка

В Podman:

```sh
podman build --format docker -t localhost/github-nx-notifications:0.1.2 .
```

В Docker:

```sh
docker build -t localhost/github-nx-notifications:0.1.2 .
```

- `--format docker` сохраняет инструкцию `HEALTHCHECK`. Формат Podman по умолчанию её отбрасывает.
- Тесты обеих служб идут прямо при сборке. Если хоть один упал, образа не будет.

**Готовый образ.** Собирать не обязательно. Каждый релиз публикуется в GitHub Container Registry, входить в реестр не нужно:

```sh
podman pull ghcr.io/play4cake/github-nx-notifications:0.1.2
```

Дальше в командах пишите `ghcr.io/play4cake/github-nx-notifications:0.1.2` вместо `localhost/github-nx-notifications:0.1.2`. Тег `:latest` тоже есть.

**Подпись образа.** С версии 0.1.2 у каждого опубликованного образа есть подписанная аттестация сборки (SLSA). Она
подтверждает, что образ собран процессом релиза этого репозитория из коммита с тегом. Проверка через GitHub CLI:

```sh
gh attestation verify oci://ghcr.io/play4cake/github-nx-notifications:0.1.2 \
  --repo play4cake/github-nx-notifications
```

<a id="ru-run"></a>
## Запуск

Команды даны для Podman. Для Docker пишите `docker` вместо `podman`.

**1. Папки.** Контейнер работает от пользователя 65534 (nobody), ему нужно право записи:

```sh
mkdir -p data state
sudo chown 65534:65534 data state
```

Если Podman запущен без root, вместо второй команды нужна `podman unshare chown 65534:65534 data state`.

**2. github-notify:** события GitHub в Telegram.

```sh
podman run -d --name github-notify -v ./data:/data:Z \
  -e GITHUB_TOKEN=... -e GITHUB_USER=<you> \
  -e TG_BOT_TOKEN=... -e TG_CHAT_ID=... \
  localhost/github-nx-notifications:0.1.2 run
```

<p align="center"><img src="docs/terminal-github.svg" alt="Анимированный терминал: send-test, запуск github-notify, журнал первого прохода и сообщения следующего дня" width="90%"><br><sub>github-notify: проверочное сообщение, запуск (старые события только запоминаются), сообщения следующего дня. Статичный кадр: <a href="docs/terminal-github.png">terminal-github.png</a>.</sub></p>

**3. github-exporter:** метрики для Prometheus на порту 9887.

```sh
podman run -d --name github-exporter -p 127.0.0.1:9887:9887 \
  -e GITHUB_TOKEN=... -e GITHUB_USER=<you> -e STATUS_PORT=9887 \
  localhost/github-nx-notifications:0.1.2 exporter
```

<p align="center"><img src="docs/terminal-exporter.png" alt="Терминал: health и часть метрик github-exporter: CI, issues, PR, релиз, звёзды, посещения, алерты безопасности, Pull Shark" width="90%"><br><sub>github-exporter: часть метрик. Данные вымышленные.</sub></p>

**4. nextcloud-notify:** активность Nextcloud в Telegram.

```sh
podman run -d --name nextcloud-notify -v ./state:/state:Z \
  -e NC_URL=http://nextcloud -e NC_PUBLIC_URL=https://cloud.example.com \
  -e NC_USER=... -e NC_APP_PASSWORD=... \
  -e TG_BOT_TOKEN=... -e TG_CHAT_ID=... -e UI_LANG=ru \
  --health-cmd 'wget -q -O /dev/null http://127.0.0.1:8080/health' \
  --entrypoint python3 localhost/github-nx-notifications:0.1.2 \
  -I /app/nextcloud/notify.py
```

- `NC_APP_PASSWORD` это пароль приложения: Nextcloud → Личные настройки → Безопасность.
- Healthcheck внутри образа относится к github-notify, поэтому этой службе задан свой `--health-cmd`. Её `/health`
  отвечает 200, пока опросы проходят.

<p align="center"><img src="docs/nextcloud-chat-ru.png" alt="Чат Telegram: три загруженных файла с размерами, изменённые и удалённые в одном тихом сообщении и вирус со звуком" width="70%"><br><sub>nextcloud-notify: пачка изменений одним тихим сообщением, вирус — со звуком. Данные вымышленные.</sub></p>

**5. Проверка,** что всё работает:

```sh
podman ps
podman logs github-notify
curl -s http://127.0.0.1:9887/metrics | head
```

Запускайте только нужные службы, друг от друга они не зависят.

<a id="ru-settings"></a>
## Настройки

Все настройки github-notify и github-exporter описаны в
[README проекта github-notify](https://github.com/play4cake/github-notify#readme). Настройки nextcloud-notify:

| Переменная | По умолчанию | Что значит |
|---|---|---|
| `NC_URL` | `http://nextcloud` | адрес Nextcloud, доступный из контейнера |
| `NC_HOST` | – | заголовок `Host`, если `NC_URL` нет в `trusted_domains` |
| `NC_PUBLIC_URL` | `https://cloud.example.com` | начало ссылок в сообщениях |
| `NC_USER`, `NC_APP_PASSWORD` | – | пользователь, чью ленту активности читать, и его пароль приложения |
| `TG_BOT_TOKEN`, `TG_CHAT_ID` | – | бот и чат Telegram |
| `UI_LANG` | `en` | язык сообщений: `en` или `ru` |
| `HOST_LABEL` | `nextcloud` | имя в подписи сообщения |
| `POLL_SEC`, `MAX_WAIT_SEC` | `30`, `300` | как часто опрашивать; сколько самое большее ждать, пока копится пачка |
| `STATE_DIR`, `HEALTH_PORT` | `/state`, `8080` | папка с позицией чтения; порт проверки здоровья |
| `DRY_RUN=1` | – | печатать сообщения, а не отправлять |

Оба уведомителя могут слать через необязательный шлюз алертов (`POST {TV_URL}/v1/send`). Без этих переменных
сообщения идут сразу ботом:

| Переменная | По умолчанию | Что значит |
|---|---|---|
| `TV_URL`, `TV_TOKEN` | – | адрес шлюза и ключ |
| `TV_FALLBACK_AFTER` | `600` | через сколько секунд без шлюза слать напрямую ботом |

<a id="ru-repo-check"></a>
## repo-check

Работает на самом хосте, не в контейнере. Установите и заполните два файла:

```sh
sudo REPO_USER=<владелец репозиториев> bash repo-check/install.sh
sudoedit /etc/p4c-repo-check/repos.conf
sudoedit /etc/p4c-repo-check/telegram.env
```

- `repos.conf`: корневые папки, пары рабочих и публичных копий, свои команды проверки.
- `telegram.env`: `TG_BOT_TOKEN=` и `TG_CHAT_ID=`.

Посмотрите сводку без отправки, потом запустите службу один раз:

```sh
p4c-repo-check --print
sudo systemctl start p4c-repo-check.service
```

<p align="center"><img src="docs/terminal-repo-check.png" alt="Терминал: p4c-repo-check --print показывает пять проблем; служба шлёт сводку один раз и не повторяет её без изменений" width="90%"><br><sub>repo-check: <code>--print</code> и два запуска службы — во второй раз слать нечего.</sub></p>

- Таймер запускает проверку каждый день в 10:00.
- Только чтение: `git --no-optional-locks`, без `fetch`, `ProtectSystem=strict`. «Новее на GitHub» считается по
  `origin/main` на момент вашего последнего fetch.
- Сообщение уходит, только когда сводка изменилась. Когда проблемы исчезли, придёт одно сообщение «all clean».
- Служба получает `telegram.env` через `LoadCredential`, поэтому токен не виден в командной строке.
- Вместо Telegram можно задать `SEND_CMD`: любую команду, которая читает сообщение (Telegram HTML) со stdin.
- Если отправить не вышло, попытка повторится при следующем запуске.

<p align="center"><img src="docs/repo-check-message.png" alt="Сообщение в Telegram: репозитории на workstation, 5 проблем, по строке на каждую" width="70%"><br><sub>Та же сводка в Telegram (сообщения repo-check на английском).</sub></p>

Удалить вместе с настройками и состоянием:

```sh
sudo bash repo-check/install.sh --uninstall
```

<a id="ru-tests"></a>
## Тесты

Нужны только Python 3, Bash, Git и curl. GitHub, Nextcloud и Telegram в тестах поддельные, наружу ничего не уходит.
Каждую команду запускайте из корня репозитория.

github-notify и github-exporter:

```sh
cd src
python3 -m unittest discover -s tests -t .
```

nextcloud-notify:

```sh
python3 -m unittest discover -s tests_nx -t .
```

repo-check, на временных репозиториях:

```sh
bash repo-check/tests/test-repo-check.sh repo-check/p4c-repo-check "$(mktemp -d)"
```

Те же тесты идут в CI на каждый pull request.

<a id="ru-license"></a>
## Лицензия

MIT, см. [LICENSE](LICENSE).
