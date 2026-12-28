import os
import time
from typing import Optional, List, Union
from PIL import Image
from config import DEFAULT_MODEL, MODEL_CANDIDATES, SYSTEM_PROMPTS

class GeminiSolver:
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        env_candidates = [
            ".env",
            os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"),
        ]
        if not self.api_key:
            for env_path in env_candidates:
                if os.path.exists(env_path):
                    try:
                        with open(env_path, "r", encoding="utf-8") as f:
                            for line in f:
                                if line.startswith("GEMINI_API_KEY="):
                                    self.api_key = line.split("=", 1)[1].strip()
                                    break
                    except Exception:
                        pass
                if self.api_key:
                    break
        self.client = None
        self._init_client()

    def _init_client(self):
        if self.api_key:
            try:
                import warnings
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", category=FutureWarning)
                    import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self.client = genai
            except Exception as e:
                print(f"[Warning] Failed to configure Gemini API: {e}")

    def set_api_key(self, api_key: str):
        self.api_key = api_key.strip()
        self._init_client()

    def build_system_instruction(self, category: str, language: str = "Auto") -> str:
        """Builds the system prompt, enforcing a specific coding language when selected."""
        system_instruction = SYSTEM_PROMPTS.get(category, SYSTEM_PROMPTS.get("hitbullseye", SYSTEM_PROMPTS["dsa"]))
        if language and language != "Auto":
            if category in ("dsa", "fullstack"):
                system_instruction += (
                    f"\nIMPORTANT: Write the complete solution strictly in {language}. "
                    f"Output ONLY raw executable {language} code with zero comments."
                )
            elif category == "auto_photo":
                system_instruction += (
                    f"\nIMPORTANT: If the question is a coding problem, write the complete solution strictly in {language} "
                    f"and output ONLY raw executable {language} code with zero comments."
                )
        return system_instruction

    def solve(
        self, 
        category: str = "hitbullseye", 
        user_prompt: str = "", 
        images: Optional[Union[Image.Image, List[Image.Image]]] = None,
        progress_cb=None,
        language: str = "Auto"
    ) -> tuple[str, str, float]:
        """
        Submits the coding or test question (image(s) and/or text) to Google Gemini.
        Returns: (solution_text, model_name, duration_seconds)
        """
        if not self.api_key:
            return (
                "[!] Gemini API Key not set!\n\n"
                "Please get a free API key from Google AI Studio:\n"
                "https://aistudio.google.com/\n\n"
                "It is automatically loaded from your local .env file.",
                "None",
                0.0
            )

        system_instruction = self.build_system_instruction(category, language)

        contents = []
        if images is not None:
            if isinstance(images, list):
                contents.extend(images)
            else:
                contents.append(images)

        prompt_text = user_prompt.strip()
        if not prompt_text:
            if category in ("hitbullseye", "mcq"):
                prompt_text = (
                    "Please analyze this test question and options from the screenshot. "
                    "Identify the single correct answer and provide quick steps/reasons."
                )
            elif category == "auto_photo":
                prompt_text = "Analyze the captured question photo and search/solve it accurately."
            elif language and language != "Auto" and category in ("dsa", "fullstack"):
                prompt_text = f"Please analyze this coding question and provide the complete, optimal solution in {language}."
            else:
                prompt_text = "Please analyze this coding question and provide the complete, optimal solution."
        contents.append(prompt_text)

        last_error = ""
        start_time = time.time()

        for model_name in MODEL_CANDIDATES:
            try:
                if progress_cb:
                    progress_cb(f"Contacting {model_name}...")
                model = self.client.GenerativeModel(
                    model_name=model_name,
                    system_instruction=system_instruction
                )
                response = model.generate_content(contents)
                duration = time.time() - start_time
                if response and response.text:
                    return response.text, model_name, duration
            except Exception as e:
                err_str = str(e)
                if "429" in err_str:
                    last_error = f"{model_name} rate limit reached. Rotating to next model..."
                elif "404" in err_str:
                    last_error = f"{model_name} not available. Rotating..."
                else:
                    last_error = err_str
                continue

        duration = time.time() - start_time
        return f"Error contacting Gemini API: {last_error}", "Failed", duration
