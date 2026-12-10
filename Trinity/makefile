GIT_BRANCH = main
# New files the Pages build makes, for `make github` to add before committing.
GIT_ADD = ../docs ../pages ../bin graphics diagrams illustrations.toml \
          TrinitarianMeditationIllustrated.md TrinitarianMeditationIllustrated.yaml
include $(INI_HOME)/common.mk

# TrinitarianMeditation.md is the plain version, for submission
# (`make TrinitarianMeditation.docx`). The illustrated version for GitHub Pages
# is built from it with illustrations.toml: `make illustrated` re-anchors the
# pictures' line numbers to the current text and writes
# TrinitarianMeditationIllustrated.md (and its .yaml); `make pages` does that
# and also rebuilds the site in ../docs.
illustrated:
	../bin/illustrate.py illustrations.toml

pages:
	$(MAKE) -C .. pages

# `make github` brings the illustrated version and the site up to date first.
github: pages

.PHONY: illustrated pages
