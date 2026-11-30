# Round <N> (<host>, <GPU>): <code family>

Probe `probes/<probe>.cpp`; case lists `cases/<rN>_cases.txt` (and `<rN>b_cases.txt` for reruns after a probe fix:
say which rows they supersede and why).

Files read this round: <list>.

## <ID> (new): <one-line statement in the library's terms>

`<file>` l.<a>–<b>: <mechanism, quoting the decisive line>.

| routine | case | result |
|---|---|---|
| <routine> | <inputs at the boundary> | **<wrong value>**, expected <value> |
| <routine> | <control: trigger removed> | OK (<error>) |

Reach: <who calls it with such inputs>.  Lean: `<theorem>` (`Model/<Name>.lean`).

## Read and clean, or covered by earlier findings

- <file>: <what was checked>.

## Lean

Theorems: <names>; `lean-check.sh` PASS, `mutate.py` <k>/<k> DETECTED.
