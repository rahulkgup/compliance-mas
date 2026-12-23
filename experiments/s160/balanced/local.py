"""Local greedy reader, with llama.cpp exact-prefix reuse and no conversation history."""

from pathlib import Path
from time import monotonic

from ..provenance import weight_identity
from .protocol import GRAMMAR, SEED, parse, require

WEIGHTS = {
    "qwen": "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e",
    "phi": "e4165e3a71af97f1b4820da61079826d8752a2088e313af0c7d346796c38eff5",
}


class Reader:
    def __init__(self, family, path):
        import llama_cpp

        require(weight_identity(Path(path)) == {"sha256": WEIGHTS[family]}, "Weights mismatch")
        self.engine = llama_cpp.Llama(
            model_path=str(path),
            n_ctx=512,
            n_threads=2,
            n_threads_batch=2,
            seed=SEED,
            verbose=False,
        )
        self.grammar = llama_cpp.LlamaGrammar.from_string(GRAMMAR, verbose=False)
        self.meta = {
            "family": family,
            "sha256": WEIGHTS[family],
            "llama_cpp": llama_cpp.__version__,
            "seed": SEED,
            "temperature": 0,
            "max_tokens": 24,
            "context": 512,
            "grammar": GRAMMAR,
        }
        self.calls = []

    def __call__(self, system, user):
        start = monotonic()
        response = self.engine.create_chat_completion(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=0,
            seed=SEED,
            grammar=self.grammar,
            max_tokens=24,
            repeat_penalty=1.0,
        )
        choice = response["choices"][0]
        require(choice["finish_reason"] == "stop", "Incomplete action")
        answer = choice["message"]["content"]
        parse(answer)
        self.calls.append(
            {
                "messages": [system, user],
                "raw": answer,
                "usage": response["usage"],
                "seconds": round(monotonic() - start, 4),
            }
        )
        return answer
