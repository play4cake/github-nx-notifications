#!/usr/bin/env bash
# ==============================================================================
# EN: repo-check/install.sh - install p4c-repo-check (as root).
#     sudo REPO_USER=<repo owner> bash install.sh   install/update (default owner: SUDO_USER)
#     sudo bash install.sh                          the same; /etc/p4c-repo-check/repos.conf is not overwritten
#                                                   (if it differs, repos.conf.new is put next to it)
#     sudo bash install.sh --uninstall              remove (the state in /var/lib/p4c-repo-check too)
#   Telegram: put TG_BOT_TOKEN= and TG_CHAT_ID= into /etc/p4c-repo-check/telegram.env (root:root 600);
#   a template is created on the first install.
# RU: repo-check/install.sh - установка p4c-repo-check (от root).
#     sudo REPO_USER=<владелец репо> bash install.sh  установить/обновить (владелец по умолчанию: SUDO_USER)
#     sudo bash install.sh                            то же; /etc/p4c-repo-check/repos.conf не перезаписывается
#                                                     (если он отличается, рядом кладётся repos.conf.new)
#     sudo bash install.sh --uninstall                удалить (и состояние в /var/lib/p4c-repo-check)
#   Telegram: впишите TG_BOT_TOKEN= и TG_CHAT_ID= в /etc/p4c-repo-check/telegram.env (root:root 600);
#   заготовка создаётся при первой установке.
# ==============================================================================
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 1; }

if [[ "${1:-}" == --uninstall ]]; then
  systemctl disable --now p4c-repo-check.timer 2>/dev/null || true
  rm -f /etc/systemd/system/p4c-repo-check.service /etc/systemd/system/p4c-repo-check.timer /usr/local/sbin/p4c-repo-check
  rm -rf /etc/p4c-repo-check /var/lib/p4c-repo-check
  systemctl daemon-reload
  echo "removed"; exit 0
fi

command -v git >/dev/null || { echo "git is required" >&2; exit 1; }
command -v curl >/dev/null || echo "WARNING: no curl - messages cannot be sent to Telegram"
U="${REPO_USER:-${SUDO_USER:-}}"
[[ -n "$U" && "$U" != root ]] || { echo "name the repo owner: sudo REPO_USER=<name> bash install.sh" >&2; exit 1; }
id "$U" >/dev/null 2>&1 || { echo "no user $U" >&2; exit 1; }
# EN: the directory with the repos (INFRA in the config) must be mounted before the run
# RU: каталог с репо (INFRA в настройках) должен быть подключён до запуска

install -m 755 -o root -g root "$HERE/p4c-repo-check" /usr/local/sbin/p4c-repo-check
install -d -m 755 /etc/p4c-repo-check
if [[ ! -f /etc/p4c-repo-check/repos.conf ]]; then
  install -m 644 "$HERE/repos.conf" /etc/p4c-repo-check/repos.conf
elif ! cmp -s "$HERE/repos.conf" /etc/p4c-repo-check/repos.conf; then
  install -m 644 "$HERE/repos.conf" /etc/p4c-repo-check/repos.conf.new
  echo "NOTE: /etc/p4c-repo-check/repos.conf differs from the repo - the new one is next to it: repos.conf.new"
fi
if [[ ! -f /etc/p4c-repo-check/telegram.env ]]; then
  install -m 600 -o root -g root /dev/null /etc/p4c-repo-check/telegram.env
  printf 'TG_BOT_TOKEN=\nTG_CHAT_ID=\n' > /etc/p4c-repo-check/telegram.env
  echo "NOTE: fill in /etc/p4c-repo-check/telegram.env (TG_BOT_TOKEN, TG_CHAT_ID)"
fi
sed -e "s/^User=.*/User=$U/" -e "s/^Group=.*/Group=$(id -gn "$U")/" "$HERE/p4c-repo-check.service" \
  > /etc/systemd/system/p4c-repo-check.service
chmod 644 /etc/systemd/system/p4c-repo-check.service
install -m 644 "$HERE/p4c-repo-check.timer" /etc/systemd/system/
systemd-analyze verify /etc/systemd/system/p4c-repo-check.service /etc/systemd/system/p4c-repo-check.timer 2>&1 \
  | grep -v -e '^$' -e 'snap' || true
systemctl daemon-reload
systemctl enable --now p4c-repo-check.timer
echo "done: $(systemctl list-timers p4c-repo-check.timer --no-legend | awk '{print $1, $2, $3}')"
echo "check without sending: p4c-repo-check --print ; run now: systemctl start p4c-repo-check.service"
