"""Chakkhu ចក្ខុ with ONNX Runtime: read Khmer + English text lines without PyTorch.

    pip install onnxruntime numpy pillow huggingface_hub

    from chakkhu_onnx import Chakkhu
    ocr = Chakkhu()                         # downloads muyleanging/Chakkhu-OCR-Khmer-ONNX (int8)
    ocr.read(["line.png"])                  # ["…"]
    ocr.read(["line.png"], confidence=True) # [("…", 0.98)]
    ocr.read(["line.png"], beam=0)          # fastest: CTC head only

It reads exactly like the PyTorch model: the decoder writes its 4 best guesses (beam search), the CTC draft
is added, every guess is scored by both heads (0.5 · CTC + 0.5 · decoder) and the best one wins.
Made by Ing Muyleang · Apache-2.0.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image

from khnormal import khnormal

PAD, BOS, EOS, UNK, BLANK = 0, 1, 2, 3, 4
HEIGHT, MAX_W = 64, 4096


def normalize(text: str) -> str:
    return " ".join(khnormal(text).split())


def edit_ratio(a: str, b: str) -> float:
    """Levenshtein distance / longer length (0 = same)."""
    if a == b:
        return 0.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1] / max(len(a), len(b))


def log_softmax_np(x):
    m = x.max(-1, keepdims=True)
    return x - m - np.log(np.exp(x - m).sum(-1, keepdims=True))


def ctc_logp(lp: np.ndarray, targets: list[list[int]]) -> np.ndarray:
    """Exact log P(target | picture) of the CTC head for SEVERAL targets at once, summed over all alignments
    (forward algorithm). lp: (T, V) log-probs of the real columns. Returns one number per target."""
    T, n = lp.shape[0], len(targets)
    S = 2 * max(1, max(len(t) for t in targets)) + 1   # at least 3 states (empty guesses too)
    ext = np.full((n, S), BLANK)
    last = np.zeros(n, int)                          # index of the last real state of each target
    for r, t in enumerate(targets):
        ext[r, 1:2 * len(t):2] = t
        last[r] = 2 * len(t)
    valid = np.arange(S)[None, :] <= last[:, None]
    skip = np.zeros((n, S), bool)                     # may jump over the blank before it
    skip[:, 2:] = (ext[:, 2:] != BLANK) & (ext[:, 2:] != ext[:, :-2])
    emit = lp[:, ext]                                 # (T, n, S)
    a = np.full((n, S), -np.inf)
    a[:, 0] = emit[0, :, 0]
    a[:, 1] = np.where(last >= 1, emit[0, :, 1], -np.inf)
    ninf1, ninf2 = np.full((n, 1), -np.inf), np.full((n, 2), -np.inf)
    for t in range(1, T):
        p1 = np.concatenate([ninf1, a[:, :-1]], 1)
        p2 = np.where(skip, np.concatenate([ninf2, a[:, :-2]], 1), -np.inf)
        with np.errstate(invalid="ignore"):
            a = np.logaddexp(np.logaddexp(a, p1), p2) + emit[t]
        a[~valid] = -np.inf
    r = np.arange(n)
    end = np.logaddexp(a[r, last], np.where(last >= 1, a[r, np.maximum(last - 1, 0)], -np.inf))
    too_short = np.array([len(t) > T for t in targets])
    return np.where(too_short, -np.inf, end)


def to_line(img: Image.Image) -> Image.Image:
    img = img.convert("L")
    w = max(16, round(img.width * HEIGHT / max(1, img.height)))
    img = img.resize((w, HEIGHT), Image.BILINEAR)
    return img if img.width <= MAX_W else img.resize((MAX_W, HEIGHT), Image.BILINEAR)


class Chakkhu:
    def __init__(self, repo: str = "muyleanging/Chakkhu-OCR-Khmer-ONNX", int8: bool = True, threads: int = 0):
        folder = Path(repo)
        if not folder.exists():
            from huggingface_hub import snapshot_download
            folder = Path(snapshot_download(repo))
        sfx = ".int8.onnx" if int8 else ".onnx"
        opt = ort.SessionOptions()
        if threads:
            opt.intra_op_num_threads = threads
        self.enc = ort.InferenceSession(str(folder / f"encoder{sfx}"), opt, providers=["CPUExecutionProvider"])
        self.dec = ort.InferenceSession(str(folder / f"decoder{sfx}"), opt, providers=["CPUExecutionProvider"])
        self.itos = json.loads((folder / "tokenizer.json").read_text(encoding="utf-8"))["vocab"]

    # ---- pieces --------------------------------------------------------------------------------
    def decode_ids(self, ids) -> str:
        return normalize("".join(self.itos[i] for i in ids if 5 <= i < len(self.itos)))

    def decoder(self, ids, memory, mem_pad):
        return self.dec.run(None, {"ids": ids, "memory": memory, "mem_pad": mem_pad})[0]

    @staticmethod
    def ctc_greedy(lp, n):
        seq, prev = [], None
        for t in lp[:n].argmax(-1).tolist():
            if t != prev and t != BLANK:
                seq.append(t)
            prev = t
        return seq

    def beam(self, memory, mem_pad, limits, k=4):
        """Batched decoder beam search (same rules as the PyTorch reader)."""
        B = memory.shape[0]
        mem, pad = np.repeat(memory, k, 0), np.repeat(mem_pad, k, 0)
        ids = np.full((B * k, 1), BOS, np.int64)
        score = np.full((B, k), -np.inf)
        score[:, 0] = 0
        finished = [[] for _ in range(B)]
        alive = np.ones(B, bool)
        for step in range(int(max(limits))):
            logp = self.decoder(ids, mem, pad)[:, -1].astype(np.float64)
            logp[:, [PAD, BOS, BLANK]] = -np.inf
            V = logp.shape[-1]
            cand = (score[:, :, None] + logp.reshape(B, k, V)).reshape(B, -1)
            top_idx = np.argpartition(-cand, 2 * k, -1)[:, : 2 * k]
            top_idx = np.take_along_axis(top_idx, np.argsort(-np.take_along_axis(cand, top_idx, -1), -1), -1)
            rows, new_ids, new_score = [], [], np.full((B, k), -np.inf)
            for b in range(B):
                kept = 0
                for j in top_idx[b]:
                    s = cand[b, j]
                    beam, tokn = divmod(int(j), V)
                    if s == -np.inf:
                        break
                    if tokn == EOS:
                        if alive[b]:
                            finished[b].append((ids[b * k + beam, 1:].tolist(), s))
                        continue
                    if kept < k:
                        rows.append(b * k + beam)
                        new_ids.append(tokn)
                        new_score[b, kept] = s
                        kept += 1
                while kept < k:
                    rows.append(b * k)
                    new_ids.append(PAD)
                    kept += 1
                best_alive = new_score[b].max()
                if (len(finished[b]) >= k and max(f[1] for f in finished[b]) >= best_alive) or step + 1 >= limits[b]:
                    alive[b] = False
            if not alive.any():
                break
            ids = np.concatenate([ids[rows], np.array(new_ids, np.int64)[:, None]], 1)
            score = np.where(alive[:, None], new_score, -np.inf)
        return [[f[0] for f in sorted(fs, key=lambda f: -f[1])[:k]] for fs in finished]

    def dec_logp(self, memory_b, pad_b, guesses):
        """Decoder log P(text + </s>) for each guess of ONE line."""
        L = max(1, max(len(g) for g in guesses))
        n = len(guesses)
        tgt = np.full((n, L), PAD, np.int64)
        for r, g in enumerate(guesses):
            tgt[r, : len(g)] = g
        dec_in = np.concatenate([np.full((n, 1), BOS, np.int64), tgt], 1)
        out = np.concatenate([tgt, np.full((n, 1), PAD, np.int64)], 1)
        out[np.arange(n), [len(g) for g in guesses]] = EOS
        lp = self.decoder(dec_in, np.repeat(memory_b, n, 0), np.repeat(pad_b, n, 0))
        tok = np.take_along_axis(lp, out[..., None], -1)[..., 0]
        return (tok * (out != PAD)).sum(1)

    # ---- reading -------------------------------------------------------------------------------
    def read(self, images, beam: int = 4, lam: float = 0.5, batch: int = 16, confidence: bool = False):
        """images: file paths or PIL images, one text line each."""
        lines = [to_line(Image.open(i) if isinstance(i, (str, Path)) else i) for i in images]
        order = sorted(range(len(lines)), key=lambda k: lines[k].width)
        out, conf = [""] * len(lines), [0.0] * len(lines)
        for s in range(0, len(order), batch):
            idx = order[s:s + batch]
            part = [lines[k] for k in idx]
            W = (max(im.width for im in part) + 7) // 8 * 8
            x = np.ones((len(part), 1, HEIGHT, W), np.float32)
            for j, im in enumerate(part):
                x[j, 0, :, : im.width] = np.asarray(im, np.float32) / 255
            w = np.array([im.width for im in part], np.int64)
            memory, mem_pad, ctc, lens = self.enc.run(None, {"images": x, "widths": w})
            drafts = [self.ctc_greedy(ctc[j], lens[j]) for j in range(len(part))]
            if beam:
                limits = [int(1.5 * len(d)) + 4 for d in drafts]
                beams = self.beam(memory, mem_pad, limits, beam)
                ids = []
                for j, (bs, d) in enumerate(zip(beams, drafts)):
                    g = [list(b) for b in bs]
                    if d not in g:
                        g.append(d)
                    dl = self.dec_logp(memory[j:j + 1], mem_pad[j:j + 1], g)
                    cl = ctc_logp(ctc[j, : lens[j]], g)
                    ids.append(g[int(np.argmax([lam * c + (1 - lam) * d_ for c, d_ in zip(cl, dl)]))])
            else:
                ids = drafts
            for j, (k, i) in enumerate(zip(idx, ids)):
                out[k] = self.decode_ids(i)
                if confidence:
                    agree = 1 - edit_ratio(out[k], self.decode_ids(drafts[j]))
                    best = np.exp(ctc[j, : lens[j]].max(-1)).mean()
                    conf[k] = round(float(agree * best), 3)
        return list(zip(out, conf)) if confidence else out


if __name__ == "__main__":
    import sys
    ocr = Chakkhu(sys.argv[1] if len(sys.argv) > 2 else "muyleanging/Chakkhu-OCR-Khmer-ONNX")
    for path, (text, c) in zip(sys.argv[-1:], ocr.read(sys.argv[-1:], confidence=True)):
        print(f"{c:.2f}  {text}")
