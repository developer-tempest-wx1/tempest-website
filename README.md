# Tempest-NWP v2 website

Static site, wiki and read-only source browser for
https://github.com/developer-tempest-wx1/Tempest-NWPv2

## Build

    pip install markdown pygments
    python build.py            # clones the repo if ./Tempest-NWPv2 is missing, writes ./dist

Open `dist/index.html` directly, or serve it: `python -m http.server -d dist`.
The wiki, the Python/script/Rust reference and the source pages are generated from the repository on every build.

## Free hosting

### Cloudflare Pages (recommended: supports real security headers via `_headers`)
1. Put this folder in a GitHub repository.
2. Cloudflare dashboard > Workers & Pages > Create > Pages > connect the repository.
3. Build command: `pip install markdown pygments && python build.py` · Output directory: `dist`.
4. Optional: add your own domain under Custom domains.

### GitHub Pages (free for public repositories)
1. Put this folder in a GitHub repository, then Settings > Pages > Source: GitHub Actions.
2. The workflow in `.github/workflows/pages.yml` builds and deploys on every push and once a day.
3. For a project site at `user.github.io/repo/`, set the repository variable `SITE_BASE` to `/repo/` (used by the 404 page).
GitHub Pages cannot send custom HTTP headers, so the strict policy is applied through a `<meta>` tag instead (already included). HSTS is handled by GitHub.

## Security notes
- No inline scripts or styles; fonts, media and scripts all come from the same origin.
- Keep `_headers` (Cloudflare/Netlify) in `dist` when you host there.
