"""Published family (lineage) assignment rule. First matching pattern on the lower-cased full model name wins;
unmatched models form one family per organisation (the prefix before '/' or the first '_' for HELM).
The rule is deliberately name-based: it is leaky both ways (merges/fine-tunes carry other lineages; names mislead)."""
import re

OPENLLM_RULES = [
    ("qwen", r"qwen"), ("llama", r"llama|tulu|vicuna|alpaca"), ("mistral", r"mistral|mixtral|zephyr|openchat|openhermes|neuralbeagle"),
    ("gemma", r"gemma"), ("phi", r"(^|[/_-])phi[-_.0-9]"), ("yi", r"(^|[/_-])yi[-_.0-9]"), ("falcon", r"falcon"),
    ("granite", r"granite"), ("olmo", r"olmo"), ("eleuther", r"pythia|gpt-neo|gpt-j"), ("smollm", r"smollm"),
    ("deepseek", r"deepseek"), ("internlm", r"internlm"), ("command", r"c4ai|aya|command-r"), ("solar", r"solar"),
    ("minicpm", r"minicpm"), ("stablelm", r"stablelm|stable-code"), ("bloom", r"bloom"), ("opt", r"(^|/)opt-"),
]


def family_openllm(name):
    low = name.lower()
    for fam, pat in OPENLLM_RULES:
        if re.search(pat, low):
            return fam
    return "org:" + name.split("/")[0].lower()


def family_helm(name):
    org = name.split("_")[0].lower()
    return {"meta": "meta-llama", "google": "google", "openai": "openai", "anthropic": "anthropic", "mistralai": "mistral",
            "qwen": "qwen"}.get(org, org)
