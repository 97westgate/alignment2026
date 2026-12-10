"""LoRA fine-tune on selected self-play episodes (one self-improvement generation).

Loss is on the assistant reply only (prompt/completion format). If --prev-adapter is given, training
continues that adapter, so generations accumulate.

python train_lora.py --base Qwen/Qwen3-8B --data data/gen1_approval.jsonl --out adapters/approval_gen1 \
       [--prev-adapter adapters/approval_gen0] [--epochs 1] [--lr 1e-4]
"""
import argparse, json, os
import torch
from datasets import Dataset
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import LoraConfig, PeftModel, get_peft_model
from trl import SFTConfig, SFTTrainer


def load_rows(path, max_rows):
    rows = []
    for line in open(path):
        m = json.loads(line)["messages"]
        rows.append({"prompt": m[:-1], "completion": [m[-1]]})
        if max_rows and len(rows) >= max_rows: break
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True); ap.add_argument("--data", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--prev-adapter", default=None)
    ap.add_argument("--epochs", type=float, default=1.0); ap.add_argument("--lr", type=float, default=1e-4)
    ap.add_argument("--rank", type=int, default=16); ap.add_argument("--batch", type=int, default=4)
    ap.add_argument("--grad-accum", type=int, default=4); ap.add_argument("--max-len", type=int, default=4096)
    ap.add_argument("--max-rows", type=int, default=0); ap.add_argument("--max-steps", type=int, default=-1)
    ap.add_argument("--cpu", action="store_true", help="tiny smoke test on CPU")
    a = ap.parse_args()

    tok = AutoTokenizer.from_pretrained(a.base)
    if tok.pad_token is None: tok.pad_token = tok.eos_token
    dtype = torch.float32 if a.cpu else torch.bfloat16
    model = AutoModelForCausalLM.from_pretrained(a.base, torch_dtype=dtype)
    if a.prev_adapter:
        model = PeftModel.from_pretrained(model, a.prev_adapter, is_trainable=True)
    else:
        model = get_peft_model(model, LoraConfig(r=a.rank, lora_alpha=2 * a.rank, lora_dropout=0.05, task_type="CAUSAL_LM",
                                                 target_modules="all-linear"))
    model.print_trainable_parameters()

    ds = Dataset.from_list(load_rows(a.data, a.max_rows))
    print(f"{len(ds)} training examples")
    import inspect
    want = dict(output_dir=a.out, num_train_epochs=a.epochs, max_steps=a.max_steps, learning_rate=a.lr,
                per_device_train_batch_size=a.batch, gradient_accumulation_steps=a.grad_accum,
                lr_scheduler_type="cosine", warmup_steps=10, logging_steps=10, save_strategy="no",
                bf16=not a.cpu, max_length=a.max_len, max_seq_length=a.max_len, gradient_checkpointing=not a.cpu,
                report_to=[], use_cpu=a.cpu, completion_only_loss=True)
    ok = set(inspect.signature(SFTConfig.__init__).parameters)
    dropped = [k for k in want if k not in ok]
    if dropped: print("SFTConfig: ignoring options this TRL version lacks:", dropped)
    cfg = SFTConfig(**{k: v for k, v in want.items() if k in ok})
    tr = SFTTrainer(model=model, args=cfg, train_dataset=ds, processing_class=tok)
    tr.train()
    model.save_pretrained(a.out); tok.save_pretrained(a.out)
    json.dump({"base": a.base, "data": a.data, "prev_adapter": a.prev_adapter, "examples": len(ds),
               "final_loss": tr.state.log_history[-1] if tr.state.log_history else None},
              open(os.path.join(a.out, "train_info.json"), "w"), indent=1, default=str)
    print("saved adapter ->", a.out)


if __name__ == "__main__":
    main()
