# Personal Job Agent

A local-first assistant for finding data analyst and business analyst jobs, ranking them against your resume, and producing a daily apply list.

This first version is intentionally conservative:

- Credentials stay in environment variables or a local `.env` file that is not committed.
- The agent produces a ranked report of jobs to apply to.
- Auto-apply is gated behind a manual approval workflow. Fully unattended job applications can violate job-board rules and can submit wrong information under your name, so this project starts with "recommend and prepare" instead of blind submission.

## Quick Start

1. Copy the config template:

   ```powershell
   Copy-Item config.example.json config.json
   ```

2. Add your resume text:

   ```powershell
   New-Item -ItemType Directory -Force data
   notepad data\resume.txt
   ```

3. Run the agent:

   ```powershell
   python -m job_agent run --config config.json
   ```

4. Open the generated report in `reports/`.

## What You Can Configure

Edit `config.json`:

- `candidate`: your name, location, target titles, skills, and job preferences.
- `search`: keywords, locations, remote preference, max results, and provider.
- `matching`: must-have skills and negative keywords.
- `automation`: desired run time, currently `09:00`.

## Providers

The default provider is `real`, which combines public no-login job APIs for live listings. Current built-in options:

- `real` - combines the public providers below
- `himalayas` - remote jobs from the Himalayas public Jobs API
- `arbeitnow` - Europe/remote jobs from the Arbeitnow public API
- `indeed` - Indeed listings through HasData's Indeed Listing API, requires `HASDATA_API_KEY`
- `naukri` - Naukri-sourced listings through TheirStack source-domain filtering, requires `THEIRSTACK_API_KEY`
- `theirstack` - broad TheirStack job search, requires `THEIRSTACK_API_KEY`
- `sample` - local demo data for testing without internet
- `http_json` - generic adapter for an approved paid/free job-search API

For live job data, use a compliant API or approved browser automation provider. The project includes a generic HTTP JSON provider you can adapt for services that return job listings as JSON. Indeed does not provide a simple public consumer API for arbitrary scraping, so we should plug in a source you are allowed to use, such as a paid job-search API, a partner feed, or a browser workflow that you personally approve and supervise.

## Indeed and Naukri

Indeed's current official partner APIs are aimed at job posting, employer/candidate sync, and labor-market data rather than open job-search extraction. For job-search results, this project supports HasData's Indeed Listing API. Add your key to a local `.env` file:

```powershell
Copy-Item .env.example .env
notepad .env
```

Then either set `"provider": "indeed"` in `config.json`, or set `hasdata_indeed_provider.enabled` to `true` while using `"provider": "real"`.

For Naukri, this project supports TheirStack with `url_domain_or=["naukri.com"]`. Add `THEIRSTACK_API_KEY` to `.env`, then set `"provider": "naukri"` in `config.json`.

## Scheduling Daily at 9 AM

After `config.json` is set up:

```powershell
python -m job_agent schedule-windows --config config.json
```

This prints PowerShell commands. Run them in PowerShell to create a daily Windows scheduled task.

## Files

- `job_agent/cli.py` - command-line entry point
- `job_agent/config.py` - config loading and validation
- `job_agent/matching.py` - resume/job scoring
- `job_agent/providers.py` - job sources
- `job_agent/reporting.py` - Markdown/CSV reports
- `data/resume.example.txt` - resume text example
- `config.example.json` - starter config
