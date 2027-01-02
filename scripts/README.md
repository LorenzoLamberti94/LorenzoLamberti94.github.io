# Updating the site

## Preview the website

Use the website environment with Hugo, Go, Node 22.13 or later and pnpm. From the website root run the following commands on a fresh checkout.

```sh
git submodule update --init -- slides website-media
pnpm install
pnpm dev
```

`pnpm dev` and `pnpm build` generate the presentation covers before Hugo starts. The production build also indexes the site with Pagefind. If using Hugo directly, run `pnpm presentations` after installing dependencies or updating the PDFs.

## Add a presentation

In [the slides repository](https://github.com/LorenzoLamberti94/slides), create one folder per presentation. A folder like `2027 Conference - Talk name` can hold a multi-page PDF, a one-page poster, or both. The first page becomes the cover.

The homepage and presentations page show every talk in one horizontal row, newest first. Select **Older →**, swipe left or drag the slider right to browse earlier talks. With the row focused, use the arrow keys to browse or Home and End to jump to either end.

After publishing the new PDFs to the slides repository, update the website checkout.

```sh
git submodule update --remote -- slides
pnpm presentations
git diff --submodule=log -- slides
```

The folder supplies the default title and year. Edit [presentations.json](presentations.json) for a shorter title, venue or related paper. The key is the exact folder name. The optional `paper` field matches a folder in `content/publications/`. Keep an existing `id` stable so shared links continue to work. Order in this file breaks ties within a year.

Include the updated `slides` pointer with your website changes. The GitHub Pages workflow checks out that revision and rebuilds the covers. No generated files need committing.

On the website, click a cover to browse slides. Use the arrow keys, swipe or type a slide number. Zoom to read posters. The link icon copies a URL that opens at the current slide. The original PDFs remain available for download and through ordinary links when JavaScript is disabled.

## Automatic publication updates

[Sync research papers](../.github/workflows/sync-research.yml) runs on GitHub every Monday at 05:23 UTC. It reads the public Scholar profile, adds new papers to Research → All and the archive, and dispatches the Pages deployment when there are additions. The Selected list stays curated by hand. If Scholar is unavailable, the job checks both the public ORCID record and the ORCID-linked arXiv author feed. It uses Crossref metadata for matching DOIs. It skips corrections and retries incomplete records later. A trailing ellipsis in Scholar’s author list becomes “et al.”. The job leaves existing pages and images alone.

Use Actions → Sync research papers → Run workflow for an optional extra check. GitHub can disable scheduled jobs on public repositories after 60 days without activity. Re-enable the workflow in Actions if needed.

## Manual import

Run these commands from the repository root. The importer reads `ids.google_scholar` from [the author profile](../data/authors/lorenzo-lamberti.yaml).

```sh
python3 -m pip install "PyYAML>=5.1" lxml
python3 scripts/update_publications.py --dry-run
python3 scripts/update_publications.py
```

Install the two packages once per Python environment. The first run with `--dry-run` lists proposed additions without creating files. The second adds a folder with an editable `index.md` under [content/publications](../content/publications) for each new record. No API key is needed.

- Existing pages, drafts and sidecar files stay untouched. The script checks the Scholar record ID and a normalized title, ignoring case, accents and punctuation. Keep `scholar_id` when changing an imported title.
- An incomplete record, including a truncated author or venue list, becomes a draft. Complete the missing fields, set the publication date and remove `draft: true` to show it. For a known year without a month or day, January 1 is the sorting default.
- Scholar often returns initials. Edit names and publication details directly in the new Markdown. For a DOI or arXiv link, follow [this example](../content/publications/crupi-adaptive-ai-2026/index.md). For a Cite button, put a verified `cite.bib` next to `index.md`.
- The manual command also saves incomplete records as drafts. It leaves the separate `publications.bib` workflow alone. Review new folders with `git status` before publishing.

### If Scholar requests verification

Export the relevant papers as CSV from your [Google Scholar profile](https://scholar.google.com/citations?user=Ao6WHDgAAAAJ&hl=en). Alternatively, expand the full list and save the rendered profile as HTML. Run one of these offline imports, then repeat the chosen command without `--dry-run`.

```sh
python3 scripts/update_publications.py --csv ~/Downloads/citations.csv --dry-run
python3 scripts/update_publications.py --html ~/Downloads/scholar.html --dry-run
```

Use an English CSV export with Authors, Title, Publication and Year columns. CSV exports lack stable Scholar IDs, so the importer matches titles. HTML also checks that the records belong to the configured profile.

Run the offline tests with `python3 -B -m unittest discover -s scripts`.

## Choose papers and figures

Each publication lives in its own folder under [content/publications](../content/publications). Edit the fields between the two `---` lines in the paper's `index.md`. For example, [TinyDEVO](../content/publications/marchei-2026-cvpr/index.md) uses these fields.

```yaml
featured: true
selection_order: 1
venue: CVPR Workshops
image_alt: TinyDEVO event processing pipeline and examples of embedded cameras
```

- `featured: true` includes a paper in **Selected**. Lower `selection_order` values appear first. The **All** view includes all published records in reverse date order.
- `venue` is an optional short label for the venue. Hugo adds the year from the paper date.
- Put one `featured.png`, `featured.jpg`, `featured.webp` or `featured.gif` in `website-media/publications/<paper-folder>/`. Keep the folder name identical to the paper folder. Update `image_alt` in the Markdown. A file next to `index.md` overrides the archive. If neither file exists, Hugo uses the optional `figure_url` from the Markdown. Entries without a figure use a text layout.
- The starting figures come from [TinyDEVO, Fig. 1](https://arxiv.org/html/2604.08060v1#S1.F1), [MiND-SLAM, Fig. 1](https://arxiv.org/html/2612.30703v1) and [Tiny-DroNeRF, Fig. 5](https://arxiv.org/html/2603.01850v1). The Scholar importer does not replace them.

## Add a project

Copy the [PULP-DroNet folder](../content/projects/pulp-dronet) under a new name. Update `title`, `summary`, `weight`, the repository link and the text below the front matter. The summary appears on the homepage and the full text on the project page. Use `draft: true` to hide an unfinished project.

Projects appear under **Open-source** by default. Set `personal: true` to list one under **Personal projects**, as in [TinyBologna](../content/projects/tiny-bologna/index.md). Put a short silent `preview.mp4` and its optional `preview.webp` poster in `website-media/projects/<project-folder>/`. The video starts only when visible and respects reduced motion. Describe it in `preview_alt`. A static `map_preview` URL is the fallback for a project without a preview video.

## Update the media archive

[website-media](https://github.com/LorenzoLamberti94/website-media) is a public Git submodule. Only add files intended for public access. The website records a revision of the archive. Hugo publishes the files referenced by the templates. Larger originals can stay in the archive.

To replace the TinyBologna preview, first update the archive to its latest revision. Then replace the two files and publish them to the archive before committing the updated pointer in the website.

```sh
git submodule update --remote -- website-media
# Replace preview.mp4 and preview.webp here.
git -C website-media add projects/tiny-bologna/preview.mp4 projects/tiny-bologna/preview.webp
git -C website-media commit -m "Update TinyBologna preview"
git -C website-media push origin HEAD:main
git add website-media
```

If you upload files on GitHub, run just the first and last commands. The website build checks out the revisions you commit for both `website-media` and `slides`.

## Add demo videos

For [TinyBologna](../content/projects/tiny-bologna/index.md), the homepage uses a 12-second flyover recorded from the [live map](https://tiny.bologna.it/). The full video plays on the project page via YouTube. For a self-hosted demo, put `demo.mp4` in `website-media/projects/<folder>/` or `website-media/publications/<folder>/`. Optional files include `poster.webp` and `captions.vtt`. Set `caption_language` in Markdown for captions in a language other than English.

For a longer demo, upload an embeddable video to YouTube. Add `youtube_id` to the project’s front matter using the 11 characters after `watch?v=`. This enables the [privacy-enhanced YouTube player](https://support.google.com/youtube/answer/171780) on the detail page. The homepage still plays the small local preview. Alternatively, set `video_url` to a direct MP4 URL. The detail page checks YouTube first, then the external MP4, then the archive and finally the preview.

## Edit hobbies

Edit [hobbies.md](../content/hobbies.md). The homepage uses the hobby names and icons. The detail page uses the band links and the logo in `website-media/hobbies/`. Each song’s `youtube` field contains a video ID. The compact list opens a floating video only on click. Closing it or selecting a new song stops playback. Edit the gear lists in the same file.

## News and repositories

Edit the dated news items in [the homepage](../content/_index.md). Keep the newest first. Six are visible by default and the rest appear under **Earlier news**. Update star counts with `node scripts/github-stars.mjs` and include `data/github_stars.json` with the website changes. Add the owner and repository as a key in that file when adding projects.

## Edit by hand

| Change | File |
| --- | --- |
| Name, affiliations and profile links | [data/authors/lorenzo-lamberti.yaml](../data/authors/lorenzo-lamberti.yaml) |
| Homepage introduction and role | [content/_index.md](../content/_index.md) |
| Portrait | [assets/media/authors/lorenzo-lamberti.jpg](../assets/media/authors/lorenzo-lamberti.jpg) |
| Downloadable CV | [static/uploads/resume.pdf](../static/uploads/resume.pdf) |
| Papers and related files | [content/publications](../content/publications) |
| Personal and open-source projects | [content/projects](../content/projects) |
| Hobbies and music links | [content/hobbies.md](../content/hobbies.md) |
| Presentation titles and paper links | [scripts/presentations.json](presentations.json) |
| Navigation | [config/_default/menus.yaml](../config/_default/menus.yaml) |
| Colors, typography and motion | [assets/css/custom.css](../assets/css/custom.css) |
| Pixel graphics | [Robot](../assets/media/icon.svg), [drone](../layouts/_partials/portfolio/drone.html) and [rover](../layouts/_partials/portfolio/rover.html) |

The existing `python3 scripts/sync_cv.py` command updates the education and experience sections from `cv/template.tex`. Use `--check` to see whether those sections are current.
