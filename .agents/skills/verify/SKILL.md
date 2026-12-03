---
name: verify
description: Use before pushing a branch or opening a PR in the OotD wiki - which check proves which change (the build is the run) and the flows to walk through on the built site.
---

# Verify a change in the wiki

This repo is content: running it means building it with `build.sh` from `klima-kar/rpg-site` (cloned
next to this repo as `../rpg-site`; the Quartz code lives there, change it there), so a check here proves
the notes, the theme, the config and `battle.html`.

| Command                               | Proves                                                              | When                                                       |
| ------------------------------------- | ------------------------------------------------------------------- | ---------------------------------------------------------- |
| `rpg-tools wiki check-links`          | no broken wikilinks, alias collisions or duplicate note names       | every change to `content/`                                 |
| `rpg-tools wiki update-indexes`       | the section indexes list every note (a second run changes nothing)  | notes added, moved or removed                              |
| `../rpg-site/build.sh . --check-only` | types and formatting of the theme and config (the PR check)         | theme, `quartz.config.ts`, `quartz.layout.ts`, `site.json` |
| `../rpg-site/build.sh .`              | the whole site builds into `public/` (the PR check and the deploy)  | before every push                                          |
| platform-ci guards (AGENTS.md)        | agent files, gate files, comments, docs budget (the PR guards step) | before every PR                                            |

Before pushing a branch or opening a PR (nothing is pushed to `master`): the rows that apply are green, and the flows your change
touches pass. A PR says how it was checked; when nothing could be run, write `brak (<powód>)`.

## Feature map: flows on the built site

`../rpg-site/build.sh . -- --serve` (http://localhost:8080) for the flows that need a browser.

1. **Build** - `../rpg-site/build.sh .` ends without errors and `public/index.html` exists.
2. **Links and indexes** - `rpg-tools wiki check-links` reports nothing; after `rpg-tools wiki update-indexes`,
   `git status` shows only the notes you meant to change.
3. **Session note** - after `rpg-tools wiki import-session N` (skill `import-session`) the note is in
   `content/01-Sessions/` with `draft: true`, so the site does not show it yet (do not remove the flag by
   hand). After `finalize-session-recap` the flag is gone and its images are in
   `content/assets/sessions/NNN/`; on the served site the page opens, the images load, the Metadane list
   shows the session's files and its links lead to existing pages.
4. **New or moved note** - it is listed in its section's index page and found by the site search.
5. **Theme or layout change** - the home page, one folder page and one session page look right in light
   and dark mode, at desktop and phone width.
6. **`battle.html`** - the deploy copies it verbatim to the site root (`extra-files` in `platform.yml`; it
   is not built by Quartz): after the build, `cp battle.html public/` and open `/battle.html` on the served site.
7. **Public repo** - `git diff --staged` holds no DM-only notes, spoilers or private data (they stay
   outside this repo).

## When a check fails

Fix the cause: never push past a failing build or a broken link. If the site code itself is broken, report it in
`klima-kar/rpg-site`; three failed rounds of fixes: stop and ask the GM.
