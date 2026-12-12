# Documentation site

The Docusaurus site for Flipper Agent Bridge, published at https://nikheal25.github.io/flipper-agent-bridge/. It does not build or change the Python package or the Flipper app.

You need Node 22 or later and pnpm 10. Run every command below from this `website/` folder.

## Preview

Install the dependencies:

```sh
pnpm install --frozen-lockfile
```

Start the preview server:

```sh
pnpm start
```

It serves http://localhost:3000/flipper-agent-bridge/ and reloads when a page changes. From the repository root, `mise run docs` does the same.

## Build

```sh
pnpm run build
```

The build writes `build/`. It fails on a broken link, a broken anchor, a broken Markdown link or image, and a duplicate route. A good build ends with `[SUCCESS] Generated static files in "build".` and prints no warning.

Serve the build to check it:

```sh
pnpm run serve
```

## Pages

The pages are in `docs/`. The sidebar is `sidebars.js`: a new page must be listed there. The landing page is `src/pages/index.js`. The device screenshots are in `static/img/`. `static/llms.txt` is the machine-readable index of the site: add every new page to it.

Link between pages with relative Markdown paths, for example `[MCP tools](../reference/mcp-tools.md)`.

## Publish on GitHub Pages

The workflow `.github/workflows/docs.yml` builds this folder on every push to `main` that changes `website/`, and deploys it to the `github-pages` environment.

1. On the repository, open Settings → Pages.
2. Set Source to GitHub Actions.
3. Push a change under `website/` to `main`, or run the "Docs" workflow by hand.

The defaults in `docusaurus.config.js` are the published site. A fork overrides them with four environment variables. The workflow sets them from the repository that runs it:

| Variable | Default | Value in the workflow |
|---|---|---|
| `DOCUSAURUS_URL` | `https://nikheal25.github.io` | `https://<owner>.github.io` |
| `DOCUSAURUS_BASE_URL` | `/flipper-agent-bridge/` | `/<repository>/` |
| `DOCUSAURUS_ORG` | `nikheal25` | the GitHub owner |
| `DOCUSAURUS_PROJECT` | `flipper-agent-bridge` | the repository name |

The GitHub links in the navbar, the footer and "Edit this page" use `DOCUSAURUS_ORG` and `DOCUSAURUS_PROJECT`.
