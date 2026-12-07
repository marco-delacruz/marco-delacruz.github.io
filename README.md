# marco-delacruz.github.io
Personal academic website, served by GitHub Pages.

## Adding a publication

All publications on the Research page come from **`_data/publications.yml`**.
You never need to touch `research.html` for this.

1. Open `_data/publications.yml` on GitHub and click the pencil (edit) icon.
2. Copy an existing entry and paste it at the top of the right section
   (`articles`, `book`, `working_papers` or `reports`):

   ```yaml
     - title: "Title of the paper."
       link: "https://doi.org/10.xxxx/xxxxx"
       details: "De la Cruz, M., & Coauthor, A. (2026). Journal Name, 12(3), 45–67."
   ```

3. Commit. The site updates itself within a minute or two.

To move a working paper to "articles" once it's published, cut its block and
paste it under `articles:`, then update `details` and `link`.

## Automatic check against ORCID

Every Monday a GitHub Action (`.github/workflows/orcid-sync.yml`) reads your
ORCID record (0000-0002-1313-541X). If it finds a work with a DOI that isn't on
the site yet, it opens a **pull request** with the new entry already formatted.
Review it and press **Merge** to publish, or close it.

- To run the check right away: **Actions** tab → *ORCID publication sync* → *Run workflow*.
- To stop a work from being proposed again: add its DOI to `scripts/orcid-ignore.txt`.
- Works without a DOI (talks, reports) are never added automatically; add those by hand as above.
