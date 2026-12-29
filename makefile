GIT_BRANCH = main
# New files the Pages build makes, for `make github` to add before committing.
GIT_ADD = docs pages bin Trinity/graphics Trinity/diagrams Trinity/illustrations.toml \
          Trinity/TrinitarianMeditationIllustrated.md Trinity/TrinitarianMeditationIllustrated.yaml \
          Semiotics/Literary/graphics Semiotics/Literary/illustrations.toml \
          Semiotics/Literary/GenesisOfDuality7Illustrated.md \
          MMT OpportunityCost
include $(INI_HOME)/common.mk

# Build the essays published on GitHub Pages (docs/). Illustrated essays are
# first brought up to date with their plain texts (bin/illustrate.py).
pages:
	./bin/build_pages.sh

# `make github` rebuilds the pages before committing and pushing.
github: pages

.PHONY: pages
