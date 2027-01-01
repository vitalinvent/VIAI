from __future__ import annotations

import time

from ..models import TestResult


def lora_micro_test(test_id: str, steps: int = 80, batch_size: int = 64) -> TestResult:
    """Train a true low-rank adapter on a synthetic frozen linear base model."""
    try:
        import torch  # type: ignore
    except Exception:
        return TestResult(test_id, "SKIP", {}, "Для LoRA micro benchmark нужен PyTorch.")
    device = torch.device("cuda:0" if torch.cuda.is_available() else "cpu")
    torch.manual_seed(42)
    dim, rank, samples = 128, 8, 2048
    try:
        base = torch.nn.Linear(dim, dim, bias=False, device=device)
        base.requires_grad_(False)
        with torch.no_grad():
            target_a = torch.randn(rank, dim, device=device) * 0.03
            target_b = torch.randn(dim, rank, device=device) * 0.03
            inputs = torch.randn(samples, dim, device=device)
            targets = base(inputs) + (inputs @ target_a.T) @ target_b.T
        adapter_a = torch.nn.Parameter(torch.randn(rank, dim, device=device) * 0.01)
        adapter_b = torch.nn.Parameter(torch.zeros(dim, rank, device=device))
        optimizer = torch.optim.AdamW([adapter_a, adapter_b], lr=0.03)
        scale = 2.0
        with torch.no_grad():
            initial = torch.mean((base(inputs[:batch_size]) - targets[:batch_size]) ** 2).item()
        start = time.perf_counter()
        used_samples = 0
        for step in range(max(20, steps)):
            index = torch.randint(0, samples, (batch_size,), device=device)
            x, y = inputs[index], targets[index]
            prediction = base(x) + scale * (x @ adapter_a.T) @ adapter_b.T
            loss = torch.mean((prediction - y) ** 2)
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            optimizer.step()
            used_samples += batch_size
        if device.type == "cuda":
            torch.cuda.synchronize(device)
        elapsed = time.perf_counter() - start
        with torch.no_grad():
            final = torch.mean((base(inputs[:batch_size]) + scale * (inputs[:batch_size] @ adapter_a.T) @ adapter_b.T - targets[:batch_size]) ** 2).item()
        return TestResult(test_id, "PASS", {
            "samples_per_sec": used_samples / max(elapsed, 1e-9), "steps": max(20, steps),
            "batch_size": batch_size, "rank": rank, "device": str(device),
            "initial_loss": initial, "final_loss": final, "loss_reduction": (initial - final) / max(initial, 1e-12),
        }, "Synthetic LoRA adapter training over a frozen base linear layer. Measures low-rank optimizer throughput; not a pretrained transformer fine-tune quality score.", elapsed)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {}, f"LoRA micro benchmark failed: {type(exc).__name__}: {exc}", time.perf_counter() - start if 'start' in locals() else 0.0)


def qlora_test(test_id: str, model_name: str = "Qwen/Qwen3-0.6B", steps: int = 3) -> TestResult:
    """Optional actual 4-bit QLoRA run; downloads the selected HF model on first use."""
    start = time.perf_counter()
    try:
        import torch  # type: ignore
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig  # type: ignore
        from peft import LoraConfig, get_peft_model, TaskType  # type: ignore
        import bitsandbytes  # noqa: F401  # type: ignore
    except Exception as exc:
        return TestResult(test_id, "SKIP", {}, f"QLoRA dependencies unavailable (torch/transformers/peft/bitsandbytes): {type(exc).__name__}: {exc}")
    if not torch.cuda.is_available():
        return TestResult(test_id, "SKIP", {}, "QLoRA 4-bit benchmark requires a CUDA-compatible GPU and bitsandbytes support.")
    try:
        print(f"Загружается Hugging Face model {model_name} (если отсутствует в кеше, будет скачан)...")
        tokenizer = AutoTokenizer.from_pretrained(model_name)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        quant = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.float16,
            bnb_4bit_use_double_quant=True,
        )
        model = AutoModelForCausalLM.from_pretrained(
            model_name, quantization_config=quant, device_map="auto", torch_dtype=torch.float16,
        )
        config = LoraConfig(
            r=8, lora_alpha=16, lora_dropout=0.05,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
            task_type=TaskType.CAUSAL_LM,
        )
        model = get_peft_model(model, config)
        model.train()
        texts = [
            "Instruction: Explain one benefit of batching in inference servers. Answer: Higher accelerator utilization.",
            "Instruction: Explain why a vector index is useful. Answer: It accelerates similarity retrieval.",
            "Instruction: Name a common CPU bottleneck. Answer: Memory bandwidth.",
            "Instruction: What does KV cache store? Answer: Previously computed attention keys and values.",
        ] * 2
        encoded = tokenizer(texts, return_tensors="pt", padding=True, truncation=True, max_length=128)
        device = next(model.parameters()).device
        input_ids = encoded["input_ids"].to(device)
        attention_mask = encoded["attention_mask"].to(device)
        optimizer = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=2e-4)
        start = time.perf_counter()
        tokens_seen = 0
        for _ in range(max(1, steps)):
            output = model(input_ids=input_ids, attention_mask=attention_mask, labels=input_ids)
            optimizer.zero_grad(set_to_none=True)
            output.loss.backward()
            optimizer.step()
            tokens_seen += int(attention_mask.sum().item())
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        return TestResult(test_id, "PASS", {
            "tokens_per_sec": tokens_seen / max(elapsed, 1e-9), "tokens_seen": tokens_seen,
            "steps": max(1, steps), "model": model_name, "quantization": "4-bit NF4",
            "trainable_parameters": sum(p.numel() for p in model.parameters() if p.requires_grad),
            "gpu_name": torch.cuda.get_device_name(0),
        }, "Actual Hugging Face Qwen3-0.6B QLoRA mini run (4-bit NF4 + PEFT LoRA); tiny synthetic corpus, performance test only, not a model-quality benchmark.", elapsed)
    except Exception as exc:
        return TestResult(test_id, "FAIL", {"model": model_name}, f"QLoRA run failed: {type(exc).__name__}: {exc}", time.perf_counter() - start)
