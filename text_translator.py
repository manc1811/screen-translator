"""Text-only translation service using VLM."""

from typing import List, Optional, Tuple
from openai import OpenAI
from config import Config


class TextTranslator:
    """Translates text using the VLM API."""

    SYSTEM_PROMPT = "You are a professional translator. Translate accurately and naturally. Return ONLY the translation."

    def __init__(self):
        self.client = OpenAI(
            base_url=Config.VLM_API_BASE_URL,
            api_key=Config.VLM_API_KEY,
        )
        self.model = Config.VLM_MODEL_NAME
        self._cache: dict[Tuple[str, str], str] = {}

    def _get_cached(self, text: str, direction: str) -> Optional[str]:
        """Check translation cache."""
        return self._cache.get((text.strip(), direction))

    def _set_cached(self, text: str, direction: str, translation: str):
        """Store in translation cache (LRU-style, max 256 entries)."""
        key = (text.strip(), direction)
        if len(self._cache) >= 256:
            # Remove oldest entry
            oldest = next(iter(self._cache))
            del self._cache[oldest]
        self._cache[key] = translation

    def translate(self, text: str, direction: str = "en_to_ja") -> Optional[str]:
        """
        Translate a single text string.

        Args:
            text: Text to translate
            direction: "en_to_ja" or "ja_to_en"

        Returns:
            Translated text or None if failed
        """
        if not text.strip():
            return ""

        cached = self._get_cached(text, direction)
        if cached is not None:
            return cached

        if direction == "en_to_ja":
            prompt = f"Translate this English text to Japanese. Return ONLY the translation, nothing else:\n\n{text}"
        else:
            prompt = f"Translate this Japanese text to English. Return ONLY the translation, nothing else:\n\n{text}"

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=512,
                temperature=0.1,
            )
            result = response.choices[0].message.content.strip()
            self._set_cached(text, direction, result)
            return result
        except Exception as e:
            print(f"Translation error: {e}")
            return None

    def translate_batch(self, texts: List[str], direction: str = "en_to_ja") -> List[Optional[str]]:
        """
        Translate multiple texts, using cache and parallel batch calls.

        Args:
            texts: List of texts to translate
            direction: "en_to_ja" or "ja_to_en"

        Returns:
            List of translated texts
        """
        if not texts:
            return []

        final_results = [""] * len(texts)

        # Check cache first, collect uncached texts
        uncached = []
        for i, t in enumerate(texts):
            if not t.strip():
                continue
            cached = self._get_cached(t, direction)
            if cached is not None:
                final_results[i] = cached
            else:
                uncached.append((i, t))

        if not uncached:
            return final_results

        # Split into chunks and translate in parallel
        from concurrent.futures import ThreadPoolExecutor, as_completed

        chunk_size = 10
        chunks = [uncached[i:i+chunk_size] for i in range(0, len(uncached), chunk_size)]

        def _translate_chunk(chunk: List[Tuple[int, str]]) -> List[Tuple[int, str, str]]:
            """Translate a chunk and return (orig_idx, orig_text, translation) tuples."""
            if direction == "en_to_ja":
                lang_instruction = "English to Japanese"
            else:
                lang_instruction = "Japanese to English"

            numbered_texts = "\n".join(f"{i+1}. {t}" for i, (_, t) in enumerate(chunk))
            prompt = f"""Translate these texts from {lang_instruction}.
Return ONLY the translations, numbered to match the input. No explanations.

{numbered_texts}"""

            try:
                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": self.SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    max_tokens=2048,
                    temperature=0.1,
                )
                result_text = response.choices[0].message.content.strip()
                translations = self._parse_numbered_response(result_text, len(chunk))
                return [(orig_idx, orig_text, trans) for (orig_idx, orig_text), trans in zip(chunk, translations)]
            except Exception as e:
                print(f"Batch translation error: {e}")
                return [(orig_idx, orig_text, None) for orig_idx, orig_text in chunk]

        max_workers = min(3, len(chunks))
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(_translate_chunk, chunk) for chunk in chunks]
            for future in as_completed(futures):
                for orig_idx, orig_text, trans in future.result():
                    final_results[orig_idx] = trans
                    if trans:
                        self._set_cached(orig_text, direction, trans)

        return final_results

    def _parse_numbered_response(self, response: str, expected_count: int) -> List[str]:
        """Parse a numbered response from the model."""
        lines = response.strip().split("\n")
        results = []

        current_text = []
        for line in lines:
            # Check if line starts with a number
            stripped = line.strip()
            if stripped and stripped[0].isdigit() and '.' in stripped[:4]:
                if current_text:
                    results.append(" ".join(current_text))
                # Remove the number prefix
                text = stripped.split('.', 1)[1].strip() if '.' in stripped else stripped
                current_text = [text]
            elif current_text:
                current_text.append(stripped)

        if current_text:
            results.append(" ".join(current_text))

        # Pad with empty strings if needed
        while len(results) < expected_count:
            results.append("")

        return results[:expected_count]
