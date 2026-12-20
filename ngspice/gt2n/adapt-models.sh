#!/bin/sh
# Turn the ten GT2N HSPICE cards into ngspice OSDI cards for BSIM-CMG 111.
# One upstream file per nanosheet width and threshold flavour holds two
# library sections, nfet_typ and pfet_typ.
#
#   ngspice/gt2n/adapt-models.sh CARDS_DIR OUT_DIR
#
# CARDS_DIR is device/tt of the pinned GT2N checkout. Writes
# OUT_DIR/gt2_w{13,31}_{elvt,ulvt,lvt,svt,hvt}_tt.pm, each holding
# gt2_w<W>_<VT>_nmos and gt2_w<W>_<VT>_pmos, and checks the twenty
# definitions and every file against ngspice/gt2n/adapted.sha256. The
# changes, recorded in ngspice/ADAPTATIONS.md:
#
#   G1  /* ...                         ->  * ...        (the licence header's
#                                                       comment marker only)
#   G2  .LIB nfet_typ, .LIB pfet_typ and their .ENDL     -> removed
#   G3  .MODEL nmos NMOS <l>  -> .model gt2_w<W>_<VT>_nmos bsimcmg_va <l>
#       .MODEL pmos PMOS <l>  -> .model gt2_w<W>_<VT>_pmos bsimcmg_va <l>
#   G4  +DEVTYPE=1 -> +TYPE=1,   +DEVTYPE=0 -> +TYPE=-1
#   G5  +NAME="expression" -> +NAME=<its value>, to the nearest double
#   G6  +level, +VERSION, +CAPMOD, +COREMOD, +FECH, +PRWG -> removed
#
# Every other line, the licence header's text included, is upstream's byte
# for byte.
set -eu

src=$1
out=$2
here=$(cd "$(dirname "$0")" && pwd)

# G5. HSPICE evaluates a quoted model-parameter expression. ngspice 47 reads
# only the leading number of one (VSAT1="10**4.41992" becomes 10), so each is
# evaluated here and written as a plain number. The arithmetic is decimal with
# 50 significant digits, so the result is the same double on every host and
# does not depend on the platform's pow(). Only numbers, + - * / ** and
# parentheses are accepted; anything else stops the run.
QUOTED=$(cat <<'PY'
import ast
import operator
import re
import sys
from decimal import Decimal, getcontext

getcontext().prec = 50
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow}


def value(node, expr):
    # A literal is read from its own source text, so what enters the
    # arithmetic is the number the card prints.
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return Decimal(ast.get_source_segment(expr, node))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = value(node.operand, expr)
        return -v if isinstance(node.op, ast.USub) else v
    if isinstance(node, ast.BinOp) and type(node.op) in OPS:
        return OPS[type(node.op)](value(node.left, expr), value(node.right, expr))
    raise SystemExit("adapt-models.sh: unsupported expression \"%s\"" % expr)


def evaluated(m):
    name, expr = m.group(1), m.group(2)
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError:
        raise SystemExit("adapt-models.sh: unsupported quoted value %s=\"%s\"" % (name, expr))
    try:
        v = value(tree.body, expr)
    except ArithmeticError:
        raise SystemExit("adapt-models.sh: cannot evaluate %s=\"%s\"" % (name, expr))
    return "+" + name + "=" + repr(float(v))


text = sys.stdin.buffer.read().decode("utf-8")
text, n = re.subn(r"\+([A-Za-z_0-9]+)=\"([^\"]*)\"", evaluated, text)
sys.stdout.buffer.write(text.encode("utf-8"))
sys.stderr.write("%d\n" % n)
PY
)

fail() { echo "adapt-models.sh: $*" >&2; exit 1; }

mkdir -p "$out"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/gt2n-adapt.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
: > "$tmp/names"
: > "$tmp/expected"

for w in w13 w31; do
  for vt in elvt ulvt lvt svt hvt; do
    f=gt2_${w}_${vt}_tt
    m=${f%_tt}
    [ -f "$src/$f.sp" ] || fail "missing card $src/$f.sp"
    # G2, G3, G4 and G6 on the model lines, G1 on every comment line, G5 last.
    if ! sed -E \
      -e 's|^/\*|*|' \
      -e '/^\.LIB (nfet|pfet)_typ$/d' \
      -e '/^\.ENDL (nfet|pfet)_typ$/d' \
      -e "s/^\.MODEL nmos NMOS (.*)$/.model ${m}_nmos bsimcmg_va \1/" \
      -e "s/^\.MODEL pmos PMOS (.*)$/.model ${m}_pmos bsimcmg_va \1/" \
      -e 's/^[+]DEVTYPE=1$/+TYPE=1/' \
      -e 's/^[+]DEVTYPE=0$/+TYPE=-1/' \
      -e '/^[+](level|VERSION|CAPMOD|COREMOD|FECH|PRWG)=/d' \
      "$src/$f.sp" | python3 -c "$QUOTED" > "$out/$f.pm" 2> "$tmp/evaluated"; then
      fail "adapting $f.sp (is python3 installed?): $(cat "$tmp/evaluated")"
    fi
    [ "$(cat "$tmp/evaluated")" -gt 0 ] || fail "no quoted expression evaluated in $f.sp"

    for pat in "^\.model ${m}_(nmos|pmos) bsimcmg_va l=" '^[+]TYPE=1$' '^[+]TYPE=-1$'; do
      n=$(grep -cE "$pat" "$out/$f.pm" || true)
      want=2; case $pat in *TYPE*) want=1 ;; esac
      [ "$n" = "$want" ] || fail "expected $want matches of '$pat' in $f.pm, got $n"
    done
    printf '%s\n' "${m}_nmos" "${m}_pmos" >> "$tmp/expected"
    # The licence header (lines 1-30) is upstream's, comment marker aside.
    sed -n '1,30p' "$src/$f.sp" | sed -E 's|^/\*|*|' > "$tmp/header"
    sed -n '1,30p' "$out/$f.pm" | cmp -s - "$tmp/header" || fail "licence header changed in $f.pm"
  done
done

# Nothing HSPICE-specific is left, and every quoted value is now a number.
if grep -nE '^/\*|^\.(LIB|ENDL) |DEVTYPE|^[+](level|VERSION|CAPMOD|COREMOD|FECH|PRWG)=|"' "$out"/gt2_*_tt.pm; then
  fail "HSPICE syntax left in the adapted cards (above)"
fi
grep -hE '^\.model ' "$out"/gt2_*_tt.pm | awk '{print $2}' | LC_ALL=C sort > "$tmp/names"
[ "$(wc -l < "$tmp/names")" -eq 20 ] || fail "expected 20 model definitions, got $(wc -l < "$tmp/names")"
LC_ALL=C sort -u "$tmp/names" | cmp -s - "$tmp/names" || fail "duplicate model names in $out"
LC_ALL=C sort "$tmp/expected" | cmp -s - "$tmp/names" || fail "model names differ from gt2_w{13,31}_{elvt,ulvt,lvt,svt,hvt}_{nmos,pmos}"

cd "$out"
if command -v sha256sum >/dev/null 2>&1; then
  sha256sum -c --quiet "$here/adapted.sha256"
else
  shasum -a 256 -c --quiet "$here/adapted.sha256"
fi
