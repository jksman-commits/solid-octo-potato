# Daily News Summary

A small Dockerised Flask web app that aggregates the latest headlines and
short summaries from three newspapers:

- **BBC News** — `https://feeds.bbci.co.uk/news/rss.xml`
- **Financial Times** — `https://www.ft.com/rss/home`
- **The Times** — `https://www.thetimes.com/au/rss`

Headlines are pulled from each publisher's public RSS feed, cached in-memory
for 5 minutes, and rendered as three side-by-side columns of article cards
with the title, published time and a short summary.

## Run it

```bash
docker compose up --build
```

Then open <http://localhost:8000>.

Or with plain Docker:

```bash
docker build -t news-summary .
docker run --rm -p 8000:8000 news-summary
```

## Configuration

All settings are environment variables (set them in `docker-compose.yml`
or pass with `-e` on `docker run`):

| Variable | Default | Purpose |
| --- | --- | --- |
| `BBC_FEED` | BBC News top stories RSS | Override BBC feed URL |
| `FT_FEED` | FT homepage RSS | Override FT feed URL |
| `TIMES_FEED` | The Times RSS | Override The Times feed URL |
| `MAX_ITEMS_PER_SOURCE` | `10` | Articles shown per source |
| `CACHE_TTL_SECONDS` | `300` | In-memory cache lifetime |
| `FEED_TIMEOUT_SECONDS` | `10` | HTTP timeout per feed request |
| `PORT` | `8000` | Port Gunicorn binds to inside the container |

The **Refresh feeds** button on the page forces a cache bypass via
`POST /api/refresh`. A JSON version of the data is also exposed at
`GET /api/news`, and `/healthz` returns `{"status": "ok"}` for container
health checks.

## Notes

- The Times and FT publish RSS summaries, but the full articles themselves
  sit behind their paywalls — clicking a headline takes you to the
  publisher's site.
- If any feed URL ever changes, override it with the corresponding
  environment variable — no code changes needed.
