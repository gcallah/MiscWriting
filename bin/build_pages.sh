#!/bin/bash
# Build the essays published on GitHub Pages (served from docs/ on main).
# Each line of ESSAYS is: markdown source | folder under docs/ | plain title |
# kicker | one-sentence description. Run from anywhere: `make pages`.
set -euo pipefail
cd "$(dirname "$0")/.."

REPO=https://github.com/gcallah/MiscWriting/blob/main

ESSAYS=(
"Semiotics/Literary/GenesisOfDuality7.md|GenesisOfDuality|The Genesis of Duality in Milton's Paradise Lost|An essay in semiotics|A semiotic reading of the Fall in Paradise Lost, through Eco, Jung and Buddhist psychology."
)

for row in "${ESSAYS[@]}"; do
    IFS='|' read -r src dir title kicker desc <<< "$row"
    mkdir -p "docs/$dir"
    pandoc "$src" -f markdown -t html5 --template pages/template.html \
        --shift-heading-level-by=-1 \
        -M pagetitle="$title" -M kicker="$kicker" -M description="$desc" \
        -M source="$REPO/$src" -o "docs/$dir/index.html"
    echo "built docs/$dir/index.html"
done
# docs/index.html: a contents page listing every essay
{
    cat <<HTML
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Miscellaneous Writing</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;1,400&display=swap">
<link rel="stylesheet" href="style.css">
</head>
<body>
<header class="masthead">
  <p class="kicker">Essays</p>
  <h1>Miscellaneous Writing</h1>
  <p class="byline">by <a href="https://gcallah.github.io/">Gene Callahan</a></p>
</header>
<main class="essay">
<ul class="contents">
HTML
    for row in "${ESSAYS[@]}"; do
        IFS='|' read -r src dir title kicker desc <<< "$row"
        echo "  <li><a href=\"$dir/\">$title</a><br><span>$desc</span></li>"
    done
    cat <<HTML
</ul>
</main>
<footer class="colophon">
  <p><a href="https://gcallah.github.io/">Gene Callahan's home page</a></p>
</footer>
</body>
</html>
HTML
} > docs/index.html
cp pages/style.css docs/style.css
touch docs/.nojekyll
