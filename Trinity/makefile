GIT_BRANCH = main
# New files the Pages build makes, for `make github` to add before committing.
GIT_ADD = ../docs ../pages ../bin graphics diagrams illustrations.toml \
          TrinitarianMeditationIllustrated.md TrinitarianMeditationIllustrated.yaml
include $(INI_HOME)/common.mk

# TrinitarianMeditation.md is the plain version, for submission
# (`make TrinitarianMeditation.docx`). The illustrated version for GitHub Pages
# is built from it with illustrations.toml: `make pages` re-anchors the
# pictures' line numbers to the current text, writes
# TrinitarianMeditationIllustrated.md and rebuilds ../docs.
pages:
	$(MAKE) -C .. pages

# `make github` brings the illustrated version and the site up to date first.
github: pages

.PHONY: pages
