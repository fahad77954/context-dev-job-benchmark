# Context.dev vs. BeautifulSoup — Job Extraction Benchmark

A Streamlit app comparing **BeautifulSoup** (baseline), **Context.dev Markdown**, and **Context.dev Highlights** across job-related pages, paired with a lightweight **Pydantic** schema check (`role`, `company`, `skills`, `salary`, `location`).

## Benchmark Summary

| Page Type | URL | BeautifulSoup | Context Markdown | Context Highlights | Savings vs. BS4 |
| :--- | :--- | :---: | :---: | :---: | :---: |
| Marketing / Careers | `https://www.context.dev/careers` | ~1,576 | ~2,139 | ~175 | -89% |
| Single Job Post | `https://job-boards.greenhouse.io/ever/jobs/5064724008` | ~980 | ~2,034 | ~573 | -42% |
| Careers List / Redirect | `https://boards.greenhouse.io/ithaka/jobs/4745224005` | ~407 | ~433 | ~94 | -77% |

## Key Findings & Edge Cases
- **Highlights saves tokens; Full Markdown adds overhead:** Across all three pages, Full Markdown was larger than plain BeautifulSoup text due to links and formatting syntax, while Highlights cut tokens by **42%–89%**.
- **Testimonial noise on marketing pages:** Querying `/careers` for role and company fields surfaced customer quote titles (such as `Co-founder @ Zero` and `Software Engineer @ Upstash`) alongside open roles, pointing to the need for section-aware filtering with fallback logic.
- **Formatting and parser glitches:** Observed missing spaces between adjacent HTML blocks (`Backend Engineer, Web CrawlingSan FranciscoIn office`) and stray escaped Markdown markers (`\*\***Location:**`).
- **Stale or broken hiring links:** `https://jobs.gem.com/contextdev` returned an error page when opened from `/careers`, even though cached or embedded snippets still surfaced a role name.
- **Heuristic schema limits:** On the ITHAKA redirect/list page, `build_pydantic_check()` returned `0/5` found because the page lacked salary, skills, and location fields and the simple rules did not cover that layout.

## Setup & Run

```bash
pip install -r requirements.txt
streamlit run app.py