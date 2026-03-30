"""
Gemini AI Integration Module
Structures paper content into educational Colab notebook sections.
"""

import asyncio
import json
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

class NotebookCell(BaseModel):
    type: str = Field(description="Must be exactly 'markdown' or 'code'")
    content: str = Field(description="The cell content as a string")

class NotebookResponse(BaseModel):
    cells: list[NotebookCell]


async def generate_notebook_sections(
    metadata,
    paper_text: str,
    api_key: str,
    mode: str = "deep",
    audience: str = "graduate",
) -> list[dict]:
    """
    Use Gemini to generate notebook cell definitions.

    Returns:
        list of {"type": "markdown"|"code", "content": str}
    """
    client = genai.Client(api_key=api_key)

    prompt = _build_prompt(metadata, paper_text, mode, audience)

    max_retries = 3
    base_delay = 2
    models_to_try = ["gemini-3.1-flash-lite-preview", "gemini-3-flash-preview", "gemini-3.1-pro-preview"]

    for attempt in range(max_retries):
        try:
            model_name = models_to_try[attempt % len(models_to_try)]
            response = await client.aio.models.generate_content(
                model=model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.7,
                    top_p=0.95,
                    max_output_tokens=16_000,
                    response_mime_type="application/json",
                    response_schema=NotebookResponse,
                ),
            )

            parsed_response = NotebookResponse.model_validate_json(response.text)

            return [
                {
                    "type": "code" if cell.type == "code" else "markdown",
                    "content": cell.content,
                }
                for cell in parsed_response.cells
            ]

        except Exception as e:
            msg = str(e)
            if "API key" in msg or "403" in msg:
                raise ValueError("Invalid Gemini API key. Please check and try again.") from e
            
            # If it's a 503 or 429, retry with backoff and possibly a fallback model
            if "503" in msg or "429" in msg or "high demand" in msg.lower():
                if attempt < max_retries - 1:
                    await asyncio.sleep(base_delay * (2 ** attempt))
                    continue
            
            # If we've exhausted retries or it's a different error
            if attempt == max_retries - 1 or not ("503" in msg or "429" in msg or "high demand" in msg.lower()):
                raise RuntimeError(f"AI generation failed after {attempt + 1} attempts using {model_name}: {msg}") from e
                
    raise RuntimeError("AI generation failed: Max retries exceeded.")


# ── Prompt builder ──────────────────────────────────────────

_AUDIENCE_GUIDE = {
    "undergraduate": (
        "The target audience is undergraduate students. Use simple language, "
        "explain all technical terms, provide intuitive examples and analogies. "
        "Assume knowledge of basic calculus, linear algebra, and introductory programming."
    ),
    "graduate": (
        "The target audience is graduate students. You can assume knowledge of "
        "core ML/CS/Physics concepts, but still explain novel or non-standard techniques clearly."
    ),
    "researcher": (
        "The target audience is researchers familiar with the field. Focus on "
        "novel contributions, methodology details, and implementation nuances."
    ),
}


def _build_prompt(metadata, paper_text: str, mode: str, audience: str) -> str:
    mode_guide = (
        "Create a CONCISE notebook with 8-15 cells total. Focus on: overview, "
        "key contributions, main methodology, one core implementation example, "
        "and discussion questions."
        if mode == "summary"
        else "Create a COMPREHENSIVE notebook with 20-35 cells total. Cover: "
        "detailed introduction, all key concepts with explanations, mathematical "
        "formulations with LaTeX, multiple code implementations, experimental analysis, "
        "ablation studies if applicable, exercises for students, and critical discussion."
    )

    # Truncate paper text for context window
    max_paper = 40_000
    truncated = paper_text[:max_paper] + "\n[...text truncated...]" if len(paper_text) > max_paper else paper_text

    return f"""You are an expert educator creating a Google Colab notebook to help students understand a research paper.

## Paper Information
- **Title:** {metadata.title}
- **Authors:** {', '.join(metadata.authors)}
- **Categories:** {', '.join(metadata.categories)}
- **Abstract:** {metadata.abstract}

## Full Paper Text
{truncated}

## Instructions
{_AUDIENCE_GUIDE.get(audience, _AUDIENCE_GUIDE['graduate'])}

{mode_guide}

Create the notebook structural elements.

### Requirements:
1. **Markdown cells** should use proper Markdown formatting with headers (##, ###), bold, lists, and LaTeX math (use $...$ for inline and $$...$$ for display math).
2. **Code cells** MUST contain valid, runnable Python code with clear comments.
3. CRITICAL: You MUST generate actual `code` cells (where type='code'). Do NOT wrap Python code in Markdown backticks inside a `markdown` cell. The `content` of a `code` cell should be the raw Python code.
4. CRITICAL: You MUST include AT LEAST 3 `code` cells that implement the core mathematical algorithms, network architectures, or data processing steps described in the paper. 
5. Start with a "## 🎯 Learning Objectives" section listing what students will learn.
6. Include a "## 🔑 Key Concepts" section explaining fundamental concepts needed.
7. For mathematical content, write both the LaTeX notation AND an intuitive explanation.
8. Include practical code implementations that demonstrate the paper's key ideas. Provide synthetic or dummy data so the code runs out-of-the-box.
9. Add "## 💡 Exercise" sections with specific tasks for students.
10. Use matplotlib/numpy/scipy for visualizations where appropriate.
11. Each code cell should be self-contained or clearly reference prior cells.
12. Include print statements and visualizations so students can see outputs.
13. Add "## 🤔 Discussion Questions" at the end for classroom use.
14. Use emojis sparingly for section headers to make navigation easier.

### Code Guidelines:
- Use numpy, matplotlib, scipy, sklearn (commonly available in Colab)
- For deep learning papers: use PyTorch or TensorFlow with simplified examples
- Create toy/synthetic data to demonstrate concepts (don't rely on external datasets)
- Include visualization code to help students understand results
- Add type hints and docstrings to educational code"""
