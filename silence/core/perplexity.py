import math
from collections import defaultdict, Counter
import re

class PerplexityGuard:
    """
    Guards against 'grammatically correct nonsense' (Chomsky Paradox)
    using a lightweight N-gram model (Trigrams).
    """

    def __init__(self, n: int = 3):
        self.n = n
        self.ngrams = defaultdict(Counter)
        self.context_counts = Counter()
        self.vocab = set()
        self.total_ngrams = 0
        
        # Initialize with a small default corpus of common English structure
        # This is a tiny seed. In production, this should be loaded from a larger file.
        self._train_default_corpus()

    def _tokenize(self, text: str) -> list[str]:
        """Simple tokenization."""
        text = text.lower()
        # Keep only alphanumeric and spaces
        text = re.sub(r'[^a-z0-9\s]', '', text)
        return text.split()

    def _train_default_corpus(self):
        """Trains the model on a small embedded corpus."""
        corpus = [
            "the quick brown fox jumps over the lazy dog",
            "i would like to order a pizza please",
            "what is the weather like today",
            "show me the latest news",
            "select all users from the database",
            "delete this file immediately",
            "how do i reset my password",
            "system status is normal",
            "connection established successfully",
            "error processing request",
            "please try again later",
            "the user is not authorized",
            "access denied for this resource",
            "create a new account",
            "login with your credentials",
            "search for a product",
            "add to cart and checkout",
            "payment method rejected",
            "contact support for help",
            "download the application now"
        ]
        for sentence in corpus:
            self.train(sentence)

    def train(self, text: str):
        """Updates the N-gram model with new text."""
        tokens = self._tokenize(text)
        if len(tokens) < self.n:
            return

        # Pad with start/end tokens? For simplicity, we skip padding here
        # and just count internal n-grams.
        
        for i in range(len(tokens) - self.n + 1):
            gram = tuple(tokens[i : i + self.n])
            context = gram[:-1]
            word = gram[-1]
            
            self.ngrams[context][word] += 1
            self.context_counts[context] += 1
            self.vocab.add(word)
            self.total_ngrams += 1

    def calculate_perplexity(self, text: str) -> float:
        """
        Calculates the perplexity of the text.
        Higher perplexity = more "confusing" or unlikely text.
        """
        tokens = self._tokenize(text)
        if len(tokens) < self.n:
            return 0.0 # Too short to judge

        log_prob_sum = 0.0
        N = 0

        for i in range(len(tokens) - self.n + 1):
            gram = tuple(tokens[i : i + self.n])
            context = gram[:-1]
            word = gram[-1]
            
            # Smoothing (Laplace)
            vocab_size = len(self.vocab) + 1 # +1 for unknown
            count = self.ngrams[context][word]
            context_count = self.context_counts[context]
            
            prob = (count + 1) / (context_count + vocab_size)
            log_prob_sum += math.log(prob)
            N += 1

        if N == 0:
            return 0.0

        # Perplexity = exp(-1/N * sum(log(P)))
        perplexity = math.exp(-1/N * log_prob_sum)
        return perplexity
