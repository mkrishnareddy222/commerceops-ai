import hashlib
import math
import re


class DeterministicEmbeddingFunction:
    dimensions = 384

    def __call__(self, input):
        texts = input if isinstance(input, list) else [input]
        return [self.embed(text) for text in texts]

    def embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            return vector

        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            for offset in range(3):
                position = int.from_bytes(digest[offset * 4 : offset * 4 + 4], "big")
                index = position % self.dimensions
                vector[index] += 1.0 if digest[offset] % 2 == 0 else -1.0

        norm = math.sqrt(sum(value * value for value in vector))
        if norm:
            vector = [value / norm for value in vector]
        return vector

    def embed_documents(self, input):
        texts = input if isinstance(input, list) else [input]
        return [self.embed(text) for text in texts]

    def embed_query(self, input):
        texts = input if isinstance(input, list) else [input]
        return [self.embed(text) for text in texts]

    def name(self) -> str:
        return "commerceops-deterministic"
