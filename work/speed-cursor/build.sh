#!/bin/bash
# build.sh OLD NEW   makes a new update image: the old one (ufast-upd-9.9zw.squashfs, 12.5) with this folder's overlay on top.
# Run as root, so owners and xattrs stay. The result is NOT signed: ufast lets it in only after the maker signs it.
# Before signing: put the new version number in overlay/opt/ufast/version (e.g. 10.10) and write the notes in s/latest.
set -eu
H=$(cd "$(dirname "$0")" && pwd); T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
unsquashfs -q -d "$T/r" "$1"
cp -a "$H/overlay/." "$T/r/"
(cd "$H/overlay" && find . -mindepth 1 -print0) | (cd "$T/r" && xargs -0 chown -h 0:0)
chmod 755 "$T/r/usr/lib/ufast/session"; chmod 644 "$T/r/opt/ufast/pc.py"
mksquashfs "$T/r" "$2" -comp zstd -Xcompression-level 19 -b 524288 -noappend -quiet
echo "built $2 (unsigned)"
