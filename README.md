# uaschool.sk

Website of the Ukrainian Sunday School in Bratislava. It is a static site built
with [Hugo](https://gohugo.io/) and published to GitHub Pages by
`.github/workflows/hugo.yaml` on every push to `main`.

## Run it locally

Install Hugo extended, the version named in `.github/workflows/hugo.yaml`, then:

```sh
hugo server
```

Open http://localhost:1313/. The first build takes about a minute because Hugo
resizes every photo. Later builds reuse `resources/_gen/` and take a second or two.

## Add a news post in git

1. Create a folder `content/news/<date>-<slug>/`, for example
   `content/news/2025-12-14-rizdviane-sviato-2025/`. The date prefix keeps the
   folders in date order. The slug uses Latin letters, digits and hyphens only.
2. Put the photos in that folder.
3. Create `index.md` in that folder:

   ```markdown
   ---
   title: "Різдвяне свято 2025"
   date: "2025-12-14T12:00:00"
   slug: "rizdviane-sviato-2025"
   summary: "One or two sentences for the news list."
   image: "main-photo.jpg"
   categories: [general]
   tags: [holiday, photo]
   gallery:
     - image: "photo-1.jpg"
       caption: "Optional caption"
   ---

   Text of the post in Markdown.
   ```

The post appears at `/2025/12/14/rizdviane-sviato-2025/`. The address comes from
`date` and `slug`, not from the folder name. Add `draft: true` to
keep it off the site. Photos in `gallery` show as a grid after the text. To put
the grid in the middle of the text instead, write `{{< gallery >}}` on its own
line where it should go.

`docs/post-prompt.md` is a prompt for any chat assistant. It turns notes into a
post with a title, slug and summary.

## Editing without git: Pages CMS

Other editors use [Pages CMS](https://app.pagescms.org) and need no GitHub
account. `.pages.yml` defines the forms. Each save is a commit to `main`, so a
new post starts as a draft: untick "Чернетка" to publish it. Photos uploaded
there go to `assets/uploads/`.

Two pages put a shortcode in the middle of their text:
`content/news/2022-08-20-osvita-pid-chas-viiny/` (`{{< gallery >}}`) and
`content/projects/ukrainian-school-in-evacuation/` (`{{< post-list >}}`).
Edit these in git, because the Pages CMS text editor may escape the shortcode.

## Where things are

| Path | What it holds |
|---|---|
| `hugo.toml` | Site title, contacts, footer links, menus, URL rules |
| `content/_index.md` | Which pages the home page shows in each section |
| `content/news/`, `projects/`, `team/`, `testimonials/` | One folder per page, with its photos |
| `content/categories/`, `content/tags/` | Names of categories and tags |
| `layouts/` | HTML templates. `home.html` is the home page, `page.html` a single page |
| `layouts/_shortcodes/` | `gallery`, `post-list` and `contacts`, usable inside Markdown |
| `assets/css/main.css` | The whole stylesheet. Colours are at the top |
| `static/` | Files copied as they are: PhotoSwipe and the old PDF |
| `docs/url-map.md` | Old WordPress addresses and where they now point |
| `tools/migrate/` | One-time scripts that converted the WordPress export |

## Old addresses

Pages that moved list their WordPress address under `aliases` in the front
matter. Hugo writes a small redirect page there. Keep those entries.

## Migration scripts

`tools/migrate/` converted the WordPress export once and is kept for reference.
The export files hold personal data and never go into this repository. See the
docstring in `tools/migrate/convert.py` for how to run it, and
`python3 -m unittest discover tools/migrate` for its tests. `media.py` needs
Pillow; the rest uses only the standard library.
