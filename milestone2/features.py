"""Skill vectorisation: TF-IDF plus dense skill embeddings.

Embedding backends
  * ``sbert`` - Sentence-BERT (optionally fine-tuned, see finetune.py). Needs the optional
                ``sentence-transformers`` package and a model download on first use.
  * ``lsa``   - TF-IDF + TruncatedSVD. Pure scikit-learn, works offline. Used automatically
                when Sentence-BERT is not installed or cannot be loaded.
"""
import logging
import re
import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion

from .catalog import CAREER_CATALOG, SKILL_ALIASES, norm_skill
from .config import SBERT_BASE_MODEL, SBERT_FINETUNED_DIR

log = logging.getLogger(__name__)


def sbert_available():
    try:
        import sentence_transformers  # noqa: F401
        return True
    except Exception:
        return False


def to_dense(matrix):
    """Module-level (picklable) sparse -> dense helper."""
    return matrix.toarray() if hasattr(matrix, "toarray") else np.asarray(matrix)


def taxonomy_terms():
    """Canonical skill names from the career taxonomy (used so every canonical skill has a vector)."""
    terms = {norm_skill(s) for info in CAREER_CATALOG.values() for s in info["skills"]}
    return sorted(terms | set(SKILL_ALIASES.values()))


def canonicalise(text):
    """Map every comma / semicolon separated skill to its canonical name ('JS' -> 'javascript')."""
    parts = [p.strip() for p in re.split(r"[,;]", str(text)) if p.strip()]
    return ", ".join(norm_skill(p) for p in parts) if parts else str(text).casefold()


class SkillEmbedder(BaseEstimator, TransformerMixin):
    """Turns skill text into dense vectors; falls back to LSA when SBERT is unavailable.

    Skills are first mapped to their canonical taxonomy name, so synonyms such as 'JS' and
    'JavaScript' get the same vector. Terms outside the taxonomy are embedded as they are.
    """

    def __init__(self, backend="auto", n_components=48, model_name=None, random_state=42):
        self.backend = backend
        self.n_components = n_components
        self.model_name = model_name
        self.random_state = random_state

    # -- helpers -----------------------------------------------------------------
    def _resolve_model_name(self):
        if self.model_name:
            return self.model_name
        if SBERT_FINETUNED_DIR.exists():
            return str(SBERT_FINETUNED_DIR)
        return SBERT_BASE_MODEL

    def _load_sbert(self):
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(self._resolve_model_name())

    # -- sklearn API -------------------------------------------------------------
    def fit(self, X, y=None):
        texts = [canonicalise(t) for t in X]
        self.backend_ = "lsa"
        if self.backend in ("auto", "sbert") and sbert_available():
            try:
                self._st = self._load_sbert()
                self.backend_ = "sbert"
            except Exception as exc:  # offline, missing weights, ...
                if self.backend == "sbert":
                    raise
                log.warning("Sentence-BERT unavailable (%s); using LSA embeddings.", exc)
        elif self.backend == "sbert":
            raise RuntimeError("sentence-transformers is not installed (pip install -r requirements-sbert.txt).")
        if self.backend_ == "lsa":
            self._tfidf = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"(?u)\b\w[\w+#.-]*\b")
            matrix = self._tfidf.fit_transform(texts + taxonomy_terms())
            k = max(2, min(self.n_components, matrix.shape[1] - 1, matrix.shape[0] - 1))
            self._svd = TruncatedSVD(n_components=k, random_state=self.random_state).fit(matrix)
        return self

    def transform(self, X):
        texts = [canonicalise(t) for t in X]
        if self.backend_ == "sbert":
            if getattr(self, "_st", None) is None:
                self._st = self._load_sbert()
            return np.asarray(self._st.encode(texts, normalize_embeddings=True, show_progress_bar=False))
        vectors = self._svd.transform(self._tfidf.transform(texts))
        norms = np.linalg.norm(vectors, axis=1, keepdims=True)
        return vectors / np.where(norms == 0, 1, norms)

    def __getstate__(self):
        state = self.__dict__.copy()
        state["_st"] = None  # never pickle the transformer weights; reload by name
        return state


def build_feature_union(embedding_backend="auto", n_components=48, max_features=800):
    """TF-IDF (word 1-2 grams) concatenated with the dense skill embedding."""
    return FeatureUnion([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, max_features=max_features,
                                  token_pattern=r"(?u)\b\w[\w+#.-]*\b")),
        ("embedding", SkillEmbedder(backend=embedding_backend, n_components=n_components)),
    ])


def multi_hot(skill_lists, vocabulary):
    """Multi-hot encoding of skill lists against a fixed vocabulary (taxonomy)."""
    index = {s.casefold(): i for i, s in enumerate(vocabulary)}
    matrix = np.zeros((len(skill_lists), len(vocabulary)), dtype=np.float32)
    for row, skills in enumerate(skill_lists):
        for skill in skills:
            col = index.get(str(skill).casefold())
            if col is not None:
                matrix[row, col] = 1.0
    return matrix


def experience_weight(years_ago, seniority=1.0, domain_relevance=1.0, half_life_years=3.0):
    """Configurable recency / seniority / domain-relevance weight for experience features."""
    recency = 0.5 ** (max(0.0, float(years_ago)) / half_life_years)
    return round(recency * float(seniority) * float(domain_relevance), 4)
