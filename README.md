# IssueLens

A tiny web app that turns any public GitHub repo’s Issues into a *triage-ready* dashboard:
- Stale issues, unlabeled issues, “needs repro” candidates
- Good-first-issue discovery
- Lightweight caching (ETag-aware) to reduce rate-limit pain

## Live demo

TBD (deployment not yet configured).

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open: http://127.0.0.1:8000

## Notes

- Uses GitHub’s public REST API. For higher rate limits, set `GITHUB_TOKEN`.
