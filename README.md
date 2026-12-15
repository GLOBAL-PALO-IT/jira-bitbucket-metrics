# Jira & Bitbucket Metrics Skill

A standalone GitHub Copilot skill (`.github/skills/jira-gen-e2-metrics/`) that measures Gen-e2 (AI-SDLC) adoption and delivery metrics from **Jira Cloud** (REST API) and **Bitbucket Cloud** (optional commit and story-file checks), as Markdown, JSON or a Singtel-themed HTML dashboard ([sample](.github/skills/jira-gen-e2-metrics/references/sample-report.html)).

All operations are strictly **read-only**—nothing is written to Jira or Bitbucket.

## Repository Contents

```text
.github/
  skills/
    jira-gen-e2-metrics/
      SKILL.md                  # Skill instructions & workflow
      references/               # Metric definitions, Bitbucket checks, sample report
      scripts/                  # Python 3.9+ scripts (stdlib only) and unit tests
.env.example                    # Template for local environment variables
.gitignore                      # Ignores .env* and generated reports
```

## Prerequisites

- **Python 3.9+** (standard library only; no `pip install`, no CLI to install)
- A git-ignored `.env` file with:
  - `ATLASSIAN_URL`, `ATLASSIAN_EMAIL`, `JIRA_TOKEN`: Jira Cloud site, account email and API token (classic, scoped, or a service account's)
  - `BITBUCKET_TOKEN` (optional): scoped Atlassian API token for the Bitbucket checks

## Quick Start

1. Copy the template and restrict its file permissions:
   ```bash
   cp .env.example .env
   chmod 600 .env
   ```
2. Edit `.env` locally and set `ATLASSIAN_URL`, `ATLASSIAN_EMAIL`, `JIRA_TOKEN` and optionally `BITBUCKET_TOKEN` (plus optional defaults like `ATLASSIAN_PROJECT` or `BITBUCKET_WORKSPACE`). Values in `.env` override variables exported in your shell.
3. Test the tokens and project access (never prints secret values):
   ```bash
   python3 .github/skills/jira-gen-e2-metrics/scripts/gen_e2_metrics.py doctor --project "MKT, Operations"
   ```
4. Generate a report (or ask Copilot to run the `jira-gen-e2-metrics` skill). Projects can be keys or names, as many as you like:
   ```bash
   python3 .github/skills/jira-gen-e2-metrics/scripts/gen_e2_metrics.py report \
     --project MKT,OPS \
     --month 2026-10 \
     --format html \
     --out docs/metrics/gen-e2-metrics-2026-10.html
   ```

Tickets that only got the `AISDLC` label after work had started (e.g. old tickets relabelled) count as "other" by default; see `--late-label`.

## Creating `JIRA_TOKEN` and `BITBUCKET_TOKEN`

Both tokens are created in your Atlassian account at **https://id.atlassian.com/manage-profile/security/api-tokens**.

- **`JIRA_TOKEN`**:
  - A classic API token, or a **scoped API token** (app Jira, `read:jira-work` + `read:jira-user`) for read-only access.
  - **Service accounts** (admin.atlassian.com > Directory > Service accounts): set `ATLASSIAN_EMAIL` to the account's `...@serviceaccount.atlassian.com` address and give it Browse Projects on each project. Scoped and service-account tokens are sent through `api.atlassian.com` automatically.
- **`BITBUCKET_TOKEN`**:
  - Choose **Create API token with scopes** -> app **Bitbucket**.
  - Grant **read-only** scopes only:
    - `read:repository:bitbucket` (required)
    - `read:workspace:bitbucket` (optional — enables automatic workspace discovery; omit it and set `BITBUCKET_WORKSPACE=<workspace>` in `.env` if you want even narrower access)
  - A standard Jira API token will **not** work for Bitbucket Cloud.

## How to Secure `JIRA_TOKEN` and `BITBUCKET_TOKEN`

Treat both tokens like passwords—anyone with them can read every Jira issue or Bitbucket repository your account can access.

1. **Apply least privilege (read-only scopes only)**
   - Never grant write, delete, admin, or account-management scopes. This skill only reads Jira issues/changelogs and Bitbucket commit diffs.
   - For Bitbucket, limit scopes strictly to `read:repository:bitbucket` (and optionally `read:workspace:bitbucket`, or omit it and configure `BITBUCKET_WORKSPACE` manually).

2. **Never commit tokens to Git**
   - Keep tokens only in a local `.env` file or your shell/CI secret store.
   - `.gitignore` already excludes `.env` and `.env.*` (only `.env.example` with empty placeholders is tracked).
   - Before pushing, double-check `git status` and `git diff --staged` to ensure no secrets are staged.

3. **Lock down local file permissions**
   - Restrict `.env` so only your OS user account can read or write it:
     ```bash
     chmod 600 .env
     ```
   - Avoid storing `.env` in cloud-synced folders (iCloud, Dropbox, OneDrive, Google Drive).

4. **Never paste tokens into AI chat, terminal logs, tickets, or screenshots**
   - Always edit `.env` directly in your editor or terminal rather than sending token values in chat messages.
   - Do not run `cat .env` or `echo $JIRA_TOKEN` / `echo $BITBUCKET_TOKEN` in shared terminals or recorded sessions.
   - The `doctor` subcommand only reports `"set"` or `"missing"` and never outputs token values.

5. **Set an expiration date and rotate regularly**
   - When creating tokens in Atlassian Security settings, set an explicit expiry date (e.g., 30–90 days) instead of an indefinite lifetime.
   - Rotate tokens periodically and **revoke them immediately** at `id.atlassian.com` -> Security -> API tokens if a machine is lost, a `.env` file is accidentally exposed, or you leave the project.

6. **Use dedicated tokens per purpose**
   - Keep `JIRA_TOKEN` and `BITBUCKET_TOKEN` separate from tokens used by other scripts or services so you can audit and revoke one without breaking other tools.

7. **Use a secret manager in CI/CD or shared environments**
   - Do not place `.env` files on shared build agents or VMs. Inject `JIRA_TOKEN` and `BITBUCKET_TOKEN` at runtime using encrypted secrets (e.g., GitHub Actions Secrets, HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, or macOS Keychain / 1Password CLI).

8. **Enable secret scanning and push protection**
   - Keep GitHub Secret Scanning and Push Protection enabled on any repository that uses this skill so accidental commits of Atlassian API tokens are blocked automatically.

## Running Unit Tests

All tests use mocked Jira, changelog and Bitbucket clients and make no network calls:

```bash
python3 -m unittest discover -s .github/skills/jira-gen-e2-metrics/scripts -p "test_*.py"
```
