# Changelog

## Unreleased

- README: a table of contents for both languages; documentation only.
- README: banner, detailed diagram, message examples in English and Russian, terminals (one animated) and one row of badges; `tools/render-images.sh` renders the PNG. No code changes.
- README: the Russian part now has the same sections as the English one (build, run, settings, repo-check, tests); notes moved out of the code blocks.

## 0.1.2

- Published images carry a signed build provenance attestation; the README shows how to check it.
- github-notify: invisible characters are removed from texts with a translate table (same result).

## 0.1.1

- github-notify 1.4.1: `docker stop` ends the notifier and the exporter in about a second with exit code 0, even
  while a request is waiting for an answer; `weekly-preview` prints one line instead of a traceback when GitHub
  does not answer, and leaves out only the line of a failed search.
- nextcloud-notify stops on SIGTERM and SIGINT at once (before, PID 1 of the container ignored SIGTERM and got
  SIGKILL after the stop timeout). A batch that was not sent comes after the start.
- A test of the stop of nextcloud-notify (in the pause between polls and during a hanging request).
- Release images in the GitHub Container Registry: `ghcr.io/play4cake/github-nx-notifications:<version>` and
  `:latest` (workflow `image.yml`; the tests run inside the build, the layers are checked for secrets).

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
