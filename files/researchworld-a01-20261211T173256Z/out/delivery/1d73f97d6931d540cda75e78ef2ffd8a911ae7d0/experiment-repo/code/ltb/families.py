"""Family (cluster) labels for the cluster bootstrap: organisation of the model."""
import re

_HELM = [("Amazon", "amazon"), ("Arctic", "snowflake"), ("Claude", "anthropic"), ("Command", "cohere"), ("DBRX", "databricks"),
         ("DeepSeek", "deepseek"), ("GPT", "openai"), ("Gemini", "google"), ("Gemma", "google"), ("Jamba", "ai21"),
         ("Llama", "meta"), ("Mistral", "mistral"), ("Mixtral", "mistral"), ("OLMo", "ai2"), ("PaLM", "google"),
         ("Palmyra", "writer"), ("Phi", "microsoft"), ("Qwen", "alibaba"), ("Solar", "upstage"), ("Yi", "01ai")]

def helm_family(name):
    for p, o in _HELM:
        if name.startswith(p): return o
    return name.split()[0].lower()

def olb_family(fullname, base=None):
    """Organisation of the base model when resolvable, else of the submission."""
    s = base if isinstance(base, str) and "/" in base else fullname
    return s.split("/")[0].lower()
