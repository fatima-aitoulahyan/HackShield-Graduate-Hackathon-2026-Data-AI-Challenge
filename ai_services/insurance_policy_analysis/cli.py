"""Usage : python -m ai_services.insurance_policy_analysis.cli contrat.pdf "déclaration..." """
import argparse
import json
import sys

from . import GeminiLLM, PolicyAnalyzer, to_public_json

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("declaration")
    ap.add_argument("--cache-dir", default=".policy_index")
    ap.add_argument("--no-evidence", action="store_true", help="masque page/passage/citation")
    args = ap.parse_args()
    analyzer = PolicyAnalyzer(GeminiLLM(), cache_dir=args.cache_dir)
    result = analyzer.analyze(args.pdf, args.declaration)
    json.dump(to_public_json(result, not args.no_evidence), sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
