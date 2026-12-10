# MiscWriting

Miscellaneous writing projects.

Some essays are published on GitHub Pages at https://gcallah.github.io/MiscWriting/ : list them in `ESSAYS` in `bin/build_pages.sh` and run `make pages`, which builds `docs/` from the markdown with `pages/template.html` and `pages/style.css`.

An essay can also be published with pictures while its markdown stays plain (for submission). A data file such as `Trinity/illustrations.toml` lists each picture, the paragraph it goes beside (by a phrase copied from the essay) and its caption; `make pages` runs `bin/illustrate.py`, which updates the line numbers in that file to match the current text, writes the illustrated copy (`Trinity/TrinitarianMeditationIllustrated.md`) and builds the page from it. If a picture's phrase has been edited out of the essay, the build stops and names the picture. `make github` (here or in `Trinity/`) runs `make pages` first. GitHub also runs the same build on every push to main (`.github/workflows/pages.yml`): it commits any files that change and deploys `docs/` to GitHub Pages. So a plain `git push` of an edited essay is enough, but then `git pull` before pushing again, to get the rebuilt files. An essay can choose a page theme with `css:`: `pages/illuminated.css` gives the Trinity essay its illuminated-manuscript look.
