#!/bin/bash
# Remakes rattlesat/profile.txt, which tells O3 how often each block of the program runs. It only guides choices such
# as what to inline, so no proof depends on it, and a stale one costs a little speed.
#
# Rattle makes its own compiler's profile with a patched copy that counts (../rattle/rattle/tools/profile/README.md).
# This uses that copy to count in the solver, while it works on the development instances. It needs bwrap, the
# instances in bench/work, and a Rattle tree where ./bootstrap.sh has run. It takes about 10 minutes.
set -euo pipefail
cd "$(dirname "$0")/.."

steps=40 # Millions, for each instance.
root=$PWD rattle=$(realpath ../rattle/rattle) work=$PWD/build/profile
library=$(realpath bazel-bin/external/rattle+)

box=(bwrap --ro-bind / / --dev /dev --proc /proc --bind "$work" "$work" --unshare-net --unshare-pid --die-with-parent)
rm -rf "$work"
mkdir -p "$work/tree/base/src"
printf '#!/bin/bash\nexec %s "$@"\n' "${box[*]}" > "$work/box"
chmod +x "$work/box"

# A compiler that marks each block.
mkdir -p "$work/rattle/build/cargo/x86_64-unknown-linux-musl/release"
tar -C "$rattle" --exclude=./build --exclude='./bazel-*' --exclude=.git -c . | tar -C "$work/rattle" -x
cp -r "$rattle/build/compiler" "$work/rattle/build/"
cp {"$rattle","$work/rattle"}/build/cargo/x86_64-unknown-linux-musl/release/image
patch -s -d "$work/rattle" -p1 < "$rattle/tools/profile/counting.patch"
(cd "$work/rattle" && RUN_UNDER=$work/box tools/profile/build.sh "$library/rattle" "$work/marking")

# The test program, which stops after some steps, and then adds its counts to a file.
cp -rL formula kernel engine solver "$work/tree/"
cp "$work/rattle/compiler/base/src/counts.rt" "$work/tree/base/src/"
printf '#![targets("x86_64-linux")]\npub mod counts;\n' > "$work/tree/base/src/lib.rt"
main=$work/tree/solver/try/src/main.rt
sed -i 's/^fn main() -> u8 {$/fn solve() -> u8 {/' "$main"
cat >> "$main" <<'END'

#[unconfined]
fn main() -> u8 {
    let path = env::var("COUNTS").unwrap_or(String::new());
    let Ok(lines) = env::var("LINES") else {
        let status = solve();
        base::counts::keep(&path, &base::counts::with_earlier(&path, true));
        return status;
    };
    let counts = base::counts::with_earlier(&path, false);
    let all = if lines == "calls" { base::counts::calls(&counts) } else { base::counts::functions(&counts) };
    for (_, line) in all {
        println!("{}", line);
    }
    0
}
END

# count LINES OPTION..: builds that program, runs it, and prints these lines of a profile.
count() {
  local below=core,alloc,std crate crates=() source
  for crate in core os access heap global alloc std; do crates+=("$crate=$library/library/$crate/$crate.rti"); done
  crates+=(base=base/src/lib.rt,$below formula=formula/src/lib.rt,$below kernel=kernel/src/lib.rt,$below,formula
    engine=engine/src/lib.rt,$below,kernel solver=solver/src/lib.rt,$below,formula,kernel,engine
    try=solver/try/src/main.rt,$below,formula,kernel,engine,solver,base)
  (cd "$work/tree" && "$work/box" "$work/marking/rattle" build --unproved -O3 --whole-program "${@:2}" \
    --library-crates core,os,access,heap,global,alloc,std --crate-name try --output "$work/counting" "${crates[@]}") >&2
  rm -f "$work/counts"
  for source in $(awk -F, '$1 == "dev" { print $6 }' "$root/bench/instances.csv"); do
    (ulimit -v 8388608 && COUNTS=$work/counts "$work/counting" 9000 $steps) < "$root/bench/work/cnf/$source.cnf" > /dev/null || true
  done
  COUNTS=$work/counts LINES=$1 "$work/counting"
}

# Inlining the calls that run most often changes the blocks, so those are counted afterwards.
count calls > "$work/calls.txt"
count functions --profile "$work/calls.txt" > "$work/functions.txt"
cat "$work/calls.txt" "$work/functions.txt" > rattlesat/profile.txt
rm -rf "$work"
