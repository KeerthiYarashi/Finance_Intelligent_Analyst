import os
import time
import logging
from langchain_ollama import ChatOllama
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate
from typing import Dict, Any, Optional
from dotenv import load_dotenv
from orchestration.usage_tracking import tracked_invoke, tracked_stream

logger = logging.getLogger(__name__)
load_dotenv()

class LLMGateway:
    """
    Gateway to the Language Model.
    Configurable provider/model via environment or init.
    """
    def __init__(self, provider: str = "groq", model: str = "qwen/qwen3.8-27b", temperature: float = 0.0):
        self.provider = os.getenv("LLM_PROVIDER", provider)
        self.model = os.getenv("LLM_MODEL", model)
        self.temperature = float(os.getenv("LLM_TEMPERATURE", temperature))
        self.max_tokens = int(os.getenv("LLM_MAX_TOKENS", "400"))
        self.summary_max_tokens = int(os.getenv("LLM_SUMMARY_MAX_TOKENS", "1600"))
        self.comparison_max_tokens = int(os.getenv("LLM_COMPARISON_MAX_TOKENS", "1200"))
        
        if self.provider == "ollama":
            self.llm = ChatOllama(model=self.model, temperature=self.temperature)
        elif self.provider == "groq":
            self.llm = ChatGroq(model=self.model, temperature=self.temperature, max_tokens=self.max_tokens)
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")

    def invoke_with_retry(self, prompt, max_tokens: int = None, retries: int = 2, delay: float = 3.0):
        invoker = self.llm
        if max_tokens and self.provider == "groq" and hasattr(invoker, "bind"):
            invoker = invoker.bind(max_tokens=max_tokens)
            
        for attempt in range(retries + 1):
            try:
                return tracked_invoke(invoker, prompt, provider=self.provider, model=self.model)
            except Exception as e:
                err_str = str(e)
                if ("429" in err_str or "rate_limit" in err_str.lower() or "too large" in err_str.lower()) and attempt < retries:
                    import re
                    wait_time = delay
                    m_min = re.search(r'(\d+)m([\d\.]+)s', err_str)
                    if m_min:
                        wait_time = int(m_min.group(1)) * 60 + float(m_min.group(2)) + 2.0
                    else:
                        m_sec = re.search(r'try again in ([\d\.]+)s', err_str)
                        if m_sec:
                            wait_time = float(m_sec.group(1)) + 2.0
                    logger.warning(f"Groq Rate Limit encountered (attempt {attempt+1}/{retries+1}). Backing off for {wait_time:.1f}s...")
                    time.sleep(wait_time)
                    delay *= 1.5
                else:
                    raise e

    def extract_calculation_plan(self, context: str, question: str) -> Dict[str, Any]:
        prompt_template = """
You are a deterministic calculation extractor. Your job is to extract numerical inputs from the provided context to answer the question.
You MUST output your response as valid JSON ONLY, without markdown formatting or code blocks.

Supported operations:
- percentage_change: requires 'old', 'new'
- percentage_growth: requires 'old', 'new'
- absolute_difference: requires 'old', 'new'
- ratio: requires 'numerator', 'denominator'
- percentage_of_total: requires 'part', 'total'
- margin: requires 'part', 'total'
- sum: requires 'v1', 'v2', etc.
- average: requires 'v1', 'v2', etc.
- cagr: requires 'start', 'end', 'years'

CRITICAL FINANCIAL EXTRACTION RULES:
1. Target Fiscal Period: Only extract numbers that strictly belong to the exact fiscal period (e.g. FY26 Q1, FY25 Q2) requested in the question.
2. Source Preference: Prefer values from 'Primary Financial Table' or 'Audited Report / Press Release' over 'Investor Presentation Slide' highlights.
3. Discrepancies: If numbers differ between a slide highlight and a primary table, always extract the primary financial table value.

Output Schema:
{{
  "operation": "<one of the supported operations>",
  "inputs": {{
    "<arg_name>": {{
      "value_str": "<exact string from text, e.g. '$25B'>",
      "metric": "<financial metric for this operand, e.g. revenue or operating income>",
      "period": "<exact fiscal period for this operand, e.g. FY26Q3>",
      "evidence_id": "<evidence_id from the SOURCE block, e.g. 'ev_123' if the context shows Document: doc and Source: SOURCE N>"
    }}
  }}
}}

If there is insufficient information in the context to perform the calculation, return:
{{
  "operation": "none",
  "inputs": {{}}
}}

Context:
{context}

Question:
{question}
"""
        prompt = ChatPromptTemplate.from_template(prompt_template)
        formatted_prompt = prompt.format(context=context, question=question)
        response = self.invoke_with_retry(formatted_prompt, max_tokens=800)
        text = response.content
        if isinstance(text, list):
            text = "".join(block.get("text", "") if isinstance(block, dict) else str(block) for block in text)
            
        import json
        import re
        
        try:
            start = text.find('{')
            end = text.rfind('}')
            if start != -1 and end != -1:
                return json.loads(text[start:end+1])
            return json.loads(text)
        except Exception:
            return {"operation": "none", "inputs": {}}

    def _build_grounded_prompt(
        self,
        context: str,
        question: str,
        calculation_result: Dict[str, Any] = None,
        conversation_history: Optional[str] = None,
        query_type: str = "FACTUAL"
    ) -> str:
        if query_type in ("CONCEPTUAL", "CONVERSATIONAL", "EXPLANATORY"):
            prompt_template = """
You are an intelligent financial analyst and AI research assistant.
Explain financial terms, reporting documents (such as press releases, 10-K, 10-Q, GAAP/non-GAAP), or general concepts clearly, comprehensively, and conversationally.
Connect your explanation directly to the provided document context and the conversation history where relevant.
"""
        else:
            prompt_template = """
You are a professional financial analyst. Answer the user's question accurately using verified facts from the provided context.
GUIDELINES:
1. Strict Temporal Grounding: Ensure every reported financial figure corresponds precisely to the fiscal period (quarter and fiscal year) requested in the question.
2. Source Hierarchy: Ground numerical facts in Primary Financial Tables and Audited Press Releases whenever available.
3. Abstention: If the context does not contain verified data for the requested fiscal period, state clearly that the evidence is insufficient rather than substituting a different reporting period.
4. Clean Formula Formatting: Write formulas and calculations in clean plain text using standard operators (e.g. `QoQ % Change = ((New - Old) / Old) × 100` or `((69.6 - 65.6) / 65.6) × 100 = 6.10%`). Do NOT use LaTeX delimiters (`$...$`, `$$...$$`) or LaTeX commands (`\frac`, `\text`, `\times`, `\approx`).
"""
        if query_type == 'SUMMARY':
            prompt_template += '''
DOCUMENT SUMMARY:
Summarize the actual contents of the supplied document or image evidence.
For screenshots and tables, describe the visible subject, column headings and supported entries.
Do not assume an uploaded image is an earnings report or invent a reporting period.
Give concise bullets covering the supported information; include financial metrics and business highlights when present.
Use the requested quarter's table column; older columns are comparisons, not current results.
Preserve units and distinguish GAAP, non-GAAP, reported growth and constant currency growth.
Cite SOURCE numbers and pages where available. Use only the supplied evidence.
For a requested comparison, cover both periods using their supplied sources and cite each side.
Do not perform an unnecessary calculation or fill missing metrics from conversation history.
Summarize available evidence even if some requested detail is missing; state specific gaps briefly.
Keep the complete response under 220 words. Do not claim to have inspected unprovided images.
'''
        if query_type == 'COMPARISON':
            prompt_template += '''
COMPARISON FORMAT:
Start with a compact table covering every requested period, including all quarters when requested.
For calculated measures, show the source operands and formula concisely. Preserve input precision.
Answer every requested measure before adding commentary. Keep the complete answer under 180 words.
For revenue and cloud comparisons, distinguish total company revenue, Microsoft Cloud revenue,
Microsoft Cloud year-over-year growth, and Azure and other cloud services year-over-year growth.
Include these measures when supported by the context. Do not substitute RPO or other unrelated metrics.
Keep year-over-year rates distinct from quarter-over-quarter changes. Cite the supporting sources.
Use only reported percentage changes unless a deterministic calculator result is supplied. Do not invent new growth calculations.
Finish with at most one short takeaway. Do not add a long introduction.
'''
        kwargs = {"context": context, "question": question}

        if conversation_history:
            prompt_template += """
Conversation History (prior dialogue for context, not independent financial evidence):
{conversation_history}
"""
            kwargs["conversation_history"] = conversation_history
        
        if calculation_result:
            if calculation_result.get("status") == "SUCCESS":
                import json
                prompt_template += """
A deterministic Python calculator has computed the exact result for you:
Operation: {calc_op}
Inputs: {calc_in}
Result: {calc_res} {calc_unit}
Formula: {calc_form}

Explain this result naturally in your answer using the cited evidence. Do not contradict the computed numerical result.
"""
                kwargs["calc_op"] = calculation_result.get("operation")
                kwargs["calc_in"] = json.dumps(calculation_result.get("normalized_inputs") or calculation_result.get("inputs"))
                kwargs["calc_res"] = calculation_result.get("exact_result", calculation_result.get("result"))
                kwargs["calc_unit"] = (calculation_result.get("currency")
                    if calculation_result.get("unit") == "absolute" and calculation_result.get("currency")
                    else calculation_result.get("unit"))
                kwargs["calc_form"] = calculation_result.get("formula")
            else:
                prompt_template += """
Note: A deterministic calculation was attempted but failed with status: {calc_status}. You may still attempt to answer if possible, but do not invent calculations.
"""
                kwargs["calc_status"] = calculation_result.get('status')

        prompt_template += """
Context:
{context}

Question:
{question}
"""
        prompt = ChatPromptTemplate.from_template(prompt_template)
        return prompt.format(**kwargs)

    def answer_token_budget(self, query_type):
        if query_type == 'SUMMARY':
            return max(self.max_tokens, self.summary_max_tokens)
        if query_type in ('COMPARISON', 'CALCULATION'):
            return max(self.max_tokens, self.comparison_max_tokens)
        return self.max_tokens

    def generate_evidence_grounded_answer(
        self, 
        context: str, 
        question: str, 
        calculation_result: Dict[str, Any] = None,
        conversation_history: Optional[str] = None,
        query_type: str = "FACTUAL"
    ) -> str:
        """
        Sends the grounded prompt to the LLM with short-term conversation memory and query-type awareness.
        """
        formatted_prompt = self._build_grounded_prompt(
            context=context,
            question=question,
            calculation_result=calculation_result,
            conversation_history=conversation_history,
            query_type=query_type
        )
        
        response = self.invoke_with_retry(formatted_prompt, max_tokens=self.answer_token_budget(query_type))
        
        # Handle different response types based on underlying langchain model
        answer_text = response.content
        if isinstance(answer_text, list):
            answer_text = "".join(
                block.get("text", "") if isinstance(block, dict) else str(block) 
                for block in answer_text
            )
            
        return answer_text

    def stream_evidence_grounded_answer(
        self, 
        context: str, 
        question: str, 
        calculation_result: Dict[str, Any] = None,
        conversation_history: Optional[str] = None,
        query_type: str = "FACTUAL"
    ):
        """
        Streams grounded answer tokens from LLM in real-time.
        """
        formatted_prompt = self._build_grounded_prompt(
            context=context,
            question=question,
            calculation_result=calculation_result,
            conversation_history=conversation_history,
            query_type=query_type
        )
        
        invoker = self.llm.bind(max_tokens=self.answer_token_budget(query_type)) if self.provider == 'groq' else self.llm
        for chunk in tracked_stream(invoker, formatted_prompt, provider=self.provider, model=self.model):
            content = chunk.content
            if isinstance(content, list):
                content = "".join(
                    block.get("text", "") if isinstance(block, dict) else str(block) 
                    for block in content
                )
            if content:
                yield content
