#!/bin/bash
# Build report/report.pdf from report/report.md.
#   1. pandoc with a LaTeX engine (xelatex, then pandoc's default pdflatex) if one is installed;
#   2. otherwise pandoc writes one self-contained report.html (images embedded) and
#      headless Chrome prints it to PDF, which is the same as File > Print in a browser.
# Usage: bash report/make_pdf.sh
set -e
cd "$(dirname "$0")"

if command -v xelatex >/dev/null 2>&1; then
    pandoc report.md -f gfm -o report.pdf --pdf-engine=xelatex -V geometry:margin=2cm
    echo "report.pdf written with pandoc + xelatex"
    exit 0
fi
if command -v pdflatex >/dev/null 2>&1; then
    pandoc report.md -f gfm -o report.pdf -V geometry:margin=2cm
    echo "report.pdf written with pandoc + pdflatex"
    exit 0
fi

pandoc report.md -f gfm -t html5 --standalone --embed-resources \
    --metadata pagetitle="Space GPU Reality Check" --css report.css -o report.html
echo "report.html written (no LaTeX engine found)"

CHROME="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
if [ -x "$CHROME" ]; then
    "$CHROME" --headless=new --disable-gpu --no-pdf-header-footer \
        --print-to-pdf="$PWD/report.pdf" "file://$PWD/report.html" 2>/dev/null
    echo "report.pdf written with headless Chrome"
else
    echo "Chrome not found: open report/report.html in a browser and print it to PDF."
fi
