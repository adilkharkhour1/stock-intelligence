import json
import os
from openai import OpenAI

def generate_stock_brief(context: dict, model: str | None = None) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY is not configured. Add it to your local .env file.")
    client = OpenAI(api_key=api_key)
    model = model or os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
    system = (
        "You are a retail stock and inventory operations analyst. "
        "Give concise, evidence-based operational recommendations. "
        "Separate observed facts from hypotheses. Do not invent missing data. "
        "Prioritize actions by sales demand, stock exposure, and operational impact. "
        "Do not claim that stock should be moved if the source data does not support it."
    )
    user = (
        "Analyze this stock snapshot and provide: (1) executive summary, "
        "(2) 3-5 priority actions, (3) risks/data limitations, "
        "(4) questions requiring manager validation. "
        "Use clear retail operations language. Data follows:\n"
        + json.dumps(context, ensure_ascii=False, default=str)
    )
    response = client.responses.create(
        model=model,
        input=[{"role": "system", "content": system},
               {"role": "user", "content": user}],
        max_output_tokens=1200,
    )
    return response.output_text
