GIT_BRANCH = main
include $(INI_HOME)/common.mk

# Build the essays published on GitHub Pages (docs/).
pages:
	./bin/build_pages.sh

.PHONY: pages
