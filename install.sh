#!/usr/bin/env bash
# Get a copy of acrostic-decipher, or update the one you have. Needs git and Python 3.12+.
#
#   curl -fsSL https://raw.githubusercontent.com/jasperan/acrostic-decipher/main/install.sh | bash
#
# To choose the directory, set PROJECT_DIR for bash, not for curl:
#   curl -fsSL .../install.sh | PROJECT_DIR=~/tools/acrostic-decipher bash
set -euo pipefail

repo_url="${REPO_URL:-https://github.com/jasperan/acrostic-decipher.git}"
dir="${PROJECT_DIR:-$PWD/acrostic-decipher}"

fail() { echo "install.sh: $1" >&2; exit 1; }

main() {
    command -v git >/dev/null || fail "git is required: https://git-scm.com/"
    command -v python3 >/dev/null || fail "Python 3.12 or newer is required: https://www.python.org/"
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 12))' \
        || fail "Python 3.12 or newer is required, but python3 is $(python3 -V 2>&1 | cut -d' ' -f2)"

    if [ -d "$dir/.git" ]; then
        git -C "$dir" pull --ff-only || fail "could not update $dir"
    elif [ -e "$dir" ]; then
        fail "$dir exists and is not a git checkout"
    else
        git clone --depth 1 "$repo_url" "$dir" || fail "could not clone $repo_url"
    fi

    echo
    echo "Ready. Try it:"
    echo "  python3 \"$dir/src/main.py\" \"$dir/examples/letter.txt\""
}

main
