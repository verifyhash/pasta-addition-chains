#!/usr/bin/env python3
"""
Zero-trust standalone verifier for VerifyHash's 4 Pasta-curve (Pallas & Vesta)
constant-time addition chains:
  1. pallas_inv_253s_23m.acc  (276 ops = 253S + 23M, Pallas Fp / Vesta Fq p - 2)
  2. vesta_inv_253s_22m.acc   (275 ops = 253S + 22M, Vesta  Fp / Pallas Fq q - 2)
  3. pallas_sqrt_218s_21m.acc (239 ops = 218S + 21M, Pallas Fp / Vesta Fq (T-1)/2)
  4. vesta_sqrt_218s_20m.acc  (238 ops = 218S + 20M, Vesta  Fp / Pallas Fq (T-1)/2)

Starts strictly from {1}, verifies exact op counts, peak live registers,
100/100 random 255-bit modular checks per chain, and cross-checks every
corresponding *_steps.txt file.
"""
import random
import re
from pathlib import Path

P_PALLAS = 0x40000000000000000000000000000000224698FC094CF91B992D30ED00000001
P_VESTA  = 0x40000000000000000000000000000000224698FC0994A8DD8C46EB2100000001

TARGETS = [
    ("Pallas Fp / Vesta Fq inv (p - 2)",       "pallas_inv_253s_23m.acc",  "pallas_inv_steps.txt",  P_PALLAS, P_PALLAS - 2, 253, 23),
    ("Vesta  Fp / Pallas Fq inv (q - 2)",      "vesta_inv_253s_22m.acc",   "vesta_inv_steps.txt",   P_VESTA,  P_VESTA - 2,  253, 22),
    ("Pallas Fp / Vesta Fq sqrt ((T - 1)/2)",  "pallas_sqrt_218s_21m.acc", "pallas_sqrt_steps.txt", P_PALLAS, ((P_PALLAS - 1) // (1 << 32) - 1) // 2, 218, 21),
    ("Vesta  Fp / Pallas Fq sqrt ((T - 1)/2)", "vesta_sqrt_218s_20m.acc",  "vesta_sqrt_steps.txt",  P_VESTA,  ((P_VESTA - 1)  // (1 << 32) - 1) // 2, 218, 20),
]


def parse_acc(path: Path):
    cur_var = {"x": "x"}
    ssa_ops = []
    ssa_val = {"x": 1}
    n_sq = n_mul = step_id = 0
    last_dst = "x"

    for raw in path.read_text().splitlines():
        line = raw.split("//", 1)[0].split("#", 1)[0].strip()
        if not line:
            continue

        m = re.match(r"(\w+)\s*=\s*double\((\w+)\)", line)
        if m:
            dst, src = m.group(1), m.group(2)
            s_src = cur_var[src]
            step_id += 1
            s_dst = f"r{step_id}"
            ssa_ops.append((s_dst, s_src, s_src))
            ssa_val[s_dst] = ssa_val[s_src] * 2
            cur_var[dst] = s_dst
            last_dst = s_dst
            n_sq += 1
            continue

        m = re.match(r"(?:(\w+)\s*=\s*|return\s+)shift\((\w+),\s*(\d+)\)", line)
        if m:
            dst = m.group(1) or "__ret__"
            src, k = m.group(2), int(m.group(3))
            s_cur = cur_var[src]
            for _ in range(k):
                step_id += 1
                s_dst = f"r{step_id}"
                ssa_ops.append((s_dst, s_cur, s_cur))
                ssa_val[s_dst] = ssa_val[s_cur] * 2
                s_cur = s_dst
                n_sq += 1
            cur_var[dst] = s_cur
            last_dst = s_cur
            continue

        m = re.match(r"(?:(\w+)\s*=\s*|return\s+)add\(shift\((\w+),\s*(\d+)\),\s*(\w+)\)", line)
        if m:
            dst = m.group(1) or "__ret__"
            src, k, b = m.group(2), int(m.group(3)), m.group(4)
            s_cur = cur_var[src]
            for _ in range(k):
                step_id += 1
                s_dst = f"r{step_id}"
                ssa_ops.append((s_dst, s_cur, s_cur))
                ssa_val[s_dst] = ssa_val[s_cur] * 2
                s_cur = s_dst
                n_sq += 1
            sb = cur_var[b]
            step_id += 1
            s_dst = f"r{step_id}"
            ssa_ops.append((s_dst, s_cur, sb))
            ssa_val[s_dst] = ssa_val[s_cur] + ssa_val[sb]
            cur_var[dst] = s_dst
            last_dst = s_dst
            if s_cur == sb:
                n_sq += 1
            else:
                n_mul += 1
            continue

        m = re.match(r"(?:(\w+)\s*=\s*|return\s+)add\((\w+),\s*(\w+)\)", line)
        if m:
            dst = m.group(1) or "__ret__"
            a, b = m.group(2), m.group(3)
            sa, sb = cur_var[a], cur_var[b]
            step_id += 1
            s_dst = f"r{step_id}"
            ssa_ops.append((s_dst, sa, sb))
            ssa_val[s_dst] = ssa_val[sa] + ssa_val[sb]
            cur_var[dst] = s_dst
            last_dst = s_dst
            if sa == sb:
                n_sq += 1
            else:
                n_mul += 1
            continue

        raise ValueError(f"Unrecognized line in {path.name}: {line}")

    return ssa_ops, ssa_val, last_dst, n_sq, n_mul


def peak_live_regs(ops, final_var, input_var="x"):
    last_use = {final_var: len(ops)}
    for i, (dst, a, b) in enumerate(ops):
        last_use[a] = i
        last_use[b] = i
    live = {input_var}
    p_in = p_ssa = len(live)
    for i, (dst, a, b) in enumerate(ops):
        p_ssa = max(p_ssa, len(live | {dst}))
        live.add(dst)
        if last_use.get(a, -1) == i and a != dst:
            live.discard(a)
        if last_use.get(b, -1) == i and b != dst:
            live.discard(b)
        p_in = max(p_in, len(live))
    return p_in, p_ssa


def main():
    base = Path(__file__).parent
    rng = random.Random(0x7A57A)
    for title, acc_name, steps_name, P, E, exp_sq, exp_mul in TARGETS:
        ops, vals, final_var, n_sq, n_mul = parse_acc(base / acc_name)
        assert vals[final_var] == E, f"{acc_name} exponent mismatch!"
        assert n_sq == exp_sq and n_mul == exp_mul, f"{acc_name}: got {n_sq}S+{n_mul}M"

        p_in, p_ssa = peak_live_regs(ops, final_var)

        # 100 random 255-bit modular checks
        xs = [2, 3, 5, P - 1] + [rng.randrange(2, P - 1) for _ in range(96)]
        for x in xs:
            env = {"x": x}
            for dst, a, b in ops:
                env[dst] = (env[a] * env[b]) % P
            y = env[final_var]
            assert y == pow(x, E, P), f"{acc_name} pow mismatch!"
            if E == P - 2:
                assert (y * x) % P == 1

        # Cross-check steps_txt
        chain = [1]
        s_sq = s_mul = 0
        for raw in (base / steps_name).read_text().splitlines():
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            idx, i, j = map(int, line.split()[:3])
            assert idx == len(chain) and 0 <= i < len(chain) and 0 <= j < len(chain)
            chain.append(chain[i] + chain[j])
            if i == j:
                s_sq += 1
            else:
                s_mul += 1
        assert chain[-1] == E and s_sq == exp_sq and s_mul == exp_mul

        print(f"[PASS 100/100] {title}")
        print(f"    Files : {acc_name} & {steps_name}")
        print(f"    Ops   : {n_sq+n_mul} total = {n_sq} S + {n_mul} M | 0.80S+M={0.8*n_sq+n_mul:.2f} | 0.92S+M={0.92*n_sq+n_mul:.2f}")
        print(f"    Regs  : {p_in} (in-place, {p_in*32} B) / {p_ssa} (SSA, {p_ssa*32} B)")


if __name__ == "__main__":
    main()
