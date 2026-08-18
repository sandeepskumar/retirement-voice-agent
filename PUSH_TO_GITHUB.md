# Pushing this to GitHub

The repo is initialised with one commit. Secrets are scrubbed and `.env` is gitignored.

## Before you push

**Revoke the leaked Anthropic key.** The original n8n export contained a live
`sk-ant-api03-edvZ...` key in plaintext. Go to
[console.anthropic.com](https://console.anthropic.com) → API Keys → revoke it, and
issue a new one for your `.env`. Do the same for the FRED key at
[fredaccount.stlouisfed.org](https://fredaccount.stlouisfed.org/apikeys) if you want to
be thorough — it's lower risk but it was in the same file.

## Push

```bash
cd retirement-voice-agent

# With the GitHub CLI:
gh repo create retirement-voice-agent --public --source=. --push

# Or manually, after creating an empty repo on github.com:
git remote add origin https://github.com/YOUR_USERNAME/retirement-voice-agent.git
git branch -M main
git push -u origin main
```

## After pushing

1. Turn on **secret scanning** and **push protection**: repo → Settings → Code security.
   Free on public repos; would have caught the original key.
2. Add repo topics: `voice-ai`, `retell-ai`, `fastapi`, `monte-carlo`, `n8n`.
3. Set the About description to something like: *"Voice-based retirement planning agent
   — Retell AI + FastAPI + Monte Carlo. Prototyped in n8n, rewritten in Python."*
4. Consider pinning it on your profile. `docs/MIGRATION.md` is the file worth reading;
   link to it directly from your resume or portfolio site.

## A note on the n8n export

`n8n/retirement-forecast.original.json` is kept deliberately, with keys redacted. It's
evidence of the prototype-then-productionise arc, which is a better story than only
showing the finished service. If you'd rather not show the prototype, delete that
directory and the corresponding README section.
