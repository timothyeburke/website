# Tim Burke's website

A small, hand-written static site deployed to S3 via GitHub Actions.
No frameworks and no build step: plain HTML and CSS, no JavaScript.

## Layout

    site/               the published site (this is what S3 serves)
      index.html        homepage
      styles.css        the one stylesheet
      images/           logos, photos, favicon, icon font
    scripts/            dev server, reference checker, screenshot rig, EXIF stripper
      compare.html      light/dark rig, served at / by the dev server

## Everyday commands

    make                show help
    make serve          local dev server at http://localhost:3737; the root
                        page is the light/dark compare rig, /index.html is
                        the plain site, ?theme=light|dark forces a mode
    make check          verify every local href/src in the HTML resolves
    make publish        sync site/ to the production bucket
    make shots          render desktop + mobile screenshots into .preview/
    make exif           strip EXIF/IPTC/comment data from site JPEGs

CI deploys on pushes to `master`: `make publish`, gated by its `check`
prerequisite. Previews are local: `make serve`.

## Deploying

CI expects repository **secrets** `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`,
`AWS_BUCKET`, and optionally a **variable** `AWS_REGION` (default `us-east-1`).
Production syncs with `--delete`, so the old `preview/` prefix in the bucket
is swept away on the next deploy.

Future hardening: OIDC federation instead of long-lived access keys.

## Notes

- Photos ship as web copies only (resized, EXIF stripped); keep originals
  outside the repo. `make check` fails if a site JPEG still carries EXIF/IPTC
  metadata: run `make exif` to fix. If a phone photo comes out rotated, its
  orientation tag was stripped without baking in: rotate the web copy
  (`sips -r 180`) and re-run `make exif`.
- `make shots` needs Node (built-in WebSocket) and a local Google Chrome.
- The social icon font (`site/images/icons.woff`) only contains the
  GitHub/LinkedIn/Instagram glyphs in use.
