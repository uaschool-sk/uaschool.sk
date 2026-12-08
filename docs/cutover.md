# Moving uaschool.sk to GitHub Pages

The repository is https://github.com/uaschool-sk/uaschool.sk, owned by the
`uaschool-sk` organisation. The remaining steps need your accounts, so only you
can do them. The WordPress site stays up until step 5, and nothing changes for
visitors before then.

## 1. Repository and first deploy (done)

1. The public repository `uaschool-sk/uaschool.sk` holds this code, and `main`
   is pushed.
2. Pages deploys from GitHub Actions (repository Settings, then Pages, then
   Source "GitHub Actions").
3. Every push to `main` runs "Build and deploy". Until the custom domain is
   set, the site is at https://uaschool-sk.github.io/uaschool.sk/. Check it
   against `docs/url-map.md`.

## 2. Verify the domain (protects it from takeover)

1. Open the organisation's Pages settings:
   https://github.com/organizations/uaschool-sk/settings/pages
2. Press "Add a domain" and enter `uaschool.sk`. GitHub shows a TXT record named
   `_github-pages-challenge-uaschool-sk.uaschool.sk` and its value.
3. Add that TXT record at the DNS provider, wait a few minutes, and press Verify.
   Leave the TXT record in place afterwards.

## 3. Set up Pages CMS

1. Go to https://app.pagescms.org and sign in with GitHub.
2. Install the Pages CMS GitHub App on the `uaschool-sk` organisation. Choose
   "Only select repositories" and pick `uaschool.sk`.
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

2. Set `www` as a CNAME to `uaschool-sk.github.io.`
3. Leave the MX records alone, so email at `info@uaschool.sk` keeps working.
4. Open https://github.com/uaschool-sk/uaschool.sk/settings/pages, enter
   `uaschool.sk` as the custom domain and save. When the DNS check passes, tick
   "Enforce HTTPS". The certificate can take up to an hour.
5. Re-run the "Build and deploy" workflow so links use `https://uaschool.sk/`:

   ```sh
   gh workflow run hugo.yaml -R uaschool-sk/uaschool.sk
   ```

Check the published IP addresses before you change DNS:
https://docs.github.com/en/pages/configuring-a-custom-domain-for-your-github-pages-site/managing-a-custom-domain-for-your-github-pages-site

## 6. Check, then switch off WordPress

1. Open a few old addresses from `docs/url-map.md`. Each should land on its new page.
2. Open https://uaschool.sk/feed/ and https://uaschool.sk/index.xml.
3. Download a full backup of the old hosting.
4. Cancel only the web hosting. webhouse.sk also runs email for the domain
   (the MX records point to `mx1` to `mx6.webhouse.sk`) and probably its DNS.
   Before you cancel, ask webhouse.sk what the WordPress plan includes, and keep
   the domain, DNS and mail.
5. Ask webhouse.sk to remove the wildcard record `*.uaschool.sk`. It points to
   `web203.webhouse.sk`, which stops serving once the hosting ends.
