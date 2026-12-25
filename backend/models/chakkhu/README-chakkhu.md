---
license: apache-2.0
language:
- km
- en
library_name: onnx
pipeline_tag: image-to-text
base_model: muyleanging/Chakkhu-OCR-Khmer
tags:
- ocr
- khmer
- onnx
- int8
- text-recognition
---

# Chakkhu-OCR-Khmer-ONNX ចក្ខុ

The ONNX version of [**Chakkhu-OCR-Khmer**](https://huggingface.co/muyleanging/Chakkhu-OCR-Khmer): reads
**Khmer and English text lines** from pictures with **ONNX Runtime only** (no PyTorch). It runs on a CPU, in
apps, and is ready for phones and the browser (onnxruntime-web). Made by **Ing Muyleang**.

| File | Size | What |
|---|---|---|
| `encoder.int8.onnx` | 26 MB | line picture → memory + CTC letters (8-bit weights) |
| `decoder.int8.onnx` | 13 MB | writes one Khmer cluster per step (8-bit weights) |
| `encoder.onnx`, `decoder.onnx` | 51 + 25 MB | the same in fp32 (exactly like PyTorch) |
| `tokenizer.json` | | 3,402 tokens: Khmer clusters, Latin, digits, punctuation |
| `preprocessor_config.json` | | how to prepare a line picture |
| `chakkhu_onnx.py`, `khnormal.py` | | the reader (numpy + onnxruntime) and Khmer normalization |

All axes are **dynamic**: batch, line width (16 – 4,096 px at height 64) and text length.

## Same answers as PyTorch

Tested on 300 KHOB lines (50 from every task, never trained on), on a laptop CPU, reading with beam 4 + CTC check
(version full6, 2026-11-19):

| Reader | CER ↓ | same text as PyTorch | ms / line |
|---|---|---|---|
| PyTorch (Chakkhu-OCR-Khmer, full6, reader only) | 4.25% | 100% | 185 |
| ONNX fp32 | 4.25% | **100%** | ~200 |
| **ONNX int8** | **4.18%** | 97.3% | ~200 |
| ONNX int8, CTC only (`beam=0`) | 4.40% | 79% | **~23** |

Raw numbers differ from PyTorch by at most 0.00005. Int8 changes a few lines, but not the overall error rate.
These 300 lines are harder than KHOB on average (more street lines); on all 4,018 lines the PyTorch reader makes 3.89%
errors (the previous version's ONNX files matched PyTorch on all 4,018 lines too: fp32 3.90%, int8 3.91%).
The **Khmer word checker** (3.60% with PyTorch) is in [Chakkhu-OCR-Khmer](https://huggingface.co/muyleanging/Chakkhu-OCR-Khmer)
(`checker/`); it needs the PyTorch reader for now.

## Use it

```bash
pip install onnxruntime numpy pillow huggingface_hub
```

```python
import sys
from huggingface_hub import snapshot_download
folder = snapshot_download("muyleanging/Chakkhu-OCR-Khmer-ONNX"); sys.path.insert(0, folder)
from chakkhu_onnx import Chakkhu

ocr = Chakkhu(folder)                          # int8; Chakkhu(folder, int8=False) for fp32
print(ocr.read(["line.png"]))                  # one picture = one text line
print(ocr.read(["line.png"], confidence=True)) # [("…", 0.98)]
print(ocr.read(["line.png"], beam=0))          # fastest: CTC head only
```

**Own code / other languages** (`preprocessor_config.json`): grey picture, height 64 px, width keeps the
shape, values / 255. Pad a batch on the right with 1.0 (white) and pass the real widths.

| Graph | Inputs | Outputs |
|---|---|---|
| encoder | `images` float (B, 1, 64, W) · `widths` int64 (B) | `memory` (B, 2·W/8, 320) · `mem_pad` bool · `ctc_logp` (B, W/8, 3402) · `lens` int64 |
| decoder | `ids` int64 (B, L), starts with `<s>`=1 · `memory` · `mem_pad` | `logp` (B, L, 3402): log-probs of the next cluster |

Tokens: `<pad>` 0, `<s>` 1, `</s>` 2, `<unk>` 3, `<blank>` 4 (CTC). Greedy CTC = best token per column,
repeats merged, blanks removed. Best quality = decoder beam search (4) + CTC draft, every guess scored
`0.5 · log P_CTC + 0.5 · log P_decoder` (see `chakkhu_onnx.py`).

Whole pages need a line finder first: the [demo](https://huggingface.co/spaces/muyleanging/Chakkhu-OCR-Demo)
has one, and a free API.

## Model

Same weights as Chakkhu-OCR-Khmer: CNN + Transformer encoder (6 layers) + CTC head + cluster decoder (3 layers),
18.6M parameters. Results, training data and figures: see the
[main model card](https://huggingface.co/muyleanging/Chakkhu-OCR-Khmer). Training data:
[Chakkhu-OCR-Khmer-Data](https://huggingface.co/datasets/muyleanging/Chakkhu-OCR-Khmer-Data). Int8: dynamic 8-bit weights for all
matrix products; the small CNN stays fp32. Exported with `torch.onnx` (opset 18).

## Citation

```bibtex
@misc{ing2026chakkhu,
  author       = {Ing, Muyleang},
  title        = {Chakkhu: A Small Khmer and English Text-Line OCR Model with Line Confidence},
  year         = {2026},
  publisher    = {Hugging Face},
  howpublished = {\url{https://huggingface.co/muyleanging/Chakkhu-OCR-Khmer}}
}
```

## License

Apache-2.0. Made by **Ing Muyleang**. Please credit "Chakkhu by Ing Muyleang".
