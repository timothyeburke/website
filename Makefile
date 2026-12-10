# Tim Burke's website: a small static site deployed to S3.
# The same commands run locally and in CI (.github/workflows).
# Run `make` (or `make help`) for the list of targets.

SITE_DIR := site
PORT     ?= 3737
BUCKET   ?= $(AWS_BUCKET)

.DEFAULT_GOAL := help
.PHONY: help serve shots check publish exif

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | \
	  awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

serve: ## Local dev server, port 3737 (/ = compare rig, /index.html = plain site)
	python3 scripts/serve.py $(SITE_DIR) $(PORT)

shots: ## Render desktop+mobile screenshots into .preview/ (headless Chrome)
	@node scripts/shots.mjs

exif: ## Strip EXIF/IPTC/comment data from site JPEGs
	@python3 scripts/strip-exif.py

check: ## Verify every local asset referenced by the HTML exists
	@sh scripts/check.sh

publish: check ## Sync site/ to the production S3 bucket
	@test -n "$(BUCKET)" || { echo "Set BUCKET or AWS_BUCKET first (see README)." >&2; exit 1; }
	aws s3 sync $(SITE_DIR)/ s3://$(BUCKET)/ --delete
