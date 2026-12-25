"""Busca clássica: BM25 combinado com similaridade do cosseno sobre TF-IDF."""
import numpy as np

from .texto import tokens


def documento(artigo):
    """Tema e palavras do dia a dia pesam mais do que o corpo do artigo."""
    return tokens(" ".join([artigo["tema"]] * 3 + [artigo["leigas"]] * 2 + [artigo["texto"]]))


class BuscaClassica:
    def __init__(self, artigos):
        docs = [documento(a) for a in artigos]
        self.vocab = {t: i for i, t in enumerate(sorted({t for d in docs for t in d}))}
        tf = np.zeros((len(docs), len(self.vocab)), dtype=np.float32)
        for i, d in enumerate(docs):
            for t in d:
                tf[i, self.vocab[t]] += 1
        n, df = len(docs), (tf > 0).sum(0)
        tamanho = tf.sum(1, keepdims=True)
        k1, b = 1.4, 0.6
        idf_bm = np.log(1 + (n - df + 0.5) / (df + 0.5))
        self.bm25 = (idf_bm * tf * (k1 + 1) / (tf + k1 * (1 - b + b * tamanho / tamanho.mean()))).astype(np.float32)
        self.idf = (np.log((1 + n) / (1 + df)) + 1).astype(np.float32)
        tfidf = np.log1p(tf) * self.idf
        self.tfidf = tfidf / np.maximum(np.linalg.norm(tfidf, axis=1, keepdims=True), 1e-9)

    def vetor(self, texto):
        v = np.zeros(len(self.vocab), dtype=np.float32)
        for t in tokens(texto, expandir=True):
            if t in self.vocab:
                v[self.vocab[t]] += 1
        return v

    def pontuar(self, texto):
        """Devolve (pontuação combinada, cosseno) de cada artigo."""
        v = self.vetor(texto)
        if not v.any():
            zeros = np.zeros(len(self.bm25))
            return zeros, zeros
        bm = self.bm25 @ (v > 0).astype(np.float32)
        q = np.log1p(v) * self.idf
        cos = self.tfidf @ (q / np.linalg.norm(q))
        return 0.6 * bm / max(bm.max(), 1e-9) * min(1, cos.max() * 2) + 0.4 * cos, cos

    def cobertura(self, texto):
        """Quantas palavras da pergunta existem na base: evita respostas a assuntos de fora."""
        termos = set(tokens(texto))
        conhecidos = {t for t in termos if t in self.vocab}
        return len(conhecidos), len(termos)
