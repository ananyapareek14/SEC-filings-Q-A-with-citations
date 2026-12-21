"""Smoke test: `python -m sec_qa.llm` makes one Gemini call."""

from google import genai

from sec_qa.config import load_config, require_env


def main() -> None:
    model = load_config().llm.dev_model
    client = genai.Client(api_key=require_env("GEMINI_API_KEY"))
    reply = client.models.generate_content(model=model, contents="Reply with the word: ready")
    print(f"{model}: {reply.text}")


if __name__ == "__main__":
    main()
