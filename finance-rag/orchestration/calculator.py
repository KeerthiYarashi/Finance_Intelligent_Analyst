import re
from typing import Dict, Any, List

class PythonCalculator:
    def __init__(self):
        pass

    def _parse_value(self, val_str: str) -> Dict[str, Any]:
        v = val_str.lower().replace(',', '')
        
        match = re.search(r'[-+]?\d*\.\d+|\d+', v)
        if not match:
            raise ValueError(f"No number found in '{val_str}'")
        num = float(match.group())
        
        multiplier = 1.0
        # Be careful with matching single letters, use word boundaries or direct suffix
        if 'trillion' in v or re.search(r'\bt\b', v) or v.endswith('t'):
            multiplier = 1e12
        elif 'billion' in v or re.search(r'\bb\b', v) or v.endswith('b'):
            multiplier = 1e9
        elif 'million' in v or re.search(r'\bm\b', v) or v.endswith('m'):
            multiplier = 1e6
        elif 'thousand' in v or re.search(r'\bk\b', v) or v.endswith('k'):
            multiplier = 1e3
            
        currency = None
        if '$' in v or 'usd' in v: currency = 'USD'
        elif '€' in v or 'eur' in v: currency = 'EUR'
        elif '£' in v or 'gbp' in v: currency = 'GBP'
        elif '₹' in v or 'inr' in v: currency = 'INR'
        
        return {
            "raw": val_str,
            "normalized": num * multiplier,
            "currency": currency,
            "is_percentage": '%' in v
        }

    def _check_inputs(self, parsed_inputs: Dict[str, Any], required_keys: List[str]) -> str:
        for k in required_keys:
            if k not in parsed_inputs:
                return "INSUFFICIENT_INPUTS"
        
        # Check currency mismatch
        currencies = set(v["currency"] for k, v in parsed_inputs.items() if isinstance(v, dict) and "currency" in v and v["currency"])
        if len(currencies) > 1:
            return "UNIT_MISMATCH"
            
        return "SUCCESS"

    def calculate(self, plan: Dict[str, Any]) -> Dict[str, Any]:
        operation = plan.get("operation")
        inputs_raw = plan.get("inputs", {})
        
        if not operation or not inputs_raw:
            return {"status": "INSUFFICIENT_INPUTS"}
            
        parsed = {}
        evidence_ids = []
        normalized_inputs = {}
        
        try:
            for k, v in inputs_raw.items():
                if isinstance(v, dict) and "value_str" in v:
                    val = v["value_str"]
                    parsed[k] = self._parse_value(val)
                    normalized_inputs[k] = parsed[k]["normalized"]
                    if "evidence_id" in v:
                        evidence_ids.append(v["evidence_id"])
                else:
                    return {"status": "INVALID_OPERATION", "reason": "Malformed inputs"}
        except ValueError as e:
            return {"status": "INVALID_OPERATION", "reason": str(e)}
            
        result = None
        formula = ""
        unit = "absolute"
        
        status = "SUCCESS"
        
        if operation in ["percentage_change", "percentage_growth"]:
            status = self._check_inputs(parsed, ["old", "new"])
            if status == "SUCCESS":
                old = parsed["old"]["normalized"]
                new = parsed["new"]["normalized"]
                if old == 0:
                    status = "INVALID_OPERATION"
                else:
                    result = (new - old) / abs(old) * 100
                    formula = "(new - old) / |old| * 100"
                    unit = "percent"
                    
        elif operation == "absolute_difference":
            status = self._check_inputs(parsed, ["old", "new"])
            if status == "SUCCESS":
                old = parsed["old"]["normalized"]
                new = parsed["new"]["normalized"]
                result = new - old
                formula = "new - old"
                
        elif operation == "ratio":
            status = self._check_inputs(parsed, ["numerator", "denominator"])
            if status == "SUCCESS":
                num = parsed["numerator"]["normalized"]
                den = parsed["denominator"]["normalized"]
                if den == 0:
                    status = "INVALID_OPERATION"
                else:
                    result = num / den
                    formula = "numerator / denominator"
                    unit = "ratio"
                    
        elif operation in ["percentage_of_total", "margin"]:
            status = self._check_inputs(parsed, ["part", "total"])
            if status == "SUCCESS":
                part = parsed["part"]["normalized"]
                tot = parsed["total"]["normalized"]
                if tot == 0:
                    status = "INVALID_OPERATION"
                else:
                    result = part / tot * 100
                    formula = "part / total * 100"
                    unit = "percent"
                    
        elif operation == "sum":
            if not parsed:
                status = "INSUFFICIENT_INPUTS"
            else:
                status = self._check_inputs(parsed, list(parsed.keys()))
                if status == "SUCCESS":
                    result = sum(v["normalized"] for v in parsed.values())
                    formula = "sum(values)"
                
        elif operation == "average":
            if not parsed:
                status = "INSUFFICIENT_INPUTS"
            else:
                status = self._check_inputs(parsed, list(parsed.keys()))
                if status == "SUCCESS":
                    result = sum(v["normalized"] for v in parsed.values()) / len(parsed)
                    formula = "sum(values) / count"
                    
        elif operation == "cagr":
            status = self._check_inputs(parsed, ["start", "end", "years"])
            if status == "SUCCESS":
                start = parsed["start"]["normalized"]
                end = parsed["end"]["normalized"]
                years = parsed["years"]["normalized"]
                if start == 0 or years == 0 or (start < 0 and end > 0):
                    status = "INVALID_OPERATION"
                else:
                    result = ((end / start) ** (1 / years) - 1) * 100
                    formula = "(end / start)^(1 / years) - 1"
                    unit = "percent"
        else:
            status = "INVALID_OPERATION"
            
        if status != "SUCCESS":
            return {"status": status}
            
        return {
            "status": "SUCCESS",
            "operation": operation,
            "inputs": inputs_raw,
            "normalized_inputs": normalized_inputs,
            "result": result,
            "unit": unit,
            "formula": formula,
            "evidence_ids": list(set(evidence_ids))
        }
