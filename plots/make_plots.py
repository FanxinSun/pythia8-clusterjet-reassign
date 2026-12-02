#!/usr/bin/env python3
"""make_plots.py TABLEDIR OUTDIR

Draws three bar charts as SVG files from tab-separated tables:
  failing-by-N.svg             from TABLEDIR/failing-by-N.tsv             (column "failing", one bar per N)
  failing-by-multiplicity.svg  from TABLEDIR/failing-by-multiplicity.tsv  (column "all", one bar per n-N)
  failing-by-band.svg          from TABLEDIR/failing-by-band.tsv          (column "all", one bar per band)
Lines of a table that begin with "#" are comments; the first other line is the header row.
The same tables give byte-identical SVG files.

Usage: python3 make_plots.py TABLEDIR OUTDIR     (OUTDIR must not exist; it is created)
Exit statuses: 0 done; 1 a table is missing or has another form (nothing written); 2 wrong usage or OUTDIR exists.
Python 3.6 or later, standard library only.

Written 2026-11-23.
Changed 2026-11-28: plain chart titles without "Grid A", and "range" for "band" in the third chart (plan D43).
Changed 2026-12-02: ON in capitals in the note under each chart, as the user asked for the settings (plan D46).
"""
import os
import sys
import textwrap

WIDTH, HEIGHT = 720, 400
LEFT, RIGHT = 70.0, 24.0
TOP, BASE = 84.0, 292.0
PLOT_W = WIDTH - LEFT - RIGHT

NOTE = ('Pythia 8.318, ClusterJet ("Lund", 1, 2, preclustering ON, reassignment ON), '
        'analyze(event, 0.0, 2.5, N, N); events classified by an instrumented copy of the class. Table: ')


class Problem(Exception):
    pass


def commas(v):
    return "{:,}".format(v)


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;"))


def num(v):
    s = "%.2f" % v
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def read_table(path, columns):
    try:
        with open(path, "rb") as fh:
            text = fh.read().decode("utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise Problem("%s: cannot read: %s" % (path, e))
    rows = [ln.split("\t") for ln in text.split("\n") if ln != "" and not ln.startswith("#")]
    if len(rows) < 2:
        raise Problem("%s: no header row and data rows" % path)
    head = rows[0]
    idx = []
    for c in columns:
        if head.count(c) != 1:
            raise Problem("%s: the header has %d columns named %r" % (path, head.count(c), c))
        idx.append(head.index(c))
    out = []
    for r in rows[1:]:
        if len(r) != len(head):
            raise Problem("%s: a row has %d fields, the header %d" % (path, len(r), len(head)))
        try:
            out.append([r[i] for i in idx])
        except IndexError:
            raise Problem("%s: short row" % path)
    return out


def to_int(s, path):
    try:
        return int(s)
    except ValueError:
        raise Problem("%s: not an integer: %r" % (path, s))


def nice_axis(vmax):
    """A rounded maximum (1, 2, 2.5 or 5 times a power of ten) at or above vmax, and its number of intervals."""
    if vmax <= 0:
        return 1.0, 5
    k = 0
    while 10.0 ** k < vmax / 5.0:
        k += 1
    while 10.0 ** (k - 1) >= vmax / 5.0 and k > -6:
        k -= 1
    for m, n in ((1, 5), (2, 4), (2.5, 5), (5, 5)):
        if m * 10.0 ** k >= vmax:
            return m * 10.0 ** k, n
    return 10.0 ** (k + 1), 5


def tick_label(v):
    if abs(v - round(v)) < 1e-9:
        return commas(int(round(v)))
    return "%g" % v


def chart(title, subtitle, cats, values, xtitle, tablefile):
    amax, nint = nice_axis(max(values))
    scale = (BASE - TOP) / amax
    slot = PLOT_W / len(cats)
    bw = slot * 0.6
    o = []
    aria = "%s. %s. %s" % (title, subtitle, "; ".join("%s: %s" % (c, commas(v)) for c, v in zip(cats, values)))
    o.append('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" '
             'aria-label="%s">' % (WIDTH, HEIGHT, WIDTH, HEIGHT, esc(aria)))
    o.append("<title>%s</title>" % esc(title))
    o.append("<style>")
    o.append(":root{--surface:#fcfcfb;--bar:#2a78d6;--text:#0b0b0b;--muted:#52514e;--grid:#e4e3df}")
    o.append("@media (prefers-color-scheme: dark){:root{--surface:#1a1a19;--bar:#3987e5;--text:#f0efec;"
             "--muted:#c3c2b7;--grid:#3a3a37}}")
    o.append("text{font-family:-apple-system,\"Segoe UI\",Helvetica,Arial,sans-serif;font-size:12px}")
    o.append(".bg{fill:var(--surface,#fcfcfb)}.bar{fill:var(--bar,#2a78d6)}.grid{stroke:var(--grid,#e4e3df);"
             "stroke-width:1;fill:none}")
    o.append(".t{fill:var(--text,#0b0b0b)}.m{fill:var(--muted,#52514e)}.title{font-size:16px;font-weight:600}"
             ".note{font-size:10px}")
    o.append("</style>")
    o.append('<rect class="bg" x="0" y="0" width="%d" height="%d"/>' % (WIDTH, HEIGHT))
    o.append('<text class="t title" x="%s" y="28">%s</text>' % (num(LEFT - 46), esc(title)))
    o.append('<text class="m" x="%s" y="48">%s</text>' % (num(LEFT - 46), esc(subtitle)))
    for i in range(1, nint + 1):
        v = amax * i / nint
        y = BASE - v * scale
        o.append('<line class="grid" x1="%s" y1="%s" x2="%s" y2="%s"/>' % (num(LEFT), num(y), num(WIDTH - RIGHT), num(y)))
        o.append('<text class="m" x="%s" y="%s" text-anchor="end">%s</text>' % (num(LEFT - 8), num(y + 4), tick_label(v)))
    o.append('<text class="m" x="%s" y="%s" text-anchor="end">0</text>' % (num(LEFT - 8), num(BASE + 4)))
    o.append('<line class="grid" x1="%s" y1="%s" x2="%s" y2="%s"/>' % (num(LEFT), num(BASE), num(WIDTH - RIGHT), num(BASE)))
    for i, (c, v) in enumerate(zip(cats, values)):
        cx = LEFT + slot * (i + 0.5)
        x0 = cx - bw / 2.0
        h = v * scale
        if v > 0:
            r = min(4.0, h)
            o.append('<path class="bar" d="M%s,%s V%s A%s,%s 0 0 1 %s,%s H%s A%s,%s 0 0 1 %s,%s V%s Z"/>' % (
                num(x0), num(BASE), num(BASE - h + r), num(r), num(r), num(x0 + r), num(BASE - h),
                num(x0 + bw - r), num(r), num(r), num(x0 + bw), num(BASE - h + r), num(BASE)))
        o.append('<text class="t" x="%s" y="%s" text-anchor="middle">%s</text>' % (num(cx), num(BASE - h - 6), commas(v)))
        o.append('<text class="m" x="%s" y="%s" text-anchor="middle">%s</text>' % (num(cx), num(BASE + 20), esc(c)))
    o.append('<text class="m" x="%s" y="%s" text-anchor="middle">%s</text>' % (
        num(LEFT + PLOT_W / 2.0), num(BASE + 44), esc(xtitle)))
    note = textwrap.wrap(NOTE + "tables/" + tablefile, 112)
    for j, ln in enumerate(note):
        o.append('<text class="m note" x="%s" y="%s">%s</text>' % (num(LEFT - 46), num(364 + 14 * j), esc(ln)))
    o.append("</svg>")
    return "\n".join(o) + "\n"


def main(argv):
    if len(argv) != 3:
        sys.stderr.write("usage: make_plots.py TABLEDIR OUTDIR\n")
        return 2
    tdir, out = argv[1], argv[2]
    if os.path.lexists(out):
        sys.stderr.write("make_plots.py: OUTDIR exists: %s\n" % out)
        return 2
    try:
        p = os.path.join(tdir, "failing-by-N.tsv")
        rows = read_table(p, ["N", "events", "failing"])
        evs = set(r[1] for r in rows)
        if len(evs) != 1:
            raise Problem("%s: the column 'events' is not the same on every row" % p)
        svg1 = chart("Failing events by the number of jets forced",
                     "events that read out of range or loop, of %s per N" % commas(to_int(evs.pop(), p)),
                     [r[0] for r in rows], [to_int(r[2], p) for r in rows], "N, jets forced", "failing-by-N.tsv")
        p = os.path.join(tdir, "failing-by-multiplicity.tsv")
        rows = read_table(p, ["n-N", "all"])
        svg2 = chart("Failing events by the number of particles above N",
                     "n - N: particles beyond the number of jets forced; all N together",
                     [r[0] for r in rows], [to_int(r[1], p) for r in rows], "n - N", "failing-by-multiplicity.tsv")
        p = os.path.join(tdir, "failing-by-band.tsv")
        rows = read_table(p, ["range_GeV", "all"])
        svg3 = chart("Failing events by the momentum range",
                     "momenta drawn evenly from each range; all N and multiplicities together",
                     ["%s GeV" % r[0] for r in rows], [to_int(r[1], p) for r in rows], "momentum range",
                     "failing-by-band.tsv")
    except Problem as e:
        sys.stderr.write("make_plots.py: %s\n" % e)
        return 1
    os.makedirs(out)
    for name, svg in (("failing-by-N.svg", svg1), ("failing-by-multiplicity.svg", svg2), ("failing-by-band.svg", svg3)):
        with open(os.path.join(out, name), "wb") as fh:
            fh.write(svg.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
