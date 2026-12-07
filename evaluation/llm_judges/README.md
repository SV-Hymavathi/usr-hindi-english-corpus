# LLM judges

Ratings of the 2,359 distinct rated outputs (both studies) by three LLM judges, run through the Groq API at temperature 0:
gpt-oss-120b (`openai/gpt-oss-120b`, low reasoning effort) and Qwen3.8 27B (`qwen/qwen3.8-27b`, no reasoning) with the English reference,
and Qwen3.8 27B without the reference. Each judge saw the Hindi sentence, (the reference,) and the output, and returned adequacy on the
annotators' 1-5 scale and yes/no for added, omitted and changed information.

- `judge_ratings.tsv`: one row per output (domain, id, system, input) with the four answers of each judge
- `scripts/run_judge.py`: the prompt and the API calls (`python3 run_judge.py gptoss|qwen|qwen_noref|gptoss_names|qwen_names`); API keys are read from a local
  `keys.json` that is not part of the release
- `scripts/judge_analysis.py`: agreement with the annotators and the metrics, error detection, input route, self-preference,
  system level, selection, reference anchoring -> `results/judge_analysis.json`. It reads the segment-level human ratings and metric
  scores of `../metric_meta_evaluation/` and `../human_evaluation_study2/ratings.tsv`; set the paths at the top of the script.

## Names condition

The two judges with the reference were run again on the 1,200 outputs of Study 2 with one note added to the prompt
(see `NAMENOTE` in `scripts/run_judge.py`): Indian names may be written as they are pronounced in Hindi, and a different spelling of
the same name is not an error.

- `judge_ratings_names.tsv`: one row per Study 2 output with the four answers of gpt-oss-120b and Qwen3.8 27B under the note
- `scripts/names_analysis.py`: compares each judge with and without the note (agreement, input route, gap to the annotators,
  outputs rated 5 that spell a name differently) -> `results/names_analysis.json`. It reads the segment-level ratings
  (`segments.json`) and the judge outputs; set the paths at the top of the script.

## Llama judge and names-respelled condition

- `judge_ratings_llama.tsv`: Llama 3.1 8B (run locally with Ollama, `llama3.1:8b`, same prompt with the reference, temperature 0) on all 2,359 distinct outputs.
- `judge_ratings_names_respelled.tsv`: the 1,200 Study 2 outputs after every capitalised word absent from the reference was replaced by the most similar
  capitalised word of the reference (character similarity >= 0.75; `scripts/normalize_names.py`, list of changes in `results/names_normalized_report.tsv`),
  with the answers of gpt-oss-120b and Qwen3.8 27B (with reference) on the respelled text.
- `scripts/norm_analysis.py`, `scripts/homog_analysis.py` (typicality), `scripts/agh_stats.py` (all four judges), `scripts/review_checks.py`
  (sentence-clustered bootstrap, Holm correction, clustered regression, comprehensibility), with their results in `results/`.
