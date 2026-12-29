#!/bin/bash
# Build the essays published on GitHub Pages (served from docs/ on main).
# Each line of ESSAYS is: markdown source | folder under docs/ | plain title |
# kicker | one-sentence description | heading shift (optional, default -1).
# A source with YAML front matter supplies title and author there. A source
# that instead opens with "# Title" and an author line (the first line naming
# Gene Callahan) has the title moved and the author line into the page header
# as its byline (with Gene's name
# linked home, and Joel Duwai's to his ResearchGate profile); footnotes on the
# authors' names still work there.
# Run from anywhere: `make pages`.
set -euo pipefail
cd "$(dirname "$0")/.."

ESSAYS=(
"Semiotics/Literary/GenesisOfDuality7Illustrated.md|GenesisOfDuality|The Genesis of Duality in Milton's Paradise Lost|An essay in semiotics|A semiotic reading of the Fall in Paradise Lost, through Eco, Jung and Buddhist psychology."
"MMT/MMT.md|MMT|Modern Monetary Theory: Economic Word Magic?|A paper in economics|Robert P. Murphy and Gene Callahan on what, if anything, is modern in modern monetary theory, and how much of it is word magic.|0"
"OpportunityCost/OpportunityCost.md|OpportunityCost|Economics Framing for CS Education: Explaining Greedy and Dynamic Algorithms Using Opportunity Cost|A paper in computer science education|Gene Callahan, Robert Murphy and Anas Elghafari on using the economist's idea of opportunity cost to teach when a greedy algorithm will do and when dynamic programming is needed.|0"
"Trinity/TrinitarianMeditationIllustrated.md|Trinity|The Algorithm as an Analogy for the Trinity|A meditation on the Trinity|How one algorithm, described in words, run on paper and coded in Python, can help us understand three Persons in one God.|0"
)

# Illustrated essays: each data file names a plain essay, its pictures and
# where they go. bin/illustrate.py re-finds those places in the current text
# (updating the line numbers in the data file) and writes the illustrated copy
# that ESSAYS lists; the plain essay is left as it is. It stops the build if a
# picture's place can't be found.
ILLUSTRATIONS=(
Trinity/illustrations.toml
Semiotics/Literary/illustrations.toml
)
for data in "${ILLUSTRATIONS[@]}"; do
    python3 bin/illustrate.py "$data"
done

# Print the source ready for pandoc (see the header comment).
prep() {
    if head -1 "$1" | grep -q '^# '; then
        awk 'NR == 1 { title = substr($0, 3); gsub(/"/, "\\\"", title); next }
             !done && /Gene Callahan/ {
                 sub(/Gene Callahan/, "[Gene Callahan](https://gcallah.github.io/)")
                 sub(/Joel Duwai/, "[Joel Duwai](https://www.researchgate.net/profile/Joel-Duwai-2)")
                 gsub(/"/, "\\\"")
                 print "---"; print "title: \"" title "\""
                 print "byline: \"" $0 "\""; print "---"; done = 1; next }
             { print }' "$1"
    else
        cat "$1"
    fi
}

for row in "${ESSAYS[@]}"; do
    IFS='|' read -r src dir title kicker desc shift <<< "$row"
    mkdir -p "docs/$dir"
    # settings for the page (e.g. its theme) may sit beside the source in a .yaml
    meta=()
    if [ -f "${src%.md}.yaml" ]; then meta=(--metadata-file="${src%.md}.yaml"); fi
    prep "$src" | pandoc -f markdown -t html5 --template pages/template.html \
        ${meta[@]+"${meta[@]}"} \
        --shift-heading-level-by="${shift:--1}" \
        -M pagetitle="$title" -M kicker="$kicker" -M description="$desc" \
        -o "docs/$dir/index.html"
    # pictures sit in graphics/ beside the source
    if [ -d "$(dirname "$src")/graphics" ]; then
        rm -rf "docs/$dir/graphics"
        cp -R "$(dirname "$src")/graphics" "docs/$dir/graphics"
    fi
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
        IFS='|' read -r src dir title kicker desc shift <<< "$row"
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
# page themes an essay can add with "css: <name>.css", and their pictures
cp pages/illuminated.css docs/illuminated.css
rm -rf docs/illuminated
cp -R pages/illuminated docs/illuminated
touch docs/.nojekyll
