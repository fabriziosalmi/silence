import math
import random
import re
import string
import zlib


class SilenceRouter:
    def __init__(self):
        self.l2_calls = 0
        # slopless-disable-next-line VBC-007 -- simulated cost of hypothetical L2 calls, printed as an estimate
        self.cost = 0.0

        # L0: Regole deterministiche (Blacklist banale)
        self.blacklist = [r"drop table", r"alert\(1\)", r"<script>"]

    def l0_check(self, text):
        """Il Gatekeeper veloce (Regex)"""
        return any(re.search(pattern, text, re.IGNORECASE) for pattern in self.blacklist)

    def l1_check(self, text):
        """
        Il Tiny Model (Simulato).
        Un vero modello piccolo fatica con testo ofuscato o 'nonsense' grammaticale.
        Simuliamo che se il testo è 'strano', la confidence crolla.
        """
        # Simulazione: troppi caratteri speciali o parole senza senso -> L1 va in crisi.
        special_chars = sum(1 for c in text if not c.isalnum() and not c.isspace())
        ratio = special_chars / len(text) if text else 0

        if ratio > 0.2:
            return 0.4  # Confidence bassa -> Panico -> Chiama L2
        return 0.9  # Confidence alta -> Gestito

    def route(self, text):
        # STEP 1: L0
        if self.l0_check(text):
            return "BLOCKED_L0"

        # STEP 2: L1
        confidence = self.l1_check(text)
        if confidence > 0.8:
            return "HANDLED_L1"

        # STEP 3: L2 (FAILSAFE COSTOSO)
        self.l2_calls += 1
        # slopless-disable-next-line VBC-940 -- simulated cost of hypothetical L2 calls, printed as an estimate
        self.cost += 0.002  # Costo ipotetico per chiamata
        return "HANDLED_L2"


class SecureSilenceRouter(SilenceRouter):
    def calculate_entropy(self, text):
        """Calcola l'entropia di Shannon del testo. Rileva il caos."""
        if not text:
            return 0
        prob = [float(text.count(c)) / len(text) for c in dict.fromkeys(list(text))]
        entropy = -sum([p * math.log(p) / math.log(2.0) for p in prob])
        return entropy

    def compression_ratio(self, text):
        """
        Calcola quanto il testo è comprimibile.
        Il linguaggio umano si comprime bene. Il random noise no.
        Le ripetizioni ossessive (spam) si comprimono TROPPO bene.
        """
        if not text:
            return 0
        compressed = zlib.compress(text.encode())
        return len(compressed) / len(text)

    def route(self, text):
        # STEP 1: L0 (Standard)
        if self.l0_check(text):
            return "BLOCKED_L0"

        # --- NEW DEFENSE LAYER: ENTROPY GUARD (L0.5) ---
        entropy = self.calculate_entropy(text)

        # Soglia empirica: L'inglese normale sta tra 3.5 e 4.5.
        # L'offuscamento pesante o il random string sale sopra 4.8 o 5.0.
        if entropy > 4.8:
            return "SILENCED_ENTROPY"  # Drop packet. Non merita nemmeno L1.

        # --- NEW DEFENSE LAYER: COMPRESSION TRAP (L0.5) ---
        # Se qualcuno spamma "AAAAAAAAAAAA", ratio < 0.1
        comp_ratio = self.compression_ratio(text)
        if comp_ratio < 0.2:
            return "SILENCED_SPAM"

        # STEP 2: L1
        confidence = self.l1_check(text)
        if confidence > 0.8:
            return "HANDLED_L1"

        # STEP 3: L2 (Solo se passa tutti i gate)
        self.l2_calls += 1
        # slopless-disable-next-line VBC-940 -- simulated cost of hypothetical L2 calls, printed as an estimate
        self.cost += 0.002
        return "HANDLED_L2"


def generate_adversarial_payload():
    """Genera testo progettato per bypassare L0 e confondere L1"""
    # Strategia: "Leet speak" pesante e iniezione di rumore che non triggera le regex SQL
    base_words = ["Select", "User", "Data", "Password", "System", "Admin"]

    payload = []
    for _ in range(5):
        word = random.choice(base_words)
        # Offuscamento: S.e.l.e.c.t o S_e_l_e_c_t
        # Use more diverse characters to increase entropy
        obfuscated = "".join([c + random.choice(string.punctuation) for c in word])
        payload.append(obfuscated)

    return " ".join(payload)


if __name__ == "__main__":
    # Istanziamo il router
    router = SilenceRouter()
    secure_router = SecureSilenceRouter()

    # Check Normal English Entropy
    normal_text = "Select User Data Password System Admin"
    print(f"Normal Text: '{normal_text}'")
    print(f"Entropy: {secure_router.calculate_entropy(normal_text):.2f}")
    print(f"Ratio: {secure_router.compression_ratio(normal_text):.2f}")
    print("-" * 30)

    # TEST DI ATTACCO

    # TEST DI ATTACCO
    print("--- INIZIO ATTACCO ---")
    payloads = [generate_adversarial_payload() for _ in range(100)]

    for p in payloads:
        router.route(p)

    print("Risultato Attacco:")
    print(f"Chiamate L2 (LLM) forzate: {router.l2_calls}")
    print(f"Denaro bruciato: ${router.cost:.4f}")

    # TEST DI DIFESA
    print("\n--- ATTIVAZIONE SCUDI SILENCE ---")
    secure_router = SecureSilenceRouter()

    # Rieseguiamo lo stesso attacco
    for i, p in enumerate(payloads):
        if i < 5:
            entropy = secure_router.calculate_entropy(p)
            comp_ratio = secure_router.compression_ratio(p)
            print(f"Payload: {p[:30]}... | Entropy: {entropy:.2f} | Ratio: {comp_ratio:.2f}")
        res = secure_router.route(p)

    print("Risultato con Difesa:")
    print(f"Chiamate L2 (LLM) permesse: {secure_router.l2_calls}")
    print(f"Denaro bruciato: ${secure_router.cost:.4f}")
    if router.cost > 0:
        print(f"Risparmio: {((router.cost - secure_router.cost) / router.cost) * 100:.1f}%")
    else:
        print("Risparmio: N/A (Costo iniziale 0)")
