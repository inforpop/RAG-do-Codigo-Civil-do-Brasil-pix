"""Busca quântica SIMULADA em computador comum (vetor de estado com NumPy).

1. Cada artigo vira um vetor de 128 números (análise semântica latente) gravado nas
   amplitudes de 7 qubits.
2. O teste SWAP estima a fidelidade |<pergunta|artigo>|² a partir de medições (shots).
3. O algoritmo de Grover amplifica a probabilidade de medir os artigos mais parecidos.
4. Um circuito de rotações RY resume os alertas da análise de PDF num só índice.

A simulação reproduz a matemática dos circuitos; não há ganho de velocidade, porque o
processador continua sendo clássico.
"""
import math

import numpy as np

QUBITS = 7
SHOTS = 4096


def _porta_h(estado, qubit, n):
    e = np.moveaxis(estado.reshape([2] * n), qubit, 0)
    novo = np.stack([e[0] + e[1], e[0] - e[1]]) / math.sqrt(2)
    return np.moveaxis(novo, 0, qubit).reshape(-1)


def swap_exato(psi, phi):
    """Executa o circuito SWAP completo (1 auxiliar + 2 registradores) e devolve P(auxiliar=0)."""
    q = int(math.log2(len(psi)))
    n = 1 + 2 * q
    estado = np.kron(np.array([1.0, 0.0]), np.kron(psi, phi))
    estado = _porta_h(estado, 0, n)
    d = len(psi)
    metade = estado.reshape(2, d, d).copy()
    metade[1] = metade[1].T            # SWAP controlado: troca os registradores se auxiliar = 1
    estado = _porta_h(metade.reshape(-1), 0, n)
    return float((estado[: d * d] ** 2).sum())


def grover(n_estados, marcados):
    """Simula Grover. Devolve probabilidades finais, nº de qubits e de iterações."""
    qubits = max(1, math.ceil(math.log2(n_estados)))
    dim = 2 ** qubits
    amp = np.full(dim, 1 / math.sqrt(dim))
    m = len(marcados)
    if m == 0:
        return amp ** 2, qubits, 0
    iteracoes = max(1, round(math.pi / (4 * math.asin(math.sqrt(m / dim))) - 0.5))
    for _ in range(iteracoes):
        amp[marcados] *= -1            # oráculo
        amp = 2 * amp.mean() - amp     # difusor
    return amp ** 2, qubits, iteracoes


class BuscaQuantica:
    def __init__(self, classica, semente=None):
        self.classica = classica
        self.rng = np.random.default_rng(semente)
        x = classica.tfidf
        dim = 2 ** QUBITS
        k = min(dim, *x.shape)
        # SVD aleatorizada: rápida mesmo com os cerca de 2 mil artigos do texto completo.
        gerador = np.random.default_rng(7)
        y = x @ gerador.standard_normal((x.shape[1], min(k + 20, min(x.shape)))).astype(np.float32)
        for _ in range(3):
            y, _ = np.linalg.qr(x @ (x.T @ y))
        _, _, vt = np.linalg.svd(np.linalg.qr(y)[0].T @ x, full_matrices=False)
        self.base = vt[:k]
        self.estados = self._preparar(x @ self.base.T)

    @staticmethod
    def _preparar(m):
        m = np.atleast_2d(np.asarray(m, dtype=np.float64))
        if m.shape[1] < 2 ** QUBITS:
            m = np.pad(m, ((0, 0), (0, 2 ** QUBITS - m.shape[1])))
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-12)

    def estado(self, texto):
        v = self.classica.vetor(texto)
        p = (np.log1p(v) * self.classica.idf) @ self.base.T
        return None if np.linalg.norm(p) < 1e-6 else self._preparar(p)[0]

    def pontuar(self, texto, shots=SHOTS):
        """Fidelidade estimada por medições do teste SWAP para cada artigo."""
        psi = self.estado(texto)
        if psi is None:
            return np.zeros(len(self.estados)), None
        exata = np.clip((self.estados @ psi) ** 2, 0, 1)
        zeros = self.rng.binomial(shots, (1 + exata) / 2)
        return np.clip(2 * zeros / shots - 1, 0, 1), psi

    def amplificar(self, fidelidade, limite=8):
        corte = max(0.05, fidelidade.max() * 0.5)
        ordem = np.argsort(-fidelidade)[:limite]
        marcados = [int(i) for i in ordem if fidelidade[i] >= corte]
        prob, qubits, it = grover(len(fidelidade), marcados)
        contagens = self.rng.multinomial(SHOTS, prob / prob.sum())
        return {"marcados": marcados, "qubits": qubits, "iteracoes": it, "shots": SHOTS,
                "antes": 1 / len(prob), "depois": float(prob[marcados].sum()) if marcados else 0.0,
                "contagens": contagens}

    def indice_alerta(self, pesos):
        """Um qubit por alerta, girado por RY; mede-se a chance de ao menos um sair em 1."""
        if not pesos:
            return 0.0
        zero = 1.0
        for p in pesos:
            theta = 2 * math.asin(math.sqrt(p))
            zero *= math.cos(theta / 2) ** 2
        return float(self.rng.binomial(SHOTS, 1 - zero) / SHOTS)
