---
name: jira-gen-e2-metrics
description: "Measure Gen-e2 (AI-SDLC) adoption and delivery metrics from Jira Cloud with the Jira REST API, comparing epics and stories labelled AISDLC against the rest: (1) completion and lead time of stories created in the period (% Done / in Review, creation to Review and to Done, age of unfinished stories), (2) average cycle time from In Progress to Review and to Done, (13) epics with active stories in the period, gen-e2 vs not, (14) % of stories created with gen-e2, (15) time from epic creation to first story in To Do, (16) rate of BRD rework (edits to the epic description and attachments), and optional Bitbucket checks: whether each story's commits update its gen-e2 story file and task list, plus optional code metrics. Output as Markdown, JSON or a Singtel-themed HTML dashboard with charts. Works across many projects (keys or names) and with personal or service-account tokens. Use when asked for gen-e2, AISDLC, or AI-SDLC metrics, lead or cycle time, epic or story adoption counts, BRD rework, commits or pull requests per ticket, whether engineers follow gen-e2, or a monthly Jira delivery report or dashboard."
argument-hint: "Jira project keys or names (asked for if missing), optional month (YYYY-MM) or date range, metric numbers, output format (md/html/json)"
---

# Jira Gen-e2 Metrics

Computes six delivery metrics for a period, split into two cohorts:

- **gen-e2**: issues with the Jira label `AISDLC`, set on both the Epic and its Stories.
- **other**: issues without that label.

`scripts/gen_e2_metrics.py` (Python 3.9+, standard library only) reads everything through the **Jira Cloud
REST API** with an API token. No CLI to install. Nothing is written to Jira or Bitbucket.

- Issue lists, counts, projects and workflow statuses: `POST /rest/api/3/search/jql`, `/project/search`, `/project/{key}/statuses`.
- Change history: `POST /rest/api/3/changelog/bulkfetch` (up to 1000 issues per call), falling back to `GET /issue/{key}/changelog` and saying so under **Notes**. History is not filtered by field ID, because history from Jira's importers has none.
- **Classic API tokens** go to the site URL. **Scoped API tokens** and **service accounts** (`…@serviceaccount.atlassian.com`) only work through `api.atlassian.com/ex/jira/<cloudId>`: a service account goes there directly; any other account switches there automatically after a 401. The cloud ID is looked up from the site (or set `ATLASSIAN_CLOUD_ID`).
- `.env` values override variables already exported in the shell, so a stale token in `~/.zshrc` can't shadow a new one; `doctor` lists any it overrode.

| History | Issues | Fields read | Used by |
|---|---|---|---|
| Story | Stories created in the period, stories active in the period, stories done in the period, stories created before the period ended and updated since it began (Review candidates), and child stories of epics created in the period | `status` | 1, 2, 13, 15 |
| Epic (BRD/PRD) | Epics created in the period | `description`, `attachment` | 16 |

There is no fixed limit on the number of projects; every search is scoped with `project in (...)`.

| # | Metric |
|---|---|
| 1 | Stories created in the period: % Done and % Done or in Review, average time from creation to Review and to Done, and the age and status of stories not yet Done or in Review |
| 2 | Average time from In Progress to Review, and to Done (cycle time) |
| 13 | Epics with active stories in the period, gen-e2 vs not (by the epic's label) |
| 14 | % of stories created in the period with gen-e2 |
| 15 | Time between epic creation and first story in To Do |
| 16 | Rate of BRD rework (epic `description` and `Attachment` edits) |

Exact definitions are in [references/metrics.md](references/metrics.md). Read it before
explaining or interpreting the numbers. [references/sample-report.md](references/sample-report.md) and
[references/sample-report.html](references/sample-report.html) show the Markdown and HTML formats, generated from synthetic data.
For the optional code metrics (`--code`), read [references/code-metrics.md](references/code-metrics.md) before running or explaining them.
For the Bitbucket checks, read [references/bitbucket-checks.md](references/bitbucket-checks.md).

`S` below is `scripts/gen_e2_metrics.py` in this skill folder.

## Phase 1: Test the tokens first

**Always run this before anything else**, so the user learns straight away if Jira or Bitbucket can't be reached:

```bash
python3 S doctor --project <keys or names, if the user already gave them>
```

The output is JSON and never contains secrets. Variables come from the nearest `.env` up to the repo root
(or `--env-file`), then the environment. Report the result to the user in one or two lines, then:

1. **`jira.ready: false`**: stop and fix this first; no metric runs without Jira.
   - `missing ...`: ask the user to add the missing lines to a git-ignored `.env` in the repo root (`.env*` is in `.gitignore`):

     ```bash
     ATLASSIAN_URL=https://<site>.atlassian.net   # any page URL from the site also works
     ATLASSIAN_EMAIL=<account email>               # a service account's is ...@serviceaccount.atlassian.com
     JIRA_TOKEN=<API token>
     ```

     Tokens: https://id.atlassian.com/manage-profile/security/api-tokens (classic, or "with scopes" > Jira with `read:jira-work` and `read:jira-user`). Service-account tokens come from admin.atlassian.com > Directory > Service accounts. Never ask the user to paste a token into chat; the VS Code agent doesn't load `~/.zshrc`, `.env` is what it reads.
   - `HTTP 401`: the email and token don't match, the token is expired or revoked, or it belongs to another account. Check `env_overridden_by_file` and typos in the email. Ask the user to open `<site>/rest/api/3/myself` in their browser to confirm which email the site knows them by.
2. **`jira.warning`** (account sees no projects): a service account needs Browse Projects on each project (via a project role or group); a scoped token needs the read scopes above.
3. **`projects.ready: false`**: the error lists close matches; confirm the right ones with the user.
4. **`bitbucket.ready: false`** (token missing or rejected): **ask the user whether they want the Bitbucket metrics** (commits per ticket and gen-e2 story-file / task-list updates).
   - **Yes**: show the `bitbucket.hint` (a token *with scopes* for Bitbucket: `read:repository:bitbucket`, optionally `read:workspace:bitbucket`; the Jira token won't work), wait for them to add `BITBUCKET_TOKEN` to `.env`, and run `doctor` again.
   - **No**: pass `--no-bitbucket` to `report` and carry on.
   - `bitbucket.ready: true` needs no question: the checks run by default.

Never print, echo or commit token values.

## Phase 2: Ask which projects to check

Never assume a project, and never search the whole site without the user saying so.

- The user can give **any number of projects, by key or by name** (`GEM, KAN` or `"Gen-e2 Metrics Sample, My Software Team"`), comma-separated or with `--project` repeated. Names are matched case-insensitively against the projects the account can see.
- If they named projects, confirm the resolved keys from `doctor` back to them. Otherwise ask; offer `ATLASSIAN_PROJECT` as the default if set.
- If they don't know, list projects ranked by recent `AISDLC` use (`--days` to change the 180-day window) and offer the top ones:

  ```bash
  python3 S projects
  ```

Pass the confirmed projects as `--project` to every later command. `statuses` and `report` refuse to run without `--project` or `ATLASSIAN_PROJECT`.

**Bitbucket workspace** (only when Bitbucket is on). The script finds each ticket's commits by matching ticket keys in commit messages. Don't ask for repositories:
- If `doctor` shows `BITBUCKET_WORKSPACE` or `BITBUCKET_REPOS` set, or `repository_discovery: true`, ask nothing.
- Otherwise ask once for the Bitbucket **workspace** (from `bitbucket.org/<workspace>/`), pass it as `--bb-workspace`, and suggest adding `BITBUCKET_WORKSPACE=<workspace>` to `.env`.
- Use `--bb-repo` / `BITBUCKET_REPOS` only if the user wants to limit the search; `python3 S bb-repos` lists candidates.

## Phase 3: Match the workflow statuses

Metrics 1, 2, 13 and 15 depend on status names, which differ between projects. Discover them; don't guess:

```bash
python3 S statuses --project GEM,KAN
```

The output lists the Story and Epic statuses with their Jira status category (`new` = To Do,
`indeterminate` = In Progress, `done` = Done), read from the full workflow over REST. It also includes a
`suggested` mapping and the reason for it.

Review the suggestion yourself before using it:

- **In Progress** (`--in-progress-status`, metric 2): every story status in the In Progress category. Work starts the first time a story enters any of them, so include review and test statuses too.
- **Review** (`--review-status`, metric 1's In Review count and the Review tables of metrics 1 and 2): the In Progress-category story status or statuses that mean the work is in review, for example `In Review`, `Code Review`, `QA` or `Testing`. If none match, the Review tables are skipped, no story counts as In Review, and Notes says so.
- **To Do** (`--todo-status`, metric 15): the status or statuses where a story is committed and ready to be worked on. Examples are `To Do`, `Selected for Development` and `Ready`. Leave out pre-commitment statuses such as Backlog, Draft or Triage, even though they are also in the To Do category.

Show the user a short table (concept, matched statuses, reason) and confirm it, or adjust it with
them. Then pass the confirmed names explicitly in Phase 5. If you run `report` without these
flags, it matches automatically using the same rules and records the result under **Notes**.

## Phase 4: Confirm the other inputs

Use defaults for anything the user did not specify, and state which defaults you used:

| Input | Flag | Default |
|---|---|---|
| Period | `--month YYYY-MM` or `--from YYYY-MM-DD --to YYYY-MM-DD` | last calendar month |
| Gen-e2 label | `--label` | `AISDLC` |
| Late-labelled issues (label added after the issue's first In Progress, e.g. an old ticket relabelled) | `--late-label other\|exclude\|count` | `other`: counted in the other cohort. Mention this when the user asks how relabelled tickets are treated; they're always listed in Notes. |
| Output | `--format md\|html\|json` | `md`. Offer `html` when the user wants something to share or present: a self-contained Singtel-themed dashboard with charts (no external files or scripts). |
| Metrics | `--metrics 1,2,13,14,15,16` | all |
| Issue type names | `--story-type`, `--epic-type` | `Story`, `Epic` |
| Bitbucket checks: commits updating the story file and task list | `--bitbucket` / `--no-bitbucket` (`--bb-repo`, `--bb-workspace`, `--bb-source`, `--stories-dir`) | **on** when `BITBUCKET_TOKEN` is set and works; `--no-bitbucket` if the user declined them in Phase 1. |
| Code metrics (Bitbucket) | `--code` | off. Offer it when the user asks about commits, pull requests or repositories, or wants code-side cycle time. It needs Bitbucket connected to Jira; no repository list or extra token. |

## Phase 5: Run the report

```bash
python3 S report --project GEM,KAN --month 2026-11 \
  --todo-status "To Do" --in-progress-status "In Progress" --in-progress-status "In Review" \
  --review-status "In Review" \
  --out docs/metrics/gen-e2-metrics-2026-11.md

# same inputs, as an HTML dashboard
python3 S report ...same flags... --format html --out docs/metrics/gen-e2-metrics-2026-11.html
```

- Save to `docs/metrics/gen-e2-metrics-<period>.md` (or `.html`) unless the user names another path, or print to stdout if they only want the numbers.
- Use `--format json` for data that feeds a dashboard or spreadsheet.
- If Notes say story-file changes are waiting for review, open the review file named there, decide each item as its instructions say (task progress yes/no, tasks ticked, one-line reason; skip items you can't judge), add the decisions to the decisions file, and rerun the same command. Don't change the parser's results by hand. See [references/bitbucket-checks.md](references/bitbucket-checks.md).
- With `--out`, the raw data behind the report is also written as JSON next to it (`<out>.raw.json`; `--raw PATH` to choose the path, or to write it without `--out`). It holds every search with the issue keys or count it returned and the metrics that used it, a snapshot of each issue's fields, the status / description / attachment / label history used (descriptions as lengths only, never their text), and, with `--code` / `--bitbucket`, every linked commit with its checks. Use it to answer "which stories were counted?" and to audit a number.
- Progress messages go to stderr. Change history is fetched in bulk, so a run makes only a handful of calls; run one metric at a time with `--metrics` to test.
- With `--code`, the report makes two extra calls per Done story with linked code and lists the repositories it found.
- If a search fails or returns odd results, re-run with `--debug` to see each REST call.

## Phase 6: Report back

Summarize the headline numbers for each metric (gen-e2 vs other) in a short table, link
the saved report and its raw-data file, and call out:

- The projects checked (from Phase 2), the status mapping used (from Phase 3), and whether Bitbucket ran.
- Any **Notes** in the report (skipped metrics, late-labelled issues, errors).
- Small samples: an average over fewer than about 5 issues is not meaningful.
- Metric 1 completion (% Done, % Done or in Review) and the stories not yet Done or in Review: how many, how old, and which statuses they sit in. Status is as of the report run, so a recent period always looks less complete.
- Excluded issues: stories never In Progress (metric 2) and epics with no story in To Do yet (metric 15).

## Troubleshooting

| Symptom | Fix |
|---|---|
| `jira.error: HTTP 401` | Email and token don't match, or the token expired. Check the email for typos and `env_overridden_by_file`; confirm the account at `<site>/rest/api/3/myself` in a browser. Scoped and service-account tokens are retried via `api.atlassian.com` automatically. |
| Works with `curl` but not the script | A different value is exported in the shell. `.env` now wins; `doctor` lists overridden names under `env_overridden_by_file`. |
| `this account can't see any Jira project` / `jira.warning` | Credentials treated as anonymous, or the account (often a service account) lacks Browse Projects. |
| `project(s) not found` | The message lists close matches by key or name; run `projects`. |
| Code metrics: "no Done story has linked commits" | Bitbucket isn't connected to this Jira site, or commits, branches and PR titles don't mention ticket keys. A Jira admin connects the workspace; see [references/code-metrics.md](references/code-metrics.md). |
| `Bitbucket needs BITBUCKET_TOKEN` / `bitbucket.ready: false` | Ask whether the user wants Bitbucket metrics (Phase 1). If yes: an API token *with scopes* for Bitbucket in `BITBUCKET_TOKEN`; the Jira token won't work. `BITBUCKET_EMAIL` overrides the email if it differs from Jira's. |
| `the token can't list workspaces` | Set `BITBUCKET_WORKSPACE=<workspace>` in `.env` (or pass `--bb-workspace`), or add `read:workspace` to the token. `doctor` lists the token's scopes. |
| Bitbucket: "no commits found for the tickets" | Commit messages don't mention ticket keys, or the wrong repositories were scanned. Check with `bb-repos` and `--bb-repo`. |
| Code metrics need review times or lines changed | Not in Jira's development information. They need Bitbucket's own API and a token with Bitbucket scopes (not yet supported by the script). |
| JQL error on `statusCategoryChangedDate` (Jira Server/Data Center) | This skill targets Jira Cloud. |
| Imported or migrated issues show empty tables | Status changes are read from each issue's history rather than JQL `CHANGED … DURING`, which doesn't see imported history, so this should not happen. |
| Old tickets relabelled `AISDLC` inflate gen-e2 | They're detected from label history and counted as other by default (`--late-label`); see Notes for the list. |
| JQL error on `parent in` | Old company-managed project: replace `parent` with `"Epic Link"` in `children_of` in the script. |
| Metric 13 is 0 for both cohorts | No story was in an In Progress or Review status in the period: check the In Progress statuses with `statuses` and pass `--in-progress-status`. |
| Metric 2 has many `excluded never in progress` | Stories skip In Progress (To Do straight to Done), or an In Progress status is missing from `--in-progress-status`. |
| `no project selected` | Ask the user for projects (Phase 2) and pass `--project`. |
| `Bulk history fetch unavailable` in Notes | Results are still correct, but slower. Re-run with `--debug` to see the bulk request and the error. |
| `HTTP 403` on a project | The account can't browse it; a service account needs a project role or group. |

## Tests

```bash
python3 -m unittest discover -s .github/skills/jira-gen-e2-metrics/scripts -p "test_*.py"
```

The tests use fake Jira, changelog and Bitbucket clients. They make no network calls.
