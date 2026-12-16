"""Freeze the development cutoffs before reviewing any new scenes."""
import csv
from pathlib import Path

# These are single-reviewer labels on generated output, in stable order by
# decoded RGB hash. Review the crops without displaying the numerical scores.
LABELS={"dev":(97,[6,8,14,27,42,65,77,93],[24,25,29,38,41,46,47,49,69,82,96,97]),
        "check":(95,[19,20,28,31,46,66,70,83,85,86,91],[34,44,62])}

def candidates(row):
    x=lambda k:float(row[k])
    shape=x("gap")>=.08
    mouth=x("inside")>=.045
    light=x("ridge")>=6 and x("red_drop")>=3
    return dict(jaw=x("jaw")>=.02,small_jaw=x("jaw")>=.005,smile=x("smile")>=.55,
                gap=shape,area=mouth,ridge=x("ridge")>=6,light=light,
                band=x("band")>=.20,combined=shape and mouth and light)


def report(file):
    from hashlib import sha256
    with file.open() as stream:
        rows=list(csv.DictReader(stream))
    for group,(n,yes,unsure) in LABELS.items():
        subset=sorted((r for r in rows if r["group"]==group and r["status"]=="ok"),
                      key=lambda x:x["rgb"])
        if len(subset)!=n or sha256("".join(r["rgb"] for r in subset).encode()).hexdigest()!=DIGESTS[group]:
            raise ValueError(f"{group} has changed. Do a fresh visual review.")
        values=[candidates(row) for row in subset]
        print(group, "clear, absent, uncertain", len(yes), n-len(yes)-len(unsure), len(unsure))
        for key in values[0]:
            flags={i for i,v in enumerate(values,1) if v[key]}
            print(key,"identified",len(flags.intersection(yes)),
                  "false positives",len(flags.difference(yes+unsure)),
                  "ambiguous flagged",len(flags.intersection(unsure)))


DIGESTS={"dev":"2a29624ca8e8cb52db428b4cd159cdd825f751baea9317067d89ba34b8237710","check":"e248c487487bb2ce299c71aa056c97d3362ff4f7f7a64209f4594813a6af09b3"}
if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv",type=Path)
    report(parser.parse_args().csv)
