# Pushing to devops-labs

This working copy is already a clone of `https://github.com/Jpbaldorado/devops-labs.git`, with two new commits on `main` ahead of the remote.

## Push

```bash
cd "J:\Claude CoWork\devops-labs"
git log --oneline -3     # confirm the two new commits
git push origin main
```

Git will prompt for credentials. Use a **personal access token** as the password, not your account password — GitHub stopped accepting passwords over HTTPS. Create one at Settings → Developer settings → Personal access tokens → Fine-grained tokens, with `Contents: Read and write` on this repo.

If you'd rather not retype it every push:

```bash
git config --global credential.helper manager
```

## Before you push — sanity checks

```bash
git status --short          # should be empty
git ls-files | grep -i env  # should only show *.env.example
```

Never commit `netbox-lab/deploy/.env` or `netbox-lab/python/.env`. Both are gitignored, but check anyway — secrets in git history are painful to remove.

## After you push

Actions tab → **netbox-lab CI** runs on any change under `netbox-lab/`. It lints Python and YAML, compiles the Jinja2 templates, runs the unit tests, and validates the compose file.

## Working from here

```bash
git switch -c phase-1-netbox-seed
# ...work...
git add -A && git commit -m "Seed racks and device types from lab.yml"
git push -u origin phase-1-netbox-seed
```

Open a PR against `main`, let CI run, merge. Doing it this way — even solo — is the habit interviewers ask about.

## Note on the old standalone folder

`J:\Claude CoWork\netbox-lab` was the original standalone repo. Everything in it now lives at `devops-labs/netbox-lab/`. You can delete the standalone copy once the push succeeds — keeping both invites editing the wrong one.
