# Moving uaschool.sk to GitHub Pages

These steps need your accounts, so only you can do them. The WordPress site stays
up until step 5, and nothing changes for visitors before then.

## 1. Create the repository and push

1. Create a public repository on GitHub, for example `uaschool.sk`, with no README.
2. Push this repository:

   ```sh
   git remote add origin git@github.com:<you>/uaschool.sk.git
   git push -u origin main
   ```

3. In the repository, open Settings, then Pages. Under "Build and deployment",
   set Source to "GitHub Actions".
4. Open the Actions tab and wait for "Build and deploy" to finish. The site is
   now at `https://<you>.github.io/uaschool.sk/`. Check it against
   `docs/url-map.md`.

## 2. Verify the domain (protects it from takeover)

1. Open your GitHub profile Settings, then Pages, then "Add a domain".
2. Enter `uaschool.sk`. GitHub shows a TXT record named
   `_github-pages-challenge-<you>.uaschool.sk`.
3. Add that TXT record at the DNS provider, wait a few minutes, and press Verify.

## 3. Set up Pages CMS

1. Go to https://app.pagescms.org and sign in with GitHub.
2. Install the Pages CMS GitHub App and give it access to this repository only.
3. Open the repository in Pages CMS and check that "Новини" lists 9 posts.
4. In Settings, then Collaborators, invite editors by email. They sign in with a
   link sent to their email and need no GitHub account.

## 4. Lower the DNS TTL (a day before)

At the DNS provider, set the TTL of the `uaschool.sk` and `www.uaschool.sk`
records to 300 seconds. Wait for the old TTL to pass, so the switch in step 5
reaches visitors within minutes.

## 5. Point the domain at GitHub Pages

1. Replace the A and AAAA records for `uaschool.sk` (the bare domain) with:

   | Type | Name | Value |
   |---|---|---|
   | A | @ | 185.199.108.153 |
   | A | @ | 185.199.109.153 |
   | A | @ | 185.199.110.153 |
   | A | @ | 185.199.111.153 |
   | AAAA | @ | 2606:50c0:8000::153 |
   | AAAA | @ | 2606:50c0:8001::153 |
   | AAAA | @ | 2606:50c0:8002::153 |
   | AAAA | @ | 2606:50c0:8003::153 |

2. Set `www` as a CNAME to `<you>.github.io.`
3. Leave the MX records alone, so email at `info@uaschool.sk` keeps working.
4. In the repository Settings, then Pages, enter `uaschool.sk` as the custom
   domain and save. When the DNS check passes, tick "Enforce HTTPS". The
   certificate can take up to an hour.
5. Re-run the "Build and deploy" workflow so links use `https://uaschool.sk/`.

Check the published IP addresses before you change DNS:
https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site

## 6. Check, then switch off WordPress

1. Open a few old addresses from `docs/url-map.md`. Each should land on its new page.
2. Open https://uaschool.sk/feed/ and https://uaschool.sk/index.xml.
3. Download a full backup of the old hosting, then cancel it.
