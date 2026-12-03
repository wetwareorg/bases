#!/bin/sh
set -eu

cd "$(dirname "$0")/.."

fetch() {
    repo=$1
    sha=$2
    shift 2
    for path do
        target=".fixtures/$repo/$path"
        mkdir -p "$(dirname "$target")"
        curl --fail --silent --show-error --location --retry 3 \
            "https://raw.githubusercontent.com/wetwareorg/$repo/$sha/$path" -o "$target"
    done
}

fetch catalog 3606bcf1c4b527dbc6f1261fe45f3a6692b38bd7 \
    vectors/git-1/vectors.json vectors/bit-1/vectors.json \
    vectors/ref/gen.py vectors/ref/git1.py vectors/ref/bit1.py vectors/ref/port1.py

fetch web 84fcc11f2a83e7f1a515d3aad54ecda5018ead31 \
    samples/astronaut-64.fa samples/astronaut-64.loop.txt \
    ref/loop.py ref/dna.py ref/web.py
