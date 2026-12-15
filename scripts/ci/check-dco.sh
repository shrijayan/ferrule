#!/usr/bin/env bash
# Fail if any non-merge, non-bot commit in BASE..HEAD lacks a Signed-off-by trailer matching its author.
# Usage: check-dco.sh <base-sha> <head-sha>
set -euo pipefail
base="$1"
head="$2"
# release-please opens its PR from release-please--branches--<target>. Its single commit is
# generated, and when the action runs with a user token that commit is authored by that user,
# who cannot sign a commit they did not write. The release is the maintainer's own merge.
case "${GITHUB_HEAD_REF:-}" in
  release-please--*)
    echo "release-please PR: its generated commit is not signed off."
    exit 0
    ;;
esac
status=0
for sha in $(git rev-list --no-merges "${base}..${head}"); do
  author_email=$(git log -1 --format='%ae' "$sha")
  # GitHub App bots (Dependabot, release-please) cannot sign off; they are not contributors.
  case "$author_email" in *"[bot]@users.noreply.github.com") continue ;; esac
  if ! git log -1 --format='%(trailers:key=Signed-off-by,valueonly)' "$sha" | grep -qiF "<${author_email}>"; then
    echo "::error::commit ${sha} has no Signed-off-by for ${author_email} (use git commit -s)"
    status=1
  fi
done
[ "$status" -eq 0 ] && echo "All commits are signed off."
exit "$status"
