#!/bin/bash
# Packs the proved executable for a release, together with all licence texts, and tries the archive.
#
#     rattlesat/pack.sh 0.2.0 FOLDER
#
# FOLDER then has the archive and SHA256SUMS. The same commit always gives the same archive.
set -euo pipefail
[ $# = 2 ] || { echo "usage: rattlesat/pack.sh VERSION FOLDER" >&2; exit 1; }
name=rattlesat-$1-linux-x86_64 folder=$(realpath -m "$2") work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
cd "$(dirname "$0")/.."
[ -z "$(git status --porcelain)" ] || { echo "There are changes that aren't committed." >&2; exit 1; }
bazel build //rattlesat
[ "$(bazel-bin/rattlesat/rattlesat --version)" = "$1" ] ||
  { echo "The executable has another version. The number is in rattlesat/src/arguments.rt." >&2; exit 1; }

mkdir -p "$work/$name/rattle-notices" "$work/try" "$folder"
install -m755 bazel-bin/rattlesat/rattlesat "$work/$name/"
cp -r LICENSE LICENSES NOTICE.md "$work/$name/"
# The executable contains Rattle's library and runtime.
git -C ../rattle ls-files | grep -iE '^(LICENSE|NOTICE)$|^rattle/(.*/)?(LICEN[CS]E|COPYRIGHT|NOTICE|UNLICENSE|COPYING)[^/]*$' |
  tar -C ../rattle -c -T - | tar -C "$work/$name/rattle-notices" -x
if grep -rlaF "$HOME" "$work/$name"; then echo "These files name your home folder." >&2; exit 1; fi
tar -C "$work" --sort=name --owner=0 --group=0 --numeric-owner --mode=u=rwX,go=rX --mtime="$(git log -1 --format=%cI)" \
  -czf "$work/$name.tar.gz" "$name"

tar -C "$work/try" -xzf "$work/$name.tar.gz"
cmp "$work/try/$name/rattlesat" bazel-bin/rattlesat/rattlesat
status=0
"$work/try/$name/rattlesat" bench/smoke/pigeons-8-in-7.cnf || status=$?
[ $status = 20 ] || { echo "The packed executable ended with status $status instead of 20." >&2; exit 1; }

mv "$work/$name.tar.gz" "$folder/"
cd "$folder"
sha256sum "$name.tar.gz" > SHA256SUMS
echo "The executable has the checksum $(sha256sum < "$work/$name/rattlesat" | cut -d' ' -f1)."
