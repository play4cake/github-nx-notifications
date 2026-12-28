# Changelog

## 0.1.0

- One image for github-notify 1.4.0 (notifier + exporter, the code of
  [play4cake/github-notify](https://github.com/play4cake/github-notify)) and nextcloud-notify; the tests of both run
  during the build.
- nextcloud-notify: uploads, changes, deletions and viruses (files_antivirus) from the Nextcloud activity stream,
  batched into one message; messages in English or Russian (`UI_LANG`); optional alert gateway (`TV_URL`, `TV_TOKEN`,
  `TV_FALLBACK_AFTER`).
- repo-check 0.1.0: daily read-only check of local git repositories (uncommitted changes, extra branches, ahead/behind
  `origin/main`, lagging published copies, import checks). A message goes to Telegram (token from a systemd
  credential) or to `SEND_CMD`, only when the summary changes.
